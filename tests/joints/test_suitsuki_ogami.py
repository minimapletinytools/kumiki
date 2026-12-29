"""The suitsuki ogami pattern: gable fascia boards held at the peak by a keyed dovetail batten."""

from itertools import combinations

import numpy as np
import pytest
from manifold3d import Manifold, Mesh64

from kumiki import solve_frame_assembly
from kumiki.kigumi_at_home import RenderMode, _cut_timber_to_trimesh
from kumiki.rule import degrees
from patterns.structural.gable_fascia.suitsuki_ogami import SUITSUKI_OGAMI, suitsuki_ogami

BEATS = 12
SLIVER = 100e-9


def _solid(cut_timber) -> Manifold:
    mesh = _cut_timber_to_trimesh(cut_timber, RenderMode.FULL_CUTS)
    return Manifold(Mesh64(vert_properties=np.array(mesh.vertices, dtype=np.float64, order="C"),
                           tri_verts=np.array(mesh.faces, dtype=np.uint64, order="C")))


def _overlap(solids) -> float:
    return max(abs((a ^ b).volume()) for a, b in combinations(solids.values(), 2))


@pytest.mark.parametrize("pitch", [20, 30, 60])
def test_pieces_fit_without_overlap_and_part_cleanly_in_the_planned_order(pitch):
    frame = suitsuki_ogami(SUITSUKI_OGAMI.resolve({"pitch": degrees(pitch)}))
    solids = {cut.timber.ticket.kumiki_id: _solid(cut) for cut in frame.cut_timbers}
    assert _overlap(solids) < SLIVER
    names = {cut.timber.ticket.kumiki_id: cut.timber.ticket.path for cut in frame.cut_timbers}

    solution = solve_frame_assembly(frame)
    assert solution is not None and not solution.problems
    leaving = [sorted(names[move.member_key] for move in step.movements) for step in solution.steps]
    assert leaving == [["left key", "right key"], ["batten"], ["left fascia board"]]
    for step in solution.steps:
        for _ in range(BEATS):
            for move in step.movements:
                solids[move.member_key] = solids[move.member_key].translate(
                    [float(v) * float(move.distance) / BEATS for v in move.direction])
            assert _overlap(solids) < SLIVER


def test_the_tongue_ends_flush_with_the_grooved_board():
    frame = suitsuki_ogami()
    width = float(SUITSUKI_OGAMI.resolve(None).length("board_width"))
    pitch = float(SUITSUKI_OGAMI.resolve(None).angle("pitch"))
    left = next(cut for cut in frame.cut_timbers if cut.timber.ticket.path == "left fascia board")
    vertices = np.asarray(_cut_timber_to_trimesh(left, RenderMode.FULL_CUTS).vertices)
    past_the_mitre = vertices[vertices[:, 0] > 1e-9]
    # Across the right board, from its centreline: inside its edges means within half its width.
    across = past_the_mitre @ np.array([np.sin(pitch), 0, np.cos(pitch)])
    assert len(past_the_mitre) and np.abs(across).max() <= width / 2 + 1e-9


def test_the_batten_ends_flush_with_the_boards_upper_edges_and_the_keys_leave_upward():
    frame = suitsuki_ogami()
    values = SUITSUKI_OGAMI.resolve(None)
    width, pitch = float(values.length("board_width")), float(values.angle("pitch"))
    batten = next(cut for cut in frame.cut_timbers if cut.timber.ticket.path == "batten")
    vertices = np.asarray(_cut_timber_to_trimesh(batten, RenderMode.FULL_CUTS).vertices)
    # Up across each board from its centreline: at most half its width means below its upper edge.
    for across in ([-np.sin(pitch), 0, np.cos(pitch)], [np.sin(pitch), 0, np.cos(pitch)]):
        assert (vertices @ np.array(across)).max() <= width / 2 + 1e-9
    solution = solve_frame_assembly(frame)
    assert solution is not None
    assert all(np.array(move.direction, dtype=float).ravel() @ [0, 0, 1] == pytest.approx(1)
               for move in solution.steps[0].movements)
