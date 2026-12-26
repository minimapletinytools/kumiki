"""Taking a joint apart by its solved steps must not pass one timber through another."""

from itertools import combinations

import numpy as np
import pytest
from manifold3d import Manifold, Mesh64

import patterns.basic_joints_patterns as basic_patterns
from kumiki import AssemblyStage, Board, solve_frame_assembly
from kumiki.frame_decorators import module_patterns
from kumiki.kigumi_at_home import RenderMode, _cut_timber_to_trimesh
from patterns.board.board_joints_patterns import example_board_in_grooved_frame
from kumiki_designs.examples.structures.oscarshed import create_oscarshed

# The joints that take two moves, and the wedged half dovetails, whose one move is sloped.
PATHS = [
    "basic_joints/blind_housed_dovetail_joint",
    "basic_joints/half_blind_tenoned_dadoed_rabbeted_scarf_joint",
    "basic_joints/blind_dadoed_and_rebated_scarf_joint",
    "basic_joints/hako_kakushi_tsugi",
    "basic_joints/L_shaped_dadoed_and_rebated_scarf_joint/square_timbers",
    "basic_joints/L_shaped_dadoed_and_rebated_scarf_joint/oblong_timbers",
    "basic_joints/nuki_joint",
    "basic_joints/nuki_end_joint",
    "basic_joints/wedged_half_dovetail_mortise_and_tenon",
]
PATTERNS = {pattern.path: pattern for pattern in module_patterns(basic_patterns)[0]}
BEATS = 12
# The kanawa's stub tenons leave with no room to spare; a sliver this size is rounding.
SLIVER = 100e-9


def _solid(cut_timber) -> Manifold:
    mesh = _cut_timber_to_trimesh(cut_timber, RenderMode.FULL_CUTS)
    return Manifold(Mesh64(vert_properties=np.array(mesh.vertices, dtype=np.float64, order="C"),
                           tri_verts=np.array(mesh.faces, dtype=np.uint64, order="C")))


def _middle(timber) -> np.ndarray:
    middle = timber.get_bottom_position_global() + timber.get_length_direction_global() * timber.length / 2
    return np.array(middle, dtype=float).ravel()


@pytest.mark.parametrize("path", PATHS)
def test_timbers_do_not_overlap_on_the_way_out(path):
    frame = PATTERNS[path].raise_at().with_assembly_beta()
    solution = solve_frame_assembly(frame)
    assert solution is not None and not solution.problems
    solids = {cut.timber.ticket.kumiki_id: _solid(cut) for cut in frame.cut_timbers}
    for step in solution.steps:
        for _ in range(BEATS):
            for move in step.movements:
                if move.member_key in solids:
                    solids[move.member_key] = solids[move.member_key].translate(
                        [float(v) * float(move.distance) / BEATS for v in move.direction])
            assert max(abs((a ^ b).volume()) for a, b in combinations(solids.values(), 2)) < SLIVER


def test_mitered_and_keyed_lap_parts_evenly_off_the_miter():
    frame = PATTERNS["basic_joints/mitered_and_keyed_lap_joint"].raise_at().with_assembly_beta()
    solution = solve_frame_assembly(frame)
    assert solution is not None and not solution.problems
    solids = {cut.timber.ticket.kumiki_id: _solid(cut) for cut in frame.cut_timbers}
    (one, other) = [move for move in solution.steps[-1].movements if move.member_key in solids]
    along = {cut.timber.ticket.kumiki_id: np.array(cut.timber.get_length_direction_global(), dtype=float).ravel()
             for cut in frame.cut_timbers}
    # Each timber goes the same way against its own length as the other does against its.
    assert float(one.distance) == pytest.approx(float(other.distance))
    lean = [abs(float(np.array(move.direction, dtype=float).ravel() @ along[move.member_key])) for move in (one, other)]
    assert lean[0] == pytest.approx(lean[1]) and lean[0] == pytest.approx(np.sqrt(0.5))
    for beat in range(1, BEATS + 1):
        moved = [solids[move.member_key].translate([float(v) * float(move.distance) * beat / BEATS for v in move.direction])
                 for move in (one, other)]
        assert abs((moved[0] ^ moved[1]).volume()) < SLIVER


def test_kanawa_slides_dado_depth_along_the_scarf_then_leaves_any_of_three_ways():
    frame = PATTERNS["basic_joints/half_blind_tenoned_dadoed_rabbeted_scarf_joint"].raise_at().with_assembly_beta()
    joint = frame.source_joints[0]
    stays, goes = [cut for cut in frame.cut_timbers]
    to_global = np.array(stays.timber.transform.orientation.matrix, dtype=float).reshape(3, 3)
    length = np.array(stays.timber.get_length_direction_global(), dtype=float).ravel()
    states = joint.assembly.states
    (slide,) = [step for step in states["step 1"] if not step.leaves]
    scarf = to_global @ np.array(slide.motion.axis_direction, dtype=float).ravel() * float(slide.motion.slide)
    # timber_width / 5 of the canonical timbers, measured along them.
    assert abs(scarf @ length) == pytest.approx(float(stays.timber.size[0]) / 5)
    still, slid = _solid(stays), _solid(goes).translate(list(scarf))
    ways = states[slide.to]
    assert len(ways) == 3 and all(step.leaves for step in ways)
    for step in ways:
        way = to_global @ np.array(step.motion.axis_direction, dtype=float).ravel() * float(step.motion.slide)
        for beat in range(BEATS + 1):
            assert abs((still ^ slid.translate(list(way * beat / BEATS))).volume()) < SLIVER


@pytest.mark.parametrize("path", [
    "basic_joints/blind_dadoed_and_rebated_scarf_joint",
    "basic_joints/hako_kakushi_tsugi",
    "basic_joints/L_shaped_dadoed_and_rebated_scarf_joint/square_timbers",
    "basic_joints/L_shaped_dadoed_and_rebated_scarf_joint/oblong_timbers",
])
def test_blind_kanawa_slides_along_the_scarf_then_leaves_either_of_two_ways(path):
    frame = PATTERNS[path].raise_at().with_assembly_beta()
    joint = frame.source_joints[0]
    stays, goes = [cut for cut in frame.cut_timbers]
    to_global = np.array(stays.timber.transform.orientation.matrix, dtype=float).reshape(3, 3)
    length = np.array(stays.timber.get_length_direction_global(), dtype=float).ravel()
    states = joint.assembly.states
    (slide,) = [step for steps in states.values() for step in steps if not step.leaves]
    scarf = to_global @ np.array(slide.motion.axis_direction, dtype=float).ravel() * float(slide.motion.slide)
    ways = [to_global @ np.array(step.motion.axis_direction, dtype=float).ravel() * float(step.motion.slide)
            for step in states[slide.to]]
    assert len(ways) == 2 and all(step.leaves for step in states[slide.to])
    # The two ways out are across the timbers and square to each other.
    assert ways[0] @ length == pytest.approx(0) and ways[1] @ length == pytest.approx(0)
    assert ways[0] @ ways[1] == pytest.approx(0)
    still, apart = _solid(stays), _solid(goes)
    for way in ways:
        # Short of the full slide the tongues are still in their dadoes.
        short = apart.translate(list(scarf * 0.9))
        assert max(abs((still ^ short.translate(list(way * beat / BEATS))).volume()) for beat in range(BEATS + 1)) > SLIVER
        slid = apart.translate(list(scarf))
        for beat in range(BEATS + 1):
            assert abs((still ^ slid.translate(list(way * beat / BEATS))).volume()) < SLIVER


def test_an_exact_slide_shared_between_two_timbers_is_exact_for_both():
    frame = PATTERNS["basic_joints/half_blind_tenoned_dadoed_rabbeted_scarf_joint"].raise_at().with_assembly_beta()
    solution = solve_frame_assembly(frame)
    assert solution is not None
    timbers = {cut.timber.ticket.kumiki_id for cut in frame.cut_timbers}
    scarf_slide = [move for move in solution.steps[1].movements if move.member_key in timbers]
    assert len(scarf_slide) == 2 and all(move.exact for move in scarf_slide)


def test_grooved_frame_comes_off_its_boards():
    frame = example_board_in_grooved_frame()
    boards = [cut.timber for cut in frame.cut_timbers if isinstance(cut.timber, Board)]
    rails = [cut.timber for cut in frame.cut_timbers if not isinstance(cut.timber, Board)]
    frame = frame.with_assembly_beta([AssemblyStage("frame", members=rails), AssemblyStage("boards", members=boards)])
    solution = solve_frame_assembly(frame)
    assert solution is not None and not solution.problems and not solution.warnings
    centre = sum((_middle(board) for board in boards), np.zeros(3)) / len(boards)
    assert len(rails) == 4
    moves = {move.member_key: move for step in solution.steps if step.name == "frame" for move in step.movements}
    for rail in rails:
        move = moves[rail.ticket.kumiki_id]
        assert np.dot(np.array(move.direction, dtype=float).ravel(), _middle(rail) - centre) > 0


def test_oscars_shed_comes_apart():
    solution = solve_frame_assembly(create_oscarshed())
    assert solution is not None and not solution.problems
    names = [stage.name for stage in solution.stages]
    assert names[:3] == ["rafters", "top plates", "posts and wall boards"]
    assert names[-3:] == ["floor boards", "joists", "mudsills"]
