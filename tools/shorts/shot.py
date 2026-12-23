"""What a short shows over time, apart from how it is drawn."""

from dataclasses import dataclass, field, replace
from typing import Callable, Mapping, Sequence

EASES = {
    "linear": lambda t: t,
    "smooth": lambda t: t * t * (3 - 2 * t),
    # Off quickly and stopped quickly.
    "snap": lambda t: 8 * t ** 4 if t < 0.5 else 1 - 8 * (1 - t) ** 4,
}


@dataclass(frozen=True)
class State:
    """One frame of a shot.

    `assembly` runs from 0, assembled, to 1, taken apart. `azimuth` and `elevation` are degrees the
    camera has turned about the vertical and risen from the shot's `toward`. `opacity` is by glob of
    a timber's ticket path; in the app renderer "accessories" is every peg, wedge and the like.
    """

    assembly: float = 0.0
    azimuth: float = 0.0
    elevation: float = 0.0
    zoom: float = 1.0
    params: Mapping[str, float] = field(default_factory=dict)
    opacity: Mapping[str, float] = field(default_factory=dict)
    caption: str = ""


@dataclass(frozen=True)
class After:
    """An `assembly` value: where the stage named `stage`, or the `stage`-th one counting from 1, is done.

    Stages are the frame's assembly plan's, in disassembly order; a frame with no plan has "step 1",
    "step 2" and so on. Going back together, `After` the stage before is where a stage is undone.
    """

    stage: str | int


def after(stage) -> After:
    return After(stage)


@dataclass(frozen=True)
class Tween:
    """A value reached on its own clock: starting `delay` seconds into its segment and taking `seconds`.

    It may run on past the segment's end, over the ones after. With no `seconds` it ends with the
    segment, and with no `ease` it takes the segment's.
    """

    to: object
    delay: float = 0.0
    seconds: float | None = None
    ease: str | None = None


@dataclass(frozen=True)
class Segment:
    """A stretch of a shot. Each value given is reached at its end; the rest stay as they are.

    Any value may be a `Tween` instead, to start later or end at another time than the segment. A
    whole-number param is stepped through whole numbers. `caption` shows from the segment's start
    until another is given ("" for none).
    """

    seconds: float
    assembly: float | After | Tween | None = None
    azimuth: float | Tween | None = None
    elevation: float | Tween | None = None
    zoom: float | Tween | None = None
    params: Mapping[str, float | Tween] = field(default_factory=dict)
    opacity: Mapping[str, float | Tween] = field(default_factory=dict)
    caption: str | Tween | None = None
    ease: str = "smooth"


@dataclass(frozen=True)
class Shot:
    """A short: what to build and what happens to it.

    `build` is called with `params` as keyword arguments and returns a Frame or a Joint. Each step
    of the assembly moves by `assembly_ease`, whatever the segments' own, then waits for
    `assembly_pause` of its time. `lift` is how far above the picture's middle the subject sits, as
    a part of the picture's height: what shows a short has things along the bottom. `toward` is
    the direction from the subject to the camera at the start. `frame_on` is "joint", where the
    members meet, or "everything". `gap` is how far past free a leaving member goes, in timber
    depths. `title` and `description` are the text to add to the short and to post with it;
    neither is drawn. `theme` is the Kigumi app's theme and `colors` each timber's colour there, as
    "#rrggbb" in the frame's order of timbers, begun again when there are more timbers: the SVG
    renderer uses neither. `joint_faces` tints the faces the joints cut, as the app's "shade joint
    faces" display option does, so the joinery stands out from the plain stock (the app renderer only).
    """

    name: str
    build: Callable
    segments: Sequence[Segment]
    start: State = State()
    toward: tuple = (-1, -1, 1)
    frame_on: str = "joint"
    gap: float = 0.8
    assembly_ease: str = "snap"
    assembly_pause: float = 0.25
    lift: float = 0.07
    size: tuple = (1080, 1920)
    fps: int = 60
    style: str = "indigo"
    title: str = ""
    description: str = ""
    theme: str | None = None
    colors: Sequence[str] = ()
    joint_faces: bool = False

    def _tracks(self):
        """Return each value's changes as (start, end, target, ease), in seconds, by (field, key)."""
        tracks, clock = {}, 0.0
        for segment in self.segments:
            given = [((name, None), getattr(segment, name)) for name in ("assembly", "azimuth", "elevation", "zoom", "caption")]
            given += [((name, key), value) for name in ("params", "opacity") for key, value in getattr(segment, name).items()]
            for track, value in given:
                if value is None:
                    continue
                tween = value if isinstance(value, Tween) else Tween(value)
                if isinstance(tween.to, After):
                    raise ValueError("this shot names assembly stages: place them with with_stages first")
                start = clock + tween.delay
                # A caption changes at once.
                lasts = 0 if track[0] == "caption" else segment.seconds - tween.delay if tween.seconds is None else tween.seconds
                tracks.setdefault(track, []).append((start, start + max(lasts, 0), tween.to, tween.ease or segment.ease))
            clock += segment.seconds
        for changes in tracks.values():
            changes.sort(key=lambda change: change[0])
        return tracks, clock

    def with_stages(self, stages: Sequence[str]) -> "Shot":
        """Return this shot with each `After` as a number. `stages` is every assembly step's stage name, in order.

        Raises ValueError for a stage that is not among them.
        """
        names = list(dict.fromkeys(stages))

        def placed(value):
            if isinstance(value, Tween):
                return replace(value, to=placed(value.to))
            if not isinstance(value, After):
                return value
            if isinstance(value.stage, int) and 1 <= value.stage <= len(names):
                name = names[value.stage - 1]
            elif value.stage in names:
                name = value.stage
            else:
                raise ValueError(f"no assembly stage {value.stage!r}: the stages are {names}")
            return (len(stages) - list(reversed(stages)).index(name)) / len(stages)

        return replace(self, segments=[replace(segment, assembly=placed(segment.assembly)) for segment in self.segments])

    def seconds(self) -> float:
        """Return how long the shot lasts: its segments, or longer if a tween runs past them."""
        tracks, clock = self._tracks()
        return max([clock] + [end for changes in tracks.values() for _, end, _, _ in changes])

    def at(self, time: float) -> State:
        """Return the state `time` seconds in."""
        tracks, _ = self._tracks()
        values = {"params": dict(self.start.params), "opacity": dict(self.start.opacity)}
        for (name, key), changes in tracks.items():
            first = getattr(self.start, name) if key is None else getattr(self.start, name).get(key, 1.0 if name == "opacity" else changes[0][2])
            value = _along(first, changes, time, whole=name == "params")
            if key is None:
                values[name] = value
            else:
                values[name][key] = value
        return replace(self.start, **values)

    def key_times(self) -> list[float]:
        """Return the times a value starts or stops changing, with the shot's start and end."""
        tracks, clock = self._tracks()
        times = {0.0, clock, self.seconds()}
        for segment_end in _running_total(segment.seconds for segment in self.segments):
            times.add(segment_end)
        for changes in tracks.values():
            for start, end, _, _ in changes:
                times.update((start, end))
        return sorted(times)

    def keys(self) -> list[State]:
        """Return the state at each of `key_times`. Every value is at its extremes among these."""
        return [self.at(time) for time in self.key_times()]

    def states(self) -> list[State]:
        """Return the state of every frame, in order."""
        return [self.at((index + 1) / self.fps) for index in range(max(1, round(self.seconds() * self.fps)))]


def _running_total(values):
    total = 0.0
    for value in values:
        total += value
        yield total


def _along(first, changes, time, whole=False):
    """Return a value at `time`: `first`, then through each of `changes` already begun.

    A change starts from wherever the value is when it begins, so one may cut another short.
    `whole` keeps the value a whole number between whole-number ends.
    """
    value = first
    for index, (start, end, target, ease) in enumerate(changes):
        if time < start:
            break
        if time >= end or not isinstance(target, (int, float)):
            value = target
            continue
        began = _along(first, changes[:index], start, whole)
        value = began + (target - began) * EASES[ease]((time - start) / (end - start))
        if whole and isinstance(began, int) and isinstance(target, int):
            value = round(value)
    return value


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
