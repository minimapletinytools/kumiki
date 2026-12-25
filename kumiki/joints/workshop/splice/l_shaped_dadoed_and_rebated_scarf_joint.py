"""
Kumiki - L-shaped dadoed and rebated scarf joint (Hakosen Tsugi) construction functions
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


def cut_practice_L_shaped_dadoed_and_rebated_scarf_joint_on_coaxial_matched_timbers(
    arrangement: SpliceJointTimberArrangement,
    scarf_length: Numeric,
    rebated_shoulder_depth: Numeric,
    front_face_joint_centerline_lateral_distance_from_outer_face: Numeric,
    top_face_joint_centerline_lateral_distance_from_outer_face: Numeric,
    dado_depth: Numeric,
    rebated_shoulder_width: Optional[Numeric] = None,
    joint_center_relative_to_timber1_end: Numeric = scalar(0),
) -> Joint:
    """
    Creates an L-shaped dadoed and rebated scarf joint: a blind dadoed and rebated scarf (kakushi kanawa
    tsugi) with the kanawa tsugi's scarf, rebated shoulders and key on two faces instead of one.

    Timber1's end is a tongue in the corner between arrangement.front_face_on_timber1 and
    arrangement.top_face_on_timber1 (front.rotate_right() if None). Timber2 is an L that houses it from
    behind and below. The tongue's underside is the scarf seen on the front face; its back is the same
    scarf seen on the top face. Each has its own key: one enters from the front face, one from the top
    face. The other two faces show one line square across the timbers.

    A tongue at each timber's tip sits in a dado in the other's shoulder. Each follows both scarfs,
    around the corner.

    Args:
        arrangement: Splice arrangement with timber1, timber2, timber1_end, timber2_end and
            front_face_on_timber1. top_face_on_timber1, when set, must be adjacent to the front face.
        scarf_length: Length of the scarf along the timbers, shoulder to shoulder, as in the kanawa tsugi.
            The tip tongues reach dado_depth past it at each end.
        rebated_shoulder_depth: Depth of the rebated shoulders; the two form a key hole. With
            scarf_length and dado_depth it sets the scarf angle.
        front_face_joint_centerline_lateral_distance_from_outer_face: On the front face, the distance
            from the edge opposite the top face to the line both scarf tips lie on. It is the thickness
            of the L below the tongue.
        top_face_joint_centerline_lateral_distance_from_outer_face: The same on the top face, from the
            edge opposite the front face. It is the thickness of the L behind the tongue.
        dado_depth: Length of the tip tongues and their dadoes, along the timbers.
        rebated_shoulder_width: Width of the key holes along the scarf. None means
            rebated_shoulder_depth, a square hole.
        joint_center_relative_to_timber1_end: Distance from timber1's end inward to the middle of the
            key holes.

    Returns:
        Joint with both cut timbers and the two keys, "front_peg" and "top_peg".

    Notes:
        The dado width, the tip tongues' thickness, is rebated_shoulder_depth / cos(scarf angle), as in
        the kanawa tsugi.
        Both keys are at the joint center, so each stops where the other's hole begins. The corner the
        two holes share stays empty.
        A key is a Peg when its hole is square, else a CSGAccessory.
    """
    arrangement_check(arrangement.check_coaxial_and_matched(), arrangement)
    warn_if_arrangement_timbers_imperfect(arrangement)
    if arrangement.front_face_on_timber1 is None:
        raise arrangement_error("arrangement.front_face_on_timber1 must be set to determine the joint orientation", arrangement)

    timber1 = arrangement.timber1
    timber2 = arrangement.timber2
    timber1_end = arrangement.timber1_end
    timber2_end = arrangement.timber2_end
    front_face = arrangement.front_face_on_timber1
    top_face = arrangement.top_face_on_timber1 or front_face.rotate_right()
    arrangement_check(
        None if top_face in (front_face.rotate_right(), front_face.rotate_left())
        else "front_face_on_timber1 and top_face_on_timber1 must be adjacent faces",
        arrangement,
    )

    DD = dado_depth
    # Tip to tip: the tip tongues reach past the shoulders.
    SL = scarf_length + scalar(2) * DD
    SSD = rebated_shoulder_depth
    SSW = rebated_shoulder_width if rebated_shoulder_width is not None else SSD
    # Half the timber toward the top face and toward the front face.
    top = timber1.get_size_in_face_normal_axis(top_face) / scalar(2)
    front = timber1.get_size_in_face_normal_axis(front_face) / scalar(2)
    # The joint centerlines, from the timber's centerline: v of the front face's, w of the top face's.
    center_v = front_face_joint_centerline_lateral_distance_from_outer_face - top
    center_w = top_face_joint_centerline_lateral_distance_from_outer_face - front

    arrangement_check(None if SSD > 0 else "rebated_shoulder_depth must be positive")
    arrangement_check(None if SSW > 0 else "rebated_shoulder_width must be positive")
    arrangement_check(None if scarf_length > SSD else "rebated_shoulder_depth must be less than scarf_length")
    arrangement_check(None if DD > 0 else "dado_depth must be positive")

    half_run = sqrt((SL / scalar(2)) ** 2 - (SSD / scalar(2)) ** 2)
    scarf_hypotenuse = half_run + SSW / scalar(2)
    scarf_angle = atan2(SSD / scalar(2), half_run)
    sin_scarf_angle = sin(scarf_angle)
    cos_scarf_angle = cos(scarf_angle)
    # The scarf lines' separation measured across the timber: the tip tongues' thickness.
    DW = SSD / cos_scarf_angle
    # How far the scarf and its key rise past the joint centerline.
    rise = sin_scarf_angle * scarf_hypotenuse
    reach = DW if DW > rise else rise
    for name, center, half_size in (("front", center_v, top), ("top", center_w, front)):
        parameter = f"{name}_face_joint_centerline_lateral_distance_from_outer_face"
        arrangement_check(None if center - DW > -half_size else f"{parameter} must be more than the tip tongues' thickness")
        arrangement_check(None if center + reach < half_size else f"{parameter} must leave the tongue room for the scarf and its key")
    # Each tip tongue ends before the key hole's near and far sides.
    arrangement_check(
        None if DD < cos_scarf_angle * scarf_hypotenuse and DD < SL - cos_scarf_angle * scarf_hypotenuse - sin_scarf_angle * SSD
        else "dado_depth must end short of the rebated shoulders"
    )

    u_dir = -timber1.get_face_direction_global(timber1_end)
    top_dir = timber1.get_face_direction_global(top_face)
    depth_dir = timber1.get_face_direction_global(front_face)

    if timber1_end == TimberEnd.TOP:
        timber1_end_position_global = locate_top_center_position(timber1).position
    else:
        timber1_end_position_global = timber1.get_bottom_position_global()
    joint_center_global = timber1_end_position_global + u_dir * joint_center_relative_to_timber1_end

    # (u, v, w): u into timber1 from the joint center, v toward the top face, w toward the front face.
    half = SL / scalar(2)
    # The scarf from timber1's shoulder to its tip, about its joint centerline.
    shoulder = (half, scalar(0))
    step_near = (half - cos_scarf_angle * scarf_hypotenuse, rise)
    step_far = (step_near[0] - sin_scarf_angle * SSD, step_near[1] - cos_scarf_angle * SSD)
    tip = (-half, scalar(0))

    def extruder(across_dir: Direction3D, along_dir: Direction3D):
        """Return a function extruding a (u, across) polygon between two distances along `along_dir`."""
        z_dir = cross_product(u_dir, across_dir)
        flip = safe_dot_product(z_dir, along_dir) < 0
        transform = Transform(position=joint_center_global, orientation=Orientation(Matrix([
            [u_dir[0], across_dir[0], z_dir[0]],
            [u_dir[1], across_dir[1], z_dir[1]],
            [u_dir[2], across_dir[2], z_dir[2]],
        ])))

        def extrude(points: List[Tuple[Numeric, Numeric]], start: Numeric, end: Numeric) -> List[CutCSG]:
            if flip:
                start, end = -end, -start
            return [
                ConvexPolygonExtrusion(points=piece, transform=transform, start_distance=start, end_distance=end)
                for piece in decompose_simple_polygon_into_convex_pieces([create_v2(u, x) for (u, x) in points])
            ]
        return extrude

    # Front: (u, v) polygons extruded along w. Top: (u, w) polygons extruded along v.
    extrude_front = extruder(top_dir, depth_dir)
    extrude_top = extruder(depth_dir, top_dir)

    def box(u0: Numeric, u1: Numeric, v0: Numeric, v1: Numeric, w0: Numeric, w1: Numeric) -> List[CutCSG]:
        return extrude_front([(u0, v0), (u1, v0), (u1, v1), (u0, v1)], w0, w1)

    def at(center: Numeric, *points: Tuple[Numeric, Numeric]) -> List[Tuple[Numeric, Numeric]]:
        return [(u, x + center) for (u, x) in points]

    def turned(point: Tuple[Numeric, Numeric]) -> Tuple[Numeric, Numeric]:
        """Return timber2's side of the key hole: timber1's, half a turn about the key."""
        return (-point[0], -point[1])

    def under_timber1_scarf(center: Numeric, edge: Numeric) -> List[Tuple[Numeric, Numeric]]:
        """Return what timber1 loses under one scarf, down to `edge`, less its shoulder past timber2's tip tongue."""
        return [(-half, edge), *at(center, tip, step_far, step_near, shoulder, (half, -DW), (half - DD, -DW)), (half - DD, edge)]

    # Timber1 keeps the tongue above both scarfs, and at its tip only the strip within DW of them.
    # Timber2's tip strip sits in timber1's shoulder.
    timber1_waste = SolidUnion([
        *extrude_front(under_timber1_scarf(center_v, -top), center_w - DW, front),
        *extrude_top(under_timber1_scarf(center_w, -front), center_v - DW, top),
        *box(-half, half - DD, -top, center_v - DW, -front, center_w - DW),
        *box(-half, -half + DD, center_v + DW, top, center_w + DW, front),
    ], label=CutCSGLabel("scarf_waste"))

    # Timber2 loses what is above both of its scarfs, less the block its dado leaves at timber1's tip.
    # The subtracted solids run past the timber so no face of theirs lies on its surface.
    past = SL
    timber2_waste = SolidUnion([
        Difference(
            base=SolidUnion(extrude_front(
                [(-half, top), *at(center_v, tip, turned(step_near), turned(step_far), shoulder), (half, top)], -front, front)),
            subtract=[
                *extrude_top(
                    [(-half - past, -front - past), (-half - past, center_w),
                     *at(center_w, tip, turned(step_near), turned(step_far), shoulder),
                     (half + past, center_w), (half + past, -front - past)],
                    -top - past, top + past),
                *box(-half - past, -half + DD, center_v + DW, top + past, center_w + DW, front + past),
            ],
        ),
        *box(half - DD, half, -top, center_v - DW, -front, front),
        *box(half - DD, half, center_v - DW, top, -front, center_w - DW),
    ], label=CutCSGLabel("scarf_waste"))

    timber1_negative_csg_local = adopt_csg(None, timber1.transform, timber1_waste)
    timber2_negative_csg_local = adopt_csg(None, timber2.transform, timber2_waste)

    def distance_from_bottom(timber: TimberLike, u: Numeric) -> Numeric:
        return safe_dot_product(
            joint_center_global + u_dir * u - timber.get_bottom_position_global(), timber.get_length_direction_global(),
        )

    timber1_cut_end = distance_from_bottom(timber1, -half)
    timber2_cut_end = distance_from_bottom(timber2, half)

    # Timber2 leaves along both scarfs at once, a slide that also rises toward the top and front faces.
    disassembly_direction = safe_normalize_vector(-u_dir * cos_scarf_angle + (top_dir + depth_dir) * sin_scarf_angle)
    # The slide that carries the tip tongues dado_depth along the timbers.
    freed_after = DD * sqrt(scalar(1) + sin_scarf_angle ** 2) / cos_scarf_angle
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

    def key(into_dir: Direction3D, face_distance: Numeric, across_dir: Direction3D, center: Numeric,
            other_center: Numeric, other_dir: Direction3D) -> Accessory:
        """Return the key entering against `into_dir`'s face, down to where the other key's hole begins."""
        orientation = Orientation.from_z_and_y(-into_dir, u_dir * sin_scarf_angle + across_dir * cos_scarf_angle)
        transform = Transform(position=joint_center_global + across_dir * center + into_dir * face_distance, orientation=orientation)
        forward_length = face_distance - (other_center + rise)
        stickout_length = face_distance * scalar(2) / scalar(5)
        freedom = AssemblyFreedom.translation(into_dir, freed_after=forward_length + stickout_length)
        if SSW == SSD:
            return Peg(transform=transform, size=SSD, shape=PegShape.SQUARE,
                       forward_length=forward_length, stickout_length=stickout_length, assembly_freedom=freedom)
        # A Peg is square or round.
        return CSGAccessory(transform=transform, positive_csg=RectangularPrism(
            size=create_v2(SSW, SSD), transform=Transform.identity(),
            start_distance=-stickout_length, end_distance=forward_length), assembly_freedom=freedom)

    keys = {
        "front_peg": key(depth_dir, front, top_dir, center_v, center_w, depth_dir),
        "top_peg": key(top_dir, top, depth_dir, center_w, center_v, top_dir),
    }
    return with_print_clearance_on_contacts(Joint(
        cuttings={
            timber1.ticket.path: with_print_clearance(timber1_cut),
            timber2.ticket.path: timber2_cut,
        },
        ticket=JointTicket(joint_type="L_shaped_dadoed_and_rebated_scarf"),
        jointAccessories=keys,
        # With the keys out, timber2 slides along both scarfs until the tongues clear the dadoes,
        # then leaves away from the top face or the front face.
        assembly=assembly_in_slides(timber1.ticket.path, timber1, timber2.ticket.path, [
            (disassembly_direction, freed_after),
            [(-top_dir, timber1.get_size_in_face_normal_axis(top_face)),
             (-depth_dir, timber1.get_size_in_face_normal_axis(front_face))],
        ], keys),
    ))


def cut_practice_L_shaped_dadoed_and_rebated_scarf_joint_on_coaxial_matched_square_timbers(
    arrangement: SpliceJointTimberArrangement,
    scarf_length: Numeric,
    rebated_shoulder_depth: Numeric,
    front_face_joint_centerline_lateral_distance_from_outer_face: Numeric,
    top_face_joint_centerline_lateral_distance_from_outer_face: Numeric,
    dado_depth: Numeric,
    rebated_shoulder_width: Optional[Numeric] = None,
    joint_center_relative_to_timber1_end: Numeric = scalar(0),
) -> Joint:
    """
    Creates an L-shaped dadoed and rebated scarf joint (箱栓継ぎ / Hakosen Tsugi) on square timbers.

    cut_practice_L_shaped_dadoed_and_rebated_scarf_joint_on_coaxial_matched_timbers, which documents
    the arguments, with the timbers checked to be square.

    Args:
        arrangement: Splice arrangement of square timbers that share a centerline. front_face_on_timber1 is
            required.
        scarf_length: The length of the scarf along the timbers, shoulder to shoulder. The tip tongues reach
            dado_depth past it at each end.
        rebated_shoulder_depth: The depth of the rebated shoulders. Each pair of shoulders forms a key hole.
        front_face_joint_centerline_lateral_distance_from_outer_face: On the front face, the distance from
            the edge opposite the top face to the line that both scarf tips lie on.
        top_face_joint_centerline_lateral_distance_from_outer_face: On the top face, the distance from the
            edge opposite the front face to the line that both scarf tips lie on.
        dado_depth: The length of the tip tongues and their dados, along the timbers.
        rebated_shoulder_width: The width of the key holes along the scarf. If None, the holes are square.
        joint_center_relative_to_timber1_end: The distance from timber1's end inward to the middle of the
            joint.

    Returns:
        Joint with both cut timbers and the two keys, "front_peg" and "top_peg".
    """
    arrangement_check(arrangement.check_square(), arrangement)
    return cut_practice_L_shaped_dadoed_and_rebated_scarf_joint_on_coaxial_matched_timbers(
        arrangement,
        scarf_length=scarf_length,
        rebated_shoulder_depth=rebated_shoulder_depth,
        front_face_joint_centerline_lateral_distance_from_outer_face=front_face_joint_centerline_lateral_distance_from_outer_face,
        top_face_joint_centerline_lateral_distance_from_outer_face=top_face_joint_centerline_lateral_distance_from_outer_face,
        dado_depth=dado_depth,
        rebated_shoulder_width=rebated_shoulder_width,
        joint_center_relative_to_timber1_end=joint_center_relative_to_timber1_end,
    )


# Aliases for Japanese joint functions
cut_practice_箱栓継ぎ_on_coaxial_matched_square_timbers = cut_practice_L_shaped_dadoed_and_rebated_scarf_joint_on_coaxial_matched_square_timbers
cut_practice_hakosen_tsugi_on_coaxial_matched_square_timbers = cut_practice_L_shaped_dadoed_and_rebated_scarf_joint_on_coaxial_matched_square_timbers
