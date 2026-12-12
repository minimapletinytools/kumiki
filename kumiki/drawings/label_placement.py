"""Automatic placement for a FeatureLabel: where its arrow leaves the feature and which way it points.

A timber's long face is marked on its centerline, clear of the joinery near the ends, with the arrow
pointing the way the face faces. A timber end is marked at the centre of its nominal end, with the
cross-section outlined; when that is out of view, the arrow runs along a long face toward the end.
Any other plane is marked where a dimension would attach to it.
"""

from dataclasses import dataclass
from typing import Callable, Optional, Sequence, Tuple, Union

import numpy as np

from ..csg.cutcsg import CutCSG
from ..geometry import Plane
from ..rule import Transform, as_ndarray, create_v3
from .kigumi_measuring_helpers import feature_anchor, world_geometry
from .measure import FeatureLabel

#: How many places along a timber are tried.
STATIONS = 81
#: A pixel rectangle: left, top, right, bottom.
Box = Tuple[float, float, float, float]


@dataclass(frozen=True)
class LabelSpots:
    """Where a label can start, in world space, best first, and the way its arrow points."""

    points: Tuple[np.ndarray, ...]
    direction: np.ndarray
    #: The nominal end's cross-section, drawn when one of the end's faces is used.
    outline: Tuple[np.ndarray, ...] = ()
    #: How good each point is, lower better: for an end, 0 on its tip, 1 on other end faces, 2 beside it.
    tiers: Tuple[int, ...] = ()


@dataclass(frozen=True)
class PlacedLabel:
    """A label laid out in view pixels."""

    start: np.ndarray
    head: np.ndarray
    #: The nominal end's cross-section, or () when there is none to draw.
    outline: Tuple[np.ndarray, ...]
    #: The feature faces away from the viewer.
    hidden: bool
    #: 1 when the arrow points straight at the viewer, -1 straight away, else 0; then `head` is just a leader's end.
    end_on: int = 0
    #: Where the text goes, beside the head.
    text_box: Box = (0.0, 0.0, 0.0, 0.0)
    #: The arrow and text lie within the bounds; else this is the spot that spills least.
    fits: bool = True


def _inside(body: CutCSG, transform: Transform, world) -> bool:
    return body.contains_point(transform.global_to_local(create_v3(*(float(v) for v in world))))


def label_spots(label: FeatureLabel, body: Optional[CutCSG] = None) -> LabelSpots:
    """Return where `label` can start. `body` is the cut timber in its local space, to keep to material."""
    handle = label.anchor
    timber = handle.timber
    plane = world_geometry(handle)
    if not isinstance(plane, Plane):
        raise ValueError(f"{label.text}: only a plane can be labelled for now")
    along = as_ndarray(timber.get_length_direction_global())
    bottom = as_ndarray(timber.get_bottom_position_global())
    length = float(timber.length)
    depth = float(max(timber.size))
    normal = as_ndarray(plane.normal)
    point = as_ndarray(plane.point)
    station = float((point - bottom) @ along)
    axis_point = bottom + along * station
    offset = float((point - axis_point) @ normal)
    sides = [as_ndarray(timber.get_width_direction_global()) * float(timber.size[0]) / 2,
             as_ndarray(timber.get_height_direction_global()) * float(timber.size[1]) / 2]

    def solid(world, inward):
        return body is None or _inside(body, timber.transform, world + inward * 1e-3)

    # Joinery sits near the ends: try stations clear of both ends first, then the rest, middle first.
    stations = np.linspace(0, length, STATIONS)[1:-1]
    clear = [t for t in stations if min(t, length - t) >= depth * 1.5]
    rest = sorted((t for t in stations if t not in clear), key=lambda t: -min(t, length - t))

    if abs(abs(normal @ along) - 1) < 1e-6 and min(abs(station), abs(station - length)) < 1e-6:
        outward = along if station > length / 2 else -along
        outline = tuple(axis_point + sides[0] * a + sides[1] * b for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1)))
        ends, tips = _end_faces(body, timber.transform, axis_point, outward, sides, length) if body is not None else ([], [])
        if not ends:
            ends, tips = [axis_point], [True]
        # Failing those, along each long face, nearest the labelled end first.
        faces = [s * sign for s in sides for sign in (1, -1)]
        inward = [bottom + along * t + face for t in sorted(clear or stations, key=lambda t: abs(t - station)) for face in faces
                  if solid(bottom + along * t + face, -face / np.linalg.norm(face))]
        tiers = [0 if tip else 1 for tip in tips] + [2] * len(inward)
        return LabelSpots((*ends, *inward), outward, outline, tuple(tiers))

    outward = normal * (1 if offset >= 0 else -1)
    half = abs(offset)
    if abs(normal @ along) < 1e-6 and any(np.isclose(half, float(s) / 2, atol=1e-6) for s in timber.size):
        surface = bottom + outward * half
        points = [surface + along * t for t in clear + rest]
        return LabelSpots(tuple(p for p in points if solid(p, -outward)) or tuple(points), outward)

    anchor = feature_anchor(handle, body)
    return LabelSpots((as_ndarray(anchor) if anchor is not None else point,), outward)


def _overlap(a: Box, b: Box, pad: float = 4.0) -> bool:
    return a[0] - pad < b[2] and b[0] - pad < a[2] and a[1] - pad < b[3] and b[1] - pad < a[3]


def _end_faces(body: CutCSG, transform: Transform, end, outward, sides, length, across: int = 5):
    """Return where material facing `outward` first meets lines run in along the timber from past its end, and
    which of those are on its tip.

    The lines start on a grid across the section. A tip juts out: it reaches further than every neighbouring line's
    face, and further than one by more than a steep slope would, so an oblique shoulder or scarf is not one. With
    no such face, the outermost is the tip. The middle of the section comes first.
    """
    step = length / 200
    grid = np.linspace(-0.8, 0.8, across)
    found = {}
    for i, a in enumerate(grid):
        for j, b in enumerate(grid):
            start = end + outward * step + sides[0] * a + sides[1] * b
            # March coarsely to the face: inward from past the end, or outward where material reaches past it.
            outside, inside = 0.0, None
            if _inside(body, transform, start):
                for t in np.arange(step, length, step):
                    if not _inside(body, transform, start + outward * t):
                        outside, inside = -t, -t + step
                        break
            else:
                for t in np.arange(step, length, step):
                    if _inside(body, transform, start - outward * t):
                        inside = t
                        break
                    outside = t
            if inside is None:
                continue
            for _ in range(12):
                middle = (outside + inside) / 2
                if _inside(body, transform, start - outward * middle):
                    inside = middle
                else:
                    outside = middle
            point = start - outward * outside
            found[i, j] = (point, float((point - end) @ outward))
    if not found:
        return [], []
    spacing = min(float(np.linalg.norm(s)) for s in sides) * (grid[1] - grid[0])

    def juts(i, j) -> bool:
        reach = found[i, j][1]
        # A line inside the section that met nothing counts as far in; the section's own edge doesn't count.
        near = [found.get((i + di, j + dj), (None, -np.inf))[1] for di, dj in ((1, 0), (-1, 0), (0, 1), (0, -1))
                if 0 <= i + di < across and 0 <= j + dj < across]
        return all(reach >= n - 1e-6 for n in near) and any(reach - n > 2 * spacing for n in near)

    jutting = [key for key in found if juts(*key)]
    best = max(found[key][1] for key in (jutting or found))
    keys = sorted(found, key=lambda key: float(np.hypot(grid[key[0]], grid[key[1]])))
    return [found[k][0] for k in keys], [k in jutting or not jutting and found[k][1] > best - 1e-3 for k in keys]


def _hits(box: Box, points) -> bool:
    left, top, right, bottom = box
    return any(left <= x <= right and top <= y <= bottom for x, y in points)


def place_label(
    label: FeatureLabel,
    project: Callable[[np.ndarray], np.ndarray],
    toward: Union[Sequence[float], np.ndarray],
    bounds: Box,
    *,
    body: Optional[CutCSG] = None,
    occluders: Sequence[Tuple[Transform, CutCSG]] = (),
    avoid: Sequence[Box] = (),
    reaches: Sequence[float] = (44.0, 76.0),
    text_width: float = 0.0,
    text_height: float = 16.0,
) -> PlacedLabel:
    """Lay `label` out in a view, preferring a spot in sight whose arrow and text fit in `bounds` and clear `avoid`.

    `project` takes a world point to view pixels (y down) and `toward` points from the work to the viewer.
    `body` is the labelled timber as drawn, in its local space; `occluders` are every solid drawn, posed.
    The text sits beside the arrowhead, `text_width` pixels wide, on the side the arrow points.
    """
    spots = label_spots(label, body)
    toward = np.asarray(toward, dtype=float) / np.linalg.norm(toward)
    left, top, right, bottom = bounds
    facing = float(spots.direction @ toward)
    end_on = int(np.sign(facing)) if abs(facing) > 0.999 else 0
    run = project(spots.points[0] + spots.direction * 0.05) - project(spots.points[0])
    if end_on:
        # Straight out of or into the page: lead up and to the right instead.
        run = np.array([1.0, -1.0])
    run = run / np.linalg.norm(run)
    # Steps toward the viewer, finest near the feature, to find anything drawn in front of it.
    ray = np.geomspace(2e-3, 2.0, 40)

    def layout(point, flip=0, reach=reaches[0]):
        """The arrow, and the text beside its head: on the side it points, unless `flip` & 1 puts it on the other;
        level with a flat arrow, else past the head, unless `flip` & 2 puts it on the near side."""
        start = project(point)
        head = start + run * reach
        gap = 6 if (run[0] >= 0) != bool(flip & 1) else -6
        x0, x1 = sorted((head[0] + gap, head[0] + gap + np.sign(gap) * text_width))
        below = run[1] > 0 if abs(run[1]) >= 0.3 else None
        if below is not None and flip & 2:
            below = not below
        y0 = head[1] - text_height / 2 if below is None else head[1] + 2 if below else head[1] - 2 - text_height
        return start, head, (x0, y0, x1, y0 + text_height)

    def overflow(point, flip, reach) -> float:
        start, head, (x0, y0, x1, y1) = layout(point, flip, reach)
        xs, ys = np.array([start[0], head[0], x0, x1]), np.array([start[1], head[1], y0, y1])
        return float(np.sum(np.maximum(left - xs, 0) + np.maximum(xs - right, 0))
                     + np.sum(np.maximum(top - ys, 0) + np.maximum(ys - bottom, 0)))

    def overlaps(point, flip, reach) -> int:
        start, head, text = layout(point, flip, reach)
        arrow = [start + (head - start) * f for f in np.linspace(0.15, 1, 8)]
        return sum(_hits(box, arrow) or _overlap(box, text) for box in avoid)

    def seen(point) -> bool:
        if not occluders:
            return True
        return not any(_inside(solid, pose, point + toward * d) for d in ray for pose, solid in occluders)

    hidden = facing < -1e-6

    def tier(i) -> int:
        return spots.tiers[i] if spots.tiers else 0
    # In the view first, then in sight, then with the fewest overlaps, then earliest, shortest, text on the arrow's side.
    options = [(i, reach, flip) for i in range(len(spots.points)) for reach in reaches for flip in range(4)]
    spills = {o: overflow(spots.points[o[0]], o[2], o[1]) for o in options}
    fitting = [o for o in options if spills[o] == 0]
    if fitting:
        index, reach, flip = min(fitting, key=lambda o: (not seen(spots.points[o[0]]), tier(o[0]),
                                                          overlaps(spots.points[o[0]], o[2], o[1]), o))
    else:
        index, reach, flip = min(options, key=lambda o: (spills[o], o))
    start, head, text = layout(spots.points[index], flip, reach)
    outline = tuple(project(p) for p in spots.outline) if tier(index) < 2 else ()
    return PlacedLabel(start, head, outline, hidden, end_on, text, bool(fitting))
