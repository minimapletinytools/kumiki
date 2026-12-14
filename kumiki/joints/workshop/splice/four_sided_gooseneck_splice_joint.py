"""
Kumiki - Four-sided gooseneck splice joint (Shiho Kama Tsugi) construction function
"""

from typing import List, Sequence, Tuple

from kumiki.timber import *
from kumiki.construction import *
from kumiki.rule import *
from ..shavings.shavings import draw_gooseneck_polygon, extrude_profile_obliquely
from ..shavings.relief import warn_if_arrangement_timbers_imperfect
from kumiki.csg.print_clearance import with_print_clearance, with_print_clearance_on_contacts


_FACE_SIGNS = {
    TimberFace.RIGHT: (1, 0),
    TimberFace.LEFT: (-1, 0),
    TimberFace.FRONT: (0, 1),
    TimberFace.BACK: (0, -1),
}


def cut_practice_four_sided_gooseneck_with_dadoes_splice_joint_on_coaxial_matched_timbers(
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
    Cut a four-sided gooseneck splice (四方鎌継ぎ / Shiho Kama Tsugi): a gooseneck shows on every
    face, and the timbers slide together across the diagonal of the cross-section.

    Timber1 carries two gooseneck bars past its shoulder. One runs straight from the middle of
    `arrangement.front_face_on_timber1` (FRONT if None) to the middle of
    `arrangement.top_face_on_timber1` (front.rotate_right() if None), the other from the middle of
    the face opposite the front to the middle of the face opposite the top. Both run along the
    slide direction, so each face shows one gooseneck.

    [![Four-sided gooseneck splice, both cut ends](../../../assets/joint-drawings/shiho-kama-tsugi.svg)](../../../assets/joint-drawings/shiho-kama-tsugi.svg)

    The widths are as seen on the front face and the face opposite it. On timbers that are not
    square the other two faces show them scaled by front depth / top depth.

    Dadoes, when both dado arguments are positive, stand on timber1 at all four long edges,
    `dado_depth` past the shoulder: a slab through the centerline along the slide direction, reaching
    the two edges the bars pass between, and a wedge outside each bar at the other two. Each shows
    `dado_width` wide at its edge on the front face and the face opposite it.

    Args:
        arrangement: Splice arrangement; the timbers must be coaxial and matched. Timber1 carries
            the goosenecks. front_face_on_timber1 and top_face_on_timber1, when set, must be adjacent.
        gooseneck_length: Distance along the timbers from the shoulder to the goosenecks' tips.
        timber1_shoulder_position_from_timber1_end: Distance from timber1's end inward to the
            shoulder; at least gooseneck_length.
        gooseneck_small_width: Width of the neck, and of the head at its tip.
        gooseneck_large_width: Width of the head where it meets the neck.
        gooseneck_head_length: Length of the head, back from the tip.
        dado_depth: Distance the dadoes stand past the shoulder. 0 for no dadoes.
        dado_width: Width of each dado at its long edge. 0 for no dadoes.

    Returns:
        Joint with both cut timbers.
    """
    arrangement_check(arrangement.check_coaxial_and_matched(), arrangement)
    L = gooseneck_length
    S = timber1_shoulder_position_from_timber1_end
    top_face = arrangement.top_face_on_timber1 or (arrangement.front_face_on_timber1 or TimberLongFace.FRONT).rotate_right()
    half_top = arrangement.timber1.get_size_in_face_normal_axis(top_face.to.face()) / scalar(2)
    has_dado = dado_depth > 0 and dado_width > 0

    arrangement_check(None if gooseneck_small_width > 0 else "gooseneck_small_width must be positive")
    arrangement_check(None if gooseneck_large_width > gooseneck_small_width
                      else "gooseneck_large_width must be greater than gooseneck_small_width")
    arrangement_check(None if 0 < gooseneck_head_length < L
                      else "gooseneck_head_length must be positive and smaller than gooseneck_length")
    arrangement_check(None if gooseneck_large_width < scalar(2) * half_top
                      else "gooseneck_large_width must be smaller than the front face's width")
    arrangement_check(None if S >= L else
                      "timber1_shoulder_position_from_timber1_end must be at least gooseneck_length, or the goosenecks run past timber1's end")
    arrangement_check(None if dado_depth >= 0 and dado_width >= 0 else "dado_depth and dado_width must not be negative")
    if has_dado:
        arrangement_check(None if dado_depth <= L else "dado_depth must be at most gooseneck_length")
        arrangement_check(None if dado_width <= half_top - gooseneck_large_width / scalar(2)
                          else "dado_width must leave the goosenecks whole: at most half the front face's width less half of gooseneck_large_width")

    gooseneck_profile = draw_gooseneck_polygon(L, gooseneck_small_width, gooseneck_large_width, gooseneck_head_length)
    dado_profiles: List[Tuple[List[List[V2]], int, str]] = []
    if has_dado:
        def about_edge(x) -> List[List[V2]]:
            """Return a rectangle reaching `dado_width` either side of the long edge at `x` on the face."""
            return [[create_v2(x - dado_width, scalar(0)), create_v2(x + dado_width, scalar(0)),
                     create_v2(x + dado_width, dado_depth), create_v2(x - dado_width, dado_depth)]]

        # The slab between the bars, then the wedge outside each bar.
        dado_profiles = [(about_edge(-half_top), 1, "center_dado"), (about_edge(half_top), 1, "corner_dado"),
                         (about_edge(-half_top), -1, "corner_dado")]
    return cut_four_sided_profile_splice(arrangement, "gooseneck", gooseneck_profile, L, S, dado_profiles)


def cut_four_sided_profile_splice(
    arrangement: SpliceJointTimberArrangement,
    name: str,
    profile: List[List[V2]],
    L: Numeric,
    S: Numeric,
    more_profiles: Sequence[Tuple[List[List[V2]], int, str]] = (),
) -> Joint:
    """
    Cut a splice whose tongue `profile` shows on every face: two bars of it past timber1's shoulder,
    swept across the diagonal of the cross-section, as in the four-sided gooseneck.

    Args:
        name: What the tongue is, for the labels: "gooseneck" makes `gooseneck`, `gooseneck_waste`,
            `four_sided_gooseneck_cut` and the joint type `four_sided_gooseneck_splice`.
        profile: The tongue as convex polygons, x across the front face from its middle and y along
            the timbers from the shoulder.
        L: Length of the tongue past the shoulder.
        S: Distance from timber1's end inward to the shoulder.
        more_profiles: (profile, face, label) for whatever else timber1 keeps past the shoulder,
            drawn on the front face (+1) or the one opposite (-1).
    """
    arrangement_check(arrangement.check_coaxial_and_matched(), arrangement)
    warn_if_arrangement_timbers_imperfect(arrangement)
    timber1 = arrangement.timber1
    timber2 = arrangement.timber2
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
    slide_local = top_local * half_top - front_local * half_front
    shoulder_center_local = create_v3(scalar(0), scalar(0), z_shoulder)

    def swept(drawn: List[List[V2]], face_sign, label: str) -> CutCSG:
        """Return `drawn`, a profile drawn on the front face (+1) or its opposite (-1) from the shoulder, swept along the slide."""
        return extrude_profile_obliquely(
            drawn, shoulder_center_local + front_local * half_front * face_sign,
            top_local, u_local, slide_local, label=CutCSGLabel(label),
        )

    kept_by_timber1: List[CutCSG] = [swept(profile, 1, name), swept(profile, -1, name)]
    kept_by_timber1 += [swept(drawn, face_sign, label) for drawn, face_sign, label in more_profiles]

    past_shoulder = HalfSpace(normal=u_local, offset=u_sign * z_shoulder)
    timber1_negative_local = Difference(past_shoulder, kept_by_timber1, label=CutCSGLabel(f"{name}_waste"))
    # Print clearance: timber2's sockets are the holes.
    timber2_negative_in_timber1_local = SolidUnion(
        [HalfSpace(normal=-u_local, offset=-u_sign * z_shoulder)] + [with_print_clearance(kept) for kept in kept_by_timber1],
        label=CutCSGLabel(f"{name}_socket"),
    )
    timber2_negative_local = adopt_csg(timber1.transform, timber2.transform, timber2_negative_in_timber1_local)

    u_dir = timber1.get_face_direction_global(arrangement.timber1_end)
    slide_global = timber1.transform.orientation.matrix * slide_local
    slide_length = scalar(2) * sqrt(half_front * half_front + half_top * half_top)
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
        label=CutCSGLabel(f"four_sided_{name}_cut"),
        assembly_freedom=AssemblyFreedom.bidirectional_translation(slide_global, freed_after=slide_length),
    )
    timber2_cut = Cutting(
        timber=timber2,
        maybe_top_end_cut_distance_from_bottom=timber2_end_distance_from_bottom if arrangement.timber2_end == TimberEnd.TOP else None,
        maybe_bottom_end_cut_distance_from_bottom=timber2_end_distance_from_bottom if arrangement.timber2_end == TimberEnd.BOTTOM else None,
        negative_csg=timber2_negative_local,
        label=CutCSGLabel(f"four_sided_{name}_cut"),
        assembly_freedom=AssemblyFreedom.bidirectional_translation(slide_global, freed_after=slide_length),
    )

    return with_print_clearance_on_contacts(Joint(
        cuttings={timber1.ticket.path: timber1_cut, timber2.ticket.path: timber2_cut},
        ticket=JointTicket(joint_type=f"four_sided_{name}_splice"),
        jointAccessories={},
    ))


# Aliases for Japanese joint functions
cut_practice_四方鎌継ぎ_on_coaxial_matched_timbers = cut_practice_four_sided_gooseneck_with_dadoes_splice_joint_on_coaxial_matched_timbers
cut_practice_shiho_kama_tsugi_on_coaxial_matched_timbers = cut_practice_four_sided_gooseneck_with_dadoes_splice_joint_on_coaxial_matched_timbers
