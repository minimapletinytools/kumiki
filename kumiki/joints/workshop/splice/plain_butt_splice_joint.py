"""
Kumiki - Plain butt splice joint construction function
"""

from typing import Optional

from kumiki.timber import *
from kumiki.construction import *
from kumiki.rule import *
from kumiki.measuring import locate_top_center_position, locate_bottom_center_position
from kumiki.user_warnings import warn_user
from kumiki.csg.cutcsg import HalfSpace
from kumiki.csg.print_clearance import with_print_clearance


def cut_plain_butt_splice_joint_on_aligned_timbers(
    arrangement: SpliceJointTimberArrangement,
    splice_point: Optional[V3] = None,
    *,
    joint_center_relative_to_timber1_end: Optional[Numeric] = None,
) -> Joint:
    """
    Creates a plain butt splice joint between two parallel timbers cut at a shared plane.

    Both timbers are cut at the splice plane, creating a flush end-to-end connection.

    [![Butt splice](../../../assets/joint-drawings/butt-splice.svg)](../../../assets/joint-drawings/butt-splice.svg)

    Args:
        arrangement: Splice joint arrangement with timber1, timber2, timber1_end, timber2_end.
                     Timbers must have parallel length axes.
        splice_point: Deprecated, use joint_center_relative_to_timber1_end. World-space point
            where the splice occurs, projected onto timber1's centerline.
        joint_center_relative_to_timber1_end: Distance from timber1's end inward to the splice
            plane. None for the midpoint between the two timber ends, which is 0 when they meet.

    Returns:
        Joint object containing the two CutTimbers.

    Raises:
        ValueError: If the timbers do not have parallel length axes.
    """
    from kumiki.construction import _are_directions_parallel

    timberA = arrangement.timber1
    timberA_end = arrangement.timber1_end
    timberB = arrangement.timber2
    timberB_end = arrangement.timber2_end

    if not _are_directions_parallel(timberA.get_length_direction_global(), timberB.get_length_direction_global()):
        raise ValueError("Timbers must have parallel length axes for a splice joint")

    if timberA_end == TimberEnd.TOP:
        endA_position = locate_top_center_position(timberA).position
    else:
        endA_position = locate_bottom_center_position(timberA).position

    if timberB_end == TimberEnd.TOP:
        endB_position = locate_top_center_position(timberB).position
    else:
        endB_position = locate_bottom_center_position(timberB).position

    length_dir_norm = safe_normalize_vector(timberA.get_length_direction_global())

    if splice_point is None and joint_center_relative_to_timber1_end is not None:
        splice_point = endA_position - timberA.get_face_direction_global(timberA_end) * joint_center_relative_to_timber1_end
    elif splice_point is None:
        splice_point = (endA_position + endB_position) / 2
    else:
        warn_user("splice_point is deprecated: pass joint_center_relative_to_timber1_end, the distance from "
                  "timber1's end inward to the splice", FutureWarning)
        arrangement_check(None if joint_center_relative_to_timber1_end is None
                          else "pass joint_center_relative_to_timber1_end or splice_point, not both")
        to_splice = splice_point - timberA.get_bottom_position_global()
        distance_along_centerline = safe_dot_product(to_splice, length_dir_norm)
        projected_point = timberA.get_bottom_position_global() + length_dir_norm * distance_along_centerline

        distance_from_centerline = safe_magnitude(splice_point - projected_point)
        if not safe_zero_test(distance_from_centerline):
            warn_user(
                f"The splice point is {float(distance_from_centerline) * 1000:.1f} mm off "
                f"{timberA.ticket.path}'s centerline, so the nearest point on it is used."
            )
            splice_point = projected_point

    centerline_distance = safe_magnitude(
        (splice_point - timberA.get_bottom_position_global()) -
        length_dir_norm * safe_dot_product(splice_point - timberA.get_bottom_position_global(), length_dir_norm) -
        ((splice_point - timberB.get_bottom_position_global()) -
         length_dir_norm * safe_dot_product(splice_point - timberB.get_bottom_position_global(), length_dir_norm))
    )

    max_dimension = max(timberA.size[0], timberA.size[1], timberB.size[0], timberB.size[1])
    if centerline_distance > max_dimension / scalar(2):
        warn_user(
            f"{timberA.ticket.path} and {timberB.ticket.path} may not overlap: their centerlines "
            f"are {float(centerline_distance) * 1000:.1f} mm apart. Check the joint's geometry.",
            FrameWarning,
        )

    distance_A_from_bottom = safe_dot_product(splice_point - timberA.get_bottom_position_global(), timberA.get_length_direction_global())
    distance_B_from_bottom = safe_dot_product(splice_point - timberB.get_bottom_position_global(), timberB.get_length_direction_global())

    endA_direction = timberA.get_face_direction_global(timberA_end)
    endB_direction = timberB.get_face_direction_global(timberB_end)

    # timberA's end takes the print clearance: an end cut can't, so it is cut again where it is.
    up = TimberEnd.TOP == timberA_end
    end_A = with_print_clearance(HalfSpace(normal=create_v3(0, 0, 1 if up else -1),
                                           offset=distance_A_from_bottom if up else -distance_A_from_bottom))
    cutA = Cutting(
        timber=timberA,
        maybe_top_end_cut_distance_from_bottom=distance_A_from_bottom if timberA_end == TimberEnd.TOP else None,
        maybe_bottom_end_cut_distance_from_bottom=distance_A_from_bottom if timberA_end == TimberEnd.BOTTOM else None,
        negative_csg=end_A,
        assembly_freedom=AssemblyFreedom.translation(-endA_direction, freed_after=scalar(0)),
        label=CutCSGLabel("splice_cross_cut"),
    )

    cutB = Cutting(
        timber=timberB,
        maybe_top_end_cut_distance_from_bottom=distance_B_from_bottom if timberB_end == TimberEnd.TOP else None,
        maybe_bottom_end_cut_distance_from_bottom=distance_B_from_bottom if timberB_end == TimberEnd.BOTTOM else None,
        negative_csg=None,
        assembly_freedom=AssemblyFreedom.translation(-endB_direction, freed_after=scalar(0)),
        label=CutCSGLabel("splice_cross_cut"),
    )

    return Joint(
        cuttings={"timberA": cutA, "timberB": cutB},
        ticket=JointTicket(joint_type="plain_butt_splice"),
        jointAccessories={},
    )
