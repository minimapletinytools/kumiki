"""
Kumiki - Blind housed dovetail joint (寄せ蟻枘仕口 / Yose Ari Hozo Shiguchi) construction functions
"""

from dataclasses import replace
from typing import List

from kumiki.timber import *
from kumiki.construction import *
from kumiki.rule import *
from kumiki.measuring import locate_face
from kumiki.user_warnings import warn_user
from kumiki.csg.print_clearance import with_print_clearance, with_print_clearance_on_contacts
from ..board.sliding_dovetail_joint import _SLIDING_DOVETAIL_FACES, _lateral_positive_dovetail_face


def cut_practice_blind_housed_dovetail_board_joint_on_plane_aligned_timbers(
    arrangement: ButtJointBoardArrangement,
    dovetail_small_width: Numeric,
    dovetail_angle: Numeric,
    dovetail_length: Numeric,
    dovetail_depth: Numeric,
    dovetail_lateral_offset: Numeric = scalar(0),
    dovetail_offset_from_top_face: Numeric = scalar(0),
    dovetail_housing_extra_length: Numeric = scalar(0),
    dovetail_taper_angle: Numeric = scalar(0),
) -> Joint:
    """
    Cut a blind housed dovetail (寄せ蟻枘仕口 / Yose Ari Hozo Shiguchi): the butt timber ends in a
    dovetail tenon that drops into an entry mortise in the receiving timber, then slides toward
    `arrangement.top_face_on_butt_timber` into a dovetail housing that holds it.

    The dovetail widens with depth into the receiving timber. Along the slide it starts
    dovetail_offset_from_top_face from the butt timber's top face; the entry mortise sits just
    behind it, as wide as the dovetail's wide face and as deep as the dovetail.

    Args:
        arrangement: Butt arrangement; top_face_on_butt_timber is required, and the face across
            the dovetail must be parallel to the receiving timber's entry face.
        dovetail_small_width: The width of the dovetail at its narrow side, the shoulder.
        dovetail_angle: The angle that each side of the dovetail leans outward. Must be >=0. 0 is perpendicular.
        dovetail_length: The length of the dovetail along the slide.
        dovetail_depth: The depth of the dovetail into the receiving timber.
        dovetail_lateral_offset: The offset of the dovetail from the butt timber's centerline, + is toward
            front_face_on_butt_timber when set.
        dovetail_offset_from_top_face: The distance from the butt timber's top face to the dovetail.
        dovetail_housing_extra_length: The length of the entry mortise beyond dovetail_length.
        dovetail_taper_angle: The angle that each side of the dovetail closes in toward the top face. The end
            away from the top face keeps the untapered size.

    Returns:
        Joint with both cut timbers.
    """
    butt_timber, receiving_timber = arrangement.butt_timber, arrangement.receiving_timber
    butt_face = arrangement.butt_timber_face
    top_face = arrangement.top_face_on_butt_timber
    if top_face is None:
        raise arrangement_error("top_face_on_butt_timber is required: the dovetail slides toward it", arrangement)
    lateral_face = arrangement.front_face_on_butt_timber or _lateral_positive_dovetail_face(butt_face, top_face)

    butt_dir = butt_timber.get_face_direction_global(butt_face)
    top_dir = butt_timber.get_face_direction_global(top_face)
    front_dir = butt_timber.get_face_direction_global(lateral_face)
    entry_face = receiving_timber.get_closest_oriented_face_from_global_direction(-butt_dir)
    shoulder = locate_face(receiving_timber, entry_face)
    depth_dir = -shoulder.normal
    arrangement_check(None if are_vectors_perpendicular(front_dir, depth_dir) else
                      "the butt timber's face across the dovetail must be parallel to the receiving timber's entry face", arrangement)
    slide_dir = safe_normalize_vector(top_dir - depth_dir * safe_dot_product(top_dir, depth_dir))
    # Right-handed profile frame: x lateral, y depth, z slide.
    lateral_dir = cross_product(depth_dir, slide_dir)
    if safe_dot_product(lateral_dir, front_dir) < 0:
        dovetail_lateral_offset = -dovetail_lateral_offset

    flare = dovetail_depth * tan(dovetail_angle)
    large_width = dovetail_small_width + 2 * flare
    lateral_size = butt_timber.get_size_in_face_normal_axis(lateral_face)
    # The butt timber's extent along the slide, measured on the shoulder.
    slide_size = butt_timber.get_size_in_face_normal_axis(top_face) / safe_dot_product(top_dir, slide_dir)
    entry_length = dovetail_length + dovetail_housing_extra_length

    arrangement_check(None if dovetail_small_width > 0 and dovetail_depth > 0 and dovetail_length > 0
                      else "dovetail_small_width, dovetail_depth and dovetail_length must be positive")
    arrangement_check(None if 0 <= dovetail_angle < pi / 2 else "dovetail_angle must be from 0 to under 90 degrees")
    arrangement_check(None if 0 <= dovetail_taper_angle < pi / 2 else "dovetail_taper_angle must be from 0 to under 90 degrees")
    arrangement_check(None if dovetail_housing_extra_length >= 0 and dovetail_offset_from_top_face >= 0
                      else "dovetail_housing_extra_length and dovetail_offset_from_top_face must not be negative")
    arrangement_check(None if dovetail_small_width > 2 * dovetail_length * tan(dovetail_taper_angle)
                      else "dovetail_taper_angle closes the dovetail to nothing before its end")
    arrangement_check(None if dovetail_depth < receiving_timber.get_size_in_face_normal_axis(entry_face)
                      else "dovetail_depth must be less than the receiving timber's thickness", arrangement)
    arrangement_check(None if Abs(dovetail_lateral_offset) + large_width / 2 <= lateral_size / 2
                      else "the dovetail's wide face must fit across the butt timber", arrangement)
    arrangement_check(None if dovetail_offset_from_top_face + dovetail_length <= slide_size
                      else "dovetail_offset_from_top_face + dovetail_length runs past the butt timber", arrangement)
    if dovetail_offset_from_top_face + dovetail_length + entry_length > slide_size:
        warn_user("blind housed dovetail: the entry mortise runs past the butt timber, so it shows when assembled")

    # Origin: on the shoulder, under the middle of the butt timber's top face. s runs along the slide.
    top_plane = locate_face(butt_timber, top_face)
    origin = top_plane.point + butt_dir * (
        safe_dot_product(shoulder.point - top_plane.point, depth_dir) / safe_dot_product(butt_dir, depth_dir))
    s_front = -dovetail_offset_from_top_face
    s_back = s_front - dovetail_length
    s_entry = s_back - entry_length
    orientation = Orientation(Matrix([
        [lateral_dir[0], depth_dir[0], slide_dir[0]],
        [lateral_dir[1], depth_dir[1], slide_dir[1]],
        [lateral_dir[2], depth_dir[2], slide_dir[2]],
    ]))

    half_small = dovetail_small_width / 2
    dovetail: CutCSG = ConvexPolygonExtrusion(
        points=[
            create_v2(dovetail_lateral_offset - half_small, scalar(0)),
            create_v2(dovetail_lateral_offset - half_small - flare, dovetail_depth),
            create_v2(dovetail_lateral_offset + half_small + flare, dovetail_depth),
            create_v2(dovetail_lateral_offset + half_small, scalar(0)),
        ],
        transform=Transform(position=origin, orientation=orientation),
        start_distance=s_back,
        end_distance=s_front,
        feature_overrides=_SLIDING_DOVETAIL_FACES,
        label=CutCSGLabel("dovetail"),
    )
    if not safe_zero_test(dovetail_taper_angle):
        # Each flank turns in about its line at the back of the dovetail.
        flanks: List[CutCSG] = []
        for sign in (1, -1):
            outward = lateral_dir * sign - depth_dir * tan(dovetail_angle) + slide_dir * tan(dovetail_taper_angle)
            on_flank = origin + lateral_dir * (dovetail_lateral_offset + sign * half_small) + slide_dir * s_back
            scale = safe_magnitude(outward)
            flanks.append(HalfSpace(normal=-outward / scale, offset=-safe_dot_product(outward, on_flank) / scale,
                                    label=CutCSGLabel("dovetail_taper_flank")))
        dovetail = Intersection(Intersection(dovetail, flanks[0]), flanks[1], label=CutCSGLabel("dovetail_tapered"))

    entry = RectangularPrism(
        size=create_v2(large_width, dovetail_depth),
        transform=Transform(position=origin + lateral_dir * dovetail_lateral_offset + depth_dir * (dovetail_depth / 2),
                            orientation=orientation),
        start_distance=s_entry,
        end_distance=s_back,
        label=CutCSGLabel("dovetail_entry_mortise"),
    )

    past_shoulder = HalfSpace(normal=depth_dir, offset=safe_dot_product(depth_dir, origin))
    butt_negative = Difference(past_shoulder, [dovetail], label=CutCSGLabel("dovetail_tenon_waste"))
    receiving_negative = SolidUnion([dovetail, entry], label=CutCSGLabel("dovetail_housing"))

    # An end is trimmed at the farthest of the dovetail's tip and the shoulder's edge.
    end_cut = None
    if butt_face in (TimberFace.TOP, TimberFace.BOTTOM):
        half_top = top_dir * (butt_timber.get_size_in_face_normal_axis(top_face) / 2)
        half_front = front_dir * (lateral_size / 2)
        center = top_plane.point - half_top
        reach = [origin + lateral_dir * (dovetail_lateral_offset + sign * large_width / 2) + depth_dir * dovetail_depth + slide_dir * s
                 for sign in (1, -1) for s in (s_back, s_front)]
        for corner in (center + a * half_top + b * half_front for a in (1, -1) for b in (1, -1)):
            reach.append(corner + butt_dir * (
                safe_dot_product(shoulder.point - corner, depth_dir) / safe_dot_product(butt_dir, depth_dir)))
        along = [safe_dot_product(point - butt_timber.get_bottom_position_global(), butt_timber.get_length_direction_global())
                 for point in reach]
        end_cut = max(along) if butt_face == TimberFace.TOP else min(along)

    butt_cutting = Cutting(
        timber=butt_timber,
        maybe_top_end_cut_distance_from_bottom=end_cut if butt_face == TimberFace.TOP else None,
        maybe_bottom_end_cut_distance_from_bottom=end_cut if butt_face == TimberFace.BOTTOM else None,
        negative_csg=adopt_csg(None, butt_timber.transform, butt_negative),
        label=CutCSGLabel("blind_housed_dovetail_tenon_cut"),
    )
    receiving_cutting = Cutting(
        timber=receiving_timber,
        negative_csg=adopt_csg(None, receiving_timber.transform, receiving_negative),
        label=CutCSGLabel("blind_housed_dovetail_housing_cut"),
    )

    return with_print_clearance_on_contacts(Joint(
        cuttings={
            butt_timber.ticket.path: butt_cutting,
            receiving_timber.ticket.path: with_print_clearance(receiving_cutting),
        },
        ticket=JointTicket(joint_type="blind_housed_dovetail"),
        jointAccessories={},
        # The dovetail slides back into the entry mortise, then lifts out of it.
        assembly=assembly_in_slides(butt_timber.ticket.path, butt_timber, butt_timber.ticket.path,
                                    [(-slide_dir, dovetail_length), (-depth_dir, dovetail_depth)]),
    ))


def cut_practice_blind_housed_dovetail_joint_on_plane_aligned_timbers(
    arrangement: ButtJointTimberArrangement,
    dovetail_small_width: Numeric,
    dovetail_angle: Numeric,
    dovetail_length: Numeric,
    dovetail_depth: Numeric,
    dovetail_lateral_offset: Numeric = scalar(0),
    dovetail_offset_from_top_face: Numeric = scalar(0),
    dovetail_housing_extra_length: Numeric = scalar(0),
    dovetail_taper_angle: Numeric = scalar(0),
) -> Joint:
    """
    Cut a blind housed dovetail (寄せ蟻枘仕口 / Yose Ari Hozo Shiguchi) on the end of a butt timber.

    The same joint as `cut_practice_blind_housed_dovetail_board_joint_on_plane_aligned_timbers`.
    An unset front_face_on_butt_timber is the long face parallel
    to the plane both timbers lie in, and an unset top_face_on_butt_timber is front.rotate_right().

    [![Blind housed dovetail](../../../assets/joint-drawings/yose-ari.svg)](../../../assets/joint-drawings/yose-ari.svg)

    Args:
        arrangement: Butt arrangement; the timbers must be plane aligned.
        dovetail_small_width: The width of the dovetail at its narrow side, the shoulder.
        dovetail_angle: The angle that each side of the dovetail leans outward. Must be >=0. 0 is perpendicular.
        dovetail_length: The length of the dovetail along the slide.
        dovetail_depth: The depth of the dovetail into the receiving timber.
        dovetail_lateral_offset: The offset of the dovetail from the butt timber's centerline, + is toward
            front_face_on_butt_timber.
        dovetail_offset_from_top_face: The distance from the butt timber's top face to the dovetail.
        dovetail_housing_extra_length: The length of the entry mortise beyond dovetail_length.
        dovetail_taper_angle: The angle that each side of the dovetail closes in toward the top face. The end
            away from the top face keeps the untapered size.

    Returns:
        Joint with both cut timbers.
    """
    arrangement_check(arrangement.check_plane_aligned(), arrangement)
    front = arrangement.front_face_on_butt_timber
    if front is None:
        front = arrangement.butt_timber.get_closest_oriented_long_face_from_global_direction(
            arrangement.compute_normalized_timber_cross_product())
    top = arrangement.top_face_on_butt_timber or front.rotate_right()
    return cut_practice_blind_housed_dovetail_board_joint_on_plane_aligned_timbers(
        replace(arrangement, front_face_on_butt_timber=front, top_face_on_butt_timber=top).to_board_arrangement(),
        dovetail_small_width=dovetail_small_width,
        dovetail_angle=dovetail_angle,
        dovetail_length=dovetail_length,
        dovetail_depth=dovetail_depth,
        dovetail_lateral_offset=dovetail_lateral_offset,
        dovetail_offset_from_top_face=dovetail_offset_from_top_face,
        dovetail_housing_extra_length=dovetail_housing_extra_length,
        dovetail_taper_angle=dovetail_taper_angle,
    )


# Aliases for Japanese joint functions
cut_practice_寄せ蟻枘仕口_joint_on_plane_aligned_timbers = cut_practice_blind_housed_dovetail_joint_on_plane_aligned_timbers
cut_practice_yose_ari_hozo_shiguchi_joint_on_plane_aligned_timbers = cut_practice_blind_housed_dovetail_joint_on_plane_aligned_timbers
