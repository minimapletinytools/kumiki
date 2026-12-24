"""
Kumiki - Diagonal keyed splice joint with blind stub tenons
"""

from typing import List, Optional, Tuple

from kumiki.timber import *
from kumiki.construction import *
from kumiki.construction import arrangement_error
from kumiki.rule import *
from ..shavings.relief import warn_if_arrangement_timbers_imperfect
from kumiki.csg.print_clearance import with_print_clearance, with_print_clearance_on_contacts


_FACE_SIGNS = {
    TimberFace.RIGHT: (1, 0),
    TimberFace.LEFT: (-1, 0),
    TimberFace.FRONT: (0, 1),
    TimberFace.BACK: (0, -1),
}


def cut_practice_blind_stub_tenoned_diagonal_keyed_splice_joint_on_aligned_timbers(
    arrangement: SpliceJointTimberArrangement,
    lap_length: Numeric,
    key_size: V2,
    stub_tenon_width: Numeric,
    stub_tenon_depth: Numeric,
    stub_tenon_distance_from_timber_1_faces: Numeric,
    key_symmetric_stickout: Numeric = scalar(0),
    joint_center_relative_to_timber1_end: Numeric = scalar(0),
) -> Joint:
    """
    Cut a diagonal keyed splice (対角の鍵付き継ぎ / Taikaku no Kagitsuki Tsugi): each timber end is halved along a
    diagonal of the cross-section, the halves lap, and each half ends in an L-shaped blind stub tenon.

    Timber1 keeps the half whose outside is `arrangement.front_face_on_timber1` and
    `arrangement.top_face_on_timber1`; timber2 keeps the other half. The split plane runs
    along timber1's centerline through the two edges that are not on either half's
    outside corner. All measurements are taken on timber1.

    Along timber1 toward its joint end:

        |-- D --|------- lap_length -------|-- D --|
        timber2's        the two halves      timber1's
        tenon                                tenon
        ^ timber2's cut end                         ^ timber1's cut end
                ^ timber1's shoulder       ^ timber2's shoulder

    where D is `stub_tenon_depth`. The joint's center, the middle of the lap where the key
    crosses, is `joint_center_relative_to_timber1_end` in from timber1's end as it was before
    the cut; timber1 is cut back, or runs on, to its tenon tip.

    Each tenon is an L following the two outside faces of its half, set in from them, and
    runs to the split plane. It sits in a mortise in the other timber, past that timber's
    shoulder. The halves close face to face, then slide `stub_tenon_depth` along their length.

    A rectangular key crosses the split plane at the middle of the lap, running along the
    diagonal from edge to edge.

    Args:
        arrangement: Splice arrangement; the timbers must be parallel, face-aligned and
            the same size. front_face_on_timber1 and top_face_on_timber1 must be set
            and adjacent.
        lap_length: Length of each half, shoulder to shoulder.
        key_size: The key's (size along the timbers' length, size across the split plane).
            Swap them to turn the key.
        stub_tenon_width: Thickness of each leg of the L.
        stub_tenon_depth: How far each tenon reaches past the other timber's shoulder.
        stub_tenon_distance_from_timber_1_faces: How far the L is set in from the
            outside faces; 0 for a tenon that shows.
        key_symmetric_stickout: How far the key sticks out past each of the two edges.
        joint_center_relative_to_timber1_end: Distance from timber1's end inward to the
            middle of the lap. 0 centers the joint on timber1's end.

    Returns:
        Joint with both cut timbers and the key accessory.
    """
    arrangement_check(arrangement.check_face_aligned_and_parallel_axis(), arrangement)
    warn_if_arrangement_timbers_imperfect(arrangement)

    timber1 = arrangement.timber1
    timber2 = arrangement.timber2
    W = timber1.size[0]
    H = timber1.size[1]
    L = lap_length
    D = stub_tenon_depth
    w = stub_tenon_width
    d = stub_tenon_distance_from_timber_1_faces
    # Timber1's shoulder, measured in from its end.
    S = joint_center_relative_to_timber1_end + L / scalar(2)

    arrangement_check(
        None if all(
            safe_equality_test(timber1.get_size_in_direction_3d(direction), timber2.get_size_in_direction_3d(direction))
            for direction in (timber1.get_width_direction_global(), timber1.get_height_direction_global())
        ) else "timber1 and timber2 must have the same cross-section",
        arrangement,
    )
    arrangement_check(None if L > 0 else "lap_length must be positive")
    arrangement_check(None if D > 0 else "stub_tenon_depth must be positive")
    arrangement_check(None if w > 0 else "stub_tenon_width must be positive")
    arrangement_check(None if d >= 0 else "stub_tenon_distance_from_timber_1_faces must not be negative")
    arrangement_check(None if key_size[0] > 0 and key_size[1] > 0 else "key_size must be positive")
    arrangement_check(None if key_symmetric_stickout >= 0 else "key_symmetric_stickout must not be negative")
    arrangement_check(None if key_size[0] < L else "key_size[0] must be less than lap_length")
    arrangement_check(
        None if (d + w) / W + (d + w) / H < 1
        else "the stub tenon (stub_tenon_distance_from_timber_1_faces + stub_tenon_width) must fit inside the half"
    )
    # The thinnest part of a half, across the split plane, is its corner's distance from it.
    half_thickness = W * H / sqrt(W * W + H * H)
    arrangement_check(None if key_size[1] < half_thickness else "key_size[1] must be less than the thickness of a half")

    front_face = arrangement.front_face_on_timber1
    top_face = arrangement.top_face_on_timber1
    if front_face is None or top_face is None:
        raise arrangement_error("arrangement.front_face_on_timber1 and top_face_on_timber1 must be set", arrangement)
    fx, fy = _FACE_SIGNS[front_face.to.face()]
    tx, ty = _FACE_SIGNS[top_face.to.face()]
    arrangement_check(
        None if fx * tx + fy * ty == 0 else "front_face_on_timber1 and top_face_on_timber1 must be adjacent faces",
        arrangement,
    )

    # Timber1-local cross-section: (x, y) with +x RIGHT and +y FRONT.
    kept1 = ((fx + tx) * W / scalar(2), (fy + ty) * H / scalar(2))
    kept2 = (-kept1[0], -kept1[1])
    diag_corner = (kept1[0], -kept1[1])

    # u: distance along timber1 toward its joint end, 0 at its tenon tip (where it is cut).
    if arrangement.timber1_end == TimberEnd.TOP:
        u_sign, z_end = scalar(1), timber1.length - (S - L - D)
    else:
        u_sign, z_end = scalar(-1), S - L - D

    def z_of(u: Numeric) -> Numeric:
        return z_end + u_sign * u

    def cap_at(u0: Numeric, u1: Numeric) -> str:
        """Return the name of the cap of prism(_, u0, u1) at u0."""
        return "cap.0" if z_of(u0) < z_of(u1) else "cap.1"

    def prism(points: List[Tuple[Numeric, Numeric]], u0: Numeric, u1: Numeric) -> ConvexPolygonExtrusion:
        z_lo, z_hi = sorted((z_of(u0), z_of(u1)))
        return ConvexPolygonExtrusion(
            points=[create_v2(x, y) for (x, y) in points],
            transform=Transform(position=create_v3(scalar(0), scalar(0), z_lo), orientation=Orientation.identity()),
            start_distance=scalar(0),
            end_distance=z_hi - z_lo,
        )

    def half_triangle(kept: Tuple[Numeric, Numeric]) -> List[Tuple[Numeric, Numeric]]:
        """Return a triangle past the timber covering the half on `kept`'s side of the split."""
        return [(2 * diag_corner[0], 2 * diag_corner[1]), (2 * kept[0], 2 * kept[1]), (-2 * diag_corner[0], -2 * diag_corner[1])]

    def ccw(points: List[Tuple[Numeric, Numeric]]) -> List[Tuple[Numeric, Numeric]]:
        area = sum(points[i][0] * points[(i + 1) % len(points)][1] - points[(i + 1) % len(points)][0] * points[i][1] for i in range(len(points)))
        return points if area > 0 else list(reversed(points))

    def stub_tenon(kept: Tuple[Numeric, Numeric], u0: Numeric, u1: Numeric) -> CutCSG:
        """Return the L on `kept`'s half, as two legs, between u0 and u1."""
        # (p, q): distances in from the two outside faces meeting at the kept corner.
        sx = scalar(1) if kept[0] > 0 else scalar(-1)
        sy = scalar(1) if kept[1] > 0 else scalar(-1)

        def xy(p: Numeric, q: Numeric) -> Tuple[Numeric, Numeric]:
            return (sx * (W / scalar(2) - p), sy * (H / scalar(2) - q))

        leg_a = [xy(d, d), xy(d + w, d), xy(d + w, H * (1 - (d + w) / W)), xy(d, H * (1 - d / W))]
        leg_b = [xy(d + w, d), xy(W * (1 - d / H), d), xy(W * (1 - (d + w) / H), d + w), xy(d + w, d + w)]
        return SolidUnion([prism(ccw(leg_a), u0, u1), prism(ccw(leg_b), u0, u1)], label=CutCSGLabel("stub_tenon"))

    big_rect = [(-W, -H), (W, -H), (W, H), (-W, H)]

    # Key slot: centred on the split plane at the middle of the lap, through edge to edge.
    u_center = -D - L / scalar(2)
    diag_length = sqrt(W * W + H * H)
    dx, dy = diag_corner[0] * 2 / diag_length, diag_corner[1] * 2 / diag_length
    nx, ny = -dy, dx
    t = key_size[1] / scalar(2)
    slot_points = [(dx * s * diag_length + nx * n, dy * s * diag_length + ny * n) for (s, n) in ((-1, -t), (1, -t), (1, t), (-1, t))]
    key_slot = with_print_clearance(prism(ccw(slot_points), u_center - key_size[0] / scalar(2), u_center + key_size[0] / scalar(2)))

    def across_tenon_base(kept: Tuple[Numeric, Numeric], u: Numeric) -> ConvexPolygonExtrusion:
        """Return waste on `kept`'s half that overlaps the end waste and the lap waste meeting at u."""
        overlap = min(D, L) / scalar(2)
        return prism(ccw(half_triangle(kept)), u - overlap, u + overlap)

    # Print clearance: each timber's mortise, shoulder and key slot move; the lap's split
    # face moves on timber1 only.
    timber1_negative_local = SolidUnion([
        Difference(prism(big_rect, -D, scalar(0)), [stub_tenon(kept1, -D, scalar(0))], label=CutCSGLabel("stub_tenon_waste")),
        across_tenon_base(kept2, -D),
        with_print_clearance(prism(ccw(half_triangle(kept2)), -D - L, -D)),
        with_print_clearance(stub_tenon(kept2, -2 * D - L, -D - L)),
        key_slot,
    ], label=CutCSGLabel("diagonal_splice"))
    timber2_negative_in_timber1_local = SolidUnion([
        Difference(prism(big_rect, -2 * D - L, -D - L), [stub_tenon(kept2, -2 * D - L, -D - L)], label=CutCSGLabel("stub_tenon_waste")),
        across_tenon_base(kept1, -D - L),
        with_print_clearance(prism(ccw(half_triangle(kept1)), -D - L, -D), cap_at(-D, -D - L)),
        with_print_clearance(stub_tenon(kept1, -D, scalar(0))),
        key_slot,
    ], label=CutCSGLabel("diagonal_splice"))
    timber2_negative_local = adopt_csg(timber1.transform, timber2.transform, timber2_negative_in_timber1_local)

    u_dir = timber1.get_face_direction_global(arrangement.timber1_end)
    timber1_end_global = timber1.get_bottom_position_global() + timber1.get_length_direction_global() * z_end
    timber2_end_global = timber1_end_global + u_dir * (-2 * D - L)
    timber2_end_distance_from_bottom = safe_dot_product(
        timber2_end_global - timber2.get_bottom_position_global(), timber2.get_length_direction_global(),
    )

    timber1_cut = Cutting(
        timber=timber1,
        maybe_top_end_cut_distance_from_bottom=z_end if arrangement.timber1_end == TimberEnd.TOP else None,
        maybe_bottom_end_cut_distance_from_bottom=z_end if arrangement.timber1_end == TimberEnd.BOTTOM else None,
        negative_csg=timber1_negative_local,
        label=CutCSGLabel("diagonal_splice_cut"),
    )
    timber2_cut = Cutting(
        timber=timber2,
        maybe_top_end_cut_distance_from_bottom=timber2_end_distance_from_bottom if arrangement.timber2_end == TimberEnd.TOP else None,
        maybe_bottom_end_cut_distance_from_bottom=timber2_end_distance_from_bottom if arrangement.timber2_end == TimberEnd.BOTTOM else None,
        negative_csg=timber2_negative_local,
        label=CutCSGLabel("diagonal_splice_cut"),
    )

    # Key: x along the timbers' length, y across the split plane, z along the diagonal.
    x_dir_global = timber1.get_width_direction_global()
    y_dir_global = timber1.get_height_direction_global()
    key_center_global = timber1_end_global + u_dir * u_center
    key_dir_global = safe_normalize_vector(x_dir_global * dx + y_dir_global * dy)
    key_orientation = Orientation.from_z_and_y(
        key_dir_global,
        safe_normalize_vector(x_dir_global * nx + y_dir_global * ny),
    )
    key = CSGAccessory(
        transform=Transform(position=key_center_global, orientation=key_orientation),
        positive_csg=RectangularPrism(
            size=create_v2(key_size[0], key_size[1]),
            transform=Transform.identity(),
            start_distance=-diag_length / scalar(2) - key_symmetric_stickout,
            end_distance=diag_length / scalar(2) + key_symmetric_stickout,
        ),
        assembly_freedom=AssemblyFreedom.translation(key_dir_global, freed_after=diag_length + key_symmetric_stickout),
    )

    return with_print_clearance_on_contacts(Joint(
        cuttings={
            timber1.ticket.path: timber1_cut,
            timber2.ticket.path: timber2_cut,
        },
        ticket=JointTicket(joint_type="diagonal_keyed_splice"),
        jointAccessories={"key": key},
        # With the key out, timber2 slides along the timbers until the tenons clear their mortises,
        # then leaves away from the front face or the top face.
        assembly=assembly_in_slides(timber1.ticket.path, timber1, timber2.ticket.path, [
            (u_dir, D),
            [(-timber1.get_face_direction_global(face), timber1.get_size_in_face_normal_axis(face))
             for face in (front_face, top_face)],
        ], {"key": key}),
    ))


cut_practice_対角の鍵付き継ぎ_on_aligned_timbers = cut_practice_blind_stub_tenoned_diagonal_keyed_splice_joint_on_aligned_timbers
cut_practice_taikaku_no_kagitsuki_tsugi_on_aligned_timbers = cut_practice_blind_stub_tenoned_diagonal_keyed_splice_joint_on_aligned_timbers
