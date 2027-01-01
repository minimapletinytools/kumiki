"""
Kumiki - Stacked mortise and tenon joints: one post tenoned through two crossing timbers
"""

from dataclasses import replace
from typing import Optional

from kumiki.timber import *
from kumiki.construction import *
from kumiki.rule import *
from kumiki.measuring import get_center_point_on_face_global
from ..cross.cross_lap_joint import cut_plain_cross_lap_house_joint
from .mortise_and_tenon_joints import (
    _tenon_height_index,
    cut_mortise_and_tenon_joint_on_plane_aligned_timbers,
)


def _distance_along_post(post: TimberLike, direction: Direction3D, timber: TimberLike, face: TimberFace) -> Numeric:
    """Return where the post's centerline crosses the plane of `face`, measured from the post's bottom
    along the unit vector `direction`."""
    normal = timber.get_face_direction_global(face)
    to_face = get_center_point_on_face_global(face, timber) - post.get_bottom_position_global()
    return safe_dot_product(to_face, normal) / safe_dot_product(direction, normal)


def cut_practice_stacked_mortise_and_tenon_joint_with_house_lap_on_plane_aligned_timbers(
    arrangement: CrossCapJointTimberArrangement,
    bottom_tenon_width_relative_to_joint: Numeric,
    bottom_tenon_height_relative_to_joint: Numeric,
    top_tenon_width_relative_to_joint: Numeric,
    top_tenon_height_relative_to_joint: Numeric,
    top_tenon_length: Optional[Numeric] = None,
    top_mortise_depth: Optional[Numeric] = None,
) -> Joint:
    """Cut a post tenoned through two timbers that cross on its end, the bottom one housing the top one.

    The tenon steps in where it leaves the bottom timber, and the top timber sits on that second
    shoulder and on the floor of the housing. The housing is as deep as the two timbers overlap.

    This is a compound joint of two mortise and tenon joints and a housed cross lap. It has no pegs. For
    draw bores, build the joint from its parts instead: `cut_mortise_and_tenon_joint_on_plane_aligned_timbers`
    with `peg_parameters` for each timber, `cut_plain_cross_lap_house_joint`, and `make_compound_joint`.

    "Bottom" is the timber nearer the post, whichever way the post points. Both tenons are centered on
    the post. Their widths are measured parallel to the plane of the post and the bottom timber, and
    their heights perpendicular to it.

    Args:
        arrangement: The post gets the tenons, cross_timber_1 is the bottom timber, and cross_timber_2
            the top timber. Must satisfy arrangement.check_plane_aligned().
        bottom_tenon_width_relative_to_joint: Width of the tenon in the bottom timber.
        bottom_tenon_height_relative_to_joint: Height of the tenon in the bottom timber.
        top_tenon_width_relative_to_joint: Width of the tenon in the top timber, at most the bottom one's.
        top_tenon_height_relative_to_joint: Height of the tenon in the top timber, at most the bottom one's.
        top_tenon_length: Length of the tenon in the top timber, from the second shoulder to the tip,
            along the post. None ends it at the far face of the top timber.
        top_mortise_depth: Depth of the top timber's mortise along the post. None cuts it right through.

    Returns:
        Joint whose cuttings hold each timber more than once, one for each part joint that cuts it.

    Raises:
        KumikiArrangementError: If the post is not plane-aligned with both timbers, the timbers don't
            meet, or cross_timber_1 is not the one nearer the post.
        AssertionError: If the top tenon is larger than the bottom one.
    """
    arrangement_check(arrangement.check_plane_aligned(), arrangement)
    arrangement_check(arrangement.check_timbers_intersect(), arrangement)
    assert (safe_compare(top_tenon_width_relative_to_joint - bottom_tenon_width_relative_to_joint, 0, Comparison.LE)
            and safe_compare(top_tenon_height_relative_to_joint - bottom_tenon_height_relative_to_joint, 0, Comparison.LE)), (
        "The tenon must not get larger in the top timber: its width and height must be at most the bottom tenon's"
    )

    post, post_end = arrangement.post_timber, arrangement.post_timber_end
    bottom, top = arrangement.cross_timber_1, arrangement.cross_timber_2
    post_direction_global = post.get_face_direction_global(post_end)

    bottom_exit_face = bottom.get_closest_oriented_long_face_from_global_direction(post_direction_global)
    top_exit_face = top.get_closest_oriented_long_face_from_global_direction(post_direction_global)
    bottom_shoulder, bottom_exit = (
        _distance_along_post(post, post_direction_global, bottom, face)
        for face in (bottom_exit_face.to.face().get_opposite_face(), bottom_exit_face.to.face()))
    top_shoulder, top_exit = (
        _distance_along_post(post, post_direction_global, top, face)
        for face in (top_exit_face.to.face().get_opposite_face(), top_exit_face.to.face()))
    if not safe_compare(top_shoulder - bottom_shoulder, 0, Comparison.GT):
        raise arrangement_error("cross_timber_1 must be nearer the post than cross_timber_2, which it houses", arrangement)
    if not safe_compare(bottom_exit - top_shoulder, 0, Comparison.GT):
        raise arrangement_error("cross_timber_1 must overlap cross_timber_2 along the post to house it", arrangement)

    if top_tenon_length is None:
        top_tenon_length = top_exit - top_shoulder
    full_tenon_length = top_shoulder - bottom_shoulder + top_tenon_length

    bottom_arrangement = ButtJointTimberArrangement(post, bottom, post_end)
    top_arrangement = ButtJointTimberArrangement(post, top, post_end)
    # The cutter sizes a tenon relative to its own two timbers, so the top one may need its sides swapped.
    top_tenon_sides = (top_tenon_width_relative_to_joint, top_tenon_height_relative_to_joint)
    if _tenon_height_index(top_arrangement) != _tenon_height_index(bottom_arrangement):
        top_tenon_sides = top_tenon_sides[::-1]

    # The bottom tenon runs the full length, and the top joint cuts it back past the second shoulder.
    bottom_joint = cut_mortise_and_tenon_joint_on_plane_aligned_timbers(
        bottom_arrangement,
        tenon_length=full_tenon_length,
        tenon_width_relative_to_joint=bottom_tenon_width_relative_to_joint,
        tenon_height_relative_to_joint=bottom_tenon_height_relative_to_joint)
    top_joint = cut_mortise_and_tenon_joint_on_plane_aligned_timbers(
        top_arrangement,
        tenon_length=top_tenon_length,
        tenon_width_relative_to_joint=top_tenon_sides[0],
        tenon_height_relative_to_joint=top_tenon_sides[1],
        mortise_depth=top_mortise_depth)
    house_joint = cut_plain_cross_lap_house_joint(
        CrossJointTimberArrangement(bottom, top, front_face_on_timber1=bottom_exit_face))

    # The top timber lifts off first, then the bottom one. The post can also leave both at once.
    lift_off = AssemblyFreedom.translation(
        post_direction_global, freed_after=max(top_tenon_length, bottom_exit - top_shoulder))

    def reassemble(joint: Joint, freedoms: dict[int, Optional[AssemblyFreedom]]) -> Joint:
        return replace(joint, cuttings={
            key: replace(cutting, assembly_freedom=freedoms.get(id(cutting.timber), cutting.assembly_freedom),
                         assembly_ordering=Ordering(0, 1 if cutting.timber is bottom else 0))
            for key, cutting in joint.cuttings.items()})

    return make_compound_joint([
        reassemble(bottom_joint, {}),
        reassemble(top_joint, {id(post): None, id(top): lift_off}),
        reassemble(house_joint, {id(bottom): None, id(top): None}),
    ], ticket=JointTicket(joint_type="stacked_mortise_and_tenon_with_house_lap"))
