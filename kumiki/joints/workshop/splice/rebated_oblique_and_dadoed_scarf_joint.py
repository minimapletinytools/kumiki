"""
Kumiki - Rebated oblique and dadoed scarf joint (Kanawa Tsugi) construction functions
"""

from kumiki.construction import arrangement_error
from dataclasses import replace
from typing_extensions import deprecated
from typing import List, Optional, Tuple

from kumiki.timber import *
from kumiki.construction import *
from kumiki.rule import *
from kumiki.measuring import locate_top_center_position
from kumiki.user_warnings import warn_user
from ..shavings import decompose_simple_polygon_into_convex_pieces
from ..shavings.relief import warn_if_arrangement_timbers_imperfect
from kumiki.csg.print_clearance import with_print_clearance, with_print_clearance_on_contacts
from .splice_lap_stub_tenon_parameters import SpliceLapStubTenonParameters, splice_lap_stub_tenon_prisms


def cut_rebated_oblique_and_dadoed_scarf_joint_on_parallel_and_face_aligned_timbers(
    arrangement: SpliceJointTimberArrangement,
    rebated_shoulder_depth: Numeric,
    scarf_length: Numeric,
    dado_depth: Numeric,
    dado_height: Optional[Numeric] = None,
    stub_tenon_width: Optional[Numeric] = None,
    rebated_shoulder_length: Optional[Numeric] = None,
    joint_center_relative_to_timber1_end: Numeric = scalar(0),
    lateral_offset_from_midline: Numeric = scalar(0),
    stub_tenons: Optional[SpliceLapStubTenonParameters] = None,
) -> Joint:
    """
    Creates a rebated oblique and dadoed scarf joint (金輪継ぎ / Kanawa Tsugi).

    arrangement.front_face_on_timber1 determines the face which scarf cut profile is visible on.

    [![Kanawa-tsugi scarf, dado and stub tenon with the joint center located on timber 1](../../../assets/joint-drawings/kanawa-tsugi.svg)](../../../assets/joint-drawings/kanawa-tsugi.svg)

    Args:
        arrangement: Splice arrangement with timber1, timber2, timber1_end, timber2_end,
            and front_face_on_timber1.
        rebated_shoulder_depth: (Tsuki-tsuke (突付)) determines the depth of the rebated shoulder cut in the scarf joint, the 2 rebated shoulders form the pin hole for the square peg forming the Kusabi-ana (楔穴)
        scarf_length: Length of the scarf along the timbers, shoulder to shoulder. The dadoes reach dado_depth past it at each end.
        dado_depth: the "depth" of both dadoes (measured in the length axis of the timbers)
        dado_height: Deprecated, leave unset. The "height" of both dadoes (measured in the long face axis of the long face adjacent front_face_on_timber1), the dado width is always the entire size of the timber in the front_face_on_timber1 axis. If None, rebated_shoulder_depth / cos(scarf angle), so each extended scarf line meets a dado corner at a timber end
        stub_tenon_width: Deprecated, use stub_tenons. One stub tenon of this width on the profile's centerline.
        rebated_shoulder_length: determines the length of the rebated shoulder cut in the scarf joint, if None, defaults to rebated_shoulder_depth (forming a rectangular peg hole). Note this measures the width of the rectangular hole that gets created by the rebated shoulder, rather than the width from corner to corner of the rectangular hole which is how you might draw this joint by hand.
        joint_center_relative_to_timber1_end: determines the "center" of the joint (right in the middle of the rectangular peg hole) measured inward from the joint end of timber1. (positive means the joint center is further into timber1)
        lateral_offset_from_midline: determines the lateral offset of the joint profiles centerline from the midline of front_face_on_timber1
        stub_tenons: Stub tenons standing in each timber's dado, slotting through the other timber's end. The dado
            fixes their length and depth. Positions run along front_face_on_timber1's normal, positive toward
            that face, from timber1's centerline. None means no stub tenons.

    Returns:
        Joint object containing both cut timbers and the peg accessory.

    Notes:
        the oblique scarf face angle (Sogi-michi (斜面)) is determined by the rebated_shoulder_depth and the scarf's length between its tips, scarf_length + 2 * dado_depth
        all measurements are done relative to timber1, timber2 is expected to share the same axis and be the same size as timber1.
    """
    arrangement_check(arrangement.check_face_aligned_and_parallel_axis(), arrangement)
    warn_if_arrangement_timbers_imperfect(arrangement)
    if arrangement.front_face_on_timber1 is None:
        raise arrangement_error("arrangement.front_face_on_timber1 must be set to determine the joint orientation", arrangement)

    timber1 = arrangement.timber1
    timber2 = arrangement.timber2
    timber1_end = arrangement.timber1_end
    timber2_end = arrangement.timber2_end
    front_face = arrangement.front_face_on_timber1
    v_face = front_face.rotate_right()

    if rebated_shoulder_length is None:
        rebated_shoulder_length = rebated_shoulder_depth

    DD = dado_depth
    # Tip to tip: the dadoes reach past the shoulders.
    SL = scarf_length + scalar(2) * DD
    SSD = rebated_shoulder_depth
    SSL = rebated_shoulder_length
    if stub_tenon_width is not None:
        warn_user("stub_tenon_width is deprecated: pass stub_tenons, e.g. "
                  "SpliceLapStubTenonParameters.single_stub_tenon(width)", FutureWarning)
        arrangement_check(None if stub_tenons is None else "pass stub_tenons or stub_tenon_width, not both")
        arrangement_check(None if stub_tenon_width > 0 else "stub_tenon_width must be positive")
        stub_tenons = SpliceLapStubTenonParameters([(lateral_offset_from_midline, stub_tenon_width)])

    arrangement_check(
        None if SSL == SSD
        else "rebated_shoulder_length must equal rebated_shoulder_depth: the Kusabi peg accessory "
             "(kumiki.timber.Peg) only supports a square or round cross-section, so a non-square "
             "peg hole can't yet be represented by an accessory"
    )
    arrangement_check(None if scarf_length > SSD else "rebated_shoulder_depth must be less than scarf_length")
    arrangement_check(None if DD > 0 else "dado_depth must be positive")
    arrangement_check(None if SSD > 0 else "rebated_shoulder_depth must be positive")
    arrangement_check(None if scarf_length > 0 else "scarf_length must be positive")

    some_var_x = sqrt((SL / scalar(2)) ** 2 - (SSD / scalar(2)) ** 2)
    scarf_hypotneuse = some_var_x + SSL / scalar(2)
    scarf_angle = atan2(SSD / scalar(2), some_var_x)
    sin_scarf_angle = sin(scarf_angle)
    cos_scarf_angle = cos(scarf_angle)

    # SSD / cos(scarf_angle): the scarf lines' separation measured across the timber.
    if dado_height is not None:
        warn_user("dado_height is deprecated: leave it unset and it follows from rebated_shoulder_depth "
                  "and scarf_length", FutureWarning)
    DH = dado_height if dado_height is not None else SSD * SL / (scalar(2) * some_var_x)
    arrangement_check(None if DH > 0 else "dado_height must be positive")

    H = timber1.get_size_in_face_normal_axis(v_face)
    depth_size = timber1.get_size_in_face_normal_axis(front_face)

    if stub_tenons is not None:
        stub_tenons.check_fits(depth_size)
    arrangement_check(None if DH < H / scalar(2) else "dado_height must be less than half the timber's dimension in the front_face_on_timber1-adjacent axis")
    arrangement_check(None if DH >= SSD else "dado_height must be at least rebated_shoulder_depth")

    u_dir = -timber1.get_face_direction_global(timber1_end)
    v_dir = timber1.get_face_direction_global(v_face)
    lateral_dir = arrangement.timber1.get_face_direction_global(front_face)

    if timber1_end == TimberEnd.TOP:
        timber1_end_position_global = locate_top_center_position(timber1).position
    else:
        timber1_end_position_global = timber1.get_bottom_position_global()

    scarf_joint_center_global = timber1_end_position_global + u_dir * joint_center_relative_to_timber1_end + lateral_dir * lateral_offset_from_midline

    corner = (SL / scalar(2), scalar(0))
    p1 = (corner[0], DH)
    p2 = (p1[0] - DD, DH)
    p3 = (p2[0], H / scalar(2))

    p4 = (corner[0] - cos_scarf_angle * scarf_hypotneuse, corner[1] - (sin_scarf_angle * scarf_hypotneuse))
    p5 = (p4[0] - sin_scarf_angle * SSD, p4[1] + cos_scarf_angle * SSD)

    p6 = (-SL / scalar(2), 0)
    p7 = (p6[0], p6[1] - DH)
    p8 = (p7[0] + DD, p7[1])
    p9 = (p8[0], -H / scalar(2))

    left_boundary_u = -SL / scalar(2)
    p10 = (left_boundary_u, p3[1])
    p11 = (left_boundary_u, p9[1])
    profile_points = [p3, p2, p1, corner, p4, p5, p6, p7, p8, p9, p11, p10]

    depth_dir = timber1.get_face_direction_global(front_face)
    profile_orientation = Orientation(Matrix([
        [u_dir[0], v_dir[0], depth_dir[0]],
        [u_dir[1], v_dir[1], depth_dir[1]],
        [u_dir[2], v_dir[2], depth_dir[2]],
    ]))
    profile_transform = Transform(position=scarf_joint_center_global, orientation=profile_orientation)

    convex_pieces = [
        ConvexPolygonExtrusion(
            points=quad,
            transform=profile_transform,
            start_distance=-depth_size,
            end_distance=depth_size,
        )
        for quad in decompose_simple_polygon_into_convex_pieces(
            [create_v2(u, v) for (u, v) in profile_points]
        )
    ]

    timber1_profile_csg_global = SolidUnion(convex_pieces, label=CutCSGLabel("scarf_profile"))

    def reflect(p: Tuple[Numeric, Numeric]) -> Tuple[Numeric, Numeric]:
        return (-p[0], -p[1])

    corner2 = reflect(corner)
    p1_2 = reflect(p1)
    p2_2 = reflect(p2)
    p3_2 = reflect(p3)
    p4_2 = reflect(p4)
    p5_2 = reflect(p5)
    p6_2 = reflect(p6)
    p7_2 = reflect(p7)
    p8_2 = reflect(p8)
    p9_2 = reflect(p9)

    right_boundary_u = -left_boundary_u
    p10_2 = (right_boundary_u, p9_2[1])
    p11_2 = (right_boundary_u, p3_2[1])
    profile_points_2 = [p3_2, p2_2, p1_2, corner2, p4_2, p5_2, p6_2, p7_2, p8_2, p9_2, p10_2, p11_2]

    convex_pieces_2 = [
        ConvexPolygonExtrusion(
            points=quad,
            transform=profile_transform,
            start_distance=-depth_size,
            end_distance=depth_size,
        )
        for quad in decompose_simple_polygon_into_convex_pieces(
            [create_v2(u, v) for (u, v) in profile_points_2]
        )
    ]

    timber2_profile_csg_global = SolidUnion(convex_pieces_2, label=CutCSGLabel("scarf_profile"))

    # Each timber's dado is its lap: a stub stands in it the dado's length and depth, and slots through the
    # end of the other timber, which fills the dado.
    timber1_stubs: List[CutCSG] = []
    timber1_stubs_named: List[CutCSG] = []
    timber2_stubs: List[CutCSG] = []
    timber2_stubs_named: List[CutCSG] = []
    if stub_tenons is not None:
        centerline_center = timber1_end_position_global + u_dir * joint_center_relative_to_timber1_end
        dado_middle = u_dir * (SL / scalar(2) - DD / scalar(2)) + v_dir * H / scalar(2)
        for stubs, named, sign in ((timber1_stubs, timber1_stubs_named, -1), (timber2_stubs, timber2_stubs_named, 1)):
            plain_prisms, named_prisms = splice_lap_stub_tenon_prisms(
                stub_tenons, centerline_center + dado_middle * sign, -u_dir * sign, -v_dir * sign, lateral_dir,
                lap_length=DD, lap_depth=H / scalar(2) - DH,
            )
            stubs.extend(plain_prisms)
            named.extend(named_prisms)

    timber1_with_stubs_global = SolidUnion([
        Difference(timber1_profile_csg_global, timber1_stubs_named, label=CutCSGLabel("scarf_waste")),
        *timber2_stubs,
    ])
    timber1_negative_csg_local = adopt_csg(None, timber1.transform, timber1_with_stubs_global)

    timber2_with_stubs_global = SolidUnion([
        Difference(timber2_profile_csg_global, timber2_stubs_named, label=CutCSGLabel("scarf_waste")),
        *timber1_stubs,
    ])
    timber2_negative_csg_local = adopt_csg(None, timber2.transform, timber2_with_stubs_global)

    left_boundary_global = scarf_joint_center_global + u_dir * left_boundary_u
    left_boundary_distance_from_bottom = safe_dot_product(
        left_boundary_global - timber1.get_bottom_position_global(),
        timber1.get_length_direction_global(),
    )

    right_boundary_global = scarf_joint_center_global + u_dir * right_boundary_u
    right_boundary_distance_from_bottom = safe_dot_product(
        right_boundary_global - timber2.get_bottom_position_global(),
        timber2.get_length_direction_global(),
    )

    disassembly_direction = u_dir * (p4[0] - corner[0]) + v_dir * (p4[1] - corner[1])
    disassembly_direction = safe_normalize_vector(disassembly_direction)

    timber1_cut = Cutting(
        timber=timber1,
        maybe_top_end_cut_distance_from_bottom=left_boundary_distance_from_bottom if timber1_end == TimberEnd.TOP else None,
        maybe_bottom_end_cut_distance_from_bottom=left_boundary_distance_from_bottom if timber1_end == TimberEnd.BOTTOM else None,
        negative_csg=timber1_negative_csg_local,
        label=CutCSGLabel("scarf_cut"),
    )

    timber2_cut = Cutting(
        timber=timber2,
        maybe_top_end_cut_distance_from_bottom=right_boundary_distance_from_bottom if timber2_end == TimberEnd.TOP else None,
        maybe_bottom_end_cut_distance_from_bottom=right_boundary_distance_from_bottom if timber2_end == TimberEnd.BOTTOM else None,
        negative_csg=timber2_negative_csg_local,
        label=CutCSGLabel("scarf_cut"),
    )
    front_face_dir = arrangement.timber1.get_face_direction_global(arrangement.front_face_on_timber1)

    peg_orientation = Orientation.from_z_and_y(front_face_dir, v_dir)
    peg_orientation = Orientation.from_angle_axis(scarf_angle, front_face_dir) * peg_orientation
    peg = Peg(
        transform=Transform(position=scarf_joint_center_global, orientation=peg_orientation),
        size=rebated_shoulder_depth,
        shape=PegShape.SQUARE,
        forward_length=depth_size * scalar(3 / 5),
        stickout_length=depth_size * scalar(3 / 5),
        assembly_freedom=AssemblyFreedom.translation(-front_face_dir, freed_after=depth_size * scalar(6, 5)),
    )

    return with_print_clearance_on_contacts(Joint(
        cuttings={
            timber1.ticket.path: with_print_clearance(timber1_cut),
            timber2.ticket.path: timber2_cut,
        },
        ticket=JointTicket(joint_type="half_blind_tenoned_dadoed_rabbeted_scarf"),
        jointAccessories={"peg": peg},
        # With the peg out, timber2 slides along the scarf until it has gone dado_depth along the
        # timbers and the tongues clear the dadoes. Then it leaves sideways, either way, or off the scarf.
        assembly=assembly_in_slides(timber1.ticket.path, timber1, timber2.ticket.path, [
            (disassembly_direction, DD / cos_scarf_angle),
            [(front_face_dir, depth_size), (-front_face_dir, depth_size), (v_dir, H)],
        ], {"peg": peg}),
    ))


@deprecated("use cut_rebated_oblique_and_dadoed_scarf_joint_on_parallel_and_face_aligned_timbers instead")
def cut_half_blind_tenoned_dadoed_rabbeted_scarf_joint_on_aligned_timbers(
    arrangement: SpliceJointTimberArrangement,
    stepped_shoulder_depth: Optional[Numeric] = None,
    scarf_length: Optional[Numeric] = None,
    dado_depth: Optional[Numeric] = None,
    dado_height: Optional[Numeric] = None,
    stub_tenon_width: Optional[Numeric] = None,
    stepped_shoulder_length: Optional[Numeric] = None,
    joint_center_relative_to_timber1_end: Numeric = scalar(0),
    lateral_offset_from_midline: Numeric = scalar(0),
    *,
    rebated_shoulder_depth: Optional[Numeric] = None,
    rebated_shoulder_length: Optional[Numeric] = None,
) -> Joint:
    """Deprecated: the old name of cut_rebated_oblique_and_dadoed_scarf_joint_on_parallel_and_face_aligned_timbers, with its old argument names.

    [![Kanawa tsugi](../../../assets/joint-drawings/kanawa-tsugi.svg)](../../../assets/joint-drawings/kanawa-tsugi.svg)
    """
    actual_depth = rebated_shoulder_depth if rebated_shoulder_depth is not None else stepped_shoulder_depth
    actual_length = rebated_shoulder_length if rebated_shoulder_length is not None else stepped_shoulder_length
    assert actual_depth is not None, "rebated_shoulder_depth (or stepped_shoulder_depth) must be provided"
    assert scarf_length is not None, "scarf_length must be provided"
    assert dado_depth is not None, "dado_depth must be provided"
    return cut_rebated_oblique_and_dadoed_scarf_joint_on_parallel_and_face_aligned_timbers(
        arrangement=arrangement,
        rebated_shoulder_depth=actual_depth,
        scarf_length=scarf_length,
        dado_depth=dado_depth,
        dado_height=dado_height,
        stub_tenon_width=stub_tenon_width,
        rebated_shoulder_length=actual_length,
        joint_center_relative_to_timber1_end=joint_center_relative_to_timber1_end,
        lateral_offset_from_midline=lateral_offset_from_midline,
    )



# Aliases for Japanese joint functions
cut_kanawa_tsugi_joint_on_aligned_timbers = deprecated("use cut_kanawa_tsugi_on_parallel_and_face_aligned_timbers instead")(cut_rebated_oblique_and_dadoed_scarf_joint_on_parallel_and_face_aligned_timbers)
cut_kanawa_tsugi = deprecated("use cut_kanawa_tsugi_on_parallel_and_face_aligned_timbers instead")(cut_rebated_oblique_and_dadoed_scarf_joint_on_parallel_and_face_aligned_timbers)
cut_金輪継ぎ_on_parallel_and_face_aligned_timbers = cut_rebated_oblique_and_dadoed_scarf_joint_on_parallel_and_face_aligned_timbers
cut_kanawa_tsugi_on_parallel_and_face_aligned_timbers = cut_rebated_oblique_and_dadoed_scarf_joint_on_parallel_and_face_aligned_timbers
cut_金輪継ぎ_joint_on_aligned_timbers = deprecated("use cut_金輪継ぎ_on_parallel_and_face_aligned_timbers instead")(cut_rebated_oblique_and_dadoed_scarf_joint_on_parallel_and_face_aligned_timbers)
cut_金輪継ぎ = deprecated("use cut_金輪継ぎ_on_parallel_and_face_aligned_timbers instead")(cut_rebated_oblique_and_dadoed_scarf_joint_on_parallel_and_face_aligned_timbers)
cut_かなわつぎ_on_parallel_and_face_aligned_timbers = cut_rebated_oblique_and_dadoed_scarf_joint_on_parallel_and_face_aligned_timbers
cut_かなわつぎ_joint_on_aligned_timbers = deprecated("use cut_かなわつぎ_on_parallel_and_face_aligned_timbers instead")(cut_rebated_oblique_and_dadoed_scarf_joint_on_parallel_and_face_aligned_timbers)
cut_かなわつぎ = deprecated("use cut_かなわつぎ_on_parallel_and_face_aligned_timbers instead")(cut_rebated_oblique_and_dadoed_scarf_joint_on_parallel_and_face_aligned_timbers)
cut_rebated_oblique_and_dadoed_scarf_joint_on_aligned_timbers = deprecated("use cut_rebated_oblique_and_dadoed_scarf_joint_on_parallel_and_face_aligned_timbers instead")(cut_rebated_oblique_and_dadoed_scarf_joint_on_parallel_and_face_aligned_timbers)
cut_kanawa_tsugi_on_aligned_timbers = deprecated("use cut_kanawa_tsugi_on_parallel_and_face_aligned_timbers instead")(cut_rebated_oblique_and_dadoed_scarf_joint_on_parallel_and_face_aligned_timbers)
cut_金輪継ぎ_on_aligned_timbers = deprecated("use cut_金輪継ぎ_on_parallel_and_face_aligned_timbers instead")(cut_rebated_oblique_and_dadoed_scarf_joint_on_parallel_and_face_aligned_timbers)
cut_かなわつぎ_on_aligned_timbers = deprecated("use cut_かなわつぎ_on_parallel_and_face_aligned_timbers instead")(cut_rebated_oblique_and_dadoed_scarf_joint_on_parallel_and_face_aligned_timbers)


