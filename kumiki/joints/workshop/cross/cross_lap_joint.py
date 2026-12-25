"""
Kumiki - Cross lap joint construction functions: the plain cross lap, the cross lap with narrowed
mouths, the cog, the cross lap housing and the cross lap with an X-shaped notch.
"""

from dataclasses import dataclass, replace
from enum import Enum
from typing import Optional, Union

from kumiki.timber import *
from kumiki.construction import *
from kumiki.rule import *
from kumiki.measuring import get_center_point_on_face_global
from kumiki.csg.cutcsg import (
    HALF_SPACE_PLANE, ConvexPolygonExtrusion, FeatureCategory, FeatureGroup, FeatureOverride, FeatureProperties,
    FeaturePurpose, PrismFace, Profile, adopt_csg, measured_against, prism_face_key, with_purpose,
)
from ..shavings import *
from kumiki.csg.print_clearance import with_print_clearance, with_print_clearance_on_contacts
from kumiki.timber_shavings import (
    are_timbers_plane_aligned,
    get_perfect_support_distance_from_centerline,
    get_rough_support_distance_from_centerline,
)
from ..shavings.relief import (
    CrossJointScribeReliefConfig,
    chop_scribe_relief_and_apply,
    warn_if_arrangement_timbers_imperfect,
)


#: The faces of what a lap removes -- the crossing timber's sides and the lap's depth plane. They
#: meet the lapped timber's bodies along the lap's outline; see FeatureGroup.CROSSING.
_CROSSING_FACE = FeatureProperties(group=FeatureGroup.CROSSING)
#: Opposite sides, each measured against the other: the lap's width either way.
_OPPOSITE = {PrismFace.RIGHT: PrismFace.LEFT, PrismFace.LEFT: PrismFace.RIGHT,
             PrismFace.FRONT: PrismFace.BACK, PrismFace.BACK: PrismFace.FRONT}
_CROSSING_SIDES = [
    FeatureOverride(prism_face_key(face), f"crossing_{face.name.lower()}",
                    measured_against(_CROSSING_FACE, f"crossing_{_OPPOSITE[face].name.lower()}"))
    for face in (PrismFace.RIGHT, PrismFace.FRONT, PrismFace.LEFT, PrismFace.BACK)
]
_LAP_DEPTH = [FeatureOverride(HALF_SPACE_PLANE, "lap_depth", _CROSSING_FACE)]


def _get_face_center_position(timber: PerfectTimberWithin, face: SomeTimberFace) -> V3:
    return get_center_point_on_face_global(face, timber)


def _middle(timber: PerfectTimberWithin) -> V3:
    return timber.get_bottom_position_global() + timber.get_length_direction_global() * (timber.length / scalar(2))


class CrossLapDiagonalMarking(Enum):
    """Which side faces meet at the corners a cross lap's diagonals run to, as timber1's x timber2's:
    those of the perfect timber within, or of the rough timber."""
    PERFECT_X_PERFECT = "perfect_x_perfect"
    ROUGH_X_ROUGH = "rough_x_rough"
    PERFECT_X_ROUGH = "perfect_x_rough"
    ROUGH_X_PERFECT = "rough_x_perfect"


@dataclass(frozen=True)
class CrossLapJointDiagonalReliefConfig:
    """
    Configuration for cross lap relief along diagonals.

    Seen along the lap direction, a diagonal plane runs from each corner of the rectangle where the
    two mouths cross to the corner where the timbers' side faces meet. Between the diagonals, each
    timber keeps the wood on its own length's side of the rectangle and loses the rest.
    """
    mark_diagonals_to: CrossLapDiagonalMarking = CrossLapDiagonalMarking.ROUGH_X_ROUGH


@dataclass(frozen=True)
class _LapLayout:
    """Where a cross lap is cut. `timberA_normal_global` is timberA's cut face normal, toward timberB;
    the cutting plane's normal points the same way."""
    timberA: TimberLike
    timberB: TimberLike
    timberA_cut_face: SomeTimberFace
    timberB_cut_face: SomeTimberFace
    timberA_normal_global: Direction3D
    faceA_position_global: V3
    faceB_position_global: V3
    cutting_plane_position_global: V3
    cutting_plane_normal_global: Direction3D


def _locate_lap(arrangement: CrossJointTimberArrangement, cut_ratio: Numeric) -> _LapLayout:
    """Return where the lap is cut, picking timber1's cut face when the arrangement names none.
    Raises AssertionError if the timbers are parallel or apart, or cut_ratio is outside [0, 1]."""
    timberA = arrangement.timber1
    timberB = arrangement.timber2
    timberA_cut_face = arrangement.front_face_on_timber1

    assert 0 <= cut_ratio <= 1, f"cut_ratio must be in range [0, 1], got {cut_ratio}"

    dot_product = safe_dot_product(timberA.get_length_direction_global(), timberB.get_length_direction_global())
    assert abs(abs(dot_product) - 1) > scalar(1, 1000000), (
        "Timbers must not be parallel (their length directions must differ)"
    )

    d1 = timberA.get_length_direction_global()
    d2 = timberB.get_length_direction_global()
    p1 = timberA.get_bottom_position_global()
    p2 = timberB.get_bottom_position_global()
    w = p1 - p2

    a = safe_dot_product(d1, d1)
    b = safe_dot_product(d1, d2)
    c = safe_dot_product(d2, d2)
    d = safe_dot_product(d1, w)
    e = safe_dot_product(d2, w)

    denom = a * c - b * b

    if abs(denom) < scalar(1, 1000000):
        t = -safe_dot_product(d1, w) / a if a > 0 else 0
        closest_on_1 = p1 + t * d1
        closest_on_2 = p2 + safe_dot_product(closest_on_1 - p2, d2) / c * d2
        distance = safe_norm(p2 - closest_on_1)
    else:
        t1 = (b * e - c * d) / denom
        t2 = (a * e - b * d) / denom

        closest_on_1 = p1 + t1 * d1
        closest_on_2 = p2 + t2 * d2

        distance = safe_norm(closest_on_1 - closest_on_2)

    max_separation = (timberA.size[0] + timberA.size[1] + timberB.size[0] + timberB.size[1]) / 2

    assert float(distance) < float(max_separation), (
        f"Timbers do not intersect (closest distance: {float(distance):.4f}m, max allowed: {float(max_separation):.4f}m)"
    )

    if timberA_cut_face is None:
        perpendicular_axis = cross_product(d1, d2)
        perpendicular_axis = safe_normalize_vector(perpendicular_axis)

        centerA = timberA.get_bottom_position_global() + timberA.get_length_direction_global() * (timberA.length / scalar(2))
        centerB = timberB.get_bottom_position_global() + timberB.get_length_direction_global() * (timberB.length / scalar(2))

        A_to_B = centerB - centerA
        projection = safe_dot_product(A_to_B, perpendicular_axis)
        direction_toward_B = perpendicular_axis if projection >= 0 else -perpendicular_axis

        faces = [TimberFace.RIGHT, TimberFace.LEFT, TimberFace.FRONT, TimberFace.BACK]
        max_dot = None
        best_face = TimberFace.RIGHT

        for face in faces:
            face_normal = timberA.get_face_direction_global(face)
            dot = safe_dot_product(face_normal, direction_toward_B)

            if max_dot is None or dot > max_dot:
                max_dot = dot
                best_face = face

        timberA_cut_face = best_face

    normalA = timberA.get_face_direction_global(timberA_cut_face)
    faces = [TimberFace.RIGHT, TimberFace.LEFT, TimberFace.FRONT, TimberFace.BACK]
    min_dot = None
    timberB_cut_face = TimberFace.RIGHT

    for face in faces:
        face_normal = timberB.get_face_direction_global(face)
        dot = safe_dot_product(face_normal, normalA)

        if min_dot is None or dot < min_dot:
            min_dot = dot
            timberB_cut_face = face

    assert timberA_cut_face is not None and timberB_cut_face is not None
    normalA = timberA.get_face_direction_global(timberA_cut_face)
    normalB = timberB.get_face_direction_global(timberB_cut_face)

    normal_dot = safe_dot_product(normalA, normalB)
    assert normal_dot < 0, (
        f"Face normals must oppose each other (dot product < 0, got {float(normal_dot):.4f})"
    )

    # Each face's point is where the centerlines pass closest, not the middle of the face.
    faceA_position = _get_face_center_position(timberA, timberA_cut_face) - _middle(timberA) + closest_on_1
    faceB_position = _get_face_center_position(timberB, timberB_cut_face) - _middle(timberB) + closest_on_2

    cutting_plane_position = faceA_position * (1 - cut_ratio) + faceB_position * cut_ratio
    cutting_plane_normal = normalA * (1 - cut_ratio) - normalB * cut_ratio
    cutting_plane_normal_normalized = cutting_plane_normal / safe_norm(cutting_plane_normal)

    return _LapLayout(
        timberA=timberA,
        timberB=timberB,
        timberA_cut_face=timberA_cut_face,
        timberB_cut_face=timberB_cut_face,
        timberA_normal_global=normalA,
        faceA_position_global=faceA_position,
        faceB_position_global=faceB_position,
        cutting_plane_position_global=cutting_plane_position,
        cutting_plane_normal_global=cutting_plane_normal_normalized,
    )


def _chop_lap_waste_local(
    timber: TimberLike,
    crossing_timber: TimberLike,
    crossing_size: V2,
    layout: _LapLayout,
    waste_toward_normal: bool,
) -> CutCSG:
    """Return, in `timber`'s space, the part of `crossing_timber`'s prism (endless, with cross section
    `crossing_size`) on one side of the cutting plane: the side its normal points to if `waste_toward_normal`."""
    to_local = timber.orientation.matrix.T
    crossing_prism_local = RectangularPrism(
        size=crossing_size,
        transform=Transform(
            position=safe_transform_vector(
                to_local, crossing_timber.get_bottom_position_global() - timber.get_bottom_position_global()),
            orientation=Orientation(safe_transform_vector(to_local, crossing_timber.orientation.matrix)),
        ),
        start_distance=None,
        end_distance=None,
        feature_overrides=_CROSSING_SIDES,
        label=CutCSGLabel("crossing_timber"),
    )

    plane_normal_local = safe_transform_vector(to_local, layout.cutting_plane_normal_global)
    plane_position_local = safe_transform_vector(
        to_local, layout.cutting_plane_position_global - timber.get_bottom_position_global())
    plane_offset_local = safe_dot_product(plane_normal_local, plane_position_local)
    kept_side = -1 if waste_toward_normal else 1

    return Difference(
        base=crossing_prism_local,
        subtract=[HalfSpace(
            normal=kept_side * plane_normal_local,
            offset=kept_side * plane_offset_local,
            feature_overrides=_LAP_DEPTH,
            label=CutCSGLabel("lap_depth_plane"),
        )],
        label=CutCSGLabel("lap_waste"),
    )


def _cut_scribed_lap(layout: _LapLayout, cut_ratio: Numeric,
                     relief: Optional[CrossJointScribeReliefConfig]) -> dict[str, Cutting]:
    """Return each timber's lap, spanning the other timber, with scribe relief if configured."""
    timberA, timberB = layout.timberA, layout.timberB
    cuttings: dict[str, Cutting] = {"timberA": Cutting(timber=timberA), "timberB": Cutting(timber=timberB)}

    if safe_compare(cut_ratio, 0, Comparison.GT):
        cuttings["timberA"] = Cutting(
            timber=timberA,
            negative_csg=_chop_lap_waste_local(timberA, timberB, timberB.size, layout, waste_toward_normal=True),
            label=CutCSGLabel("lap_cut"),
        )

    if cut_ratio < 1:
        cuttings["timberB"] = Cutting(
            timber=timberB,
            negative_csg=_chop_lap_waste_local(timberB, timberA, timberA.size, layout, waste_toward_normal=False),
            label=CutCSGLabel("lap_cut"),
        )

    if relief is not None:
        if relief.timber_to_be_scribed == ArrangementNames.cross_timber_1:
            scribed_key, cut_key = "timberA", "timberB"
        elif relief.timber_to_be_scribed == ArrangementNames.cross_timber_2:
            scribed_key, cut_key = "timberB", "timberA"
        else:
            raise AssertionError(
                f"Unsupported cross-joint relief target: {relief.timber_to_be_scribed}"
            )

        updated_cut_cutting, updated_scribed_cutting = chop_scribe_relief_and_apply(
            timber_to_be_scribed_cutting=cuttings[scribed_key],
            timber_to_be_cut_cutting=cuttings[cut_key],
        )
        cuttings[scribed_key] = updated_scribed_cutting
        cuttings[cut_key] = updated_cut_cutting

    return cuttings


def _clip_profile(points: Profile, normal: V2, offset: Numeric) -> Profile:
    """Return the part of the convex polygon `points` where point . normal >= offset."""
    def distance(point: V2) -> Numeric:
        return point[0] * normal[0] + point[1] * normal[1] - offset

    clipped: Profile = []
    for i, current in enumerate(points):
        previous = points[i - 1]
        d_current, d_previous = distance(current), distance(previous)
        current_side = 1 if safe_compare(d_current, 0, Comparison.GT) else -1 if safe_compare(d_current, 0, Comparison.LT) else 0
        previous_side = 1 if safe_compare(d_previous, 0, Comparison.GT) else -1 if safe_compare(d_previous, 0, Comparison.LT) else 0
        if current_side * previous_side < 0:
            clipped.append(previous + (current - previous) * (d_previous / (d_previous - d_current)))
        if current_side >= 0:
            clipped.append(current)
    return clipped


def _profile_has_area(points: Profile) -> bool:
    if len(points) < 3:
        return False
    doubled_area = sum(
        points[i - 1][0] * point[1] - point[0] * points[i - 1][1] for i, point in enumerate(points))
    return not safe_zero_test(doubled_area)


def _lateral_half_widths(timber: TimberLike, direction_global: Direction3D, rough: bool) -> dict[int, Numeric]:
    """Return how far `timber`'s cross section reaches from its centerline along `direction_global`
    (key 1) and against it (key -1): the rough timber's if `rough`, else the perfect timber within's."""
    direction_local = safe_transform_vector(timber.orientation.matrix.T, direction_global)
    direction_2d = create_v2(direction_local[0], direction_local[1])
    support = get_rough_support_distance_from_centerline if rough else get_perfect_support_distance_from_centerline
    return {1: support(timber, direction_2d), -1: support(timber, -direction_2d)}


def get_cross_lap_spanned_widths(arrangement: CrossJointTimberArrangement) -> tuple[Numeric, Numeric]:
    """Return (timber2's width across its length, timber1's width across its length), each measured
    in the plane both timbers lie in: what timber1's and timber2's mouths span by default.
    The timbers must be plane-aligned."""
    lap_direction_global = arrangement.compute_normalized_timber_cross_product()

    def width(timber: TimberLike) -> Numeric:
        halves = _lateral_half_widths(
            timber, cross_product(lap_direction_global, timber.get_length_direction_global()), rough=False)
        return halves[1] + halves[-1]

    return width(arrangement.timber2), width(arrangement.timber1)


def _cut_diagonal_lap(
    layout: _LapLayout,
    timber_1_mouth_width: Optional[Numeric],
    timber_2_mouth_width: Optional[Numeric],
    relief: CrossLapJointDiagonalReliefConfig,
) -> dict[str, Cutting]:
    """Return each timber's lap, as wide as its mouth, with the wood around where the mouths cross
    divided between the timbers along the diagonals."""
    timberA, timberB = layout.timberA, layout.timberB
    up_global = layout.timberA_normal_global
    lengthA_global = timberA.get_length_direction_global()
    lengthB_global = timberB.get_length_direction_global()

    assert are_timbers_plane_aligned(timberA, timberB) and are_vectors_parallel(
        up_global, layout.cutting_plane_normal_global), (
        "Diagonal relief needs plane-aligned timbers, lapped through the faces in their shared plane"
    )

    # Plan coordinates, seen along the lap direction from where the centerlines cross on the cutting
    # plane: q across timberB, y across timberA.
    acrossA_global = cross_product(up_global, lengthA_global)
    acrossB_global = cross_product(up_global, lengthB_global)
    skew = safe_dot_product(lengthB_global, acrossA_global)
    bottomA_global = timberA.get_bottom_position_global()
    bottomB_global = timberB.get_bottom_position_global()
    origin_global = (
        bottomA_global
        + lengthA_global * (safe_dot_product(bottomA_global - bottomB_global, acrossB_global) / skew)
        + up_global * safe_dot_product(layout.cutting_plane_position_global - bottomA_global, up_global)
    )

    perfect_y = _lateral_half_widths(timberA, acrossA_global, rough=False)
    rough_y = _lateral_half_widths(timberA, acrossA_global, rough=True)
    perfect_q = _lateral_half_widths(timberB, acrossB_global, rough=False)
    rough_q = _lateral_half_widths(timberB, acrossB_global, rough=True)

    def height_range(timber: TimberLike) -> tuple[Numeric, Numeric]:
        """Return the rough timber's (bottom, top) along the lap direction, from the cutting plane."""
        center = safe_dot_product(timber.get_bottom_position_global() - origin_global, up_global)
        halves = _lateral_half_widths(timber, up_global, rough=True)
        return center - halves[-1], center + halves[1]

    bottomA, topA = height_range(timberA)
    bottomB, topB = height_range(timberB)

    def mouth_half_widths(mouth_width: Optional[Numeric], spanned: dict[int, Numeric], name: str) -> dict[int, Numeric]:
        if mouth_width is None:
            return spanned
        full_width = spanned[1] + spanned[-1]
        assert safe_compare(mouth_width, 0, Comparison.GT) and safe_compare(mouth_width, full_width, Comparison.LE), (
            f"{name} must be in range (0, {float(full_width):.4f}], the width of the timber it spans, got {float(mouth_width):.4f}"
        )
        return {1: mouth_width / 2, -1: mouth_width / 2}

    # TODO mouth offsets: a mouth is centered on the other timber's centerline. To offset one, add
    # timber_1_mouth_offset / timber_2_mouth_offset (along acrossB / acrossA) and return unequal halves
    # here, {1: width / 2 + offset, -1: width / 2 - offset}, asserting both stay within `spanned`.
    # The diagonals and sectors below already take each side's half on its own; the mouth prism in
    # _chop_lap_waste_local is centered on the crossing timber and would need shifting by the offset.
    mouth_q = mouth_half_widths(timber_1_mouth_width, perfect_q, "timber_1_mouth_width")
    mouth_y = mouth_half_widths(timber_2_mouth_width, perfect_y, "timber_2_mouth_width")

    marking = relief.mark_diagonals_to
    corner_y = rough_y if marking in (CrossLapDiagonalMarking.ROUGH_X_ROUGH, CrossLapDiagonalMarking.ROUGH_X_PERFECT) else perfect_y
    corner_q = rough_q if marking in (CrossLapDiagonalMarking.ROUGH_X_ROUGH, CrossLapDiagonalMarking.PERFECT_X_ROUGH) else perfect_q

    def diagonal(sign_q: int, sign_y: int) -> tuple[Numeric, Numeric]:
        """Return the diagonal's run outward in (q, y) from the mouths' corner on that side."""
        for outer_q, outer_y in ((corner_q, corner_y), (rough_q, rough_y)):
            run = (outer_q[sign_q] - mouth_q[sign_q], outer_y[sign_y] - mouth_y[sign_y])
            if not (safe_zero_test(run[0]) and safe_zero_test(run[1])):
                return run
        return (scalar(1), scalar(1))

    def box(half_q: dict[int, Numeric], half_y: dict[int, Numeric]) -> Profile:
        return [create_v2(-half_q[-1], -half_y[-1]), create_v2(half_q[1], -half_y[-1]),
                create_v2(half_q[1], half_y[1]), create_v2(-half_q[-1], half_y[1])]

    def beyond(halves: dict[int, Numeric]) -> dict[int, Numeric]:
        reach = halves[1] + halves[-1]
        return {1: halves[1] + reach, -1: halves[-1] + reach}

    def sector_along_A(sign_q: int) -> Optional[Profile]:
        """Return timberA's side of the diagonals past the mouth on timberB's `sign_q` side, within
        timberA's width, or None if no wood of both timbers is there."""
        points = _clip_profile(box(beyond(rough_q), rough_y), create_v2(sign_q, 0), mouth_q[sign_q])
        for sign_y in (1, -1):
            run_q, run_y = diagonal(sign_q, sign_y)
            points = _clip_profile(points, create_v2(run_y * sign_q, -run_q * sign_y),
                                   run_y * mouth_q[sign_q] - run_q * mouth_y[sign_y])
        within = _clip_profile(points, create_v2(-sign_q, 0), -rough_q[sign_q])
        return points if _profile_has_area(within) else None

    def sector_along_B(sign_y: int) -> Optional[Profile]:
        """Return timberB's side of the diagonals past the mouth on timberA's `sign_y` side, within
        timberB's width, or None if no wood of both timbers is there."""
        points = _clip_profile(box(rough_q, beyond(rough_y)), create_v2(0, sign_y), mouth_y[sign_y])
        for sign_q in (1, -1):
            run_q, run_y = diagonal(sign_q, sign_y)
            points = _clip_profile(points, create_v2(-run_y * sign_q, run_q * sign_y),
                                   run_q * mouth_y[sign_y] - run_y * mouth_q[sign_q])
        within = _clip_profile(points, create_v2(0, -sign_y), -rough_y[sign_y])
        return points if _profile_has_area(within) else None

    plan_transform_global = Transform(
        position=origin_global,
        orientation=Orientation.from_z_and_x(up_global, lengthA_global),
    )
    along = safe_dot_product(lengthA_global, lengthB_global)
    relief_only = timber_1_mouth_width is None and timber_2_mouth_width is None

    def chop_sector_local(timber: TimberLike, points: Profile, start: Optional[Numeric], end: Optional[Numeric]) -> CutCSG:
        overrides = [FeatureOverride((FeatureCategory.SIDE, i), None, _CROSSING_FACE) for i in range(len(points))]
        sector_global = ConvexPolygonExtrusion(
            points=[create_v2((point[1] * along - point[0]) / skew, point[1]) for point in points],
            transform=plan_transform_global,
            start_distance=start,
            end_distance=end,
            feature_overrides=overrides,
            label=CutCSGLabel("diagonal_shoulder"),
        )
        assert sector_global.is_valid(), "cross lap diagonal sector is not a valid convex polygon"
        sector_local = adopt_csg(None, timber.transform, sector_global)
        return with_purpose(sector_local, FeaturePurpose.ROUGH_RELIEF) if relief_only else sector_local

    # Each timber loses the other's sectors over the other's height, open where its own wood ends first.
    wasteA: list[CutCSG] = []
    wasteB: list[CutCSG] = []
    lateral_B = 1 if layout.timberB_cut_face.name in ("RIGHT", "LEFT") else 0
    lateral_A = 1 if layout.timberA_cut_face.name in ("RIGHT", "LEFT") else 0

    def with_lateral(size: V2, lateral: int, halves: dict[int, Numeric]) -> V2:
        width = halves[1] + halves[-1]
        return create_v2(width, size[1]) if lateral == 0 else create_v2(size[0], width)

    if safe_compare(topA, 0, Comparison.GT):
        wasteA.append(_chop_lap_waste_local(
            timberA, timberB, with_lateral(timberB.size, lateral_B, mouth_q), layout, waste_toward_normal=True))
    if safe_compare(bottomB, 0, Comparison.LT):
        wasteB.append(_chop_lap_waste_local(
            timberB, timberA, with_lateral(timberA.size, lateral_A, mouth_y), layout, waste_toward_normal=False))

    for sign in (1, -1):
        along_B = sector_along_B(sign)
        if along_B is not None:
            wasteA.append(chop_sector_local(
                timberA, along_B,
                bottomB if safe_compare(bottomA, bottomB, Comparison.LT) else None,
                topB if safe_compare(topA, topB, Comparison.GT) else None,
            ))
        along_A = sector_along_A(sign)
        if along_A is not None:
            wasteB.append(chop_sector_local(
                timberB, along_A,
                bottomA if safe_compare(bottomB, bottomA, Comparison.LT) else None,
                topA if safe_compare(topB, topA, Comparison.GT) else None,
            ))

    def cutting(timber: TimberLike, waste: list[CutCSG]) -> Cutting:
        if not waste:
            return Cutting(timber=timber)
        negative_csg = waste[0] if len(waste) == 1 else SolidUnion(waste, label=CutCSGLabel("lap_and_shoulder_waste"))
        return Cutting(timber=timber, negative_csg=negative_csg, label=CutCSGLabel("lap_cut"))

    return {"timberA": cutting(timberA, wasteA), "timberB": cutting(timberB, wasteB)}


def _cut_cross_lap(
    arrangement: CrossJointTimberArrangement,
    cut_ratio: Numeric,
    timber_1_mouth_width: Optional[Numeric],
    timber_2_mouth_width: Optional[Numeric],
    relief: Optional[Union[CrossJointScribeReliefConfig, CrossLapJointDiagonalReliefConfig]],
    joint_type: str,
) -> Joint:
    if isinstance(relief, CrossLapJointDiagonalReliefConfig):
        layout = _locate_lap(arrangement, cut_ratio)
        cuttings = _cut_diagonal_lap(layout, timber_1_mouth_width, timber_2_mouth_width, relief)
    else:
        assert timber_1_mouth_width is None and timber_2_mouth_width is None, (
            "A mouth width needs relief to be a CrossLapJointDiagonalReliefConfig"
        )
        warn_if_arrangement_timbers_imperfect(arrangement)
        layout = _locate_lap(arrangement, cut_ratio)
        cuttings = _cut_scribed_lap(layout, cut_ratio, relief)

    lap_overlap = Abs(safe_dot_product(
        layout.cutting_plane_normal_global, layout.faceA_position_global - layout.faceB_position_global))
    cuttings["timberA"] = replace(
        with_print_clearance(cuttings["timberA"]),
        assembly_freedom=AssemblyFreedom.translation(-layout.cutting_plane_normal_global, freed_after=lap_overlap),
    )
    cuttings["timberB"] = replace(
        cuttings["timberB"],
        assembly_freedom=AssemblyFreedom.translation(layout.cutting_plane_normal_global, freed_after=lap_overlap),
    )

    return with_print_clearance_on_contacts(Joint(
        cuttings=cuttings,
        ticket=JointTicket(joint_type=joint_type),
        jointAccessories={},
    ))


def cut_cross_lap_joint(
    arrangement: CrossJointTimberArrangement,
    cut_ratio: Numeric = scalar(1, 2),
    timber_1_mouth_width: Optional[Numeric] = None,
    timber_2_mouth_width: Optional[Numeric] = None,
    relief: Optional[Union[CrossJointScribeReliefConfig, CrossLapJointDiagonalReliefConfig]] = CrossLapJointDiagonalReliefConfig(),
) -> Joint:
    """
    Creates a cross-lap joint between two intersecting timbers, whose mouths may be narrower than
    the timbers they receive.

    A timber's mouth is the lap cut into it, measured along its length. By default it spans the
    other timber. A narrower mouth leaves shoulders in its timber, and the other timber is cut back
    to pass between them.

    With diagonal relief, look along the lap direction: the two mouths cross in a rectangle. Inside
    it, timber1 is cut on its front side of the cut ratio plane and timber2 on the other. From each
    of its corners a diagonal plane runs to the corner where the timbers' side faces meet (see
    CrossLapJointDiagonalReliefConfig). Between the diagonals, the wood beside the rectangle along
    timber1's length stays on timber1 and is cut from timber2, and likewise for timber2, over the
    whole height where the timbers overlap. A mouth that spans the other timber has its diagonals
    along its own timber's side faces, so they cut only wood beyond the perfect timber within.

    Args:
        arrangement: Cross-joint arrangement with timber1 and timber2, and optional
                     front_face_on_timber1 (the cut face on timber1). If not provided,
                     front_face_on_timber1 is chosen automatically to minimize material removed.
                     The cut face on timber2 is implicitly the opposite face.
        cut_ratio: Fraction [0, 1] controlling how much is removed from each timber.
            0 = only timber2 is lapped; 1 = only timber1 is lapped; 0.5 = equal split (default).
        timber_1_mouth_width: Width of the mouth in timber1, measured across timber2 and centered on
            timber2's centerline. None spans timber2.
        timber_2_mouth_width: Width of the mouth in timber2, measured across timber1 and centered on
            timber1's centerline. None spans timber1.
        relief: A CrossLapJointDiagonalReliefConfig (default) divides the timbers along diagonals,
            and needs plane-aligned timbers. A CrossJointScribeReliefConfig scribes one timber onto
            the other, and None cuts no relief; neither takes a mouth width.

    Returns:
        Joint object containing the two CutTimbers.

    Raises:
        AssertionError: If the timbers don't intersect, are parallel, cut_ratio or a mouth width is
            out of range, a mouth width is given without diagonal relief, or diagonal relief is
            asked of timbers that are not plane-aligned.
    """
    return _cut_cross_lap(arrangement, cut_ratio, timber_1_mouth_width, timber_2_mouth_width, relief, "cross_lap")


# TODO maybe deprecate: this is cut_cross_lap_joint without mouths and with scribe relief.
def cut_plain_cross_lap_joint(
    arrangement: CrossJointTimberArrangement,
    cut_ratio: Numeric = scalar(1, 2),
    relief: Optional[CrossJointScribeReliefConfig] = CrossJointScribeReliefConfig.cross_timber_1(),
) -> Joint:
    """
    Creates a cross-lap joint between two intersecting timbers.

    Each timber has a portion relieved from it so they interlock at their crossing point,
    maintaining a flush outer face on both sides. By default material removal is split
    equally (half from each timber).

    Implemented as cut_cross_lap_joint with no mouth widths.

    [![Cross lap](../../../assets/joint-drawings/cross-lap.svg)](../../../assets/joint-drawings/cross-lap.svg)

    Args:
        arrangement: Cross-joint arrangement with timber1 and timber2, and optional
                     front_face_on_timber1 (the cut face on timber1). If not provided,
                     front_face_on_timber1 is chosen automatically to minimize material removed.
                     The cut face on timber2 is implicitly the opposite face.
        cut_ratio: Fraction [0, 1] controlling how much is removed from each timber.
            0 = only timber2 is cut; 1 = only timber1 is cut; 0.5 = equal split (default).
        relief: How to clear wood that lies outside the timbers' perfect timbers within. By default, scribe
            timber1 onto timber2. If None, no relief is cut.

    Returns:
        Joint object containing the two CutTimbers.

    Raises:
        AssertionError: If the timbers don't intersect, are parallel, or cut_ratio is out of range.
    """
    return cut_cross_lap_joint(arrangement, cut_ratio, relief=relief)


def cut_simple_cog_cross_lap_joint(
    arrangement: CrossJointTimberArrangement,
    timber_1_mouth_width: Numeric,
    relief: CrossLapJointDiagonalReliefConfig = CrossLapJointDiagonalReliefConfig(),
) -> Joint:
    """
    Creates a cog joint: timber1 is lapped to receive timber2 through a mouth narrower than timber2,
    and timber2 is cut back on both sides to pass through it.

    Implemented as cut_cross_lap_joint with cut_ratio=1.

    Args:
        arrangement: Cross-joint arrangement where timber1 gets the mouth. front_face_on_timber1
                     is the face the mouth is cut into; if None, chosen automatically.
        timber_1_mouth_width: Width of the mouth in timber1, measured across timber2 and centered on
            timber2's centerline.
        relief: How the timbers divide the wood beside the mouth, along diagonal planes. See
            CrossLapJointDiagonalReliefConfig.

    Returns:
        Joint object containing the two CutTimbers.

    Raises:
        AssertionError: If the timbers don't intersect, are parallel or not plane-aligned, or
            timber_1_mouth_width is not in (0, timber2's width].
    """
    return _cut_cross_lap(arrangement, scalar(1), timber_1_mouth_width, None, relief, "simple_cog_cross_lap")


def cut_plain_cross_lap_house_joint(arrangement: CrossJointTimberArrangement) -> Joint:
    """
    Creates a house (dado/housing) joint where the housing timber is relieved to receive the housed timber.

    Only the housing timber is cut (timber1); the housed timber (timber2) is not modified.
    Implemented as a cross-lap joint with cut_ratio=1.

    Note this different from cut_free_house_joint in the way it handles relief cuts on the non-ptw parts of the timbers.

    [![Cross-lap housing](../../../assets/joint-drawings/cross-lap-house.svg)](../../../assets/joint-drawings/cross-lap-house.svg)

    Args:
        arrangement: Cross-joint arrangement where timber1 is the housing timber (to be relieved)
                     and timber2 is the housed timber (remains uncut). front_face_on_timber1
                     specifies the relief face; if None, chosen automatically.

    Returns:
        Joint object containing both timbers.

    Raises:
        AssertionError: If the timbers don't intersect or are parallel.
    """
    return cut_plain_cross_lap_joint(arrangement, cut_ratio=scalar(1, 1))


def cut_practice_cross_lap_joint_with_X_shaped_notch_on_face_aligned_timbers(
    arrangement: CrossJointTimberArrangement,
) -> Joint:
    """
    Cut a cross lap with an X-shaped notch (たすき掛渡腮 / Tasuki Gake Watari Ago) where two
    timbers cross and overlap part way.

    Look along the lap direction: the perfect timbers within cross in a rectangle. Its two
    diagonals, extended out to the rough timbers, split it into four quarters. Over the height
    where the timbers overlap, each timber keeps the two quarters that point to its own ends and
    loses the two that point to the other timber's ends. So timber1 is notched in from its two
    side faces to a point at the middle, and so is timber2.

    Args:
        arrangement: Cross-joint arrangement of two crossing timbers whose lapped faces are
            parallel. front_face_on_timber1 is the face of timber1 that timber2 laps over; if
            None, it is the face nearest timber2.

    Raises:
        AssertionError: If the timbers are parallel or do not overlap, their lapped faces are not
            parallel, or either reaches past the other's far face.
    """
    error = arrangement.check_timbers_intersect()
    assert error is None, error
    layout = _locate_lap(arrangement, scalar(1, 2))
    timberA, timberB = layout.timberA, layout.timberB
    up_global = layout.timberA_normal_global
    assert are_vectors_parallel(up_global, timberB.get_face_direction_global(layout.timberB_cut_face)), (
        "Timbers must be face-aligned, with the lapped faces parallel"
    )
    lengthA_global = timberA.get_length_direction_global()
    lengthB_global = timberB.get_length_direction_global()
    acrossA_global = cross_product(up_global, lengthA_global)
    acrossB_global = cross_product(up_global, lengthB_global)

    overlap = safe_dot_product(layout.faceA_position_global - layout.faceB_position_global, up_global)
    assert safe_compare(overlap, 0, Comparison.GT), "Timbers must overlap along the lap direction"
    for name, timber, face in (("timber1", timberA, layout.timberA_cut_face), ("timber2", timberB, layout.timberB_cut_face)):
        height = timber.get_size_in_face_normal_axis(face)
        assert safe_compare(overlap, height, Comparison.LE), (
            f"The timbers overlap by {float(overlap):.4f}, more than {name}'s height {float(height):.4f}"
        )

    # Plan coordinates from where the centerlines cross on timberA's lapped face: x along timberA,
    # y across it; q is measured across timberB.
    skew = safe_dot_product(lengthB_global, acrossA_global)
    bottomA_global = timberA.get_bottom_position_global()
    origin_global = (
        bottomA_global
        + lengthA_global * (safe_dot_product(bottomA_global - timberB.get_bottom_position_global(), acrossB_global) / skew)
        + up_global * safe_dot_product(layout.faceA_position_global - bottomA_global, up_global)
    )
    alongB = create_v2(safe_dot_product(lengthB_global, lengthA_global), skew)
    acrossB = create_v2(-skew, alongB[0])
    perfect_y = _lateral_half_widths(timberA, acrossA_global, rough=False)
    rough_y = _lateral_half_widths(timberA, acrossA_global, rough=True)
    perfect_q = _lateral_half_widths(timberB, acrossB_global, rough=False)
    rough_q = _lateral_half_widths(timberB, acrossB_global, rough=True)
    half_y = (perfect_y[1] + perfect_y[-1]) / 2
    half_q = (perfect_q[1] + perfect_q[-1]) / 2
    # From the crossing's center, its corners are at +-toward_A +-toward_B.
    toward_A = create_v2(half_q / skew, 0)
    toward_B = alongB * (half_y / skew)
    center = alongB * ((perfect_y[1] - perfect_y[-1]) / 2 / skew) - create_v2((perfect_q[1] - perfect_q[-1]) / 2 / skew, 0)
    reach = 2 * Max((rough_q[1] + rough_q[-1]) / half_q, (rough_y[1] + rough_y[-1]) / half_y)

    def height_range(timber: TimberLike) -> tuple[Numeric, Numeric]:
        """Return the rough timber's (bottom, top) along the lap direction, from timberA's lapped face."""
        middle = safe_dot_product(timber.get_bottom_position_global() - origin_global, up_global)
        halves = _lateral_half_widths(timber, up_global, rough=True)
        return middle - halves[-1], middle + halves[1]

    bottomA, topA = height_range(timberA)
    bottomB, topB = height_range(timberB)

    def quarter(toward: V2, sideways: V2) -> Profile:
        """Return the quarter between the diagonals on the `toward` side of the center, within both rough timbers."""
        if safe_compare(toward[0] * sideways[1] - toward[1] * sideways[0], 0, Comparison.LT):
            sideways = -sideways
        points: Profile = [center, center + reach * (toward - sideways), center + reach * (toward + sideways)]
        for normal, offset in (
            (create_v2(0, -1), -rough_y[1]), (create_v2(0, 1), -rough_y[-1]),
            (-acrossB, -rough_q[1]), (acrossB, -rough_q[-1]),
        ):
            points = _clip_profile(points, normal, offset)
        return points

    plan_transform_global = Transform(
        position=origin_global,
        orientation=Orientation.from_z_and_x(up_global, lengthA_global),
    )

    def notch(timber: TimberLike, toward: V2, sideways: V2, start: Optional[Numeric], end: Optional[Numeric]) -> CutCSG:
        points = quarter(toward, sideways)
        quarter_global = ConvexPolygonExtrusion(
            points=points,
            transform=plan_transform_global,
            start_distance=start,
            end_distance=end,
            feature_overrides=[FeatureOverride((FeatureCategory.SIDE, i), None, _CROSSING_FACE) for i in range(len(points))],
            label=CutCSGLabel("x_notch"),
        )
        assert quarter_global.is_valid(), "X-shaped notch quarter is not a valid convex polygon"
        return adopt_csg(None, timber.transform, quarter_global)

    # Each timber loses the other's quarters over the other's height, open where its own wood ends first.
    startA = bottomB if safe_compare(bottomA, bottomB, Comparison.LT) else None
    endA = topB if safe_compare(topA, topB, Comparison.GT) else None
    startB = bottomA if safe_compare(bottomB, bottomA, Comparison.LT) else None
    endB = topA if safe_compare(topB, topA, Comparison.GT) else None
    cuttingA = Cutting(
        timber=timberA,
        negative_csg=SolidUnion(
            [notch(timberA, sign * toward_B, toward_A, startA, endA) for sign in (1, -1)], label=CutCSGLabel("x_notches")),
        label=CutCSGLabel("x_notch_cut"),
        assembly_freedom=AssemblyFreedom.translation(-up_global, freed_after=overlap),
    )
    cuttingB = Cutting(
        timber=timberB,
        negative_csg=SolidUnion(
            [notch(timberB, sign * toward_A, toward_B, startB, endB) for sign in (1, -1)], label=CutCSGLabel("x_notches")),
        label=CutCSGLabel("x_notch_cut"),
        assembly_freedom=AssemblyFreedom.translation(up_global, freed_after=overlap),
    )

    return with_print_clearance_on_contacts(Joint(
        cuttings={"timberA": with_print_clearance(cuttingA), "timberB": cuttingB},
        ticket=JointTicket(joint_type="cross_lap_with_x_shaped_notch"),
        jointAccessories={},
    ))


cut_practice_たすき掛渡腮_joint_on_face_aligned_timbers = cut_practice_cross_lap_joint_with_X_shaped_notch_on_face_aligned_timbers
cut_practice_tasuki_gake_watari_ago_joint_on_face_aligned_timbers = cut_practice_cross_lap_joint_with_X_shaped_notch_on_face_aligned_timbers
