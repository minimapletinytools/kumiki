"""Cuts whose faces coincide with the timber's, or each other's, at an angle mesh without slivers."""

import importlib.util
from pathlib import Path

import numpy as np
import pytest

import kumiki.csg.triangles as triangles
import kumiki.example_shavings as example_shavings
from kumiki import create_v2, inches
from kumiki.frame_decorators import module_patterns

PATTERNS = Path(__file__).resolve().parents[1] / "patterns"
# (pattern file, pattern path, canonical stock to build it from, or None for the default).
# The angled dovetail corner is built from 4"x5" stock: on square 4"x4" stock the plain mesher
# happens to leave it no slivers, so there would be nothing for the detached meshing to fix.
ANGLED = [
    ("corner/dovetail_corner_joint_patterns.py", "corner/dovetail_corner_joint/angled", (4, 5)),
    ("corner/plain_corner_lap_joint_patterns.py", "corner/plain_corner_lap_joint/angled", None),
    ("mixed/mortise_and_tenon_joints_patterns.py", "mixed/mortise_and_tenon/joint_plane_aligned_notched_2sided", None),
]


def _use_stock(monkeypatch, stock):
    """Make the canonical example helpers build `stock` (width, height in inches) timbers."""
    if stock is not None:
        monkeypatch.setattr(example_shavings, "_CANONICAL_EXAMPLE_TIMBER_SIZE",
                            create_v2(inches(stock[0]), inches(stock[1])))


def _sliver_count(mesh, least: float = 1e-12) -> int:
    """Count faces with an opposite-facing face under them `least` to a micron away.

    Smaller gaps are rounding in the last digits, left where two cutters that are not convex touch.
    """
    normals, triangles_ = mesh.face_normals, mesh.triangles
    centers = triangles_.mean(axis=1)
    offsets = np.einsum("ij,ij->i", normals, centers)
    count = 0
    for i in range(len(normals)):
        gaps = np.abs(offsets + offsets[i])
        for j in np.flatnonzero((normals @ normals[i] < -0.999999) & (gaps < 1e-6) & (gaps >= least)):
            a, b, c = triangles_[j]
            point = centers[i] - normals[j] * (normals[j] @ centers[i] - offsets[j])
            v0, v1, v2 = b - a, c - a, point - a
            d00, d01, d11 = v0 @ v0, v0 @ v1, v1 @ v1
            den = d00 * d11 - d01 * d01
            if den <= 0:
                continue
            v = (d11 * (v2 @ v0) - d01 * (v2 @ v1)) / den
            w = (d00 * (v2 @ v1) - d01 * (v2 @ v0)) / den
            if v > 1e-9 and w > 1e-9 and v + w < 1 - 1e-9:
                count += 1
                break
    return count


def _meshes(source: str, path: str):
    spec = importlib.util.spec_from_file_location("coplanar_" + Path(source).stem, PATTERNS / source)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    patterns, _ = module_patterns(module)
    pattern = next(pattern for pattern in patterns if pattern.path == path)
    return [triangles.triangulate_cutcsg(cut.render_timber_with_cuts_csg_local()).mesh
            for cut in pattern.raise_at().cut_timbers]


@pytest.mark.parametrize("source,path,stock", ANGLED, ids=[path for _, path, _ in ANGLED])
def test_angled_cuts_leave_no_slivers(source, path, stock, monkeypatch):
    _use_stock(monkeypatch, stock)
    detached = _meshes(source, path)
    assert all(mesh.is_watertight for mesh in detached)
    assert sum(_sliver_count(mesh) for mesh in detached) == 0

    monkeypatch.setattr(triangles, "TRIANGLES_DETACH_COPLANAR_CUTS", False)
    plain = _meshes(source, path)
    assert sum(_sliver_count(mesh) for mesh in plain) > 0
    for mesh, plain_mesh in zip(detached, plain):
        assert mesh.volume == pytest.approx(plain_mesh.volume, rel=1e-6)


def test_a_timber_open_past_its_end_cut_meshes_only_that_far(monkeypatch):
    source, path, stock = ANGLED[0]
    _use_stock(monkeypatch, stock)
    spec = importlib.util.spec_from_file_location("coplanar_ends", PATTERNS / source)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    pattern = next(pattern for pattern in module_patterns(module)[0] if pattern.path == path)
    for cut in pattern.raise_at().cut_timbers:
        csg = cut.render_timber_with_cuts_csg_local()
        assert csg.base.start_distance is None
        base = triangles.triangulate_cutcsg(triangles._end_at_end_cuts(csg.base, csg.subtract)).mesh
        assert base.extents.max() < 2.0

    near = _meshes(source, path)
    monkeypatch.setattr(triangles, "TRIANGLES_END_OPEN_BASE_AT_END_CUTS", False)
    for mesh, far_mesh in zip(near, _meshes(source, path)):
        assert mesh.volume == pytest.approx(far_mesh.volume, rel=1e-9)


def _box(low, high):
    import trimesh
    box = trimesh.creation.box(extents=np.subtract(high, low))
    box.apply_translation(np.add(low, high) / 2)
    return box


def test_cutters_that_coincide_with_nothing_are_left_as_they_are():
    from kumiki.csg.coplanar_cuts import detach_coplanar_cuts

    base = _box((0, 0, 0), (1, 1, 1))
    through = [_box((0.2, 0.2, -1), (0.4, 0.4, 2)), _box((0.6, 0.6, -1), (0.8, 0.8, 2))]
    assert all(after is before for after, before in zip(detach_coplanar_cuts(base, through), through))
    # One lying in the base's top face is swept out past it; of two back to back, one is swept into the other.
    flush = _box((0.2, 0.2, 0.5), (0.4, 0.4, 1))
    assert detach_coplanar_cuts(base, [flush])[0].bounds[1][2] > 1.5
    left, _ = detach_coplanar_cuts(base, [_box((0.2, 0.2, -1), (0.4, 0.4, 2)), _box((0.4, 0.2, -1), (0.6, 0.4, 2))])
    assert left.bounds[1][0] > 0.4


def test_a_cutter_of_two_bodies_is_told_from_one():
    import trimesh
    from kumiki.csg.coplanar_cuts import _is_one_body

    one, other = _box((0, 0, 0), (1, 1, 1)), _box((2, 0, 0), (3, 1, 1))
    assert _is_one_body(one)
    assert not _is_one_body(trimesh.util.concatenate([one, other]))
    assert _is_one_body(trimesh.creation.cylinder(radius=1, height=2, sections=64))


def test_a_turned_timber_meshes_as_cleanly_as_a_square_one():
    from kumiki import (
        Frame, TimberLongFace, TimberEnd, TimberTicket, create_timber, create_v2, create_v3, cos, sin, degrees, inches, scalar,
        cut_basic_lapped_gooseneck_joint_on_aligned_timbers,
    )

    def face_counts(turn):
        def post(bottom_z, name):
            return create_timber(
                length=inches(30), size=create_v2(inches(4), inches(5)),
                bottom_position=create_v3(scalar(0), scalar(0), bottom_z),
                length_direction=create_v3(scalar(0), scalar(0), scalar(1)),
                width_direction=create_v3(cos(turn), sin(turn), scalar(0)), ticket=TimberTicket(path=name))
        joint = cut_basic_lapped_gooseneck_joint_on_aligned_timbers(
            gooseneck_timber=post(inches(30), "upper"), receiving_timber=post(scalar(0), "lower"),
            receiving_timber_end=TimberEnd.TOP, gooseneck_timber_face=TimberLongFace.RIGHT)
        meshes = [cut.get_triangle_mesh_global() for cut in Frame.from_joints([joint], name="post").cut_timbers]
        assert all(mesh.is_watertight for mesh in meshes)
        assert len(meshes) == 2
        return [len(mesh.faces) for mesh in meshes]

    # World-space meshing of the turned post left some twenty zero-area faces in each half.
    assert face_counts(degrees(30)) == face_counts(degrees(0))


def test_a_cutter_that_is_not_convex_is_swept_out_of_the_base_too():
    from kumiki.csg.coplanar_cuts import detach_coplanar_cuts

    base = _box((0, 0, 0), (1, 1, 1))
    # An L lying in the base's top face, with its foot standing above it at one end.
    flat = triangles._run_boolean("difference", [_box((0.2, 0.2, 0.5), (0.8, 0.4, 1)), _box((0.4, 0.1, 0.7), (0.9, 0.5, 1.1))])
    tall = triangles._run_boolean("union", [_box((0.2, 0.2, 0.5), (0.8, 0.4, 1)), _box((0.2, 0.2, 0.9), (0.4, 0.4, 1.2))])
    swept, left = detach_coplanar_cuts(base, [flat, _box((0.2, 0.6, 0.5), (0.4, 0.8, 1))])[0], detach_coplanar_cuts(base, [tall])[0]
    assert swept.is_watertight and swept.bounds[1][2] > 1.5
    # Its top face has the foot in front of it, so it stays.
    assert left is tall
    for cutters in ([flat], [tall]):
        cut = triangles._run_boolean("difference", [base, *detach_coplanar_cuts(base, cutters)])
        plain = triangles._run_boolean("difference", [base, *cutters])
        assert cut.volume == pytest.approx(plain.volume, rel=1e-12)


def test_the_lapped_gooseneck_on_a_turned_post_has_no_slivers(monkeypatch):
    from kumiki import (Frame, TimberEnd, TimberLongFace, create_timber, create_v2, create_v3,
                        cut_basic_lapped_gooseneck_joint_on_aligned_timbers, degrees, inches)
    from kumiki.csg import coplanar_cuts
    from kumiki.csg.cutcsg import adopt_csg
    from kumiki.rule import Transform, cos, sin

    turn = degrees(45)
    up, width = create_v3(0, 0, 1), create_v3(cos(turn), sin(turn), 0)
    # Away from the origin: a post standing on it rounds to the same planes.
    lower, upper = (create_timber(bottom_position=create_v3(inches(32), 0, bottom), length=inches(30),
                                  size=create_v2(inches(4), inches(5)), length_direction=up, width_direction=width)
                    for bottom in (0, inches(30)))
    joint = cut_basic_lapped_gooseneck_joint_on_aligned_timbers(
        gooseneck_timber=upper, receiving_timber=lower, receiving_timber_end=TimberEnd.TOP,
        gooseneck_timber_face=TimberLongFace.RIGHT)

    def slivers() -> int:
        count = 0
        for cut in Frame.from_joints([joint]).cut_timbers:
            local = cut.render_timber_with_cuts_csg_local()
            world = triangles.triangulate_cutcsg(adopt_csg(cut.timber.transform, Transform.identity(), local)).mesh
            assert world.is_watertight
            assert world.volume == pytest.approx(triangles.triangulate_cutcsg(local).mesh.volume, rel=1e-6)
            count += _sliver_count(world, least=0.0)
        return count

    assert slivers() == 0
    # Its waste around the neck is not convex; swept only when convex, it leaves slivers.
    sweep = coplanar_cuts._sweep_out_of
    monkeypatch.setattr(coplanar_cuts, "_sweep_out_of", lambda base, cutter, reach: (
        sweep(base, cutter, reach) if coplanar_cuts._is_convex(cutter.mesh, cutter) else cutter))
    assert slivers() > 0


def test_overlap_asks_manifold_itself_not_trimesh(monkeypatch):
    """The web build's manifold3d has only what kumiki calls, which trimesh.boolean goes beyond."""
    import trimesh
    from kumiki.csg import coplanar_cuts

    def refuse(*args, **kwargs):
        raise AssertionError("trimesh.boolean was called")

    monkeypatch.setattr(trimesh.boolean, "intersection", refuse)
    box = trimesh.creation.box((1, 1, 1))
    near, far = box.copy(), box.copy()
    near.apply_translation((0.5, 0, 0))
    far.apply_translation((2, 0, 0))
    assert coplanar_cuts._overlap(box, near)
    assert not coplanar_cuts._overlap(box, far)
