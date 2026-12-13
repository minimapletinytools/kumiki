"""
Kumiki - Lapped splice joints whose tongue is an extruded profile, with optional stub tenons in the lap:
the lapped gooseneck (Koshikake Kama Tsugi) and the lapped dovetail (Koshikake Mechigai Ari Tsugi)
"""

from kumiki.construction import arrangement_error
from typing_extensions import deprecated
from typing import List, Optional

from kumiki.timber import *
from kumiki.construction import *
from kumiki.rule import *
from kumiki.measuring import (
    locate_top_center_position,
    mark_distance_from_face_in_normal_direction,
    locate_into_face,
)
from ..shavings import (
    chop_lap_on_timber_end,
    chop_profile_on_timber_face,
    chop_timber_end_with_prism,
)
from ..shavings.shavings import (
    draw_gooseneck_polygon,
    check_timber_overlap_for_splice_joint_is_sensible,
)
from ..shavings.relief import warn_if_arrangement_timbers_imperfect
from kumiki.user_warnings import warn_user
from kumiki.csg.print_clearance import with_print_clearance, with_print_clearance_on_contacts
from .splice_lap_stub_tenon_parameters import SpliceLapStubTenonParameters, splice_lap_stub_tenon_prisms


# TODO rename this half_lapped_japanese_splice_joints or osmething
# TODO rename to half_lapped_gooseneck_splice_joint_with_stub_tenon / koshikake_mechigai_kama_tsugi now it takes stub tenons
# you can keep the current alias that cuts it with out the lap

def _check_lapped_profile_arrangement(arrangement: SpliceJointTimberArrangement, name: str) -> None:
    """Raise unless the timbers are face aligned and parallel, with the tongue's face set."""
    arrangement_check(arrangement.check_face_aligned_and_parallel_axis(), arrangement)
    warn_if_arrangement_timbers_imperfect(arrangement)
    if arrangement.front_face_on_timber1 is None:
        raise arrangement_error(f"arrangement.front_face_on_timber1 must be set to determine the {name} face", arrangement)


def _cut_lapped_profile_splice(
    arrangement: SpliceJointTimberArrangement,
    name: str,
    joint_type: str,
    profile: List[List[V2]],
    profile_length: Numeric,
    lap_length: Numeric,
    lateral_offset: Numeric,
    depth: Optional[Numeric],
    stub_tenons: Optional[SpliceLapStubTenonParameters],
) -> Joint:
    """Cut a lapped splice whose tongue is `profile`, as convex polygons running `profile_length` from the lap.

    `name` ("gooseneck", "dovetail") goes into the cut labels and messages.
    """
    tongue_timber = arrangement.timber1
    receiving_timber = arrangement.timber2
    tongue_timber_end = arrangement.timber1_end
    receiving_timber_end = arrangement.timber2_end
    tongue_timber_face = arrangement.front_face_on_timber1
    assert tongue_timber_face is not None

    if depth is not None and depth <= 0:
        raise ValueError(f"{name}_depth must be positive if provided, got {depth}")
    if stub_tenons is not None:
        if lap_length <= 0:
            raise ValueError("stub_tenons need a lap: lap_length must be positive")
        stub_tenons.check_fits(tongue_timber.get_size_in_face_normal_axis(tongue_timber_face.rotate_right()))

    overlap_error = check_timber_overlap_for_splice_joint_is_sensible(
        tongue_timber, receiving_timber, tongue_timber_end, receiving_timber_end
    )
    if overlap_error:
        warn_user(f"The {name} joint between {tongue_timber.ticket.path} and "
                  f"{receiving_timber.ticket.path} may not be sensible: {overlap_error}", FrameWarning)

    tongue_direction_global = -receiving_timber.get_face_direction_global(receiving_timber_end)
    lateral_offset_direction_global = receiving_timber.get_face_direction_global(tongue_timber_face.rotate_right())

    if receiving_timber_end == TimberEnd.TOP:
        receiving_timber_end_position_global = locate_top_center_position(receiving_timber).position
    else:
        receiving_timber_end_position_global = receiving_timber.get_bottom_position_global()

    tongue_starting_position_on_receiving_timber_centerline_with_lateral_offset_global = (
        receiving_timber_end_position_global
        + tongue_direction_global * lap_length
        + lateral_offset_direction_global * lateral_offset
    )

    if depth is None:
        depth = tongue_timber.get_size_in_face_normal_axis(
            tongue_timber_face.to.face()
        ) / scalar(2)

    tongue_starting_position_on_receiving_timber = (
        (tongue_starting_position_on_receiving_timber_centerline_with_lateral_offset_global - receiving_timber.get_bottom_position_global()).T
        * receiving_timber.get_length_direction_global()
    )[0, 0]

    tongue_cutting_plane = locate_into_face(depth, tongue_timber_face, tongue_timber)
    tongue_face_direction = tongue_timber.get_face_direction_global(tongue_timber_face)
    receiving_face_direction = -tongue_face_direction
    receiving_face = receiving_timber.get_closest_oriented_face_from_global_direction(receiving_face_direction)
    marking = mark_distance_from_face_in_normal_direction(tongue_cutting_plane, receiving_timber, receiving_face)
    receiving_timber_lap_depth = Abs(marking.distance)

    if receiving_timber_end == TimberEnd.TOP:
        receiving_timber_shoulder_from_end = receiving_timber.length - tongue_starting_position_on_receiving_timber
    else:
        receiving_timber_shoulder_from_end = tongue_starting_position_on_receiving_timber

    receiving_timber_lap_face_direction = -tongue_timber.get_face_direction_global(tongue_timber_face)
    receiving_timber_lap_face = receiving_timber.get_closest_oriented_face_from_global_direction(receiving_timber_lap_face_direction)

    if lap_length > 0:
        receiving_timber_lap_prism, receiving_timber_end_cut = chop_lap_on_timber_end(
            lap_timber=receiving_timber,
            lap_timber_end=receiving_timber_end,
            lap_timber_face=receiving_timber_lap_face,
            lap_length=lap_length,
            lap_shoulder_position_from_lap_timber_end=receiving_timber_shoulder_from_end,
            lap_depth=receiving_timber_lap_depth,
            label=CutCSGLabel(f"{name}_lap"),
        )
    else:
        receiving_timber_end_cut = None

    tongue_lap_start_global = receiving_timber_end_position_global
    tongue_lap_start_on_tongue_timber = (
        (tongue_lap_start_global - tongue_timber.get_bottom_position_global()).T
        * tongue_timber.get_length_direction_global()
    )[0, 0]

    if tongue_timber_end == TimberEnd.TOP:
        tongue_timber_lap_shoulder_from_end = tongue_timber.length - tongue_lap_start_on_tongue_timber
    else:
        tongue_timber_lap_shoulder_from_end = tongue_lap_start_on_tongue_timber

    tongue_timber_lap_prism, _ = chop_lap_on_timber_end(
        lap_timber=tongue_timber,
        lap_timber_end=tongue_timber_end,
        lap_timber_face=TimberFace(tongue_timber_face.value),
        lap_length=lap_length + profile_length,
        lap_shoulder_position_from_lap_timber_end=tongue_timber_lap_shoulder_from_end,
        lap_depth=depth,
        label=CutCSGLabel(f"{name}_lap"),
    )

    # Stubs stand in the tongue timber's lap, the side away from its tongue face, beside its shoulder,
    # and slot through the receiving timber's lap.
    stub_prisms_on_receiving_timber: List[CutCSG] = []
    if stub_tenons is not None:
        tongue_face_size = tongue_timber.get_size_in_face_normal_axis(tongue_timber_face)
        centerline_point = (
            tongue_timber.get_bottom_position_global()
            + tongue_timber.get_length_direction_global() * tongue_lap_start_on_tongue_timber
            + tongue_direction_global * lap_length / scalar(2)
            - tongue_timber.get_face_direction_global(tongue_timber_face) * tongue_face_size / scalar(2)
        )
        stub_prisms, stub_prisms_named = splice_lap_stub_tenon_prisms(
            stub_tenons, centerline_point,
            into_stub_timber=-tongue_direction_global,
            into_lap=tongue_timber.get_face_direction_global(tongue_timber_face),
            lateral=tongue_timber.get_face_direction_global(tongue_timber_face.rotate_right()),
            lap_length=lap_length, lap_depth=tongue_face_size - depth,
        )
        tongue_timber_lap_prism = Difference(
            tongue_timber_lap_prism,
            [adopt_csg(None, tongue_timber.transform, prism) for prism in stub_prisms_named],
            label=CutCSGLabel(f"{name}_lap_waste"),
        )
        stub_prisms_on_receiving_timber = [adopt_csg(None, receiving_timber.transform, prism) for prism in stub_prisms]

    tongue_profile_y_position = tongue_timber_lap_shoulder_from_end + lap_length

    tongue_profile_csg = chop_profile_on_timber_face(
        timber=tongue_timber,
        end=tongue_timber_end,
        face=tongue_timber_face.to.face(),
        profile=profile,
        depth=depth,
        profile_y_offset_from_end=-tongue_profile_y_position,
        label=CutCSGLabel(name),
    )

    tongue_profile_prism = chop_timber_end_with_prism(
        timber=tongue_timber,
        end=tongue_timber_end,
        distance_from_end_to_cut=-(tongue_profile_y_position),
        label=CutCSGLabel(f"{name}_shoulder"),
        is_shoulder=True,
    )

    tongue_profile_difference_csg = Difference(
        tongue_profile_prism, [tongue_profile_csg],
        label=CutCSGLabel(f"{name}_waste"),
    )

    tongue_timber_combined_csg = SolidUnion([tongue_timber_lap_prism, tongue_profile_difference_csg])

    tongue_extension_from_receiving_end = lap_length + profile_length
    tongue_end_position_from_timber_end = tongue_timber_lap_shoulder_from_end - tongue_extension_from_receiving_end

    if tongue_timber_end == TimberEnd.TOP:
        tongue_end_cut_local_z = tongue_timber.length - tongue_end_position_from_timber_end
    else:
        tongue_end_cut_local_z = tongue_end_position_from_timber_end

    receiving_end_cut_local_z = None
    if receiving_timber_end_cut is not None:
        receiving_end_cut_local_z = (
            receiving_timber_end_cut.offset
            if receiving_timber_end == TimberEnd.TOP
            else -receiving_timber_end_cut.offset
        )

    tongue_csg_on_receiving_timber = adopt_csg(tongue_timber.transform, receiving_timber.transform, tongue_profile_csg)

    if lap_length > 0:
        receiving_timber_negative_csg: CutCSG = SolidUnion(
            [receiving_timber_lap_prism, tongue_csg_on_receiving_timber, *stub_prisms_on_receiving_timber]
        )
    else:
        receiving_timber_negative_csg = tongue_csg_on_receiving_timber

    tongue_timber_freedom = AssemblyFreedom.translation(tongue_face_direction, freed_after=depth)
    receiving_timber_freedom = AssemblyFreedom.translation(-tongue_face_direction, freed_after=depth)

    receiving_timber_cut_obj = Cutting(
        timber=receiving_timber,
        maybe_top_end_cut_distance_from_bottom=receiving_end_cut_local_z if receiving_timber_end == TimberEnd.TOP else None,
        maybe_bottom_end_cut_distance_from_bottom=receiving_end_cut_local_z if receiving_timber_end == TimberEnd.BOTTOM else None,
        negative_csg=receiving_timber_negative_csg,
        label=CutCSGLabel(f"{name}_socket_cut"),
        assembly_freedom=receiving_timber_freedom,
    )
    tongue_timber_cut_obj = Cutting(
        timber=tongue_timber,
        maybe_top_end_cut_distance_from_bottom=tongue_end_cut_local_z if tongue_timber_end == TimberEnd.TOP else None,
        maybe_bottom_end_cut_distance_from_bottom=tongue_end_cut_local_z if tongue_timber_end == TimberEnd.BOTTOM else None,
        negative_csg=tongue_timber_combined_csg,
        label=CutCSGLabel(f"{name}_cut"),
        assembly_freedom=tongue_timber_freedom,
    )

    return with_print_clearance_on_contacts(Joint(
        cuttings={
            receiving_timber.ticket.path: with_print_clearance(receiving_timber_cut_obj),
            tongue_timber.ticket.path: tongue_timber_cut_obj,
        },
        ticket=JointTicket(joint_type=joint_type),
        jointAccessories={},
    ))


def cut_lapped_gooseneck_joint_on_aligned_timbers(
    arrangement: SpliceJointTimberArrangement,
    gooseneck_length: Numeric,
    gooseneck_small_width: Numeric,
    gooseneck_large_width: Numeric,
    gooseneck_head_length: Numeric,
    lap_length: Numeric = scalar(0),
    gooseneck_lateral_offset: Numeric = scalar(0),
    gooseneck_depth: Optional[Numeric] = None,
    stub_tenons: Optional[SpliceLapStubTenonParameters] = None,
) -> Joint:
    """
    Creates a lapped gooseneck joint (腰掛鎌継ぎ / Koshikake Kama Tsugi) between two timbers.

    This is a traditional Japanese timber joint that combines a lap joint with a gooseneck-shaped
    profile. The gooseneck profile provides mechanical interlock while the lap provides additional
    bearing surface.

    [![Lapped gooseneck profile and receiving socket with head, neck, and depth dimensions](../../../assets/joint-drawings/lapped-gooseneck.svg)](../../../assets/joint-drawings/lapped-gooseneck.svg)

    Args:
        arrangement: Splice arrangement where timber1 is the gooseneck timber,
            timber2 is the receiving timber, timber1_end/timber2_end are the joined
            ends, and front_face_on_timber1 is the face on timber1 where the
            gooseneck profile is visible.
        gooseneck_length: Length of the gooseneck shape (does not include lap length)
        gooseneck_small_width: Width of the narrow end of the gooseneck taper
        gooseneck_large_width: Width of the wide end of the gooseneck taper
        gooseneck_head_length: Length of the head portion of the gooseneck
        lap_length: Length of the lap portion of the joint
        gooseneck_lateral_offset: Lateral offset of gooseneck profile
        gooseneck_depth: Optional depth of the gooseneck cut. If None, defaults to half the timber dimension
                        perpendicular to arrangement.front_face_on_timber1
        stub_tenons: Stub tenons standing in the gooseneck timber's lap, slotting through the receiving timber's
            lap. The lap fixes their length (lap_length) and depth (the timber's size less gooseneck_depth). Positions run along
            front_face_on_timber1.rotate_right(), from the gooseneck timber's centerline. None means no stub
            tenons; they need a lap_length above 0.

    Returns:
        Joint object containing the two CutTimbers with the gooseneck cuts applied

    Raises:
        ValueError: If the parameters are invalid or the timbers are not properly positioned
    """
    _check_lapped_profile_arrangement(arrangement, "gooseneck")

    if gooseneck_length <= 0:
        raise ValueError(f"gooseneck_length must be positive, got {gooseneck_length}")
    if gooseneck_small_width <= 0:
        raise ValueError(f"gooseneck_small_width must be positive, got {gooseneck_small_width}")
    if gooseneck_large_width <= 0:
        raise ValueError(f"gooseneck_large_width must be positive, got {gooseneck_large_width}")
    if gooseneck_head_length <= 0:
        raise ValueError(f"gooseneck_head_length must be positive, got {gooseneck_head_length}")

    if gooseneck_large_width <= gooseneck_small_width:
        raise ValueError(
            f"gooseneck_large_width ({gooseneck_large_width}) must be greater than "
            f"gooseneck_small_width ({gooseneck_small_width})"
        )

    return _cut_lapped_profile_splice(
        arrangement, "gooseneck", "lapped_gooseneck",
        draw_gooseneck_polygon(gooseneck_length, gooseneck_small_width, gooseneck_large_width, gooseneck_head_length),
        gooseneck_length, lap_length, gooseneck_lateral_offset, gooseneck_depth, stub_tenons)


def cut_half_lapped_stub_tenoned_dovetail_joint_on_face_aligned_timbers(
    arrangement: SpliceJointTimberArrangement,
    dovetail_small_width: Numeric,
    dovetail_angle: Numeric,
    dovetail_length: Numeric,
    lap_length: Numeric = scalar(0),
    dovetail_lateral_offset: Numeric = scalar(0),
    dovetail_depth: Optional[Numeric] = None,
    stub_tenons: Optional[SpliceLapStubTenonParameters] = None,
) -> Joint:
    """
    Creates a lapped dovetail splice joint (腰掛目違い蟻継ぎ / Koshikake Mechigai Ari Tsugi) between two timbers.

    The lapped gooseneck with a plain dovetail for its tongue: narrow at the lap, widening to its tip.

    [![Lapped dovetail tongue in plan and its receiving socket](../../../assets/joint-drawings/lapped-dovetail.svg)](../../../assets/joint-drawings/lapped-dovetail.svg)

    Args:
        arrangement: timber1 is the dovetail timber and timber2 the receiving timber, joined at
            timber1_end/timber2_end. front_face_on_timber1 is the face on timber1 the dovetail shows on.
        dovetail_small_width: Width of the dovetail at the lap, its narrow end.
        dovetail_angle: Angle of each side of the dovetail from the timber's length, in radians.
        dovetail_length: Length of the dovetail (does not include lap length).
        lap_length: Length of the lap portion of the joint.
        dovetail_lateral_offset: Offset of the dovetail along front_face_on_timber1.rotate_right().
        dovetail_depth: Depth of the dovetail cut. Defaults to half the timber's size perpendicular
            to front_face_on_timber1.
        stub_tenons: Stub tenons standing in the dovetail timber's lap, slotting through the receiving
            timber's lap, as on the lapped gooseneck. None means no stub tenons; they need a lap_length above 0.

    Returns:
        Joint with the dovetail cut on timber1 and its socket on timber2.

    Raises:
        KumikiArrangementError: If the timbers are not face aligned and parallel, or front_face_on_timber1 is unset.
        ValueError: If a size is not positive, the angle is not between 0 and 90 degrees, or the
            dovetail's wide end does not fit in the timber's width.
    """
    _check_lapped_profile_arrangement(arrangement, "dovetail")

    if dovetail_small_width <= 0:
        raise ValueError(f"dovetail_small_width must be positive, got {dovetail_small_width}")
    if dovetail_length <= 0:
        raise ValueError(f"dovetail_length must be positive, got {dovetail_length}")
    if not 0 < dovetail_angle < degrees(90):
        raise ValueError(f"dovetail_angle must be between 0 and 90 degrees, got {dovetail_angle} radians")

    dovetail_large_width = dovetail_small_width + scalar(2) * dovetail_length * tan(dovetail_angle)
    front_face = arrangement.front_face_on_timber1
    assert front_face is not None
    timber_width = arrangement.timber1.get_size_in_face_normal_axis(front_face.rotate_right())
    if dovetail_large_width / scalar(2) + Abs(dovetail_lateral_offset) >= timber_width / scalar(2):
        raise ValueError(
            f"the dovetail's wide end ({dovetail_large_width}) must fit inside the timber's width ({timber_width})")

    half_small, half_large = dovetail_small_width / scalar(2), dovetail_large_width / scalar(2)
    profile = [[
        create_v2(half_small, 0),
        create_v2(half_large, dovetail_length),
        create_v2(-half_large, dovetail_length),
        create_v2(-half_small, 0),
    ]]
    return _cut_lapped_profile_splice(
        arrangement, "dovetail", "lapped_dovetail", profile,
        dovetail_length, lap_length, dovetail_lateral_offset, dovetail_depth, stub_tenons)


# Aliases for Japanese joint functions
cut_腰掛鎌継ぎ_joint_on_aligned_timbers = deprecated("use cut_腰掛鎌継ぎ_on_aligned_timbers instead")(cut_lapped_gooseneck_joint_on_aligned_timbers)
cut_koshikake_kama_tsugi_joint_on_aligned_timbers = deprecated("use cut_koshikake_kama_tsugi_on_aligned_timbers instead")(cut_lapped_gooseneck_joint_on_aligned_timbers)
cut_腰掛鎌継ぎ_on_aligned_timbers = cut_lapped_gooseneck_joint_on_aligned_timbers
cut_koshikake_kama_tsugi_on_aligned_timbers = cut_lapped_gooseneck_joint_on_aligned_timbers
cut_腰掛目違い蟻継ぎ_on_face_aligned_timbers = cut_half_lapped_stub_tenoned_dovetail_joint_on_face_aligned_timbers
cut_こしかけめちがいありつぎ_on_face_aligned_timbers = cut_half_lapped_stub_tenoned_dovetail_joint_on_face_aligned_timbers
cut_koshikake_mechigai_ari_tsugi_on_face_aligned_timbers = cut_half_lapped_stub_tenoned_dovetail_joint_on_face_aligned_timbers
