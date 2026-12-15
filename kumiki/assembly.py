"""Assembly: how a joint comes apart, and the plan a frame is taken apart by.

A joint says how it can come apart (a JointAssembly). A frame says which members leave, in what
order (a list of AssemblyStage, in disassembly order). The solver works out each stage's motions from the
joints at every build, and reports a stage that cannot be done; it stores no vectors.

The design is in docs/internal/agent-generated/assembly-plan.md.

This module knows nothing of timbers: it works on AssemblyMember and AssemblyJoint records, and
depends only on kumiki.rule. ``solve_frame_assembly`` in timber.py turns a Frame into them.

The solver trusts what the joints declare and checks no collisions. Its first version handles
slides only: a move that turns is skipped with a warning.
"""

import math
from collections import deque
from dataclasses import dataclass, field, replace
from fnmatch import fnmatchcase
from typing import (
    Callable, Dict, FrozenSet, Hashable, Iterable, List, Mapping, Optional, Protocol, Sequence, Set, Tuple, Union,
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
        token: The joint's own note of which move this is. The solver passes it back untouched.
    """

    mover: str
    axes: Tuple[AssemblyMotion, ...]
    leaves: bool = False
    token: Hashable = None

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

    def start(self) -> State:
        return frozenset()

    def moves_at(self, state: State) -> Sequence[AssemblyMove]:
        assert isinstance(state, frozenset)
        waiting = [key for key, motions in self.freedoms.items() if motions and key not in state]
        if not waiting:
            return ()
        first = min(self.suborders.get(key, 0) for key in waiting)
        return tuple(
            AssemblyMove(mover=key, axes=(motion,), leaves=True)
            for key in waiting if self.suborders.get(key, 0) == first
            for motion in self.freedoms[key]
        )

    def after(self, state: State, move: AssemblyMove) -> State:
        assert isinstance(state, frozenset)
        return state | {move.mover}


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


@dataclass(frozen=True)
class AssemblyJoint:
    """One joint: its own keys for its members, and how it comes apart.

    A joint with no assembly holds nothing: its members part freely, with a warning.
    """

    name: str
    members: Mapping[str, int]
    assembly: Optional[JointAssembly] = None


# ============================================================================
# The plan
# ============================================================================


Selector = Callable[[AssemblyMember], bool]
# A string is a glob on the member's name.
Selection = Union[Selector, str, Sequence[Union[Selector, str]]]


def members_matching(*patterns: str) -> Selector:
    """Select members whose name matches one of the glob `patterns` (case-sensitive)."""
    return lambda member: any(fnmatchcase(member.name, pattern) for pattern in patterns)


def members_named(*names: str) -> Selector:
    """Select members by their exact names."""
    wanted = frozenset(names)
    return lambda member: member.name in wanted


def members_tagged(*tags: str) -> Selector:
    """Select members carrying one of `tags`."""
    wanted = frozenset(tags)
    return lambda member: bool(wanted.intersection(member.tags))


@dataclass(frozen=True)
class AssemblyStageMove:
    """A stage's motion given by hand: a world direction, and a distance or None for the solved one."""

    direction: Direction3D
    distance: Optional[Numeric] = None


@dataclass(frozen=True)
class AssemblyStage:
    """The timbers that leave together, in one step of taking a frame apart.

    Attributes:
        name: Shown on the timeline and in messages.
        members: Timbers that each leave on their own.
        units: Sets of timbers that each leave as one rigid whole, staying joined within.
        move: A motion given by hand, in place of the solved one. It is checked like a solved one.
        force: Take `move` without checking it.
        uniform: Stretch every unit's last slide to the longest in the stage.
        distance: How far each unit's last slide goes, when that is further than its joints need:
            room to see the stage apart.

    A stage takes timbers that are still joined to something. One that left on its own is done;
    one that left in a unit can be taken out of that unit by a later stage.
    """

    name: str
    members: Selection = ()
    units: Sequence[Selection] = ()
    move: Optional[AssemblyStageMove] = None
    force: bool = False
    uniform: bool = True
    distance: Optional[Numeric] = None

    def __post_init__(self) -> None:
        if self.force and self.move is None:
            raise ValueError(f"AssemblyStage {self.name!r}: force needs a move to force")


# ============================================================================
# What the solver returns
# ============================================================================


@dataclass(frozen=True)
class MemberMovement:
    """One member's movement within one step.

    ``exact`` movements must not be scaled: they are part of how a joint comes apart. The others
    may be stretched by a consumer's spacing multiplier.
    """

    member_key: int
    direction: Direction3D
    distance: Numeric
    exact: bool = False
    # Read by consumers written for the earlier solver: nothing is dragged, and nothing turns yet.
    dragged: bool = False
    rotation: None = None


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
    """What one unit of a stage does: its slides in order, or why it cannot leave."""

    members: Tuple[str, ...]
    slides: Tuple[Tuple[Direction3D, Numeric], ...]
    problem: Optional[AssemblyProblem] = None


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


def _direction_text(direction: _Float3) -> str:
    return "(" + ", ".join(f"{0.0 if abs(x) < 5e-4 else x:.3g}" for x in direction) + ")"


# ============================================================================
# The solver
# ============================================================================


# A joint as the search sees it: its state, and the keys of members out of it.
_Sim = Tuple[State, FrozenSet[str]]
# A slide a joint offers a unit: world direction, distance, the move, and the member key that leaves by it.
_Offer = Tuple[_Float3, float, AssemblyMove]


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
        self.warnings: List[str] = []
        self._warned: Set[str] = set()

    def clone(self) -> "_World":
        other = object.__new__(_World)
        other.members, other.joints, other.joints_of, other.axes = self.members, self.joints, self.joints_of, self.axes
        other.sims = list(self.sims)
        other.gone = set(self.gone)
        other.warnings, other._warned = [], set()
        return other

    def warn_once(self, message: str) -> None:
        if message not in self._warned:
            self._warned.add(message)
            self.warnings.append(message)

    def to_world(self, joint: AssemblyJoint, local: _Float3) -> _Float3:
        """Return a direction in the joint's reference member's local frame, in world space."""
        assert joint.assembly is not None
        axes = self.axes.get(joint.members[joint.assembly.reference])
        if axes is None:
            return local
        return (_dot3(axes[0], local), _dot3(axes[1], local), _dot3(axes[2], local))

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

    def offers(self, joint_index: int, sim: _Sim, unit: FrozenSet[int], gone: Set[int]) -> List[_Offer]:
        """Return the slides the joint allows `unit`, each as the unit's own world direction."""
        joint = self.joints[joint_index]
        assembly = joint.assembly
        assert assembly is not None
        active = self.active(joint_index, sim[1], gone)
        found: List[_Offer] = []
        for move in assembly.moves_at(sim[0]):
            mover = joint.members.get(move.mover)
            if mover is None or move.mover in sim[1] or mover in gone:
                continue
            motion = move.axes[0]
            if abs(_number(motion.turn)) > _ZERO_EPSILON:
                self.warn_once(f"joint '{joint.name}': a move that turns is not supported yet, and was skipped")
                continue
            direction = self.to_world(joint, _float3(motion.axis_direction))
            distance = _number(motion.slide)
            rest = active - {mover}
            if mover in unit and not rest & unit:
                found.append((direction, distance, move))
            elif mover not in unit and rest and rest <= unit and not self.members[mover].is_accessory:
                found.append((_scale3(direction, -1.0), distance, move))
        return found

    def pops(self, joint_index: int, sim: _Sim, unit: FrozenSet[int],
             gone: Set[int]) -> List[Tuple[int, _Float3, float, AssemblyMove]]:
        """Return the accessories the joint lets leave now: (member, world direction, distance, move)."""
        joint = self.joints[joint_index]
        assembly = joint.assembly
        assert assembly is not None
        found = []
        for move in assembly.moves_at(sim[0]):
            mover = joint.members.get(move.mover)
            if mover is None or move.mover in sim[1] or mover in gone or mover in unit:
                continue
            motion = move.axes[0]
            if not self.members[mover].is_accessory or not move.leaves or abs(_number(motion.turn)) > _ZERO_EPSILON:
                continue
            found.append((mover, self.to_world(joint, _float3(motion.axis_direction)), _number(motion.slide), move))
        return found


@dataclass
class _Path:
    """How one unit leaves: the accessories popped for it, then its slides."""

    unit: FrozenSet[int]
    pops: List[Tuple[int, _Float3, float]]
    # (world direction, distance, exact)
    slides: List[Tuple[_Float3, float, bool]]
    problem: Optional[AssemblyProblem] = None
    # Units that move at once in one solved motion share a gang: their slides keep their ratio.
    gang: Optional[int] = None


def _held_joints(world: _World, unit: FrozenSet[int]) -> List[int]:
    indices = sorted({index for member in unit for index in world.joints_of.get(member, ())})
    return [index for index in indices if world.holds(index, world.sims[index], unit, world.gone)]


def _pop_all(world: _World, held: Sequence[int], sims: Dict[int, _Sim], unit: FrozenSet[int],
             popped: List[Tuple[int, _Float3, float]], gone: Set[int]) -> None:
    """Take every accessory the held joints let leave, until none is offered. Changes its arguments."""
    progressed = True
    while progressed:
        progressed = False
        for index in held:
            for member, direction, distance, move in world.pops(index, sims[index], unit, gone):
                assembly = world.joints[index].assembly
                assert assembly is not None
                state, left = sims[index]
                sims[index] = (assembly.after(state, move), left | {move.mover})
                popped.append((member, direction, distance))
                gone.add(member)
                progressed = True
                break


def _try_slide(world: _World, held: Sequence[int], sims: Dict[int, _Sim], unit: FrozenSet[int], gone: Set[int],
               direction: _Float3) -> Tuple[Optional[Tuple[float, bool, Dict[int, _Sim]]], Optional[int]]:
    """Slide `unit` along `direction` as far as its joints ask.

    Returns ((distance, exact, the joints afterwards), None), or (None, the joint that forbids it).
    """
    taken: List[Tuple[int, float, AssemblyMove]] = []
    for index in held:
        if not world.holds(index, sims[index], unit, gone):
            continue
        match = next((offer for offer in world.offers(index, sims[index], unit, gone)
                      if _same_direction(offer[0], direction)), None)
        if match is None:
            return None, index
        taken.append((index, match[1], match[2]))
    if not taken:
        return None, None
    exact = [distance for _, distance, move in taken if not move.leaves]
    if exact:
        # A step that does not leave must go exactly its distance, and nothing may need more.
        distance = exact[0]
        tolerance = 1e-9 + 1e-6 * abs(distance)
        blocker = next((index for index, needed, move in taken
                        if (not move.leaves and abs(needed - distance) > tolerance)
                        or (move.leaves and needed > distance + tolerance)), None)
        if blocker is not None:
            return None, blocker
    else:
        distance = max(needed for _, needed, _ in taken)
    after = dict(sims)
    for index, _, move in taken:
        assembly = world.joints[index].assembly
        assert assembly is not None
        state, left = sims[index]
        after[index] = (assembly.after(state, move), left | {move.mover} if move.leaves else left)
    return (distance, bool(exact), after), None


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
        ways = sorted({f"{_direction_text(direction)} by {distance:.4g}"
                       for direction, distance, _ in world.offers(index, sims[index], unit, gone)})
        lines.append(f"joint '{world.joints[index].name}' with {', '.join(others) or 'an accessory'}: allows "
                     + ("; ".join(ways) if ways else "no slide"))
    return tuple(lines)


def _solve_unit(world: _World, unit: FrozenSet[int], stage: AssemblyStage, stage_of: Mapping[int, str],
                trial: bool = False) -> _Path:
    """Find how `unit` leaves everything that stays, and take it out of `world`, solved or not.

    A `trial` only finds the path: `world` is untouched.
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
        return path

    def stuck(problem: AssemblyProblem) -> _Path:
        return finish(_Path(unit, popped, [], problem), sims, gone)

    def free(sims: Dict[int, _Sim], gone: Set[int]) -> bool:
        return not any(world.holds(index, sims[index], unit, gone) for index in held)

    sims = {index: world.sims[index] for index in held}
    gone = set(world.gone)
    popped: List[Tuple[int, _Float3, float]] = []
    _pop_all(world, held, sims, unit, popped, gone)

    if stage.move is not None:
        direction = _float3(safe_normalize_vector(stage.move.direction))
        given = None if stage.move.distance is None else _number(stage.move.distance)
        result, blocker = _try_slide(world, held, sims, unit, gone, direction)
        if stage.force or (result is None and blocker is None):
            # Forced, or held by nothing: it goes as it was told to.
            distance = given if given is not None else (result[0] if result is not None else 0.0)
            return finish(_Path(unit, popped, [(direction, distance, False)] if distance > 0 else []), sims, gone)
        if result is None:
            assert blocker is not None
            problem = AssemblyProblem(
                stage.name, f"{names}: the stage's move {_direction_text(direction)} is not allowed by joint "
                f"'{world.joints[blocker].name}'", _describe_block(world, held, sims, unit, gone, stage_of))
            return stuck(problem)
        distance, exact, after = result
        if given is not None and given < distance - 1e-9:
            problem = AssemblyProblem(stage.name, f"{names}: the stage's move is {given:.4g} long, and {distance:.4g} is needed")
            return stuck(problem)
        if not free(after, gone):
            problem = AssemblyProblem(stage.name, f"{names}: the stage's move {_direction_text(direction)} does not free it",
                                      _describe_block(world, held, after, unit, gone, stage_of))
            return stuck(problem)
        return finish(_Path(unit, popped, [(direction, distance if exact or given is None else given, exact)]), after, gone)

    # Breadth first over lists of slides, shortest first.
    queue = deque([(sims, gone, popped, [])])
    seen = {tuple(sims[index] for index in held)}
    while queue:
        now, now_gone, now_popped, slides = queue.popleft()
        if free(now, now_gone):
            return finish(_Path(unit, now_popped, slides), now, now_gone)
        if len(slides) >= _MAX_SLIDES:
            continue
        directions: List[_Float3] = []
        for index in held:
            if world.holds(index, now[index], unit, now_gone):
                for direction, _, _ in world.offers(index, now[index], unit, now_gone):
                    if not any(_same_direction(direction, known) for known in directions):
                        directions.append(direction)
        for direction in directions:
            result, _ = _try_slide(world, held, now, unit, now_gone, direction)
            if result is None:
                continue
            distance, exact, after = result
            after_gone, after_popped = set(now_gone), list(now_popped)
            _pop_all(world, held, after, unit, after_popped, after_gone)
            key = tuple(after[index] for index in held)
            if key not in seen:
                seen.add(key)
                queue.append((after, after_gone, after_popped, slides + [(direction, distance, exact)]))
    problem = AssemblyProblem(stage.name, f"{names} cannot leave: no slide is allowed by every joint holding it",
                              _describe_block(world, held, sims, unit, gone, stage_of))
    return stuck(problem)


# The most combinations of rays tried for one simultaneous move, and the most searched for uneven speeds.
_MAX_RAY_COMBINATIONS = 512
_MAX_RAY_COMBINATIONS_SEARCHED = 16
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
                ways = [(direction, distance) for direction, distance, move in world.offers(index, sims[index], unit, gone)
                        if move.leaves]
                if other >= 0:
                    ways += [(_scale3(direction, -1.0), distance)
                             for direction, distance, move in world.offers(index, sims[index], units[other], gone) if move.leaves]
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
            slides = [(_scale3(travel, 1.0 / length), length, False)] if length > _ZERO_EPSILON else []
            result.append(_Path(unit, popped[at], slides, gang=gang))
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
        _same_direction(x[0], y[0]) and x[2] == y[2] and (not x[2] or abs(x[1] - y[1]) < 1e-9)
        for x, y in zip(a.slides, b.slides))


def _resolve(selection: Selection, candidates: Sequence[AssemblyMember]) -> List[AssemblyMember]:
    selectors = [selection] if isinstance(selection, str) or callable(selection) else list(selection)
    tests = [members_matching(one) if isinstance(one, str) else one for one in selectors]
    return [member for member in candidates if any(test(member) for test in tests)]


def _stage_units(stage: AssemblyStage, free: Sequence[AssemblyMember]) -> List[FrozenSet[int]]:
    """Return the stage's units as member keys: each of `units`, then each of `members` alone."""
    units: List[FrozenSet[int]] = []
    taken: Set[int] = set()
    for selection in stage.units:
        keys = frozenset(member.key for member in _resolve(selection, free) if member.key not in taken)
        if keys:
            units.append(keys)
            taken |= keys
    for member in _resolve(stage.members, free):
        if member.key not in taken:
            units.append(frozenset({member.key}))
            taken.add(member.key)
    return units


def _movement(key: int, vector: _Float3, exact: bool) -> Optional[MemberMovement]:
    length = _norm3(vector)
    if length < _ZERO_EPSILON:
        return None
    return MemberMovement(member_key=key, direction=create_v3(*_scale3(vector, 1.0 / length)), distance=length, exact=exact)


def _solve_stage(world: _World, index: int, stage: AssemblyStage, units: Sequence[FrozenSet[int]],
                 stage_of: Mapping[int, str]) -> Tuple[List[AssemblyStep], List[AssemblyProblem], List[_Path]]:
    in_stage = frozenset().union(*units) if units else frozenset()
    # With no timber outside the stage holding it, the stage's motion is re-centred on its own members.
    anchored = any(
        not world.members[member].is_accessory
        for key in in_stage for joint in world.joints_of.get(key, ())
        if world.holds(joint, world.sims[joint], in_stage, world.gone)
        for member in world.active(joint, world.sims[joint][1], world.gone) - in_stage
    )
    riders: Dict[int, List[int]] = {}
    for member in world.members.values():
        if member.rides_with is not None:
            riders.setdefault(member.rides_with, []).append(member.key)

    # Each unit leaves on its own where it can, in whatever order lets it. Those that cannot are
    # moved all at once, which may free some to leave on their own again. `found` is in solved order.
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
        if len(waiting) < 2 or stage.move is not None or rounds >= _MAX_ROUNDS_TOGETHER:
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
    stretchable = [path for path in found if path.slides and not path.slides[-1][2]]
    asked = 0.0 if stage.distance is None else _number(stage.distance)
    longest = max((path.slides[-1][1] for path in stretchable), default=0.0)
    ganged = max((path.slides[-1][1] for path in stretchable if path.gang is not None), default=0.0)
    for path in stretchable:
        direction, needed, _ = path.slides[-1]
        if path.gang is not None:
            path.slides[-1] = (direction, needed * max(1.0, (asked if not stage.uniform else max(asked, longest)) / ganged), False)
        else:
            path.slides[-1] = (direction, max(asked, longest if stage.uniform else needed), False)

    # Units that share a joint go one after another, unless they take the same path or move at once.
    wave = [0] * len(found)
    for later in range(len(found)):
        for earlier in range(later):
            if _share_a_joint(world, found[earlier].unit, found[later].unit):
                same = (found[earlier].gang is not None and found[earlier].gang == found[later].gang) \
                    or _same_path(found[earlier], found[later])
                wave[later] = max(wave[later], wave[earlier] + (0 if same else 1))

    beats: List[Dict[int, Tuple[_Float3, bool]]] = []
    pops: Dict[int, Tuple[_Float3, bool]] = {}
    for path in found:
        for member, direction, distance in path.pops:
            pops[member] = (_scale3(direction, distance), False)
    if pops:
        beats.append(pops)
    for level in range(max(wave, default=-1) + 1):
        in_wave = [path for path, at in zip(found, wave) if at == level]
        for leg in range(max((len(path.slides) for path in in_wave), default=0)):
            beat: Dict[int, Tuple[_Float3, bool]] = {}
            for path in in_wave:
                if leg < len(path.slides):
                    direction, distance, exact = path.slides[leg]
                    for member in path.unit:
                        for key in [member, *riders.get(member, ())]:
                            beat[key] = (_scale3(direction, distance), exact)
            if beat:
                beats.append(beat)

    steps: List[AssemblyStep] = []
    popped_here = set(pops)
    for beat in beats:
        if not anchored and in_stage:
            moved = [vector for key, (vector, _) in beat.items() if key in in_stage]
            if moved:
                mean = _scale3((sum(v[0] for v in moved), sum(v[1] for v in moved), sum(v[2] for v in moved)),
                               1.0 / len(in_stage))
                carried = set(in_stage) | popped_here
                for member in in_stage:
                    carried.update(riders.get(member, ()))
                beat = {key: (_add3(beat.get(key, ((0.0, 0.0, 0.0), False))[0], _scale3(mean, -1.0)),
                              beat.get(key, ((0.0, 0.0, 0.0), False))[1])
                        for key in carried | set(beat)}
        movements = [made for key, (vector, exact) in sorted(beat.items())
                     if (made := _movement(key, vector, exact)) is not None]
        if movements:
            steps.append(AssemblyStep(stage=index, name=stage.name, substep=len(steps) + 1, movements=tuple(movements)))
    return steps, problems, found


def _timbers_held(world: _World) -> List[AssemblyMember]:
    """Return the timbers still joined to something."""
    return [member for key, member in world.members.items()
            if not member.is_accessory and _held_joints(world, frozenset({key}))]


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
        probe = AssemblyStage(name="probe")
        able = [member for member in standing
                if _solve_unit(world, frozenset({member.key}), probe, {}, trial=True).problem is None]
        if not able:
            # None can leave on its own: all of them at once, if one motion parts them.
            if _solve_together(world.clone(), [frozenset({member.key}) for member in standing], 0) is None:
                break
            able = list(standing)
        else:
            # The largest timber stays put while anything else can go.
            largest = max(standing, key=lambda member: (_number(member.size), member.key))
            if largest in able and len(able) > 1:
                able.remove(largest)
        stage = AssemblyStage(name=f"step {len(earlier) + len(stages) + 1}",
                              members=members_named(*(member.name for member in able)))
        stages.append(stage)
        _solve_stage(world, len(earlier) + len(stages) - 1, stage, [frozenset({member.key}) for member in able], {})
    return stages


def _run(members: Sequence[AssemblyMember], joints: Sequence[AssemblyJoint], stages: Sequence[AssemblyStage],
         should_cancel: Optional[Callable[[], bool]]) -> Tuple[_World, List[AssemblyStep], List[AssemblyProblem], List[List[_Path]]]:
    world = _World(members, joints)
    for joint in joints:
        if joint.assembly is None:
            world.warn_once(f"joint '{joint.name}' says nothing of how it comes apart, and holds nothing")
    timbers = [member for member in members if not member.is_accessory]
    steps: List[AssemblyStep] = []
    problems: List[AssemblyProblem] = []
    paths_of: List[List[_Path]] = []
    for index, stage in enumerate(stages):
        if should_cancel is not None and should_cancel():
            problems.append(AssemblyProblem(stage.name, "cancelled"))
            break
        # A stage takes timbers that are still joined to something: one that left alone is done,
        # and one that left in a unit can be taken out of the unit.
        units = _stage_units(stage, _timbers_held(world))
        if not units:
            problems.append(AssemblyProblem(stage.name, "the stage matches no timber that is still joined to anything"))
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
    held = sorted(member.name for member in _timbers_held(world))
    if held and not proposed:
        warnings.append("in no stage, and still joined to each other: " + ", ".join(held))
    elif len(held) > 1:
        problems.append(AssemblyProblem(None, "no plan could be proposed for: " + ", ".join(held)))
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
            slides=tuple((create_v3(*direction), distance) for direction, distance, _ in path.slides),
            problem=path.problem,
        )
        for path in (paths_of[len(earlier)] if len(paths_of) > len(earlier) else [])
    ]
