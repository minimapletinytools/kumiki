"""
Tests that the assembly plans written into example frames still take them apart.
"""

import importlib.util
import warnings
from pathlib import Path

import pytest

from kumiki.timber import solve_frame_assembly

ROOT = Path(__file__).resolve().parents[1]


def _frame(path: str, function: str):
    spec = importlib.util.spec_from_file_location("planned_" + Path(path).stem, ROOT / path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return getattr(module, function)()


@pytest.mark.parametrize("path, function, stages", [
    ("patterns/structures/tinyhouse120.py", "example", 16),
    ("hidden_structures/assembly_preview_demo.py", "assembly_preview_demo", 4),
    ("patterns/structures/x_trestle_table.py", "x_trestle_table", 3),
])
def test_the_frames_plan_takes_it_apart(path, function, stages):
    frame = _frame(path, function)
    solution = solve_frame_assembly(frame)
    assert solution is not None and not solution.proposed
    assert [problem.message for problem in solution.problems] == []
    assert len(solution.stages) == stages
    # Every stage moves something, and nothing is left joined.
    assert {step.stage for step in solution.steps} == set(range(stages))
    assert not [warning for warning in solution.warnings if warning.startswith("in no stage")]


def test_the_tiny_house_front_and_back_walls_leave_whole_and_evenly():
    frame = _frame("patterns/structures/tinyhouse120.py", "example")
    solution = solve_frame_assembly(frame)
    assert solution is not None
    names = {cut.timber.ticket.kumiki_id: cut.timber.ticket.path for cut in frame.cut_timbers}
    walls = [step for step in solution.steps if step.name == "front and back walls"][-1]
    moved = {names[m.member_key]: (tuple(round(float(x), 6) for x in m.direction), round(float(m.distance), 6))
             for m in walls.movements if m.member_key in names}
    front = {name: move for name, move in moved.items() if name.startswith(("Front", "Mid-Height Front"))}
    back = {name: move for name, move in moved.items() if name.startswith(("Back", "Mid-Height Back"))}
    assert len(front) == 12 and len(back) == 11 and len(moved) == 23
    # Away from each other, by the same distance.
    assert {direction for direction, _ in front.values()} == {(0.0, -1.0, 0.0)}
    assert {direction for direction, _ in back.values()} == {(0.0, 1.0, 0.0)}
    assert len({distance for _, distance in moved.values()}) == 1


def test_the_three_piece_luban_lock_is_unlocked_by_a_turn():
    """Nothing can leave until 'x' turns a quarter about its cylinder, which stays joined."""
    frame = _frame("hidden_structures/actually_kumiki/luban_lock_2.py", "example")
    solution = solve_frame_assembly(frame)
    assert solution is not None and not solution.problems and not solution.warnings
    names = {cut.timber.ticket.kumiki_id: cut.timber.ticket.path for cut in frame.cut_timbers}
    done = [[(names[m.member_key], None if m.rotation is None else round(float(m.rotation.angle), 6),
              tuple(round(float(x), 6) for x in m.direction)) for m in step.movements] for step in solution.steps]
    assert done[0] == [("x", 1.570796, (1.0, 0.0, 0.0))]
    assert done[1] == [("y", None, (1.0, 0.0, 0.0))]
    assert len(done) == 3
    # The turn is about the cylinder's own axis.
    turn = solution.steps[0].movements[0].rotation
    assert turn is not None
    assert [round(float(turn.axis_position[i]), 6) for i in (1, 2)] == [-0.00635, 0.00635]


@pytest.mark.parametrize("path, function, timbers", [
    ("hidden_structures/actually_kumiki/luban_lock_1.py", "example", 6),
    ("hidden_structures/development/simple_simultaneous_assembly.py", "simple_simultaneous_assembly", 4),
])
def test_interlocked_pieces_with_no_plan_all_move_out_at_once(path, function, timbers):
    """No piece can leave while the others stay: the proposed plan moves them all in one step."""
    solution = solve_frame_assembly(_frame(path, function))
    assert solution is not None and solution.proposed and not solution.problems
    assert [len(step.movements) for step in solution.steps] == [timbers]
    assert len({round(float(movement.distance), 6) for movement in solution.steps[0].movements}) == 1


def test_the_stool_comes_apart_in_one_step_at_three_speeds():
    """Seat, legs and stretchers hold each other: they all move at once, each kind its own distance."""
    solution = solve_frame_assembly(_frame("hidden_structures/development/n_legged_stool.py", "n_legged_stool"))
    assert solution is not None and solution.proposed and not solution.problems and not solution.warnings
    assert [len(step.movements) for step in solution.steps] == [9]
    assert len({round(float(movement.distance), 6) for movement in solution.steps[0].movements}) == 3
    # Its seat is cut round by a joint of one timber, which is nothing to warn about.
    assert any(len(joint.cuttings) == 1 for joint in _frame(
        "hidden_structures/development/n_legged_stool.py", "n_legged_stool").source_joints)


def test_the_x_trestle_tables_keys_come_out_before_the_trestles_leave():
    """Each key lifts out of its tenon, then the trestles part along the stretcher, one each way."""
    frame = _frame("patterns/structures/x_trestle_table.py", "x_trestle_table")
    solution = solve_frame_assembly(frame)
    assert solution is not None and not solution.problems
    names = {cut.timber.ticket.kumiki_id: cut.timber.ticket.path for cut in frame.cut_timbers}
    trestle_steps = [step for step in solution.steps if step.name == "trestles"]
    keys, trestles = trestle_steps
    assert all(m.member_key not in names for m in keys.movements) and len(keys.movements) == 2
    assert {tuple(round(float(x), 6) for x in m.direction) for m in keys.movements} == {(0.0, 0.0, 1.0)}
    moved = {names[m.member_key]: round(float(m.direction[0]), 6) for m in trestles.movements}
    assert moved == {"West Trestle/Rising Leg": -1.0, "West Trestle/Falling Leg": -1.0,
                     "East Trestle/Rising Leg": 1.0, "East Trestle/Falling Leg": 1.0}
