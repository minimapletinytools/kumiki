"""Taking a joint apart by its solved steps must not pass one timber through another."""

from itertools import combinations

import numpy as np
import pytest
from manifold3d import Manifold, Mesh64

import patterns.basic_joints_patterns as basic_patterns
from kumiki import solve_frame_assembly
from kumiki.frame_decorators import module_patterns
from kumiki.kigumi_at_home import RenderMode, _cut_timber_to_trimesh

# The joints that take two moves, and the wedged half dovetails, whose one move is sloped.
PATHS = [
    "basic_joints/blind_housed_dovetail_joint",
    "basic_joints/half_blind_tenoned_dadoed_rabbeted_scarf_joint",
    "basic_joints/blind_dadoed_and_rebated_scarf_joint",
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
