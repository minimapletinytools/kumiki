"""A file of patterns shown as one grid comes apart pattern by pattern, each as it does alone."""

import numpy as np

import patterns.basic_joints_patterns as basic_patterns
from kumiki import solve_frame_assembly
from kumiki.frame_decorators import module_patterns
from kumiki.librarian import build_pattern_grid_frame


def _travel(solution):
    gone = {}
    for step in solution.steps:
        for move in step.movements:
            if move.rotation is None:
                gone[move.member_key] = gone.get(move.member_key, 0) + (
                    np.array(move.direction, dtype=float).ravel() * float(move.distance))
    return gone


def test_each_pattern_in_a_grid_comes_apart_as_it_does_alone():
    patterns = module_patterns(basic_patterns)[0]
    grid = build_pattern_grid_frame(patterns)
    solution = solve_frame_assembly(grid)
    assert solution is not None and not solution.problems
    in_grid = _travel(solution)
    grid_keys = iter(cut.timber.ticket.kumiki_id for cut in grid.cut_timbers)
    moved = 0
    for pattern in patterns:
        alone_frame = pattern.raise_at()
        alone_solution = solve_frame_assembly(alone_frame)
        alone = _travel(alone_solution) if alone_solution is not None else {}
        for cut in alone_frame.cut_timbers:
            expected = alone.get(cut.timber.ticket.kumiki_id, np.zeros(3))
            assert np.allclose(in_grid.get(next(grid_keys), np.zeros(3)), expected, atol=1e-9), pattern.path
            moved += bool(np.linalg.norm(expected) > 0)
    assert moved > 50
