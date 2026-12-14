"""
Kumiki - Stub tenoned scarf joint (Daimochi Tsugi) construction function
"""

from typing import Dict, List, Optional, Tuple

from kumiki.construction import arrangement_error
from kumiki.timber import *
from kumiki.construction import *
from kumiki.rule import *
from kumiki.measuring import locate_top_center_position
from ..shavings import decompose_simple_polygon_into_convex_pieces
from ..shavings.relief import warn_if_arrangement_timbers_imperfect
from .splice_lap_stub_tenon_parameters import SpliceLapStubTenonParameters
from kumiki.csg.print_clearance import with_print_clearance, with_print_clearance_on_contacts


def cut_practice_stub_tenoned_scarf_joint_on_aligned_timbers(
    arrangement: SpliceJointTimberArrangement,
    scarf_length: Numeric,
    shoulder_height: Numeric,
    step_length: Numeric,
    stub_tenons: Optional[SpliceLapStubTenonParameters],
    stub_tenon_depth: Numeric,
    joint_center_relative_to_timber1_end: Numeric = scalar(0),
    step_angle: Numeric = degrees(45),
    pin_size: Optional[Numeric] = None,
    pin_length: Optional[Numeric] = None,
) -> Joint:
    """
    Creates a stub tenoned scarf joint (台持ち継ぎ / Daimochi Tsugi): a scarf with a hooked step at its
    middle, a stub tenon at each tip and two square pins through the scarf. Timber2 drops onto timber1.

    The scarf shows on arrangement.front_face_on_timber1. Timber1 is the lower timber: timber2 lies on
    it, on the side of arrangement.top_face_on_timber1 (front.rotate_right() if None). Both timbers take
    the same cut, turned half a turn about the joint's center. W is the timbers' size toward the top
    face and T their size toward the front face.

    The front face, top face up:

                       |<------------- scarf_length ------------->|
        ===============+==========================================+===============
                       |___                           timber2     :  shoulder_height
                           ‾‾‾‾‾‾‾‾‾‾‾‾___    /‾‾‾‾___            :
            timber1                       ‾‾‾/        ‾‾‾‾‾‾‾‾‾‾‾‾|
        ===============:==========================================+===============
                                          |<->| step_length

    The step rises toward timber1's tip at step_angle from the timbers' length, so it hooks the timbers
    against being pulled apart. The two sloped faces either side of it take up the rest of the height.

    [![Stub tenoned scarf](../../../assets/joint-drawings/daimochi-tsugi.svg)](../../../assets/joint-drawings/daimochi-tsugi.svg)

    Args:
        arrangement: Splice arrangement with timber1, timber2, timber1_end, timber2_end and
            front_face_on_timber1. top_face_on_timber1, when set, must be adjacent to the front face.
        scarf_length: Length of the scarf along the timbers, shoulder to shoulder.
        shoulder_height: Height of each shoulder, which is the thickness of the other timber's tip.
        step_length: Length of the step along the timbers, corner to corner.
        stub_tenons: Stub tenons on each tip, as high as the tip, entering the other timber's shoulder.
            Positions run toward front_face_on_timber1 from timber1's centerline. None means none.
        stub_tenon_depth: Length of the stub tenons along the timbers, past the shoulder.
        joint_center_relative_to_timber1_end: Distance from timber1's end inward to the middle of the step.
        step_angle: Angle of the step from the timbers' length, above 0 and below 90 degrees.
        pin_size: Side of the square pins. None means T/4.
        pin_length: Length of the pins. None means W/3.

    Returns:
        Joint with both cut timbers and the pins, "pin_1" in timber1's half of the scarf and "pin_2"
        in timber2's.

    Notes:
        Each pin stands square to the top face on the centerline, halfway along a sloped face, half
        its length in each timber.
    """
    arrangement_check(arrangement.check_face_aligned_and_parallel_axis(), arrangement)
    warn_if_arrangement_timbers_imperfect(arrangement)
    if arrangement.front_face_on_timber1 is None:
        raise arrangement_error("arrangement.front_face_on_timber1 must be set to determine the joint orientation", arrangement)

    timber1 = arrangement.timber1
    timber2 = arrangement.timber2
    timber1_end = arrangement.timber1_end
    timber2_end = arrangement.timber2_end
    front_face = arrangement.front_face_on_timber1
    v_face = front_face.rotate_right()
    top_face = arrangement.top_face_on_timber1 or v_face
    arrangement_check(
        None if top_face in (v_face, front_face.rotate_left())
        else "front_face_on_timber1 and top_face_on_timber1 must be adjacent faces",
        arrangement,
    )
    top_sign = 1 if top_face == v_face else -1

    W = timber1.get_size_in_face_normal_axis(v_face)
    T = timber1.get_size_in_face_normal_axis(front_face)
    L = scarf_length
    S = shoulder_height
    PS = pin_size if pin_size is not None else T / scalar(4)
    PL = pin_length if pin_length is not None else W / scalar(3)
    SD = stub_tenon_depth if stub_tenons is not None else scalar(0)

    arrangement_check(None if S > 0 else "shoulder_height must be positive")
    arrangement_check(None if step_length > 0 else "step_length must be positive")
    arrangement_check(None if L > step_length else "step_length must be less than scarf_length")
    arrangement_check(None if 0 < step_angle < degrees(90) else "step_angle must be above 0 and below 90 degrees")
    arrangement_check(None if PS > 0 and PL > 0 else "pin_size and pin_length must be positive")
    arrangement_check(None if PS < T else "pin_size must be less than the timber's size toward the front face")
    if stub_tenons is not None:
        arrangement_check(None if stub_tenon_depth > 0 else "stub_tenon_depth must be positive")
        stub_tenons.check_fits(T)

    half = L / scalar(2)
    top = W / scalar(2)
    half_step = step_length / scalar(2)
    half_step_height = half_step * tan(step_angle)
    arrangement_check(None if S + half_step_height < top else "shoulder_height and the step leave the tips no height to slope through")
    slope_run = half - half_step
    arrangement_check(None if PS < slope_run else "pin_size must fit on a sloped face of the scarf")

    u_dir = -timber1.get_face_direction_global(timber1_end)
    v_dir = timber1.get_face_direction_global(v_face)
    top_dir = timber1.get_face_direction_global(top_face)
    depth_dir = timber1.get_face_direction_global(front_face)

    if timber1_end == TimberEnd.TOP:
        timber1_end_position_global = locate_top_center_position(timber1).position
    else:
        timber1_end_position_global = timber1.get_bottom_position_global()
    joint_center_global = timber1_end_position_global + u_dir * joint_center_relative_to_timber1_end

    # (u, v, w): u into timber1 from the joint center, v toward the top face, w toward the front face.
    # Timber1's face of the scarf, from its shoulder to its tip.
    shoulder = (half, top - S)
    step_low = (half_step, -half_step_height)
    step_high = (-half_step, half_step_height)
    tip = (-half, -top + S)
    pin_u = half_step + slope_run / scalar(2)
    pin_v = (shoulder[1] + step_low[1]) / scalar(2)
    arrangement_check(None if pin_v + PL / scalar(2) < top else "pin_length runs out of the timber's top face")

    profile_transform = Transform(position=joint_center_global, orientation=Orientation(Matrix([
        [u_dir[0], v_dir[0], depth_dir[0]],
        [u_dir[1], v_dir[1], depth_dir[1]],
        [u_dir[2], v_dir[2], depth_dir[2]],
    ])))
    stub_spans = [] if stub_tenons is None else sorted(
        (position - width / scalar(2), position + width / scalar(2)) for position, width in stub_tenons.position_and_widths
    )

    def waste(turn: int) -> CutCSG:
        """Return what one timber loses: timber1's for 1, and for -1 timber2's, half a turn about the center."""
        def extrude(points: List[Tuple[Numeric, Numeric]], start: Numeric, end: Numeric) -> List[CutCSG]:
            return [
                ConvexPolygonExtrusion(points=piece, transform=profile_transform, start_distance=start, end_distance=end)
                for piece in decompose_simple_polygon_into_convex_pieces(
                    [create_v2(u * turn, v * turn * top_sign) for (u, v) in points])
            ]

        def box(u0: Numeric, u1: Numeric, v0: Numeric, v1: Numeric, w0: Numeric, w1: Numeric) -> List[CutCSG]:
            return extrude([(u0, v0), (u1, v0), (u1, v1), (u0, v1)], w0, w1)

        pieces = extrude([(half, top), shoulder, step_low, step_high, tip, (-half, top)], -T, T)
        # Past the tip, all but the tip's stub tenons.
        edges = [-T, *(edge for span in stub_spans for edge in span), T]
        pieces += box(-half - SD, -half, -top + S, top, -T, T)
        for w0, w1 in zip(edges[::2], edges[1::2]):
            if w0 < w1:
                pieces += box(-half - SD, -half, -top, -top + S, w0, w1)
        # The other tip's stub tenons, in the shoulder.
        for w0, w1 in stub_spans:
            pieces += box(half, half + SD, top - S, top, w0, w1)
        for sign in (1, -1):
            pieces += box(sign * pin_u - PS / scalar(2), sign * pin_u + PS / scalar(2),
                          sign * pin_v - PL / scalar(2), sign * pin_v + PL / scalar(2), -PS / scalar(2), PS / scalar(2))
        return SolidUnion(pieces, label=CutCSGLabel("scarf_waste"))

    def distance_from_bottom(timber: TimberLike, u: Numeric) -> Numeric:
        return safe_dot_product(
            joint_center_global + u_dir * u - timber.get_bottom_position_global(), timber.get_length_direction_global(),
        )

    timber1_cut_end = distance_from_bottom(timber1, -half - SD)
    timber2_cut_end = distance_from_bottom(timber2, half + SD)
    freed_after = max(S, PL / scalar(2) + abs(pin_v))

    timber1_cut = Cutting(
        timber=timber1,
        maybe_top_end_cut_distance_from_bottom=timber1_cut_end if timber1_end == TimberEnd.TOP else None,
        maybe_bottom_end_cut_distance_from_bottom=timber1_cut_end if timber1_end == TimberEnd.BOTTOM else None,
        negative_csg=adopt_csg(None, timber1.transform, waste(1)),
        label=CutCSGLabel("scarf_cut"),
        assembly_freedom=AssemblyFreedom.translation(-top_dir, freed_after=freed_after),
    )
    timber2_cut = Cutting(
        timber=timber2,
        maybe_top_end_cut_distance_from_bottom=timber2_cut_end if timber2_end == TimberEnd.TOP else None,
        maybe_bottom_end_cut_distance_from_bottom=timber2_cut_end if timber2_end == TimberEnd.BOTTOM else None,
        negative_csg=adopt_csg(None, timber2.transform, waste(-1)),
        label=CutCSGLabel("scarf_cut"),
        assembly_freedom=AssemblyFreedom.translation(top_dir, freed_after=freed_after),
    )

    # Each pin points away from the top face, its origin at its upper end.
    pin_orientation = Orientation.from_z_and_y(-top_dir, u_dir)
    pins: Dict[str, Accessory] = {
        name: Peg(
            transform=Transform(
                position=joint_center_global + u_dir * (sign * pin_u) + top_dir * (sign * pin_v + PL / scalar(2)),
                orientation=pin_orientation,
            ),
            size=PS, shape=PegShape.SQUARE, forward_length=PL, stickout_length=scalar(0),
        )
        for name, sign in (("pin_1", 1), ("pin_2", -1))
    }

    return with_print_clearance_on_contacts(Joint(
        cuttings={
            timber1.ticket.path: with_print_clearance(timber1_cut),
            timber2.ticket.path: timber2_cut,
        },
        ticket=JointTicket(joint_type="stub_tenoned_scarf"),
        jointAccessories=pins,
    ))


# Aliases for Japanese joint functions
cut_practice_台持ち継ぎ_on_aligned_timbers = cut_practice_stub_tenoned_scarf_joint_on_aligned_timbers
cut_practice_daimochi_tsugi_on_aligned_timbers = cut_practice_stub_tenoned_scarf_joint_on_aligned_timbers
