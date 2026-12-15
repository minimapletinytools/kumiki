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
    ("patterns/structures/tinyhouse120.py", "example", 18),
    ("hidden_structures/assembly_preview_demo.py", "assembly_preview_demo", 4),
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


def test_the_tiny_house_walls_leave_whole():
    frame = _frame("patterns/structures/tinyhouse120.py", "example")
    solution = solve_frame_assembly(frame)
    assert solution is not None
    names = {cut.timber.ticket.kumiki_id: cut.timber.ticket.path for cut in frame.cut_timbers}
    front_wall = [step for step in solution.steps if step.name == "front wall"][-1]
    moved = {names[m.member_key]: tuple(round(float(x), 6) for x in m.direction)
             for m in front_wall.movements if m.member_key in names}
    assert len(moved) == 12 and set(moved.values()) == {(0.0, -1.0, 0.0)}
    assert {"Front-Left Corner Post", "Mid-Height Front Beam", "Front Bottom Beam 2"} <= set(moved)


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
