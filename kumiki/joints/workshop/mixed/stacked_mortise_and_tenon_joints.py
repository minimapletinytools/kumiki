"""
Kumiki - Stacked mortise and tenon joints: one post tenoned through two crossing timbers
"""

from dataclasses import dataclass, replace
from typing import Optional

from kumiki.timber import *
from kumiki.construction import *
from kumiki.rule import *
from kumiki.measuring import get_center_point_on_face_global
from ..shavings.relief import ButtJointScribeReliefConfig
from ..cross.cross_lap_joint import cut_plain_cross_lap_house_joint, cut_simple_cog_cross_lap_joint
from .mortise_and_tenon_joints import (
    InsetShoulderReliefStyle,
    _tenon_height_index,
    cut_mortise_and_tenon_joint_on_plane_aligned_timbers,
)


@dataclass(frozen=True)
class _Stack:
    """Where the post's centerline enters and leaves the bottom and top timbers, as distances from the
    post's bottom position along `post_direction_global`, and the faces it leaves through."""
    post_direction_global: Direction3D
    bottom_exit_face: TimberLongFace
    top_exit_face: TimberLongFace
    bottom_entry: Numeric
    bottom_exit: Numeric
    top_entry: Numeric
    top_exit: Numeric


def _locate_stack(arrangement: CrossCapJointTimberArrangement) -> _Stack:
    """Return where the post meets its two timbers. Raise KumikiArrangementError unless cross_timber_1 is
    the one nearer the post and the two overlap along it."""
    post = arrangement.post_timber
    direction = post.get_face_direction_global(arrangement.post_timber_end)

    def span(timber: TimberLike) -> tuple[TimberLongFace, Numeric, Numeric]:
        exit_face = timber.get_closest_oriented_long_face_from_global_direction(direction)

        def along_post(face: TimberFace) -> Numeric:
            normal = timber.get_face_direction_global(face)
            to_face = get_center_point_on_face_global(face, timber) - post.get_bottom_position_global()
            return safe_dot_product(to_face, normal) / safe_dot_product(direction, normal)

        face = exit_face.to.face()
        return exit_face, along_post(face.get_opposite_face()), along_post(face)

    bottom_exit_face, bottom_entry, bottom_exit = span(arrangement.cross_timber_1)
    top_exit_face, top_entry, top_exit = span(arrangement.cross_timber_2)
    if not safe_compare(top_entry - bottom_entry, 0, Comparison.GT):
        raise arrangement_error("cross_timber_1 must be nearer the post than cross_timber_2", arrangement)
    if not safe_compare(bottom_exit - top_entry, 0, Comparison.GT):
        raise arrangement_error("cross_timber_1 must overlap cross_timber_2 along the post", arrangement)
    return _Stack(direction, bottom_exit_face, top_exit_face, bottom_entry, bottom_exit, top_entry, top_exit)


@dataclass(frozen=True)
class _SteppedTenon:
    """Sizes and centers of the two tenons in the post's local cross section, (x toward RIGHT, y toward
    FRONT), and which of those axes the bottom tenon's height is along."""
    bottom_size_post_local: V2
    bottom_position_post_local: V2
    top_size_post_local: V2
    top_position_post_local: V2
    bottom_height_index: int


def _lay_out_stepped_tenon(
    arrangement: CrossCapJointTimberArrangement,
    bottom_width: Numeric,
    bottom_height: Numeric,
    top_height: Numeric,
    top_width: Optional[Numeric],
    bottom_position: V2,
    top_position_relative_to_bottom: V2,
) -> _SteppedTenon:
    """Return the two tenons, each sized relative to its own timber. `top_width` None uses `bottom_height`.
    Raise AssertionError if the top tenon's cross section reaches outside the bottom one's."""
    def height_index_in(timber: TimberLike) -> int:
        return _tenon_height_index(ButtJointTimberArrangement(arrangement.post_timber, timber, arrangement.post_timber_end))

    def post_local(width: Numeric, height: Numeric, height_index: int) -> V2:
        return create_v2(width, height) if height_index == 1 else create_v2(height, width)

    height_index = height_index_in(arrangement.cross_timber_1)
    bottom_size = post_local(bottom_width, bottom_height, height_index)
    top_size = post_local(bottom_height if top_width is None else top_width, top_height,
                          height_index_in(arrangement.cross_timber_2))
    for axis, name in ((0, "x"), (1, "y")):
        reach = Abs(top_position_relative_to_bottom[axis]) + top_size[axis] / 2
        assert safe_compare(reach - bottom_size[axis] / 2, 0, Comparison.LE), (
            f"The top tenon must stay within the bottom tenon's cross section: along the post's {name} axis it "
            f"reaches {float(reach):.4f} from the bottom tenon's center, which is {float(bottom_size[axis]):.4f} wide"
        )
    return _SteppedTenon(bottom_size, bottom_position, top_size, bottom_position + top_position_relative_to_bottom, height_index)


def _cut_stack(
    arrangement: CrossCapJointTimberArrangement,
    stack: _Stack,
    tenon: _SteppedTenon,
    step: Numeric,
    top_tenon_length: Optional[Numeric],
    top_mortise_depth: Optional[Numeric],
    lap_joint: Joint,
    joint_type: str,
) -> Joint:
    """Return the compound of the two mortise and tenons and `lap_joint`. `step` is where the tenon steps
    in, as a distance like those in `stack`; `lap_joint` must clear the top timber up to there."""
    post, post_end = arrangement.post_timber, arrangement.post_timber_end
    bottom, top = arrangement.cross_timber_1, arrangement.cross_timber_2
    bottom_arrangement = ButtJointTimberArrangement(post, bottom, post_end)
    top_arrangement = ButtJointTimberArrangement(post, top, post_end)
    if top_tenon_length is None:
        top_tenon_length = stack.top_exit - step
    full_tenon_length = step - stack.bottom_entry + top_tenon_length

    def sides(butt: ButtJointTimberArrangement, size_post_local: V2) -> tuple[Numeric, Numeric]:
        """Return (width, height) relative to the joint in `butt`."""
        height_index = _tenon_height_index(butt)
        return size_post_local[1 - height_index], size_post_local[height_index]

    bottom_width, bottom_height = sides(bottom_arrangement, tenon.bottom_size_post_local)
    top_width, top_height = sides(top_arrangement, tenon.top_size_post_local)

    # The bottom tenon runs the full length, and the top joint cuts it back past the step.
    bottom_joint = cut_mortise_and_tenon_joint_on_plane_aligned_timbers(
        bottom_arrangement,
        tenon_length=full_tenon_length,
        tenon_width_relative_to_joint=bottom_width,
        tenon_height_relative_to_joint=bottom_height,
        mortise_depth=step - stack.bottom_entry,
        tenon_position=tenon.bottom_position_post_local)
    inset = (step - stack.top_entry) * safe_dot_product(
        stack.post_direction_global, top.get_face_direction_global(stack.top_exit_face))
    # Past the top timber's entry face, `lap_joint` has already cleared it.
    is_inset = not safe_zero_test(inset)
    top_joint = cut_mortise_and_tenon_joint_on_plane_aligned_timbers(
        top_arrangement,
        tenon_length=top_tenon_length,
        tenon_width_relative_to_joint=top_width,
        tenon_height_relative_to_joint=top_height,
        mortise_depth=top_mortise_depth,
        tenon_position=tenon.top_position_post_local,
        mortise_shoulder_inset=inset if is_inset else scalar(0),
        relief=None if is_inset else ButtJointScribeReliefConfig.butt_timber(),
        inset_shoulder_relief_style=InsetShoulderReliefStyle.NoRelief if is_inset else None)

    # The top timber lifts off first, then the bottom one. The post can also leave both at once.
    lift_off = AssemblyFreedom.translation(
        stack.post_direction_global, freed_after=max(step + top_tenon_length, stack.bottom_exit) - stack.top_entry)

    def reassemble(joint: Joint, freedoms: dict[int, Optional[AssemblyFreedom]]) -> Joint:
        return replace(joint, cuttings={
            key: replace(cutting, assembly_freedom=freedoms.get(id(cutting.timber), cutting.assembly_freedom),
                         assembly_ordering=Ordering(0, 1 if cutting.timber is bottom else 0))
            for key, cutting in joint.cuttings.items()})

    return make_compound_joint([
        reassemble(bottom_joint, {}),
        reassemble(top_joint, {id(post): None, id(top): lift_off}),
        reassemble(lap_joint, {id(bottom): None, id(top): None}),
    ], ticket=JointTicket(joint_type=joint_type))


def cut_practice_stacked_mortise_and_tenon_joint_with_house_lap_on_plane_aligned_timbers(
    arrangement: CrossCapJointTimberArrangement,
    bottom_tenon_width_relative_to_timber1_in_joint: Numeric,
    bottom_tenon_height_relative_to_timber1_in_joint: Numeric,
    top_tenon_height_relative_to_timber2_in_joint: Numeric,
    top_tenon_width_relative_to_timber2_in_joint: Optional[Numeric] = None,
    top_tenon_length: Optional[Numeric] = None,
    top_mortise_depth: Optional[Numeric] = None,
    bottom_tenon_position: V2 = create_v2(0, 0),
    top_tenon_position_relative_to_bottom_tenon_position: V2 = create_v2(0, 0),
) -> Joint:
    """Cut a post tenoned through two timbers that cross on its end, the bottom one housing the top one.

    The tenon steps in at the floor of the housing, and the top timber sits on that step and on the floor.
    The housing is as deep as the two timbers overlap.

    This is a compound joint of two mortise and tenon joints and a housed cross lap. It has no pegs. For
    draw bores, build the joint from its parts instead: `cut_mortise_and_tenon_joint_on_plane_aligned_timbers`
    with `peg_parameters` for each timber, `cut_plain_cross_lap_house_joint`, and `make_compound_joint`.

    "Bottom" is the timber nearer the post, whichever way the post points.

    Each tenon is sized relative to the timber it is in: the bottom one to timber1 (cross_timber_1), and
    the top one to timber2 (cross_timber_2). A width is along that timber's length, and a height across it.
    As the timbers cross, the top tenon's width is in the same direction as the bottom tenon's height. On a
    leaning post they are measured square to the post: a width parallel to the plane of the post and that
    timber, and a height perpendicular to that plane.

    Args:
        arrangement: The post gets the tenons, cross_timber_1 is the bottom timber, and cross_timber_2
            the top timber. Each must be plane-aligned with the post, but they need not be with each other.
        bottom_tenon_width_relative_to_timber1_in_joint: Size along the bottom timber's length of the tenon in the
            bottom timber.
        bottom_tenon_height_relative_to_timber1_in_joint: Size across the bottom timber of the tenon in the bottom
            timber.
        top_tenon_height_relative_to_timber2_in_joint: Size across the top timber of the tenon in the top timber.
        top_tenon_width_relative_to_timber2_in_joint: Size along the top timber's length of the tenon in the top
            timber. None uses bottom_tenon_height_relative_to_timber1_in_joint, so those faces run straight up.
        top_tenon_length: Length of the tenon in the top timber, from the step to the tip, along the
            post. None ends it at the far face of the top timber.
        top_mortise_depth: Depth of the top timber's mortise along the post, from the step. None cuts it
            right through.
        bottom_tenon_position: Center of the bottom tenon in the post's local cross section, +x toward its
            RIGHT face and +y toward its FRONT face, from its centerline. (0, 0) centers it on the post.
        top_tenon_position_relative_to_bottom_tenon_position: Center of the top tenon from the center of
            the bottom one, along the same axes. (0, 0) centers it on the bottom tenon.

    Returns:
        Joint whose cuttings hold each timber more than once, one for each part joint that cuts it.

    Raises:
        KumikiArrangementError: If the post is not plane-aligned with both timbers, the timbers don't
            meet, or cross_timber_1 is not the one nearer the post.
        AssertionError: If the top tenon's cross section reaches outside the bottom tenon's.
    """
    arrangement_check(arrangement.check_cross_timbers_plane_aligned_with_post(), arrangement)
    arrangement_check(arrangement.check_timbers_intersect(), arrangement)
    stack = _locate_stack(arrangement)
    tenon = _lay_out_stepped_tenon(
        arrangement, bottom_tenon_width_relative_to_timber1_in_joint, bottom_tenon_height_relative_to_timber1_in_joint,
        top_tenon_height_relative_to_timber2_in_joint, top_tenon_width_relative_to_timber2_in_joint,
        bottom_tenon_position, top_tenon_position_relative_to_bottom_tenon_position)
    lap_joint = cut_plain_cross_lap_house_joint(CrossJointTimberArrangement(
        arrangement.cross_timber_1, arrangement.cross_timber_2, front_face_on_timber1=stack.bottom_exit_face))
    return _cut_stack(arrangement, stack, tenon, stack.top_entry, top_tenon_length, top_mortise_depth,
                      lap_joint, "stacked_mortise_and_tenon_with_house_lap")


def cut_practice_stacked_mortise_and_tenon_joint_with_cog_lap_on_face_aligned_timbers(
    arrangement: CrossCapJointTimberArrangement,
    top_timber_mouth_width: Numeric,
    bottom_tenon_width_relative_to_timber1_in_joint: Numeric,
    bottom_tenon_height_relative_to_timber1_in_joint: Numeric,
    top_tenon_height_relative_to_timber2_in_joint: Numeric,
    top_tenon_width_relative_to_timber2_in_joint: Optional[Numeric] = None,
    top_tenon_length: Optional[Numeric] = None,
    top_mortise_depth: Optional[Numeric] = None,
    bottom_tenon_position: V2 = create_v2(0, 0),
    top_tenon_position_relative_to_bottom_tenon_position: V2 = create_v2(0, 0),
) -> Joint:
    """Cut a post tenoned through two timbers that cross on its end and are cogged together (渡腮二重枘仕口 /
    Watari Ago Niju Hozo Shiguchi).

    The top timber has a mouth in its underside, narrower than the bottom timber. The bottom timber is
    notched on both sides, leaving a cog in the middle that fills the mouth. The tenon runs up through the
    cog and steps in at its top, which is the bottom timber's own face. The mouth is as deep as the two
    timbers overlap.

    This is a compound joint of two mortise and tenon joints and a cog lap. It has no pegs. For draw
    bores, build the joint from its parts instead: `cut_mortise_and_tenon_joint_on_plane_aligned_timbers` with
    `peg_parameters` for each timber, `cut_simple_cog_cross_lap_joint`, and `make_compound_joint`.

    "Bottom" is the timber nearer the post, whichever way the post points.

    Each tenon is sized relative to the timber it is in: the bottom one to timber1 (cross_timber_1), and
    the top one to timber2 (cross_timber_2). A width is along that timber's length, and a height across it.
    As the timbers cross, the top tenon's width is in the same direction as the bottom tenon's height.

    Args:
        arrangement: The post gets the tenons, cross_timber_1 is the bottom timber, which gets the cog, and
            cross_timber_2 the top timber, which gets the mouth. The three must be face-aligned and square
            to each other.
        top_timber_mouth_width: Width of the mouth along the top timber's length, which is the width of the
            cog across the bottom timber. Centered on the bottom timber's centerline.
        bottom_tenon_width_relative_to_timber1_in_joint: Size along the bottom timber's length of the tenon in the
            bottom timber.
        bottom_tenon_height_relative_to_timber1_in_joint: Size across the bottom timber of the tenon in the bottom
            timber. It must fit inside the cog.
        top_tenon_height_relative_to_timber2_in_joint: Size across the top timber of the tenon in the top timber.
        top_tenon_width_relative_to_timber2_in_joint: Size along the top timber's length of the tenon in the top
            timber. None uses bottom_tenon_height_relative_to_timber1_in_joint, so those faces run straight up.
        top_tenon_length: Length of the tenon in the top timber, from the step to the tip, along the
            post. None ends it at the far face of the top timber.
        top_mortise_depth: Depth of the top timber's mortise along the post, from the step. None cuts it
            right through.
        bottom_tenon_position: Center of the bottom tenon in the post's local cross section, +x toward its
            RIGHT face and +y toward its FRONT face, from its centerline. (0, 0) centers it on the post.
        top_tenon_position_relative_to_bottom_tenon_position: Center of the top tenon from the center of
            the bottom one, along the same axes. (0, 0) centers it on the bottom tenon.

    Returns:
        Joint whose cuttings hold each timber more than once, one for each part joint that cuts it.

    Raises:
        KumikiArrangementError: If the timbers are not face-aligned and square to each other, don't meet, or
            cross_timber_1 is not the one nearer the post.
        AssertionError: If the top tenon's cross section reaches outside the bottom tenon's, the bottom
            tenon is not inside the cog, the mouth leaves nothing of the top timber above it, or
            top_timber_mouth_width is not in (0, the bottom timber's width].
    """
    arrangement_check(arrangement.check_face_aligned_and_orthogonal(), arrangement)
    arrangement_check(arrangement.check_timbers_intersect(), arrangement)
    stack = _locate_stack(arrangement)
    assert safe_compare(stack.top_exit - stack.bottom_exit, 0, Comparison.GT), (
        "The mouth must leave wood above it: cross_timber_2 must reach past cross_timber_1 along the post"
    )
    tenon = _lay_out_stepped_tenon(
        arrangement, bottom_tenon_width_relative_to_timber1_in_joint, bottom_tenon_height_relative_to_timber1_in_joint,
        top_tenon_height_relative_to_timber2_in_joint, top_tenon_width_relative_to_timber2_in_joint,
        bottom_tenon_position, top_tenon_position_relative_to_bottom_tenon_position)

    post, bottom = arrangement.post_timber, arrangement.cross_timber_1
    across_global = arrangement.cross_timber_2.get_length_direction_global()
    center_global = post.transform.local_to_global(
        create_v3(tenon.bottom_position_post_local[0], tenon.bottom_position_post_local[1], 0))
    off_center = Abs(safe_dot_product(center_global - bottom.get_bottom_position_global(), across_global))
    reach = off_center + tenon.bottom_size_post_local[tenon.bottom_height_index] / 2
    assert safe_compare(reach - top_timber_mouth_width / 2, 0, Comparison.LT), (
        f"The bottom tenon must be inside the cog: across the bottom timber it reaches {float(reach):.4f} from "
        f"the centerline, and the cog {float(top_timber_mouth_width / 2):.4f}"
    )

    lap_joint = cut_simple_cog_cross_lap_joint(
        CrossJointTimberArrangement(
            arrangement.cross_timber_2, bottom,
            front_face_on_timber1=stack.top_exit_face.to.face().get_opposite_face().to.long_face()),
        timber_1_mouth_width=top_timber_mouth_width)
    return _cut_stack(arrangement, stack, tenon, stack.bottom_exit, top_tenon_length, top_mortise_depth,
                      lap_joint, "stacked_mortise_and_tenon_with_cog_lap")


# Aliases for Japanese joint functions
cut_practice_渡腮二重枘仕口_joint_on_face_aligned_timbers = cut_practice_stacked_mortise_and_tenon_joint_with_cog_lap_on_face_aligned_timbers
cut_practice_watari_ago_niju_hozo_shiguchi_joint_on_face_aligned_timbers = cut_practice_stacked_mortise_and_tenon_joint_with_cog_lap_on_face_aligned_timbers
