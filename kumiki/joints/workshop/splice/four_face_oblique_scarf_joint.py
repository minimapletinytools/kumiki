"""
Kumiki - Four-face oblique scarf joint (Shiho Isuka Tsugi) construction function
"""

from typing_extensions import deprecated
from typing import List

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


def cut_practice_four_face_oblique_scarf_joint_on_coaxial_matched_timbers(
    arrangement: SpliceJointTimberArrangement,
    scarf_length: Numeric,
    joint_center_relative_to_timber1_end: Numeric = scalar(0),
) -> Joint:
    """
    Cut a four-face oblique scarf (四方いすか継ぎ / Shiho Isuka Tsugi): both timbers take the
    same cut, turned end for end, and the seam runs diagonally across every face.

    Two opposite long edges of timber1 are deep valleys: the edge between
    `arrangement.front_face_on_timber1` (FRONT if None) and
    `arrangement.top_face_on_timber1` (front.rotate_right() if None), and the edge opposite
    it. The other two edges are prongs, reaching `scarf_length` further toward timber1's
    end. The centerline is the shallow valley between the prongs, halfway between. The
    joint surface is four flat triangles, one per face, from the centerline to that face's
    two edges. Timber1 keeps the material behind the surface and timber2 the rest, so
    timber2's prongs fill timber1's deep valleys and the two scissor together.

    One face, seen square on: the seam runs from a deep valley on one edge to a prong tip on
    the other. The joint's center, halfway along the scarf, is `joint_center_relative_to_timber1_end`
    in from timber1's end as it was before the cut; timber1 is cut back, or runs on, to its prong tips.

                                                v prong tip
        ========================================+===========================:====
                                           ___/                             :
                                       ___/                                 :
           timber1                 ___/                 timber2             :
                               ___/                                         :
                           ___/                                             :
                       ___/                                                 :
        ================+===================================================:====
                        ^ deep valley                                       ^ timber1's end

                        |<--- scarf_length ---->|
                                    |<------------ joint center ----------->|

    [![Four-face oblique scarf, both cut ends and timber 1's deep valleys from its nominal end](../../../assets/joint-drawings/shiho-isuka-tsugi.svg)](../../../assets/joint-drawings/shiho-isuka-tsugi.svg)

    Args:
        arrangement: Splice arrangement; the timbers must be coaxial and matched.
            front_face_on_timber1 and top_face_on_timber1, when set, must be adjacent.
        scarf_length: Distance along the timbers from the deep valleys to the prong tips.
        joint_center_relative_to_timber1_end: Distance from timber1's end inward to the middle
            of the scarf. 0 centers the joint on timber1's end.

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
    # Timber1's valleys, measured in from its end.
    V = joint_center_relative_to_timber1_end + s / scalar(2)

    arrangement_check(None if s > 0 else "scarf_length must be positive")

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

    # Timber1-local cross-section corners, (x, y) with +x RIGHT and +y FRONT, in order around
    # the timber, each with its height u on the joint surface.
    valley_signs = (fx + tx, fy + ty)
    corners = [(sx * W / scalar(2), sy * H / scalar(2), -V if (sx, sy) in (valley_signs, (-valley_signs[0], -valley_signs[1])) else -V + s)
               for (sx, sy) in ((1, 1), (-1, 1), (-1, -1), (1, -1))]
    u_center = -V + s / scalar(2)

    def above_triangle(a, b) -> HalfSpace:
        """Return the material on the timber1-end side of the triangle (centerline, a, b)."""
        # u = u_center + gx x + gy y through both corners.
        det = a[0] * b[1] - a[1] * b[0]
        da, db = a[2] - u_center, b[2] - u_center
        gx = (da * b[1] - db * a[1]) / det
        gy = (a[0] * db - b[0] * da) / det
        normal = create_v3(-gx, -gy, u_sign)
        length = sqrt(safe_dot_product(normal, normal))
        return HalfSpace(normal=normal / length, offset=(u_center + u_sign * z_end) / length)

    def below(half_space: HalfSpace) -> HalfSpace:
        return HalfSpace(normal=-half_space.normal, offset=-half_space.offset)

    # The surface is max over the two prongs of min over the two triangles beside that prong,
    # so timber1 loses what is above either triangle at both prongs, and timber2 the rest.
    # Print clearance: neither timber is the hole, so timber1's triangles take it.
    timber1_terms: List[CutCSG] = []
    timber2_terms: List[CutCSG] = []
    for k, prong in enumerate(corners):
        if prong[2] == -V:
            continue
        before, after = corners[k - 1], corners[(k + 1) % len(corners)]
        planes = [above_triangle(before, prong), above_triangle(prong, after)]
        timber1_terms.append(SolidUnion([with_print_clearance(plane) for plane in planes]))
        timber2_terms.append(Intersection(below(planes[0]), below(planes[1])))
    timber1_negative_local = Intersection(timber1_terms[0], timber1_terms[1], label=CutCSGLabel("scarf_cut"))
    timber2_negative_in_timber1_local = SolidUnion(timber2_terms, label=CutCSGLabel("scarf_cut"))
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
cut_shiho_isuka_tsugi = deprecated("use cut_practice_shiho_isuka_tsugi_on_coaxial_matched_timbers instead")(cut_practice_four_face_oblique_scarf_joint_on_coaxial_matched_timbers)
cut_practice_四方いすか継ぎ_on_coaxial_matched_timbers = cut_practice_four_face_oblique_scarf_joint_on_coaxial_matched_timbers
cut_practice_shiho_isuka_tsugi_on_coaxial_matched_timbers = cut_practice_four_face_oblique_scarf_joint_on_coaxial_matched_timbers
cut_四方いすか継ぎ = deprecated("use cut_practice_四方いすか継ぎ_on_coaxial_matched_timbers instead")(cut_practice_four_face_oblique_scarf_joint_on_coaxial_matched_timbers)
