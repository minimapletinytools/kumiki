"""Frame.with_measurements: 3D measurements written in a frame's code, and how the Kigumi runner shows them."""

import importlib.util
import json
import sys
from pathlib import Path

import pytest

from kumiki import TimberFace
from kumiki.drawings.measure import FROM_VIEWPORT, Measure, MeasurementKind, MeasurementOperation, MeasurementSpace
from patterns.structures.my_cute_frame import my_cute_frame


def _load_runner():
    """Import kigumi/runner.py by path: kigumi is not an installed package."""
    runner_path = Path(__file__).resolve().parent.parent / "kigumi" / "runner.py"
    spec = importlib.util.spec_from_file_location("kigumi_runner_frame_measurements", runner_path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def frame():
    return my_cute_frame()


def _sides(frame):
    return [frame.cut_timber_of(one) for one in frame.timbers_matching("Left Side", "Right Side")]


def test_a_measurement_with_nothing_said_is_a_distance_on_a_plane_of_its_own(frame):
    left, _ = _sides(frame)
    measured = frame.with_measurements([Measure(left.face(TimberFace.BOTTOM), left.face(TimberFace.TOP))])

    (measure,) = measured.measurements
    assert measure.kind == MeasurementKind(MeasurementOperation.DISTANCE, MeasurementSpace.THREE_D)
    assert measure.plane is not FROM_VIEWPORT
    # The plane holds the direction measured along: the timber's length.
    along = left.timber.get_length_direction_global()
    assert abs(float(measure.plane.normal.dot(along))) < 1e-9
    assert frame.measurements == ()


def test_faces_that_are_not_parallel_are_measured_as_an_angle(frame):
    left, _ = _sides(frame)
    back = frame.cut_timber_of(frame.timbers_matching("Back Cross")[0])
    measured = frame.with_measurements([Measure(left.face(TimberFace.LEFT), back.face(TimberFace.LEFT))])

    assert measured.measurements[0].kind.operation is MeasurementOperation.ANGLE


def test_measurements_are_added_to_those_the_frame_has(frame):
    left, right = _sides(frame)
    once = frame.with_measurements([Measure(left.face(TimberFace.BOTTOM), left.face(TimberFace.TOP))])
    twice = once.with_measurements([Measure(left.face(TimberFace.LEFT), right.face(TimberFace.RIGHT))])

    assert len(twice.measurements) == 2 and twice.measurements[0] == once.measurements[0]


def test_a_kind_taken_on_a_drawing_is_refused(frame):
    left, _ = _sides(frame)
    projected = MeasurementKind(MeasurementOperation.DISTANCE, MeasurementSpace.PROJECTED)
    with pytest.raises(ValueError, match="taken on a drawing"):
        frame.with_measurements([Measure(left.face(TimberFace.BOTTOM), left.face(TimberFace.TOP), kind=projected)])


def test_a_feature_of_another_build_is_refused(frame):
    stranger = _sides(my_cute_frame())[0]
    with pytest.raises(ValueError, match="3D measurements"):
        frame.with_measurements([Measure(stranger.face(TimberFace.BOTTOM), stranger.face(TimberFace.TOP))])


def _three_d(runner, frame, example_path=None, pending=None):
    drawings = runner.collect_drawings(frame, example_path, pending)
    found = [one for one in drawings if one["id"] == runner.THREE_D_MEASUREMENTS_ID]
    return found[0]["viewports"][0]["measurements"] if found else None


def test_the_runner_shows_them_in_the_3d_view_as_the_codes(frame):
    runner = _load_runner()
    left, right = _sides(frame)
    measured = frame.with_measurements([
        Measure(left.face(TimberFace.BOTTOM), left.face(TimberFace.TOP), label="side {value}"),
        Measure(left.face(TimberFace.LEFT), right.face(TimberFace.RIGHT)),
    ])

    shown = _three_d(runner, measured)
    assert [one["origin"] for one in shown] == [runner.ORIGIN_CODE, runner.ORIGIN_CODE]
    assert shown[0]["label"] == "side {value}"
    assert shown[0]["settled"]["value"] == {"unit": "length", "value": pytest.approx(0.6)}
    assert not any(one.get("unresolved") for one in shown)
    assert _three_d(runner, frame) is None


def test_they_are_not_written_to_the_drawings_file_and_sit_beside_those_made_by_hand(frame, tmp_path):
    runner = _load_runner()
    left, right = _sides(frame)
    measured = frame.with_measurements([Measure(left.face(TimberFace.BOTTOM), left.face(TimberFace.TOP))])
    example = tmp_path / "frame.py"
    example.write_text("")

    # Saved with nothing made by hand: no file.
    path = Path(runner.write_drawings_file(example, runner.collect_drawings(measured, example)))
    assert not path.exists()

    by_hand = _three_d(runner, frame.with_measurements(
        [Measure(left.face(TimberFace.LEFT), right.face(TimberFace.RIGHT))]))[0]
    pending = []
    runner.add_measurement(measured, example, pending, runner.THREE_D_MEASUREMENTS_ID,
                           runner.THREE_D_MEASUREMENTS_VIEWPORT,
                           {key: by_hand[key] for key in ("a", "b", "kind", "plane", "measureId")})
    shown = _three_d(runner, measured, example, pending)
    assert sorted(one["origin"] for one in shown) == [runner.ORIGIN_CODE, runner.ORIGIN_FILE]

    path = Path(runner.write_drawings_file(example, runner.collect_drawings(measured, example, pending)))
    (saved,) = json.loads(path.read_text())["drawings"]
    assert len(saved["viewports"][0]["measurements"]) == 1


def _slot(runner, frame, tmp_path):
    """What agent_measure reads of a runner slot."""
    from types import SimpleNamespace
    example = tmp_path / "frame.py"
    example.write_text("")
    return SimpleNamespace(frame=frame, file_path=example, pending_drawings=[], analysis=runner._new_analysis(),
                           finishing_job=None, finishing_done=True)


def test_the_agents_measure_is_shown_unsaved_and_says_what_it_measures(frame, tmp_path):
    runner = _load_runner()
    slot = _slot(runner, frame, tmp_path)
    ends = {"a": {"timber": "Left Side", "feature": "bottom"}, "b": {"timber": "Left Side", "feature": "top"}}

    made = runner.agent_measure(slot, {**ends, "label": "side {value}"})
    assert made["value"] == {"unit": "length", "value": pytest.approx(0.6)}
    assert (made["drawing"], made["viewport"]) == (runner.THREE_D_MEASUREMENTS_ID, runner.THREE_D_MEASUREMENTS_VIEWPORT)
    (shown,) = _three_d(runner, frame, slot.file_path, slot.pending_drawings)
    assert shown["origin"] == runner.ORIGIN_FILE and shown["label"] == "side {value}"
    # Unsaved: nothing is written until the drawings are saved.
    assert not runner._drawings_file_path(slot.file_path).exists()

    # The same pair again replaces it.
    runner.agent_measure(slot, {**ends, "label": "again"})
    assert [one["label"] for one in _three_d(runner, frame, slot.file_path, slot.pending_drawings)] == ["again"]

    assert runner.agent_measure(slot, {**ends, "remove": True})["removed"] is True
    assert not _three_d(runner, frame, slot.file_path, slot.pending_drawings)


def test_the_agents_measure_on_a_drawing_changes_a_dimension_the_code_declares(frame, tmp_path):
    runner = _load_runner()
    slot = _slot(runner, frame, tmp_path)
    scenes = runner._slot_drawings(slot)
    drawing = next(one for one in scenes if one["id"] != runner.THREE_D_MEASUREMENTS_ID
                   and any(view.get("measurements") for view in one["viewports"]))
    view = next(view for view in drawing["viewports"] if view.get("measurements"))
    declared = view["measurements"][0]

    # The ends as a selection gives them, with where they are and all.
    changed = runner.agent_measure(slot, {"a": declared["a"], "b": declared["b"],
                                          "drawing": drawing["name"], "viewport": view["id"], "label": "overall {value}",
                                          "placement": {"offset": 0.05}})
    assert changed["drawing"] == drawing["id"] and changed["value"]["unit"] == "length"
    after = next(one for one in runner._slot_drawings(slot) if one["id"] == drawing["id"])
    measures = next(one for one in after["viewports"] if one["id"] == view["id"])["measurements"]
    overridden = [one for one in measures if one["origin"] == runner.ORIGIN_OVERRIDDEN]
    assert len(measures) == len(view["measurements"]) and len(overridden) == 1
    assert overridden[0]["label"] == "overall {value}" and overridden[0]["placement"]["offset"] == pytest.approx(0.05)


def test_the_agents_measure_says_what_it_cannot_find(frame, tmp_path):
    runner = _load_runner()
    slot = _slot(runner, frame, tmp_path)
    top = {"timber": "Left Side", "feature": "top"}
    with pytest.raises(ValueError, match="The timbers are: .*Left Side"):
        runner.agent_measure(slot, {"a": {"timber": "Nope", "feature": "top"}, "b": top})
    with pytest.raises(ValueError, match="no feature 'lid'"):
        runner.agent_measure(slot, {"a": {"timber": "Left Side", "feature": "lid"}, "b": top})
    with pytest.raises(ValueError, match="The drawings are: "):
        runner.agent_measure(slot, {"a": {"timber": "Left Side", "feature": "bottom"}, "b": top, "drawing": "nope"})
    with pytest.raises(ValueError, match="'distance' or 'angle'"):
        runner.agent_measure(slot, {"a": {"timber": "Left Side", "feature": "bottom"}, "b": top, "kind": "height"})
