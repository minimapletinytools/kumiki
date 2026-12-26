"""
Kumiki - Build-a-Butt-Joint Helpers
Shared helpers for computing shoulder planes and marking spaces for butt joints.

THe general approach to building-a-butt-joint is:

1. compute the shoulder plane which is always parallel to the length axis of the receiving timber and mark where the butt timber centerline intersects the shoulder plane 
3. build positive and negative CSG components for the receiving and butt timbers (some are shared, some are separate depending on the joint) typically (but not always) relative to the shoulder plane and intersection marking
4. compute peg positions and cut peg holes
5. return the resultant CSG cut for each timber

outside of the purview of build-a-butt-joint, finish the joint:

6. (optional) make additional cuts and accessories like splines or wedges which are not supported by build-a-butt-joint
7. assembly and return the final joint
"""

from __future__ import annotations
from kumiki.construction import arrangement_error
from typing import List, NamedTuple, Optional, Sequence, Union

from kumiki.timber import *
from kumiki.joints.workshop.feature_names import MortiseAndTenonFeatures as MT
from kumiki.measuring import (
    Line,
    locate_centerline,
    locate_face,
    locate_into_face,
    locate_plane_from_edge_in_direction,
    mark_distance_from_end_along_centerline,
    mark_plane_from_edge_in_direction,
    Space,
    Plane,
)
from kumiki.construction import *
from kumiki.rule import *
from kumiki.csg.cutcsg import (
    CutCSG,
    CutCSGLabel,
    END_CAP,
    FeatureGroup,
    FeatureKey,
    FeatureOverride,
    FeatureProperties,
    HALF_SPACE_PLANE,
    START_CAP,
    adopt_csg,
    side_key,
    shoulder_override,
)
from kumiki.csg.print_clearance import with_print_clearance


#: A dovetail tenon face is named and measurable, and meets exactly one other feature:
#: the shoulder plane, where the tenon leaves the timber. The tenon's base arris is
#: nowhere else, so it has to be derived from that pair -- the same group, and the same
#: reason, as the mortise and tenon joint's own tenon faces.
_TENON_FACE = FeatureProperties(group=FeatureGroup.TENON)
#: A mortise wall meets the timber's own faces where the hole runs past them, and its edge
#: there is nowhere else.
_MORTISE_WALL = FeatureProperties(group=FeatureGroup.CROSSING)

#: The name a tenon face takes from the long face of its own timber that it turns to, so
#: a dovetail tenon is named the way the mortise and tenon joint names its cheeks:
#: right and left for the width faces, front and back for the height ones.
_TENON_FACE_NAME_BY_TIMBER_FACE = {
    TimberFace.RIGHT: MT.TENON_RIGHT,
    TimberFace.LEFT: MT.TENON_LEFT,
    TimberFace.FRONT: MT.TENON_FRONT,
    TimberFace.BACK: MT.TENON_BACK,
}


def _tenon_face_name(timber: TimberLike, direction: Direction3D) -> str:
    """What this timber's tenon face looking along *direction* is called.

    The dovetail tenon is built in an extrusion frame of its own -- profile X along the
    tenon, Y out of the face it is flush with, Z across it -- so its faces are keyed by
    profile edge and by cap rather than by the timber's own faces. This reads the name
    back off the timber face the direction points at.
    """
    long_face = timber.get_closest_oriented_long_face_from_global_direction(direction)
    return _TENON_FACE_NAME_BY_TIMBER_FACE[long_face.to.face()]


def _mortise_wall_name(timber: TimberLike, direction: Direction3D) -> str:
    """Return the name of the mortise wall that meets the tenon face of `timber` looking along `direction`."""
    return _tenon_face_name(timber, direction).replace("tenon", "mortise", 1)


def _compute_plane_parallel_to_receiving_length_axis_partially_perpendicular_to_butt(
    arrangement: ButtJointTimberArrangement,
    distance_from_centerline: Numeric,
) -> Plane:
    """
    Computes the shoulder plane of the mortise timber, offset from its centerline toward the tenon.

    The shoulder plane is parallel to the mortise timber's length axis and offset from
    the mortise centerline in the mortise cross-section toward the tenon. Its reference
    point is chosen using the tenon centerline relation.
    """
    mortise_timber = arrangement.receiving_timber
    tenon_timber = arrangement.butt_timber
    tenon_end = arrangement.butt_timber_end

    mortise_centerline = locate_centerline(mortise_timber)
    tenon_end_direction = tenon_timber.get_face_direction_global(tenon_end)
    if tenon_end == TimberEnd.TOP:
        tenon_end_position = (
            tenon_timber.get_bottom_position_global()
            + tenon_timber.get_length_direction_global() * tenon_timber.length
        )
    else:
        tenon_end_position = tenon_timber.get_bottom_position_global()
    tenon_centerline = Line(-tenon_end_direction, tenon_end_position)
    mortise_length_dir = mortise_timber.get_length_direction_global()

    # Find M = closest point on mortise centerline to tenon centerline
    w = mortise_centerline.point - tenon_centerline.point
    a = safe_dot_product(mortise_centerline.direction, mortise_centerline.direction)
    b = safe_dot_product(mortise_centerline.direction, tenon_centerline.direction)
    c = safe_dot_product(tenon_centerline.direction, tenon_centerline.direction)
    d = safe_dot_product(w, mortise_centerline.direction)
    e = safe_dot_product(w, tenon_centerline.direction)

    denom = prune(a * c - b * b)
    denom_is_zero = safe_zero_test(denom)
    if denom_is_zero:
        M = mortise_centerline.point
    else:
        t_mortise = prune((b * e - c * d) / denom)
        M = mortise_centerline.point + mortise_centerline.direction * t_mortise

    # Find P = intersection of tenon centerline with cross-section plane at M
    plane_dot_dir = safe_dot_product(mortise_length_dir, tenon_centerline.direction)
    plane_dot_dir_is_zero = safe_zero_test(plane_dot_dir)
    if plane_dot_dir_is_zero:
        if denom_is_zero:
            P = tenon_centerline.point
        else:
            s_tenon = prune((a * e - b * d) / denom)
            P = tenon_centerline.point + tenon_centerline.direction * s_tenon
    else:
        s = prune(safe_dot_product(mortise_length_dir, M - tenon_centerline.point) / plane_dot_dir)
        P = tenon_centerline.point + tenon_centerline.direction * s

    tenon_dir = tenon_centerline.direction
    proj = prune(tenon_dir - mortise_length_dir * safe_dot_product(tenon_dir, mortise_length_dir))
    proj_len_sq = safe_dot_product(proj, proj)
    if not safe_zero_test_sq(proj_len_sq):
        direction_in_plane = safe_normalize_vector(proj)
    else:
        MP = P - M
        mp_len_sq = safe_dot_product(MP, MP)
        if not safe_zero_test_sq(mp_len_sq):
            direction_in_plane = safe_normalize_vector(MP)
        else:
            direction_in_plane = mortise_timber.get_width_direction_global()

    return locate_plane_from_edge_in_direction(
        mortise_timber, TimberCenterline.CENTERLINE, direction_in_plane, distance_from_centerline
    )


def locate_mortise_timber_shoulder_plane_from_centerline_towards_tenon_timber(
    arrangement: ButtJointTimberArrangement,
    distance_from_centerline: Numeric,
) -> Plane:
    """
    Computes the shoulder plane of the mortise timber, offset from its centerline toward the tenon.

    The shoulder plane is parallel to the mortise timber's length axis and offset from
    the mortise centerline in the mortise cross-section toward the tenon. Its reference
    point is chosen using the tenon centerline relation.

    Args:
        arrangement: Butt joint arrangement (receiving_timber = mortise, butt_timber = tenon).
        distance_from_centerline: Signed offset from the mortise centerline toward the tenon.
            0 = plane through the mortise centerline. Positive = toward tenon.

    Returns:
        Plane parallel to the mortise length axis, offset by distance_from_centerline
        from the mortise centerline toward the tenon.
    """
    return _compute_plane_parallel_to_receiving_length_axis_partially_perpendicular_to_butt(
        arrangement, distance_from_centerline
    )


def resolve_parallel_shoulder_face(
    arrangement: ButtJointTimberArrangement,
    set_mortise_shoulder_parallel_to_face: Union[TimberLongFace, bool],
) -> TimberLongFace:
    """Return the given face, or for True the receiving timber's long face that most squarely faces the butt timber."""
    if set_mortise_shoulder_parallel_to_face is True:
        butt_end_direction_global = arrangement.butt_timber.get_face_direction_global(arrangement.butt_timber_end)
        return arrangement.receiving_timber.get_closest_oriented_long_face_from_global_direction(
            -butt_end_direction_global
        )
    assert isinstance(set_mortise_shoulder_parallel_to_face, TimberLongFace), "Must be a TimberLongFace"
    return set_mortise_shoulder_parallel_to_face


def locate_mortise_timber_shoulder_plane_from_centerplane_towards_long_face(
    arrangement: ButtJointTimberArrangement,
    distance_from_centerplane: Numeric,
    face: TimberLongFace,
) -> Plane:
    """
    Computes a shoulder plane that is forced to be parallel to a specific face of the mortise timber.
    """
    mortise_timber = arrangement.receiving_timber
    ref_plane = _compute_plane_parallel_to_receiving_length_axis_partially_perpendicular_to_butt(
        arrangement, scalar(0)
    )
    direction_in_plane = ref_plane.normal

    chosen_normal = mortise_timber.get_face_direction_global(face)
        
    if safe_dot_product(chosen_normal, direction_in_plane) < 0:
        chosen_normal = -chosen_normal

    return locate_plane_from_edge_in_direction(
        mortise_timber, TimberCenterline.CENTERLINE, chosen_normal, distance_from_centerplane
    )

@dataclass(frozen=True)
class ButtJointShoulderResult:
    """
    Result of computing a butt joint shoulder plane and its associated marking space.

    Attributes:
        shoulder_plane: The shoulder plane (normal points from mortise centerline toward tenon).
        butt_direction: Direction the butt timber is pointing into the receiving timber.
        marking_space: Located where tenon centerline intersects the shoulder plane, oriented with:
            +X = shoulder_plane.normal (from mortise centerline toward tenon)
            +Y = caller-provided up_direction (orthogonalized)
            +Z = derived via right-hand rule
    """
    shoulder_plane: Plane
    butt_direction: Direction3D
    marking_space: Space


def compute_butt_joint_shoulder(
    arrangement: ButtJointTimberArrangement,
    distance_from_centerline_or_centerplane: Numeric,
    up_direction: Direction3D,
    set_mortise_shoulder_parallel_to_face: Union[TimberLongFace, bool] = False,
) -> ButtJointShoulderResult:
    """
    Compute the shoulder plane and an oriented marking space for a butt joint.

    The marking space is positioned where the tenon (butt) timber's centerline
    intersects the shoulder plane, oriented with:
        +X = shoulder_plane.normal (from mortise centerline toward tenon)
        +Y = up_direction (orthogonalized against +X)
        +Z = right-hand rule cross product

    Args:
        arrangement: Butt joint arrangement (receiving_timber = mortise, butt_timber = tenon).
        distance_from_centerline_or_centerplane: Signed offset from the mortise centerline toward the tenon.
            0 = plane through the mortise centerline. Positive = toward tenon.
        up_direction: Direction for +Y axis of the marking space. Will be orthogonalized
            against the shoulder plane normal.
        set_mortise_shoulder_parallel_to_face: Force shoulder plane parallel to a face.

    Returns:
        ButtJointShoulderResult with the shoulder plane, intersection point, and marking space.
    """
    tenon_timber = arrangement.butt_timber
    tenon_end = arrangement.butt_timber_end

    if set_mortise_shoulder_parallel_to_face:
        resolved_face = resolve_parallel_shoulder_face(arrangement, set_mortise_shoulder_parallel_to_face)
        shoulder_plane = locate_mortise_timber_shoulder_plane_from_centerplane_towards_long_face(
            arrangement, distance_from_centerline_or_centerplane, resolved_face
        )
    else:
        shoulder_plane = locate_mortise_timber_shoulder_plane_from_centerline_towards_tenon_timber(
            arrangement, distance_from_centerline_or_centerplane
        )

    shoulder_from_tenon_end_mark = mark_distance_from_end_along_centerline(
        shoulder_plane, tenon_timber, tenon_end
    )
    shoulder_point_global = shoulder_from_tenon_end_mark.locate().position

    orientation = Orientation.from_x_and_y(
        x_direction=shoulder_plane.normal,
        y_direction=up_direction,
    )
    marking_space = Space(
        transform=Transform(position=shoulder_point_global, orientation=orientation)
    )

    butt_direction = tenon_timber.get_face_direction_global(tenon_end)

    return ButtJointShoulderResult(
        shoulder_plane=shoulder_plane,
        butt_direction=butt_direction,
        marking_space=marking_space,
    )


# ============================================================================
# Shoulder Geometry
# ============================================================================
def build_dovetail_shoulder_geometery(
    arrangement: ButtJointTimberArrangement,
    shoulder_result: ButtJointShoulderResult,

    # TODO pass in dovetail side on butt timberargument
    #dovetail_pointy_face_on_butt_timber : TimberLongFace,

    dovetail_depth: Numeric
    ) -> CutCSG:
    """

    Creates the shoulder geometry for a dovetail shoulder. The height of the dovetail is determined by the dimensions of the receiving timber.
    The depth of the dovetail is determined by the dovetail_depth parameter.


          |   
    ______|  v    |
           \      |
            \     |
    _________\    |
      ^   | ^     |
      |   | dovetail_depth
      | 
      dovetail_pointy_face_on_butt_timber


    The resulting CutCSG object is in global space. It includes part of the butt timber itself, not just the dovetail shape.
    The resulting CutCSG object includes part of the butt timber itself, not just the dovetail shape. This is useful for cutting notches into the receiving timber for non perfect receiving timbers.
    """
    if safe_compare(dovetail_depth, scalar(0), Comparison.LE):
        raise ValueError(f"dovetail_depth must be positive, got {dovetail_depth}")

    receiving_timber = arrangement.receiving_timber
    butt_timber = arrangement.butt_timber

    shoulder_transform = shoulder_result.marking_space.transform
    orientation_matrix = shoulder_transform.orientation.matrix

    x_axis_global = create_v3(orientation_matrix[0, 0], orientation_matrix[1, 0], orientation_matrix[2, 0])
    y_axis_global = create_v3(orientation_matrix[0, 1], orientation_matrix[1, 1], orientation_matrix[2, 1])
    z_axis_global = create_v3(orientation_matrix[0, 2], orientation_matrix[1, 2], orientation_matrix[2, 2])

    shoulder_height = receiving_timber.get_size_in_direction_3d(y_axis_global)
    half_height = shoulder_height / scalar(2)

    shoulder_span = butt_timber.get_size_in_direction_3d(z_axis_global)
    half_span = shoulder_span / scalar(2)

    # Keep a rectangular butt-side section so this geometry includes part of the
    # butt timber itself before transitioning along the dovetail ramp.
    butt_side_thickness = butt_timber.get_size_in_direction_3d(x_axis_global) / scalar(2)

    profile_points = [
        create_v2(-butt_side_thickness, -half_height),
        create_v2(-butt_side_thickness, half_height),
        create_v2(scalar(0), half_height),
        create_v2(dovetail_depth, -half_height),
    ]

    return ConvexPolygonExtrusion(
        points=profile_points,
        transform=shoulder_transform,
        start_distance=-half_span,
        end_distance=half_span,
    )



# ============================================================================
# Butt Joint Geometry Definitions
# ============================================================================

@dataclass(frozen=True)
class ButtJointCSGParts:
    """
    Representation of the geometry components that make up a butt joint.
    They are combined by unioning the positive parts, then differencing the negative parts.
    """
    positive_receiving_csg: Optional[CutCSG] = None
    negative_receiving_csg: Optional[CutCSG] = None
    positive_butt_csg: Optional[CutCSG] = None
    negative_butt_csg: Optional[CutCSG] = None



# ============================================================================
# Butt Joint Geometry Functions
# ============================================================================

class DovetailTenonGeometeryResult(NamedTuple):
    """
    Result of computing the geometry for a dovetail tenon.

    Attributes:
        tenon_csg: CSG representing the tenon shape to be cut from the butt timber.
        mortise_csg: CSG representing the mortise shape to be cut from the receiving timber.
    """
    tenon_negative_csg: CutCSG
    mortise_negative_csg: CutCSG
    wedge_accessory_csg: Optional[CSGAccessory] = None

class DovetailTenonWedgeAccessoryParameters(NamedTuple):
    """
    Parameters for an optional wedge accessory for a dovetail tenon.


        __
        | \ wedge_tip_stickout
      __|  \____________________ <- wedge_small_height measured at this line
        |   \
        |    \
        |     \
      __|      \________________
        |       \ wedge_back_extra_length
        |________\
        
    
    

    Attributes:
        wedge_from_receiving_timber_side: If true, the wedge is designed to be cut from the receiving timber and inserted from that side. If false, the wedge is designed to be cut from the tenon timber and inserted from the tenon side. We must have tenon_depth + receiving_timber_extra_depth > the matching width on the receivingtimber for this to work
        wedge_angle: The angle of the wedge taper. 0 means a rectangular wedge, X means a wedge with an X angle taper.
        wedge_extra_height: Extra height added to the wedge. The small height of the wedge is calculated as dovetail_depth + wedge_extra_height. The reason for this is that a minimum size of dovetail_depth is required for the joint to physically assemble.
    """
    wedge_from_receiving_timber_side: bool = False
    wedge_angle: Numeric = degrees(10)
    wedge_extra_height: Numeric = 0
    # the wedge length without stickout is just tenon_depth
    # this one can actually be negative which you'll want to do if the tenon is not a through tenon
    wedge_tip_stickout: Numeric = 0
    wedge_back_extra_length: Numeric = 0


def dovetail_tenon_geometry(
    arrangement: ButtJointTimberArrangement,
    shoulder_result: ButtJointShoulderResult,
    dovetail_top_side_on_butt_timber: TimberLongFace,
    tenon_size: V2,
    tenon_depth: Numeric,
    dovetail_depth: Numeric,
    wedge_accessory_parameters: DovetailTenonWedgeAccessoryParameters,
    tenon_lateral_offset: Numeric = 0,
    # the extra depth for the mortise hole in the receiving timber
    receiving_timber_mortise_extra_depth: Numeric = 0,
    tenon_waste_label: CutCSGLabel = CutCSGLabel("tenon_waste"),
    mortise_label: CutCSGLabel = CutCSGLabel("mortise"),
) -> DovetailTenonGeometeryResult:
    """
    Build the tenon geometry for a dovetail shoulder. The "top" of dovetail tenon is always flush with dovetail_top_side_on_butt_timber face of the butt timber, however x/y sizing still aligns with the usual width/height axis of the butt timber.
    tenon_lateral_offset is always in the perpendicular axis of the joint on the tenon timber. When 0, the tenon is laterally centered on the the butt timber.



        dovetail_top_side_on_butt_timber
           v 
    _________
             |
             |
          |\ |  < dovetail_depth
          | \|  <
    ______|
           ^^^ tenon_depth
    """ 

    if safe_compare(tenon_depth, scalar(0), Comparison.LE):
        raise ValueError(f"tenon_depth must be positive, got {tenon_depth}")
    if safe_compare(dovetail_depth, scalar(0), Comparison.LT):
        raise ValueError(f"dovetail_depth must be non-negative, got {dovetail_depth}")
    if safe_compare(receiving_timber_mortise_extra_depth, scalar(0), Comparison.LT):
        raise ValueError(
            "receiving_timber_mortise_extra_depth must be non-negative, "
            f"got {receiving_timber_mortise_extra_depth}"
        )
    if safe_compare(tenon_size[0], scalar(0), Comparison.LE) or safe_compare(tenon_size[1], scalar(0), Comparison.LE):
        raise ValueError(f"tenon_size values must be positive, got {tenon_size}")


    # Assert arrangement is face-aligned and orthogonal (for ButtJointTimberArrangement)
    err = arrangement.check_face_aligned_and_orthogonal()
    if err is not None:
        raise AssertionError(f"Arrangement not face-aligned/orthogonal: {err}")

    # Wedge fit constraints
    if wedge_accessory_parameters is not None:
        receiving_timber = arrangement.receiving_timber
        # The axis along which the wedge enters is the normal to the dovetail_top_side_on_butt_timber face
        receiving_axis_dir = receiving_timber.get_face_direction_global(dovetail_top_side_on_butt_timber.to.face())
        receiving_axis_width = receiving_timber.get_size_in_face_normal_axis(dovetail_top_side_on_butt_timber.rotate_left().to.face())
        total_depth = tenon_depth + receiving_timber_mortise_extra_depth
        # If the mortise is shallower than the timber's width in the receiving axis, wedge fit is constrained
        if safe_compare(total_depth, receiving_axis_width, Comparison.LT):
            wedge_tip_stickout = getattr(wedge_accessory_parameters, "wedge_tip_stickout", None)

            if wedge_tip_stickout is not None and safe_compare(wedge_tip_stickout, receiving_timber_mortise_extra_depth, Comparison.GT):
                raise AssertionError(
                    f"wedge_tip_stickout ({wedge_tip_stickout}) must be <= receiving_timber_mortise_extra_depth ({receiving_timber_mortise_extra_depth}) for wedge to fit!"
                )
            if getattr(wedge_accessory_parameters, "wedge_from_receiving_timber_side", False):
                raise AssertionError(
                    "wedge_from_receiving_timber_side cannot be True when mortise is shallower than receiving timber width in the receiving axis!"
                )


    tenon_timber = arrangement.butt_timber

    # Direction the tenon points from the shoulder into the receiving (mortise) timber.
    into_mortise_dir = shoulder_result.butt_direction

    # Outward normal of the face the dovetail top is flush with.
    top_face_dir = tenon_timber.get_face_direction_global(
        dovetail_top_side_on_butt_timber.to.face()
    )

    # The dovetail's "top" (the flat side) must lie along the receiving timber's length
    # axis: that's the only orientation where the dovetail's pull-out resistance is along
    # the joint's load axis. The opposite (sloped) side then naturally wraps around the
    # receiving timber's cross-section.
    receiving_length_dir = arrangement.receiving_timber.get_length_direction_global()
    top_dot_receiving_length = safe_dot_product(top_face_dir, receiving_length_dir)
    if not (safe_zero_test(top_dot_receiving_length - scalar(1)) or safe_zero_test(top_dot_receiving_length + scalar(1))):
        raise AssertionError(
            f"dovetail_top_side_on_butt_timber ({dovetail_top_side_on_butt_timber}) must point "
            f"along the receiving timber's length axis (dot product was {top_dot_receiving_length}, "
            "expected +/-1)."
        )

    # Lateral direction (across the joint width), perpendicular to both length and top-bottom.
    lateral_dir = safe_normalize_vector(cross_product(into_mortise_dir, top_face_dir))

    # tenon_size[0] aligns with the butt timber's width axis (RIGHT direction);
    # tenon_size[1] aligns with the butt timber's height axis (TOP direction).
    # The "top-to-bottom" of the dovetail is along whichever butt axis the top side belongs to.
    if dovetail_top_side_on_butt_timber in (TimberLongFace.RIGHT, TimberLongFace.LEFT):
        tenon_top_to_bottom_dim = tenon_size[0]
        tenon_lateral_dim = tenon_size[1]
    else:
        tenon_top_to_bottom_dim = tenon_size[1]
        tenon_lateral_dim = tenon_size[0]

    # Start at the centerline / shoulder-plane intersection on the butt timber.
    shoulder_origin = shoulder_result.marking_space.transform.position

    # Move to the dovetail_top_side face at the shoulder (centered laterally on the butt timber).
    butt_half_in_top_dir = tenon_timber.get_size_in_direction_3d(top_face_dir) / scalar(2)
    top_face_center_at_shoulder = shoulder_origin + top_face_dir * butt_half_in_top_dir

    # Apply the lateral offset (perpendicular axis on the tenon timber).
    top_face_tenon_center_at_shoulder = (
        top_face_center_at_shoulder + lateral_dir * tenon_lateral_offset
    )

    # Extrusion local frame:
    #   profile X = into_mortise_dir  (depth along tenon length, starting at the shoulder)
    #   profile Y = top_face_dir      (Y=0 sits on the dovetail_top_side face; the tenon body lives at Y<0)
    #   extrude Z = X × Y = lateral_dir
    extrusion_orientation = Orientation.from_x_and_y(
        x_direction=into_mortise_dir,
        y_direction=top_face_dir,
    )
    extrusion_transform = Transform(
        position=top_face_tenon_center_at_shoulder,
        orientation=extrusion_orientation,
    )

    half_lateral = tenon_lateral_dim / scalar(2)

    # ---- Positive tenon prism (the dovetail-shaped solid the tenon should be) ----
    # Top edge (flush with dovetail_top_side) runs at Y = 0 from X = 0 to X = tenon_depth.
    # Bottom edge slopes from (0, -t) at the shoulder to (tenon_depth, -t - d) at the tip,
    # giving the dovetail its characteristic widening toward the tip.
    #
    # Wound counter-clockwise, which is what ConvexPolygonExtrusion's containment and
    # boundary tests read (an inside point is left of every edge, in order). The mesher
    # normalises the winding, so this changes no geometry -- but a clockwise profile
    # fails its own boundary test, and that test is the gate a named face is picked
    # through, so a tenon wound the other way has no pickable faces at all.
    tenon_bottom_at_shoulder = -tenon_top_to_bottom_dim
    tenon_bottom_at_tip = -(tenon_top_to_bottom_dim + dovetail_depth)
    tenon_profile_points = [
        create_v2(tenon_depth, tenon_bottom_at_tip),
        create_v2(tenon_depth, scalar(0)),
        create_v2(scalar(0), scalar(0)),
        create_v2(scalar(0), tenon_bottom_at_shoulder),
    ]

    # The tip, the sloped side, and the two lateral caps. The face flush with
    # dovetail_top_side is left unnamed: it lies in the timber's own face, which
    # rough.*/perfect.* already name, and naming it too would derive the body's own edge
    # with the shoulder plane a second time (see _drop_duplicate_derived). The profile
    # edge on the shoulder plane is left unnamed as well -- the tenon leaves the timber
    # there and the shoulder names that plane, so nothing is left to pick.
    tenon_tip_name = MT.TENON_TOP if arrangement.butt_timber_end == TimberEnd.TOP else MT.TENON_BOTTOM
    tenon_feature_overrides = [
        FeatureOverride(side_key(0), tenon_tip_name, _TENON_FACE),
        FeatureOverride(side_key(3), _tenon_face_name(tenon_timber, -top_face_dir), _TENON_FACE),
        FeatureOverride(START_CAP, _tenon_face_name(tenon_timber, -lateral_dir), _TENON_FACE),
        FeatureOverride(END_CAP, _tenon_face_name(tenon_timber, lateral_dir), _TENON_FACE),
    ]
    positive_tenon = ConvexPolygonExtrusion(
        points=tenon_profile_points,
        transform=extrusion_transform,
        start_distance=-half_lateral,
        end_distance=half_lateral,
        feature_overrides=tenon_feature_overrides,
        label=CutCSGLabel("tenon"),
    )

    # ---- HalfSpace covering everything beyond the shoulder plane (into the mortise) ----
    # Used as the "box" that is differenced with the tenon: removing this from the butt timber
    # strips away material past the shoulder, except where the positive tenon lives.
    shoulder_offset = safe_dot_product(shoulder_origin, into_mortise_dir)
    shoulder_halfspace = HalfSpace(
        normal=into_mortise_dir,
        offset=shoulder_offset,
        label=CutCSGLabel("shoulder"),
        feature_overrides=[
            shoulder_override(HALF_SPACE_PLANE, name=MT.SHOULDER, group=FeatureGroup.SHOULDER_PLANE),
        ],
    )

    tenon_negative_csg = Difference(
        base=shoulder_halfspace,
        subtract=[positive_tenon],
        label=tenon_waste_label,
    )

    # ---- Wedge accessory (optional) ----
    # The wedge's flat side sits on top of dovetail_top_side_on_butt_timber. Its length is
    # wedge_back_extra_length + tenon_depth + wedge_tip_stickout. In the extrusion frame
    # (origin = shoulder, +X = into mortise, +Y = out of dovetail_top_side):
    #   - if wedge_from_receiving_timber_side is False, the wedge spec origin is at the shoulder
    #     (X=0); the base extends "back" by wedge_back_extra (X<0) and the tip extends "forward"
    #     by wedge_tip_stickout past tenon_depth. wedge_small_height is measured at the tenon tip
    #     (X = tenon_depth).
    #   - if wedge_from_receiving_timber_side is True, the wedge spec origin is on the receiving
    #     timber's far face; the wedge enters from there and points back toward the butt timber.
    #     wedge_small_height is measured at the shoulder (X = 0).
    from kumiki.rule import tan as _sym_tan

    wedge_accessory_csg = None


    wedge_extra_height = getattr(wedge_accessory_parameters, "wedge_extra_height", 0)
    wedge_small_height_value = dovetail_depth + wedge_extra_height
    wedge_angle = wedge_accessory_parameters.wedge_angle
    wedge_back_extra = wedge_accessory_parameters.wedge_back_extra_length
    wedge_tip_stickout = wedge_accessory_parameters.wedge_tip_stickout

    tan_wedge_angle = _sym_tan(wedge_angle)

    # Thicknesses at the base (large) and tip (small) ends.
    # The small_height reference is wedge_tip_stickout away from the tip end (toward base),
    # so distance from base to small_height ref = wedge_back_extra + tenon_depth.
    h_base = wedge_small_height_value + (wedge_back_extra + tenon_depth) * tan_wedge_angle
    h_tip = wedge_small_height_value - wedge_tip_stickout * tan_wedge_angle

    if not wedge_accessory_parameters.wedge_from_receiving_timber_side:
        # (0,0) at shoulder; base back, tip forward.
        x_base = -wedge_back_extra
        x_tip = tenon_depth + wedge_tip_stickout

        # Only the mortise slot is extended: grow from the base side until
        # the perfect receiving-timber boundary in this axis.
        receiving_perfect_boundary = -arrangement.receiving_timber.get_size_in_direction_3d(
            into_mortise_dir
        )
        x_base_slot = min(x_base, receiving_perfect_boundary)
    else:
        # (0,0) at the receiving timber's far face. The wedge points back toward the butt
        # timber. The earlier wedge-fit assertion guarantees this case is only used when the
        # mortise is at least as deep as the receiving timber, so the wedge clears.
        receiving_axis_width = arrangement.receiving_timber.get_size_in_face_normal_axis(
            dovetail_top_side_on_butt_timber.to.face()
        )
        x_base = receiving_axis_width + wedge_back_extra
        x_tip = -wedge_tip_stickout
        x_base_slot = max(x_base, receiving_axis_width)

    # Profile points (CW in math orientation) in the extrusion frame X-Y plane.
    wedge_profile_points = [
        create_v2(x_base, scalar(0)),
        create_v2(x_base, h_base),
        create_v2(x_tip, h_tip),
        create_v2(x_tip, scalar(0)),
    ]

    # Accessory geometry is rendered in its own local frame; the CSGAccessory.transform
    # places it globally. We keep the wedge polygon in the extrusion frame's coordinates,
    # so the accessory transform IS the extrusion transform.
    wedge_positive_csg = ConvexPolygonExtrusion(
        points=wedge_profile_points,
        transform=Transform.identity(),
        start_distance=-half_lateral,
        end_distance=half_lateral,
    )
    # Assembly: the wedge backs out opposite its drive direction. It locks
    # the joint, so it pops at suborder 0 before the tenon slides.
    wedge_drive_direction = (
        -into_mortise_dir
        if wedge_accessory_parameters.wedge_from_receiving_timber_side
        else into_mortise_dir
    )
    wedge_length = wedge_back_extra + tenon_depth + wedge_tip_stickout
    wedge_accessory_csg = CSGAccessory(
        transform=extrusion_transform,
        positive_csg=wedge_positive_csg,
        assembly_freedom=AssemblyFreedom.translation(-wedge_drive_direction, freed_after=wedge_length),
        assembly_ordering=Ordering(0, -1),
    )

    # ---- Mortise negative: the dovetail cavity (Y < 0) and the wedge's slot (Y > 0) ----
    # The cavity shares the tenon's bottom slope and runs receiving_timber_mortise_extra_depth
    # past its tip. The slot holds flat at h_base from x_base_slot to x_base (room the wedge
    # never occupies), then follows the wedge's own taper to x_tip.
    #
    # Where both run, they are cut as one convex extrusion, so a wall or edge through both is
    # one feature. Together they are not convex where one runs on without the other (the slot
    # behind a recessed shoulder, either past the other's far end), so the hole is split
    # across X at those ledges.
    mortise_total_depth = tenon_depth + receiving_timber_mortise_extra_depth
    # A through mortise's far end is past the timber, so it has no bottom to name.
    receiving_far_face = safe_dot_product(
        arrangement.receiving_timber.get_bottom_position_global() - shoulder_origin, into_mortise_dir,
    ) + arrangement.receiving_timber.get_size_in_direction_3d(into_mortise_dir) / scalar(2)
    is_blind = safe_compare(mortise_total_depth, receiving_far_face, Comparison.LT)
    roof = sorted([(x_base_slot, h_base), (x_base, h_base), (x_tip, h_tip)], key=lambda point: point[0])
    slot_low, slot_high = roof[0][0], roof[-1][0]

    def same(a: Numeric, b: Numeric) -> bool:
        return safe_compare(a, b, Comparison.EQ)

    def floor_at(x: Numeric) -> Numeric:
        return -tenon_top_to_bottom_dim - dovetail_depth * x / tenon_depth

    def roof_at(x: Numeric) -> Numeric:
        for (x0, y0), (x1, y1) in zip(roof, roof[1:]):
            if x <= x1 and not same(x0, x1):
                return y0 + (y1 - y0) * (x - x0) / (x1 - x0)
        return roof[-1][1]

    top_wall = _mortise_wall_name(tenon_timber, top_face_dir)
    bottom_wall = _mortise_wall_name(tenon_timber, -top_face_dir)
    cap_walls = (_mortise_wall_name(tenon_timber, -lateral_dir), _mortise_wall_name(tenon_timber, lateral_dir))
    unused_names = {MT.MORTISE_BOTTOM, MT.WEDGE_SLOT_TIP, MT.WEDGE_SLOT_SLOPE, MT.WEDGE_SLOT_START, MT.WEDGE_SLOT_END,
                    top_wall, bottom_wall, *cap_walls}

    def wall(key: FeatureKey, name: Optional[str]) -> FeatureOverride:
        """Return a wall at `key`, named `name` the first time that name is asked for."""
        if name not in unused_names:
            name = None
        unused_names.discard(name)
        return FeatureOverride(key, name, _MORTISE_WALL)

    cuts: List[Numeric] = []
    for x in sorted([slot_low, slot_high, scalar(0), mortise_total_depth]):
        if not cuts or not same(cuts[-1], x):
            cuts.append(x)
    spans = [(low, high, low >= scalar(0) and high <= mortise_total_depth, low >= slot_low and high <= slot_high)
             for low, high in zip(cuts, cuts[1:])]
    # The span with both goes first, so the walls they share take the mortise's names.
    spans.sort(key=lambda span: not (span[2] and span[3]))

    mortise_pieces: List[CutCSG] = []
    for low, high, has_cavity, has_slot in spans:
        if not has_cavity and not has_slot:
            continue
        # Counter-clockwise, as ConvexPolygonExtrusion's boundary tests read it: up the high end,
        # back along the roof, down the low end, and out along the floor. Each side is named at
        # the point it starts from.
        if has_slot:
            roof_points = [(high, roof_at(high)), *((x, y) for x, y in reversed(roof) if low < x < high),
                           (low, roof_at(low))]
            sides = [(start, None if same(start[1], end[1]) else MT.WEDGE_SLOT_SLOPE)
                     for start, end in zip(roof_points, roof_points[1:])]
            sides.append((roof_points[-1], MT.WEDGE_SLOT_TIP if same(low, x_tip) and not has_cavity else None))
        else:
            sides = [((high, scalar(0)), top_wall), ((low, scalar(0)), None)]
        if has_cavity:
            high_end_name = MT.MORTISE_BOTTOM if is_blind and same(high, mortise_total_depth) else None
            sides = [((high, floor_at(high)), high_end_name), *sides, ((low, floor_at(low)), bottom_wall)]
        else:
            high_end_name = MT.WEDGE_SLOT_TIP if same(high, x_tip) else None
            sides = [((high, scalar(0)), high_end_name), *sides, ((low, scalar(0)), None)]
        # A roof that comes down to the floor leaves no end wall there.
        sides = [side for index, side in enumerate(sides)
                 if not (same(side[0][0], sides[(index + 1) % len(sides)][0][0])
                         and same(side[0][1], sides[(index + 1) % len(sides)][0][1]))]

        if has_cavity and has_slot:
            piece_label = "mortise_hole"
        elif has_cavity:
            piece_label = "mortise_hole_end" if low > scalar(0) else "mortise_hole_mouth"
        else:
            middle = (low + high) / scalar(2)
            piece_label = "wedge_slot_tip" if abs(middle - x_tip) < abs(middle - x_base_slot) else "wedge_slot"
        cap_names = cap_walls if has_cavity else (MT.WEDGE_SLOT_START, MT.WEDGE_SLOT_END)
        mortise_pieces.append(ConvexPolygonExtrusion(
            points=[create_v2(x, y) for (x, y), _ in sides],
            transform=extrusion_transform,
            start_distance=-half_lateral,
            end_distance=half_lateral,
            feature_overrides=[
                *(wall(side_key(index), name) for index, (_, name) in enumerate(sides)),
                wall(START_CAP, cap_names[0]),
                wall(END_CAP, cap_names[1]),
            ],
            label=CutCSGLabel(piece_label),
        ))

    mortise_negative_csg = SolidUnion(children=mortise_pieces, label=mortise_label)

    return DovetailTenonGeometeryResult(
        tenon_negative_csg=tenon_negative_csg,
        mortise_negative_csg=mortise_negative_csg,
        wedge_accessory_csg=wedge_accessory_csg,
    )


# ============================================================================
# Tusk Tenon Geometry
# ============================================================================

class TuskTenonGeometryResult(NamedTuple):
    """
    Result of computing the geometry for a tusk tenon's crosswise locking key.

    Attributes:
        tenon_hole_negative_csg: The crosswise hole cut through the (through-)tenon that the
            tusk key slides into.
        mortise_clearance_negative_csg: Extra clearance cut into the receiving (mortise)
            timber, only present when its rough stock still surrounds the tenon at the tusk
            hole's position (None otherwise).
        tusk_accessory_csg: The tusk key itself.
    """
    tenon_hole_negative_csg: CutCSG
    mortise_clearance_negative_csg: Optional[CutCSG]
    tusk_accessory_csg: CSGAccessory


def tusk_tenon_geometry(
    arrangement: ButtJointTimberArrangement,
    opposite_shoulder_position_global: V3,
    tenon_length_direction: Direction3D,
    entry_face_designation: TimberLongFace,
    entry_axis_extent: Numeric,
    tusk_parameters: Any,
    rough_half_extent_past_opposite_shoulder: Numeric,
    tusk_hole_label: CutCSGLabel = CutCSGLabel("tusk_hole"),
    tusk_clearance_label: CutCSGLabel = CutCSGLabel("tusk_clearance"),
) -> TuskTenonGeometryResult:
    """
    Build the crosswise locking key ("tusk") for a through mortise-and-tenon joint, the hole
    cut through the tenon for it, and (if needed) extra clearance cut into the receiving
    timber so the key can be slid crosswise into place.

    Mirrors dovetail_tenon_geometry's wedge: the key is a tapered prism, driven crosswise
    (perpendicular to the tenon's own length, through one of the tenon's long faces --
    entry_face_designation) through a hole in the through-tenon, positioned at the "opposite
    shoulder" reference. Like the wedge, it is asymmetric -- one side (Y=0) is flush with the
    opposite shoulder plane (the receiving timber's exit face), and the other side tapers
    (per tusk_angle) into the tenon's own body. The key's taper runs along the tenon's own
    length axis (the narrow, leading edge sits deepest, at the far side of the tenon's own
    cross-section; the taper continues into the back/tip stickout regions), so driving it in
    wedges the tenon's shoulder tight against the receiving timber's exit face. It is centered
    on the tenon's other cross axis (tusk_thickness).

        entry_face_designation
           v
    _______|_______
           |
        ___|
       /   \\___          <- tapers down to tusk_small_width at X=entry_axis_extent
    __/________\\_______ <- flush at Y=0 (opposite shoulder plane / receiving timber exit face)
     tusk_back_       tusk_tip_
     stickout          stickout
           |<-- entry_axis_extent -->|

    Args:
        arrangement: Butt joint arrangement (butt_timber = tenon, receiving_timber = mortise).
        opposite_shoulder_position_global: Center of the tenon's cross-section at the
            "opposite shoulder" reference position (where the tusk hole is centered along the
            tenon's length axis).
        tenon_length_direction: Direction from the entry shoulder toward the tenon's tip.
        entry_face_designation: Which of the tenon's long faces the tusk is driven in from.
        entry_axis_extent: The tenon's own cross-sectional size along the entry axis.
        tusk_parameters: Tusk shape parameters.
        rough_half_extent_past_opposite_shoulder: How far the receiving timber's rough stock
            extends past the "opposite shoulder" reference, measured along
            tenon_length_direction. <= 0 means no rough excess there (no clearance needed).

    Returns:
        TuskTenonGeometryResult with the tenon hole, optional mortise clearance, and the tusk
        accessory, all in global space.
    """
    from kumiki.rule import tan as _sym_tan

    tenon_timber = arrangement.butt_timber

    tusk_tip_stickout = (
        entry_axis_extent * scalar(2/3)
        if tusk_parameters.tusk_tip_stickout is None
        else tusk_parameters.tusk_tip_stickout
    )
    tusk_back_stickout = (
        entry_axis_extent * scalar(2/3)
        if tusk_parameters.tusk_back_stickout is None
        else tusk_parameters.tusk_back_stickout
    )

    entry_normal = tenon_timber.get_face_direction_global(entry_face_designation.to.face())
    drive_direction = -entry_normal

    # Extrusion local frame: X = drive direction (crosswise, into the tenon from the entry
    # face), Y = tenon's own length axis (the taper direction -- this is what converts driving
    # the key in into a lengthwise tightening force against the shoulder), Z = the tenon's
    # other cross axis (constant, = tusk_thickness).
    extrusion_orientation = Orientation.from_x_and_y(
        x_direction=drive_direction,
        y_direction=tenon_length_direction,
    )
    tusk_origin_global = opposite_shoulder_position_global + entry_normal * (entry_axis_extent / scalar(2))
    extrusion_transform = Transform(position=tusk_origin_global, orientation=extrusion_orientation)

    half_thickness = tusk_parameters.tusk_thickness / scalar(2)
    tan_tusk_angle = _sym_tan(tusk_parameters.tusk_angle)

    # X=0 is the entry face; X=entry_axis_extent is the tenon's own far cross-face. The taper
    # is referenced (at its small value) at the far side, so the key's narrow, leading edge is
    # driven in deepest first, exactly like a simple wedge/shim. Y=0 is flush with the opposite
    # shoulder plane (mirroring the wedge's flush side against dovetail_top_side_on_butt_timber)
    # -- the key's solid is one-sided (Y from 0 to width(x)), not centered, so its flat face
    # bears directly against the receiving timber's exit face.
    x_near = -tusk_back_stickout
    x_far = entry_axis_extent + tusk_tip_stickout
    width_near = tusk_parameters.tusk_small_width + (entry_axis_extent - x_near) * tan_tusk_angle
    width_far = tusk_parameters.tusk_small_width + (entry_axis_extent - x_far) * tan_tusk_angle

    tusk_profile_points = [
        create_v2(x_near, scalar(0)),
        create_v2(x_near, width_near),
        create_v2(x_far, width_far),
        create_v2(x_far, scalar(0)),
    ]

    tenon_hole_negative_csg = ConvexPolygonExtrusion(
        points=tusk_profile_points,
        transform=extrusion_transform,
        start_distance=-half_thickness,
        end_distance=half_thickness,
        label=tusk_hole_label,
    )

    full_tusk_length = entry_axis_extent + tusk_tip_stickout + tusk_back_stickout
    tusk_positive_csg = ConvexPolygonExtrusion(
        points=tusk_profile_points,
        transform=Transform.identity(),
        start_distance=-half_thickness,
        end_distance=half_thickness,
    )
    # Assembly: the tusk backs out the way it was driven in. It locks the joint, so it pops
    # first, at suborder -1, before the timbers themselves slide apart.
    tusk_accessory_csg = CSGAccessory(
        transform=extrusion_transform,
        positive_csg=tusk_positive_csg,
        assembly_freedom=AssemblyFreedom.translation(entry_normal, freed_after=full_tusk_length),
        assembly_ordering=Ordering(0, -1),
    )

    mortise_clearance_negative_csg = None
    if safe_compare(rough_half_extent_past_opposite_shoulder, scalar(0), Comparison.GT):
        # A plain rectangular prism (not tapered like the key itself) that lets the tapered
        # key slide crosswise into place: same width as the key (Z, tusk_thickness), height
        # from the opposite shoulder out to the rough face (Y), and long enough (X) for the
        # key to be slid in from fully retracted -- one full tusk-length behind the tenon
        # face -- forward to its seated tip position.
        clearance_x_start = -full_tusk_length
        clearance_y_end = rough_half_extent_past_opposite_shoulder
        clearance_profile_points = [
            create_v2(clearance_x_start, scalar(0)),
            create_v2(clearance_x_start, clearance_y_end),
            create_v2(x_far, clearance_y_end),
            create_v2(x_far, scalar(0)),
        ]
        mortise_clearance_negative_csg = ConvexPolygonExtrusion(
            points=clearance_profile_points,
            transform=extrusion_transform,
            start_distance=-half_thickness,
            end_distance=half_thickness,
            label=tusk_clearance_label,
        )

    return TuskTenonGeometryResult(
        tenon_hole_negative_csg=tenon_hole_negative_csg,
        mortise_clearance_negative_csg=mortise_clearance_negative_csg,
        tusk_accessory_csg=tusk_accessory_csg,
    )


# ============================================================================
# Peg Geometry
# ============================================================================

class PegPositionSpace(Enum):
    """Which timber's coordinate space to use when interpreting peg positions and orientations."""
    TENON = 1
    MORTISE = 2

    BUTT = 1
    RECEIVING = 2


# TODO add tenon bore offset parameter, it could be none | auto | Numeric
@dataclass(frozen=True)
class SimplePegParameters:
    """
    Parameters for simple pegs in mortise and tenon joints.

    Attributes:
        shape: Shape specification for the peg (from PegShape enum)
        peg_positions: List of (distance_from_shoulder, distance_from_centerline) tuples
                       - First value: distance along length axis measured from shoulder of tenon
                       - Second value: distance in perpendicular axis measured from center
        peg_position_space: Controls which timber's coordinate system is used to interpret each
                    component of peg_positions. A tuple of (shoulder_axis_space, lateral_axis_space).
                    - shoulder_axis_space (first element): controls distance_from_shoulder direction.
                      TENON = along tenon length axis. MORTISE = along mortise length axis.
                    - lateral_axis_space (second element): controls distance_from_centerline direction.
                      TENON = perpendicular to peg face normal and tenon length axis.
                      MORTISE = along mortise length axis.
        size: Peg diameter (for round pegs) or side length (for square pegs)
        depth: Depth measured from mortise face where peg goes in (None means all the way through the mortise timber)
        tenon_hole_offset: Offset distance of the hole in the tenon towards the shoulder so that the peg tightens the joint up. You should usually set this to 1-2mm
        peg_orientation: Controls which timber's face axes the peg cross-section is aligned to, plus an
                         optional CCW rotation around the drill axis. A tuple of (space, ccw_rotation_angle).
                         - space: TENON = align peg Y axis with the tenon length axis.
                                  MORTISE = align peg Y axis with the mortise length axis.
                         - ccw_rotation_angle: counter-clockwise rotation (in radians) around the drill
                           axis applied on top of the face-aligned basis. 0 = no rotation.
        stickout_length: Length the peg protrudes beyond the mortise entry face. If None, the peg sticks out by half its depth.
    """
    shape: PegShape
    peg_positions: List[Tuple[Numeric, Numeric]]
    size: Numeric
    depth: Optional[Numeric] = None
    tenon_hole_offset: Numeric = scalar(0)
    stickout_length: Optional[Numeric] = None
    peg_position_space: Tuple[PegPositionSpace, PegPositionSpace] = (
        PegPositionSpace.TENON,
        PegPositionSpace.TENON,
    )
    peg_orientation: Tuple[PegPositionSpace, Numeric] = (
        PegPositionSpace.TENON,
        scalar(0),
    )


@dataclass(frozen=True)
class PegPositionResult:
    """
    Computed geometry for a single peg, all positions and orientations in global space.

    Attributes:
        tenon_face_position_global: Center of the peg hole on the tenon face (no draw-bore offset).
        tenon_face_position_with_offset_global: Center of the peg hole on the tenon face,
            shifted toward the shoulder by tenon_hole_offset for draw-bore tightening.
        mortise_entry_position_global: Center of the peg hole on the mortise entry face.
        orientation_global: Orientation of the peg (Z-axis = drill direction into the timber).
        peg_depth: Depth of the peg hole (full chord through the mortise, or explicit depth).
        stickout_length: Length the peg protrudes beyond the mortise entry face.
    """
    tenon_face_position_global: V3
    tenon_face_position_with_offset_global: V3
    mortise_entry_position_global: V3
    orientation_global: Orientation
    peg_depth: Numeric
    stickout_length: Numeric


def locate_tenon_origin_on_shoulder(
    shoulder_plane: Plane, tenon_timber: TimberLike, tenon_end: TimberEnd, tenon_position: V2,
) -> V3:
    """Return where the tenon's axis meets `shoulder_plane`, in global space.

    `tenon_position` is the tenon's offset from the timber's centerline, in the tenon timber's
    local X and Y.
    """
    shoulder_point_global = mark_distance_from_end_along_centerline(
        shoulder_plane, tenon_timber, tenon_end,
    ).locate().position
    offset_global = (
        tenon_timber.get_face_direction_global(TimberFace.RIGHT) * tenon_position[0]
        + tenon_timber.get_face_direction_global(TimberFace.FRONT) * tenon_position[1]
    )
    tenon_end_direction = tenon_timber.get_face_direction_global(tenon_end)
    # Slide back along the tenon's axis onto the plane; on an angled joint the offset leaves it.
    return (
        shoulder_point_global
        + offset_global
        - tenon_end_direction
        * (safe_dot_product(offset_global, shoulder_plane.normal)
           / safe_dot_product(tenon_end_direction, shoulder_plane.normal))
    )


def compute_peg_positions(
    arrangement: ButtJointTimberArrangement,
    shoulder_plane: Plane,
    peg_parameters: SimplePegParameters,
    tenon_position: V2,
) -> List[PegPositionResult]:
    """
    Compute peg positions in global space for a mortise and tenon joint.

    Uses the arrangement's front_face_on_butt_timber as the peg face on the tenon.
    All computations are done in global space, using the measure/mark pattern where possible.

    Args:
        arrangement: Butt joint arrangement (butt_timber = tenon, receiving_timber = mortise).
                     Must have front_face_on_butt_timber set.
        shoulder_plane: The shoulder plane in global space (from
                        _compute_plane_parallel_to_receiving_length_axis_partially_perpendicular_to_butt).
        peg_parameters: Peg configuration (shape, positions, size, depth, offset).
        tenon_position: Offset of tenon center from timber centerline in tenon local cross-section (X, Y).

    Returns:
        List of PegPositionResult, one per peg_position entry.
    """
    tenon_timber = arrangement.butt_timber
    mortise_timber = arrangement.receiving_timber
    tenon_end = arrangement.butt_timber_end

    if arrangement.front_face_on_butt_timber is None:

        raise arrangement_error("arrangement.front_face_on_butt_timber must be set to determine the peg face", arrangement)
    tenon_face: TimberLongFace = arrangement.front_face_on_butt_timber
    peg_face: TimberFace = tenon_face.to.face()

    marking_origin_global = locate_tenon_origin_on_shoulder(shoulder_plane, tenon_timber, tenon_end, tenon_position)

    tenon_end_direction = tenon_timber.get_face_direction_global(tenon_end)

    tenon_face_plane = locate_face(tenon_timber, peg_face)
    peg_face_normal_global = tenon_face_plane.normal

    tenon_centerline = locate_centerline(tenon_timber)
    mortise_centerline = locate_centerline(mortise_timber)

    peg_drill_direction = -peg_face_normal_global
    peg_ray_direction = peg_face_normal_global

    orient_space, ccw_rotation_angle = peg_parameters.peg_orientation
    if orient_space == PegPositionSpace.TENON:
        peg_y_base = tenon_centerline.direction
    else:
        mortise_len_dir = mortise_centerline.direction
        if safe_dot_product(mortise_len_dir, tenon_end_direction) < 0:
            mortise_len_dir = -mortise_len_dir
        peg_y_base = mortise_len_dir

    if safe_zero_test(ccw_rotation_angle):
        peg_orientation_global = Orientation.from_z_and_y(
            z_direction=peg_drill_direction,
            y_direction=peg_y_base,
        )
    else:
        base_orientation = Orientation.from_z_and_y(
            z_direction=peg_drill_direction,
            y_direction=peg_y_base,
        )
        rotation_around_z = Orientation.from_angle_axis(
            ccw_rotation_angle,
            peg_drill_direction,
        )
        peg_orientation_global = Orientation(
            rotation_around_z.matrix * base_orientation.matrix
        )

    if tenon_face in [TimberLongFace.RIGHT, TimberLongFace.LEFT]:
        tenon_lateral_direction = tenon_timber.get_face_direction_global(TimberFace.FRONT)
    else:
        tenon_lateral_direction = tenon_timber.get_face_direction_global(TimberFace.RIGHT)

    results: List[PegPositionResult] = []

    for distance_from_shoulder, distance_from_centerline in peg_parameters.peg_positions:
        if peg_parameters.peg_position_space[0] == PegPositionSpace.TENON:
            shoulder_axis = tenon_end_direction
        else:
            mortise_len_dir = mortise_centerline.direction
            if safe_dot_product(mortise_len_dir, tenon_end_direction) < 0:
                mortise_len_dir = -mortise_len_dir
            shoulder_axis = mortise_len_dir

        if peg_parameters.peg_position_space[1] == PegPositionSpace.TENON:
            lateral_axis = tenon_lateral_direction
        else:
            lateral_axis = mortise_centerline.direction

        peg_center_global = (
            marking_origin_global
            + shoulder_axis * distance_from_shoulder
            + lateral_axis * distance_from_centerline
        )

        dist_to_face = safe_dot_product(
            tenon_face_plane.normal,
            tenon_face_plane.point - peg_center_global,
        )
        peg_pos_on_tenon_face_global = (
            peg_center_global + tenon_face_plane.normal * dist_to_face
        )

        offset_direction = -tenon_end_direction
        peg_pos_on_tenon_face_with_offset_global = (
            peg_pos_on_tenon_face_global
            + offset_direction * peg_parameters.tenon_hole_offset
        )

        ray_origin_local = mortise_timber.transform.global_to_local(
            peg_pos_on_tenon_face_global
        )
        ray_dir_local = safe_transform_vector(
            mortise_timber.transform.orientation.matrix.T,
            peg_ray_direction,
        )

        box_mins = [
            -mortise_timber.size[0] / 2,
            -mortise_timber.size[1] / 2,
            scalar(0),
        ]
        box_maxs = [
            mortise_timber.size[0] / 2,
            mortise_timber.size[1] / 2,
            mortise_timber.length,
        ]

        t_enter_vals = []
        t_exit_vals = []
        for axis in range(3):
            d = ray_dir_local[axis]
            if safe_zero_test(d):
                # A corner joint runs the mortise timber past its declared ends, so a peg may stand there.
                assert axis == 2 or box_mins[axis] <= ray_origin_local[axis] <= box_maxs[axis], (
                    f"Peg ray is parallel to mortise timber axis {axis} but peg position is "
                    f"outside the mortise timber bounds on that axis"
                )
            else:
                t1 = (box_mins[axis] - ray_origin_local[axis]) / d
                t2 = (box_maxs[axis] - ray_origin_local[axis]) / d
                t_enter_vals.append(min(t1, t2))
                t_exit_vals.append(max(t1, t2))

        assert t_enter_vals and t_exit_vals, (
            "Peg ray is parallel to all three mortise timber axes"
        )
        t_enter = max(t_enter_vals)
        t_exit = min(t_exit_vals)
        assert t_exit > t_enter, (
            "Peg ray does not intersect the mortise timber; "
            "check that the peg position and direction are correct"
        )

        peg_entry_t = t_exit if t_enter < 0 else t_enter
        peg_pos_on_mortise_face_global = (
            peg_pos_on_tenon_face_global + peg_ray_direction * peg_entry_t
        )

        if peg_parameters.depth is not None:
            peg_depth = peg_parameters.depth
        else:
            peg_depth = t_exit - t_enter
        if peg_parameters.stickout_length is not None:
            stickout_length = peg_parameters.stickout_length
        else:
            stickout_length = peg_depth * scalar(1, 2)

        results.append(PegPositionResult(
            tenon_face_position_global=peg_pos_on_tenon_face_global,
            tenon_face_position_with_offset_global=peg_pos_on_tenon_face_with_offset_global,
            mortise_entry_position_global=peg_pos_on_mortise_face_global,
            orientation_global=peg_orientation_global,
            peg_depth=peg_depth,
            stickout_length=stickout_length,
        ))

    return results


def convert_mortise_shoulder_inset_to_centerline_distance(
    mortise_shoulder_inset: Numeric,
    mortise_face: TimberFace,
    receiving_timber: TimberLike,
) -> Numeric:
    """
    Convert user-facing mortise shoulder inset parameter to centerline-relative distance.

    Inset is measured from the mortise entry face surface toward the centerline (inward).
    This function converts it to the signed distance from centerline (measured toward the tenon).

    Args:
        mortise_shoulder_inset: Distance from mortise entry face inward. 0 = shoulder flush
            with the entry face. Positive = shoulder deeper into the timber.
        mortise_face: The face of the receiving timber where the mortise enters.
        receiving_timber: The receiving timber.

    Returns:
        Signed distance from the timber centerline to the shoulder plane, measured toward
        the tenon side. 0 = shoulder at centerline.
    """
    inset_plane = locate_into_face(mortise_shoulder_inset, mortise_face, receiving_timber)
    inset_marking = mark_plane_from_edge_in_direction(inset_plane, receiving_timber, TimberCenterline.CENTERLINE)
    return inset_marking.distance


# ============================================================================
# Several Tenons on One Shoulder
# ============================================================================

@dataclass(frozen=True)
class ShoulderTenon:
    """
    One straight tenon standing on a shoulder shared with other tenons.

    The tenon keeps the same cross-section from the shoulder to its tip, so every tenon on the
    shoulder slides in along the butt timber's axis.

    Attributes:
        profile: The tenon's cross-section on the shoulder: a convex polygon in the (Y, Z)
            coordinates of the shoulder's marking space (see ButtJointShoulderResult), in either
            winding.
        length: Distance from the shoulder to the tenon's tip.
        mortise_depth: Distance from the shoulder to the bottom of its mortise. None: the
            mortise runs through to the receiving timber's far side.
        name: Label for the tenon's and the mortise's CSG nodes, e.g. "dovetail" names them
            "dovetail_tenon" and "dovetail_mortise".
    """
    profile: Sequence[V2]
    length: Numeric
    mortise_depth: Optional[Numeric] = None
    name: str = "tenon"


def rectangular_shoulder_tenon_profile(size: V2, center: V2) -> List[V2]:
    """Return the corners of a `size` rectangle centered on `center`, both in the shoulder marking
    space's (Y, Z) coordinates."""
    half_y, half_z = size[0] / scalar(2), size[1] / scalar(2)
    return [
        create_v2(center[0] - half_y, center[1] - half_z),
        create_v2(center[0] + half_y, center[1] - half_z),
        create_v2(center[0] + half_y, center[1] + half_z),
        create_v2(center[0] - half_y, center[1] + half_z),
    ]


def dovetail_shoulder_tenon_profile(
    mouth_center: V2,
    inward: V2,
    length: Numeric,
    mouth_width: Numeric,
    dovetail_angle: Numeric,
) -> List[V2]:
    """Return the corners of a dovetail's cross-section on the shoulder, narrowest at its mouth.

    Args:
        mouth_center: Middle of the narrow end, in the shoulder marking space's (Y, Z) coordinates.
            Put it on a face of the receiving timber for a dovetail that shows on that face.
        inward: Unit (Y, Z) direction from the mouth toward the wide end.
        length: Distance from the mouth to the wide end.
        mouth_width: Width of the narrow end.
        dovetail_angle: Angle of each flared side from `inward`. 0 makes a rectangle.
    """
    if safe_compare(length, scalar(0), Comparison.LE) or safe_compare(mouth_width, scalar(0), Comparison.LE):
        raise ValueError(f"length and mouth_width must be positive, got {length} and {mouth_width}")
    across = create_v2(-inward[1], inward[0])
    half_mouth = mouth_width / scalar(2)
    half_tail = half_mouth + length * tan(dovetail_angle)
    tail_center = mouth_center + inward * length
    return [
        mouth_center - across * half_mouth,
        mouth_center + across * half_mouth,
        tail_center + across * half_tail,
        tail_center - across * half_tail,
    ]


def _counter_clockwise(points: Sequence[V2]) -> List[V2]:
    """Return `points` wound counter-clockwise, reversing them if they run clockwise."""
    twice_area = sum(
        (a[0] * b[1] - b[0] * a[1] for a, b in zip(points, list(points[1:]) + [points[0]])),
        scalar(0),
    )
    return list(points) if safe_compare(twice_area, scalar(0), Comparison.GT) else list(reversed(points))


def join_tenons_on_shared_shoulder(
    arrangement: ButtJointTimberArrangement,
    shoulder: ButtJointShoulderResult,
    tenons: Sequence[ShoulderTenon],
    joint_type: str = "mortise_and_tenon",
) -> Joint:
    """Cut several straight tenons standing on one shoulder, and their mortises, into one Joint.

    Each tenon is its profile extruded from the shoulder along the butt timber's axis, and its
    mortise the same profile extruded to `mortise_depth`. The butt timber is cut away past the
    shoulder except for the tenons, and its end is cut at the longest tenon's tip. The timbers
    come apart by sliding along the butt timber's axis, as far as the longest tenon.

    No relief or pegs are cut: the timbers must be perfect where the joint is.

    Args:
        arrangement: The butt timber carries the tenons; the receiving timber takes the mortises.
        shoulder: The shared shoulder, from compute_butt_joint_shoulder. Its marking space gives
            the (Y, Z) coordinates the profiles are in.
        tenons: At least one tenon. Their mortises must not overlap one another.
        joint_type: The joint's JointTicket type.

    Raises:
        ValueError: if no tenon is given, a length or depth isn't positive, or a profile corner is
            outside the butt timber's cross-section.
    """
    if not tenons:
        raise ValueError("join_tenons_on_shared_shoulder needs at least one tenon")
    tenon_timber = arrangement.butt_timber
    mortise_timber = arrangement.receiving_timber
    insertion = shoulder.butt_direction
    origin = shoulder.marking_space.transform.position
    matrix = shoulder.marking_space.transform.orientation.matrix
    marking_y = create_v3(matrix[0, 1], matrix[1, 1], matrix[2, 1])
    marking_z = create_v3(matrix[0, 2], matrix[1, 2], matrix[2, 2])
    # Profile X and Y are the marking space's Y and Z, so the extrusion axis is its X: out of the
    # receiving timber. The tenons run from the shoulder at 0 to minus their length.
    profile_transform = Transform(position=origin, orientation=Orientation.from_x_and_y(marking_y, marking_z))
    far_side = (
        safe_dot_product(mortise_timber.get_bottom_position_global()
                         + mortise_timber.get_length_direction_global() * (mortise_timber.length / scalar(2))
                         - origin, insertion)
        + mortise_timber.get_size_in_direction_3d(insertion) / scalar(2)
    )

    kept_tenons: List[CutCSG] = []
    mortises: List[CutCSG] = []
    for tenon in tenons:
        depth = far_side if tenon.mortise_depth is None else tenon.mortise_depth
        if safe_compare(tenon.length, scalar(0), Comparison.LE) or safe_compare(depth, scalar(0), Comparison.LE):
            raise ValueError(f"{tenon.name}: length and mortise depth must be positive, got {tenon.length} and {depth}")
        for corner in tenon.profile:
            corner_local = tenon_timber.transform.global_to_local(origin + marking_y * corner[0] + marking_z * corner[1])
            if (safe_compare(abs(corner_local[0]), tenon_timber.size[0] / scalar(2), Comparison.GT)
                    or safe_compare(abs(corner_local[1]), tenon_timber.size[1] / scalar(2), Comparison.GT)):
                raise ValueError(f"{tenon.name}: profile corner {corner} is outside {tenon_timber.ticket.path}'s cross-section")
        points = _counter_clockwise(tenon.profile)
        kept_tenons.append(ConvexPolygonExtrusion(
            points=points, transform=profile_transform, start_distance=-tenon.length, end_distance=scalar(0),
            feature_overrides=[*(FeatureOverride(side_key(i), None, _TENON_FACE) for i in range(len(points))),
                               FeatureOverride(START_CAP, None, _TENON_FACE)],
            label=CutCSGLabel(f"{tenon.name}_tenon"),
        ))
        mortises.append(ConvexPolygonExtrusion(
            points=points, transform=profile_transform, start_distance=-depth, end_distance=scalar(0),
            feature_overrides=[*(FeatureOverride(side_key(i), None, _MORTISE_WALL) for i in range(len(points))),
                               FeatureOverride(START_CAP, None, _MORTISE_WALL)],
            label=CutCSGLabel(f"{tenon.name}_mortise"),
        ))

    shoulder_half_space = HalfSpace(
        normal=insertion, offset=safe_dot_product(insertion, origin), label=CutCSGLabel("shoulder"),
        feature_overrides=[shoulder_override(HALF_SPACE_PLANE, name=MT.SHOULDER, group=FeatureGroup.SHOULDER_PLANE)],
    )
    tenon_waste = Difference(base=shoulder_half_space, subtract=kept_tenons, label=CutCSGLabel("tenon_waste"))
    longest = tenons[0].length
    for tenon in tenons[1:]:
        if safe_compare(tenon.length, longest, Comparison.GT):
            longest = tenon.length
    tip_z_local = tenon_timber.transform.global_to_local(origin + insertion * longest)[2]
    tenon_end = arrangement.butt_timber_end

    tenon_cut = Cutting(
        timber=tenon_timber,
        maybe_top_end_cut_distance_from_bottom=tip_z_local if tenon_end == TimberEnd.TOP else None,
        maybe_bottom_end_cut_distance_from_bottom=tip_z_local if tenon_end == TimberEnd.BOTTOM else None,
        negative_csg=adopt_csg(None, tenon_timber.transform, tenon_waste),
        label=CutCSGLabel(joint_type),
        assembly_freedom=AssemblyFreedom.translation(-insertion, freed_after=longest),
    )
    mortise_cut = Cutting(
        timber=mortise_timber,
        negative_csg=with_print_clearance(
            adopt_csg(None, mortise_timber.transform, SolidUnion(children=mortises, label=CutCSGLabel("mortise_cut")))),
        label=CutCSGLabel(joint_type),
        assembly_freedom=AssemblyFreedom.translation(insertion, freed_after=longest),
    )
    return Joint(
        cuttings={tenon_timber.ticket.path: tenon_cut, mortise_timber.ticket.path: mortise_cut},
        ticket=JointTicket(joint_type=joint_type),
    )
