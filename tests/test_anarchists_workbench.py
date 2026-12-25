"""Tests for the Anarchist's Workbench pattern: its parts, and that no parts or pegs overlap."""

import warnings
from itertools import combinations

import numpy as np
from manifold3d import Manifold, Mesh64

from kumiki.kigumi_at_home import RenderMode, _accessory_to_trimesh, _cut_timber_to_trimesh
from patterns.structures.anarchists_workbench import anarchists_workbench

# Overlaps smaller than this are rounding in the meshes.
SLIVER = 1e-9


def _manifold(mesh) -> Manifold:
    return Manifold(Mesh64(vert_properties=np.array(mesh.vertices, dtype=np.float64, order="C"),
                           tri_verts=np.array(mesh.faces, dtype=np.uint64, order="C")))


def _solid(cut_timber) -> Manifold:
    return _manifold(_cut_timber_to_trimesh(cut_timber, RenderMode.FULL_CUTS))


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


def test_no_two_pegs_overlap():
    pegs = [_manifold(_accessory_to_trimesh(peg)) for peg in _bench().accessories]
    assert len(pegs) == 8
    assert [(a, b) for a, b in combinations(range(len(pegs)), 2) if (pegs[a] ^ pegs[b]).volume() > SLIVER] == []


def test_each_peg_is_clear_of_every_part_but_the_tenon_it_drawbores():
    bench = _bench()
    solids = {cut.timber.ticket.path: _solid(cut) for cut in bench.cut_timbers}
    for peg in bench.accessories:
        peg_solid = _manifold(_accessory_to_trimesh(peg))
        touched = [path for path, solid in solids.items() if (peg_solid ^ solid).volume() > SLIVER]
        assert len(touched) == 1 and touched[0].endswith("Stretcher")
