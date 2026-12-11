"""Where a code drawing's dimensions go: Auto, Offset and Beside, worked out as offsets on the sheet."""

import numpy as np
import pytest

from kumiki import (Auto, Beside, CutTimber, DimensionSide, Drawing, Frame, Measure, Offset, create_timber, create_v2,
                    create_v3, mm, shop_drawing_viewports, SHOP_DRAWING_IDS)
from kumiki.csg.feature_paths import find_feature
from kumiki.drawings.auto_drawings import BASE_MM, PITCH_MM, _dim, sheet_views, with_placed_dimensions

FRONT = SHOP_DRAWING_IDS["front"]


@pytest.fixture(scope="module")
def beam():
    timber = create_timber(bottom_position=create_v3(0, 0, 0), length=mm(1000), size=create_v2(mm(100), mm(150)),
                           length_direction=create_v3(1, 0, 0), width_direction=create_v3(0, 1, 0), ticket="beam")
    cut = CutTimber(timber, cuts=[])
    return Frame(cut_timbers=[cut], name="beam"), cut


def _face(cut, name):
    found = find_feature(cut, [], name)
    assert found is not None
    return found


def _placed(beam, *placements):
    frame, cut = beam
    ends = _face(cut, "rptw.bottom"), _face(cut, "rptw.top")
    drawing = Drawing(name="beam", timbers=[cut.timber], viewports=shop_drawing_viewports(),
                      measurements={FRONT: [Measure(*ends, placement=placement) for placement in placements]})
    placed = with_placed_dimensions(drawing, frame)
    front = placed.viewport_name(FRONT)
    return list(placed.measurements_by_viewport()[front]), sheet_views(placed, [cut])[front]


def _offset(measure):
    assert isinstance(measure.placement, Offset) and measure.placement.offset is not None
    return float(measure.placement.offset)


def test_a_measure_is_placed_automatically_by_default(beam):
    frame, cut = beam
    assert Measure(_face(cut, "rptw.bottom"), _face(cut, "rptw.top")).placement == Auto()
    (measure,), _ = _placed(beam, Auto())
    assert isinstance(measure.placement, Offset) and measure.placement.offset


def test_an_offset_is_kept_as_written(beam):
    (measure,), _ = _placed(beam, Offset(0.25))
    assert measure.placement == Offset(0.25)


def test_lanes_beside_the_work_are_a_pitch_apart_on_the_side_asked_for(beam):
    measures, view = _placed(beam, Beside(DimensionSide.ABOVE, 1), Beside(DimensionSide.ABOVE, 2),
                             Beside(DimensionSide.BELOW, 1))
    first, second, below = (_offset(measure) * view.mm_per_world for measure in measures)
    assert abs(second) - abs(first) == pytest.approx(PITCH_MM, abs=0.5)
    assert np.sign(first) == np.sign(second) == -np.sign(below)


def test_lane_one_sits_a_base_gap_past_the_work(beam):
    frame, cut = beam
    (measure,), view = _placed(beam, Beside(DimensionSide.ABOVE, 1))
    found = _dim(0, measure, view, frame)
    assert found is not None
    dim, swapped = found
    offset = _offset(measure) * view.mm_per_world * (-1 if swapped else 1)
    line = dim.a + dim.away * offset
    corners = [cut.timber.transform.local_to_global(create_v3(x, y, z)) for x in (mm(-50), mm(50))
               for y in (mm(-75), mm(75)) for z in (0, mm(1000))]
    top = view.to_sheet(np.array([[float(v) for v in corner] for corner in corners]))[:, 1].min()
    assert top - line[1] == pytest.approx(BASE_MM, abs=0.6)


def test_a_side_the_dimension_runs_across_is_warned_about_and_placed_automatically(beam):
    with pytest.warns(UserWarning, match="can't go left of the work"):
        (measure,), _ = _placed(beam, Beside(DimensionSide.LEFT))
    assert isinstance(measure.placement, Offset)


def test_lanes_count_from_one():
    with pytest.raises(ValueError, match="count from 1"):
        Beside(DimensionSide.ABOVE, 0)


def test_a_view_at_a_scale_draws_at_that_scale_about_its_centre(beam):
    from kumiki import TimberFace, View, Viewport, columns, covering_page

    frame, cut = beam
    view = View.of_face(cut.timber, TimberFace.FRONT, scale=1 / 5, centre=create_v3(mm(100), 0, 0))
    drawing = Drawing(name="beam", timbers=[cut.timber], viewports=[covering_page(columns(
        Viewport(label="Detail", camera=view)))])
    sheet = sheet_views(drawing, [cut])["Detail"]
    assert sheet.mm_per_world == pytest.approx(1000 / 5)
    assert list(sheet.target) == pytest.approx([0.1, 0, 0])
    assert list(sheet.axes.look) == pytest.approx([-float(v) for v in cut.timber.get_face_direction_global(TimberFace.FRONT)])


def test_world_views_look_the_way_the_elevations_do():
    from kumiki import View

    assert [list(map(float, View.world(side).axes.right)) for side in ("front", "top")] == [[1, 0, 0], [1, 0, 0]]
    with pytest.raises(ValueError, match="one of"):
        View.world("north")


def _one_at_a_time(shape, triangles):
    """Mark the cells whose centres each triangle covers, one triangle at a time: what the grid must match."""
    cells = np.zeros(shape, dtype=bool)
    rows, cols = np.mgrid[0:shape[0], 0:shape[1]] + 0.5
    for (ax, ay), (bx, by), (cx, cy) in triangles:
        det = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
        if abs(det) < 1e-9:
            continue
        l1 = ((by - cy) * (cols - cx) + (cx - bx) * (rows - cy)) / det
        l2 = ((cy - ay) * (cols - cx) + (ax - cx) * (rows - cy)) / det
        cells |= (l1 >= -1e-6) & (l2 >= -1e-6) & (1 - l1 - l2 >= -1e-6)
    return cells


def test_the_material_grid_marks_every_cell_a_triangle_covers_large_small_or_off_the_edge():
    from kumiki.drawings.auto_drawings import MaterialGrid
    rng = np.random.default_rng(3)
    small = rng.uniform(0, 60, (200, 1, 2)) + rng.uniform(-3, 3, (200, 3, 2))
    long_thin = np.array([[[2, 5], [70, 6], [70, 8]], [[-10, -10], [90, 30], [-10, 30]]], float)
    flat = np.array([[[5, 5], [10, 10], [15, 15]]], float)
    triangles = np.concatenate([small, long_thin, flat])
    grid = MaterialGrid.__new__(MaterialGrid)
    grid.shape = (40, 64)
    grid.cells = np.zeros(grid.shape, dtype=bool)
    grid._fill(triangles)
    assert (grid.cells == _one_at_a_time(grid.shape, triangles)).all()


def test_the_material_grid_of_a_closed_mesh_told_so_is_that_of_all_its_triangles(beam):
    from kumiki.drawings.auto_drawings import CELL_MM, MaterialGrid, _world_mesh
    _, cut = beam
    _, view = _placed(beam, Auto())
    mesh = _world_mesh(cut)
    assert mesh is not None
    vertices, faces = mesh
    grid = MaterialGrid(view, [mesh], closed=True)
    every = (view.to_sheet(vertices) - grid.origin)[faces] / CELL_MM
    assert grid.cells.any() and (grid.cells == _one_at_a_time(grid.shape, every)).all()


def test_a_timbers_extent_and_mesh_are_worked_out_once_for_an_analysis(beam, monkeypatch):
    from kumiki.csg.analysis import Analysis
    from kumiki.drawings import auto_drawings, kigumi_drawing_view_helpers as helpers
    _, cut = beam
    calls = []
    monkeypatch.setattr(helpers, "_work_out_cut_extent", lambda *args, **kw: calls.append("extent") or (0.0, 1.0))
    analysis = Analysis()
    meshes = []
    for _ in range(3):
        assert helpers.cut_extent(cut, 1.0, analysis) == (0.0, 1.0)
        assert auto_drawings._world_mesh(cut, analysis) is not None
        meshes.append(cut.get_triangle_mesh_global(analysis))
    assert calls == ["extent"]
    assert meshes[0] is meshes[1] is meshes[2]
    assert cut.get_triangle_mesh_global() is not meshes[0]
    helpers.cut_extent(cut, 1.0)
    assert calls == ["extent", "extent"]


def test_a_cut_extent_is_the_cut_timbers_own_reach_along_its_length(beam):
    from kumiki.drawings import kigumi_drawing_view_helpers as helpers
    from kumiki.example_shavings import create_canonical_example_right_angle_corner_joint_timbers
    from kumiki.joints.workshop.basic_joints import cut_basic_plain_miter_joint

    _, cut = beam
    assert helpers.cut_extent(cut, 1.0) == (0.0, 1.0)
    # A miter's long point runs past the timber's bottom by half its height.
    mitered = Frame.from_joints(
        [cut_basic_plain_miter_joint(create_canonical_example_right_angle_corner_joint_timbers())]).cut_timbers[0]
    start, end = helpers.cut_extent(mitered, float(mitered.timber.length))
    assert start == pytest.approx(-float(mitered.timber.size[1]) / 2, abs=1e-9)
    assert end == pytest.approx(float(mitered.timber.length), abs=1e-9)
