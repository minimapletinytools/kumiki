"""
Kumiki - Decorative joint construction functions
"""

import warnings
from typing_extensions import deprecated
from typing import Dict, List, Optional, Tuple, Union

from kumiki.timber import BlockLike, TimberEdge, TimberEnd, TimberFace, TimberLongFace, TimberShortEdge, Cutting, Joint, JointTicket
from kumiki.rule import Numeric, Comparison, safe_compare, safe_zero_test, scalar, create_v2, Transform, Orientation, Abs, Matrix, degrees, safe_normalize_vector, safe_dot_product, cos, sin, V2
from kumiki.csg.cutcsg import ConvexPolygonExtrusion, RectangularPrism, Cylinder, Difference, SolidUnion, adopt_csg, CutCSGLabel, HalfSpace
from kumiki.csg.pathcsg import PathSegment, StraightSegment, Path, PathExtrusion
from kumiki.measuring import get_center_point_on_face_global


_EDGE_ADJACENT_FACES: Dict[TimberEdge, Tuple[TimberFace, TimberFace]] = {
    TimberEdge.RIGHT_FRONT: (TimberFace.RIGHT, TimberFace.FRONT),
    TimberEdge.FRONT_LEFT:  (TimberFace.FRONT, TimberFace.LEFT),
    TimberEdge.LEFT_BACK:   (TimberFace.LEFT,  TimberFace.BACK),
    TimberEdge.BACK_RIGHT:  (TimberFace.BACK,  TimberFace.RIGHT),

    TimberEdge.BOTTOM_RIGHT: (TimberFace.BOTTOM, TimberFace.RIGHT),
    TimberEdge.BOTTOM_FRONT: (TimberFace.BOTTOM, TimberFace.FRONT),
    TimberEdge.BOTTOM_LEFT:  (TimberFace.BOTTOM, TimberFace.LEFT),
    TimberEdge.BOTTOM_BACK:  (TimberFace.BOTTOM, TimberFace.BACK),

    TimberEdge.TOP_RIGHT: (TimberFace.TOP, TimberFace.RIGHT),
    TimberEdge.TOP_FRONT: (TimberFace.TOP, TimberFace.FRONT),
    TimberEdge.TOP_LEFT:  (TimberFace.TOP, TimberFace.LEFT),
    TimberEdge.TOP_BACK:  (TimberFace.TOP, TimberFace.BACK),
}


def _available_extent_in_face_normal_axis(timber: BlockLike, face: TimberFace) -> Numeric:
    """Distance from the timber's centerline out to `face` -- or, for
    TOP/BOTTOM, the timber's declared length. This doubles as the maximum
    radius that can be carved from that face before passing the centerline
    (or the opposite declared end).
    """
    if face in (TimberFace.TOP, TimberFace.BOTTOM):
        return timber.length
    return timber.get_size_in_face_normal_axis(face) / scalar(2)


def _rough_excess_in_face_normal_axis(timber: BlockLike, face: TimberFace) -> Numeric:
    """Extra distance the rough-stock boundary extends beyond the
    perfect timber's boundary in the direction of `face`.

    Always 0 for TOP/BOTTOM: edges on the timber's ends are pinned to the
    declared length rather than any not-yet-known maybe_end_cut extension
    (see cut_practice_roundover_decoration).
    """
    if face in (TimberFace.TOP, TimberFace.BOTTOM):
        return scalar(0)
    return timber.get_half_rough_size_in_face_normal_axis(face) - _available_extent_in_face_normal_axis(timber, face)


def _roundover_cut_for_edge(timber: BlockLike, edge: TimberEdge, radius: Numeric) -> Difference:
    """Build the negative CSG (in GLOBAL coordinates) that rounds over one
    edge of `timber` with the given radius.

    Starts from the edge's perfect (finished-dimension) corner, builds a
    cylinder of `radius` tangent to both adjacent faces running the length of
    the edge, and a square prism spanning from that cylinder out to the
    rough-stock corner -- so any imperfect excess material beyond
    the perfect corner is also removed -- then subtracts the cylinder from
    the prism to leave a quarter-round fillet-shaped negative volume.
    """
    face_a, face_b = _EDGE_ADJACENT_FACES[edge]
    start_corner, direction_face = edge.canonical_line_from_corner()

    for face in (face_a, face_b):
        available = _available_extent_in_face_normal_axis(timber, face)
        assert safe_compare(available - radius, 0, Comparison.GE), (
            f"radius {radius} is too large for edge {edge.name} "
            f"(only {available} of material available toward {face.name})"
        )

    dir_a = timber.get_face_direction_global(face_a)
    dir_b = timber.get_face_direction_global(face_b)
    edge_dir = timber.get_face_direction_global(direction_face)

    perfect_corner_start = timber.get_corner_position_global(start_corner)

    start_distance = None
    end_distance = None

    cylinder = Cylinder(
        axis_direction=edge_dir,
        radius=radius,
        position=perfect_corner_start - dir_a * radius - dir_b * radius,
        start_distance=start_distance,
        end_distance=end_distance,
        label=CutCSGLabel("roundover_fillet"),
    )

    excess_a = _rough_excess_in_face_normal_axis(timber, face_a)
    excess_b = _rough_excess_in_face_normal_axis(timber, face_b)

    profile_orientation = Orientation(Matrix([
        [dir_a[0], dir_b[0], edge_dir[0]],
        [dir_a[1], dir_b[1], edge_dir[1]],
        [dir_a[2], dir_b[2], edge_dir[2]],
    ]))
    prism = RectangularPrism(
        size=Matrix([excess_a + radius, excess_b + radius]),
        transform=Transform(
            position=(
                perfect_corner_start
                + dir_a * ((excess_a - radius) / scalar(2))
                + dir_b * ((excess_b - radius) / scalar(2))
            ),
            orientation=profile_orientation,
        ),
        start_distance=start_distance,
        end_distance=end_distance,
        label=CutCSGLabel("roundover_corner_waste"),
    )

    return Difference(base=prism, subtract=[cylinder], label=CutCSGLabel(f"roundover_{edge.name.lower()}"))


def cut_practice_roundover_decoration(timber: BlockLike, edges: List[TimberEdge], radius: Numeric) -> Joint:
    """
    Cuts a roundover of radius `radius` along edges of timber.
    Short edges (edges on the timber ends) are at the declared length of the timber rather than the maybe_end_cut length (which is not known here).
    Note, this does not check if round radii overlap.

    Args:
        timber: The timber to cut.
        edges: The edges to round.
        radius: The radius of the rounding.

    Returns:
        Joint with the cut timber.
    """
    assert edges, "cut_practice_roundover_decoration needs at least one edge to round over"

    edge_cuts_global = [_roundover_cut_for_edge(timber, edge, radius) for edge in edges]

    negative_csg = adopt_csg(
        None,
        timber.transform,
        SolidUnion(children=edge_cuts_global, label=CutCSGLabel("roundover_decoration")),
    )

    cutting = Cutting(
        timber=timber,
        negative_csg=negative_csg,
        label=CutCSGLabel("roundover_decoration"),
    )
    return Joint(
        cuttings={timber.ticket.path: cutting},
        ticket=JointTicket(joint_type="roundover_decoration"),
    )


def cut_practice_rounded_end_decoration(
    timber: BlockLike,
    rounded_face: TimberFace,
    rounded_end: TimberFace,
    radius: Numeric,
    distance_from_end: Numeric,
    lateral_offset: Numeric = 0,
) -> Joint:
    """
    Rounds off `rounded_end` of `timber` with a single large-radius arc spanning
    the full width perpendicular to both `rounded_face` and `rounded_end` -- a
    gentle bowed/bullnose end profile, visible as a curved outline when looking
    straight at `rounded_face` (the arc's plane is perpendicular to
    `rounded_face`'s normal, i.e. that normal is the cylinder's own axis).

    [![Rounded end](../../../assets/joint-drawings/rounded-end.svg)](../../../assets/joint-drawings/rounded-end.svg)

    Args:
        timber: The timber to cut.
        rounded_face: The face that shows the curved outline.
        rounded_end: The end to round.
        radius: The radius of the arc. It must reach across the whole width of the end.
        distance_from_end: The distance from the end in to the arc's center. Below `radius`, the middle of
            the end stays flat and only the corners are rounded.
        lateral_offset: The offset of the arc's center from the timber's centerline, across the end, + is
            toward rounded_end.rotate_about(rounded_face).

    Returns:
        Joint with the cut timber.
    """
    if safe_compare(distance_from_end, radius, Comparison.LT):
        warnings.warn(
            f"cut_practice_rounded_end_decoration: distance_from_end ({distance_from_end}) is less than "
            f"radius ({radius}) on {timber.ticket.path}'s {rounded_end.name} -- the lateral center will "
            f"stay flat/unrounded and only the corners will be filleted, rather than a single continuous "
            f"arc across the whole width.",
            stacklevel=2,
        )

    span_face = rounded_end.rotate_about(rounded_face)

    axis_dir = timber.get_face_direction_global(rounded_face)
    end_dir = timber.get_face_direction_global(rounded_end)
    span_dir = timber.get_face_direction_global(span_face)

    half_span_reach = _available_extent_in_face_normal_axis(timber, span_face)
    assert safe_compare(radius - (half_span_reach + Abs(lateral_offset)), 0, Comparison.GE), (
        f"radius {radius} is too small to span {rounded_end.name}'s full width from a lateral offset of "
        f"{lateral_offset} (needs at least {half_span_reach + Abs(lateral_offset)})"
    )

    end_reference = get_center_point_on_face_global(rounded_end, timber) + span_dir * lateral_offset
    cylinder_center = end_reference - end_dir * distance_from_end

    cylinder = Cylinder(
        axis_direction=axis_dir,
        radius=radius,
        position=cylinder_center,
        start_distance=-timber.get_half_rough_size_in_face_normal_axis(rounded_face.get_opposite_face()),
        end_distance=timber.get_half_rough_size_in_face_normal_axis(rounded_face),
        label=CutCSGLabel("rounded_end_arc"),
    )

    prism_orientation = Orientation(Matrix([
        [span_dir[0], axis_dir[0], end_dir[0]],
        [span_dir[1], axis_dir[1], end_dir[1]],
        [span_dir[2], axis_dir[2], end_dir[2]],
    ]))
    prism_span_size = scalar(2) * (half_span_reach + Abs(lateral_offset) + radius)
    prism_axis_size = (
        timber.get_half_rough_size_in_face_normal_axis(rounded_face)
        + timber.get_half_rough_size_in_face_normal_axis(rounded_face.get_opposite_face())
    )
    prism = RectangularPrism(
        size=Matrix([prism_span_size, prism_axis_size]),
        transform=Transform(position=end_reference, orientation=prism_orientation),
        start_distance=-distance_from_end,
        end_distance=radius,
        label=CutCSGLabel("rounded_end_waste"),
    )

    negative_csg = adopt_csg(
        None,
        timber.transform,
        Difference(base=prism, subtract=[cylinder], label=CutCSGLabel("rounded_end_decoration")),
    )
    cutting = Cutting(
        timber=timber,
        negative_csg=negative_csg,
        label=CutCSGLabel("rounded_end_decoration"),
    )
    return Joint(
        cuttings={timber.ticket.path: cutting},
        ticket=JointTicket(joint_type="rounded_end_decoration"),
    )


def cut_practice_rafter_tail_scallop_corner_end_decoration(
    timber: BlockLike,
    short_edge: Union[TimberShortEdge],
    scallop_height: Numeric,
    scallop_length: Numeric,
) -> Joint:
    """
    _______________
                   |
    ______________◜  ←scallop_height
                ↑
                scallop_length

    Cuts out a "scallop" shape from scallop_height measured up from cut_side on the end_side
    to scallop_length measured inwards from the end on the cut_side.
    The scallop is the circle touching the 2 points above such that the circle is perpendicular to the
    end_side face. There is a slight kink where the curve meets the cut_side.

    [![Rafter tail scallop](../../../assets/joint-drawings/rafter-scallop.svg)](../../../assets/joint-drawings/rafter-scallop.svg)

    Args:
        timber: Timber to cut decoration on
        short_edge: The short edge defining the end face (the end side) and cut face (the cut side)
        scallop_height: The height the scallop meets the end side of the timber, measured up from the cut side.
        scallop_length: The length the scallop meets the cut side of the timber, measured in from the end side.

    Returns:
        Joint with the cut timber.
    """
    assert safe_compare(scallop_length, 0, Comparison.GT), "scallop_length must be positive"
    assert safe_compare(scallop_height, 0, Comparison.GT), "scallop_height must be positive"

    end_side = short_edge.end
    cut_side = short_edge.long_face

    end_face = end_side.to.face()
    cut_face = cut_side.to.face()

    end_direction = timber.get_face_direction_global(end_face)
    cut_direction = timber.get_face_direction_global(cut_face)
    origin = (
        get_center_point_on_face_global(end_face, timber)
        + cut_direction * (timber.get_size_in_face_normal_axis(cut_face) / scalar(2))
    )

    radius = (scallop_length * scallop_length + scallop_height * scallop_height) / (scalar(2) * scallop_height)
    center = origin - cut_direction * (scallop_height - radius)

    perp_face = cut_face.rotate_about(end_face)
    perp_face_opposite = perp_face.get_opposite_face()
    cylinder = Cylinder(
        axis_direction=timber.get_face_direction_global(perp_face),
        radius=radius,
        position=center,
        start_distance=-timber.get_half_rough_size_in_face_normal_axis(perp_face_opposite),
        end_distance=timber.get_half_rough_size_in_face_normal_axis(perp_face),
        label=CutCSGLabel("scallop_arc"),
    )

    negative_csg = adopt_csg(None, timber.transform, cylinder)
    cutting = Cutting(
        timber=timber,
        negative_csg=negative_csg,
        label=CutCSGLabel("rafter_tail_scallop_decoration"),
    )
    return Joint(
        cuttings={timber.ticket.path: cutting},
        ticket=JointTicket(joint_type="rafter_tail_scallop_decoration"),
    )


def _line_if_nondegenerate(a: Matrix, b: Matrix) -> Optional[StraightSegment]:
    if safe_zero_test(a[0] - b[0]) and safe_zero_test(a[1] - b[1]):
        return None
    return StraightSegment(a, b)


def cut_practice_path_extrusion_corner_end_decoration(
    timber: BlockLike,
    cut_corner: TimberShortEdge,
    cut_path: List[PathSegment],
) -> Joint:
    """
    Cut the corner between a timber's end and a long face to the outline of a path.

    Path coordinates are measured from cut_corner:

    +y
    |
    |________
    |________|__ +x
    ^
    cut_corner

    Args:
        timber: The timber to cut.
        cut_corner: The edge where the timber's end meets a long face. It is the path's origin.
        cut_path: The connected segments of the cut's outline, starting on the end and finishing on the long
            face. +x runs in from the end along the timber, and +y runs in from the long face.

    Returns:
        Joint with the cut timber.
    """
    assert len(cut_path) > 0, "cut_path must have at least one segment"

    end_side = cut_corner.end
    cut_side = cut_corner.long_face
    end_face = end_side.to.face()
    cut_face = cut_side.to.face()

    end_direction = timber.get_face_direction_global(end_face)
    cut_direction = timber.get_face_direction_global(cut_face)
    origin = (
        get_center_point_on_face_global(end_face, timber)
        + cut_direction * (timber.get_size_in_face_normal_axis(cut_face) / scalar(2))
    )
    local_x_dir = -end_direction
    local_y_dir = -cut_direction

    perp_face = cut_face.rotate_about(end_face)
    perp_face_opposite = perp_face.get_opposite_face()
    extrusion_dir = timber.get_face_direction_global(perp_face)

    orientation = Orientation(Matrix([
        [local_x_dir[0], local_y_dir[0], extrusion_dir[0]],
        [local_x_dir[1], local_y_dir[1], extrusion_dir[1]],
        [local_x_dir[2], local_y_dir[2], extrusion_dir[2]],
    ]))

    path_start = cut_path[0].start
    path_end = cut_path[-1].end
    y_rough = -_rough_excess_in_face_normal_axis(timber, cut_face)

    loop_start = create_v2(scalar(0), path_start[1])
    rough_near_end = create_v2(scalar(0), y_rough)
    rough_near_path_end = create_v2(path_end[0], y_rough)

    segments: List[PathSegment] = []
    start_connector = _line_if_nondegenerate(loop_start, path_start)
    if start_connector is not None:
        segments.append(start_connector)
    segments.extend(cut_path)
    for a, b in ((path_end, rough_near_path_end), (rough_near_path_end, rough_near_end), (rough_near_end, loop_start)):
        closing_segment = _line_if_nondegenerate(a, b)
        if closing_segment is not None:
            segments.append(closing_segment)

    loop = Path(segments)
    if safe_compare(loop.signed_area(), 0, Comparison.LT):
        loop = loop.reversed()
    assert loop.is_valid(), (
        f"cut_practice_path_extrusion_corner_end_decoration: constructed cut path for "
        f"{cut_corner.name} is not a valid simple loop -- check cut_path connectivity"
    )

    extrusion = PathExtrusion(
        path=loop,
        transform=Transform(position=origin, orientation=orientation),
        start_distance=-timber.get_half_rough_size_in_face_normal_axis(perp_face_opposite),
        end_distance=timber.get_half_rough_size_in_face_normal_axis(perp_face),
        label=CutCSGLabel("path_extrusion_decoration"),
    )

    negative_csg = adopt_csg(None, timber.transform, extrusion)
    cutting = Cutting(
        timber=timber,
        negative_csg=negative_csg,
        label=CutCSGLabel("path_extrusion_corner_end_decoration"),
    )
    return Joint(
        cuttings={timber.ticket.path: cutting},
        ticket=JointTicket(joint_type="path_extrusion_corner_end_decoration"),
    )


def cut_practice_straight_angled_end_cut_decoration(
    timber: BlockLike,
    front_face: TimberFace,
    position_from_end: Numeric,
    angle: Numeric = degrees(0),
    angle_towards_face: Optional[TimberFace] = None,
    timber_end: Union[TimberEnd, TimberFace] = TimberEnd.TOP,
) -> Joint:
    """
    Cuts a straight angled cut on `timber_end` of `timber`.

    Looking straight at `front_face` (the face from which the angled cut outline
    is visible), the cut is angled by `angle` (0 is perpendicular to the length axis)
    and passes through `timber`'s centerline at distance `position_from_end` from `timber_end`.

    ____________
    front_face  \\      <-timber_end
    _____________\\

    Args:
        timber: the timber to have the decoration cut on it
        front_face: the face that the angle cut is visible from
        position_from_end: distance from timber_end along the timber's centerline where the angle cut plane lies
        angle: angle to make the cut, 0 is perpendicular, angle is in the front_face axis
        angle_towards_face: optional face towards which positive angle tilts. Must be next to front_face. If
            None, timber_end.rotate_about(front_face).
        timber_end: the end of the timber the decoration is cut on (defaults to TimberEnd.TOP)

    Returns:
        Joint with the cut timber.
    """
    timber_end_face = timber_end.to.face()
    assert timber_end_face in (TimberFace.TOP, TimberFace.BOTTOM), (
        f"timber_end must be TOP or BOTTOM, got {timber_end}"
    )

    front_face_val = front_face.to.face()
    assert front_face_val in (TimberFace.RIGHT, TimberFace.FRONT, TimberFace.LEFT, TimberFace.BACK), (
        f"front_face must be a long face (RIGHT, FRONT, LEFT, BACK), got {front_face}"
    )

    span_face = timber_end_face.rotate_about(front_face_val)
    if angle_towards_face is None:
        towards_face = span_face
    else:
        towards_face = angle_towards_face.to.face()
        assert towards_face in (span_face, span_face.get_opposite_face()), (
            f"angle_towards_face must be one of the faces perpendicular to front_face and length axis "
            f"({span_face.name} or {span_face.get_opposite_face().name}), got {towards_face.name}"
        )

    assert safe_compare(Abs(angle), degrees(90), Comparison.LT), (
        f"angle ({angle}) must be strictly between -90 and +90 degrees"
    )
    assert safe_compare(position_from_end, 0, Comparison.GE), (
        f"position_from_end ({position_from_end}) must be non-negative"
    )
    assert safe_compare(position_from_end, timber.length, Comparison.LE), (
        f"position_from_end ({position_from_end}) cannot exceed timber length ({timber.length})"
    )

    end_dir = timber.get_face_direction_global(timber_end_face)
    towards_dir = timber.get_face_direction_global(towards_face)
    end_center_global = get_center_point_on_face_global(timber_end_face, timber)
    pivot_global = end_center_global - end_dir * position_from_end

    cut_normal_global = safe_normalize_vector(cos(angle) * end_dir + sin(angle) * towards_dir)
    offset_global = safe_dot_product(pivot_global, cut_normal_global)

    half_space_global = HalfSpace(
        normal=cut_normal_global,
        offset=offset_global,
        label=CutCSGLabel("straight_angled_end_cut"),
    )

    negative_csg = adopt_csg(None, timber.transform, half_space_global)
    cutting = Cutting(
        timber=timber,
        negative_csg=negative_csg,
        label=CutCSGLabel("straight_angled_end_cut_decoration"),
    )
    return Joint(
        cuttings={timber.ticket.path: cutting},
        ticket=JointTicket(joint_type="straight_angled_end_cut_decoration"),
    )


def cut_practice_circular_arc_side_cut_decoration(
    timber: BlockLike,
    cut_face: TimberLongFace,
    position_from_bottom: Numeric,
    arc_length: Numeric,
    arc_height: Numeric,
) -> Joint:
    """
    Cut a circular arc into `cut_face`, running through the timber perpendicular to `cut_face` and its length.

    The circle passes through three points: the two points on `cut_face` `arc_length` apart,
    centered at `position_from_bottom`, and the point `arc_height` into the timber between them.

    ______________________________
             .----------.     ↕arc_height
    ________/            \\________  
            |←arc_length→|.     ^cut_face

    Args:
        timber: The timber to cut.
        cut_face: The long face that the arc is cut into.
        position_from_bottom: The distance from the timber's bottom end to the middle of the arc.
        arc_length: The straight distance between the arc's two ends, on cut_face.
        arc_height: The depth of the arc at its middle.

    Returns:
        Joint with the cut timber.
    """
    assert safe_compare(arc_length, 0, Comparison.GT), "arc_length must be positive"
    assert safe_compare(arc_height, 0, Comparison.GT), "arc_height must be positive"

    cut_face_val = cut_face.to.face()
    depth = timber.get_size_in_face_normal_axis(cut_face_val)
    assert safe_compare(arc_height, depth, Comparison.LT), (
        f"arc_height ({arc_height}) must be less than the timber's depth from {cut_face_val.name} ({depth})"
    )
    half_length = arc_length / scalar(2)
    assert safe_compare(position_from_bottom - half_length, 0, Comparison.GE), (
        f"the arc must start on the timber: position_from_bottom ({position_from_bottom}) < arc_length/2 ({half_length})"
    )
    assert safe_compare(position_from_bottom + half_length, timber.length, Comparison.LE), (
        f"the arc must end on the timber: position_from_bottom + arc_length/2 exceeds length ({timber.length})"
    )

    length_direction = timber.get_face_direction_global(TimberFace.TOP)
    cut_direction = timber.get_face_direction_global(cut_face_val)
    arc_middle = (
        get_center_point_on_face_global(TimberFace.BOTTOM, timber)
        + length_direction * position_from_bottom
        + cut_direction * (depth / scalar(2))
    )

    radius = (half_length * half_length + arc_height * arc_height) / (scalar(2) * arc_height)
    center = arc_middle + cut_direction * (radius - arc_height)

    axis_face = cut_face_val.rotate_about(TimberFace.TOP)
    cylinder = Cylinder(
        axis_direction=timber.get_face_direction_global(axis_face),
        radius=radius,
        position=center,
        start_distance=-timber.get_half_rough_size_in_face_normal_axis(axis_face.get_opposite_face()),
        end_distance=timber.get_half_rough_size_in_face_normal_axis(axis_face),
        label=CutCSGLabel("circular_arc_cutout"),
    )

    negative_csg = adopt_csg(None, timber.transform, cylinder)
    cutting = Cutting(
        timber=timber,
        negative_csg=negative_csg,
        label=CutCSGLabel("circular_arc_cutout_decoration"),
    )
    return Joint(
        cuttings={timber.ticket.path: cutting},
        ticket=JointTicket(joint_type="circular_arc_cutout_decoration"),
    )


def _face_profile_axes(face: TimberFace) -> Tuple[TimberFace, TimberFace]:
    """Return the faces whose directions are the profile's +x and +y on `face`.

    The timber's own axes: +x toward TOP on a long face and toward RIGHT on an end face; +y toward RIGHT on FRONT and
    BACK, and toward FRONT on every other face.
    """
    x_face = TimberFace.RIGHT if face in (TimberFace.TOP, TimberFace.BOTTOM) else TimberFace.TOP
    y_face = TimberFace.RIGHT if face in (TimberFace.FRONT, TimberFace.BACK) else TimberFace.FRONT
    return x_face, y_face


def cut_practice_convex_polygon_center_extrusion_decoration(
    timber: BlockLike,
    cut_face: TimberFace,
    points: List[V2],
    depth: Optional[Numeric] = None,
) -> Joint:
    """
    Cut a convex polygon, drawn on `cut_face`, straight into the timber from that face.

    The polygon's origin is the center of the timber, seen on `cut_face`: the middle of that face, halfway along
    the timber and halfway across the face, on the face's (finished) surface. On an end face it is the end's middle,
    on the centerline. Other joints that measure from a corner do not do this.

    Profile axes follow the timber's own axes, whichever of two opposite faces is cut:

    - on RIGHT and LEFT, +x runs along the timber toward its TOP end and +y toward the FRONT face;
    - on FRONT and BACK, +x runs toward the TOP end and +y toward the RIGHT face;
    - on an end face (TOP, BOTTOM), +x runs toward the RIGHT face and +y toward the FRONT face.

    So seen from outside the timber, +y is counterclockwise from +x on LEFT, FRONT and TOP, and clockwise on
    RIGHT, BACK and BOTTOM.

    The polygon may run past the timber's edges: only wood inside it is cut, so a polygon that crosses an edge
    trims the timber's outline (a chamfer, a notch, a shaped end). The cut also takes any rough stock outside
    `cut_face`.

      +y
      |    ______
      |   /      \\
      +--/--------\\-- +x     origin at the face's middle
        /__________\\

    Args:
        timber: The timber to cut.
        cut_face: The face the polygon is drawn on and the cut goes in from.
        points: The polygon's corners, in order, as (x, y) on `cut_face` from the origin above. At least 3, and the
            polygon must be convex. Either winding is fine. A straight edge from the last point back to the first
            closes it, so the first point need not be repeated.
        depth: How far the cut goes into the timber from `cut_face`. None (the default) cuts through to the
            opposite face, taking any rough stock beyond it as well.

    Returns:
        Joint with the cut timber.

    Raises:
        ValueError: if there are fewer than 3 points, the polygon is not convex or has no area, or `depth` is not
            positive.
    """
    face = cut_face.to.face()
    x_face, y_face = _face_profile_axes(face)
    # The extrusion's own +y is a quarter turn from +x about the face's normal: flip y where that is not y_face.
    y_sign = 1 if x_face.rotate_about(face) == y_face else -1
    profile = [create_v2(p[0], y_sign * p[1]) for p in points]
    if len(profile) < 3:
        raise ValueError(f"cut_practice_convex_polygon_center_extrusion_decoration needs at least 3 points, got {len(profile)}")
    if depth is not None and not safe_compare(depth, 0, Comparison.GT):
        raise ValueError(f"cut_practice_convex_polygon_center_extrusion_decoration: depth must be positive, got {depth}")

    count = len(profile)
    turns = []
    for i in range(count):
        a, b, c = profile[i], profile[(i + 1) % count], profile[(i + 2) % count]
        turns.append((b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0]))
    bends = [turn for turn in turns if not safe_zero_test(turn)]
    if not bends or not (all(safe_compare(t, 0, Comparison.GT) for t in bends)
                         or all(safe_compare(t, 0, Comparison.LT) for t in bends)):
        raise ValueError(
            f"cut_practice_convex_polygon_center_extrusion_decoration: the polygon on {timber.ticket.path}'s {face.name} is "
            f"not convex (or has no area). Split a concave outline into convex pieces, one joint each."
        )
    area = sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(profile, profile[1:] + profile[:1]))
    if safe_compare(area, 0, Comparison.LT):
        profile = profile[::-1]

    x_dir = timber.get_face_direction_global(x_face)
    y_dir = timber.get_face_direction_global(x_face.rotate_about(face))
    out_dir = timber.get_face_direction_global(face)
    orientation = Orientation(Matrix([
        [x_dir[0], y_dir[0], out_dir[0]],
        [x_dir[1], y_dir[1], out_dir[1]],
        [x_dir[2], y_dir[2], out_dir[2]],
    ]))

    # The cut starts a timber's depth outside the face, clear of any rough stock there.
    through = timber.get_size_in_face_normal_axis(face) + _rough_excess_in_face_normal_axis(timber, face.get_opposite_face())
    extrusion = ConvexPolygonExtrusion(
        points=profile,
        transform=Transform(position=get_center_point_on_face_global(face, timber), orientation=orientation),
        start_distance=-(through if depth is None else depth),
        end_distance=_rough_excess_in_face_normal_axis(timber, face) + timber.get_size_in_face_normal_axis(face),
        label=CutCSGLabel("convex_polygon_extrusion"),
    )

    cutting = Cutting(
        timber=timber,
        negative_csg=adopt_csg(None, timber.transform, extrusion),
        label=CutCSGLabel("convex_polygon_extrusion_decoration"),
    )
    return Joint(
        cuttings={timber.ticket.path: cutting},
        ticket=JointTicket(joint_type="convex_polygon_extrusion_decoration"),
    )


@deprecated("Use cut_practice_circular_arc_side_cut_decoration instead")
def cut_practice_circular_arc_cutout_decoration(*args, **kwargs) -> Joint:
    """Forward to cut_practice_circular_arc_side_cut_decoration."""
    return cut_practice_circular_arc_side_cut_decoration(*args, **kwargs)


@deprecated("Use cut_practice_convex_polygon_center_extrusion_decoration instead")
def cut_practice_convex_polygon_extrusion_decoration(*args, **kwargs) -> Joint:
    """Forward to cut_practice_convex_polygon_center_extrusion_decoration."""
    return cut_practice_convex_polygon_center_extrusion_decoration(*args, **kwargs)
