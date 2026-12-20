"""Note: a measurement that is only text, on a drawing's sheet or laid in a plane in the 3D view."""

import importlib.util
import sys
from dataclasses import replace
from pathlib import Path

import pytest

from kumiki import FLOOR_PLANE, Measure, Note, TimberFace, create_v3, mm
from kumiki.drawings.drawing import Drawing, shop_drawing_viewports
from kumiki.drawings.measure import MeasurementPlane
from kumiki.drawings.note import DEFAULT_SHEET_FONT_SIZE, DEFAULT_WORLD_FONT_SIZE, placed_note
from patterns.structures.my_cute_frame import my_cute_frame


def _load_runner():
    """Import kigumi/runner.py by path: kigumi is not an installed package."""
    runner_path = Path(__file__).resolve().parent.parent / "kigumi" / "runner.py"
    spec = importlib.util.spec_from_file_location("kigumi_runner_notes", runner_path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def frame():
    return my_cute_frame()


def _placed(note, frame, in_three_d) -> dict:
    placed = placed_note(note, frame, in_three_d)
    assert placed is not None
    return placed


def _left(frame):
    return frame.cut_timber_of(frame.timbers_matching("Left Side")[0])


def test_a_note_needs_text_and_sizes_above_zero():
    with pytest.raises(ValueError, match="some text"):
        Note(" ", anchor=(0, 0, 0))
    with pytest.raises(ValueError, match="font_size"):
        Note("a", anchor=(0, 0, 0), font_size=mm(0))
    with pytest.raises(ValueError, match="box_size"):
        Note("a", anchor=(0, 0, 0), box_size=(mm(10), mm(0)))


def test_a_3d_note_lies_on_the_floor_unless_it_names_a_plane(frame):
    left = _left(frame)
    on_floor = _placed(Note("slab", anchor=(1, 2, 0)), frame, True)
    assert on_floor["at"] == [1.0, 2.0, 0.0] and on_floor["space"] == "world"
    assert on_floor["right"] == [1.0, 0.0, 0.0] and on_floor["up"] == [0.0, 1.0, 0.0]
    assert on_floor["fontSize"] == pytest.approx(float(DEFAULT_WORLD_FONT_SIZE))

    # On a wall the text reads level: up is the world's.
    on_face = _placed(Note("side", anchor=left.face(TimberFace.RIGHT), plane=left.face(TimberFace.RIGHT),
                               font_size=mm(20), box_size=(mm(200), mm(80)), offset=(mm(5), mm(10))), frame, True)
    assert on_face["up"] == pytest.approx([0.0, 0.0, 1.0])
    assert abs(on_face["right"][2]) < 1e-9
    assert (on_face["fontSize"], on_face["boxSize"], on_face["offset"]) == (
        pytest.approx(0.02), pytest.approx([0.2, 0.08]), pytest.approx([0.005, 0.01]))

    tilted = _placed(Note("x", anchor=(0, 0, 0), plane=MeasurementPlane(at=create_v3(0, 0, 0), normal=create_v3(0, -1, 0))), frame, True)
    assert tilted["right"] == pytest.approx([1.0, 0.0, 0.0]) and tilted["up"] == pytest.approx([0.0, 0.0, 1.0])
    assert _placed(Note("y", anchor=(0, 0, 0), plane=FLOOR_PLANE), frame, True)["up"] == [0.0, 1.0, 0.0]


def test_a_note_in_the_plane_of_a_feature_that_is_not_flat_is_refused(frame):
    left = _left(frame)
    edge = left.edge(left.face(TimberFace.RIGHT), left.face(TimberFace.FRONT))
    with pytest.raises(ValueError, match="not flat"):
        _placed(Note("x", anchor=(0, 0, 0), plane=edge), frame, True)


def test_a_drawings_note_is_on_the_sheet_and_takes_no_plane(frame):
    left = _left(frame)
    note = Note("LEFT SIDE", anchor=left.face(TimberFace.BOTTOM))
    placed = _placed(note, frame, False)
    assert placed["space"] == "sheet" and "right" not in placed
    assert placed["fontSize"] == pytest.approx(float(DEFAULT_SHEET_FONT_SIZE))

    with pytest.raises(ValueError, match="lie on the sheet"):
        Drawing(name="d", timbers=[left.timber], measurements={"Front": [replace(note, plane=FLOOR_PLANE)]})


def test_a_note_at_a_feature_of_another_build_is_refused(frame):
    stranger = _left(my_cute_frame())
    with pytest.raises(ValueError, match="3D measurements"):
        frame.with_measurements([Note("x", anchor=stranger.face(TimberFace.TOP))])
    with pytest.raises(ValueError, match="note"):
        replace(frame, drawings=[Drawing(name="d", timbers=[_left(frame).timber],
                                         measurements={"Front": [Note("x", anchor=stranger.face(TimberFace.TOP))]})])


def test_the_runner_sends_notes_with_their_views_and_never_saves_them(frame, tmp_path):
    runner = _load_runner()
    left = _left(frame)
    noted = Drawing(name="noted", timbers=[left.timber], viewports=shop_drawing_viewports(),
                    measurements={"Front": [Note("LEFT SIDE", anchor=left.face(TimberFace.BOTTOM)),
                                            Measure(left.face(TimberFace.BOTTOM), left.face(TimberFace.TOP))]})
    # Dimensions and notes are written in the same lists.
    built = replace(frame, drawings=[noted]).with_measurements([
        Note("FLOOR", anchor=(0, 0, 0)), Measure(left.face(TimberFace.BOTTOM), left.face(TimberFace.TOP))])
    assert [type(one).__name__ for one in built.measurements] == ["Note", "Measure"]
    example = tmp_path / "frame.py"
    example.write_text("")

    drawings = {one["id"]: one for one in runner.collect_drawings(built, example)}
    front = next(view for view in drawings["noted"]["viewports"] if view["id"] == "Front")
    assert [(note["text"], note["space"], note["origin"]) for note in front["notes"]] == [("LEFT SIDE", "sheet", "code")]
    assert len(front["measurements"]) == 1 and noted.measurements_by_viewport()["Front"][0].anchor_a is not None
    assert all("notes" not in view for view in drawings["noted"]["viewports"] if view["id"] != "Front")
    (in_three_d,) = drawings[runner.THREE_D_MEASUREMENTS_ID]["viewports"]
    assert [note["text"] for note in in_three_d["notes"]] == ["FLOOR"] and len(in_three_d["measurements"]) == 1

    assert not Path(runner.write_drawings_file(example, list(drawings.values()))).exists()
    assert runner.THREE_D_MEASUREMENTS_ID not in {one["id"] for one in runner.collect_drawings(frame, example)}
