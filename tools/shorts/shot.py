"""What a short shows over time, apart from how it is drawn."""

from dataclasses import dataclass, field, replace
from typing import Callable, Mapping, Sequence

EASES = {
    "linear": lambda t: t,
    "smooth": lambda t: t * t * (3 - 2 * t),
}


@dataclass(frozen=True)
class State:
    """One frame of a shot.

    `assembly` runs from 0, assembled, to 1, taken apart. `azimuth` and `elevation` are degrees the
    camera has turned about the vertical and risen from the shot's `toward`. `opacity` is by glob of
    a timber's ticket path.
    """

    assembly: float = 0.0
    azimuth: float = 0.0
    elevation: float = 0.0
    zoom: float = 1.0
    params: Mapping[str, float] = field(default_factory=dict)
    opacity: Mapping[str, float] = field(default_factory=dict)
    caption: str = ""


@dataclass(frozen=True)
class Segment:
    """A stretch of a shot. Each value given is reached at its end; the rest stay as they are.

    A whole-number param is stepped through whole numbers. `caption` shows for the segment and those
    after it, until one gives another ("" for none).
    """

    seconds: float
    assembly: float | None = None
    azimuth: float | None = None
    elevation: float | None = None
    zoom: float | None = None
    params: Mapping[str, float] = field(default_factory=dict)
    opacity: Mapping[str, float] = field(default_factory=dict)
    caption: str | None = None
    ease: str = "smooth"


@dataclass(frozen=True)
class Shot:
    """A short: what to build and what happens to it.

    `build` is called with `params` as keyword arguments and returns a Frame or a Joint. `toward` is
    the direction from the subject to the camera at the start. `frame_on` is "joint", where the
    members meet, or "everything". `gap` is how far past free a leaving member goes, in timber
    depths. `description` is the text to post with the short.
    """

    name: str
    build: Callable
    segments: Sequence[Segment]
    start: State = State()
    toward: tuple = (-1, -1, 1)
    frame_on: str = "joint"
    gap: float = 0.8
    size: tuple = (1080, 1920)
    fps: int = 60
    style: str = "indigo"
    description: str = ""

    def keys(self) -> list[State]:
        """Return the state at the start and at the end of each segment."""
        states = [self.start]
        for segment in self.segments:
            last = states[-1]
            states.append(State(
                assembly=last.assembly if segment.assembly is None else segment.assembly,
                azimuth=last.azimuth if segment.azimuth is None else segment.azimuth,
                elevation=last.elevation if segment.elevation is None else segment.elevation,
                zoom=last.zoom if segment.zoom is None else segment.zoom,
                params={**last.params, **segment.params},
                opacity={**last.opacity, **segment.opacity},
                caption=last.caption if segment.caption is None else segment.caption,
            ))
        return states

    def states(self) -> list[State]:
        """Return the state of every frame, in order."""
        keys = self.keys()
        frames = []
        for segment, a, b in zip(self.segments, keys, keys[1:]):
            count = max(1, round(segment.seconds * self.fps))
            for index in range(count):
                frames.append(_between(a, b, EASES[segment.ease]((index + 1) / count)))
        return frames


def _mix(a, b, t):
    return a + (b - a) * t


def _step(a, b, t):
    """Return `_mix`, as a whole number when both ends are."""
    value = _mix(a, b, t)
    return round(value) if isinstance(a, int) and isinstance(b, int) else value


def _between(a: State, b: State, t: float) -> State:
    """Return the state `t` of the way from `a` to `b`, with `b`'s caption."""
    return replace(
        b,
        assembly=_mix(a.assembly, b.assembly, t),
        azimuth=_mix(a.azimuth, b.azimuth, t),
        elevation=_mix(a.elevation, b.elevation, t),
        zoom=_mix(a.zoom, b.zoom, t),
        params={key: _step(a.params.get(key, value), value, t) for key, value in b.params.items()},
        opacity={key: _mix(a.opacity.get(key, 1.0), value, t) for key, value in b.opacity.items()},
    )


@dataclass(frozen=True)
class Panel:
    """One picture in a still: `build()` returns a Frame or a Joint."""

    title: str
    build: Callable
    state: State = State()
    toward: tuple = (-1, -1, 1)
    frame_on: str = "joint"


@dataclass(frozen=True)
class Still:
    """A grid of panels, `columns` across, each `panel_size` pixels."""

    name: str
    panels: Sequence[Panel]
    columns: int = 2
    panel_size: tuple = (800, 600)
    gap: float = 0.8
    style: str = "indigo"
    title: str = ""
    description: str = ""
