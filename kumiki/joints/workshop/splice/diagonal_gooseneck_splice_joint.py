"""
Kumiki - Diagonal gooseneck splice joint (Sumi Niho Kama Tsugi) construction function
"""

from typing import List

from kumiki.timber import *
from kumiki.construction import *
from kumiki.rule import *
from .four_sided_gooseneck_splice_joint import _FACE_SIGNS
from ..shavings.shavings import draw_gooseneck_polygon, extrude_profile_obliquely
from ..shavings.relief import warn_if_arrangement_timbers_imperfect
from kumiki.csg.print_clearance import with_print_clearance, with_print_clearance_on_contacts


def cut_practice_diagonal_gooseneck_with_dadoes_splice_joint_on_coaxial_matched_timbers(
    arrangement: SpliceJointTimberArrangement,
    gooseneck_length: Numeric,
    timber1_shoulder_position_from_timber1_end: Numeric,
    gooseneck_small_width: Numeric,
    gooseneck_large_width: Numeric,
    gooseneck_head_length: Numeric,
    dado_depth: Numeric = scalar(0),
    dado_width: Numeric = scalar(0),
) -> Joint:
    """
    Cut a diagonal gooseneck splice (隅二方鎌継ぎ / Sumi Niho Kama Tsugi): one gooseneck runs
    through the timber from long edge to long edge, and the timbers slide together along that diagonal.

    Timber1 carries the gooseneck past its shoulder. It runs straight from the long edge between
    `arrangement.front_face_on_timber1` (FRONT if None) and `arrangement.top_face_on_timber1`
    (front.rotate_right() if None) to the opposite long edge, so it wraps each of those two edges
    and shows cut on the slant on all four faces.

    [![Diagonal gooseneck splice, both cut ends](../../../assets/joint-drawings/sumi-niho-kama-tsugi.svg)](../../../assets/joint-drawings/sumi-niho-kama-tsugi.svg)

    The widths are measured square to the slide direction, not along a face.

    Dadoes, when both dado arguments are positive, stand on timber1 at the two long edges the
    gooseneck doesn't reach, `dado_depth` past the shoulder. Each takes the corner of the
    cross-section within `dado_width` of its edge, measured square to the slide direction.

    Args:
        arrangement: Splice arrangement; the timbers must be coaxial and matched. Timber1 carries
            the gooseneck. front_face_on_timber1 and top_face_on_timber1, when set, must be adjacent.
        gooseneck_length: Distance along the timbers from the shoulder to the gooseneck's tip.
        timber1_shoulder_position_from_timber1_end: Distance from timber1's end inward to the
            shoulder; at least gooseneck_length.
        gooseneck_small_width: Width of the neck, and of the head at its tip.
        gooseneck_large_width: Width of the head where it meets the neck.
        gooseneck_head_length: Length of the head, back from the tip.
        dado_depth: Distance the dadoes stand past the shoulder. 0 for no dadoes.
        dado_width: Width of each dado in from its long edge. 0 for no dadoes.

    Returns:
        Joint with both cut timbers.
    """
    arrangement_check(arrangement.check_coaxial_and_matched(), arrangement)
    warn_if_arrangement_timbers_imperfect(arrangement)

    timber1 = arrangement.timber1
    timber2 = arrangement.timber2
    L = gooseneck_length
    S = timber1_shoulder_position_from_timber1_end

    front_face = arrangement.front_face_on_timber1 or TimberLongFace.FRONT
    top_face = arrangement.top_face_on_timber1 or front_face.rotate_right()
    fx, fy = _FACE_SIGNS[front_face.to.face()]
    tx, ty = _FACE_SIGNS[top_face.to.face()]
    arrangement_check(
        None if fx * tx + fy * ty == 0 else "front_face_on_timber1 and top_face_on_timber1 must be adjacent faces",
        arrangement,
    )
    # Half the timber's size toward the front face, and toward the top face.
    half_front = timber1.get_size_in_face_normal_axis(front_face.to.face()) / scalar(2)
    half_top = timber1.get_size_in_face_normal_axis(top_face.to.face()) / scalar(2)
    half_diagonal = sqrt(half_front * half_front + half_top * half_top)
    # Half the cross-section's extent square to the slide: out to the long edges the gooseneck doesn't reach.
    half_span = scalar(2) * half_front * half_top / half_diagonal
    has_dado = dado_depth > 0 and dado_width > 0

    arrangement_check(None if gooseneck_small_width > 0 else "gooseneck_small_width must be positive")
    arrangement_check(None if gooseneck_large_width > gooseneck_small_width
                      else "gooseneck_large_width must be greater than gooseneck_small_width")
    arrangement_check(None if 0 < gooseneck_head_length < L
                      else "gooseneck_head_length must be positive and smaller than gooseneck_length")
    arrangement_check(None if gooseneck_large_width < scalar(2) * half_span
                      else "gooseneck_large_width must be smaller than the timber's extent square to the slide direction")
    arrangement_check(None if S >= L else
                      "timber1_shoulder_position_from_timber1_end must be at least gooseneck_length, or the gooseneck runs past timber1's end")
    arrangement_check(None if dado_depth >= 0 and dado_width >= 0 else "dado_depth and dado_width must not be negative")
    if has_dado:
        arrangement_check(None if dado_depth <= L else "dado_depth must be at most gooseneck_length")
        arrangement_check(None if dado_width <= half_span - gooseneck_large_width / scalar(2)
                          else "dado_width must leave the gooseneck whole: at most half the timber's extent square to the slide direction less half of gooseneck_large_width")

    # u: distance along timber1 toward its joint end, 0 at that end.
    if arrangement.timber1_end == TimberEnd.TOP:
        u_sign, z_end = scalar(1), timber1.length
    else:
        u_sign, z_end = scalar(-1), scalar(0)
    z_shoulder = z_end - u_sign * S

    # Timber1-local: +x RIGHT, +y FRONT.
    front_local = create_v3(fx, fy, scalar(0))
    top_local = create_v3(tx, ty, scalar(0))
    u_local = create_v3(scalar(0), scalar(0), u_sign)
    slide_local = (front_local * half_front + top_local * half_top) / half_diagonal
    across_local = (top_local * half_front - front_local * half_top) / half_diagonal
    shoulder_center_local = create_v3(scalar(0), scalar(0), z_shoulder)

    def swept(profile, label: str) -> CutCSG:
        """Return `profile`, drawn square to the slide from the shoulder's center, swept along the slide."""
        return extrude_profile_obliquely(
            profile, shoulder_center_local, across_local, u_local, slide_local, label=CutCSGLabel(label),
        )

    kept_by_timber1: List[CutCSG] = [swept(
        draw_gooseneck_polygon(L, gooseneck_small_width, gooseneck_large_width, gooseneck_head_length), "gooseneck",
    )]
    if has_dado:
        for side in (scalar(1), scalar(-1)):
            inner, outer = side * (half_span - dado_width), side * half_span
            kept_by_timber1.append(swept([[
                create_v2(inner, scalar(0)), create_v2(outer, scalar(0)),
                create_v2(outer, dado_depth), create_v2(inner, dado_depth),
            ]], "corner_dado"))

    past_shoulder = HalfSpace(normal=u_local, offset=u_sign * z_shoulder)
    timber1_negative_local = Difference(past_shoulder, kept_by_timber1, label=CutCSGLabel("gooseneck_waste"))
    # Print clearance: timber2's sockets are the holes.
    timber2_negative_in_timber1_local = SolidUnion(
        [HalfSpace(normal=-u_local, offset=-u_sign * z_shoulder)] + [with_print_clearance(kept) for kept in kept_by_timber1],
        label=CutCSGLabel("gooseneck_socket"),
    )
    timber2_negative_local = adopt_csg(timber1.transform, timber2.transform, timber2_negative_in_timber1_local)

    u_dir = timber1.get_face_direction_global(arrangement.timber1_end)
    slide_global = timber1.transform.orientation.matrix * slide_local
    slide_length = scalar(2) * half_diagonal
    timber1_end_global = timber1.get_bottom_position_global() + timber1.get_length_direction_global() * z_end
    timber1_cut_z = z_end + u_sign * (L - S)
    timber2_end_distance_from_bottom = safe_dot_product(
        timber1_end_global - u_dir * S - timber2.get_bottom_position_global(), timber2.get_length_direction_global(),
    )

    timber1_cut = Cutting(
        timber=timber1,
        maybe_top_end_cut_distance_from_bottom=timber1_cut_z if arrangement.timber1_end == TimberEnd.TOP else None,
        maybe_bottom_end_cut_distance_from_bottom=timber1_cut_z if arrangement.timber1_end == TimberEnd.BOTTOM else None,
        negative_csg=timber1_negative_local,
        label=CutCSGLabel("diagonal_gooseneck_cut"),
        assembly_freedom=AssemblyFreedom.bidirectional_translation(slide_global, freed_after=slide_length),
    )
    timber2_cut = Cutting(
        timber=timber2,
        maybe_top_end_cut_distance_from_bottom=timber2_end_distance_from_bottom if arrangement.timber2_end == TimberEnd.TOP else None,
        maybe_bottom_end_cut_distance_from_bottom=timber2_end_distance_from_bottom if arrangement.timber2_end == TimberEnd.BOTTOM else None,
        negative_csg=timber2_negative_local,
        label=CutCSGLabel("diagonal_gooseneck_cut"),
        assembly_freedom=AssemblyFreedom.bidirectional_translation(slide_global, freed_after=slide_length),
    )

    return with_print_clearance_on_contacts(Joint(
        cuttings={timber1.ticket.path: timber1_cut, timber2.ticket.path: timber2_cut},
        ticket=JointTicket(joint_type="diagonal_gooseneck_splice"),
        jointAccessories={},
    ))


# Aliases for Japanese joint functions
cut_practice_隅二方鎌継ぎ_on_coaxial_matched_timbers = cut_practice_diagonal_gooseneck_with_dadoes_splice_joint_on_coaxial_matched_timbers
cut_practice_sumi_niho_kama_tsugi_on_coaxial_matched_timbers = cut_practice_diagonal_gooseneck_with_dadoes_splice_joint_on_coaxial_matched_timbers
