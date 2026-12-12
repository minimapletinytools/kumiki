"""
Kumiki - Double-faced halved, rebated and oblique scarf joint (Isuka Tsugi) construction function
"""

from kumiki.timber import *
from kumiki.construction import *
from kumiki.rule import *
from ..shavings.relief import warn_if_arrangement_timbers_imperfect
from kumiki.csg.print_clearance import with_print_clearance, with_print_clearance_on_contacts


_FACE_SIGNS = {
    TimberFace.RIGHT: (1, 0),
    TimberFace.LEFT: (-1, 0),
    TimberFace.FRONT: (0, 1),
    TimberFace.BACK: (0, -1),
}


def cut_practice_double_faced_halved_rebated_and_oblique_scarf_joint_on_coaxial_matched_timbers(
    arrangement: SpliceJointTimberArrangement,
    scarf_length: Numeric,
    timber1_valley_position_from_timber1_end: Numeric,
) -> Joint:
    """
    Cut a double-faced halved, rebated and oblique scarf (いすか継ぎ / Isuka Tsugi): each timber is
    halved through its thickness and the two halves are cut on opposite diagonals, so the ends
    cross like a crossbill's beak. Both timbers take the same cut, turned end for end.

    The halving plane is through the centerline, parallel to `arrangement.front_face_on_timber1`
    (FRONT if None). The half on that face is the front half, the other the back half. On the
    front half, timber1's cut runs diagonally across the face from a valley at the edge away from
    `arrangement.top_face_on_timber1` (front.rotate_right() if None) to a tip at the edge toward
    it, `scarf_length` further toward timber1's end. The back half's diagonal is the other way
    up: its tip is at the edge away from the top face. Each timber's tips lie on the other's
    halving plane.

    The front face, seen square on, top face up. The solid line is the front half's seam and the
    dotted line the back half's. Timber1's end, as it was before the cut, is the datum; timber1
    is cut back to its tips.

                                                v front half's tip
        ========================================+===========================:====
                        ··.                ___/                             :
                           ···.        ___/                                 :
           timber1             ··· ___/                 timber2             :
                               ___/··.                                      :
                           ___/       ···.                                  :
                       ___/               ···.                              :
        ================+=======================+===========================:====
                        ^ front half's valley   ^ back half's tip           ^ timber1's end

                        |<--- scarf_length ---->|
                        |<--- timber1_valley_position_from_timber1_end ---->|

    [![Double-faced halved oblique scarf, both cut ends](../../../assets/joint-drawings/isuka-tsugi.svg)](../../../assets/joint-drawings/isuka-tsugi.svg)

    Args:
        arrangement: Splice arrangement; the timbers must be coaxial and matched.
            front_face_on_timber1 and top_face_on_timber1, when set, must be adjacent.
        scarf_length: Distance along the timbers from each half's valley to its tip.
        timber1_valley_position_from_timber1_end: Distance from timber1's end inward to
            its valleys; at least scarf_length.

    Returns:
        Joint with both cut timbers.
    """
    arrangement_check(arrangement.check_coaxial_and_matched(), arrangement)
    warn_if_arrangement_timbers_imperfect(arrangement)

    timber1 = arrangement.timber1
    timber2 = arrangement.timber2
    s = scarf_length
    V = timber1_valley_position_from_timber1_end

    arrangement_check(None if s > 0 else "scarf_length must be positive")
    arrangement_check(
        None if V >= s
        else "timber1_valley_position_from_timber1_end must be at least scarf_length, or timber1's tips run past its end"
    )

    front_face = arrangement.front_face_on_timber1 or TimberLongFace.FRONT
    top_face = arrangement.top_face_on_timber1 or front_face.rotate_right()
    fx, fy = _FACE_SIGNS[front_face.to.face()]
    tx, ty = _FACE_SIGNS[top_face.to.face()]
    arrangement_check(
        None if fx * tx + fy * ty == 0 else "front_face_on_timber1 and top_face_on_timber1 must be adjacent faces",
        arrangement,
    )

    # u: distance along timber1 toward its joint end, 0 at that end.
    if arrangement.timber1_end == TimberEnd.TOP:
        u_sign, z_end = scalar(1), timber1.length
    else:
        u_sign, z_end = scalar(-1), scalar(0)

    # Timber1-local: +x RIGHT, +y FRONT. p is the distance from the centerline toward the top face.
    half_height = timber1.get_size_in_face_normal_axis(top_face.to.face()) / scalar(2)
    u_middle = -V + s / scalar(2)

    def above_diagonal(tip_toward_top: bool) -> HalfSpace:
        """Return the material on the timber1-end side of a diagonal: u = u_middle ± slope * p."""
        slope = (s / (scalar(2) * half_height)) * (scalar(1) if tip_toward_top else scalar(-1))
        normal = create_v3(-slope * tx, -slope * ty, u_sign)
        length = sqrt(safe_dot_product(normal, normal))
        return HalfSpace(normal=normal / length, offset=(u_middle + u_sign * z_end) / length)

    def below(half_space: HalfSpace) -> HalfSpace:
        return HalfSpace(normal=-half_space.normal, offset=-half_space.offset)

    front_half = HalfSpace(normal=create_v3(fx, fy, scalar(0)), offset=scalar(0))
    back_half = below(front_half)
    above_front, above_back = above_diagonal(True), above_diagonal(False)

    # Print clearance: neither timber is the hole, so timber1's faces take it.
    timber1_negative_local = SolidUnion([
        Intersection(with_print_clearance(front_half), with_print_clearance(above_front)),
        Intersection(with_print_clearance(back_half), with_print_clearance(above_back)),
    ], label=CutCSGLabel("scarf_cut"))
    timber2_negative_in_timber1_local = SolidUnion([
        Intersection(front_half, below(above_front)),
        Intersection(back_half, below(above_back)),
    ], label=CutCSGLabel("scarf_cut"))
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
        label=CutCSGLabel("double_faced_halved_oblique_scarf_cut"),
        assembly_freedom=AssemblyFreedom.translation(-u_dir, freed_after=s),
    )
    timber2_cut = Cutting(
        timber=timber2,
        maybe_top_end_cut_distance_from_bottom=timber2_end_distance_from_bottom if arrangement.timber2_end == TimberEnd.TOP else None,
        maybe_bottom_end_cut_distance_from_bottom=timber2_end_distance_from_bottom if arrangement.timber2_end == TimberEnd.BOTTOM else None,
        negative_csg=timber2_negative_local,
        label=CutCSGLabel("double_faced_halved_oblique_scarf_cut"),
        assembly_freedom=AssemblyFreedom.translation(u_dir, freed_after=s),
    )

    return with_print_clearance_on_contacts(Joint(
        cuttings={timber1.ticket.path: timber1_cut, timber2.ticket.path: timber2_cut},
        ticket=JointTicket(joint_type="double_faced_halved_oblique_scarf"),
        jointAccessories={},
    ))


# Aliases for Japanese joint functions
cut_isuka_tsugi = cut_practice_double_faced_halved_rebated_and_oblique_scarf_joint_on_coaxial_matched_timbers
cut_practice_いすか継ぎ_on_coaxial_matched_timbers = cut_practice_double_faced_halved_rebated_and_oblique_scarf_joint_on_coaxial_matched_timbers
cut_practice_isuka_tsugi_on_coaxial_matched_timbers = cut_practice_double_faced_halved_rebated_and_oblique_scarf_joint_on_coaxial_matched_timbers
cut_いすか継ぎ = cut_practice_double_faced_halved_rebated_and_oblique_scarf_joint_on_coaxial_matched_timbers
