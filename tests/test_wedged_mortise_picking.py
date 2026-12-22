"""Tests that a wedged mortise's edges can be picked, and that no pick lands on the air a cut removed."""

import importlib.util
from pathlib import Path

import numpy as np
import pytest

from kumiki.csg.analysis import Analysis
from kumiki.csg.cutcsg import CSGFeatureType, FeatureTestTolerances
from kumiki.csg.triangles import triangulate_cutcsg
from kumiki.timber import Frame
from kumiki.viewer import picking
from kumiki.viewer.rule_at_home import Float3

_PATTERNS = Path(__file__).resolve().parents[1] / "patterns"


def _pattern(file, name):
    spec = importlib.util.spec_from_file_location(f"wedged_picking_{Path(file).stem}", _PATTERNS / file)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return getattr(module, name)


_JOINTS = {
    "blind": ("mixed/mortise_and_tenon_joints_patterns.py", "blind_wedged_tenon"),
    "through": ("mixed/mortise_and_tenon_joints_patterns.py", "through_wedged_tenon"),
    "angled": ("mixed/mortise_and_tenon_joints_patterns.py", "angled_blind_wedged_tenon"),
    "half_dovetail": ("basic_joints_patterns.py", "example_basic_wedged_half_dovetail_mortise_and_tenon_joint"),
}


@pytest.fixture(scope="module", params=_JOINTS)
def solids(request):
    """Return each timber's cut tree and mesh, by timber name."""
    frame = Frame.from_joints([_pattern(*_JOINTS[request.param])()])
    trees = {cut.timber.ticket.path: cut.render_timber_with_cuts_csg_local() for cut in frame.cut_timbers}
    return {name: (tree, triangulate_cutcsg(tree).mesh) for name, tree in trees.items()}


def _on_sides(points, mesh):
    """Return how many of the mesh's outer planes each point lies on."""
    low, high = mesh.bounds
    return ((abs(points - low) < 1e-6) | (abs(points - high) < 1e-6)).sum(-1)


def test_every_edge_of_the_mortise_can_be_picked(solids):
    tree, mesh = solids["receiving_timber"]
    ends = mesh.vertices[mesh.face_adjacency_edges[mesh.face_adjacency_angles > 1e-3]]
    middles = ends.mean(axis=1)
    lengths = np.linalg.norm(ends[:, 1] - ends[:, 0], axis=1)
    of_the_mortise = middles[(_on_sides(middles, mesh) < 2) & (lengths > 1e-3)]
    assert len(of_the_mortise) > 8
    for middle in of_the_mortise:
        hits = picking.features_at_point(tree, Float3(*middle), 1e-4, FeatureTestTolerances(face=1e-4, edge=1e-4, point=1e-4))
        assert any(hit.feature.real and hit.feature.feature_type() is CSGFeatureType.EDGE for hit in hits), middle


def test_edges_and_corners_are_only_found_on_the_surface(solids):
    tolerances = FeatureTestTolerances(face=1e-4, edge=0.004, point=0.006)
    for tree, mesh in solids.values():
        cut_faces = np.flatnonzero(_on_sides(mesh.triangles_center, mesh) == 0)
        analysis = Analysis()
        for face in cut_faces:
            at, normal = mesh.triangles_center[face], mesh.face_normals[face]
            look = -normal + 0.7 * mesh.triangles[face][0] / np.linalg.norm(mesh.triangles[face][0])
            look /= np.linalg.norm(look)
            ray = (Float3(*(at - look)), Float3(*look))
            for found in picking.features_near_ray(tree, Float3(*at), tolerances, ray, analysis=analysis):
                if found.hit.feature.real and found.hit.feature.feature_type() is not CSGFeatureType.FACE:
                    assert tree.is_point_on_boundary(found.place.v3(), eps=1e-4), found.hit.feature.name


def test_a_click_on_a_cut_face_names_a_face_there(solids):
    for tree, mesh in solids.values():
        for face in np.flatnonzero(_on_sides(mesh.triangles_center, mesh) == 0):
            at = Float3(*mesh.triangles_center[face])
            _path, _node, label = picking.navigate(tree, at, 1e-4, False, [])
            faces = [hit.feature.name for hit in picking.features_at_point(tree, at, 1e-4)
                     if hit.feature.feature_type() is CSGFeatureType.FACE]
            assert label in faces
