"""
Kumiki - Sliding dovetail joints between boards, with and without locking keys.
"""

from dataclasses import dataclass, replace
from typing import List, Optional, Sequence, Union

from kumiki.assembly import Ordering
from kumiki.timber import AssemblyFreedom, CSGAccessory, Accessory, TimberFace, Cutting, Joint, JointTicket
from kumiki.rule import (
    Numeric,
    V3,
    Matrix,
    tan,
    degrees,
    scalar,
    create_v2,
    Comparison,
    safe_compare,
    safe_dot_product,
    safe_normalize_vector,
)
from kumiki.csg.cutcsg import (
    CutCSG,
    CutCSGLabel,
    RectangularPrism,
    ConvexPolygonExtrusion,
    SolidUnion,
    Difference,
    Intersection,
    HalfSpace,
    FeatureOverride,
    FeatureProperties,
    adopt_csg,
    measured_against,
    side_key,
)
from kumiki.construction import (
    Transform,
    Orientation,
    ButtJointBoardArrangement,
    arrangement_error,
)
from kumiki.measuring import locate_face
from kumiki.user_warnings import warn_user
from kumiki.csg.print_clearance import with_print_clearance, with_print_clearance_on_contacts


def _lateral_positive_dovetail_face(butt_timber_face: TimberFace, front_face_on_butt_timber: TimberFace) -> TimberFace:
    axis_groups = (
        (TimberFace.RIGHT, TimberFace.LEFT),
        (TimberFace.FRONT, TimberFace.BACK),
        (TimberFace.TOP, TimberFace.BOTTOM),
    )
    used_faces = {
        butt_timber_face, butt_timber_face.get_opposite_face(),
        front_face_on_butt_timber, front_face_on_butt_timber.get_opposite_face(),
    }
    for positive_face, _negative_face in axis_groups:
        if positive_face not in used_faces:
            return positive_face
    raise AssertionError(
        "unreachable: butt_timber_face and front_face_on_butt_timber are perpendicular, "
        "so exactly one axis group must be left over for the lateral axis"
    )


#: The trapezoid's sides run point n to point n+1: the left flank, the wide face, the right flank. Each
#: flank's angle is measured from the wide face.
_SLIDING_DOVETAIL_FACES = (
    FeatureOverride(side_key(0), "dovetail_left_flank", measured_against(FeatureProperties(), "dovetail_wide_face")),
    FeatureOverride(side_key(1), "dovetail_wide_face",
                    measured_against(FeatureProperties(), "dovetail_left_flank", "dovetail_right_flank")),
    FeatureOverride(side_key(2), "dovetail_right_flank", measured_against(FeatureProperties(), "dovetail_wide_face")),
)


def _dovetail_trapezoid_points(
    dovetail_small_width: Numeric,
    dovetail_depth: Numeric,
    dovetail_angle: Numeric,
    lateral_offset: Numeric,
) -> List[V3]:
    half_small = dovetail_small_width / scalar(2)
    flare = tan(dovetail_angle) * dovetail_depth
    return [
        create_v2(lateral_offset - half_small, scalar(0)),
        create_v2(lateral_offset - half_small - flare, dovetail_depth),
        create_v2(lateral_offset + half_small + flare, dovetail_depth),
        create_v2(lateral_offset + half_small, scalar(0)),
    ]


def cut_practice_sliding_dovetail_joint_on_orthogonal_boards(
    arrangement: ButtJointBoardArrangement,
    dovetail_depth: Numeric,
    dovetail_small_width: Numeric,
    dovetail_angle: Numeric,
    lateral_offset: Numeric = scalar(0),
    dovetail_length: Optional[Numeric] = None,
    # TODO rename to shorten_dovetail_from_front_face_on_butt_timber_by
    shorten_dovetail_by: Numeric = scalar(0),
    extend_front_dovetail_housing_by: Union[None, Numeric] = scalar(0),
    taper_angle: Numeric = scalar(0),
) -> Joint:
    """
    cuts a sliding dovetail joint, the dovetail slides in from the front_face_on_butt_timber direction

    [![Sliding dovetail](../../../assets/joint-drawings/sliding-dovetail.svg)](../../../assets/joint-drawings/sliding-dovetail.svg)

    Args:
        arrangement: Boards at right angles. Must set front_face_on_butt_timber to the side the dovetail slides
            in from.
        dovetail_depth: the depth of the dovetail, see diagram
        dovetail_small_width: the width of the smaller part of the dovetail, see diagram
        dovetail_angle: The angle that each side of the dovetail leans outward. Must be >=0. 0 is perpendicular.
        lateral_offset: offset the dovetail from the centerline by this amount (sign based on local axis of the butting timber and not based on front_face_on_butt_timber)
        dovetail_length: the length of the dovetail on the butting timber, measurement starts from where shorten_dovetail_by defines the start of the dovetail.
        shorten_dovetail_by: shortens the dovetail from front_face_on_butt_timber by this amount (i.e. so part of the dovetail on the butting board is cut off)
        extend_front_dovetail_housing_by: extend the front side of the dovetail housing from the end of the shortened dovetail by this amount. If `None` extends all the way through. Note that the back side is always extended to the end of the receiving timber so that the joint can be assembled.
        taper_angle: the narrower side is always pointing towards front_face_on_butt_timber

    Returns:
        Joint with both cut timbers.
    """
    if not 0 <= dovetail_angle < degrees(90):
        raise ValueError("dovetail_angle must be at least 0 and less than 90 degrees")
    if safe_compare(dovetail_angle, degrees(45), Comparison.GT):
        warn_user("dovetail_angle is over 45 degrees, which makes a very wide dovetail. 0 is perpendicular, so for "
                  "sides at 80 degrees to the shoulder, pass 10 degrees.")
    butt_timber = arrangement.butt_timber
    receiving_timber = arrangement.receiving_timber
    butt_timber_face = arrangement.butt_timber_face
    if arrangement.front_face_on_butt_timber is None:
        raise arrangement_error("front_face_on_butt_timber is required for cut_practice_sliding_dovetail_joint_on_orthogonal_boards", arrangement)
    front_face_on_butt_timber = arrangement.front_face_on_butt_timber

    orthogonal_error = arrangement.check_orthogonal()
    assert orthogonal_error is None, orthogonal_error

    perfection_error = arrangement.check_perfection()
    assert perfection_error is None, perfection_error

    depth_dir = butt_timber.get_face_direction_global(butt_timber_face)
    slide_dir = butt_timber.get_face_direction_global(front_face_on_butt_timber)
    lateral_positive_face = _lateral_positive_dovetail_face(butt_timber_face, front_face_on_butt_timber)
    lateral_dir = butt_timber.get_face_direction_global(lateral_positive_face)

    entry_face = receiving_timber.get_closest_oriented_face_from_global_direction(-depth_dir)
    assert receiving_timber.is_face_perfect(entry_face), (
        "receiving_timber's entry face must be perfect"
    )

    shoulder = locate_face(receiving_timber, entry_face)
    front_face_plane = locate_face(butt_timber, front_face_on_butt_timber)

    t = safe_dot_product(shoulder.point - front_face_plane.point, shoulder.normal) / safe_dot_product(depth_dir, shoulder.normal)
    marking_origin = front_face_plane.point + depth_dir * t

    def s_coord(point: V3) -> Numeric:
        return safe_dot_product(point - marking_origin, slide_dir)

    butt_face_point = locate_face(butt_timber, butt_timber_face).point
    depth_extent = safe_dot_product(butt_face_point - marking_origin, depth_dir)
    assert safe_compare(depth_extent - dovetail_depth, 0, Comparison.GE), (
        "butt_timber's butting face must extend by at least dovetail_depth beyond the joint shoulder"
    )

    lateral_dimension = butt_timber.get_size_in_face_normal_axis(lateral_positive_face)

    s_butt_front = s_coord(front_face_plane.point)
    s_butt_back = s_coord(locate_face(butt_timber, front_face_on_butt_timber.get_opposite_face()).point)

    receiving_back_face = receiving_timber.get_closest_oriented_face_from_global_direction(-slide_dir)
    receiving_front_face = receiving_back_face.get_opposite_face()
    s_receiving_back = s_coord(locate_face(receiving_timber, receiving_back_face).point)
    s_receiving_front = s_coord(locate_face(receiving_timber, receiving_front_face).point)

    s_tongue_front = s_butt_front - shorten_dovetail_by
    if dovetail_length is None:
        s_tongue_back = s_butt_back
    else:
        s_tongue_back = s_tongue_front - dovetail_length
        assert safe_compare(s_tongue_back - s_butt_back, 0, Comparison.GE), (
            "dovetail_length exceeds the material available on butt_timber past shorten_dovetail_by"
        )

    if extend_front_dovetail_housing_by is None:
        s_housing_front = s_receiving_front
    else:
        s_housing_front = s_tongue_front + extend_front_dovetail_housing_by
    s_housing_back = s_receiving_back

    profile_orientation = Orientation(Matrix([
        [lateral_dir[0], depth_dir[0], slide_dir[0]],
        [lateral_dir[1], depth_dir[1], slide_dir[1]],
        [lateral_dir[2], depth_dir[2], slide_dir[2]],
    ]))
    profile_transform = Transform(position=marking_origin, orientation=profile_orientation)

    def _taper_intersection(csg):
        if safe_compare(taper_angle, 0, Comparison.EQ):
            return csg
        taper_k = tan(taper_angle)
        clip_half_width = lateral_dimension
        walls = []
        for sign in (scalar(1), scalar(-1)):
            outward_normal = safe_normalize_vector(lateral_dir * sign + slide_dir * taper_k)
            point_on_boundary = marking_origin + lateral_dir * (sign * clip_half_width) + slide_dir * s_receiving_back
            inward_normal = -outward_normal
            offset = safe_dot_product(inward_normal, point_on_boundary)
            walls.append(HalfSpace(normal=inward_normal, offset=offset,
                                   label=CutCSGLabel("dovetail_taper_wall")))
        return Intersection(
            Intersection(csg, walls[0]),
            walls[1],
            label=CutCSGLabel("dovetail_tapered"),
        )

    def _trapezoid_extrusion(s_start: Numeric, s_end: Numeric, label: str):
        points = _dovetail_trapezoid_points(dovetail_small_width, dovetail_depth, dovetail_angle, lateral_offset)
        extrusion = ConvexPolygonExtrusion(
            points=points,
            transform=profile_transform,
            start_distance=s_start,
            end_distance=s_end,
            feature_overrides=_SLIDING_DOVETAIL_FACES,
            label=CutCSGLabel(label),
        )
        assert extrusion.is_valid(), f"dovetail trapezoid profile is not a valid convex polygon (label={label})"
        return _taper_intersection(extrusion)

    def _full_depth_box(s_start: Numeric, s_end: Numeric, label: str):
        transform = Transform(
            position=marking_origin + depth_dir * (depth_extent / scalar(2)),
            orientation=profile_orientation,
        )
        return RectangularPrism(
            size=Matrix([lateral_dimension, depth_extent]),
            transform=transform,
            start_distance=s_start,
            end_distance=s_end,
            label=CutCSGLabel(label),
        )

    tongue_cuts: List = []
    if safe_compare(s_tongue_back, s_tongue_front, Comparison.LT):
        box_prism = _full_depth_box(s_tongue_back, s_tongue_front, "dovetail_wings")
        trapezoid_for_tongue = _trapezoid_extrusion(s_tongue_back, s_tongue_front, "dovetail_tongue_profile")
        tongue_cuts.append(Difference(
            base=box_prism, subtract=[trapezoid_for_tongue],
            label=CutCSGLabel("dovetail_wings_waste"),
        ))

    if safe_compare(shorten_dovetail_by, 0, Comparison.GT):
        tongue_cuts.append(_full_depth_box(s_tongue_front, s_butt_front, "dovetail_shortened_clearance"))

    if safe_compare(s_tongue_back - s_butt_back, 0, Comparison.GT):
        tongue_cuts.append(_full_depth_box(s_butt_back, s_tongue_back, "dovetail_length_clearance"))

    assert tongue_cuts, "shorten_dovetail_by/dovetail_length leaves no material for butt_timber's own actual depth extent to cut"
    butt_negative_csg = SolidUnion(children=tongue_cuts, label=CutCSGLabel("sliding_dovetail")) if len(tongue_cuts) > 1 else tongue_cuts[0]

    butt_cutting = Cutting(
        timber=butt_timber,
        negative_csg=adopt_csg(None, butt_timber.transform, butt_negative_csg),
        label=CutCSGLabel("sliding_dovetail"),
    )

    assert safe_compare(s_housing_back, s_housing_front, Comparison.LT), (
        "extend_front_dovetail_housing_by leaves no housing length to cut"
    )
    housing_csg = _trapezoid_extrusion(s_housing_back, s_housing_front, "dovetail_housing")
    receiving_cutting = Cutting(
        timber=receiving_timber,
        negative_csg=adopt_csg(None, receiving_timber.transform, housing_csg),
        label=CutCSGLabel("sliding_dovetail"),
    )

    # The housing is open at the receiving timber's back, so the dovetail leaves that way.
    escape_freed_after = s_tongue_front - s_housing_back
    butt_cutting = replace(
        butt_cutting,
        assembly_freedom=AssemblyFreedom.translation(-slide_dir, freed_after=escape_freed_after),
    )
    receiving_cutting = replace(
        receiving_cutting,
        assembly_freedom=AssemblyFreedom.translation(slide_dir, freed_after=escape_freed_after),
    )

    return with_print_clearance_on_contacts(Joint(
        cuttings={
            butt_timber.ticket.path: butt_cutting,
            receiving_timber.ticket.path: with_print_clearance(receiving_cutting),
        },
        ticket=JointTicket(joint_type="sliding_dovetail"),
    ))


@dataclass(frozen=True)
class SlidingDovetailKeyParameters:
    """A loose rectangular key across a sliding dovetail, and the housing it goes in.

    The key's length runs along the butt timber's top-bottom axis, its width along the dovetail's
    slide and its depth from the joint shoulder into the receiving timber.

    Args:
        key_width: the key's size along the slide axis.
        key_length: the key's size along the top-bottom axis.
        key_depth: how far the key reaches into the receiving timber from the shoulder.
        key_start_position_past_top_face_on_butt_timber: where the key's top end sits, measured out from
            top_face_on_butt_timber. The key runs down from there by key_length.
        top_extra_housing_space: how far the housing in the receiving timber runs on above the key's
            tip. The key goes in here, so it should be at least key_length. `None` is key_length.
        bottom_extra_housing_space: how far the housing in the receiving timber runs on below the
            key's bottom end. `None` is 0.
        key_offset_from_front_face_on_butt_timber: where the middle of the key's width is, measured
            from front_face_on_butt_timber, + going into the butt timber.
        housing_draw_offset: moves the housing in the receiving timber toward front_face_on_butt_timber
            by this much, while the slot in the butt timber and the key stay. Driving the key in then
            draws the receiving timber further onto the dovetail, like a drawbored peg.
    """
    key_width: Numeric
    key_length: Numeric
    key_depth: Numeric
    key_start_position_past_top_face_on_butt_timber: Numeric
    top_extra_housing_space: Optional[Numeric] = None
    bottom_extra_housing_space: Optional[Numeric] = None
    key_offset_from_front_face_on_butt_timber: Numeric = scalar(0)
    housing_draw_offset: Numeric = scalar(0)


def _with_more_cut(cutting: Cutting, more: List[CutCSG]) -> Cutting:
    """Return `cutting` also removing `more`, given in its timber's local space."""
    cut = cutting.negative_csg
    assert cut is not None
    if isinstance(cut, SolidUnion):
        return replace(cutting, negative_csg=replace(cut, children=[*cut.children, *more]))
    return replace(cutting, negative_csg=SolidUnion(children=[cut, *more], label=CutCSGLabel("dovetail_and_key_housings")))


def cut_practice_sliding_dovetail_joint_with_locking_keys(
    arrangement: ButtJointBoardArrangement,
    dovetail_depth: Numeric,
    dovetail_small_width: Numeric,
    dovetail_angle: Numeric,
    keys: Sequence[SlidingDovetailKeyParameters],
    lateral_offset: Numeric = scalar(0),
    dovetail_length: Optional[Numeric] = None,
    shorten_dovetail_by: Numeric = scalar(0),
    extend_front_dovetail_housing_by: Union[None, Numeric] = scalar(0),
) -> Joint:
    """
    Cut a sliding dovetail joint held from sliding back out by loose keys across the dovetail.

    Each key goes into its housing in the receiving timber beside the butt timber, above
    top_face_on_butt_timber, then slides down across the dovetail.

    Args:
        arrangement: Boards at right angles. Must set front_face_on_butt_timber to the side the dovetail slides
            in from, and top_face_on_butt_timber to the side the keys go in from.
        dovetail_depth: The depth of the dovetail into the receiving timber.
        dovetail_small_width: The width of the dovetail at its narrow side, the shoulder.
        dovetail_angle: The angle that each side of the dovetail leans outward. Must be >=0. 0 is perpendicular.
        keys: The size and position of each key.
        lateral_offset: The offset of the dovetail from the butt timber's centerline, + is along the butt
            timber's own local axis.
        dovetail_length: The length of the dovetail along the slide, from where shorten_dovetail_by starts
            it. If None, the dovetail runs to the back of the butt timber.
        shorten_dovetail_by: The distance from front_face_on_butt_timber to the start of the dovetail.
        extend_front_dovetail_housing_by: The length of the housing in front of the dovetail. If None, the
            housing runs out through the front of the receiving timber.

    Returns:
        Joint with both cut timbers and the keys.
    """
    if arrangement.top_face_on_butt_timber is None:
        raise arrangement_error("top_face_on_butt_timber is required for cut_practice_sliding_dovetail_joint_with_locking_keys", arrangement)
    assert len(keys) > 0, "keys must not be empty"

    joint = cut_practice_sliding_dovetail_joint_on_orthogonal_boards(
        arrangement,
        dovetail_depth=dovetail_depth,
        dovetail_small_width=dovetail_small_width,
        dovetail_angle=dovetail_angle,
        lateral_offset=lateral_offset,
        dovetail_length=dovetail_length,
        shorten_dovetail_by=shorten_dovetail_by,
        extend_front_dovetail_housing_by=extend_front_dovetail_housing_by,
    )

    butt_timber = arrangement.butt_timber
    receiving_timber = arrangement.receiving_timber
    assert arrangement.front_face_on_butt_timber is not None
    depth_dir = butt_timber.get_face_direction_global(arrangement.butt_timber_face)
    slide_dir = butt_timber.get_face_direction_global(arrangement.front_face_on_butt_timber)
    top_dir = butt_timber.get_face_direction_global(arrangement.top_face_on_butt_timber)

    entry_face = receiving_timber.get_closest_oriented_face_from_global_direction(-depth_dir)
    receiving_thickness = receiving_timber.get_size_in_face_normal_axis(entry_face)

    # Where the shoulder, the butt timber's front face and its top face are, each along its own axis.
    shoulder_depth = safe_dot_product(locate_face(receiving_timber, entry_face).point, depth_dir)
    front_face_slide = safe_dot_product(locate_face(butt_timber, arrangement.front_face_on_butt_timber).point, slide_dir)
    top_face_height = safe_dot_product(locate_face(butt_timber, arrangement.top_face_on_butt_timber).point, top_dir)

    # x along the slide, y into the receiving timber, z up along the key.
    key_orientation = Orientation.from_z_and_y(top_dir, depth_dir)

    butt_key_cuts: List[CutCSG] = []
    receiving_key_cuts: List[CutCSG] = []
    accessories: dict[str, Accessory] = {}
    for index, key in enumerate(keys):
        assert safe_compare(key.key_width, 0, Comparison.GT), "key_width must be positive"
        assert safe_compare(key.key_length, 0, Comparison.GT), "key_length must be positive"
        assert safe_compare(key.key_depth, 0, Comparison.GT), "key_depth must be positive"
        assert safe_compare(receiving_thickness - key.key_depth, 0, Comparison.GE), (
            "key_depth must not exceed the receiving timber's thickness"
        )
        top_extra = key.key_length if key.top_extra_housing_space is None else key.top_extra_housing_space
        bottom_extra = scalar(0) if key.bottom_extra_housing_space is None else key.bottom_extra_housing_space
        assert safe_compare(top_extra, 0, Comparison.GE), "top_extra_housing_space must not be negative"
        assert safe_compare(bottom_extra, 0, Comparison.GE), "bottom_extra_housing_space must not be negative"
        if safe_compare(top_extra - key.key_length, 0, Comparison.LT):
            warn_user(
                f"top_extra_housing_space ({top_extra}) is less than key_length ({key.key_length}): "
                "the key cannot go into its housing above the dovetail"
            )

        key_tip_global = (
            depth_dir * (shoulder_depth + key.key_depth / scalar(2))
            + slide_dir * (front_face_slide - key.key_offset_from_front_face_on_butt_timber)
            + top_dir * (top_face_height + key.key_start_position_past_top_face_on_butt_timber)
        )
        key_transform = Transform(position=key_tip_global, orientation=key_orientation)

        housing_transform = Transform(position=key_tip_global + slide_dir * key.housing_draw_offset,
                                      orientation=key_orientation)

        def key_prism(start: Numeric, end: Numeric, label: CutCSGLabel = CutCSGLabel.NoLabel(),
                      transform: Transform = key_transform) -> RectangularPrism:
            return RectangularPrism(
                size=create_v2(key.key_width, key.key_depth),
                transform=transform,
                start_distance=start,
                end_distance=end,
                label=label,
            )

        butt_key_cuts.append(with_print_clearance(adopt_csg(
            None, butt_timber.transform, key_prism(-key.key_length, scalar(0), CutCSGLabel("key_slot")))))
        receiving_key_cuts.append(with_print_clearance(adopt_csg(
            None, receiving_timber.transform,
            key_prism(-key.key_length - bottom_extra, top_extra, CutCSGLabel("key_housing"), housing_transform))))

        # TODO two stage assembly: the key first drops into the housing above the dovetail, along depth_dir.
        accessories[f"key{index}"] = CSGAccessory(
            transform=key_transform,
            positive_csg=replace(key_prism(-key.key_length, scalar(0)), transform=Transform.identity()),
            assembly_freedom=AssemblyFreedom.translation(top_dir, freed_after=key.key_length),
            assembly_ordering=Ordering(0, -1),
        )

    return with_print_clearance_on_contacts(Joint(
        cuttings={
            butt_timber.ticket.path: _with_more_cut(joint.cuttings[butt_timber.ticket.path], butt_key_cuts),
            receiving_timber.ticket.path: _with_more_cut(joint.cuttings[receiving_timber.ticket.path], receiving_key_cuts),
        },
        ticket=JointTicket(joint_type="sliding_dovetail_with_locking_keys"),
        jointAccessories=accessories,
    ))
