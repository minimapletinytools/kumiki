"""Assembly: how a joint comes apart, and the plan a frame is taken apart by.

A joint says how it can come apart (a JointAssembly). A frame says which members leave, in what
order (a list of AssemblyStage, in disassembly order). The solver works out each stage's motions from the
joints at every build, and reports a stage that cannot be done; it stores no vectors.

The design is in docs/internal/agent-generated/assembly-plan.md.

This module knows nothing of timbers: it works on AssemblyMember and AssemblyJoint records, and
depends only on kumiki.rule. ``solve_frame_assembly`` in timber.py turns a Frame into them.

The solver trusts what the joints declare and checks no collisions. Its first version handles
slides and turns about a fixed axis: a move that does both at once is skipped with a warning.
"""

import math
from collections import deque
from dataclasses import dataclass, field, replace
from enum import Enum
from typing import (
    Any, Callable, Dict, FrozenSet, Hashable, Iterable, List, Mapping, Optional, Protocol, Sequence, Set, Tuple, Union,
)

from kumiki.rule import (
    Direction3D,
    Matrix,
    Numeric,
    V3,
    create_v3,
    giraffe_evalf,
    safe_normalize_vector,
)


# Two unit directions are the same when their dot product is at least 1 less this.
_PARALLEL_DOT_TOLERANCE = 1e-6
# Lengths below this are zero.
_ZERO_EPSILON = 1e-9
# Two turn axes further apart than this are different axes.
_SAME_AXIS_TOLERANCE = 1e-6
# The longest list of slides searched for one unit.
_MAX_SLIDES = 6


# ============================================================================
# Flat freedoms: what a joint's cut function authors for a simple joint
# ============================================================================


@dataclass(frozen=True)
class TranslationDof:
    """One half-interval translational DOF, in GLOBAL space.

    The member may travel from 0 along ``direction``; after ``freed_after`` of
    travel the joint no longer constrains it. Full (bidirectional) intervals
    are expressed as two opposite half DOFs.
    """

    direction: Direction3D
    freed_after: Numeric


@dataclass(frozen=True)
class RotationDof:
    """One half-interval rotational DOF, in GLOBAL space: right-handed about
    the axis, freed after ``freed_after_angle`` radians. With None the joint
    permits the rotation but is never freed by it."""

    axis_position: V3
    axis_direction: Direction3D
    freed_after_angle: Optional[Numeric]


@dataclass(frozen=True)
class AssemblyFreedom:
    """The ways ONE member can leave ONE joint in a single move, as the cut function sees them.

    A joint that needs more than one move to come apart authors a StatedAssembly instead.
    """

    translations: Tuple[TranslationDof, ...] = ()
    rotations: Tuple[RotationDof, ...] = ()

    @staticmethod
    def translation(direction: Direction3D, freed_after: Numeric) -> "AssemblyFreedom":
        """A single half-interval translational freedom along ``direction``."""
        return AssemblyFreedom(
            translations=(TranslationDof(direction=safe_normalize_vector(direction), freed_after=freed_after),),
        )

    @staticmethod
    def bidirectional_translation(direction: Direction3D, freed_after: Numeric) -> "AssemblyFreedom":
        """A full-interval translational freedom: two opposite half DOFs."""
        unit = safe_normalize_vector(direction)
        return AssemblyFreedom(
            translations=(
                TranslationDof(direction=unit, freed_after=freed_after),
                TranslationDof(direction=-unit, freed_after=freed_after),
            ),
        )

    @staticmethod
    def combine(f1: "AssemblyFreedom", f2: "AssemblyFreedom") -> "AssemblyFreedom":
        """Union of the DOFs of two freedoms (a member that can escape either way)."""
        return AssemblyFreedom(
            translations=f1.translations + f2.translations,
            rotations=f1.rotations + f2.rotations,
        )


@dataclass(frozen=True, order=True)
class Ordering:
    """Where a member comes in its joint's own sequence: a smaller ``suborder`` leaves first.

    Locking accessories are authored at -1, so they are out before the members slide at 0.
    ``order`` is unused: the order members leave a frame in is its assembly plan's.
    """

    order: int = 0
    suborder: int = 0


# ============================================================================
# Joint assembly: how one joint comes apart
# ============================================================================


@dataclass(frozen=True)
class AssemblyMotion:
    """One degree of freedom: a screw about an axis, in the reference member's local frame.

    At full travel the mover has gone ``slide`` along the axis and ``turn`` radians about it.
    A slide has no turn, a turn no slide. Full travel is where the joint is asked again.
    """

    axis_direction: Direction3D
    slide: Numeric = 0
    turn: Numeric = 0
    # A point on the axis. Unused by a slide.
    axis_position: Optional[V3] = None

    @staticmethod
    def slide_along(direction: Direction3D, distance: Numeric) -> "AssemblyMotion":
        return AssemblyMotion(axis_direction=safe_normalize_vector(direction), slide=distance)

    @staticmethod
    def turn_about(position: V3, direction: Direction3D, angle: Numeric) -> "AssemblyMotion":
        return AssemblyMotion(axis_direction=safe_normalize_vector(direction), turn=angle, axis_position=position)

    @staticmethod
    def screw(position: V3, direction: Direction3D, distance: Numeric, angle: Numeric) -> "AssemblyMotion":
        return AssemblyMotion(axis_direction=safe_normalize_vector(direction), slide=distance, turn=angle,
                      axis_position=position)


@dataclass(frozen=True)
class AssemblyMove:
    """One member moving against the rest of its joint.

    Attributes:
        mover: The joint's own key for the member that moves.
        axes: The motions the move spans. Exactly one for now; several will mean any combination.
        leaves: At full travel the mover is out of the joint.
        runs_free: The mover may go any amount this way and the joint stays as it is. The motion's
            amounts then give only its sense.
        token: The joint's own note of which move this is. The solver passes it back untouched.
    """

    mover: str
    axes: Tuple[AssemblyMotion, ...]
    leaves: bool = False
    token: Hashable = None
    runs_free: bool = False

    def __post_init__(self) -> None:
        if len(self.axes) != 1:
            raise NotImplementedError("a move with several axes is not supported yet: give it exactly one AssemblyMotion")


State = Hashable


class JointAssembly(Protocol):
    """How one joint comes apart. The solver holds a state per joint and asks again after every move."""

    @property
    def reference(self) -> str:
        """The joint's key for the member whose local frame the motions are in."""
        ...

    def start(self) -> State:
        ...

    def moves_at(self, state: State) -> Sequence[AssemblyMove]:
        ...

    def after(self, state: State, move: AssemblyMove) -> State:
        """Return the state reached by taking `move`, one of moves_at(state), to full travel."""
        ...


@dataclass(frozen=True)
class FreedomAssembly:
    """The flat freedoms of a joint's members as a JointAssembly: each member leaves in one move,
    the members of the smallest suborder still in the joint first. Its state is who has left."""

    reference: str
    # Per member key, its ways out, in the reference's local frame.
    freedoms: Mapping[str, Tuple[AssemblyMotion, ...]]
    suborders: Mapping[str, int] = field(default_factory=dict)
    # Per member key, the ways it may move without leaving: any amount, and the joint is unchanged.
    permitted: Mapping[str, Tuple[AssemblyMotion, ...]] = field(default_factory=dict)

    def start(self) -> State:
        return frozenset()

    def moves_at(self, state: State) -> Sequence[AssemblyMove]:
        assert isinstance(state, frozenset)
        waiting = [key for key in {**self.freedoms, **self.permitted}
                   if key not in state and (self.freedoms.get(key) or self.permitted.get(key))]
        if not waiting:
            return ()
        first = min(self.suborders.get(key, 0) for key in waiting)
        now = [key for key in waiting if self.suborders.get(key, 0) == first]
        return tuple(
            [AssemblyMove(mover=key, axes=(motion,), leaves=True) for key in now for motion in self.freedoms.get(key, ())]
            + [AssemblyMove(mover=key, axes=(motion,), runs_free=True) for key in now for motion in self.permitted.get(key, ())]
        )

    def after(self, state: State, move: AssemblyMove) -> State:
        assert isinstance(state, frozenset)
        return state | {move.mover} if move.leaves else state


@dataclass(frozen=True)
class StatedStep:
    """One row of a StatedAssembly: a one-axis move and the state it leads to."""

    mover: str
    motion: AssemblyMotion
    to: str
    leaves: bool = False


@dataclass(frozen=True)
class StatedAssembly:
    """A joint assembly written as a table: named states, each with the steps out of it.

    A state not in the table has no steps: it is where the joint is apart.
    """

    reference: str
    states: Mapping[str, Sequence[StatedStep]]
    start_state: str = "assembled"

    def __post_init__(self) -> None:
        if self.start_state not in self.states:
            raise ValueError(f"start state {self.start_state!r} is not one of the states {sorted(self.states)}")

    def start(self) -> State:
        return self.start_state

    def moves_at(self, state: State) -> Sequence[AssemblyMove]:
        assert isinstance(state, str)
        return tuple(
            AssemblyMove(mover=step.mover, axes=(step.motion,), leaves=step.leaves, token=index)
            for index, step in enumerate(self.states.get(state, ()))
        )

    def after(self, state: State, move: AssemblyMove) -> State:
        assert isinstance(state, str) and isinstance(move.token, int)
        return self.states[state][move.token].to


# ============================================================================
# What the solver is given
# ============================================================================


@dataclass(frozen=True)
class AssemblyMember:
    """One body that can move: a timber or an accessory.

    Attributes:
        key: Handle used by joints and movements. The Frame adapter uses ticket.kumiki_id.
        name: What a stage selects it by, and what messages call it. The adapter uses the ticket path.
        position: Its middle, for re-centring a stage with nothing to push against.
        is_accessory: Accessories are not staged: they leave when a joint offers them.
        tags: Names a stage can select it by.
        size: Its volume. The largest member stays when a proposed stage could take them all.
        orientation: Its local axes in world space, as columns. None is the identity.
        origin: Where its local frame sits in world space. None is the world's origin.
        rides_with: The member it moves with, for an accessory its joint says nothing about.
    """

    key: int
    name: str
    position: V3
    is_accessory: bool = False
    tags: Tuple[str, ...] = ()
    size: Numeric = 0
    orientation: Optional[Matrix] = None
    rides_with: Optional[int] = None
    origin: Optional[V3] = None


@dataclass(frozen=True)
class AssemblyJoint:
    """One joint: its own keys for its members, and how it comes apart.

    A joint with no assembly holds nothing: its members part freely, with a warning.
    """

    name: str
    members: Mapping[str, int]
    assembly: Optional[JointAssembly] = None
    # Handle a stage names it by. The Frame adapter uses ticket.kumiki_id.
    key: Optional[int] = None


# ============================================================================
# The plan
# ============================================================================


# What a stage names a timber or a joint by: its key, an AssemblyMember or AssemblyJoint, or
# anything carrying the ticket the key comes from (a timber, a cut timber, a joint).
Reference = Any
# One reference, or references nested in lists to any depth.
References = Any


def reference_key(reference: Reference) -> int:
    """Return the key `reference` stands for."""
    if isinstance(reference, int) and not isinstance(reference, bool):
        return reference
    if isinstance(reference, (AssemblyMember, AssemblyJoint)):
        if reference.key is None:
            raise ValueError(f"{reference.name!r} has no key to be named by")
        return reference.key
    for holder in (reference, getattr(reference, "timber", None)):
        ticket = getattr(holder, "ticket", None)
        if ticket is not None and hasattr(ticket, "kumiki_id"):
            return int(ticket.kumiki_id)
    if isinstance(reference, str):
        raise TypeError(f"{reference!r} is a name, not a reference: look it up first, for example with "
                        "frame.timbers_matching or frame.joints_matching")
    raise TypeError(f"{reference!r} is not a reference to a timber or a joint")


def reference_keys(references: References) -> Tuple[int, ...]:
    """Return the keys of `references`, flattened, in order, each once."""
    found: List[int] = []

    def walk(one: References) -> None:
        if isinstance(one, (list, tuple, set, frozenset)) or (
                isinstance(one, Iterable) and not isinstance(one, str) and not hasattr(one, "ticket")):
            for inner in one:
                walk(inner)
        else:
            key = reference_key(one)
            if key not in found:
                found.append(key)

    walk(references)
    return tuple(found)


class AssemblyOverride(Enum):
    """How far moves written by hand are checked against the joints holding the unit.

    GUIDE: every joint must allow each move. The moves only choose the way.
    PERSUADE: the joints named are not asked, as if the moves were their freedoms, and are
        parted afterwards. Every other joint must allow each move.
    UNCHECKED: no joint is asked. The unit goes as written and is out of every joint.
    """

    GUIDE = "guide"
    PERSUADE = "persuade"
    UNCHECKED = "unchecked"


def _check_override(what: str, moves: Sequence[AssemblyMotion], override: AssemblyOverride, joints: Sequence[str]) -> None:
    if override is not AssemblyOverride.GUIDE and not moves:
        raise ValueError(f"{what}: override {override.name} needs moves to take")
    if (override is AssemblyOverride.PERSUADE) != bool(reference_keys(joints)):
        raise ValueError(f"{what}: joints are given with override PERSUADE, and only with it")


@dataclass(frozen=True)
class AssemblyUnit:
    """One rigid set of timbers in a stage's `members`, which may have its own moves written by hand.

    Attributes:
        members: The timbers of the unit.
        moves: Its slides and turns in order, in world space. Empty: the stage's, or solved.
            A slide of no distance goes as far as the joints ask.
        override: How far `moves` are checked.
        joints: The joints PERSUADE does not ask.
        min_travel: The least its last slide goes, in place of the stage's. The unit is then left
            out of the stage's `uniform` stretch.
    """

    members: References
    moves: Sequence[AssemblyMotion] = ()
    override: AssemblyOverride = AssemblyOverride.GUIDE
    joints: References = ()
    min_travel: Optional[Numeric] = None

    def __post_init__(self) -> None:
        if not reference_keys(self.members):
            raise ValueError("AssemblyUnit: no timber is given")
        _check_override("AssemblyUnit", self.moves, self.override, self.joints)


@dataclass(frozen=True)
class AssemblyStage:
    """The timbers that leave together, in one step of taking a frame apart.

    Attributes:
        name: Shown on the timeline and in messages.
        members: The timbers that leave. Each leaves on its own, unless it is in an AssemblyUnit:
            a set that leaves as one rigid whole, staying joined within.
        moves: Slides and turns written by hand, in world space, taken by every unit in place of
            solved ones. A slide of no distance goes as far as the joints ask.
        override: How far `moves` are checked.
        joints: The joints PERSUADE does not ask.
        uniform: Stretch every unit's last slide to the longest in the stage.
        min_travel: The least each unit's last slide goes, when that is further than its joints
            need: room to see the stage apart. Each unit goes its own solved way.

    Timbers and joints are given by reference: the timbers and joints themselves, or lists of them.
    A stage takes those of its timbers that are still joined to something. One that left on its
    own is done; one that left in a unit can be taken out of that unit by a later stage.
    """

    name: str
    members: References = ()
    moves: Sequence[AssemblyMotion] = ()
    override: AssemblyOverride = AssemblyOverride.GUIDE
    joints: References = ()
    uniform: bool = True
    min_travel: Optional[Numeric] = None

    def __post_init__(self) -> None:
        if not self.member_keys():
            raise ValueError(f"AssemblyStage {self.name!r}: no timber is given")
        _check_override(f"AssemblyStage {self.name!r}", self.moves, self.override, self.joints)

    def units(self) -> List[AssemblyUnit]:
        """Return the AssemblyUnits among `members`, in order."""
        found: List[AssemblyUnit] = []

        def walk(one: References) -> None:
            if isinstance(one, AssemblyUnit):
                found.append(one)
            elif isinstance(one, (list, tuple)):
                for inner in one:
                    walk(inner)

        walk(self.members)
        return found

    def single_keys(self) -> Tuple[int, ...]:
        """Return the keys of the timbers that leave on their own."""
        singles: List[Reference] = []

        def walk(one: References) -> None:
            if isinstance(one, (list, tuple)):
                for inner in one:
                    walk(inner)
            elif not isinstance(one, AssemblyUnit):
                singles.append(one)

        walk(self.members)
        return reference_keys(singles)

    def unit_keys(self) -> List[Tuple[int, ...]]:
        """Return the keys of each AssemblyUnit, in order."""
        return [reference_keys(unit.members) for unit in self.units()]

    def member_keys(self) -> Tuple[int, ...]:
        """Return the keys of every timber the stage names."""
        return reference_keys([self.unit_keys(), self.single_keys()])

    def joint_keys(self) -> Tuple[int, ...]:
        """Return the keys of every joint the stage or one of its units names."""
        return reference_keys([self.joints, [unit.joints for unit in self.units()]])


# ============================================================================
# What the solver returns
# ============================================================================


@dataclass(frozen=True)
class MemberRotation:
    """A right-handed turn by ``angle`` radians about an axis in world space."""

    axis_position: V3
    axis_direction: Direction3D
    angle: Numeric


@dataclass(frozen=True)
class MemberMovement:
    """One member's movement within one step.

    ``exact`` movements must not be scaled: they are part of how a joint comes apart. The others
    may be stretched by a consumer's spacing multiplier. A turn has ``rotation`` set and no distance.
    """

    member_key: int
    direction: Direction3D
    distance: Numeric
    exact: bool = False
    # Read by consumers written for the earlier solver: nothing is dragged.
    dragged: bool = False
    rotation: Optional[MemberRotation] = None


@dataclass(frozen=True)
class AssemblyStep:
    """Movements that happen together. ``stage`` is the index of the stage in the plan;
    ``substep`` (1-based) counts the steps within it."""

    stage: int
    name: str
    substep: int
    movements: Tuple[MemberMovement, ...]

    @property
    def ordering(self) -> Ordering:
        """The stage as the earlier solver's (order, suborder), for consumers written for it."""
        return Ordering(self.stage + 1, 0)


@dataclass(frozen=True)
class AssemblyProblem:
    """A stage, or part of one, that cannot be done as written."""

    stage: Optional[str]
    message: str
    diagnostics: Tuple[str, ...] = ()

    @property
    def ordering(self) -> Ordering:
        """For consumers written for the earlier solver, which named a failure by its order."""
        return Ordering()


@dataclass(frozen=True)
class UnitResult:
    """What one unit of a stage does: its slides in order, or why it cannot leave.

    A turn is listed in ``turns`` as (point on the axis, axis, radians). A timber that only moves
    to let another leave is listed as a unit of its own.
    """

    members: Tuple[str, ...]
    slides: Tuple[Tuple[Direction3D, Numeric], ...]
    problem: Optional[AssemblyProblem] = None
    turns: Tuple[Tuple[V3, Direction3D, Numeric], ...] = ()


@dataclass(frozen=True)
class AssemblySolution:
    """A frame's disassembly. ``stages`` is the plan it was solved from; ``proposed`` says the
    plan was worked out because the frame had none."""

    steps: Tuple[AssemblyStep, ...]
    warnings: Tuple[str, ...] = ()
    problems: Tuple[AssemblyProblem, ...] = ()
    stages: Tuple[AssemblyStage, ...] = ()
    proposed: bool = False

    @property
    def failure(self) -> Optional[AssemblyProblem]:
        return self.problems[0] if self.problems else None


# ============================================================================
# Float helpers: the solver runs on plain floats
# ============================================================================


_Float3 = Tuple[float, float, float]


def _number(value) -> float:
    return float(giraffe_evalf(value))


def _float3(vec) -> _Float3:
    return (_number(vec[0]), _number(vec[1]), _number(vec[2]))


def _dot3(a: _Float3, b: _Float3) -> float:
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _add3(a: _Float3, b: _Float3) -> _Float3:
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def _scale3(a: _Float3, s: float) -> _Float3:
    return (a[0] * s, a[1] * s, a[2] * s)


def _norm3(a: _Float3) -> float:
    return math.sqrt(_dot3(a, a))


def _same_direction(a: _Float3, b: _Float3) -> bool:
    return _dot3(a, b) >= 1.0 - _PARALLEL_DOT_TOLERANCE


def _cross3(a: _Float3, b: _Float3) -> _Float3:
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _same_motion(a: _Float3, a_pivot: Optional[_Float3], b: _Float3, b_pivot: Optional[_Float3]) -> bool:
    """Two slides the same way, or two turns the same way about the same line."""
    if not _same_direction(a, b) or (a_pivot is None) != (b_pivot is None):
        return False
    if a_pivot is None or b_pivot is None:
        return True
    return _norm3(_cross3(_add3(a_pivot, _scale3(b_pivot, -1.0)), a)) < _SAME_AXIS_TOLERANCE


# How far a member has been moved from where it was built: (rotation rows, translation).
_Rows = Tuple[_Float3, _Float3, _Float3]
_Pose = Tuple[_Rows, _Float3]
_NO_TURN: _Rows = ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))
_UNMOVED: _Pose = (_NO_TURN, (0.0, 0.0, 0.0))


def _rotate3(rows: _Rows, v: _Float3) -> _Float3:
    return (_dot3(rows[0], v), _dot3(rows[1], v), _dot3(rows[2], v))


def _leg_pose(direction: _Float3, amount: float, pivot: Optional[_Float3]) -> _Pose:
    """The pose change of one leg: a slide by `amount`, or a turn of `amount` radians about `pivot`."""
    if pivot is None:
        return (_NO_TURN, _scale3(direction, amount))
    x, y, z = direction
    c, s = math.cos(amount), math.sin(amount)
    k = 1.0 - c
    rows: _Rows = ((c + x * x * k, x * y * k - z * s, x * z * k + y * s),
                   (y * x * k + z * s, c + y * y * k, y * z * k - x * s),
                   (z * x * k - y * s, z * y * k + x * s, c + z * z * k))
    return (rows, _add3(pivot, _scale3(_rotate3(rows, pivot), -1.0)))


def _then(first: _Pose, second: _Pose) -> _Pose:
    """The pose after `first` and then `second`."""
    columns = tuple((first[0][0][c], first[0][1][c], first[0][2][c]) for c in range(3))
    rows = tuple(tuple(_dot3(second[0][r], columns[c]) for c in range(3)) for r in range(3))
    return (rows, _add3(_rotate3(second[0], first[1]), second[1]))  # type: ignore[return-value]


def _way_text(direction: _Float3, amount: float, pivot: Optional[_Float3]) -> str:
    if pivot is None:
        return f"{_direction_text(direction)} by {amount:.4g}"
    return f"a turn about {_direction_text(direction)} through {_direction_text(pivot)} by {math.degrees(amount):.4g} degrees"


def _direction_text(direction: _Float3) -> str:
    return "(" + ", ".join(f"{0.0 if abs(x) < 5e-4 else x:.3g}" for x in direction) + ")"


# ============================================================================
# The solver
# ============================================================================


# A joint as the search sees it: its state, and the keys of members out of it.
_Sim = Tuple[State, FrozenSet[str]]
# A way a joint offers a unit, in world space: direction, amount, the move, a point on the axis, and
# which of the joint's moves it is. With no point it is a slide of `amount`; with one, a turn of
# `amount` radians about that line.
_Offer = Tuple[_Float3, float, AssemblyMove, Optional[_Float3], int]


@dataclass(frozen=True)
class _Partway:
    """A joint part way along one of its slides: the state it set out from, which of that state's
    moves, and how far along. Stands in a _Sim where the state does. Only that slide goes on."""

    state: State
    index: int
    travelled: float


def _moves_at(assembly: JointAssembly, state: Any) -> List[Tuple[int, AssemblyMove]]:
    """Return the joint's moves now, each with its place among its state's moves."""
    if not isinstance(state, _Partway):
        return list(enumerate(assembly.moves_at(state)))
    move = assembly.moves_at(state.state)[state.index]
    motion = move.axes[0]
    slide = _number(motion.slide)
    left = math.copysign(max(abs(slide) - state.travelled, 0.0), slide)
    return [(state.index, replace(move, axes=(replace(motion, slide=left),)))]


def _after(assembly: JointAssembly, state: Any, move: AssemblyMove) -> State:
    """Return the joint's state once `move` is made in full."""
    if isinstance(state, _Partway):
        return assembly.after(state.state, assembly.moves_at(state.state)[state.index])
    return assembly.after(state, move)
# One leg of a path: direction, amount, exact, and the point on the axis of a turn.
_Leg = Tuple[_Float3, float, bool, Optional[_Float3]]


class _World:
    """The frame part way through being taken apart."""

    def __init__(self, members: Sequence[AssemblyMember], joints: Sequence[AssemblyJoint]) -> None:
        self.members: Dict[int, AssemblyMember] = {member.key: member for member in members}
        self.joints: List[AssemblyJoint] = list(joints)
        self.sims: List[_Sim] = [
            (joint.assembly.start() if joint.assembly is not None else None, frozenset()) for joint in joints
        ]
        # Accessories that have been popped out of their joints.
        self.gone: Set[int] = set()
        self.joints_of: Dict[int, List[int]] = {}
        for index, joint in enumerate(joints):
            for key in set(joint.members.values()):
                self.joints_of.setdefault(key, []).append(index)
        self.axes: Dict[int, Optional[Tuple[_Float3, _Float3, _Float3]]] = {}
        for member in members:
            if member.orientation is None:
                self.axes[member.key] = None
            else:
                rows = [[_number(member.orientation[r, c]) for c in range(3)] for r in range(3)]
                self.axes[member.key] = (
                    (rows[0][0], rows[0][1], rows[0][2]),
                    (rows[1][0], rows[1][1], rows[1][2]),
                    (rows[2][0], rows[2][1], rows[2][2]),
                )
        self.origins: Dict[int, _Float3] = {
            member.key: _float3(member.origin) for member in members if member.origin is not None
        }
        # How far each member has been moved. Absent is unmoved.
        self.poses: Dict[int, _Pose] = {}
        self.warnings: List[str] = []
        self._warned: Set[str] = set()
        # Units whose hand-written moves have been made, and did not free them.
        self.written_done: Set[FrozenSet[int]] = set()

    def clone(self) -> "_World":
        other = object.__new__(_World)
        other.members, other.joints, other.joints_of, other.axes = self.members, self.joints, self.joints_of, self.axes
        other.origins = self.origins
        other.sims = list(self.sims)
        other.gone = set(self.gone)
        other.poses = dict(self.poses)
        other.written_done = set(self.written_done)
        # A warning is about the frame, so one raised while trying something still counts.
        other.warnings, other._warned = self.warnings, self._warned
        return other

    def groups(self) -> List[FrozenSet[int]]:
        """Return the members in groups that share no joint with each other."""
        group: Dict[int, Set[int]] = {key: {key} for key in self.members}
        for joint in self.joints:
            keys = [key for key in joint.members.values() if key in group]
            for key in keys[1:]:
                first, other = group[keys[0]], group[key]
                if first is not other:
                    first |= other
                    for moved in other:
                        group[moved] = first
        return [frozenset(one) for one in {id(one): one for one in group.values()}.values()]

    def displace(self, unit: FrozenSet[int], legs: Sequence[_Leg]) -> None:
        """Record that `unit` has moved by `legs`."""
        for direction, amount, _, pivot in legs:
            step = _leg_pose(direction, amount, pivot)
            for member in unit:
                self.poses[member] = _then(self.poses.get(member, _UNMOVED), step)

    def warn_once(self, message: str) -> None:
        if message not in self._warned:
            self._warned.add(message)
            self.warnings.append(message)

    def placed(self, joint: AssemblyJoint, motion: AssemblyMotion, unit: FrozenSet[int],
               moved: Optional[_Pose]) -> Tuple[_Float3, Optional[_Float3]]:
        """Return a motion's axis in world space, and a point on it for a turn.

        The motion is in the joint's reference member's local frame, so it goes where that member
        has gone: `moved` is how far `unit` has moved in the search, on top of the world's poses.
        """
        assert joint.assembly is not None
        reference = joint.members[joint.assembly.reference]
        axes = self.axes.get(reference) or _NO_TURN
        pose = self.poses.get(reference, _UNMOVED)
        if moved is not None and reference in unit:
            pose = _then(pose, moved)
        direction = _rotate3(pose[0], _rotate3(axes, _float3(motion.axis_direction)))
        if motion.axis_position is None:
            return direction, None
        built = _add3(self.origins.get(reference, (0.0, 0.0, 0.0)), _rotate3(axes, _float3(motion.axis_position)))
        return direction, _add3(_rotate3(pose[0], built), pose[1])

    def active(self, joint_index: int, left: FrozenSet[str], gone: Set[int]) -> Set[int]:
        """Return the members still in the joint, `gone` being those that have left the frame."""
        joint = self.joints[joint_index]
        return {member for key, member in joint.members.items() if key not in left and member not in gone}

    def holds(self, joint_index: int, sim: _Sim, unit: FrozenSet[int], gone: Set[int]) -> bool:
        """Return whether the joint still holds `unit` to something outside it."""
        joint = self.joints[joint_index]
        if joint.assembly is None:
            return False
        active = self.active(joint_index, sim[1], gone)
        return bool(active & unit) and bool(active - unit)

    def offers(self, joint_index: int, sim: _Sim, unit: FrozenSet[int], gone: Set[int],
               moved: Optional[_Pose] = None) -> List[_Offer]:
        """Return the ways the joint allows `unit` to move, each as the unit's own motion in world space."""
        joint = self.joints[joint_index]
        assembly = joint.assembly
        assert assembly is not None
        active = self.active(joint_index, sim[1], gone)
        found: List[_Offer] = []
        for at, move in _moves_at(assembly, sim[0]):
            mover = joint.members.get(move.mover)
            if mover is None or move.mover in sim[1] or mover in gone:
                continue
            motion = move.axes[0]
            slide, turn = _number(motion.slide), _number(motion.turn)
            turns = abs(turn) > _ZERO_EPSILON
            if turns and (abs(slide) > _ZERO_EPSILON or motion.axis_position is None):
                self.warn_once(f"joint '{joint.name}': a move that turns and slides at once, or turns about no "
                               "point, is not supported yet, and was skipped")
                continue
            direction, pivot = self.placed(joint, motion, unit, moved)
            amount = slide
            if turns:
                amount = abs(turn)
                if turn < 0:
                    direction = _scale3(direction, -1.0)
            else:
                pivot = None
            rest = active - {mover}
            if mover in unit and not rest & unit:
                found.append((direction, amount, move, pivot, at))
            elif mover not in unit and rest and rest <= unit and not self.members[mover].is_accessory:
                # The unit moving the other way is the same parting.
                found.append((_scale3(direction, -1.0), amount, move, pivot, at))
        return found

    def pops(self, joint_index: int, sim: _Sim, unit: FrozenSet[int], gone: Set[int],
             moved: Optional[_Pose] = None) -> List[Tuple[int, _Float3, float, AssemblyMove]]:
        """Return the accessories the joint lets leave now: (member, world direction, distance, move)."""
        joint = self.joints[joint_index]
        assembly = joint.assembly
        assert assembly is not None
        found = []
        for _, move in _moves_at(assembly, sim[0]):
            mover = joint.members.get(move.mover)
            if mover is None or move.mover in sim[1] or mover in gone or mover in unit:
                continue
            motion = move.axes[0]
            if not self.members[mover].is_accessory or not move.leaves or abs(_number(motion.turn)) > _ZERO_EPSILON:
                continue
            found.append((mover, self.placed(joint, motion, unit, moved)[0], _number(motion.slide), move))
        return found


@dataclass
class _Path:
    """How one unit leaves: the accessories popped for it, then its slides and turns."""

    unit: FrozenSet[int]
    pops: List[Tuple[int, _Float3, float]]
    slides: List[_Leg]
    problem: Optional[AssemblyProblem] = None
    # Units that move at once in one solved motion share a gang: their slides keep their ratio.
    gang: Optional[int] = None


def _held_joints(world: _World, unit: FrozenSet[int]) -> List[int]:
    indices = sorted({index for member in unit for index in world.joints_of.get(member, ())})
    return [index for index in indices if world.holds(index, world.sims[index], unit, world.gone)]


def _pop_all(world: _World, held: Sequence[int], sims: Dict[int, _Sim], unit: FrozenSet[int],
             popped: List[Tuple[int, _Float3, float]], gone: Set[int], moved: Optional[_Pose] = None) -> None:
    """Take every accessory the held joints let leave, until none is offered. Changes its arguments."""
    progressed = True
    while progressed:
        progressed = False
        for index in held:
            for member, direction, distance, move in world.pops(index, sims[index], unit, gone, moved):
                assembly = world.joints[index].assembly
                assert assembly is not None
                state, left = sims[index]
                sims[index] = (_after(assembly, state, move), left | {move.mover})
                popped.append((member, direction, distance))
                gone.add(member)
                progressed = True
                break


def _try_motion(world: _World, held: Sequence[int], sims: Dict[int, _Sim], unit: FrozenSet[int], gone: Set[int],
                direction: _Float3, pivot: Optional[_Float3] = None, moved: Optional[_Pose] = None,
                at_most: Optional[float] = None,
                ) -> Tuple[Optional[Tuple[float, bool, Dict[int, _Sim]]], Optional[int]]:
    """Slide `unit` along `direction`, or turn it about the line through `pivot`, as far as its joints ask.

    A slide goes to the first place a joint's step ends without the unit leaving it, or else as far
    as the joint asking most, and no further than `at_most`. A joint asking for more than that is
    left part way along its slide.

    Returns ((amount, exact, the joints afterwards), None), or (None, the joint that forbids it).
    """
    taken: List[Tuple[int, float, AssemblyMove, int]] = []
    for index in held:
        if not world.holds(index, sims[index], unit, gone):
            continue
        matches = [offer for offer in world.offers(index, sims[index], unit, gone, moved)
                   if _same_motion(offer[0], offer[3], direction, pivot)]
        if not matches:
            return None, index
        # One that changes the joint before one that only lets the unit pass.
        match = min(matches, key=lambda offer: offer[2].runs_free)
        taken.append((index, match[1], match[2], match[4]))
    if not taken:
        return None, None
    asked = [(index, needed, move) for index, needed, move, _ in taken if not move.runs_free]
    if not asked:
        # Every joint lets it pass and none is changed by it.
        return None, taken[0][0]
    stops = [needed for _, needed, move in asked if not move.leaves]
    amount = min(stops) if stops else max(needed for _, needed, _ in asked)
    tolerance = 1e-9 + 1e-6 * abs(amount)
    stopped = bool(stops)
    if pivot is None and at_most is not None and at_most < amount - tolerance:
        amount, stopped = at_most, True
    if pivot is not None:
        # A turn is not stopped part way: every joint must ask for the same one.
        blocker = next((index for index, needed, move in asked
                        if (not move.leaves and abs(needed - amount) > tolerance)
                        or (move.leaves and needed > amount + tolerance)), None)
        if blocker is not None:
            return None, blocker
    after = dict(sims)
    for index, needed, move, at in taken:
        assembly = world.joints[index].assembly
        assert assembly is not None
        state, left = sims[index]
        if move.runs_free or needed <= amount + tolerance:
            after[index] = (_after(assembly, state, move), left | {move.mover} if move.leaves else left)
        else:
            base, gone_so_far = (state.state, state.travelled) if isinstance(state, _Partway) else (state, 0.0)
            after[index] = (_Partway(base, at, gone_so_far + amount), left)
    return (amount, stopped, after), None


def _describe_block(world: _World, held: Sequence[int], sims: Dict[int, _Sim], unit: FrozenSet[int], gone: Set[int],
                    stage_of: Mapping[int, str]) -> Tuple[str, ...]:
    """Say, for each joint still holding the unit, what is on its other side and which ways it allows."""
    lines = []
    for index in held:
        if not world.holds(index, sims[index], unit, gone):
            continue
        others = sorted(
            world.members[member].name + (f" (stage '{stage_of[member]}')" if member in stage_of else " (in no later stage)")
            for member in world.active(index, sims[index][1], gone) - unit
            if not world.members[member].is_accessory
        )
        ways = sorted({_way_text(direction, amount, pivot) + (" (any amount, and it stays joined)" if move.runs_free else "")
                       for direction, amount, move, pivot, _ in world.offers(index, sims[index], unit, gone)})
        lines.append(f"joint '{world.joints[index].name}' with {', '.join(others) or 'an accessory'}: allows "
                     + ("; ".join(ways) if ways else "no move"))
    return tuple(lines)


def _written(world: _World, stage: AssemblyStage, unit: FrozenSet[int],
             ) -> Tuple[Sequence[AssemblyMotion], AssemblyOverride, Tuple[int, ...]]:
    """Return the moves written by hand for `unit`, if still to be made: its own AssemblyUnit's, or
    else the stage's."""
    if unit in world.written_done:
        return (), AssemblyOverride.GUIDE, ()
    for entry in stage.units():
        if entry.moves and unit.intersection(reference_keys(entry.members)):
            return entry.moves, entry.override, reference_keys(entry.joints)
    return stage.moves, stage.override, reference_keys(stage.joints)


def _has_written(stage: AssemblyStage) -> bool:
    return bool(stage.moves) or any(entry.moves for entry in stage.units())


def _solve_unit(world: _World, unit: FrozenSet[int], stage: AssemblyStage, stage_of: Mapping[int, str],
                trial: bool = False, stay: bool = False) -> _Path:
    """Find how `unit` leaves everything that stays, and take it out of `world`, solved or not.

    Moves written by hand are made first, and the rest of the way out is found from there. A
    `trial` only finds the path: `world` is untouched. With `stay`, a unit its written moves do not
    free makes them and stays in `world`, to be solved on from there.
    """
    names = ", ".join(sorted(world.members[member].name for member in unit))
    held = _held_joints(world, unit)

    def finish(path: _Path, sims: Dict[int, _Sim], gone: Set[int]) -> _Path:
        """Record where the joints are left. A unit that is still held is taken out of those joints."""
        if trial:
            return path
        for index, (state, left) in sims.items():
            if world.holds(index, (state, left), unit, gone):
                joint = world.joints[index]
                left = left | {key for key, member in joint.members.items() if member in unit}
            world.sims[index] = (state, left)
        world.gone = gone
        world.displace(unit, path.slides)
        return path

    def stuck(problem: AssemblyProblem) -> _Path:
        return finish(_Path(unit, popped, [], problem), sims, gone)

    def free(sims: Dict[int, _Sim], gone: Set[int]) -> bool:
        return not any(world.holds(index, sims[index], unit, gone) for index in held)

    sims = {index: world.sims[index] for index in held}
    gone = set(world.gone)
    popped: List[Tuple[int, _Float3, float]] = []
    _pop_all(world, held, sims, unit, popped, gone)

    moves, override, named = _written(world, stage, unit)
    if moves:
        if override is AssemblyOverride.UNCHECKED:
            replaced = list(held)
        else:
            replaced = [index for index in held if world.holds(index, sims[index], unit, gone)
                        and world.joints[index].key in named]
            if named and not replaced:
                return stuck(AssemblyProblem(
                    stage.name, f"{names}: none of the joints given to replace holds it",
                    _describe_block(world, held, sims, unit, gone, stage_of)))
        checked = [index for index in held if index not in replaced]
        now, moved, legs = sims, None, []
        for motion in moves:
            slide, turn = _number(motion.slide), _number(motion.turn)
            turns = abs(turn) > _ZERO_EPSILON
            if turns and (abs(slide) > _ZERO_EPSILON or motion.axis_position is None):
                return stuck(AssemblyProblem(stage.name, f"{names}: a move that turns and slides at once, or turns "
                                             "about no point, is not supported yet"))
            direction = _float3(safe_normalize_vector(motion.axis_direction))
            pivot = _float3(motion.axis_position) if turns and motion.axis_position is not None else None
            given = abs(turn) if turns else slide
            if turns and turn < 0:
                direction = _scale3(direction, -1.0)
            result, blocker = _try_motion(world, checked, now, unit, gone, direction, pivot, moved,
                                          at_most=given if given > _ZERO_EPSILON else None)
            if result is None and blocker is not None:
                return stuck(AssemblyProblem(
                    stage.name, f"{names}: the move {_way_text(direction, given, pivot)} is not allowed by joint "
                    f"'{world.joints[blocker].name}'", _describe_block(world, held, now, unit, gone, stage_of)))
            amount, exact = given, False
            if result is not None:
                needed, exact, now = result
                # Short of what a joint asks is a stop part way; past where a joint stops it is not allowed.
                if exact and given > needed + 1e-9:
                    return stuck(AssemblyProblem(
                        stage.name, f"{names}: the move {_way_text(direction, given, pivot)} must go "
                        f"no further than {needed:.4g}"))
                amount = needed if exact else max(needed, given)
            if amount > _ZERO_EPSILON:
                legs.append((direction, amount, exact, pivot))
                moved = _then(moved or _UNMOVED, _leg_pose(direction, amount, pivot))
            _pop_all(world, held, now, unit, popped, gone, moved)
        # A joint that was not asked is parted by the moves.
        now = dict(now)
        for index in replaced:
            state, left = now[index]
            now[index] = (state, left | {key for key, member in world.joints[index].members.items() if member in unit})
        if free(now, gone):
            return finish(_Path(unit, popped, legs), now, gone)
        if stay:
            world.sims = [now.get(index, sim) for index, sim in enumerate(world.sims)]
            world.gone = gone
            world.displace(unit, legs)
            world.written_done.add(unit)
            return _Path(unit, popped, [(direction, amount, True, pivot) for direction, amount, _, pivot in legs])
        sims, written_legs, written_pose = now, legs, moved
    else:
        written_legs, written_pose = [], None

    # Breadth first over lists of slides and turns, shortest first.
    start: Tuple[Dict[int, _Sim], Set[int], List[Tuple[int, _Float3, float]], List[_Leg], Optional[_Pose]] = (
        sims, gone, popped, written_legs, written_pose)
    queue = deque([start])
    seen = {tuple(sims[index] for index in held)}
    while queue:
        now, now_gone, now_popped, legs, moved = queue.popleft()
        if free(now, now_gone):
            return finish(_Path(unit, now_popped, legs), now, now_gone)
        if len(legs) - len(written_legs) >= _MAX_SLIDES:
            continue
        ways: List[Tuple[_Float3, Optional[_Float3]]] = []
        for index in held:
            if world.holds(index, now[index], unit, now_gone):
                for direction, _, _, pivot, _ in world.offers(index, now[index], unit, now_gone, moved):
                    if not any(_same_motion(direction, pivot, *known) for known in ways):
                        ways.append((direction, pivot))
        for direction, pivot in ways:
            result, _ = _try_motion(world, held, now, unit, now_gone, direction, pivot, moved)
            if result is None:
                continue
            amount, exact, after = result
            after_moved = _then(moved or _UNMOVED, _leg_pose(direction, amount, pivot))
            after_gone, after_popped = set(now_gone), list(now_popped)
            _pop_all(world, held, after, unit, after_popped, after_gone, after_moved)
            key = tuple(after[index] for index in held)
            if key not in seen:
                seen.add(key)
                queue.append((after, after_gone, after_popped, legs + [(direction, amount, exact, pivot)], after_moved))
    problem = AssemblyProblem(stage.name, f"{names} cannot leave: no move is allowed by every joint holding it",
                              _describe_block(world, held, sims, unit, gone, stage_of))
    return stuck(problem)


# The most moves in a row made to let a unit go, and the most frames looked at in finding them.
_MAX_UNLOCKING_MOVES = 4
_MAX_UNLOCKING_SEARCHED = 200


def _unlocking_moves(world: _World, units: Sequence[FrozenSet[int]]) -> List[Tuple[FrozenSet[int], _Leg, _World]]:
    """Return each move a timber could make and stay joined: (what moves, the move, the frame after).

    The timber is one of `units`, or on the other side of a joint holding one, and every joint
    holding it must allow the move.
    """
    found: List[Tuple[FrozenSet[int], _Leg, _World]] = []
    tried: Set[Tuple[FrozenSet[int], Tuple[float, ...]]] = set()
    for unit in units:
        for index in _held_joints(world, unit):
            others = world.active(index, world.sims[index][1], world.gone) - unit
            movers = [unit] + [next((other for other in units if helper in other), frozenset({helper}))
                               for helper in sorted(others) if not world.members[helper].is_accessory]
            for mover in movers:
                held = _held_joints(world, mover)
                if index not in held:
                    continue
                sims = {at: world.sims[at] for at in held}
                for direction, _, move, pivot, _ in world.offers(index, sims[index], mover, world.gone):
                    key = (mover, tuple(round(x, 6) for x in (*direction, *(pivot or ()))))
                    if move.runs_free or key in tried:
                        continue
                    tried.add(key)
                    result, _ = _try_motion(world, held, sims, mover, world.gone, direction, pivot)
                    if result is None:
                        continue
                    amount, _, after = result
                    if not any(world.holds(at, after[at], mover, world.gone) for at in held):
                        # It would simply leave: that is not an unlocking move.
                        continue
                    leg: _Leg = (direction, amount, True, pivot)
                    trial = world.clone()
                    for at, sim in after.items():
                        trial.sims[at] = sim
                    trial.displace(mover, [leg])
                    found.append((mover, leg, trial))
    return found


def _unlock(world: _World, units: Sequence[FrozenSet[int]], stage: AssemblyStage,
            stage_of: Mapping[int, str]) -> Optional[List[_Path]]:
    """Make the fewest moves of timbers that stay joined after which one of `units` can leave.

    Breadth first, so a move that leads nowhere is given up for another. Returns the moves as
    paths, or None with `world` untouched.
    """
    queue: deque = deque([(world, [])])
    seen = {tuple(world.sims)}
    searched = 0
    while queue and searched < _MAX_UNLOCKING_SEARCHED:
        now, made = queue.popleft()
        if len(made) >= _MAX_UNLOCKING_MOVES:
            continue
        for mover, leg, trial in _unlocking_moves(now, units):
            key = tuple(trial.sims)
            if key in seen:
                continue
            seen.add(key)
            searched += 1
            paths = made + [_Path(mover, [], [leg])]
            if any(_held_joints(trial, unit) and _solve_unit(trial, unit, stage, stage_of, trial=True).problem is None
                   for unit in units):
                world.sims, world.poses = trial.sims, trial.poses
                return paths
            queue.append((trial, paths))
    return None


# The most combinations of rays tried for one simultaneous move, and the most searched for uneven speeds.
_MAX_RAY_COMBINATIONS = 512
_MAX_RAY_COMBINATIONS_SEARCHED = 16
# A unit sliding this much along the way an accessory was popped out would run into it.
_RUN_INTO_DOT = 0.5
# The most motions at once a stage is given.
_MAX_ROUNDS_TOGETHER = 8


def _solve_linear(rows: List[List[float]], rhs: List[float], unknowns: int) -> Optional[List[float]]:
    """Return the smallest x with rows · x = rhs, or None if there is none."""
    # Normal equations with a trace of damping, which picks the smallest of many solutions.
    matrix = [[sum(row[a] * row[b] for row in rows) + (1e-10 if a == b else 0.0) for b in range(unknowns)]
              + [sum(row[a] * value for row, value in zip(rows, rhs))] for a in range(unknowns)]
    for column in range(unknowns):
        pivot = max(range(column, unknowns), key=lambda r: abs(matrix[r][column]))
        if abs(matrix[pivot][column]) < 1e-14:
            return None
        matrix[column], matrix[pivot] = matrix[pivot], matrix[column]
        for r in range(unknowns):
            if r != column and matrix[r][column] != 0.0:
                factor = matrix[r][column] / matrix[column][column]
                matrix[r] = [a - factor * b for a, b in zip(matrix[r], matrix[column])]
    x = [matrix[r][unknowns] / matrix[r][r] for r in range(unknowns)]
    worst = max((abs(sum(a * b for a, b in zip(row, x)) - value) for row, value in zip(rows, rhs)), default=0.0)
    return x if worst < 1e-7 else None


def _nullspace(rows: List[List[float]], columns: int) -> List[List[float]]:
    """Return an orthonormal basis of the x with rows · x = 0."""
    def orthonormal(vectors: List[List[float]], against: List[List[float]]) -> List[List[float]]:
        basis: List[List[float]] = []
        for vector in vectors:
            size = math.sqrt(sum(a * a for a in vector))
            if size < 1e-300:
                continue
            working = list(vector)
            for existing in against + basis:
                projection = sum(a * b for a, b in zip(working, existing))
                working = [a - projection * b for a, b in zip(working, existing)]
            left = math.sqrt(sum(a * a for a in working))
            # Relative to the vector's own size: cancellation noise must not count as rank.
            if left >= 1e-9 * size:
                basis.append([a / left for a in working])
        return basis

    row_basis = orthonormal(rows, [])
    return orthonormal([[1.0 if c == index else 0.0 for c in range(columns)] for index in range(columns)], row_basis)


def _parting_speeds(rows: List[List[float]], unknowns: int, parting: Sequence[int], every: bool) -> Optional[List[float]]:
    """Return an x with rows · x = 0 whose `parting` entries are none negative, or None.

    With `every`, all of them are positive: the least is made as large as it can be. Without, as
    many part as can: their sum is.
    """
    basis = _nullspace(rows, unknowns)
    if not basis or len(basis) > 24 or len(parting) > 96:
        return None
    try:
        import sympy as sp
        from sympy.solvers.simplex import linprog
    except ImportError:
        return None
    exact = [[sp.Rational(component) for component in vector] for vector in basis]
    # Over combinations of the basis with coefficients in [-1, 1], and t the least parting speed.
    count = len(exact)
    objective = [0] * count + [-1] if every else [-sum(vector[entry] for entry in parting) for vector in exact] + [0]
    try:
        _, point = linprog(
            objective,
            A=[[-vector[entry] for vector in exact] + [1 if every else 0] for entry in parting],
            b=[0] * len(parting),
            bounds=[(-1, 1)] * count + [(0, 1)],
        )
    except Exception:  # noqa: BLE001 -- no answer from the LP is no simultaneous move
        return None
    x = [sum(float(point[k]) * basis[k][entry] for k in range(count)) for entry in range(unknowns)]
    if max(x[entry] for entry in parting) <= 1e-9 or (every and min(x[entry] for entry in parting) <= 1e-9):
        return None
    return x


def _solve_together(world: _World, units: Sequence[FrozenSet[int]], gang: int) -> Optional[List[_Path]]:
    """Find one motion of all `units` at once that parts joints holding them, and take them out of those.

    Each unit gets its own velocity. Every joint between two of them, or between one and what stays,
    either parts along a way it allows or does not move at all. A motion that parts every joint is
    looked for first, then one that parts as many as it can: units it leaves joined move as one, and
    can be parted by a later motion. Tried when no unit can leave on its own. Returns None, with
    `world` untouched, when nothing can be parted.
    """
    unit_of = {member: at for at, unit in enumerate(units) for member in unit}
    held_of = [_held_joints(world, unit) for unit in units]
    sims = {index: world.sims[index] for held in held_of for index in held}
    gone = set(world.gone)
    popped: List[List[Tuple[int, _Float3, float]]] = [[] for _ in units]
    for at, unit in enumerate(units):
        _pop_all(world, held_of[at], sims, unit, popped[at], gone)

    # One constraint per joint and pair of sides: (unit, other unit or -1 for what stays, the ways allowed).
    constraints: List[Tuple[int, int, List[Tuple[_Float3, float]]]] = []
    joint_of: List[int] = []
    seen: Set[Tuple[int, int, int]] = set()
    for at, unit in enumerate(units):
        for index in held_of[at]:
            if not world.holds(index, sims[index], unit, gone):
                continue
            others = world.active(index, sims[index][1], gone) - unit
            if any(world.members[member].is_accessory for member in others):
                return None
            for other in sorted({unit_of.get(member, -1) for member in others}):
                key = (index, min(at, other), max(at, other)) if other >= 0 else (index, at, -1)
                if key in seen:
                    continue
                seen.add(key)
                # Slides that leave only: a turn is made by one unit on its own.
                ways = [(direction, distance) for direction, distance, move, pivot, _
                        in world.offers(index, sims[index], unit, gone) if move.leaves and pivot is None]
                if other >= 0:
                    ways += [(_scale3(direction, -1.0), distance) for direction, distance, move, pivot, _
                             in world.offers(index, sims[index], units[other], gone) if move.leaves and pivot is None]
                distinct: List[Tuple[_Float3, float]] = []
                for way in ways:
                    if not any(_same_direction(way[0], known[0]) for known in distinct):
                        distinct.append(way)
                if not distinct:
                    return None
                constraints.append((at, other, distinct))
                joint_of.append(index)
    if not constraints:
        return None

    count = len(units)

    def rows_for(rays: Sequence[Tuple[_Float3, float]], with_speeds: bool) -> List[List[float]]:
        """v[unit] - v[other] = speed * ray, per joint and axis; the speeds are unknowns or left to the caller."""
        rows = []
        for at_joint, ((at, other, _), (ray, _)) in enumerate(zip(constraints, rays)):
            for axis in range(3):
                row = [0.0] * (3 * count + (len(constraints) if with_speeds else 0))
                row[3 * at + axis] = 1.0
                if other >= 0:
                    row[3 * other + axis] = -1.0
                if with_speeds:
                    row[3 * count + at_joint] = -ray[axis]
                rows.append(row)
        return rows

    def combinations():
        picks = [0] * len(constraints)
        for _ in range(_MAX_RAY_COMBINATIONS):
            yield [constraints[k][2][picks[k]] for k in range(len(constraints))]
            for k in range(len(constraints)):
                picks[k] += 1
                if picks[k] < len(constraints[k][2]):
                    break
                picks[k] = 0
            else:
                return

    def finish(rays: Sequence[Tuple[_Float3, float]], velocities: Sequence[float], speeds: Sequence[float]) -> List[_Path]:
        parted = [at_joint for at_joint, speed in enumerate(speeds) if speed > 1e-9]
        # Long enough for the slowest joint that parts to come apart.
        time = max(rays[at_joint][1] / speeds[at_joint] for at_joint in parted)
        result = []
        for at, unit in enumerate(units):
            travel = _scale3((velocities[3 * at], velocities[3 * at + 1], velocities[3 * at + 2]), time)
            length = _norm3(travel)
            slides: List[_Leg] = [(_scale3(travel, 1.0 / length), length, False, None)] if length > _ZERO_EPSILON else []
            result.append(_Path(unit, popped[at], slides, gang=gang))
            world.displace(unit, slides)
        for index, sim in sims.items():
            world.sims[index] = sim
        for at_joint in parted:
            at, _, _ = constraints[at_joint]
            index = joint_of[at_joint]
            state, left = world.sims[index]
            world.sims[index] = (state, left | {key for key, member in world.joints[index].members.items()
                                                if member in units[at]})
        world.gone = gone
        return result

    # Straight out from their common middle first, all at one speed: the evenest motion there is,
    # and one that needs no choice among the many ways a joint may allow.
    centres = []
    for unit in units:
        points = [_float3(world.members[member].position) for member in unit]
        centres.append(_scale3((sum(p[0] for p in points), sum(p[1] for p in points), sum(p[2] for p in points)), 1.0 / len(points)))
    middle = _scale3((sum(c[0] for c in centres), sum(c[1] for c in centres), sum(c[2] for c in centres)), 1.0 / count)
    outward: List[float] = []
    for centre in centres:
        away = _add3(centre, _scale3(middle, -1.0))
        length = _norm3(away)
        outward.extend(_scale3(away, 1.0 / length) if length > 1e-9 else (0.0, 0.0, 0.0))
    chosen: List[Tuple[_Float3, float]] = []
    speeds: List[float] = []
    for at, other, ways in constraints:
        relative = (outward[3 * at], outward[3 * at + 1], outward[3 * at + 2])
        if other >= 0:
            relative = _add3(relative, _scale3((outward[3 * other], outward[3 * other + 1], outward[3 * other + 2]), -1.0))
        speed = _norm3(relative)
        way = ways[0] if speed < 1e-9 else next((w for w in ways if _same_direction(w[0], _scale3(relative, 1.0 / speed))), None)
        if way is None:
            break
        chosen.append(way)
        speeds.append(speed if speed >= 1e-9 else 0.0)
    else:
        if any(speed > 0.0 for speed in speeds):
            return finish(chosen, outward, speeds)

    tried = list(combinations())
    # Every joint parting at the same speed next, then each at a speed in proportion to how far it
    # has to go: where either works the motion is as even as it can be.
    for rays in tried:
        for wanted in ([1.0] * len(rays), [max(distance, 1e-9) for _, distance in rays]):
            rhs = [speed * ray[axis] for (ray, _), speed in zip(rays, wanted) for axis in range(3)]
            velocities = _solve_linear(rows_for(rays, False), rhs, 3 * count)
            if velocities is not None:
                return finish(rays, velocities, wanted)
    # Then any speeds that part every joint, then ones that part what they can.
    for every in (True, False):
        for rays in tried[:_MAX_RAY_COMBINATIONS_SEARCHED]:
            found = _parting_speeds(rows_for(rays, True), 3 * count + len(rays),
                                    range(3 * count, 3 * count + len(rays)), every)
            if found is not None:
                return finish(rays, found[:3 * count], found[3 * count:])
    return None


def _share_a_joint(world: _World, a: FrozenSet[int], b: FrozenSet[int]) -> bool:
    return any(set(world.joints[index].members.values()) & b
               for member in a for index in world.joints_of.get(member, ()))


def _same_path(a: _Path, b: _Path) -> bool:
    return len(a.slides) == len(b.slides) and all(
        _same_motion(x[0], x[3], y[0], y[3]) and x[2] == y[2]
        and (not (x[2] or x[3] is not None) or abs(x[1] - y[1]) < 1e-9)
        for x, y in zip(a.slides, b.slides))


def _stage_units(stage: AssemblyStage, free: Sequence[AssemblyMember]) -> List[FrozenSet[int]]:
    """Return the stage's units as member keys, of the members in `free`: each AssemblyUnit, then
    each other timber alone."""
    available = {member.key for member in free}
    units: List[FrozenSet[int]] = []
    taken: Set[int] = set()
    for named in stage.unit_keys():
        keys = frozenset(key for key in named if key in available and key not in taken)
        if keys:
            units.append(keys)
            taken |= keys
    for key in stage.single_keys():
        if key in available and key not in taken:
            units.append(frozenset({key}))
            taken.add(key)
    return units


# What one member does in one beat: its slide as a vector, exact, and its turn as (direction, radians, pivot).
_Beat = Tuple[_Float3, bool, Optional[Tuple[_Float3, float, _Float3]]]
_STILL: _Beat = ((0.0, 0.0, 0.0), False, None)


def _movement(key: int, beat: _Beat) -> Optional[MemberMovement]:
    vector, exact, turn = beat
    if turn is not None:
        direction, angle, pivot = turn
        return MemberMovement(member_key=key, direction=create_v3(*direction), distance=0, exact=True,
                              rotation=MemberRotation(create_v3(*pivot), create_v3(*direction), angle))
    length = _norm3(vector)
    if length < _ZERO_EPSILON:
        return None
    return MemberMovement(member_key=key, direction=create_v3(*_scale3(vector, 1.0 / length)), distance=length, exact=exact)


def _solve_stage(world: _World, index: int, stage: AssemblyStage, units: Sequence[FrozenSet[int]],
                 stage_of: Mapping[int, str]) -> Tuple[List[AssemblyStep], List[AssemblyProblem], List[_Path]]:
    in_stage = frozenset().union(*units) if units else frozenset()
    # Each group of joined members with no timber outside the stage holding it has its motion
    # re-centred on its own members in the stage. Groups that share no joint do not move each other.
    loose = [
        group & in_stage for group in world.groups() if group & in_stage and not any(
            not world.members[member].is_accessory
            for key in group & in_stage for joint in world.joints_of.get(key, ())
            if world.holds(joint, world.sims[joint], in_stage, world.gone)
            for member in world.active(joint, world.sims[joint][1], world.gone) - in_stage
        )
    ]
    riders: Dict[int, List[int]] = {}
    for member in world.members.values():
        if member.rides_with is not None:
            riders.setdefault(member.rides_with, []).append(member.key)

    # Each unit leaves on its own where it can, in whatever order lets it. For those that cannot, a
    # timber that stays is moved to let one go; failing that they are moved all at once, which may
    # free some to leave on their own again. `found` is in solved order.
    found: List[_Path] = []
    waiting = list(units)
    rounds = 0
    while waiting:
        progressed = True
        while waiting and progressed:
            progressed = False
            for unit in list(waiting):
                if not _held_joints(world, unit):
                    waiting.remove(unit)
                elif _solve_unit(world, unit, stage, stage_of, trial=True).problem is None:
                    found.append(_solve_unit(world, unit, stage, stage_of))
                    waiting.remove(unit)
                    progressed = True
        if not waiting or rounds >= _MAX_ROUNDS_TOGETHER:
            break
        # A unit its written moves do not free makes them all the same, and is solved on from there.
        written = next((unit for unit in waiting if _written(world, stage, unit)[0]), None)
        if written is not None:
            found.append(_solve_unit(world, written, stage, stage_of, stay=True))
            if found[-1].problem is not None or not _held_joints(world, written):
                waiting.remove(written)
            continue
        unlocking = _unlock(world, waiting, stage, stage_of)
        if unlocking is not None:
            found.extend(unlocking)
            rounds += 1
            continue
        if len(waiting) < 2 or _has_written(stage):
            break
        together = _solve_together(world, waiting, gang=rounds)
        if together is None:
            break
        found.extend(together)
        rounds += 1
    found.extend(_solve_unit(world, unit, stage, stage_of) for unit in waiting)
    problems = [path.problem for path in found if path.problem is not None]

    # A unit's last slide may go further than its joints need, unless it is one that must be exact.
    # Units moved at once are stretched by one factor, which keeps their joints parting as solved.
    stretchable = [path for path in found if path.slides and not path.slides[-1][2] and path.slides[-1][3] is None]
    asked = 0.0 if stage.min_travel is None else _number(stage.min_travel)
    # A unit given its own least travel takes that alone.
    own = {at: _number(entry.min_travel) for at, path in enumerate(stretchable) for entry in stage.units()
           if entry.min_travel is not None and path.gang is None
           and path.unit.intersection(reference_keys(entry.members))}
    # The longest is of the unit's own group: timbers that share no joint do not set each other's travel.
    group_of = {key: group for group in world.groups() for key in group}
    longest_of: Dict[FrozenSet[int], float] = {}
    for at, path in enumerate(stretchable):
        if at not in own:
            group = group_of[next(iter(path.unit))]
            longest_of[group] = max(longest_of.get(group, 0.0), path.slides[-1][1])
    ganged = max((path.slides[-1][1] for path in stretchable if path.gang is not None), default=0.0)
    for at, path in enumerate(stretchable):
        direction, needed, _, _ = path.slides[-1]
        longest = longest_of.get(group_of[next(iter(path.unit))], 0.0)
        if at in own:
            path.slides[-1] = (direction, max(own[at], needed), False, None)
        elif path.gang is not None:
            path.slides[-1] = (direction, needed * max(1.0, (asked if not stage.uniform else max(asked, longest)) / ganged),
                               False, None)
        else:
            path.slides[-1] = (direction, max(asked, longest if stage.uniform else needed), False, None)

    # Units that share a joint go one after another, unless they take the same path or move at once.
    wave = [0] * len(found)
    for later in range(len(found)):
        for earlier in range(later):
            if _share_a_joint(world, found[earlier].unit, found[later].unit):
                same = (found[earlier].gang is not None and found[earlier].gang == found[later].gang) \
                    or _same_path(found[earlier], found[later])
                wave[later] = max(wave[later], wave[earlier] + (0 if same else 1))

    beats: List[Dict[int, _Beat]] = []
    pops: Dict[int, _Beat] = {}
    for path in found:
        for member, direction, distance in path.pops:
            pops[member] = (_scale3(direction, distance), False, None)
    if pops:
        beats.append(pops)
    for level in range(max(wave, default=-1) + 1):
        in_wave = [path for path, at in zip(found, wave) if at == level]
        for leg in range(max((len(path.slides) for path in in_wave), default=0)):
            beat: Dict[int, _Beat] = {}
            for path in in_wave:
                if leg < len(path.slides):
                    direction, amount, exact, pivot = path.slides[leg]
                    made: _Beat = ((_scale3(direction, amount), exact, None) if pivot is None
                                   else ((0.0, 0.0, 0.0), True, (direction, amount, pivot)))
                    for member in path.unit:
                        for key in [member, *riders.get(member, ())]:
                            beat[key] = made
                    # What was popped out the way the unit now goes would be run into: it goes on ahead.
                    for member, way, _ in path.pops:
                        if pivot is None and _dot3(way, direction) > _RUN_INTO_DOT:
                            beat[member] = made
            if beat:
                beats.append(beat)

    steps: List[AssemblyStep] = []
    popped_here = set(pops)
    for beat in beats:
        for staged in loose:
            group = group_of[next(iter(staged))]
            if any(turn is not None for key, (_, _, turn) in beat.items() if key in group):
                continue
            moved = [vector for key, (vector, _, _) in beat.items() if key in staged]
            if moved:
                mean = _scale3((sum(v[0] for v in moved), sum(v[1] for v in moved), sum(v[2] for v in moved)),
                               1.0 / len(staged))
                carried = set(staged) | (popped_here & group)
                for member in staged:
                    carried.update(riders.get(member, ()))
                carried.update(key for key in beat if key in group)
                # Re-centring shares an exact slide among them all, so each share is exact.
                exact = any(one[1] for key, one in beat.items() if key in group)
                beat = {**beat, **{key: (_add3(beat.get(key, _STILL)[0], _scale3(mean, -1.0)), exact, None)
                                   for key in carried}}
        movements = [movement for key, one in sorted(beat.items())
                     if (movement := _movement(key, one)) is not None]
        if movements:
            steps.append(AssemblyStep(stage=index, name=stage.name, substep=len(steps) + 1, movements=tuple(movements)))
    return steps, problems, found


def _timbers_held(world: _World) -> List[AssemblyMember]:
    """Return the timbers still joined to something."""
    return [member for key, member in world.members.items()
            if not member.is_accessory and _held_joints(world, frozenset({key}))]


def _never_comes_apart(world: _World, joint_index: int) -> bool:
    """Return whether the joint offers no move from its start, as a glued joint does."""
    assembly = world.joints[joint_index].assembly
    return assembly is not None and not assembly.moves_at(assembly.start())


def _timbers_held_apart_from_glue(world: _World) -> List[AssemblyMember]:
    """Return the timbers still joined to something by a joint that can come apart."""
    return [member for member in _timbers_held(world)
            if not all(_never_comes_apart(world, index) for index in _held_joints(world, frozenset({member.key})))]


def propose_stages(members: Sequence[AssemblyMember], joints: Sequence[AssemblyJoint],
                   should_cancel: Optional[Callable[[], bool]] = None,
                   earlier: Sequence[AssemblyStage] = ()) -> List[AssemblyStage]:
    """Work out a plan for a frame that has none, or the rest of one after the stages `earlier`.

    Round after round, every timber that can leave against all the others forms the next stage.
    The largest stays while another can go. Stops when one timber is left or none can leave.
    """
    world = _run(members, joints, earlier, should_cancel)[0]
    stages: List[AssemblyStage] = []
    while True:
        if should_cancel is not None and should_cancel():
            break
        standing = _timbers_held(world)
        if len(standing) <= 1:
            break
        probe = AssemblyStage(name="probe", members=[member.key for member in standing])
        able = [member for member in standing
                if _solve_unit(world, frozenset({member.key}), probe, {}, trial=True).problem is None]
        if not able:
            # None can leave on its own. Those one move of another timber lets go, or failing that
            # all of them at once, if one motion parts them.
            unlocked = world.clone()
            if _unlock(unlocked, [frozenset({member.key}) for member in standing], probe, {}) is not None:
                able = [member for member in standing
                        if _solve_unit(unlocked, frozenset({member.key}), probe, {}, trial=True).problem is None]
            elif _solve_together(world.clone(), [frozenset({member.key}) for member in standing], 0) is not None:
                able = list(standing)
            else:
                break
        else:
            # In each group of joined timbers the largest stays put while another of them can go.
            # Two that part from each other both go, which spreads them evenly.
            for group in world.groups():
                held = [member for member in standing if member.key in group]
                if not held:
                    continue
                largest = max(held, key=lambda member: (_number(member.size), member.key))
                if largest in able and any(member in able for member in held if member is not largest):
                    able.remove(largest)
                    if len(held) == 2:
                        # Last, so the smaller is the one that turns if they part by a turn.
                        able.append(largest)
        stage = AssemblyStage(name=f"step {len(earlier) + len(stages) + 1}",
                              members=tuple(member.key for member in able))
        stages.append(stage)
        _solve_stage(world, len(earlier) + len(stages) - 1, stage, [frozenset({member.key}) for member in able], {})
    return stages


def _run(members: Sequence[AssemblyMember], joints: Sequence[AssemblyJoint], stages: Sequence[AssemblyStage],
         should_cancel: Optional[Callable[[], bool]]) -> Tuple[_World, List[AssemblyStep], List[AssemblyProblem], List[List[_Path]]]:
    world = _World(members, joints)
    for joint in joints:
        # A joint of one member, a decorative cut, has nothing to hold.
        if joint.assembly is None and len(set(joint.members.values())) > 1:
            world.warn_once(f"joint '{joint.name}' says nothing of how it comes apart, and holds nothing")
    timbers = [member for member in members if not member.is_accessory]
    steps: List[AssemblyStep] = []
    problems: List[AssemblyProblem] = []
    paths_of: List[List[_Path]] = []
    timber_keys = {member.key for member in timbers}
    joint_keys = {joint.key for joint in joints}
    for stage in stages:
        strangers = len([key for key in stage.member_keys() if key not in timber_keys])
        if strangers:
            problems.append(AssemblyProblem(stage.name, f"{strangers} of the stage's timbers are not timbers of this frame"))
        strangers = len([key for key in stage.joint_keys() if key not in joint_keys])
        if strangers:
            problems.append(AssemblyProblem(stage.name, f"{strangers} of the stage's joints are not joints of this frame"))
    for index, stage in enumerate(stages):
        if should_cancel is not None and should_cancel():
            problems.append(AssemblyProblem(stage.name, "cancelled"))
            break
        # A stage takes timbers that are still joined to something: one that left alone is done,
        # and one that left in a unit can be taken out of the unit.
        units = _stage_units(stage, _timbers_held(world))
        if not units:
            problems.append(AssemblyProblem(stage.name, "none of the stage's timbers is still joined to anything"))
            paths_of.append([])
            continue
        # A blocker is named with the next stage that would take it.
        later = {
            member.key: next_stage.name
            for next_stage in reversed(stages[index + 1:])
            for unit in _stage_units(next_stage, timbers) for member in timbers if member.key in unit
        }
        stage_steps, stage_problems, found = _solve_stage(world, index, stage, units, later)
        steps.extend(stage_steps)
        problems.extend(stage_problems)
        paths_of.append(found)
    return world, steps, problems, paths_of


def solve_assembly(
    members: Sequence[AssemblyMember],
    joints: Sequence[AssemblyJoint],
    stages: Optional[Sequence[AssemblyStage]] = None,
    should_cancel: Optional[Callable[[], bool]] = None,
) -> AssemblySolution:
    """Take the frame apart by `stages`, in order, or by a proposed plan when there are none.

    Every stage is solved even when an earlier one has a problem: a unit that cannot leave is
    taken out without moving, so the rest of the plan can still be checked.
    """
    proposed = stages is None
    plan = list(propose_stages(members, joints, should_cancel) if stages is None else stages)
    world, steps, problems, _ = _run(members, joints, plan, should_cancel)
    warnings = list(world.warnings)
    # Timbers glued to each other stay together for good, so they are not left over.
    held = sorted(member.name for member in _timbers_held_apart_from_glue(world))
    if held and not proposed:
        warnings.append("in no stage, and still joined to each other: " + ", ".join(held))
    elif len(held) > 1:
        blocks: List[str] = []
        for member in _timbers_held_apart_from_glue(world):
            unit = frozenset({member.key})
            joints_held = _held_joints(world, unit)
            blocks.extend(f"{member.name}: {line}" for line in _describe_block(
                world, joints_held, {at: world.sims[at] for at in joints_held}, unit, world.gone, {}))
        problems.append(AssemblyProblem(None, "no plan could be proposed for: " + ", ".join(held), tuple(blocks)))
    return AssemblySolution(steps=tuple(steps), warnings=tuple(warnings), problems=tuple(problems),
                            stages=tuple(plan), proposed=proposed)


def try_stage(
    members: Sequence[AssemblyMember],
    joints: Sequence[AssemblyJoint],
    earlier: Sequence[AssemblyStage],
    stage: AssemblyStage,
) -> List[UnitResult]:
    """Solve `stage` after the stages `earlier`, and return what each of its units does."""
    world, _, _, paths_of = _run(members, joints, [*earlier, stage], None)
    return [
        UnitResult(
            members=tuple(sorted(world.members[key].name for key in path.unit)),
            slides=tuple((create_v3(*direction), amount) for direction, amount, _, pivot in path.slides if pivot is None),
            problem=path.problem,
            turns=tuple((create_v3(*pivot), create_v3(*direction), amount)
                        for direction, amount, _, pivot in path.slides if pivot is not None),
        )
        for path in (paths_of[len(earlier)] if len(paths_of) > len(earlier) else [])
    ]
