"""The dovetailed sawhorse's router templates: the leg template's square wide end, its runouts, and the
switch that shows them in the viewer."""

import importlib.util
import math
import sys
from pathlib import Path

import numpy as np
import pytest

from kumiki import Kigumi, TimberFace
from kumiki.csg.triangles import mesh_cutcsg
from kumiki_designs import EXAMPLES as DESIGNS

PATTERN = DESIGNS / "woodworking" / "dovetailed_sawhorse.py"


@pytest.fixture(scope="module")
def sawhorse():
    spec = importlib.util.spec_from_file_location("sawhorse_for_templates", PATTERN)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules["sawhorse_for_templates"] = module
    spec.loader.exec_module(module)
    frame = module.dovetailed_sawhorse()
    leg = next(cut for cut in frame.cut_timbers if cut.timber.ticket.path == "leg +x +y")
    joint = next(j for j in frame.source_joints if j.cuttings["dovetail_timber"].timber is leg.timber)
    return module, frame, leg.timber, joint


def _leg_template(sawhorse, wide_mm=None, narrow_mm=None):
    module, frame, leg, joint = sawhorse
    values = {}
    if wide_mm is not None:
        values["leg_template_wide_runout"] = {"value": wide_mm / 1000}
    if narrow_mm is not None:
        values["leg_template_narrow_runout"] = {"value": narrow_mm / 1000}
    beam = frame.cut_timbers[0].timber
    _, tail = module._templates(beam, leg, joint.cuttings["receiving_timber"], module.ROUTER_TEMPLATE.resolve(values))
    return mesh_cutcsg(tail).mesh


def _along_leg(sawhorse, mesh):
    up = np.array([float(v) for v in sawhorse[2].get_length_direction_global()])
    along = mesh.vertices @ up
    return float(along.min()), float(along.max())


def test_the_leg_template_s_wide_end_is_square_to_the_leg(sawhorse):
    mesh = _leg_template(sawhorse)
    leg = sawhorse[2]
    up = np.array([float(v) for v in leg.get_length_direction_global()])
    across = np.array([float(v) for v in leg.get_face_direction_global(TimberFace.FRONT)])
    # The faces through the template's thickness, by how far each turns from the leg's length.
    sides = [normal for normal in mesh.face_normals if abs(normal @ across) < 1e-6]
    angles = {round(math.degrees(math.acos(min(1.0, abs(float(normal @ up))))), 2) for normal in sides}
    assert 0.0 in angles, f"no end square to the leg among {sorted(angles)}"


def test_each_runout_carries_its_end_that_far_along_the_leg(sawhorse):
    low, high = _along_leg(sawhorse, _leg_template(sawhorse, 0, 0))
    wide_low, wide_high = _along_leg(sawhorse, _leg_template(sawhorse, 50, 0))
    narrow_low, narrow_high = _along_leg(sawhorse, _leg_template(sawhorse, 0, 50))
    assert (low - wide_low, wide_high - high) == pytest.approx((0.05, 0.0), abs=1e-4)
    assert narrow_low == pytest.approx(low, abs=1e-4)
    # The narrow end isn't square to the leg, so it moves up the leg a hair less than at its corner.
    assert narrow_high - high == pytest.approx(0.05, abs=1e-3)


def test_the_templates_are_shown_only_when_asked(sawhorse, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    tool = sawhorse[1].tools[0]
    for show, count in ((True, 4), (False, 0)):
        kigumi = Kigumi()
        tool.call({"add_jigs_and_accessories": {"value": show}}, kigumi=kigumi)
        assert len(kigumi.extra_accessories) == count
    assert len(list((tmp_path / "kigumi_exports" / "dovetailed_sawhorse").glob("*.stl"))) == 4


def _loops(segments: np.ndarray):
    """Closed loops of a slice's line segments, each as an array of its points."""
    key = lambda point: tuple(np.round(point, 7))
    links = {}
    for a, b in segments:
        links.setdefault(key(a), []).append(key(b))
        links.setdefault(key(b), []).append(key(a))
    seen, loops = set(), []
    for start in links:
        if start in seen:
            continue
        loop, here = [], start
        while here not in seen:
            seen.add(here)
            loop.append(here)
            here = next((n for n in links[here] if n not in seen), here)
        loops.append(np.array(loop))
    return loops


def test_the_beam_template_guides_all_the_way_round(sawhorse):
    # Above the neck's plane the template is one frame round the opening, not rails beside it: sliced
    # there, one outline lies inside the other.
    import trimesh
    from kumiki.csg.cutcsg import adopt_csg
    module, frame, leg, joint = sawhorse
    beam = frame.cut_timbers[0].timber
    socket = joint.cuttings["receiving_timber"]
    # No support strips: one would split the opening.
    beam_template, _ = module._templates(beam, leg, socket, module.ROUTER_TEMPLATE.resolve({"supports": 0}))
    mesh = mesh_cutcsg(beam_template).mesh
    dovetail = adopt_csg(beam.transform, None, socket.negative_csg)
    neck = {f.name: f for f in dovetail.get_declared_features()}["dovetail_neck"].locate_simple_unbounded(dovetail)
    point = np.array([float(v) for v in neck.point])
    normal = np.array([float(v) for v in neck.normal])
    beam_middle = np.array([float(v) for v in beam.get_bottom_position_global()]) \
        + np.array([float(v) for v in beam.get_length_direction_global()]) * float(beam.length) / 2
    away = -np.sign((beam_middle - point) @ normal) * normal    # the template's top side, off the beam
    top = float(module.ROUTER_TEMPLATE.resolve({}).length("top_depth"))
    segments = trimesh.intersections.mesh_plane(mesh, away, point + away * top / 2)
    loops = _loops(segments)
    assert len(loops) == 2

    def inside(inner, outer):
        lo, hi = outer.min(axis=0), outer.max(axis=0)
        return bool(np.all(inner.min(axis=0) >= lo - 1e-9) and np.all(inner.max(axis=0) <= hi + 1e-9))

    assert inside(loops[0], loops[1]) or inside(loops[1], loops[0])


def test_the_beam_template_s_corners_are_chamfered_unless_asked_not_to(sawhorse):
    module, frame, leg, joint = sawhorse
    beam = frame.cut_timbers[0].timber
    socket = joint.cuttings["receiving_timber"]

    def volume(values):
        template, _ = module._templates(beam, leg, socket, module.ROUTER_TEMPLATE.resolve(values))
        return mesh_cutcsg(template).mesh.volume

    plain = volume({"chamfer_exiting_corners": {"value": False}})
    chamfered = volume({})    # on by default
    t = module.ROUTER_TEMPLATE.resolve({})
    thickness = float(t.length("top_depth") + t.length("bottom_depth"))
    along_ends, along_flanks = (float(size) for size in module.CORNER_CHAMFER)
    # Each chamfer leaves a corner triangle of template, at most half the rectangle of its two sides.
    assert 0 < chamfered - plain <= 4 * along_ends * along_flanks / 2 * thickness * 1.01


def test_the_chamfer_runs_further_along_the_ends_than_the_flanks(sawhorse):
    import numpy as np
    module = sawhorse[0]
    # A tall opening: its top and bottom are the short edges, facing up and down.
    tall = [(0.0, 0.0), (0.03, 0.0), (0.03, 0.1), (0.0, 0.1)]
    sizes = module._ends_and_flanks(tall, np.array([0.0, 1.0]), 0.010, 0.005)
    assert sizes == [0.010, 0.005, 0.010, 0.005]
    corners = module._chamfer(tall, sizes)
    assert corners[:2] == pytest.approx([(0.0, 0.005), (0.010, 0.0)])


def test_the_two_sided_template_is_open_between_its_rails_down_to_the_cut(sawhorse):
    # The bit runs on past the opening's ends, at every height from the bottom of the cut (the wide
    # face) up through the template: two sided, it meets no template there; four sided, it does.
    from kumiki.csg.cross_sections import cross_section_polygons, face_cross_section
    from kumiki.csg.cutcsg import ConvexPolygonExtrusion, ConvexPolygonSimpleLoft, FaceFeature, adopt_csg
    from kumiki.geometry import Plane
    from kumiki.rule import create_v3
    module, frame, leg, joint = sawhorse
    beam = frame.cut_timbers[0].timber
    socket = joint.cuttings["receiving_timber"]
    dovetail = adopt_csg(beam.transform, None, socket.negative_csg)
    assert isinstance(dovetail, (ConvexPolygonExtrusion, ConvexPolygonSimpleLoft))
    faces = {f.name: f for f in dovetail.get_declared_features()}
    neck = faces["dovetail_neck"].locate_simple_unbounded(dovetail)
    wide = faces["dovetail_wide_face"].locate_simple_unbounded(dovetail)
    assert isinstance(neck, Plane) and isinstance(wide, Plane) and isinstance(faces["dovetail_wide_face"], FaceFeature)
    wide_face = face_cross_section(faces["dovetail_wide_face"], dovetail, None, wide.point, float(beam.length))
    assert wide_face is not None
    (corners,) = cross_section_polygons(wide_face)
    centre = np.mean([np.array([float(v) for v in c]) for c in corners], axis=0)
    normal = np.array([float(v) for v in neck.normal])
    to_neck = (np.array([float(v) for v in neck.point]) - centre) @ normal
    up, depth = np.sign(to_neck) * normal, abs(float(to_neck))    # up: out of the beam, toward the neck
    axis = np.array([float(v) for v in dovetail.transform.orientation.matrix[:, 2]])
    axis = axis - (axis @ up) * up
    axis /= np.linalg.norm(axis)
    values = module.ROUTER_TEMPLATE.resolve({})
    top = float(values.length("top_depth"))
    probes = [centre + up * h + axis * s
              for h in np.linspace(0.0005, depth + top - 0.0005, 9)
              for s in np.linspace(-0.4, 0.4, 161)]

    def hits(sides):
        template, _ = module._templates(beam, leg, socket, module.ROUTER_TEMPLATE.resolve({"sides": {"value": sides}, "supports": 0}))
        return sum(template.contains_point(create_v3(*p)) for p in probes)

    assert hits("2 sided, left and right") == 0
    assert hits("4 sided") > 0


def test_trimmed_corners_leave_it_as_far_corner_to_corner_as_side_to_side(sawhorse):
    module = sawhorse[0]
    # Wider at the bottom, like the socket template: the bottom corners are the sharper ones.
    outside = [(-0.10, 0.0), (0.10, 0.0), (0.08, 0.2), (-0.08, 0.2)]
    opening = [(-0.05, 0.04), (0.05, 0.04), (0.04, 0.16), (-0.04, 0.16)]
    trimmed = np.array(module._trim_corners(outside, opening, np.array([0.0, 1.0])))
    assert len(trimmed) == 8
    for corner, opposite in ((0, 2), (1, 3)):
        diagonal = np.subtract(outside[corner], outside[opposite])
        diagonal /= np.linalg.norm(diagonal)
        assert np.ptp(trimmed @ diagonal) == pytest.approx(0.2)

    def lost(corner):
        return max(np.linalg.norm(trimmed - np.array(outside[corner]), axis=1).min(), 0)
    assert lost(0) > lost(3) > 0
