"""
Kumiki - Blind dadoed and rebated scarf joint (Kakushi Kanawa Tsugi) construction function
"""

from typing import List, Optional, Tuple

from kumiki.construction import arrangement_error
from kumiki.timber import *
from kumiki.construction import *
from kumiki.rule import *
from kumiki.measuring import locate_top_center_position
from ..shavings import decompose_simple_polygon_into_convex_pieces
from ..shavings.relief import warn_if_arrangement_timbers_imperfect
from kumiki.csg.print_clearance import with_print_clearance, with_print_clearance_on_contacts


def cut_practice_blind_dadoed_and_rebated_scarf_joint_on_parallel_and_face_aligned_timbers(
    arrangement: SpliceJointTimberArrangement,
    rebated_shoulder_depth: Numeric,
    scarf_length: Numeric,
    dado_depth: Numeric,
    joint_center_relative_to_timber1_end: Numeric = scalar(0),
    top_side_middle_cut_lateral_offset: Numeric = scalar(0),
    rebated_shoulder_width: Optional[Numeric] = None,
    top_dado_width: Optional[Numeric] = None,
) -> Joint:
    """
    Creates a blind dadoed and rebated scarf joint (隠し金輪継ぎ / Kakushi Kanawa Tsugi): a kanawa tsugi
    whose scarf turns a corner, so it shows on two faces only.

    Timber1's end is a tongue in the corner between arrangement.front_face_on_timber1 and
    arrangement.top_face_on_timber1 (front.rotate_right() if None). Timber2 houses it from behind and
    below. The tongue's underside is the kanawa tsugi's scarf, with its rebated shoulders and peg hole,
    seen on the front face. Its back is the middle cut, parallel to the front face, seen on the top face
    as a line along the timbers. The other two faces show one line square across the timbers.

    A tongue at each timber's tip sits in a dado in the other's shoulder. Each follows both faces of
    the scarf, around the corner.

    Args:
        arrangement: Splice arrangement with timber1, timber2, timber1_end, timber2_end and
            front_face_on_timber1. top_face_on_timber1, when set, must be adjacent to the front face.
        rebated_shoulder_depth: Depth of the rebated shoulders; the two form the square peg hole.
            With scarf_length and dado_depth it sets the scarf angle.
        scarf_length: Length of the scarf along the timbers, shoulder to shoulder, as in the kanawa tsugi.
            The tip tongues reach dado_depth past it at each end.
        dado_depth: Length of the tip tongues and their dadoes, along the timbers.
        joint_center_relative_to_timber1_end: Distance from timber1's end inward to the middle of the
            peg hole.
        top_side_middle_cut_lateral_offset: Distance of the middle cut from timber1's centerline, positive away
            from front_face_on_timber1.
        rebated_shoulder_width: Width of the peg hole along the scarf. None means rebated_shoulder_depth,
            a square hole.
        top_dado_width: Thickness of the tip tongues and their dadoes as seen on the top face. None means
            the front dado width which is determined by the rebated_shoulder_depth

    Returns:
        Joint with both cut timbers and the peg.

    Notes:
        The front dado width, the tip tongues' thickness as seen on the front face, is
        rebated_shoulder_depth / cos(scarf angle), as in the kanawa tsugi: each extended scarf line meets
        a dado corner at a timber end.
        The peg hole is blind: it stops at the middle cut. The peg is a Peg when the hole is square,
        else a CSGAccessory.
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
    top_face = arrangement.top_face_on_timber1 or v_face
    arrangement_check(
        None if top_face in (v_face, front_face.rotate_left())
        else "front_face_on_timber1 and top_face_on_timber1 must be adjacent faces",
        arrangement,
    )
    top_sign = 1 if top_face == v_face else -1

    DD = dado_depth
    # Tip to tip: the tip tongues reach past the shoulders.
    SL = scarf_length + scalar(2) * DD
    SSD = rebated_shoulder_depth
    SSW = rebated_shoulder_width if rebated_shoulder_width is not None else SSD
    H = timber1.get_size_in_face_normal_axis(v_face)
    depth_size = timber1.get_size_in_face_normal_axis(front_face)
    middle_cut = -top_side_middle_cut_lateral_offset

    arrangement_check(None if SSD > 0 else "rebated_shoulder_depth must be positive")
    arrangement_check(None if SSW > 0 else "rebated_shoulder_width must be positive")
    arrangement_check(None if scarf_length > SSD else "rebated_shoulder_depth must be less than scarf_length")
    arrangement_check(None if DD > 0 else "dado_depth must be positive")

    half_run = sqrt((SL / scalar(2)) ** 2 - (SSD / scalar(2)) ** 2)
    scarf_hypotenuse = half_run + SSW / scalar(2)
    scarf_angle = atan2(SSD / scalar(2), half_run)
    sin_scarf_angle = sin(scarf_angle)
    cos_scarf_angle = cos(scarf_angle)
    # The scarf lines' separation measured across the timber.
    DH = SSD / cos_scarf_angle
    arrangement_check(None if DH < H / scalar(2) else "rebated_shoulder_depth is too large for the timber's dimension toward the top face")
    # The same thickness measured toward the front face.
    DW = top_dado_width if top_dado_width is not None else DH
    arrangement_check(None if DW > 0 else "top_dado_width must be positive")
    arrangement_check(
        None if abs(top_side_middle_cut_lateral_offset) + DW < depth_size / scalar(2)
        else "top_side_middle_cut_lateral_offset must leave the tip tongues' thickness on both sides of the middle cut"
    )
    # Each tip tongue ends before the peg hole's near and far sides.
    arrangement_check(
        None if DD < cos_scarf_angle * scarf_hypotenuse and DD < SL - cos_scarf_angle * scarf_hypotenuse - sin_scarf_angle * SSD
        else "dado_depth must end short of the rebated shoulders"
    )

    u_dir = -timber1.get_face_direction_global(timber1_end)
    v_dir = timber1.get_face_direction_global(v_face)
    top_dir = timber1.get_face_direction_global(top_face)
    depth_dir = timber1.get_face_direction_global(front_face)

    if timber1_end == TimberEnd.TOP:
        timber1_end_position_global = locate_top_center_position(timber1).position
    else:
        timber1_end_position_global = timber1.get_bottom_position_global()
    joint_center_global = timber1_end_position_global + u_dir * joint_center_relative_to_timber1_end

    # (u, v, w): u into timber1 from the joint center, v toward the top face, w toward the front face.
    half = SL / scalar(2)
    top = H / scalar(2)
    front = depth_size
    # The scarf, from timber1's shoulder to its tip; timber1's tongue is above it.
    shoulder = (half, scalar(0))
    step_near = (half - cos_scarf_angle * scarf_hypotenuse, sin_scarf_angle * scarf_hypotenuse)
    step_far = (step_near[0] - sin_scarf_angle * SSD, step_near[1] - cos_scarf_angle * SSD)
    tip = (-half, scalar(0))

    profile_transform = Transform(position=joint_center_global, orientation=Orientation(Matrix([
        [u_dir[0], v_dir[0], depth_dir[0]],
        [u_dir[1], v_dir[1], depth_dir[1]],
        [u_dir[2], v_dir[2], depth_dir[2]],
    ])))

    def extrude(points: List[Tuple[Numeric, Numeric]], start: Numeric, end: Numeric) -> List[CutCSG]:
        return [
            ConvexPolygonExtrusion(points=piece, transform=profile_transform, start_distance=start, end_distance=end)
            for piece in decompose_simple_polygon_into_convex_pieces([create_v2(u, v * top_sign) for (u, v) in points])
        ]

    def box(u0: Numeric, u1: Numeric, v0: Numeric, v1: Numeric, w0: Numeric, w1: Numeric) -> List[CutCSG]:
        return extrude([(u0, v0), (u1, v0), (u1, v1), (u0, v1)], w0, w1)

    def turned(point: Tuple[Numeric, Numeric]) -> Tuple[Numeric, Numeric]:
        """Return timber2's side of the peg hole: timber1's, half a turn about the peg."""
        return (-point[0], -point[1])

    # Timber1 keeps the tongue above the scarf and in front of the middle cut, and at its tip only the
    # strip within DH of those two faces. Timber2's tip strip sits in timber1's shoulder.
    timber1_waste = SolidUnion([
        *extrude([(-half, -top), tip, step_far, step_near, shoulder, (half, -DH), (half - DD, -DH), (half - DD, -top)],
                 middle_cut, front),
        *box(-half, half - DD, -top, top, -front, middle_cut),
        *box(half - DD, half, -DH, top, middle_cut - DW, middle_cut),
        *box(-half, -half + DD, DH, top, middle_cut + DW, front),
    ], label=CutCSGLabel("scarf_waste"))
    timber2_waste = SolidUnion([
        *extrude([(-half + DD, top), (-half + DD, DH), (-half, DH), tip, turned(step_near), turned(step_far), shoulder, (half, top)],
                 middle_cut, front),
        *box(-half, -half + DD, DH, top, middle_cut, middle_cut + DW),
        *box(half - DD, half, -top, -DH, -front, front),
        *box(half - DD, half, -DH, top, -front, middle_cut - DW),
    ], label=CutCSGLabel("scarf_waste"))

    timber1_negative_csg_local = adopt_csg(None, timber1.transform, timber1_waste)
    timber2_negative_csg_local = adopt_csg(None, timber2.transform, timber2_waste)

    def distance_from_bottom(timber: TimberLike, u: Numeric) -> Numeric:
        return safe_dot_product(
            joint_center_global + u_dir * u - timber.get_bottom_position_global(), timber.get_length_direction_global(),
        )

    timber1_cut_end = distance_from_bottom(timber1, -half)
    timber2_cut_end = distance_from_bottom(timber2, half)

    disassembly_direction = safe_normalize_vector(
        u_dir * (step_near[0] - shoulder[0]) + top_dir * (step_near[1] - shoulder[1]))
    timber1_cut = Cutting(
        timber=timber1,
        maybe_top_end_cut_distance_from_bottom=timber1_cut_end if timber1_end == TimberEnd.TOP else None,
        maybe_bottom_end_cut_distance_from_bottom=timber1_cut_end if timber1_end == TimberEnd.BOTTOM else None,
        negative_csg=timber1_negative_csg_local,
        label=CutCSGLabel("scarf_cut"),
    )
    timber2_cut = Cutting(
        timber=timber2,
        maybe_top_end_cut_distance_from_bottom=timber2_cut_end if timber2_end == TimberEnd.TOP else None,
        maybe_bottom_end_cut_distance_from_bottom=timber2_cut_end if timber2_end == TimberEnd.BOTTOM else None,
        negative_csg=timber2_negative_csg_local,
        label=CutCSGLabel("scarf_cut"),
    )

    # The peg goes in from the front face and stops at the middle cut.
    peg_orientation = Orientation.from_z_and_y(-depth_dir, u_dir * sin_scarf_angle + top_dir * cos_scarf_angle)
    peg_transform = Transform(position=joint_center_global + depth_dir * (depth_size / scalar(2)), orientation=peg_orientation)
    peg_forward_length = depth_size / scalar(2) - middle_cut
    peg_stickout_length = depth_size / scalar(5)
    peg_freedom = AssemblyFreedom.translation(depth_dir, freed_after=peg_forward_length + peg_stickout_length)
    peg: Accessory
    if SSW == SSD:
        peg = Peg(transform=peg_transform, size=SSD, shape=PegShape.SQUARE,
                  forward_length=peg_forward_length, stickout_length=peg_stickout_length,
                  assembly_freedom=peg_freedom)
    else:
        # A Peg is square or round.
        peg = CSGAccessory(transform=peg_transform, positive_csg=RectangularPrism(
            size=create_v2(SSW, SSD), transform=Transform.identity(),
            start_distance=-peg_stickout_length, end_distance=peg_forward_length), assembly_freedom=peg_freedom)

    return with_print_clearance_on_contacts(Joint(
        cuttings={
            timber1.ticket.path: with_print_clearance(timber1_cut),
            timber2.ticket.path: timber2_cut,
        },
        ticket=JointTicket(joint_type="blind_dadoed_and_rebated_scarf"),
        jointAccessories={"peg": peg},
        # With the peg out, timber2 slides along the scarf until the tongues clear the dadoes, then
        # leaves away from the top face or the front face.
        assembly=assembly_in_slides(timber1.ticket.path, timber1, timber2.ticket.path, [
            (disassembly_direction, DD / Abs(safe_dot_product(disassembly_direction, u_dir))),
            [(-top_dir, timber1.get_size_in_face_normal_axis(top_face)), (-depth_dir, depth_size)],
        ], {"peg": peg}),
    ))

def cut_practice_blind_dadoed_and_rebated_scarf_joint_on_coaxial_matched_square_timbers(
    arrangement: SpliceJointTimberArrangement,
    rebated_shoulder_depth: Numeric,
    scarf_length: Numeric,
    dado_depth: Numeric,
    joint_center_relative_to_timber1_end: Numeric = scalar(0),
    top_side_middle_cut_lateral_offset: Numeric = scalar(0),
    rebated_shoulder_width: Optional[Numeric] = None,
    top_dado_width: Optional[Numeric] = None,
) -> Joint:
    """
    Creates a blind dadoed and rebated scarf joint (箱隠し継ぎ / Hako Kakushi Tsugi) on square timbers.

    The same cut and arguments as `cut_practice_blind_dadoed_and_rebated_scarf_joint_on_parallel_and_face_aligned_timbers`;
    the timbers must also share a centerline and a square cross-section.

    Args:
        arrangement: Splice arrangement of square timbers that share a centerline. front_face_on_timber1 is
            required.
        rebated_shoulder_depth: The depth of the rebated shoulders. The two shoulders form the peg hole.
        scarf_length: The length of the scarf along the timbers, shoulder to shoulder. The tip tongues reach
            dado_depth past it at each end.
        dado_depth: The length of the tip tongues and their dados, along the timbers.
        joint_center_relative_to_timber1_end: The distance from timber1's end inward to the middle of the
            joint.
        top_side_middle_cut_lateral_offset: The distance of the middle cut from timber1's centerline, + is
            away from front_face_on_timber1.
        rebated_shoulder_width: The width of the peg hole along the scarf. If None, the hole is square.
        top_dado_width: The thickness of the tip tongues and their dados on the top face. If None, the
            same as on the front face.

    Returns:
        Joint with both cut timbers and the peg.
    """
    arrangement_check(arrangement.check_coaxial_and_matched(), arrangement)
    arrangement_check(arrangement.check_square(), arrangement)
    return cut_practice_blind_dadoed_and_rebated_scarf_joint_on_parallel_and_face_aligned_timbers(
        arrangement, rebated_shoulder_depth, scarf_length, dado_depth, joint_center_relative_to_timber1_end,
        top_side_middle_cut_lateral_offset, rebated_shoulder_width, top_dado_width,
    )


# Aliases for Japanese joint functions
cut_practice_箱隠し継ぎ_on_coaxial_matched_square_timbers = cut_practice_blind_dadoed_and_rebated_scarf_joint_on_coaxial_matched_square_timbers
cut_practice_hako_kakushi_tsugi_on_coaxial_matched_square_timbers = cut_practice_blind_dadoed_and_rebated_scarf_joint_on_coaxial_matched_square_timbers
cut_practice_隠し金輪継ぎ_on_parallel_and_face_aligned_timbers = cut_practice_blind_dadoed_and_rebated_scarf_joint_on_parallel_and_face_aligned_timbers
cut_practice_kakushi_kanawa_tsugi_on_parallel_and_face_aligned_timbers = cut_practice_blind_dadoed_and_rebated_scarf_joint_on_parallel_and_face_aligned_timbers
