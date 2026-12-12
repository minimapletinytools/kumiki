"""
Kumiki - Drop-in dovetail butt joint construction functions (蟻落し / Ari Otoshi)
"""

from __future__ import annotations
from kumiki.construction import arrangement_check, arrangement_error

from dataclasses import replace
from typing_extensions import deprecated
from typing import Optional, Union

from kumiki.timber import (
    AssemblyFreedom,
    Cutting,
    Joint,
    JointTicket,
    TimberEnd,
)
from kumiki.construction import ButtJointTimberArrangement
from kumiki.csg.print_clearance import with_print_clearance
from kumiki.rule import (
    Numeric,
    safe_dot_product,
    are_vectors_parallel,
    scalar,
    Matrix,
    Transform,
    tan,
    pi,
)
from kumiki.measuring import (
    mark_distance_from_end_along_centerline,
)
from kumiki.csg.cutcsg import (
    CutCSGLabel,
    Difference,
    FeatureGroup,
    FeatureOverride,
    FeatureProperties,
    SolidUnion,
    START_CAP,
    adopt_csg,
    measured_against,
    side_key,
)
from ..shavings.shavings import (
    chop_profile_on_timber_face,
    chop_timber_end_with_prism,
    orientation_pointing_towards_face_sitting_on_face,
    scribe_face_plane_onto_centerline,
    scribe_centerline_onto_centerline,
)
from ..shavings.relief import (
    chop_shoulder_notch_on_timber_face,
    warn_if_arrangement_timbers_imperfect,
)


#: A dovetail face is named and measurable, and meets the shoulder plane where
#: the dovetail leaves the timber -- that line is the tail's base arris, which is
#: nowhere else, so it has to be derived from the pair.
_DOVETAIL_FACE = FeatureProperties(group=FeatureGroup.TENON)


def cut_dropin_dovetail_butt_joint_on_face_aligned_timbers(
    arrangement: ButtJointTimberArrangement,
    receiving_timber_shoulder_inset: Numeric,
    dovetail_length: Numeric,
    dovetail_small_width: Numeric,
    dovetail_angle: Numeric,
    dovetail_lateral_offset: Numeric = scalar(0),
    dovetail_depth: Optional[Numeric] = None,
) -> Joint:
    """
    Creates a drop-in dovetail butt joint (蟻落し / Ari Otoshi) between two orthogonal timbers.

    This is a traditional Japanese timber joint where a dovetail-shaped tenon on one timber
    fits into a matching dovetail socket on another timber. The dovetail shape provides
    mechanical resistance to pulling apart.

    [![Drop-in dovetail flare, neck width and length beside the socket depth and shoulder inset](../../../assets/joint-drawings/drop-in-dovetail.svg)](../../../assets/joint-drawings/drop-in-dovetail.svg)

    Args:
        arrangement: Butt joint arrangement where butt_timber is the dovetail timber,
            receiving_timber receives the dovetail socket, butt_timber_end is the cut end,
            and front_face_on_butt_timber is the face where the dovetail profile is visible.
        receiving_timber_shoulder_inset: Distance to inset the shoulder notch on the receiving timber
        dovetail_length: Length of the dovetail tenon
        dovetail_small_width: Width of the narrow end of the dovetail (at the tip)
        dovetail_angle: Flare angle of the dovetail in radians (0 for straight dovetails)
        dovetail_lateral_offset: Lateral offset of the dovetail from center (default 0)
        dovetail_depth: Depth of the dovetail cut. If None, defaults to half the timber dimension

    Returns:
        Joint object containing the two CutTimbers with the dovetail cuts applied

    Raises:
        ValueError: If the parameters are invalid or the timbers are not orthogonal
    """
    arrangement_check(arrangement.check_face_aligned_and_orthogonal(), arrangement)

    warn_if_arrangement_timbers_imperfect(arrangement)

    if arrangement.front_face_on_butt_timber is None:

        raise arrangement_error("arrangement.front_face_on_butt_timber must be set to determine the dovetail face", arrangement)
    dovetail_timber = arrangement.butt_timber
    receiving_timber = arrangement.receiving_timber
    dovetail_timber_end = arrangement.butt_timber_end
    dovetail_timber_face = arrangement.front_face_on_butt_timber

    # Validate positive dimensions
    if dovetail_length <= 0:
        raise ValueError(f"dovetail_length must be positive, got {dovetail_length}")
    if dovetail_small_width <= 0:
        raise ValueError(f"dovetail_small_width must be positive, got {dovetail_small_width}")
    if dovetail_angle < 0:
        raise ValueError(f"dovetail_angle must be non-negative, got {dovetail_angle}")
    if dovetail_angle >= pi / scalar(2):
        raise ValueError(
            f"dovetail_angle must be less than 90 degrees (pi/2 radians), got {dovetail_angle}"
        )
    if receiving_timber_shoulder_inset < 0:
        raise ValueError(f"receiving_timber_shoulder_inset must be non-negative, got {receiving_timber_shoulder_inset}")

    dovetail_large_width = dovetail_small_width + scalar(2) * dovetail_length * tan(dovetail_angle)

    if dovetail_depth is not None and dovetail_depth <= 0:
        raise ValueError(f"dovetail_depth must be positive if provided, got {dovetail_depth}")

    if are_vectors_parallel(dovetail_timber.get_face_direction_global(dovetail_timber_face), receiving_timber.get_length_direction_global()):
        raise ValueError(
            "Dovetail timber face must be perpendicular to receiving timber length direction for dovetail butt joint. "
            "The face should be oriented such that the dovetail profile is visible when looking along the receiving timber. "
            "Try rotating the dovetail face by 90 degrees."
        )

    if dovetail_depth is None:
        dovetail_depth = dovetail_timber.get_size_in_face_normal_axis(dovetail_timber_face.to.face()) / scalar(2)

    # Dovetail profile in 2D (X = lateral, Y = along timber length from end)
    dovetail_profile = [
        Matrix([-dovetail_small_width / scalar(2) + dovetail_lateral_offset, 0]),
        Matrix([dovetail_small_width / scalar(2) + dovetail_lateral_offset, 0]),
        Matrix([dovetail_large_width / scalar(2) + dovetail_lateral_offset, dovetail_length]),
        Matrix([-dovetail_large_width / scalar(2) + dovetail_lateral_offset, dovetail_length]),
    ]

    receiving_timber_shoulder_face = receiving_timber.get_closest_oriented_face_from_global_direction(-dovetail_timber.get_face_direction_global(dovetail_timber_end.to.face()))
    face_plane = scribe_face_plane_onto_centerline(
        face=receiving_timber_shoulder_face,
        face_timber=receiving_timber
    )
    marking = mark_distance_from_end_along_centerline(face_plane, dovetail_timber, dovetail_timber_end)
    shoulder_distance_from_end = marking.distance - receiving_timber_shoulder_inset

    offset_to_dovetail_face = dovetail_timber.get_size_in_face_normal_axis(dovetail_timber_face) / scalar(2) * dovetail_timber.get_face_direction_global(dovetail_timber_face)

    marking_transform_position = dovetail_timber.get_bottom_position_global() + shoulder_distance_from_end * dovetail_timber.get_length_direction_global() + offset_to_dovetail_face
    marking_transform_orientation = orientation_pointing_towards_face_sitting_on_face(towards_face=dovetail_timber_end.to.face(), sitting_face=dovetail_timber_face.to.face())
    dovetail_timber_marking_transform = Transform(position=marking_transform_position, orientation=marking_transform_orientation)

    dovetail_profile_csg = chop_profile_on_timber_face(
        timber=dovetail_timber,
        end=dovetail_timber_end,
        face=dovetail_timber_face.to.face(),
        profile=dovetail_profile,
        depth=dovetail_depth,
        profile_y_offset_from_end=shoulder_distance_from_end,
        label=CutCSGLabel("dovetail"),
    )

    # The tail is the material the housing cut leaves standing, so this prism's
    # faces are the tail's own. Its sides run profile point n to point n+1: side 0
    # is the base, then the two flared cheeks, then the wide leading face. Only the
    # faces that are a surface of the finished timber and are not already one of the
    # timber's own are named. Side 0 is buried where the tail leaves the timber, and
    # the end cap lies in the timber's own face, which rough.* already names --
    # naming that one too would derive the same line as the body's own edge with the
    # shoulder plane (see _drop_duplicate_derived).
    dovetail_prism_csg = replace(
        dovetail_profile_csg,
        feature_overrides=[
            # Each cheek's angle is measured from the wide face.
            FeatureOverride(side_key(1), "dovetail_right", measured_against(_DOVETAIL_FACE, "dovetail_front")),
            FeatureOverride(side_key(2), "dovetail_front",
                            measured_against(_DOVETAIL_FACE, "dovetail_right", "dovetail_left")),
            FeatureOverride(side_key(3), "dovetail_left", measured_against(_DOVETAIL_FACE, "dovetail_front")),
            FeatureOverride(START_CAP, "dovetail_bot", _DOVETAIL_FACE),
        ],
    )

    dovetail_housing_prism = chop_timber_end_with_prism(
        timber=dovetail_timber,
        end=dovetail_timber_end,
        distance_from_end_to_cut=shoulder_distance_from_end,
        label=CutCSGLabel("dovetail_housing"),
        # The plane the tail leaves the timber at, so it is the joint's shoulder:
        # marking it is what pairs it with the tail's own faces and derives the
        # base arris (see FeatureGroup.SHOULDER_PLANE).
        is_shoulder=True,
    )

    dovetail_centerline = scribe_centerline_onto_centerline(dovetail_timber)
    marking_receiving = mark_distance_from_end_along_centerline(dovetail_centerline, receiving_timber)
    receiving_timber_notch_center = marking_receiving.distance

    if receiving_timber_shoulder_inset > 0:
        notch_width = dovetail_timber.get_size_in_face_normal_axis(dovetail_timber_face.rotate_right().to.face())
        notch_depth = receiving_timber_shoulder_inset

        receiving_timber_shoulder_notch = chop_shoulder_notch_on_timber_face(
            timber=receiving_timber,
            notch_face=receiving_timber_shoulder_face,
            distance_along_timber=receiving_timber_notch_center,
            notch_width=notch_width,
            notch_depth=notch_depth,
        )

    # The plain prism, not the named copy above: the walls this cuts are the
    # receiving timber's surfaces, and a socket wall is not a face of the tail.
    # They are named only so each cheek's angle is measured from the wide wall.
    socket_profile_csg = replace(dovetail_profile_csg, feature_overrides=[
        FeatureOverride(side_key(1), "socket_right", measured_against(FeatureProperties(), "socket_front")),
        FeatureOverride(side_key(2), "socket_front",
                        measured_against(FeatureProperties(), "socket_right", "socket_left")),
        FeatureOverride(side_key(3), "socket_left", measured_against(FeatureProperties(), "socket_front")),
    ])
    dovetail_socket_csg = adopt_csg(dovetail_timber.transform, receiving_timber.transform, socket_profile_csg)

    if dovetail_timber_end == TimberEnd.TOP:
        dovetail_end_local_z = dovetail_timber.length - shoulder_distance_from_end + dovetail_length
    else:
        dovetail_end_local_z = shoulder_distance_from_end - dovetail_length

    dovetail_lift_direction_global = dovetail_timber.get_face_direction_global(dovetail_timber_face.to.face())
    dovetail_timber_cut_obj = Cutting(
        timber=dovetail_timber,
        maybe_top_end_cut_distance_from_bottom=dovetail_end_local_z if dovetail_timber_end == TimberEnd.TOP else None,
        maybe_bottom_end_cut_distance_from_bottom=dovetail_end_local_z if dovetail_timber_end == TimberEnd.BOTTOM else None,
        negative_csg=Difference(
            dovetail_housing_prism, [dovetail_prism_csg],
            label=CutCSGLabel("dovetail_waste"),
        ),
        label=CutCSGLabel("dovetail_cut"),
        assembly_freedom=AssemblyFreedom.translation(dovetail_lift_direction_global, freed_after=dovetail_depth),
    )

    if receiving_timber_shoulder_inset > 0:
        receiving_timber_negative_csg = SolidUnion([receiving_timber_shoulder_notch, dovetail_socket_csg])
    else:
        receiving_timber_negative_csg = dovetail_socket_csg

    receiving_timber_cut_obj = Cutting(
        timber=receiving_timber,
        negative_csg=receiving_timber_negative_csg,
        label=CutCSGLabel("dovetail_socket_cut"),
        assembly_freedom=AssemblyFreedom.translation(-dovetail_lift_direction_global, freed_after=dovetail_depth),
    )

    return Joint(
        cuttings={
            dovetail_timber.ticket.path: dovetail_timber_cut_obj,
            receiving_timber.ticket.path: with_print_clearance(receiving_timber_cut_obj)
        },
        ticket=JointTicket(joint_type="housed_dovetail_butt"),
        jointAccessories={},
    )


# Aliases for Japanese joint functions
cut_蟻仕口 = deprecated("use cut_蟻落し instead")(cut_dropin_dovetail_butt_joint_on_face_aligned_timbers)
cut_ari_shiguchi = deprecated("use cut_ari_otoshi instead")(cut_dropin_dovetail_butt_joint_on_face_aligned_timbers)
cut_蟻落し = cut_dropin_dovetail_butt_joint_on_face_aligned_timbers
cut_ari_otoshi = cut_dropin_dovetail_butt_joint_on_face_aligned_timbers
cut_蟻落し_joint_on_face_aligned_timbers = cut_dropin_dovetail_butt_joint_on_face_aligned_timbers
cut_ari_otoshi_joint_on_face_aligned_timbers = cut_dropin_dovetail_butt_joint_on_face_aligned_timbers
