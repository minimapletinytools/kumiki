"""Tests for the Anarchist's Workbench pattern: its parts and that none of them overlap."""

import warnings
from itertools import combinations

import numpy as np
from manifold3d import Manifold, Mesh64

from kumiki.kigumi_at_home import RenderMode, _cut_timber_to_trimesh
from patterns.structures.anarchists_workbench import anarchists_workbench

# Overlaps smaller than this are rounding in the meshes.
SLIVER = 1e-9


def _solid(cut_timber) -> Manifold:
    mesh = _cut_timber_to_trimesh(cut_timber, RenderMode.FULL_CUTS)
    return Manifold(Mesh64(vert_properties=np.array(mesh.vertices, dtype=np.float64, order="C"),
                           tri_verts=np.array(mesh.faces, dtype=np.uint64, order="C")))


def _bench():
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return anarchists_workbench()


def test_the_bench_has_a_four_board_top_and_a_ten_board_tray():
    paths = [cut.timber.ticket.path for cut in _bench().cut_timbers]
    assert sorted(p for p in paths if p.startswith("Top/")) == [f"Top/Board {i}" for i in range(1, 5)]
    assert len([p for p in paths if p.startswith("Tray/")]) == 10
    assert len(paths) == 4 + 10 + 4 + 4


def test_no_two_parts_overlap():
    solids = {cut.timber.ticket.path: _solid(cut) for cut in _bench().cut_timbers}
    overlaps = [(a, b, (solids[a] ^ solids[b]).volume()) for a, b in combinations(sorted(solids), 2)]
    assert [(a, b) for a, b, volume in overlaps if volume > SLIVER] == []
