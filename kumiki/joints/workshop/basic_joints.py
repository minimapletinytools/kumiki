"""
Kumiki - Basic joint construction functions

Convenience wrappers (cut_basic_* and cut_basic_plain_*) that call the underlying
joint functions with sensible default sizing. Use these for quick prototyping; for
full control over dimensions and parameters, call the underlying cut_plain_*,
cut_mortise_and_tenon_*, or cut_lapped_* functions directly.
"""

from kumiki.construction import arrangement_check, arrangement_error
import warnings
from dataclasses import replace
from typing import Optional, List, Tuple, Union, cast
from typing_extensions import deprecated
from kumiki.timber import *
from kumiki.rule import *
from kumiki.user_warnings import warn_user
from .corner import (
    cut_uniform_finger_corner_joint,
    cut_practice_simplified_rice_dumping_joint,
    cut_plain_miter_joint,
    cut_plain_miter_joint_on_face_aligned_timbers,
    cut_tongue_and_fork_corner_joint_on_plane_aligned_timbers,
    cut_mitered_and_keyed_lap_joint_on_plane_aligned_timbers,
)
from .butt import (
    cut_plain_butt_joint,
    cut_plain_butt_joint_on_face_aligned_timbers,
    cut_tongue_and_fork_butt_joint_on_plane_aligned_timbers,
    cut_dropin_dovetail_butt_joint_on_face_aligned_timbers,
    cut_practice_blind_housed_dovetail_joint_on_plane_aligned_timbers,
    cut_dropin_housed_butt_joint_on_face_aligned_timbers,
    cut_wedged_half_dovetail_joint_on_face_aligned_timbers as cut_wedged_half_dovetail_mortise_and_tenon_joint_on_face_aligned_timbers,
    cut_splined_opposing_double_butt_joint_on_face_aligned_timbers,
    cut_nuki_end_joint_on_face_aligned_timbers,
    StubbyMiniTenon,
)
from .mixed import (
    cut_mortise_and_tenon_joint_on_face_aligned_timbers,
    cut_practice_tusked_mortise_and_tenon_joint_on_plane_aligned_timbers,
    TuskParameters,
)
from .splice import (
    SpliceLapStubTenonParameters,
    cut_uniform_finger_splice_joint_on_coaxial_matched_timbers,
    cut_plain_butt_splice_joint_on_aligned_timbers,
    cut_plain_splice_lap_joint_on_aligned_timbers,
    cut_lapped_gooseneck_joint_on_aligned_timbers,
    cut_half_lapped_stub_tenoned_dovetail_joint_on_face_aligned_timbers,
    cut_rebated_oblique_and_dadoed_scarf_joint_on_parallel_and_face_aligned_timbers,
    cut_half_blind_tenoned_dadoed_rabbeted_scarf_joint_on_aligned_timbers,
    cut_practice_four_face_oblique_scarf_joint_on_coaxial_matched_timbers,
    cut_practice_double_faced_halved_rebated_and_oblique_scarf_joint_on_coaxial_matched_timbers,
    cut_practice_four_sided_gooseneck_with_dadoes_splice_joint_on_coaxial_matched_timbers,
    cut_practice_four_sided_dovetail_splice_joint_on_coaxial_matched_timbers,
    cut_plus_shaped_stub_mortise_and_tenon_splice_joint_on_coaxial_matched_timbers,
    cut_practice_x_shaped_dadoed_scarf_joint_on_coaxial_matched_timbers,
    cut_practice_diagonal_gooseneck_with_dadoes_splice_joint_on_coaxial_matched_timbers,
    cut_practice_blind_dadoed_and_rebated_scarf_joint_on_parallel_and_face_aligned_timbers,
    cut_practice_L_shaped_dadoed_and_rebated_scarf_joint_on_coaxial_matched_timbers,
    cut_practice_stub_tenoned_scarf_joint_on_aligned_timbers,
)
from .cross import (
    cut_plain_cross_lap_joint,
    cut_plain_cross_lap_house_joint,
    cut_practice_nuki_joint_on_plane_aligned_timbers,
    NukiWedgeParameters,
)
from kumiki.construction import (
    ButtJointTimberArrangement,
    SpliceJointTimberArrangement,
    CornerJointTimberArrangement,
    TriCornerArrangement,
    CrossJointTimberArrangement,
    DoubleButtJointTimberArrangement,
)
from .shavings.build_a_butt import SimplePegParameters, DovetailTenonWedgeAccessoryParameters

from kumiki.construction import ButtJointBoardArrangement

# ============================================================================
# Plain Joint Wrappers
# ============================================================================

def cut_basic_practice_simplified_rice_dumping_joint(arrangement: TriCornerArrangement) -> Joint:
    """Size cheeks and tenon widths from the narrowest timber across the rail plane.

    The shallower rail limits the rail inset and tenon thickness.

    [![Rice dumpling joint](../../../assets/joint-drawings/rice-dumpling.svg)](../../../assets/joint-drawings/rice-dumpling.svg)
    """
    post, rail, receiver = arrangement.timber1, arrangement.timber2, arrangement.timber3
    width = min(*post.size,
                rail.get_size_in_direction_3d(receiver.get_length_direction_global()),
                receiver.get_size_in_direction_3d(rail.get_length_direction_global()))
    post_axis = post.get_length_direction_global()
    depth = min(width, rail.get_size_in_direction_3d(post_axis), receiver.get_size_in_direction_3d(post_axis))
    return cut_practice_simplified_rice_dumping_joint(
        arrangement, timber1_miter_thickness=width / 8,
        timber_1_tenon_distance_from_outer_faces=width / 4,
        timber_2_tenon_distance_from_outer_face=depth * 5 / 16,
        tenon_size=create_v2(width / 4, depth * 3 / 16),
    )


def _square_finger_count(span: Numeric, thickness: Numeric) -> int:
    """Return the rounded number of thickness-wide fingers, with at least one per member."""
    if span <= 0 or thickness <= 0:
        raise ValueError("Finger joints require positive stock dimensions")
    return max(2, int(span / thickness + scalar(1, 2)))


def cut_basic_finger_corner_joint(arrangement: CornerJointTimberArrangement) -> Joint:
    """Cut a box corner with equal fingers roughly as wide as the boards' average thickness.

    [![Box corner](../../../assets/joint-drawings/finger-corner.svg)](../../../assets/joint-drawings/finger-corner.svg)
    """
    first, second = arrangement.timber1, arrangement.timber2
    first_face = first.get_closest_oriented_long_face_from_global_direction(second.get_length_direction_global())
    second_face = second.get_closest_oriented_long_face_from_global_direction(first.get_length_direction_global())
    span = first.get_size_in_face_normal_axis(first_face.rotate_right())
    thickness = (first.get_size_in_face_normal_axis(first_face) + second.get_size_in_face_normal_axis(second_face)) / 2
    return cut_uniform_finger_corner_joint(arrangement, finger_count=_square_finger_count(span, thickness))


def cut_basic_finger_splice_joint(
    arrangement: SpliceJointTimberArrangement, *, splice_point: Optional[V3] = None,
    joint_center_relative_to_timber1_end: Optional[Numeric] = None,
) -> Joint:
    """Cut a tapered splice with fingers about one board thickness wide and twice that width long.

    Measure finger width halfway along the overlap. Start from the specified front face,
    or lay out across the wider section axis. joint_center_relative_to_timber1_end sets the overlap
    center in from timber1's end; splice_point is deprecated.

    [![Tapered finger splice](../../../assets/joint-drawings/finger-splice.svg)](../../../assets/joint-drawings/finger-splice.svg)

    Args:
        arrangement: Matching timbers end to end.
        splice_point: Deprecated: use joint_center_relative_to_timber1_end instead. A global point level
            with the center of the overlap.
        joint_center_relative_to_timber1_end: The distance from timber1's end inward to the center of the
            overlap. If None, the overlap is centered between the two joined ends.
    """
    first = arrangement.timber1
    face = arrangement.front_face_on_timber1
    if face is None:
        face = TimberLongFace.RIGHT if first.size[0] > first.size[1] else TimberLongFace.FRONT
        arrangement = replace(arrangement, front_face_on_timber1=face)
    span = first.get_size_in_face_normal_axis(face)
    count = _square_finger_count(span, first.get_size_in_face_normal_axis(face.rotate_right()))
    return cut_uniform_finger_splice_joint_on_coaxial_matched_timbers(arrangement, finger_length=2 * span / count, finger_count=count,
        splice_point=splice_point,
        joint_center_relative_to_timber1_end=joint_center_relative_to_timber1_end)


def cut_basic_plain_miter_joint(arrangement: CornerJointTimberArrangement) -> Joint:
    """
    Creates a miter joint between two timbers, cutting each end at half the angle between them.

    Convenience wrapper with no additional sizing logic. See `cut_plain_miter_joint` for details.

    [![Angled miter](../../../assets/joint-drawings/angled-miter.svg)](../../../assets/joint-drawings/angled-miter.svg)

    Args:
        arrangement: Corner joint arrangement specifying the two timbers and their ends.

    Returns:
        Joint object containing the two CutTimbers.
    """
    return cut_plain_miter_joint(arrangement)


def cut_basic_plain_miter_joint_on_face_aligned_timbers(arrangement: CornerJointTimberArrangement) -> Joint:
    """
    Creates a miter joint between two face-aligned timbers meeting at a 90-degree corner.

    Timbers must be orthogonal. Convenience wrapper; see
    `cut_plain_miter_joint_on_face_aligned_timbers` for details.

    [![Miter](../../../assets/joint-drawings/angled-miter.svg)](../../../assets/joint-drawings/angled-miter.svg)

    Args:
        arrangement: Corner joint arrangement. Timbers must be face-aligned and orthogonal.

    Returns:
        Joint object containing the two CutTimbers.
    """
    error = arrangement.check_face_aligned_and_orthogonal()
    assert error is None, error
    return cut_plain_miter_joint_on_face_aligned_timbers(arrangement)


def cut_basic_tongue_and_fork_corner_joint_on_plane_aligned_timbers(
    arrangement: CornerJointTimberArrangement,
    tongue_thickness: Optional[Numeric] = None,
    tongue_position: Numeric = scalar(0),
) -> Joint:
    """
    Creates a tongue-and-fork corner joint (corner bridle style).

    Convenience wrapper around `cut_tongue_and_fork_corner_joint_on_plane_aligned_timbers`. Timbers must be plane-aligned
    and non-parallel.

    The basic pattern uses 4 × 5 in stock with a centered tongue. Stock thickness in the
    drawing is measured normal to the plane of the corner. Each fork cheek takes half the
    thickness left after cutting the slot.

    [![Tongue thickness and the cheek of its mating fork](../../../assets/joint-drawings/tongue-and-fork.svg)](../../../assets/joint-drawings/tongue-and-fork.svg)

    Args:
        arrangement: Corner joint arrangement where timber1 is tongue and timber2 is fork.
        tongue_thickness: Tongue thickness along shared plane normal. None defaults to 1/3
            of tongue timber dimension in that axis.
        tongue_position: Offset of tongue center from centerline in shared plane normal axis.

    Returns:
        Joint object containing both cut timbers.
    """
    error = arrangement.check_plane_aligned()
    assert error is None, error
    return cut_tongue_and_fork_corner_joint_on_plane_aligned_timbers(
        arrangement=arrangement,
        tongue_thickness=tongue_thickness,
        tongue_position=tongue_position,
    )


def cut_basic_tongue_and_fork_joint_on_plane_aligned_timbers(
    arrangement: CornerJointTimberArrangement,
    tongue_thickness: Optional[Numeric] = None,
    tongue_position: Numeric = scalar(0),
) -> Joint:
    """Compatibility alias for `cut_basic_tongue_and_fork_corner_joint_on_plane_aligned_timbers`.

    [![Tongue and fork](../../../assets/joint-drawings/tongue-and-fork.svg)](../../../assets/joint-drawings/tongue-and-fork.svg)

    Args:
        arrangement: Plane-aligned timbers. timber1 gets the tongue and timber2 gets the fork.
        tongue_thickness: The thickness of the tongue, perpendicular to the plane of the corner. If None,
            a third of timber1's size that way.
        tongue_position: The offset of the tongue's center from timber1's centerline, the same way.
    """
    return cut_basic_tongue_and_fork_corner_joint_on_plane_aligned_timbers(
        arrangement=arrangement,
        tongue_thickness=tongue_thickness,
        tongue_position=tongue_position,
    )


def cut_basic_tongue_and_fork_butt_joint_on_plane_aligned_timbers(
    arrangement: ButtJointTimberArrangement,
    tongue_thickness: Optional[Numeric] = None,
    tongue_position: Numeric = scalar(0),
    shoulder_inset: Numeric = scalar(0),
) -> Joint:
    """
    Creates a tongue-and-fork butt joint.

    Convenience wrapper around `cut_tongue_and_fork_butt_joint_on_plane_aligned_timbers`. Timbers must be
    plane-aligned and non-parallel. The receiving (tongue) timber is not end-cut.

    [![Tongue-and-fork butt](../../../assets/joint-drawings/fork-butt.svg)](../../../assets/joint-drawings/fork-butt.svg)

    Args:
        arrangement: Butt arrangement where butt_timber is fork and receiving_timber is tongue.
        tongue_thickness: Tongue thickness along shared plane normal. None defaults to 1/3
            of tongue timber dimension in that axis.
        tongue_position: Offset of tongue center from centerline in shared plane normal axis.
        shoulder_inset: Distance from receiving timber entry face to shoulder plane.

    Returns:
        Joint object containing both cut timbers.
    """
    error = arrangement.check_plane_aligned()
    assert error is None, error
    return cut_tongue_and_fork_butt_joint_on_plane_aligned_timbers(
        arrangement=arrangement,
        tongue_thickness=tongue_thickness,
        tongue_position=tongue_position,
        shoulder_inset=shoulder_inset,
    )


def cut_basic_plain_butt_joint(arrangement: ButtJointTimberArrangement) -> Joint:
    """
    Creates a butt joint where the butt timber is cut flush with the receiving timber's face.

    The butt timber's end is cut along the plane of the best-matching long face of the
    receiving timber. Works at any non-parallel angle. The receiving timber is not cut.
    Convenience wrapper; see `cut_plain_butt_joint` for details.

    [![Angled butt joint](../../../assets/joint-drawings/angled-butt.svg)](../../../assets/joint-drawings/angled-butt.svg)

    Args:
        arrangement: Butt joint arrangement with butt_timber, receiving_timber, butt_timber_end.

    Returns:
        Joint object containing the cut butt timber and uncut receiving timber.
    """
    return cut_plain_butt_joint(arrangement)


def cut_basic_plain_butt_joint_on_face_aligned_timbers(arrangement: ButtJointTimberArrangement) -> Joint:
    """
    Creates a butt joint where the butt timber is cut flush with the receiving timber's face.

    The receiving timber is not cut. Convenience wrapper; see
    `cut_plain_butt_joint_on_face_aligned_timbers` for details.

    [![Butt joint](../../../assets/joint-drawings/angled-butt.svg)](../../../assets/joint-drawings/angled-butt.svg)

    Args:
        arrangement: Butt joint arrangement. Timbers must be face-aligned and orthogonal.

    Returns:
        Joint object containing the cut butt timber and uncut receiving timber.
    """
    error = arrangement.check_face_aligned_and_orthogonal()
    assert error is None, error
    return cut_plain_butt_joint_on_face_aligned_timbers(arrangement)


def cut_basic_plain_butt_splice_joint_on_aligned_timbers(arrangement: SpliceJointTimberArrangement) -> Joint:
    """
    Creates a plain butt splice joint between two parallel timbers cut at a shared plane.

    Convenience wrapper with no additional sizing logic. See
    `cut_plain_butt_splice_joint_on_aligned_timbers` for details.

    [![Butt splice](../../../assets/joint-drawings/butt-splice.svg)](../../../assets/joint-drawings/butt-splice.svg)

    Args:
        arrangement: Splice joint arrangement. Timbers must be face-aligned with parallel axes.

    Returns:
        Joint object containing the two CutTimbers.
    """
    error = arrangement.check_face_aligned_and_parallel_axis()
    assert error is None, error
    return cut_plain_butt_splice_joint_on_aligned_timbers(arrangement)


@deprecated("Use cut_basic_plain_cross_lap_joint instead")
def cut_basic_plain_cross_lap_joint_on_face_aligned_timbers(arrangement: CrossJointTimberArrangement) -> Joint:
    """Forward to the general basic cross lap.

    [![Cross lap](../../../assets/joint-drawings/cross-lap.svg)](../../../assets/joint-drawings/cross-lap.svg)
    """
    return cut_basic_plain_cross_lap_joint(arrangement)


@deprecated("Use cut_basic_plain_cross_lap_house_joint instead")
def cut_basic_plain_house_joint_on_face_aligned_timbers(arrangement: CrossJointTimberArrangement) -> Joint:
    """Forward to the general basic housing.

    [![Cross lap house](../../../assets/joint-drawings/cross-lap-house.svg)](../../../assets/joint-drawings/cross-lap-house.svg)
    """
    return cut_basic_plain_cross_lap_house_joint(arrangement)


def cut_basic_splined_opposing_double_butt_joint_on_face_aligned_timbers(
    arrangement: DoubleButtJointTimberArrangement,
    slot_facing_end_on_receiving_timber: TimberEnd,
) -> Joint:
    """
    Creates a splined opposing double butt joint with default sizing and a default peg.

    This basic wrapper always enables pegs and uses a default peg recipe:
    - one square peg
    - distance from shoulder = 30 mm
    - lateral offset = 0
    - peg size = 15 mm

    [![Splined opposing double butt](../../../assets/joint-drawings/splined-double-butt.svg)](../../../assets/joint-drawings/splined-double-butt.svg)

    Args:
        arrangement: Double butt joint arrangement with butt_timber_1, butt_timber_2,
            receiving_timber, butt_timber_1_end, butt_timber_2_end.
        slot_facing_end_on_receiving_timber: Receiving-timber end that the slot faces.

    Returns:
        Joint containing all three cut timbers and spline/peg accessories.
    """
    return cut_splined_opposing_double_butt_joint_on_face_aligned_timbers(
        **_basic_splined_opposing_double_butt_sizes(arrangement, slot_facing_end_on_receiving_timber),
    )


def cut_basic_splined_opposing_double_butt_joint_on_face_aligned_timbers_with_stubby_tenons(
    arrangement: DoubleButtJointTimberArrangement,
    slot_facing_end_on_receiving_timber: TimberEnd,
    stubby_tenon_length: Optional[Numeric] = None,
) -> Joint:
    """
    Creates a splined opposing double butt joint as the basic one does, with three stubby tenons on each
    butt timber, each in a mortise in the receiving timber:

    - one in line with the spline, on its far side from the slot's opening, as wide as the spline and
      half as deep as the timber left there, centred in it;
    - one on each side of the spline, centred between it and the timber's edge, half that gap wide
      and half the slot's depth deep, centred on the spline's depth.

    [![Splined joint with stub tenons](../../../assets/joint-drawings/splined-stub-tenons.svg)](../../../assets/joint-drawings/splined-stub-tenons.svg)

    Args:
        arrangement: Double butt joint arrangement, as for the basic joint.
        slot_facing_end_on_receiving_timber: Receiving-timber end that the slot faces.
        stubby_tenon_length: How far the tenons reach past the shoulder; None for each as long as it is wide
            (the smaller side of its cross-section).

    Returns:
        Joint containing all three cut timbers and spline/peg accessories.
    """
    sizes = _basic_splined_opposing_double_butt_sizes(arrangement, slot_facing_end_on_receiving_timber)
    tenons = basic_stubby_mini_tenons(arrangement, slot_facing_end_on_receiving_timber, stubby_tenon_length)
    return cut_splined_opposing_double_butt_joint_on_face_aligned_timbers(**sizes, timber1_stubby_mini_tenons=tenons)


def basic_stubby_mini_tenons(
    arrangement: DoubleButtJointTimberArrangement,
    slot_facing_end_on_receiving_timber: TimberEnd,
    stubby_tenon_length: Optional[Numeric] = None,
) -> List[StubbyMiniTenon]:
    """Return the three stubby tenons on butt_timber_1 that
    cut_basic_splined_opposing_double_butt_joint_on_face_aligned_timbers_with_stubby_tenons cuts, beside
    the basic joint's spline; `stubby_tenon_length` None for each as long as it is wide."""
    sizes = _basic_splined_opposing_double_butt_sizes(arrangement, slot_facing_end_on_receiving_timber)
    butt_timber_1 = sizes["arrangement"].butt_timber_1
    receiving_timber = sizes["arrangement"].receiving_timber
    slot_thickness, slot_depth = sizes["slot_thickness"], sizes["slot_depth"]

    # Across the butt timber's end: t along the joint plane's normal, d along the slot's depth, from the
    # timber's centerline toward the slot's open face.
    slot_direction = receiving_timber.get_face_direction_global(slot_facing_end_on_receiving_timber)
    across = safe_normalize_vector(cross_product(butt_timber_1.get_length_direction_global(),
                                                 receiving_timber.get_length_direction_global()))
    width_t = butt_timber_1.get_size_in_direction_3d(across)
    depth_d = butt_timber_1.get_size_in_direction_3d(slot_direction)
    right = butt_timber_1.get_face_direction_global(TimberFace.RIGHT)
    front = butt_timber_1.get_face_direction_global(TimberFace.FRONT)
    t_is_x = are_vectors_parallel(across, right)

    def tenon(t: Numeric, d: Numeric, size_t: Numeric, size_d: Numeric) -> StubbyMiniTenon:
        offset = across * t + slot_direction * d
        return StubbyMiniTenon(
            position=create_v2(safe_dot_product(offset, right), safe_dot_product(offset, front)),
            size=create_v2(size_t, size_d) if t_is_x else create_v2(size_d, size_t),
            length=stubby_tenon_length if stubby_tenon_length is not None else min(size_t, size_d),
        )

    beyond_spline = depth_d - slot_depth            # the timber past the slot's bottom
    gap = (width_t - slot_thickness) / scalar(2)    # between the spline and each edge
    spline_middle_d = depth_d / scalar(2) - slot_depth / scalar(2)
    return [
        tenon(scalar(0), -depth_d / scalar(2) + beyond_spline / scalar(2), slot_thickness, beyond_spline / scalar(2)),
        tenon(slot_thickness / scalar(2) + gap / scalar(2), spline_middle_d, gap / scalar(2), slot_depth / scalar(2)),
        tenon(-(slot_thickness / scalar(2) + gap / scalar(2)), spline_middle_d, gap / scalar(2), slot_depth / scalar(2)),
    ]


def _basic_splined_opposing_double_butt_sizes(
    arrangement: DoubleButtJointTimberArrangement,
    slot_facing_end_on_receiving_timber: TimberEnd,
) -> dict:
    """Return the basic splined opposing double butt joint's arguments: its spline sized from the timbers, and one peg."""
    # Ensure peg entry direction is defined. If unset, choose the butt-1 long face whose
    # normal is closest to the joint-plane normal so drilling is perpendicular to the joint plane.
    arrangement_with_peg_face = arrangement
    if arrangement.front_face_on_butt_timber_1 is None:
        butt_1_len = arrangement.butt_timber_1.get_length_direction_global()
        receiving_len = arrangement.receiving_timber.get_length_direction_global()
        joint_plane_normal = safe_normalize_vector(cross_product(butt_1_len, receiving_len))
        peg_face = arrangement.butt_timber_1.get_closest_oriented_long_face_from_global_direction(
            joint_plane_normal
        )
        arrangement_with_peg_face = replace(
            arrangement,
            front_face_on_butt_timber_1=peg_face,
        )

    default_peg_parameters = SimplePegParameters(
        shape=PegShape.SQUARE,
        peg_positions=[(mm(30), scalar(0))],
        size=mm(15),
    )

    butt_timber_1 = arrangement_with_peg_face.butt_timber_1
    receiving_timber = arrangement_with_peg_face.receiving_timber

    butt_length_direction_global = butt_timber_1.get_length_direction_global()
    receiving_length_direction_global = receiving_timber.get_length_direction_global()
    slot_direction_global = receiving_timber.get_face_direction_global(
        slot_facing_end_on_receiving_timber
    )
    joint_plane_normal_global = safe_normalize_vector(
        cross_product(butt_length_direction_global, receiving_length_direction_global)
    )

    slot_face_on_butt_1 = butt_timber_1.get_closest_oriented_long_face_from_global_direction(
        slot_direction_global
    )

    slot_thickness = receiving_timber.get_size_in_direction_3d(
        joint_plane_normal_global
    ) / scalar(3)
    slot_depth = butt_timber_1.get_size_in_face_normal_axis(slot_face_on_butt_1) / scalar(2)
    spline_length = receiving_timber.get_size_in_direction_3d(
        butt_length_direction_global
    ) * scalar(4)

    return dict(
        arrangement=arrangement_with_peg_face,
        slot_thickness=slot_thickness,
        slot_depth=slot_depth,
        spline_length=spline_length,
        slot_facing_end_on_receiving_timber=slot_facing_end_on_receiving_timber,
        spline_extra_depth=None,
        slot_symmetric_extra_length=mm(3),
        shoulder_symmetric_inset=scalar(0),
        slot_lateral_offset=scalar(0),
        peg_parameters=default_peg_parameters,
    )


def cut_basic_plain_splice_lap_joint_on_aligned_timbers(
    arrangement: SpliceJointTimberArrangement,
) -> Joint:
    """
    Creates a splice lap joint between two parallel timbers with default half-lap sizing.

    The lap length and shoulder position are derived from the timber face dimension indicated
    by `arrangement.front_face_on_timber1` (defaults to FRONT if None).
    For full control over dimensions, use `cut_plain_splice_lap_joint_on_aligned_timbers` directly.

    [![Splice lap](../../../assets/joint-drawings/splice-lap.svg)](../../../assets/joint-drawings/splice-lap.svg)

    Args:
        arrangement: Splice joint arrangement. Timbers must be face-aligned with parallel axes.
                     `front_face_on_timber1` specifies the lap cut face on timber1.

    Returns:
        Joint object containing the two CutTimbers with lap cuts.
    """
    error = arrangement.check_face_aligned_and_parallel_axis()
    assert error is None, error
    lap_face = arrangement.front_face_on_timber1 if arrangement.front_face_on_timber1 is not None else TimberLongFace.FRONT
    lap_length = arrangement.timber1.get_size_in_face_normal_axis(lap_face)
    return cut_plain_splice_lap_joint_on_aligned_timbers(
        arrangement,
        lap_length,
        # The lap ends at timber1's end.
        joint_center_relative_to_timber1_end=lap_length / scalar(2),
    )


def cut_basic_rebated_oblique_and_dadoed_scarf_joint_on_parallel_and_face_aligned_timbers(
    arrangement: SpliceJointTimberArrangement,
) -> Joint:
    """
    Creates a rebated oblique and dadoed scarf joint (金輪継ぎ / Kanawa Tsugi)
    with default proportions.

    Timber width is timber1's dimension normal to front_face_on_timber1.rotate_right().
    Rebated shoulder depth, dado depth, and stub tenon width are 1/5 of that
    width. The scarf is 4 times that width between its tips, 3.6 times shoulder to shoulder. Dado height is left to its default. An unset front face defaults
    to FRONT.

    [![Kanawa-tsugi scarf, dado and stub tenon with the joint center located on timber 1](../../../assets/joint-drawings/kanawa-tsugi.svg)](../../../assets/joint-drawings/kanawa-tsugi.svg)

    Args:
        arrangement: Splice joint timber arrangement. Timbers must be face-aligned with parallel axes.

    Returns:
        Joint object containing the two CutTimbers.
    """
    error = arrangement.check_face_aligned_and_parallel_axis()
    assert error is None, error

    front_face = (
        arrangement.front_face_on_timber1
        if arrangement.front_face_on_timber1 is not None
        else TimberLongFace.FRONT
    )
    if arrangement.front_face_on_timber1 is None:
        arrangement = replace(arrangement, front_face_on_timber1=front_face)

    timber_width = arrangement.timber1.get_size_in_face_normal_axis(front_face.rotate_right())
    rebated_shoulder_depth = timber_width * scalar(1, 5)
    dado_depth = timber_width * scalar(1, 5)
    scarf_length = timber_width * scalar(4) - scalar(2) * dado_depth
    stub_tenon_width = timber_width * scalar(1, 5)

    return cut_rebated_oblique_and_dadoed_scarf_joint_on_parallel_and_face_aligned_timbers(
        arrangement=arrangement,
        rebated_shoulder_depth=rebated_shoulder_depth,
        scarf_length=scarf_length,
        dado_depth=dado_depth,
        stub_tenons=SpliceLapStubTenonParameters.single_stub_tenon(stub_tenon_width),
    )


def cut_basic_practice_four_face_oblique_scarf_joint_on_coaxial_matched_timbers(
    arrangement: SpliceJointTimberArrangement,
) -> Joint:
    """
    Creates a four-face oblique scarf (四方いすか継ぎ / Shiho Isuka Tsugi) with default proportions.

    The scarf is 3 times timber1's larger side, centered on timber1's end.

    [![Four-face oblique scarf](../../../assets/joint-drawings/shiho-isuka-tsugi.svg)](../../../assets/joint-drawings/shiho-isuka-tsugi.svg)

    Args:
        arrangement: Splice joint arrangement. Timbers must be coaxial and matched.

    Returns:
        Joint object containing the two CutTimbers.
    """
    scarf_length = max(arrangement.timber1.size[0], arrangement.timber1.size[1]) * scalar(3)
    return cut_practice_four_face_oblique_scarf_joint_on_coaxial_matched_timbers(
        arrangement, scarf_length=scarf_length,
    )


cut_basic_shiho_isuka_tsugi = deprecated("use cut_basic_practice_shiho_isuka_tsugi_on_coaxial_matched_timbers instead")(cut_basic_practice_four_face_oblique_scarf_joint_on_coaxial_matched_timbers)
cut_basic_practice_四方いすか継ぎ_on_coaxial_matched_timbers = cut_basic_practice_four_face_oblique_scarf_joint_on_coaxial_matched_timbers
cut_basic_practice_shiho_isuka_tsugi_on_coaxial_matched_timbers = cut_basic_practice_four_face_oblique_scarf_joint_on_coaxial_matched_timbers
cut_basic_四方いすか継ぎ = deprecated("use cut_basic_practice_四方いすか継ぎ_on_coaxial_matched_timbers instead")(cut_basic_practice_four_face_oblique_scarf_joint_on_coaxial_matched_timbers)


def cut_basic_practice_double_faced_halved_rebated_and_oblique_scarf_joint_on_coaxial_matched_timbers(
    arrangement: SpliceJointTimberArrangement,
) -> Joint:
    """
    Creates a double-faced halved, rebated and oblique scarf (いすか継ぎ / Isuka Tsugi) with default proportions.

    The scarf is 3 times timber1's larger side, centered on timber1's end.

    [![Double-faced halved oblique scarf](../../../assets/joint-drawings/isuka-tsugi.svg)](../../../assets/joint-drawings/isuka-tsugi.svg)

    Args:
        arrangement: Splice joint arrangement. Timbers must be coaxial and matched.

    Returns:
        Joint object containing the two CutTimbers.
    """
    scarf_length = max(arrangement.timber1.size[0], arrangement.timber1.size[1]) * scalar(3)
    return cut_practice_double_faced_halved_rebated_and_oblique_scarf_joint_on_coaxial_matched_timbers(
        arrangement, scarf_length=scarf_length,
    )


cut_basic_practice_いすか継ぎ_on_coaxial_matched_timbers = cut_basic_practice_double_faced_halved_rebated_and_oblique_scarf_joint_on_coaxial_matched_timbers
cut_basic_practice_isuka_tsugi_on_coaxial_matched_timbers = cut_basic_practice_double_faced_halved_rebated_and_oblique_scarf_joint_on_coaxial_matched_timbers


def cut_basic_practice_four_sided_gooseneck_with_dadoes_splice_joint_on_coaxial_matched_timbers(
    arrangement: SpliceJointTimberArrangement,
) -> Joint:
    """
    Creates a four-sided gooseneck splice (四方鎌継ぎ / Shiho Kama Tsugi) with default proportions and no dadoes.

    The goosenecks are 2 times the front face's width long with their tips at timber1's end. The
    neck is 1/4 of that width, the head 1/2 of it wide and 1/3 of the gooseneck long.

    [![Four-sided gooseneck splice](../../../assets/joint-drawings/shiho-kama-tsugi.svg)](../../../assets/joint-drawings/shiho-kama-tsugi.svg)

    Args:
        arrangement: Splice joint arrangement. Timbers must be coaxial and matched.

    Returns:
        Joint object containing the two CutTimbers.
    """
    front_face = arrangement.front_face_on_timber1 or TimberLongFace.FRONT
    top_face = arrangement.top_face_on_timber1 or front_face.rotate_right()
    face_width = arrangement.timber1.get_size_in_face_normal_axis(top_face.to.face())
    gooseneck_length = face_width * scalar(2)
    return cut_practice_four_sided_gooseneck_with_dadoes_splice_joint_on_coaxial_matched_timbers(
        arrangement,
        gooseneck_length=gooseneck_length,
        timber1_shoulder_position_from_timber1_end=gooseneck_length,
        gooseneck_small_width=face_width / scalar(4),
        gooseneck_large_width=face_width / scalar(2),
        gooseneck_head_length=gooseneck_length / scalar(3),
    )


cut_basic_practice_四方鎌継ぎ_on_coaxial_matched_timbers = cut_basic_practice_four_sided_gooseneck_with_dadoes_splice_joint_on_coaxial_matched_timbers
cut_basic_practice_shiho_kama_tsugi_on_coaxial_matched_timbers = cut_basic_practice_four_sided_gooseneck_with_dadoes_splice_joint_on_coaxial_matched_timbers


def cut_basic_practice_four_sided_dovetail_splice_joint_on_coaxial_matched_timbers(
    arrangement: SpliceJointTimberArrangement,
) -> Joint:
    """
    Creates a four-sided dovetail splice (四方蟻継ぎ / Shiho Ari Tsugi) with default proportions.

    The dovetails are as long as the front face is wide, with their tips at timber1's end. Each is
    1/4 of that width at the shoulder, its sides sloping 1 in 6 to 7/12 of the width at its tip.

    [![Four-sided dovetail splice](../../../assets/joint-drawings/shiho-ari-tsugi.svg)](../../../assets/joint-drawings/shiho-ari-tsugi.svg)

    Args:
        arrangement: Splice joint arrangement. Timbers must be coaxial and matched.

    Returns:
        Joint object containing the two CutTimbers.
    """
    front_face = arrangement.front_face_on_timber1 or TimberLongFace.FRONT
    top_face = arrangement.top_face_on_timber1 or front_face.rotate_right()
    face_width = arrangement.timber1.get_size_in_face_normal_axis(top_face.to.face())
    return cut_practice_four_sided_dovetail_splice_joint_on_coaxial_matched_timbers(
        arrangement,
        dovetail_small_width=face_width / scalar(4),
        dovetail_angle=atan(scalar(1, 6)),
        dovetail_length=face_width,
        timber1_shoulder_position_from_timber1_end=face_width,
    )


cut_basic_practice_四方蟻継ぎ_on_coaxial_matched_timbers = cut_basic_practice_four_sided_dovetail_splice_joint_on_coaxial_matched_timbers
cut_basic_practice_shiho_ari_tsugi_on_coaxial_matched_timbers = cut_basic_practice_four_sided_dovetail_splice_joint_on_coaxial_matched_timbers


def cut_basic_plus_shaped_stub_mortise_and_tenon_splice_joint_on_coaxial_matched_timbers(
    arrangement: SpliceJointTimberArrangement,
) -> Joint:
    """
    Creates a plus-shaped stub mortise and tenon splice (目違い継ぎ / Mechigai Tsugi) with default proportions.

    The + is centered. Each stub is 1/3 of the face it shows on wide, and the tenon is half the
    smaller face's width long with its tip at timber1's end.

    [![Plus-shaped stub tenon splice](../../../assets/joint-drawings/mechigai-tsugi.svg)](../../../assets/joint-drawings/mechigai-tsugi.svg)

    Args:
        arrangement: Splice joint arrangement. Timbers must be coaxial and matched.

    Returns:
        Joint object containing the two CutTimbers.
    """
    front_face = arrangement.front_face_on_timber1 or TimberLongFace.FRONT
    top_face = arrangement.top_face_on_timber1 or front_face.rotate_right()
    front_size = arrangement.timber1.get_size_in_face_normal_axis(front_face.to.face())
    top_size = arrangement.timber1.get_size_in_face_normal_axis(top_face.to.face())
    return cut_plus_shaped_stub_mortise_and_tenon_splice_joint_on_coaxial_matched_timbers(
        arrangement,
        depth=min(front_size, top_size) / scalar(2),
        stub_width=(top_size / scalar(3), front_size / scalar(3)),
    )


cut_basic_目違い継ぎ_on_coaxial_matched_timbers = cut_basic_plus_shaped_stub_mortise_and_tenon_splice_joint_on_coaxial_matched_timbers
cut_basic_mechigai_tsugi_on_coaxial_matched_timbers = cut_basic_plus_shaped_stub_mortise_and_tenon_splice_joint_on_coaxial_matched_timbers


def cut_basic_practice_x_shaped_dadoed_scarf_joint_on_coaxial_matched_timbers(
    arrangement: SpliceJointTimberArrangement,
) -> Joint:
    """
    Creates an X-shaped dadoed scarf (貝の口継ぎ / Kai No Kuchi Tsugi) with default proportions.

    The X is cut at 45 degrees to the front face. The joint is 3 times timber1's larger side from
    shoulder to shoulder, centered on timber1's end, and the dadoes are 1/8 of its smaller side
    wide and deep.

    [![X-shaped dadoed scarf](../../../assets/joint-drawings/kai-no-kuchi-tsugi.svg)](../../../assets/joint-drawings/kai-no-kuchi-tsugi.svg)

    Args:
        arrangement: Splice joint arrangement. Timbers must be coaxial and matched.

    Returns:
        Joint object containing the two CutTimbers.
    """
    size = arrangement.timber1.size
    dado = min(size[0], size[1]) / scalar(8)
    return cut_practice_x_shaped_dadoed_scarf_joint_on_coaxial_matched_timbers(
        arrangement, length=max(size[0], size[1]) * scalar(3), dado_width=dado, dado_depth=dado,
    )


cut_basic_practice_貝の口継ぎ_on_coaxial_matched_timbers = cut_basic_practice_x_shaped_dadoed_scarf_joint_on_coaxial_matched_timbers
cut_basic_practice_kai_no_kuchi_tsugi_on_coaxial_matched_timbers = cut_basic_practice_x_shaped_dadoed_scarf_joint_on_coaxial_matched_timbers


def cut_basic_practice_diagonal_gooseneck_with_dadoes_splice_joint_on_coaxial_matched_timbers(
    arrangement: SpliceJointTimberArrangement,
) -> Joint:
    """
    Creates a diagonal gooseneck splice (隅二方鎌継ぎ / Sumi Niho Kama Tsugi) with default proportions and no dadoes.

    The gooseneck is 2 times the front face's width long with its tip at timber1's end. The neck is
    1/4 of the timber's extent square to the slide direction, the head 1/2 of it wide and 1/3 of the
    gooseneck long.

    [![Diagonal gooseneck splice](../../../assets/joint-drawings/sumi-niho-kama-tsugi.svg)](../../../assets/joint-drawings/sumi-niho-kama-tsugi.svg)

    Args:
        arrangement: Splice joint arrangement. Timbers must be coaxial and matched.

    Returns:
        Joint object containing the two CutTimbers.
    """
    front_face = arrangement.front_face_on_timber1 or TimberLongFace.FRONT
    top_face = arrangement.top_face_on_timber1 or front_face.rotate_right()
    face_width = arrangement.timber1.get_size_in_face_normal_axis(top_face.to.face())
    face_depth = arrangement.timber1.get_size_in_face_normal_axis(front_face.to.face())
    span = scalar(2) * face_width * face_depth / sqrt(face_width * face_width + face_depth * face_depth)
    gooseneck_length = face_width * scalar(2)
    return cut_practice_diagonal_gooseneck_with_dadoes_splice_joint_on_coaxial_matched_timbers(
        arrangement,
        gooseneck_length=gooseneck_length,
        timber1_shoulder_position_from_timber1_end=gooseneck_length,
        gooseneck_small_width=span / scalar(4),
        gooseneck_large_width=span / scalar(2),
        gooseneck_head_length=gooseneck_length / scalar(3),
    )


cut_basic_practice_隅二方鎌継ぎ_on_coaxial_matched_timbers = cut_basic_practice_diagonal_gooseneck_with_dadoes_splice_joint_on_coaxial_matched_timbers
cut_basic_practice_sumi_niho_kama_tsugi_on_coaxial_matched_timbers = cut_basic_practice_diagonal_gooseneck_with_dadoes_splice_joint_on_coaxial_matched_timbers


cut_basic_half_blind_tenoned_dadoed_rabbeted_scarf_joint_on_aligned_timbers = deprecated("use cut_basic_rebated_oblique_and_dadoed_scarf_joint_on_parallel_and_face_aligned_timbers instead")(cut_basic_rebated_oblique_and_dadoed_scarf_joint_on_parallel_and_face_aligned_timbers)
cut_basic_kanawa_tsugi_joint_on_aligned_timbers = deprecated("use cut_basic_kanawa_tsugi_on_parallel_and_face_aligned_timbers instead")(cut_basic_rebated_oblique_and_dadoed_scarf_joint_on_parallel_and_face_aligned_timbers)
cut_basic_kanawa_tsugi = deprecated("use cut_basic_kanawa_tsugi_on_parallel_and_face_aligned_timbers instead")(cut_basic_rebated_oblique_and_dadoed_scarf_joint_on_parallel_and_face_aligned_timbers)
cut_basic_金輪継ぎ_on_parallel_and_face_aligned_timbers = cut_basic_rebated_oblique_and_dadoed_scarf_joint_on_parallel_and_face_aligned_timbers
cut_basic_kanawa_tsugi_on_parallel_and_face_aligned_timbers = cut_basic_rebated_oblique_and_dadoed_scarf_joint_on_parallel_and_face_aligned_timbers
cut_basic_金輪継ぎ_joint_on_aligned_timbers = deprecated("use cut_basic_金輪継ぎ_on_parallel_and_face_aligned_timbers instead")(cut_basic_rebated_oblique_and_dadoed_scarf_joint_on_parallel_and_face_aligned_timbers)
cut_basic_金輪継ぎ = deprecated("use cut_basic_金輪継ぎ_on_parallel_and_face_aligned_timbers instead")(cut_basic_rebated_oblique_and_dadoed_scarf_joint_on_parallel_and_face_aligned_timbers)
cut_basic_かなわつぎ_on_parallel_and_face_aligned_timbers = cut_basic_rebated_oblique_and_dadoed_scarf_joint_on_parallel_and_face_aligned_timbers
cut_basic_かなわつぎ_joint_on_aligned_timbers = deprecated("use cut_basic_かなわつぎ_on_parallel_and_face_aligned_timbers instead")(cut_basic_rebated_oblique_and_dadoed_scarf_joint_on_parallel_and_face_aligned_timbers)
cut_basic_かなわつぎ = deprecated("use cut_basic_かなわつぎ_on_parallel_and_face_aligned_timbers instead")(cut_basic_rebated_oblique_and_dadoed_scarf_joint_on_parallel_and_face_aligned_timbers)
cut_basic_rebated_oblique_and_dadoed_scarf_joint_on_aligned_timbers = deprecated("use cut_basic_rebated_oblique_and_dadoed_scarf_joint_on_parallel_and_face_aligned_timbers instead")(cut_basic_rebated_oblique_and_dadoed_scarf_joint_on_parallel_and_face_aligned_timbers)
cut_basic_kanawa_tsugi_on_aligned_timbers = deprecated("use cut_basic_kanawa_tsugi_on_parallel_and_face_aligned_timbers instead")(cut_basic_rebated_oblique_and_dadoed_scarf_joint_on_parallel_and_face_aligned_timbers)
cut_basic_金輪継ぎ_on_aligned_timbers = deprecated("use cut_basic_金輪継ぎ_on_parallel_and_face_aligned_timbers instead")(cut_basic_rebated_oblique_and_dadoed_scarf_joint_on_parallel_and_face_aligned_timbers)
cut_basic_かなわつぎ_on_aligned_timbers = deprecated("use cut_basic_かなわつぎ_on_parallel_and_face_aligned_timbers instead")(cut_basic_rebated_oblique_and_dadoed_scarf_joint_on_parallel_and_face_aligned_timbers)


# ============================================================================
# Mortise and Tenon Joint Wrappers
# ============================================================================

@deprecated("use cut_basic_mortise_and_tenon_joint instead")
def cut_basic_mortise_and_tenon_joint_on_face_aligned_timbers(
    tenon_timber: TimberLike, mortise_timber: TimberLike, tenon_end: TimberEnd,
    use_peg: bool = False,
) -> Joint:
    """Cut the basic stopped tenon using individual face-aligned timbers.

    [![Mortise and tenon](../../../assets/joint-drawings/mortise-and-tenon.svg)](../../../assets/joint-drawings/mortise-and-tenon.svg)
    """
    arrangement = ButtJointTimberArrangement(tenon_timber, mortise_timber, tenon_end)
    error = arrangement.check_face_aligned_and_orthogonal()
    assert error is None, error
    return cut_basic_mortise_and_tenon_joint(arrangement, use_peg=use_peg)

# TODO just make cut_basic_wedged_half_dovetail_mortise_and_tenon_jointn
@deprecated("old signature")
def cut_basic_wedged_half_dovetail_mortise_and_tenon_joint_on_face_aligned_timbers(
    tenon_timber: TimberLike,
    mortise_timber: TimberLike,
    tenon_end: TimberEnd,
) -> Joint:
    """
    Creates a half-dovetail mortise-and-tenon joint between two face-aligned orthogonal
    timbers, with automatic sizing and a wedge.

    Tenon dimensions are derived automatically: full size of the tenon timber along the axis
    parallel to the mortise timber's length (this is also the dovetail's slope axis -- the
    flat dovetail "top" must run along the receiving timber's length axis for its pull-out
    resistance to sit along the joint's load axis), and 1/3 of the mortise timber's size
    along the perpendicular axis. The tenon is a through-tenon (tenon_depth = the mortise
    timber's full size along the entry axis), and dovetail_depth is 1/4 of the tenon's size
    in the dovetail (length) axis. The wedge's taper angle matches the dovetail's own
    slope and its narrow end (wedge_small_height) is 1/8 of the tenon's size in the
    dovetail axis. For a joint without one, or for full control over sizing, use
    `cut_wedged_half_dovetail_mortise_and_tenon_joint_on_face_aligned_timbers` directly.

    [![Wedged half-dovetail](../../../assets/joint-drawings/wedged-half-dovetail.svg)](../../../assets/joint-drawings/wedged-half-dovetail.svg)

    Args:
        tenon_timber: The timber that will receive the dovetail tenon cut.
        mortise_timber: The timber that will receive the dovetail mortise.
        tenon_end: Which end of the tenon timber gets the tenon (TOP or BOTTOM).

    Returns:
        Joint object containing the two CutTimbers and a "wedge" accessory on the
        dovetail's flat side, tapered to match the dovetail's own slope angle.
    """

    assert isinstance(tenon_end, TimberEnd), f"expected TimberEnd, got {type(tenon_end).__name__}"
    assert isinstance(tenon_timber, TimberLike), f"expected TimberLike, got {type(tenon_timber).__name__}"
    assert isinstance(mortise_timber, TimberLike), f"expected TimberLike, got {type(mortise_timber).__name__}"

    # Same "side of the joint" / "length axis" derivation as cut_basic_mortise_and_tenon_joint_on_face_aligned_timbers.
    joint_side_mortise_timber_face = mortise_timber.get_closest_oriented_face_from_global_direction(cross_product(mortise_timber.get_length_direction_global(), tenon_timber.get_face_direction_global(tenon_end.to.face())))
    joint_side_tenon_timber_face = tenon_timber.get_closest_oriented_face_from_global_direction(mortise_timber.get_face_direction_global(joint_side_mortise_timber_face))
    mortise_length_on_tenon_timber_face = tenon_timber.get_closest_oriented_face_from_global_direction(mortise_timber.get_length_direction_global())

    tenon_end_direction = tenon_timber.get_face_direction_global(tenon_end.to.face())
    mortise_entry_face = mortise_timber.get_closest_oriented_long_face_from_global_direction(-tenon_end_direction).to.face()

    # Dovetail's flat "top" (and its slope) must run along the axis parallel to the
    # receiving timber's length -- that's a hard requirement of dovetail_tenon_geometry.
    tenon_dovetail_axis_full_size = tenon_timber.get_size_in_face_normal_axis(mortise_length_on_tenon_timber_face)
    tenon_dovetail_axis_dovetail_depth = tenon_dovetail_axis_full_size * scalar(1, 4)
    tenon_dovetail_axis_size = tenon_dovetail_axis_full_size - tenon_dovetail_axis_dovetail_depth
    tenon_other_axis_size = mortise_timber.get_size_in_face_normal_axis(joint_side_mortise_timber_face)*scalar(1, 3)

    if mortise_length_on_tenon_timber_face == TimberLongFace.FRONT or mortise_length_on_tenon_timber_face == TimberLongFace.BACK:
        tenon_size = Matrix([tenon_dovetail_axis_size, tenon_other_axis_size])
    else:
        tenon_size = Matrix([tenon_other_axis_size, tenon_dovetail_axis_size])

    tenon_depth = mortise_timber.get_size_in_face_normal_axis(mortise_entry_face)

    wedge_accessory_parameters = DovetailTenonWedgeAccessoryParameters(
        wedge_angle=atan(tenon_dovetail_axis_dovetail_depth / tenon_depth),
        wedge_extra_height=0
    )

    arrangement = ButtJointTimberArrangement(
        receiving_timber=cast(Timber, mortise_timber),
        butt_timber=cast(Timber, tenon_timber),
        butt_timber_end=tenon_end,
        top_face_on_butt_timber=mortise_length_on_tenon_timber_face.to.long_face(),
    )
    return cut_wedged_half_dovetail_mortise_and_tenon_joint_on_face_aligned_timbers(
        arrangement=arrangement,
        tenon_size=tenon_size,
        tenon_depth=tenon_depth,
        dovetail_depth=tenon_dovetail_axis_dovetail_depth,
        wedge_accessory_parameters=wedge_accessory_parameters,
    )


def cut_basic_nuki_end_joint_on_face_aligned_timbers(arrangement: ButtJointTimberArrangement) -> Joint:
    """
    Cut the end of a nuki into a post as a wedged half dovetail (下げ鎌 / Sage Kama, also 落とし鎌 / Otoshi Kama),
    sized from the timbers.

    The nuki goes 2/3 of the way into the post and is undercut by 1/5 of its height. The wedge
    tapers at the undercut's slope and sticks out the back by 1/5 of the nuki's height. If
    top_face_on_butt_timber is not set, the wedge goes on the nuki's side facing the post's TOP end.

    Args:
        arrangement: butt_timber is the nuki, receiving_timber the post.
    """
    nuki = arrangement.butt_timber
    post = arrangement.receiving_timber
    top_face = arrangement.top_face_on_butt_timber
    if top_face is None:
        top_face = nuki.get_closest_oriented_long_face_from_global_direction(post.get_length_direction_global())
    nuki_height = nuki.get_size_in_face_normal_axis(top_face.to.face())
    tenon_depth = post.get_size_in_direction_3d(nuki.get_length_direction_global()) * scalar(2, 3)
    dovetail_depth = nuki_height / 5
    return cut_nuki_end_joint_on_face_aligned_timbers(
        arrangement=replace(arrangement, top_face_on_butt_timber=top_face),
        tenon_depth=tenon_depth,
        dovetail_depth=dovetail_depth,
        wedge_accessory_parameters=DovetailTenonWedgeAccessoryParameters(
            wedge_angle=atan(dovetail_depth / tenon_depth),
            wedge_back_extra_length=nuki_height / 5,
        ),
    )


# ============================================================================
# Japanese Joint Wrappers
# ============================================================================

cut_basic_下げ鎌_joint_on_face_aligned_timbers = cut_basic_nuki_end_joint_on_face_aligned_timbers
cut_basic_sage_kama_joint_on_face_aligned_timbers = cut_basic_nuki_end_joint_on_face_aligned_timbers
cut_basic_落とし鎌_joint_on_face_aligned_timbers = cut_basic_nuki_end_joint_on_face_aligned_timbers
cut_basic_otoshi_kama_joint_on_face_aligned_timbers = cut_basic_nuki_end_joint_on_face_aligned_timbers
cut_basic_half_dovetailed_wedged_mortise_and_tenon_joint_on_face_aligned_timbers = cut_basic_nuki_end_joint_on_face_aligned_timbers


def _basic_half_lapped_dovetail(arrangement: SpliceJointTimberArrangement, with_stub_tenon: bool) -> Joint:
    """Cut the lapped dovetail splice with its basic proportions, with or without the stub tenon."""
    if arrangement.front_face_on_timber1 is None:
        arrangement = replace(arrangement, front_face_on_timber1=TimberLongFace.RIGHT)
    assert arrangement.front_face_on_timber1 is not None
    width = arrangement.timber1.get_size_in_face_normal_axis(arrangement.front_face_on_timber1.rotate_right())
    return cut_half_lapped_stub_tenoned_dovetail_joint_on_face_aligned_timbers(
        arrangement=arrangement,
        dovetail_small_width=width * scalar(3, 5),
        dovetail_angle=atan(scalar(1, 4)),
        dovetail_length=width * scalar(1, 2),
        lap_length=width * scalar(1, 2),
        stub_tenons=SpliceLapStubTenonParameters.single_stub_tenon(width * scalar(1, 4)) if with_stub_tenon else None,
    )


def cut_basic_half_lapped_stub_tenoned_dovetail_joint_on_face_aligned_timbers(arrangement: SpliceJointTimberArrangement) -> Joint:
    """
    Creates a lapped dovetail splice joint (腰掛目違い蟻継ぎ / Koshikake Mechigai Ari Tsugi) with default proportions.

    Sizes scale with the timber's width across front_face_on_timber1.rotate_right(): the dovetail is
    1/2 the width long and 3/5 wide at the lap, its sides sloping 1 in 4 to 17/20 the width at its tip;
    the lap is 1/2 the width long, with one stub tenon 1/4 the width wide. An unset front face defaults to RIGHT.

    [![Lapped dovetail tongue in plan and its receiving socket](../../../assets/joint-drawings/lapped-dovetail.svg)](../../../assets/joint-drawings/lapped-dovetail.svg)

    Args:
        arrangement: timber1 is the dovetail timber and timber2 the receiving timber. Timbers must be
            face-aligned with parallel axes.

    Returns:
        Joint with the dovetail cut on timber1 and its socket on timber2.
    """
    return _basic_half_lapped_dovetail(arrangement, with_stub_tenon=True)


def cut_basic_half_lapped_dovetail_joint_on_face_aligned_timbers(arrangement: SpliceJointTimberArrangement) -> Joint:
    """
    Creates a lapped dovetail splice joint with default proportions and no stub tenon.

    The same sizes as `cut_basic_half_lapped_stub_tenoned_dovetail_joint_on_face_aligned_timbers`, with a plain lap.

    Args:
        arrangement: timber1 is the dovetail timber and timber2 the receiving timber. Timbers must be
            face-aligned with parallel axes.

    Returns:
        Joint with the dovetail cut on timber1 and its socket on timber2.
    """
    return _basic_half_lapped_dovetail(arrangement, with_stub_tenon=False)


def cut_basic_lapped_gooseneck_joint_on_aligned_timbers(
    gooseneck_timber: TimberLike,
    receiving_timber: TimberLike,
    receiving_timber_end: TimberEnd,
    gooseneck_timber_face: TimberLongFace,
) -> Joint:
    """
    Creates a lapped gooseneck splice joint (腰掛鎌継ぎ / Koshikake Kama Tsugi) with default proportions.

    Gooseneck dimensions scale with the timber width: length = width, small_width = 1/4×width,
    large_width = 1/2×width, head_length = 3/4×width, lap_length = 1/2×width. For full control, use
    `cut_lapped_gooseneck_joint_on_aligned_timbers` directly.

    [![Lapped gooseneck profile and receiving socket with head, neck, and depth dimensions](../../../assets/joint-drawings/lapped-gooseneck.svg)](../../../assets/joint-drawings/lapped-gooseneck.svg)

    Args:
        gooseneck_timber: The timber with the gooseneck feature cut into it.
        receiving_timber: The timber that receives the gooseneck.
        receiving_timber_end: Which end of the receiving timber is joined.
        gooseneck_timber_face: The face on the gooseneck timber where the profile is visible.

    Returns:
        Joint object containing the two CutTimbers with gooseneck cuts.
    """
    assert isinstance(receiving_timber_end, TimberEnd), f"expected TimberEnd, got {type(receiving_timber_end).__name__}"
    assert isinstance(gooseneck_timber_face, TimberLongFace), f"expected TimberLongFace, got {type(gooseneck_timber_face).__name__}"
    assert isinstance(gooseneck_timber, Timber), f"expected Timber, got {type(gooseneck_timber).__name__}"
    assert isinstance(receiving_timber, Timber), f"expected Timber, got {type(receiving_timber).__name__}"
    width = gooseneck_timber.get_size_in_face_normal_axis(gooseneck_timber_face.rotate_right())
    gooseneck_length = width
    gooseneck_small_width = width*scalar(1, 4)
    gooseneck_large_width = width*scalar(1, 2)
    gooseneck_head_length = width*scalar(3, 4)
    gooseneck_timber_end = TimberEnd.BOTTOM if receiving_timber_end == TimberEnd.TOP else TimberEnd.TOP

    return cut_lapped_gooseneck_joint_on_aligned_timbers(
        arrangement=SpliceJointTimberArrangement(
            timber1=gooseneck_timber,
            timber2=receiving_timber,
            timber1_end=gooseneck_timber_end,
            timber2_end=receiving_timber_end,
            front_face_on_timber1=gooseneck_timber_face,
        ),
        gooseneck_length=gooseneck_length,
        gooseneck_small_width=gooseneck_small_width,
        gooseneck_large_width=gooseneck_large_width,
        gooseneck_head_length=gooseneck_head_length,
        lap_length=width*scalar(1, 2),
    )


cut_basic_腰掛鎌継ぎ_on_aligned_timbers = cut_basic_lapped_gooseneck_joint_on_aligned_timbers
cut_basic_koshikake_kama_tsugi_on_aligned_timbers = cut_basic_lapped_gooseneck_joint_on_aligned_timbers
cut_basic_腰掛目違い蟻継ぎ_on_face_aligned_timbers = cut_basic_half_lapped_stub_tenoned_dovetail_joint_on_face_aligned_timbers
cut_basic_こしかけめちがいありつぎ_on_face_aligned_timbers = cut_basic_half_lapped_stub_tenoned_dovetail_joint_on_face_aligned_timbers
cut_basic_koshikake_mechigai_ari_tsugi_on_face_aligned_timbers = cut_basic_half_lapped_stub_tenoned_dovetail_joint_on_face_aligned_timbers


def cut_basic_dropin_dovetail_butt_joint_on_face_aligned_timbers(
    arrangement: ButtJointTimberArrangement, *, receiving_timber_shoulder_inset: Numeric = scalar(0),
) -> Joint:
    """Cut a housed dovetail with length and neck width each half the butt timber's profile width.

    [![Drop-in dovetail flare, neck width and length beside the socket depth and shoulder inset](../../../assets/joint-drawings/drop-in-dovetail.svg)](../../../assets/joint-drawings/drop-in-dovetail.svg)

    Args:
        arrangement: Face-aligned timbers. front_face_on_butt_timber is required: it shows the dovetail's
            outline.
        receiving_timber_shoulder_inset: The depth of the housing for the butt timber's shoulder. If 0, there
            is no housing.
    """
    face = arrangement.front_face_on_butt_timber
    assert face is not None, "Set front_face_on_butt_timber to select the drop-in direction"
    width = arrangement.butt_timber.get_size_in_face_normal_axis(face.rotate_right())
    return cut_dropin_dovetail_butt_joint_on_face_aligned_timbers(
        arrangement, receiving_timber_shoulder_inset=receiving_timber_shoulder_inset,
        dovetail_length=width / 2, dovetail_small_width=width / 2, dovetail_angle=atan(scalar(1, 6)))


cut_basic_蟻落し_joint_on_face_aligned_timbers = cut_basic_dropin_dovetail_butt_joint_on_face_aligned_timbers
cut_basic_ari_otoshi_joint_on_face_aligned_timbers = cut_basic_dropin_dovetail_butt_joint_on_face_aligned_timbers


def cut_basic_practice_blind_housed_dovetail_joint_on_plane_aligned_timbers(arrangement: ButtJointTimberArrangement) -> Joint:
    """Cut a centered, untapered blind housed dovetail (寄せ蟻枘仕口 / Yose Ari Hozo Shiguchi) with a 1:6 flare.

    The dovetail is a third of the butt timber wide and a third long, a sixth in from the top
    face, and a third of the receiving timber deep.

    [![Blind housed dovetail](../../../assets/joint-drawings/yose-ari.svg)](../../../assets/joint-drawings/yose-ari.svg)
    """
    butt, receiving = arrangement.butt_timber, arrangement.receiving_timber
    front = arrangement.front_face_on_butt_timber or butt.get_closest_oriented_long_face_from_global_direction(
        arrangement.compute_normalized_timber_cross_product())
    top = arrangement.top_face_on_butt_timber or front.rotate_right()
    entry = receiving.get_closest_oriented_face_from_global_direction(-butt.get_face_direction_global(arrangement.butt_timber_end))
    slide_size = butt.get_size_in_face_normal_axis(top)
    return cut_practice_blind_housed_dovetail_joint_on_plane_aligned_timbers(
        replace(arrangement, front_face_on_butt_timber=front, top_face_on_butt_timber=top),
        dovetail_small_width=butt.get_size_in_face_normal_axis(front) / 3,
        dovetail_angle=atan(scalar(1, 6)),
        dovetail_length=slide_size / 3,
        dovetail_depth=receiving.get_size_in_face_normal_axis(entry) / 3,
        dovetail_offset_from_top_face=slide_size / 6,
    )


cut_basic_practice_寄せ蟻枘仕口_joint_on_plane_aligned_timbers = cut_basic_practice_blind_housed_dovetail_joint_on_plane_aligned_timbers
cut_basic_practice_yose_ari_hozo_shiguchi_joint_on_plane_aligned_timbers = cut_basic_practice_blind_housed_dovetail_joint_on_plane_aligned_timbers


def cut_basic_dropin_housed_butt_joint_on_face_aligned_timbers(
    housed_timber: TimberLike,
    receiving_timber: TimberLike,
    housed_timber_end: TimberEnd,
    housed_timber_face: TimberLongFace,
    receiving_timber_shoulder_inset: Numeric = scalar(0),
) -> Joint:
    """
    Creates a drop-in housed butt joint (大入れ仕口 / Oire Shiguchi) with default proportions.

    All housing dimensions (housing_length and housing_width) are auto-calculated from the
    housed timber's size. For full control, use `cut_dropin_housed_butt_joint_on_face_aligned_timbers` directly.

    [![Drop-in housed butt](../../../assets/joint-drawings/drop-in-housing.svg)](../../../assets/joint-drawings/drop-in-housing.svg)

    Args:
        housed_timber: The timber with the housed end.
        receiving_timber: The timber that receives the housing pocket.
        housed_timber_end: Which end of the housed timber is cut.
        housed_timber_face: The face on the housed timber where the pocket profile is open (top face).
        receiving_timber_shoulder_inset: Distance to inset the shoulder notch. Default 0.

    Returns:
        Joint object containing the two CutTimbers with housing cuts.
    """
    assert isinstance(housed_timber_end, TimberEnd), f"expected TimberEnd, got {type(housed_timber_end).__name__}"
    assert isinstance(housed_timber_face, TimberLongFace), f"expected TimberLongFace, got {type(housed_timber_face).__name__}"
    assert isinstance(housed_timber, TimberLike), f"expected TimberLike, got {type(housed_timber).__name__}"
    assert isinstance(receiving_timber, TimberLike), f"expected TimberLike, got {type(receiving_timber).__name__}"

    width = housed_timber.get_size_in_face_normal_axis(housed_timber_face.rotate_right())
    housing_length = width / scalar(2)
    housing_width = width

    return cut_dropin_housed_butt_joint_on_face_aligned_timbers(
        arrangement=ButtJointTimberArrangement(
            receiving_timber=receiving_timber,
            butt_timber=housed_timber,
            butt_timber_end=housed_timber_end,
            front_face_on_butt_timber=housed_timber_face,
        ),
        receiving_timber_shoulder_inset=receiving_timber_shoulder_inset,
        housing_length=housing_length,
        housing_width=housing_width,
    )


cut_basic_大入れ仕口_joint_on_face_aligned_timbers = cut_basic_dropin_housed_butt_joint_on_face_aligned_timbers
cut_basic_oire_shiguchi_joint_on_face_aligned_timbers = cut_basic_dropin_housed_butt_joint_on_face_aligned_timbers


def cut_basic_mitered_and_keyed_lap_joint_on_plane_aligned_timbers(
    arrangement: CornerJointTimberArrangement,
) -> Joint:
    """
    Creates a mitered and keyed lap joint (箱相欠き車知栓仕口 / Hako Aikaki Shachi Sen Shiguchi) with default proportions.

    Combines a miter cut with interlocking finger laps on the inside of the corner for
    mechanical strength. All lap and key dimensions are auto-calculated. For full control,
    use `cut_mitered_and_keyed_lap_joint_on_plane_aligned_timbers` directly.

    Args:
        arrangement: Corner joint arrangement. Timbers must be plane-aligned and
            `front_face_on_timber1` must specify the reference miter face on timber1.

    Returns:
        Joint object containing the two CutTimbers with miter and finger cuts.
    """
    error = arrangement.check_plane_aligned()
    assert error is None, error
    if arrangement.front_face_on_timber1 is None:
        raise arrangement_error("arrangement.front_face_on_timber1 must be set to determine the reference miter face", arrangement)
    return cut_mitered_and_keyed_lap_joint_on_plane_aligned_timbers(
        arrangement=arrangement
    )


cut_basic_箱相欠き車知栓仕口_joint_on_plane_aligned_timbers = cut_basic_mitered_and_keyed_lap_joint_on_plane_aligned_timbers
cut_basic_hako_aikaki_shachi_sen_shiguchi_joint_on_plane_aligned_timbers = cut_basic_mitered_and_keyed_lap_joint_on_plane_aligned_timbers


def cut_basic_practice_tusked_mortise_and_tenon_joint_on_plane_aligned_timbers(
    arrangement: ButtJointTimberArrangement,
) -> Joint:
    """
    Creates a tusked through mortise-and-tenon joint with automatic sizing.

    front_face_on_butt_timber/top_face_on_butt_timber are auto-derived when not already set
    on the arrangement: front_face is the butt timber's long face parallel to the joint
    alignment plane, and top_face is 90 degrees from it (the tusk enters from this face, since
    TuskParameters.entry_face defaults to Front). Tenon dimensions are derived automatically:
    1/3 of the butt timber's size along the front-face axis, and 4/5 of its size along the
    top-face axis. For full control over sizing, use
    `cut_practice_tusked_mortise_and_tenon_joint_on_plane_aligned_timbers` directly.

    [![Tusked through tenon](../../../assets/joint-drawings/tusked-tenon.svg)](../../../assets/joint-drawings/tusked-tenon.svg)

    Args:
        arrangement: Butt joint arrangement (butt_timber = tenon, receiving_timber = mortise).
            Must be plane-aligned.

    Returns:
        Joint object with cuts on both timbers and a "tusk" accessory.
    """
    error = arrangement.check_plane_aligned()
    assert error is None, error

    front_face = arrangement.front_face_on_butt_timber
    if front_face is None:
        front_face = arrangement.butt_timber.get_closest_oriented_long_face_from_global_direction(arrangement.compute_normalized_timber_cross_product())
        arrangement = replace(arrangement, front_face_on_butt_timber=front_face)
    top_face = arrangement.top_face_on_butt_timber
    if top_face is None:
        top_face = front_face.rotate_right()
        arrangement = replace(arrangement, top_face_on_butt_timber=top_face)

    # The front face is parallel to the joint plane, so its axis is the tenon's height relative to the joint.
    front_face_size = arrangement.butt_timber.get_size_in_face_normal_axis(front_face) / scalar(3)
    top_face_size = arrangement.butt_timber.get_size_in_face_normal_axis(top_face) * scalar(4/5)

    mortise_insertion_face = arrangement.receiving_timber.get_closest_oriented_long_face_from_global_direction(-arrangement.butt_timber.get_face_direction_global(arrangement.butt_timber_end))
    # center to center
    mortise_length = arrangement.receiving_timber.get_size_in_face_normal_axis(mortise_insertion_face)
    acute_angle = arrangement.compute_arrangement_acute_angle()
    # center to tip
    mortise_length_tip = mortise_length + top_face_size * cos(acute_angle) / 2
    tenon_length_past_opposite_shoulder = max(mortise_length_tip, front_face_size*2)

    tusk = TuskParameters(
        tusk_thickness = top_face_size * scalar(2/5),
        tusk_small_width = min(tenon_length_past_opposite_shoulder/scalar(2), min(front_face_size, top_face_size))
    )

    return cut_practice_tusked_mortise_and_tenon_joint_on_plane_aligned_timbers(
        arrangement=arrangement,
        tenon_width_relative_to_joint=top_face_size,
        tenon_height_relative_to_joint=front_face_size,
        tenon_length_past_opposite_shoulder=tenon_length_past_opposite_shoulder,
        tusk_parameters=tusk,
    )



def cut_basic_plain_corner_lap_joint_on_plane_aligned_timbers(arrangement: CornerJointTimberArrangement) -> Joint:
    """Cut a half-depth corner lap on plane-aligned timbers.

    [![Corner lap](../../../assets/joint-drawings/corner-lap.svg)](../../../assets/joint-drawings/corner-lap.svg)
    """
    from .corner.plain_corner_lap_joint import cut_plain_corner_lap_joint_on_plane_aligned_timbers
    return cut_plain_corner_lap_joint_on_plane_aligned_timbers(arrangement)


def cut_basic_plain_cross_lap_joint(arrangement: CrossJointTimberArrangement) -> Joint:
    """Cut an equal cross lap with the default scribe relief.

    [![Cross lap](../../../assets/joint-drawings/cross-lap.svg)](../../../assets/joint-drawings/cross-lap.svg)
    """
    return cut_plain_cross_lap_joint(arrangement)


def cut_basic_cross_lap_joint(arrangement: CrossJointTimberArrangement) -> Joint:
    """Cut an equal cross lap on plane-aligned timbers, each mouth 4/5 the width of the timber it receives.

    [![Cross lap with narrowed mouths](../../../assets/joint-drawings/cross-lap-mouths.svg)](../../../assets/joint-drawings/cross-lap-mouths.svg)
    """
    from .cross.cross_lap_joint import cut_cross_lap_joint, get_cross_lap_spanned_widths
    timber2_width, timber1_width = get_cross_lap_spanned_widths(arrangement)
    return cut_cross_lap_joint(
        arrangement,
        timber_1_mouth_width=timber2_width * scalar(4, 5),
        timber_2_mouth_width=timber1_width * scalar(4, 5),
    )


def cut_basic_simple_cog_cross_lap_joint(arrangement: CrossJointTimberArrangement) -> Joint:
    """Cut a cog on plane-aligned timbers, timber1's mouth 4/5 the width of timber2.

    [![Cog](../../../assets/joint-drawings/cog.svg)](../../../assets/joint-drawings/cog.svg)
    """
    from .cross.cross_lap_joint import cut_simple_cog_cross_lap_joint, get_cross_lap_spanned_widths
    timber2_width, _ = get_cross_lap_spanned_widths(arrangement)
    return cut_simple_cog_cross_lap_joint(arrangement, timber_1_mouth_width=timber2_width * scalar(4, 5))


def cut_basic_practice_cross_lap_joint_with_X_shaped_notch_on_face_aligned_timbers(arrangement: CrossJointTimberArrangement) -> Joint:
    """Cut a cross lap with an X-shaped notch (たすき掛渡腮 / Tasuki Gake Watari Ago); it takes no sizes."""
    from .cross.cross_lap_joint import cut_practice_cross_lap_joint_with_X_shaped_notch_on_face_aligned_timbers
    return cut_practice_cross_lap_joint_with_X_shaped_notch_on_face_aligned_timbers(arrangement)


cut_basic_practice_たすき掛渡腮_joint_on_face_aligned_timbers = cut_basic_practice_cross_lap_joint_with_X_shaped_notch_on_face_aligned_timbers
cut_basic_practice_tasuki_gake_watari_ago_joint_on_face_aligned_timbers = cut_basic_practice_cross_lap_joint_with_X_shaped_notch_on_face_aligned_timbers


def cut_basic_plain_cross_lap_house_joint(arrangement: CrossJointTimberArrangement) -> Joint:
    """Cut a housing in the first timber for the second timber.

    [![Cross-lap housing](../../../assets/joint-drawings/cross-lap-house.svg)](../../../assets/joint-drawings/cross-lap-house.svg)
    """
    return cut_plain_cross_lap_house_joint(arrangement)


def cut_basic_practice_nuki_joint_on_plane_aligned_timbers(arrangement: CrossJointTimberArrangement) -> Joint:
    """
    Cut a nuki joint with a double wedge, sized from the timbers.

    The notch is 1/5 of the nuki's height deep and 4/5 of the post's width wide. Each wedge is 1/5
    of the nuki's height at its thin end, tapers at 5 degrees, and sticks out of the post by 1/10
    of the post's width at its thin end and 1/5 at its thick end.

    Args:
        arrangement: timber1 is the post, timber2 the nuki.
    """
    post_direction = arrangement.timber1.get_length_direction_global()
    nuki_direction = arrangement.timber2.get_length_direction_global()
    across = cross_product(post_direction, nuki_direction)
    nuki_height = arrangement.timber2.get_size_in_direction_3d(cross_product(across, nuki_direction))
    post_width = arrangement.timber1.get_size_in_direction_3d(cross_product(across, post_direction))
    return cut_practice_nuki_joint_on_plane_aligned_timbers(
        arrangement,
        NukiWedgeParameters(
            wedge_small_width=nuki_height / 5,
            wedge_angle=degrees(5),
            wedge_front_stickout=post_width / 10,
            wedge_back_stickout=post_width / 5,
        ),
        notch_depth=nuki_height / 5,
        notch_width=post_width * scalar(4, 5),
    )


def cut_basic_multi_cross_lap_joint_on_plane_aligned_timbers(
    timbers: List[TimberLike], starting_face_on_first_timber: TimberFace,
) -> Joint:
    """Cut a chain of cross laps with uniformly spaced cut boundaries.

    Args:
        timbers: At least two timbers, in the order they stack. Each one laps the next.
        starting_face_on_first_timber: The long face of timbers[0] on the outside of the stack.
    """
    from .cross.multi_cross_lap_joint import cut_multi_cross_lap_joint_on_plane_aligned_timbers
    return cut_multi_cross_lap_joint_on_plane_aligned_timbers(timbers, starting_face_on_first_timber)


def _basic_tenon_dimensions(arrangement: ButtJointTimberArrangement, round_tenon: bool = False, receiving_end: Optional[TimberEnd] = None):
    """Return local tenon size, insertion length, and receiving entry face.

    Reserve a quarter of the available insertion depth beyond the tenon's tip.
    The butt centerline must enter a long face. Corner joints extend the receiving
    end to meet the butt's outside face; other joints stay within its declared ends.
    """
    butt, receiving = arrangement.butt_timber, arrangement.receiving_timber
    direction = butt.get_face_direction_global(arrangement.butt_timber_end)
    origin = receiving.transform.global_to_local(butt.get_bottom_position_global())
    rotation = receiving.orientation.matrix.T
    direction_local = rotation * direction
    bounds = [(-receiving.size[0] / 2, receiving.size[0] / 2),
              (-receiving.size[1] / 2, receiving.size[1] / 2), (scalar(0), receiving.length)]
    intervals = []
    for axis, (low, high) in enumerate(bounds):
        if axis == 2 and receiving_end is not None:
            continue
        velocity = direction_local[axis]
        if safe_zero_test(velocity):
            assert low < origin[axis] < high, "Tenon centerline must intersect the receiving timber"
            continue
        ends = sorted(((low - origin[axis]) / velocity, (high - origin[axis]) / velocity))
        intervals.append((ends[0], ends[1], axis))
    entry, _, entry_axis = max(intervals, key=lambda interval: interval[0])
    exit_distance = min(interval[1] for interval in intervals)
    assert entry < exit_distance and entry_axis != 2, "Tenon must enter a receiving long face"
    entry_face = ((TimberLongFace.LEFT, TimberLongFace.RIGHT),
                  (TimberLongFace.BACK, TimberLongFace.FRONT))[entry_axis][direction_local[entry_axis] < 0]
    center = origin + direction_local * entry
    axes = [rotation * butt.get_width_direction_global(), rotation * butt.get_height_direction_global()]
    normal = arrangement.compute_normalized_timber_cross_product()
    thickness_axis = max(range(2), key=lambda i: Abs(safe_dot_product(
        normal, butt.get_width_direction_global() if i == 0 else butt.get_height_direction_global())))
    sizes = [butt.size[i] * (scalar(1, 3) if i == thickness_axis else scalar(3, 4)) for i in range(2)]
    sizes[thickness_axis] = min(butt.size[thickness_axis], receiving.get_size_in_direction_3d(normal)) / 3
    if round_tenon:
        sizes = [min(min(butt.size), min(receiving.size)) / 3] * 2
    # Project the tenon outline onto the entry face and fit it inside that face.
    projected = [axis - direction_local * axis[entry_axis] / direction_local[entry_axis] for axis in axes]
    scale = scalar(1)
    for i, (low, high) in enumerate(bounds):
        if i == entry_axis or (i == 2 and receiving_end is not None):
            continue
        half_span = sum(Abs(axis[i]) * size / 2 for axis, size in zip(projected, sizes))
        if not safe_zero_test(half_span):
            scale = min(scale, scalar(3, 4) * min(center[i] - low, high - center[i]) / half_span)
    assert scale > 0, "Tenon centerline must lie inside the receiving face"
    sizes = [size * scale for size in sizes]
    earliest_exit = exit_distance - entry
    latest_entry = scalar(0)
    for sign_x in (-1, 1):
        for sign_y in (-1, 1):
            offset = axes[0] * sizes[0] * sign_x / 2 + axes[1] * sizes[1] * sign_y / 2
            for i, (low, high) in enumerate(bounds):
                if i == 2 and receiving_end is not None:
                    continue
                velocity = direction_local[i]
                if safe_zero_test(velocity):
                    continue
                near, far = sorted(((low - center[i] - offset[i]) / velocity,
                                    (high - center[i] - offset[i]) / velocity))
                latest_entry = max(latest_entry, near)
                earliest_exit = min(earliest_exit, far)
    assert earliest_exit > latest_entry, "No depth remains for a stopped tenon"
    length = latest_entry + (earliest_exit - latest_entry) * scalar(3, 4)
    return create_v2(*sizes), length, entry_face


def _basic_peg(arrangement: ButtJointTimberArrangement, size: V2, length: Numeric):
    """Return the arrangement with a peg face and one square peg, a third as wide as the tenon face it enters, up to 1.25".

    The peg stands one peg width from the shoulder. Warns if that puts it less than a peg width from the
    tenon's end.
    """
    peg_face = arrangement.front_face_on_butt_timber
    if peg_face is None:
        peg_face = arrangement.butt_timber.get_closest_oriented_long_face_from_global_direction(
            arrangement.compute_normalized_timber_cross_product())
        arrangement = replace(arrangement, front_face_on_butt_timber=peg_face)
    direction = arrangement.butt_timber.get_face_direction_global(arrangement.butt_timber_end)
    receiving = arrangement.receiving_timber
    face = receiving.get_closest_oriented_long_face_from_global_direction(-direction)
    face_width = size[1 - arrangement.butt_timber.get_size_index_in_long_face_normal_axis(peg_face)]
    peg_size = min(face_width / 3, inches(5, 4))
    # The peg is square to the tenon, so on an angled tenon its nearest corner sets the distance to the shoulder.
    into_face = Abs(safe_dot_product(direction, receiving.get_face_direction_global(face)))
    along_face = sqrt(max(scalar(0), 1 - into_face ** 2))
    distance = peg_size * (1 + (into_face + along_face) / 2) / into_face
    if safe_compare(length - distance - peg_size / 2, peg_size, Comparison.LT):
        warn_user(f"The peg in {arrangement.butt_timber.ticket.path} is less than one peg width from the end of its "
                  "tenon. Use cut_mortise_and_tenon_joint to choose the peg's size and position, or a longer tenon.")
    peg = SimplePegParameters(shape=PegShape.SQUARE, peg_positions=[(distance, scalar(0))],
                              size=peg_size, tenon_hole_offset=scalar(0))
    return arrangement, peg


def cut_basic_mortise_and_tenon_joint(
    arrangement: ButtJointTimberArrangement, *, use_peg: bool = False,
) -> Joint:
    """Cut a centered rectangular tenon with a quarter-depth reserve in the receiver.

    Start with 3/4 of the butt's in-plane size and 1/3 of the smaller transverse
    timber dimension; reduce both to fit the receiving face. The shoulder follows that entry face.
    With `use_peg`, one square peg a third as wide as the tenon face it enters, up to 1.25", one peg width
    from the shoulder.

    The drawing uses the basic pattern's stock and tenon dimensions. It offsets the tenon
    and deepens the mortise to show the configurable cutter's layout.

    [![Tenon size and position, mortise depth and shoulder position](../../../assets/joint-drawings/mortise-and-tenon.svg)](../../../assets/joint-drawings/mortise-and-tenon.svg)

    Args:
        arrangement: The butt timber gets the tenon and the receiving timber gets the mortise.
        use_peg: If True, adds one square peg through the tenon.
    """
    from .mixed import cut_mortise_and_tenon_joint
    size, length, face = _basic_tenon_dimensions(arrangement)
    peg = None
    if use_peg:
        arrangement, peg = _basic_peg(arrangement, size, length)
    return cut_mortise_and_tenon_joint(
        arrangement, tenon_size=size, tenon_length=length, mortise_depth=length,
        set_mortise_shoulder_parallel_to_face=face,
        mortise_shoulder_distance_from_centerline_or_centerplane=arrangement.receiving_timber.get_size_in_face_normal_axis(face) / 2,
        peg_parameters=peg)


def cut_basic_round_mortise_and_tenon_joint(arrangement: ButtJointTimberArrangement) -> Joint:
    """Cut a centered round tenon with a quarter-depth reserve in the receiver.

    Start with a third of the smallest cross-section dimension of either timber
    and reduce it to fit the entry face.

    [![Round tenon](../../../assets/joint-drawings/round-tenon.svg)](../../../assets/joint-drawings/round-tenon.svg)
    """
    from .mixed import cut_round_mortise_and_tenon_joint
    size, length, face = _basic_tenon_dimensions(arrangement, round_tenon=True)
    return cut_round_mortise_and_tenon_joint(
        arrangement, diameter=size[0], tenon_length=length, mortise_depth=length,
        set_mortise_shoulder_parallel_to_face=face,
        mortise_shoulder_distance_from_centerline_or_centerplane=arrangement.receiving_timber.get_size_in_face_normal_axis(face) / 2)


def cut_basic_practice_mortise_and_tenon_corner_joint_on_plane_aligned_timbers(
    arrangement: CornerJointTimberArrangement, *, use_peg: bool = False,
) -> Joint:
    """Cut a centered stopped corner tenon with shoulders on both sides.

    [![Corner mortise and tenon](../../../assets/joint-drawings/corner-tenon.svg)](../../../assets/joint-drawings/corner-tenon.svg)

    Args:
        arrangement: Plane-aligned timbers. timber1 gets the tenon and timber2 gets the mortise.
        use_peg: If True, adds one square peg through the tenon.
    """
    from .mixed import cut_practice_mortise_and_tenon_corner_joint_on_plane_aligned_timbers
    butt = ButtJointTimberArrangement(arrangement.timber1, arrangement.timber2,
                                     arrangement.timber1_end, front_face_on_butt_timber=arrangement.front_face_on_timber1)
    size, length, _ = _basic_tenon_dimensions(butt, receiving_end=arrangement.timber2_end)
    normal = arrangement.compute_normalized_timber_cross_product()
    height_face = arrangement.timber1.get_closest_oriented_long_face_from_global_direction(normal)
    height_index = arrangement.timber1.get_size_index_in_long_face_normal_axis(height_face)
    width_index = 1 - height_index
    peg = None
    if use_peg:
        butt, peg = _basic_peg(butt, size, length)
        arrangement = replace(arrangement, front_face_on_timber1=butt.front_face_on_butt_timber)
    return cut_practice_mortise_and_tenon_corner_joint_on_plane_aligned_timbers(
        arrangement, tenon_width_relative_to_joint=size[width_index],
        tenon_height_relative_to_joint=size[height_index], tenon_length=length, mortise_depth=length,
        tenon_distance_from_end=(arrangement.timber1.size[width_index] - size[width_index]) / 2,
        peg_parameters=peg)


def cut_basic_tongue_and_groove_joint(tongue_board: Board, groove_board: Board) -> Joint:
    """Cut a tongue within the shared thickness and overlap of two boards.

    [![Tongue and groove](../../../assets/joint-drawings/tongue-and-groove.svg)](../../../assets/joint-drawings/tongue-and-groove.svg)

    Args:
        tongue_board: The board that gets the tongue, on the side toward groove_board.
        groove_board: The board that gets the groove. It must overlap tongue_board across the width and in
            thickness.
    """
    from .board import cut_tongue_and_groove_joint
    other = tongue_board.transform.global_to_local(groove_board.transform.position)
    low = max(-tongue_board.size[1] / 2, other[1] - groove_board.size[1] / 2)
    high = min(tongue_board.size[1] / 2, other[1] + groove_board.size[1] / 2)
    overlap = (tongue_board.size[0] + groove_board.size[0]) / 2 - Abs(other[0])
    assert high > low and overlap > 0, "Boards must overlap in width and thickness"
    return cut_tongue_and_groove_joint(
        tongue_board, groove_board, tongue_depth=min(min(tongue_board.size[1], groove_board.size[1]) / 3, overlap),
        tongue_width=(high - low) / 3, tongue_center_offset=(low + high) / 2)


def cut_basic_practice_sliding_dovetail_joint_on_orthogonal_boards(arrangement: ButtJointBoardArrangement) -> Joint:
    """Cut a centered, untapered sliding dovetail with a 1:6 flare.

    [![Sliding dovetail](../../../assets/joint-drawings/sliding-dovetail.svg)](../../../assets/joint-drawings/sliding-dovetail.svg)
    """
    from .board.sliding_dovetail_joint import cut_practice_sliding_dovetail_joint_on_orthogonal_boards, _lateral_positive_dovetail_face
    from kumiki.measuring import locate_face
    butt, receiving = arrangement.butt_timber, arrangement.receiving_timber
    front = arrangement.front_face_on_butt_timber
    assert front is not None, "The sliding direction requires front_face_on_butt_timber"
    direction = butt.get_face_direction_global(arrangement.butt_timber_face)
    entry = receiving.get_closest_oriented_face_from_global_direction(-direction)
    lateral = _lateral_positive_dovetail_face(arrangement.butt_timber_face, front)
    width = butt.get_size_in_face_normal_axis(lateral)
    overlap = safe_dot_product(locate_face(butt, arrangement.butt_timber_face).point - locate_face(receiving, entry).point, direction)
    depth = min(receiving.get_size_in_face_normal_axis(entry) / 3, overlap, width / 2)
    assert depth > 0, "Butt board must overlap the receiving board"
    # The underlying cutter measures flare with cosine rather than tangent.
    return cut_practice_sliding_dovetail_joint_on_orthogonal_boards(
        arrangement, dovetail_depth=depth, dovetail_small_width=width / 2,
        dovetail_angle=atan(scalar(1, 6)))


def cut_basic_dovetail_corner_joint(
    arrangement: CornerJointTimberArrangement, *, half_blind: bool = False,
) -> Joint:
    """Cut evenly spaced dovetails, deriving their count and sizes from the timbers.

    Use a 1:6 flare, reduced when a narrow layout cannot accommodate that slope.

    [![Through dovetail corner](../../../assets/joint-drawings/through-dovetails.svg)](../../../assets/joint-drawings/through-dovetails.svg)
    [![Half-blind dovetail corner](../../../assets/joint-drawings/half-blind-dovetails.svg)](../../../assets/joint-drawings/half-blind-dovetails.svg)

    Args:
        arrangement: timber1 gets the dovetails and timber2 gets the sockets.
        half_blind: If True, the dovetails stop two thirds of the way through timber2, so that its outside
            face hides them. If False, they go all the way through.
    """
    from .corner.profiled_corner_joints import (
        cut_dovetail_corner_joint, SingleDovetailSizeParameter, _with_front_face_on_timber1)
    arrangement = _with_front_face_on_timber1(arrangement)
    face = arrangement.front_face_on_timber1
    assert face is not None
    span = arrangement.timber1.get_size_in_face_normal_axis(face)
    entry = arrangement.timber2.get_closest_oriented_long_face_from_global_direction(
        -arrangement.timber1.get_face_direction_global(arrangement.timber1_end))
    thickness = arrangement.timber2.get_size_in_face_normal_axis(entry)
    depth = thickness * (scalar(2, 3) if half_blind else scalar(1))
    slope = min(scalar(1, 6), span / (8 * depth))
    flare = 2 * depth * slope
    count = max(1, int(span / max(thickness * 2, flare * 2) + scalar(1, 2)))
    pitch = span / count
    small_width = (pitch - flare) / 2
    return cut_dovetail_corner_joint(arrangement,
        distances=[pitch / 2] + [pitch] * (count - 1),
        dovetails=[SingleDovetailSizeParameter(angle=atan(slope), small_width=small_width,
                                             depth=depth if half_blind else None)] * count)


def _profiled_corner_span_and_depth(arrangement: CornerJointTimberArrangement) -> Tuple[Numeric, Numeric]:
    """Return (timber1's size across the profile layout, two thirds of timber2's thickness where the profile enters)."""
    from .corner.profiled_corner_joints import _with_front_face_on_timber1
    arrangement = _with_front_face_on_timber1(arrangement)
    face = arrangement.front_face_on_timber1
    assert face is not None
    entry = arrangement.timber2.get_closest_oriented_long_face_from_global_direction(
        -arrangement.timber1.get_face_direction_global(arrangement.timber1_end))
    return (arrangement.timber1.get_size_in_face_normal_axis(face),
            arrangement.timber2.get_size_in_face_normal_axis(entry) * scalar(2, 3))


def cut_basic_practice_hammerhead_corner_joint(arrangement: CornerJointTimberArrangement) -> Joint:
    """Cut one centered half-blind hammerhead (木口蟻 / Kiguchi Ari), sized from the timbers.

    The head is half of timber1 wide and the neck a quarter, reaching two thirds into timber2.

    [![Hammerhead corner](../../../assets/joint-drawings/kiguchi-ari.svg)](../../../assets/joint-drawings/kiguchi-ari.svg)
    """
    from .corner.profiled_corner_joints import (
        cut_practice_single_hammerhead_corner_joint, SingleHammerheadSizeParameter)
    span, depth = _profiled_corner_span_and_depth(arrangement)
    return cut_practice_single_hammerhead_corner_joint(arrangement, SingleHammerheadSizeParameter(
        hammer_large_width=span / 2, hammer_small_width=span / 4, hammer_head_length=depth * scalar(2, 3),
        hammer_total_length=depth))


def cut_basic_practice_gooseneck_corner_joint(arrangement: CornerJointTimberArrangement) -> Joint:
    """Cut one centered half-blind gooseneck (鎌枘組み / Kama Hozo Kumi), sized from the timbers.

    The head is half of timber1 wide and the neck a quarter, reaching two thirds into timber2.

    [![Gooseneck corner](../../../assets/joint-drawings/kama-hozo-kumi.svg)](../../../assets/joint-drawings/kama-hozo-kumi.svg)
    """
    from .corner.profiled_corner_joints import (
        cut_practice_single_gooseneck_corner_joint, SingleGooseneckSizeParameter)
    span, depth = _profiled_corner_span_and_depth(arrangement)
    return cut_practice_single_gooseneck_corner_joint(arrangement, SingleGooseneckSizeParameter(
        gooseneck_length=depth, gooseneck_small_width=span / 4, gooseneck_large_width=span / 2,
        gooseneck_head_length=depth / 2))


cut_basic_practice_木口蟻_joint = cut_basic_practice_hammerhead_corner_joint
cut_basic_practice_kiguchi_ari_joint = cut_basic_practice_hammerhead_corner_joint
cut_basic_practice_鎌枘組み_joint = cut_basic_practice_gooseneck_corner_joint
cut_basic_practice_kama_hozo_kumi_joint = cut_basic_practice_gooseneck_corner_joint


def _keyed_butt_splice_width_and_depth(arrangement: SpliceJointTimberArrangement) -> Tuple[Numeric, Numeric]:
    """Return (timber1's size across the key layout, a third of its thickness under the front face)."""
    from .splice.profiled_keyed_splice_joints import _side_face_on_timber1
    front_face = arrangement.front_face_on_timber1 or TimberLongFace.FRONT
    return (arrangement.timber1.get_size_in_face_normal_axis(_side_face_on_timber1(arrangement)),
            arrangement.timber1.get_size_in_face_normal_axis(front_face) / scalar(3))


def cut_basic_practice_dovetail_keyed_butt_splice_joint_on_parallel_and_face_aligned_timbers(
    arrangement: SpliceJointTimberArrangement,
) -> Joint:
    """Cut a butt splice with one centered dovetail key (千切り継ぎ / Chigiri Tsugi), sized from timber1.

    With W the width of the front face: the key is W/4 wide on the splice plane, flares at 15
    degrees, and is W long, half in each timber. It is let in a third of timber1's thickness.

    [![Dovetail keyed butt splice](../../../assets/joint-drawings/chigiri-tsugi.svg)](../../../assets/joint-drawings/chigiri-tsugi.svg)
    """
    from .splice.profiled_keyed_splice_joints import (
        cut_practice_single_dovetail_keyed_butt_splice_joint_on_parallel_and_face_aligned_timbers,
        DovetailSpliceKeySizeParameter)
    width, depth = _keyed_butt_splice_width_and_depth(arrangement)
    return cut_practice_single_dovetail_keyed_butt_splice_joint_on_parallel_and_face_aligned_timbers(
        arrangement, DovetailSpliceKeySizeParameter(
            angle=degrees(15), small_width=width / 4, total_length=width, depth=depth))


def cut_basic_practice_hammerhead_keyed_butt_splice_joint_on_parallel_and_face_aligned_timbers(
    arrangement: SpliceJointTimberArrangement,
) -> Joint:
    """Cut a butt splice with one centered hammerhead key, sized from timber1.

    With W the width of the front face: each head is W/2 wide and W/4 long, the neck is W/4
    wide, and the key is W long, half in each timber. It is let in a third of timber1's thickness.

    [![Hammerhead keyed butt splice](../../../assets/joint-drawings/hammerhead-keyed-butt-splice.svg)](../../../assets/joint-drawings/hammerhead-keyed-butt-splice.svg)
    """
    from .splice.profiled_keyed_splice_joints import (
        cut_practice_single_hammerhead_keyed_butt_splice_joint_on_parallel_and_face_aligned_timbers,
        HammerheadSpliceKeySizeParameter)
    width, depth = _keyed_butt_splice_width_and_depth(arrangement)
    return cut_practice_single_hammerhead_keyed_butt_splice_joint_on_parallel_and_face_aligned_timbers(
        arrangement, HammerheadSpliceKeySizeParameter(
            hammer_large_width=width / 2, hammer_small_width=width / 4, hammer_head_length=width / 4,
            hammer_total_length=width, hammer_depth=depth))


cut_basic_practice_千切り継ぎ_on_parallel_and_face_aligned_timbers = cut_basic_practice_dovetail_keyed_butt_splice_joint_on_parallel_and_face_aligned_timbers
cut_basic_practice_chigiri_tsugi_on_parallel_and_face_aligned_timbers = cut_basic_practice_dovetail_keyed_butt_splice_joint_on_parallel_and_face_aligned_timbers


def cut_basic_practice_roundover_decoration(timber: BlockLike, edges: List[TimberEdge]) -> Joint:
    """Round selected edges with a radius one quarter of their smallest adjacent dimension.

    Args:
        timber: The timber to cut.
        edges: The edges to round.
    """
    from .decorative.decorative_joints import cut_practice_roundover_decoration, _EDGE_ADJACENT_FACES
    assert edges, "Select at least one edge"
    dimensions = [timber.get_size_in_face_normal_axis(face) for edge in edges for face in _EDGE_ADJACENT_FACES[edge]]
    return cut_practice_roundover_decoration(timber, edges, min(dimensions) / 4)


def cut_basic_practice_rounded_end_decoration(
    timber: BlockLike, rounded_face: TimberFace, rounded_end: TimberFace,
) -> Joint:
    """Cut a centered semicircular end spanning the selected profile.

    [![Rounded end](../../../assets/joint-drawings/rounded-end.svg)](../../../assets/joint-drawings/rounded-end.svg)

    Args:
        timber: The timber to cut.
        rounded_face: The face that shows the curved outline.
        rounded_end: The end to round.
    """
    from .decorative.decorative_joints import cut_practice_rounded_end_decoration
    span_face = rounded_end.rotate_about(rounded_face)
    radius = max(timber.get_half_rough_size_in_face_normal_axis(span_face),
                 timber.get_half_rough_size_in_face_normal_axis(span_face.get_opposite_face()))
    return cut_practice_rounded_end_decoration(timber, rounded_face, rounded_end, radius, radius)


def cut_basic_practice_rafter_tail_scallop_corner_end_decoration(
    timber: BlockLike, short_edge: TimberShortEdge,
) -> Joint:
    """Cut a quarter-depth scallop extending one profile depth along the timber.

    [![Rafter tail scallop](../../../assets/joint-drawings/rafter-scallop.svg)](../../../assets/joint-drawings/rafter-scallop.svg)

    Args:
        timber: The timber to cut.
        short_edge: The edge to scallop, where the timber's end meets a long face.
    """
    from .decorative.decorative_joints import cut_practice_rafter_tail_scallop_corner_end_decoration
    depth = timber.get_size_in_face_normal_axis(short_edge.long_face)
    return cut_practice_rafter_tail_scallop_corner_end_decoration(
        timber, short_edge, scallop_height=depth / 4, scallop_length=min(depth, timber.length))


def cut_basic_practice_blind_dadoed_and_rebated_scarf_joint_on_parallel_and_face_aligned_timbers(
    arrangement: SpliceJointTimberArrangement,
) -> Joint:
    """
    Creates a blind dadoed and rebated scarf joint (隠し金輪継ぎ / Kakushi Kanawa Tsugi) with default proportions.

    With WF the width of timber1's front face: the scarf is 2 WF long between its tips, centered on timber1's end;
    the peg hole is WF/6 wide and WF/7 deep (the rebated shoulders' depth); the dadoes are WF/8 deep. The middle cut is on the centerline. An unset front face defaults to FRONT.

    [![Blind dadoed and rebated scarf](../../../assets/joint-drawings/kakushi-kanawa-tsugi.svg)](../../../assets/joint-drawings/kakushi-kanawa-tsugi.svg)

    Args:
        arrangement: Splice joint arrangement. Timbers must be face-aligned with parallel axes.

    Returns:
        Joint object containing the two CutTimbers and the peg.
    """
    front_face = arrangement.front_face_on_timber1 or TimberLongFace.FRONT
    top_face = arrangement.top_face_on_timber1 or front_face.rotate_right()
    front_width = arrangement.timber1.get_size_in_face_normal_axis(top_face.to.face())
    #top_width = arrangement.timber1.get_size_in_face_normal_axis(front_face.to.face())
    return cut_practice_blind_dadoed_and_rebated_scarf_joint_on_parallel_and_face_aligned_timbers(
        replace(arrangement, front_face_on_timber1=front_face),
        rebated_shoulder_depth=front_width / scalar(7),
        rebated_shoulder_width=front_width / scalar(6),
        scarf_length=front_width * scalar(2) - front_width / scalar(4),
        dado_depth=front_width / scalar(8),
    )


cut_basic_practice_隠し金輪継ぎ_on_parallel_and_face_aligned_timbers = cut_basic_practice_blind_dadoed_and_rebated_scarf_joint_on_parallel_and_face_aligned_timbers
cut_basic_practice_kakushi_kanawa_tsugi_on_parallel_and_face_aligned_timbers = cut_basic_practice_blind_dadoed_and_rebated_scarf_joint_on_parallel_and_face_aligned_timbers


def cut_basic_practice_blind_dadoed_and_rebated_scarf_joint_on_coaxial_matched_square_timbers(
    arrangement: SpliceJointTimberArrangement,
) -> Joint:
    """
    Creates a blind dadoed and rebated scarf joint (箱隠し継ぎ / Hako Kakushi Tsugi) with default
    proportions on square timbers.

    Args:
        arrangement: Splice joint arrangement. Timbers must share a centerline and a square cross-section.

    Returns:
        Joint object containing the two CutTimbers and the peg.
    """
    arrangement_check(arrangement.check_coaxial_and_matched(), arrangement)
    arrangement_check(arrangement.check_square(), arrangement)
    return cut_basic_practice_blind_dadoed_and_rebated_scarf_joint_on_parallel_and_face_aligned_timbers(arrangement)


cut_basic_practice_箱隠し継ぎ_on_coaxial_matched_square_timbers = cut_basic_practice_blind_dadoed_and_rebated_scarf_joint_on_coaxial_matched_square_timbers
cut_basic_practice_hako_kakushi_tsugi_on_coaxial_matched_square_timbers = cut_basic_practice_blind_dadoed_and_rebated_scarf_joint_on_coaxial_matched_square_timbers


def cut_basic_practice_L_shaped_dadoed_and_rebated_scarf_joint_on_coaxial_matched_timbers(
    arrangement: SpliceJointTimberArrangement,
) -> Joint:
    """
    Creates an L-shaped dadoed and rebated scarf joint with default proportions.

    With W the wider of timber1's two faces and N the narrower: the scarf is 2.5 W long between its tips,
    centered on timber1's end; the dadoes are N/8 deep and N/6 wide, which sets the rebated shoulders' depth; the
    keys are square. On each face the dado nearer the middle ends on the face's centerline. An unset
    front face defaults to FRONT.

    [![L-shaped dadoed and rebated scarf](../../../assets/joint-drawings/hakosen-tsugi.svg)](../../../assets/joint-drawings/hakosen-tsugi.svg)

    Args:
        arrangement: Splice joint arrangement. Timbers must be coaxial and matched.

    Returns:
        Joint object containing the two CutTimbers and the two keys.
    """
    front_face = arrangement.front_face_on_timber1 or TimberLongFace.FRONT
    top_face = arrangement.top_face_on_timber1 or front_face.rotate_right()
    front_width = arrangement.timber1.get_size_in_face_normal_axis(top_face.to.face())
    top_width = arrangement.timber1.get_size_in_face_normal_axis(front_face.to.face())
    wide, narrow = (front_width, top_width) if front_width > top_width else (top_width, front_width)
    tip_length = wide * scalar(5, 2)
    dado_width = narrow / scalar(6)
    # dado_width is the shoulder depth over the cosine of the scarf angle, whose sine is depth / tip_length.
    rebated_shoulder_depth = dado_width * tip_length / sqrt(tip_length ** 2 + dado_width ** 2)
    dado_depth = narrow / scalar(8)
    return cut_practice_L_shaped_dadoed_and_rebated_scarf_joint_on_coaxial_matched_timbers(
        replace(arrangement, front_face_on_timber1=front_face),
        scarf_length=tip_length - scalar(2) * dado_depth,
        rebated_shoulder_depth=rebated_shoulder_depth,
        front_face_joint_centerline_lateral_distance_from_outer_face=front_width / scalar(2) - dado_width,
        top_face_joint_centerline_lateral_distance_from_outer_face=top_width / scalar(2) - dado_width,
        dado_depth=dado_depth,
    )


def cut_basic_practice_L_shaped_dadoed_and_rebated_scarf_joint_on_coaxial_matched_square_timbers(
    arrangement: SpliceJointTimberArrangement,
) -> Joint:
    """
    Creates an L-shaped dadoed and rebated scarf joint (箱栓継ぎ / Hakosen Tsugi) with default
    proportions on square timbers.

    With W the timbers' width: the scarf is 2.5 W long between its tips, centered on timber1's end; the L is W/3 thick
    below and behind the tongue; the dadoes are W/8 deep and W/6 wide; the keys are square.

    [![L-shaped dadoed and rebated scarf](../../../assets/joint-drawings/hakosen-tsugi.svg)](../../../assets/joint-drawings/hakosen-tsugi.svg)

    Args:
        arrangement: Splice joint arrangement. Timbers must be coaxial, matched and square.

    Returns:
        Joint object containing the two CutTimbers and the two keys.
    """
    arrangement_check(arrangement.check_square(), arrangement)
    return cut_basic_practice_L_shaped_dadoed_and_rebated_scarf_joint_on_coaxial_matched_timbers(arrangement)


cut_basic_practice_箱栓継ぎ_on_coaxial_matched_square_timbers = cut_basic_practice_L_shaped_dadoed_and_rebated_scarf_joint_on_coaxial_matched_square_timbers
cut_basic_practice_hakosen_tsugi_on_coaxial_matched_square_timbers = cut_basic_practice_L_shaped_dadoed_and_rebated_scarf_joint_on_coaxial_matched_square_timbers


def cut_basic_practice_stub_tenoned_scarf_joint_on_aligned_timbers(
    arrangement: SpliceJointTimberArrangement,
) -> Joint:
    """
    Creates a stub tenoned scarf joint (台持ち継ぎ / Daimochi Tsugi) with default proportions.

    With W the timbers' size toward the top face and T their size toward the front face: the scarf is
    2.5 W long, centered on timber1's end; the shoulders are W/5 high; the step is W/8 long at 45
    degrees; each tip has one stub tenon T/4 wide and T/4 long; the pins are T/4 square and W/3 long.
    An unset front face defaults to FRONT.

    [![Stub tenoned scarf](../../../assets/joint-drawings/daimochi-tsugi.svg)](../../../assets/joint-drawings/daimochi-tsugi.svg)

    Args:
        arrangement: Splice joint arrangement. Timbers must be face-aligned with parallel axes.

    Returns:
        Joint object containing the two CutTimbers and the two pins.
    """
    front_face = arrangement.front_face_on_timber1 or TimberLongFace.FRONT
    top_face = arrangement.top_face_on_timber1 or front_face.rotate_right()
    W = arrangement.timber1.get_size_in_face_normal_axis(top_face.to.face())
    T = arrangement.timber1.get_size_in_face_normal_axis(front_face.to.face())
    return cut_practice_stub_tenoned_scarf_joint_on_aligned_timbers(
        replace(arrangement, front_face_on_timber1=front_face),
        scarf_length=W * scalar(5, 2),
        shoulder_height=W / scalar(5),
        step_length=W / scalar(8),
        stub_tenons=SpliceLapStubTenonParameters.single_stub_tenon(T / scalar(4)),
        stub_tenon_depth=T / scalar(4),
    )


cut_basic_practice_台持ち継ぎ_on_aligned_timbers = cut_basic_practice_stub_tenoned_scarf_joint_on_aligned_timbers
cut_basic_practice_daimochi_tsugi_on_aligned_timbers = cut_basic_practice_stub_tenoned_scarf_joint_on_aligned_timbers
