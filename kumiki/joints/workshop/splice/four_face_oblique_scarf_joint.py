"""
Kumiki - Four-face oblique scarf joint (Shiho Isuka Tsugi) construction function
"""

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


def cut_four_face_oblique_scarf_joint_on_coaxial_matched_timbers(
    arrangement: SpliceJointTimberArrangement,
    scarf_length: Numeric,
    timber1_valley_position_from_timber1_end: Numeric,
) -> Joint:
    """
    Cut a four-face oblique scarf (四方いすか継ぎ / Shiho Isuka Tsugi): the seam runs
    diagonally across every face of the timbers.

    The timbers meet on two planes. Both contain the valley, a line across timber1's
    cross-section from the edge between `arrangement.front_face_on_timber1` (FRONT if None)
    and `arrangement.top_face_on_timber1` (front.rotate_right() if None) to the opposite
    edge. Each plane rises `scarf_length` toward timber1's end, to one of the other two
    edges. Timber1 keeps the material below both planes: a V-notch between two prongs.
    Timber2 keeps the rest: a ridge along the valley.

    Along timber1 toward its joint end:

        |-------- scarf_length --------|
        ^ valley (timber2's end)        ^ prong tips (timber1's end, cut here)

    Args:
        arrangement: Splice arrangement; the timbers must be coaxial and matched.
            front_face_on_timber1 and top_face_on_timber1, when set, must be adjacent.
        scarf_length: Distance along the timbers from the valley to the prong tips.
        timber1_valley_position_from_timber1_end: Distance from timber1's end inward to
            the valley; at least scarf_length.

    Returns:
        Joint with both cut timbers.
    """
    arrangement_check(arrangement.check_coaxial_and_matched(), arrangement)
    warn_if_arrangement_timbers_imperfect(arrangement)

    timber1 = arrangement.timber1
    timber2 = arrangement.timber2
    W = timber1.size[0]
    H = timber1.size[1]
    s = scarf_length
    V = timber1_valley_position_from_timber1_end

    arrangement_check(None if s > 0 else "scarf_length must be positive")
    arrangement_check(
        None if V >= s
        else "timber1_valley_position_from_timber1_end must be at least scarf_length, or timber1's prongs run past its end"
    )

    front_face = arrangement.front_face_on_timber1 or TimberLongFace.FRONT
    top_face = arrangement.top_face_on_timber1 or front_face.rotate_right()
    fx, fy = _FACE_SIGNS[front_face.to.face()]
    tx, ty = _FACE_SIGNS[top_face.to.face()]
    arrangement_check(
        None if fx * tx + fy * ty == 0 else "front_face_on_timber1 and top_face_on_timber1 must be adjacent faces",
        arrangement,
    )

    # Timber1-local cross-section: (x, y) with +x RIGHT and +y FRONT.
    valley_corner = ((fx + tx) * W / scalar(2), (fy + ty) * H / scalar(2))
    prong_corner = (valley_corner[0], -valley_corner[1])
    # t = (n . q) / (n . prong_corner): 0 on the valley, +1 and -1 at the two prong edges.
    nx, ny = -valley_corner[1], valley_corner[0]
    n_dot_prong = nx * prong_corner[0] + ny * prong_corner[1]

    # u: distance along timber1 toward its joint end, 0 at that end.
    if arrangement.timber1_end == TimberEnd.TOP:
        u_sign, z_end = scalar(1), timber1.length
    else:
        u_sign, z_end = scalar(-1), scalar(0)

    def above_plane(rising_toward: int) -> HalfSpace:
        """Return u >= -V + s * t * rising_toward, in timber1-local coordinates."""
        k = s * rising_toward / n_dot_prong
        normal = create_v3(-k * nx, -k * ny, u_sign)
        length = sqrt(safe_dot_product(normal, normal))
        return HalfSpace(normal=normal / length, offset=(-V + u_sign * z_end) / length)

    def below(half_space: HalfSpace) -> HalfSpace:
        return HalfSpace(normal=-half_space.normal, offset=-half_space.offset)

    plane_a, plane_b = above_plane(1), above_plane(-1)
    timber1_negative_local = with_print_clearance(Intersection(plane_a, plane_b, label=CutCSGLabel("scarf_cut")))
    timber2_negative_in_timber1_local = SolidUnion([below(plane_a), below(plane_b)], label=CutCSGLabel("scarf_cut"))
    timber2_negative_local = adopt_csg(timber1.transform, timber2.transform, timber2_negative_in_timber1_local)

    u_dir = timber1.get_face_direction_global(arrangement.timber1_end)
    timber1_end_global = timber1.get_bottom_position_global() + timber1.get_length_direction_global() * z_end
    timber1_cut_z = z_end + u_sign * (s - V)
    timber2_end_distance_from_bottom = safe_dot_product(
        timber1_end_global - u_dir * V - timber2.get_bottom_position_global(), timber2.get_length_direction_global(),
    )

    timber1_cut = Cutting(
        timber=timber1,
        maybe_top_end_cut_distance_from_bottom=timber1_cut_z if arrangement.timber1_end == TimberEnd.TOP else None,
        maybe_bottom_end_cut_distance_from_bottom=timber1_cut_z if arrangement.timber1_end == TimberEnd.BOTTOM else None,
        negative_csg=timber1_negative_local,
        label=CutCSGLabel("four_face_oblique_scarf_cut"),
        assembly_freedom=AssemblyFreedom.translation(-u_dir, freed_after=s),
    )
    timber2_cut = Cutting(
        timber=timber2,
        maybe_top_end_cut_distance_from_bottom=timber2_end_distance_from_bottom if arrangement.timber2_end == TimberEnd.TOP else None,
        maybe_bottom_end_cut_distance_from_bottom=timber2_end_distance_from_bottom if arrangement.timber2_end == TimberEnd.BOTTOM else None,
        negative_csg=timber2_negative_local,
        label=CutCSGLabel("four_face_oblique_scarf_cut"),
        assembly_freedom=AssemblyFreedom.translation(u_dir, freed_after=s),
    )

    return with_print_clearance_on_contacts(Joint(
        cuttings={timber1.ticket.path: timber1_cut, timber2.ticket.path: timber2_cut},
        ticket=JointTicket(joint_type="four_face_oblique_scarf"),
        jointAccessories={},
    ))


# Aliases for Japanese joint functions
cut_shiho_isuka_tsugi = cut_four_face_oblique_scarf_joint_on_coaxial_matched_timbers
cut_四方いすか継ぎ = cut_four_face_oblique_scarf_joint_on_coaxial_matched_timbers
