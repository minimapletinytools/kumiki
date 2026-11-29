"""Tests for where drawings come from (kigumi/runner.py).

A drawing is asked for in code, or written in the drawings file, or both -- and
which of those it is decides what the tree shows and what a save writes out. The
merge is small and the cases are easy to get subtly wrong, so they are pinned
here rather than found in the viewer.
"""

import importlib.util
import json
import sys
from pathlib import Path

import pytest

from kumiki.construction import create_timber
from kumiki.rule import create_v2, create_v3, mm
from kumiki.drawings.drawing import Drawing
from kumiki.drawings.measure import Measure
from kumiki.identity import (DerivedFeaturePath, DrawingId, FeaturePath, FeatureRef,
                             JointPath, MeasurementId, ViewportId,
                             ResolvedJointPath, ResolvedTimberPath, SingleFeaturePath,
                             TimberPath)
from kumiki.timber import Frame
from kumiki.csg.feature_paths import find_feature
from tests.testing_shavings import load_module, mortise_and_tenon_handles, present


def _resolve_anchor(runner, frame, anchor):
    """Where one end of a measurement is, on its own."""
    placed = runner._resolve_anchor_placed(frame, anchor, None)
    return None if placed is None else placed[0]


def _load_runner():
    """Import kigumi/runner.py by path -- kigumi is not an installed package."""
    runner_path = Path(__file__).resolve().parent.parent / "kigumi" / "runner.py"
    spec = importlib.util.spec_from_file_location("kigumi_runner_drawings", runner_path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules["kigumi_runner_drawings"] = module
    spec.loader.exec_module(module)
    return module


runner = _load_runner()


def _post(path):
    return create_timber(
        bottom_position=create_v3(mm(0), mm(0), mm(0)),
        length=mm(1000),
        size=create_v2(mm(100), mm(100)),
        length_direction=create_v3(0, 0, 1),
        width_direction=create_v3(1, 0, 0),
        ticket=path,
    )


def _frame(make_drawings=None, paths=("posts/fl", "posts/fr")):
    """A frame of posts. `make_drawings(timber)` gets `timber(path)`, the frame's own post."""
    built = Frame.from_joints(
        joints=[], additional_unjointed_timbers=[_post(path) for path in paths]
    )

    def timber(path):
        return present(built.cut_timber_at(ResolvedTimberPath(path)), path).timber

    drawings = list(make_drawings(timber)) if make_drawings is not None else []
    return Frame(cut_timbers=built.cut_timbers, drawings=drawings)


def _plan_frame():
    """One post, "post", and a drawing of it called "plan"."""
    return _frame(lambda timber: [Drawing(name="plan", timbers=(timber("post"),))], paths=("post",))


BODY = ("timber (rough, extended)",)
# An uncut timber's tree is its prism alone, so its faces' wire path is empty.
UNCUT = ()


def _posts_with(make_drawings, paths=("posts/fl", "posts/fr")):
    """A frame of posts whose drawings are made from handles to the posts' own faces.

    `make_drawings(face, timber)` gets `face(name, timber="posts/fl")`, a handle to one rough
    face, and `timber(path)`, the frame's own post.
    """
    built = Frame.from_joints(joints=[], additional_unjointed_timbers=[_post(path) for path in paths])

    def face(name, timber="posts/fl"):
        cut_timber = present(built.cut_timber_at(ResolvedTimberPath(timber)), timber)
        return present(find_feature(cut_timber, BODY, name), name)

    def timber(path):
        return present(built.cut_timber_at(ResolvedTimberPath(path)), path).timber

    return Frame(cut_timbers=built.cut_timbers, drawings=list(make_drawings(face, timber)))


def _write_file(example, drawings):
    path = runner._drawings_file_path(example)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"drawings": drawings}), encoding="utf-8")
    return path


def _ref(feature, timber="posts/fl", csg_path=("cut",), kind="FACE"):
    """A feature reference as it travels on the wire, where a timber is a string."""
    return {"timber": timber, "csgPath": list(csg_path), "feature": feature, "type": kind}


def _feature_names(measures):
    """The pair each measurement is between, for readable assertions."""
    return [(m["a"]["feature"], m["b"]["feature"]) for m in measures]


def _path(feature, timber=ResolvedTimberPath("posts/fl"), csg_path=("cut",), kind="FACE"):
    """The kumiki form of the same thing."""
    return SingleFeaturePath(timber=timber, ref=FeatureRef(csg_path=csg_path, feature=feature),
                             feature_type=kind)


def _sheet(drawing_id, name=None, viewports=None):
    """A drawing of the file's own: it lays itself out."""
    return {
        "id": drawing_id,
        "name": name or drawing_id,
        "page": {"width": 0.42, "height": 0.297},
        "viewports": viewports if viewports is not None else [],
    }


def _override(drawing_id, target, viewports=None):
    """A file drawing that says which python drawing it is overriding."""
    return {
        "id": drawing_id,
        runner.OVERRIDES_KEY: target,
        "viewports": viewports or [],
    }


@pytest.fixture
def example(tmp_path):
    return tmp_path / "shed.py"


class TestCollectDrawings:
    def test_a_frame_with_no_drawings_has_none(self, example):
        assert runner.collect_drawings(_frame(), example) == []

    def test_the_code_says_what_to_draw_and_the_runner_works_out_how(self, example):
        # A frame names a drawing and its timbers; the page, viewports and
        # cameras are none of its business.
        frame = _frame(lambda timber: [Drawing(name="front left post", timbers=[timber("posts/fl")])])

        drawing = runner.collect_drawings(frame, example)[0]

        assert drawing["origin"] == runner.ORIGIN_CODE
        assert drawing["name"] == "front left post"
        assert drawing["members"] == ["posts/fl#0"]
        assert drawing["page"]["width"] > 0
        assert len(drawing["viewports"]) > 0

    def test_the_file_overrides_a_drawing_the_code_asked_for(self, example):
        # By naming it, not by sharing its id.
        frame = _frame(lambda timber: [Drawing(name="post", timbers=[timber("posts/fl")])])
        _write_file(example, [_override("my post sheet", "post")])

        drawings = runner.collect_drawings(frame, example)

        assert len(drawings) == 1, "the override is not a second drawing"
        assert drawings[0]["origin"] == runner.ORIGIN_OVERRIDDEN
        # The layout is still the code's; an override contributes measurements.
        assert len(drawings[0]["viewports"]) > 1

    def test_an_override_naming_nothing_the_code_declares_is_dangling(self, example):
        # The point of naming the target: deleting a python drawing leaves an
        # entry that is plainly a dangling override, not one that has quietly
        # become a drawing of its own.
        _write_file(example, [_override("my post sheet", "a drawing that went away")])

        drawing = runner.collect_drawings(_frame(), example)[0]

        assert drawing["dangling"] is True
        assert drawing["origin"] == runner.ORIGIN_FILE

    def test_the_file_may_introduce_drawings_of_its_own(self, example):
        _write_file(example, [_sheet("test sheet")])

        drawings = runner.collect_drawings(_frame(), example)

        assert [d["origin"] for d in drawings] == [runner.ORIGIN_FILE]

    def test_code_drawings_come_first_and_keep_their_order(self, example):
        frame = _frame(lambda timber: [
            Drawing(name="a", timbers=[timber("posts/fl")]),
            Drawing(name="b", timbers=[timber("posts/fr")]),
        ])
        _write_file(example, [_sheet("z")])

        assert [d["id"] for d in runner.collect_drawings(frame, example)] == ["a", "b", "z"]

    def test_a_file_drawing_that_overrides_nothing_is_its_own(self, example):
        _write_file(example, [_sheet("a sheet of my own")])

        drawings = runner.collect_drawings(_frame(), example)

        assert len(drawings) == 1
        assert drawings[0]["origin"] == runner.ORIGIN_FILE
        assert "dangling" not in drawings[0]

    def test_a_drawing_holds_the_frame_s_own_timbers(self, example):
        frame = _frame(lambda timber: [Drawing(name="post", timbers=[timber("posts/fr")])])

        drawing = runner.collect_drawings(frame, example)[0]

        assert drawing["members"] == ["posts/fr#0"]

    def test_a_timber_not_in_the_frame_is_refused(self):
        stray = _post("posts/never")

        with pytest.raises(ValueError, match="not in this frame"):
            _frame(lambda timber: [Drawing(name="ghost", timbers=[stray])])

    def test_a_copy_of_the_frame_s_timber_is_refused(self):
        # An equal copy is still another object, and nothing in the frame refers to it.
        from dataclasses import replace

        with pytest.raises(ValueError, match="equal copy"):
            _frame(lambda timber: [Drawing(name="copy", timbers=[replace(timber("posts/fl"))])])

    def test_a_measurement_from_another_build_is_refused(self):
        _, elsewhere = mortise_and_tenon_handles()

        with pytest.raises(ValueError, match="not in this frame"):
            _frame(lambda timber: [Drawing(
                name="d", timbers=[timber("posts/fl")],
                measurements={FRONT: [Measure(elsewhere["tenon_top"], elsewhere["shoulder"])]})])

    def test_a_feature_of_the_right_timber_from_another_tree_is_refused(self):
        # The same timber object, but a node from a CutTimber the frame doesn't hold.
        from kumiki.timber import CutTimber

        def drawings(timber):
            other_tree = CutTimber(timber("posts/fl"))
            front = present(find_feature(other_tree, BODY, "rptw.front"), "rptw.front")
            back = present(find_feature(other_tree, BODY, "rptw.back"), "rptw.back")
            return [Drawing(name="d", timbers=[timber("posts/fl")],
                            measurements={FRONT: [Measure(front, back)]})]

        with pytest.raises(ValueError, match="CSG tree"):
            _frame(drawings)

    def test_an_id_keeps_an_override_attached_across_a_rename(self, example):
        # drawing_id is what the override names, so the name can change.
        frame = _frame(lambda timber: [Drawing(name="new name", drawing_id=DrawingId("stable"), timbers=[timber("posts/fl")])])
        _write_file(example, [_override("sheet", "stable")])

        drawing = runner.collect_drawings(frame, example)[0]

        assert drawing["origin"] == runner.ORIGIN_OVERRIDDEN

    def test_a_broken_file_is_reported_rather_than_fatal(self, example):
        # It is meant to be hand-edited, so a stray comma should not cost you
        # the viewer.
        path = runner._drawings_file_path(example)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("{ not json", encoding="utf-8")
        frame = _frame(lambda timber: [Drawing(name="post", timbers=[timber("posts/fl")])])

        drawings = runner.collect_drawings(frame, example)

        assert [d["origin"] for d in drawings] == [runner.ORIGIN_CODE]

    def test_entries_without_an_id_are_skipped(self, example):
        _write_file(example, [{"name": "nameless"}, _sheet("fine")])

        assert [d["id"] for d in runner.collect_drawings(_frame(), example)] == ["fine"]


class TestSaveDrawings:
    def test_it_writes_what_the_file_is_responsible_for(self, example):
        written = runner.write_drawings_file(example, [
            dict(_sheet("from code"), origin=runner.ORIGIN_CODE),
            dict(_sheet("overridden"), origin=runner.ORIGIN_OVERRIDDEN),
            dict(_sheet("from file"), origin=runner.ORIGIN_FILE),
        ])

        saved = json.loads(Path(written).read_text())
        # An overridden code drawing is saved as its override, naming the drawing it overrides.
        assert [(d["id"], d.get(runner.OVERRIDES_KEY)) for d in saved["drawings"]] == [
            ("overridden-measurements", "overridden"), ("from file", None)]

    def test_an_untouched_code_drawing_is_not_frozen_into_the_file(self, example):
        # Writing it out would stop it following the code that asked for it.
        runner.write_drawings_file(example, [dict(_sheet("a"), origin=runner.ORIGIN_CODE)])

        assert not runner._drawings_file_path(example).exists()

    def test_origin_is_not_written_out(self, example):
        # It is worked out on the way in; storing it would let it go stale.
        runner.write_drawings_file(example, [dict(_sheet("a"), origin=runner.ORIGIN_FILE)])

        saved = json.loads(runner._drawings_file_path(example).read_text())
        assert "origin" not in saved["drawings"][0]

    def test_what_is_saved_comes_back_the_same_way(self, example):
        runner.write_drawings_file(example, [dict(_sheet("kept"), origin=runner.ORIGIN_FILE)])

        drawings = runner.collect_drawings(_frame(), example)

        assert [d["id"] for d in drawings] == ["kept"]
        assert drawings[0]["origin"] == runner.ORIGIN_FILE

    def test_it_records_the_versions_that_wrote_it(self, example, monkeypatch):
        import kumiki
        monkeypatch.setenv("KIGUMI_VERSION", "1.2.3")
        runner.write_drawings_file(example, [dict(_sheet("a"), origin=runner.ORIGIN_FILE)])

        saved = json.loads(runner._drawings_file_path(example).read_text())
        assert saved["writtenBy"] == {"kumiki": kumiki.__version__, "kigumi": "1.2.3"}

    def test_it_makes_the_directory_it_needs(self, example):
        runner.write_drawings_file(example, [dict(_sheet("a"), origin=runner.ORIGIN_FILE)])

        assert runner._drawings_file_path(example).exists()

    def test_it_lives_under_kigumi_where_writes_do_not_wake_the_watcher(self, example):
        assert ".kigumi" in runner._drawings_file_path(example).parts


@pytest.mark.parametrize(("label", "expected"), [
    (None, "45mm"), ("lap_depth", "lap_depth"), ("lap_depth = {value}", "lap_depth = 45mm"),
])
def test_measurement_label_survives_a_placement_override(label, expected):
    frame, faces = mortise_and_tenon_handles()
    measure = Measure(faces["tenon_left"], faces["shoulder_edge"], label=label)
    wire = present(runner._serialize_code_measure(measure, frame))
    moved = {"a": wire["a"], "b": wire["b"], "placement": {"offset": 0.02}}
    merged, = runner.merge_measurements([wire], [moved])
    assert merged.get("label") == label
    assert measure.format_label("45mm") == expected


class TestMergeMeasurements:
    """Two tiers: from the file, and not, with the file overriding."""

    def _code(self, a, b, **rest):
        return {"a": _ref(a), "b": _ref(b),
                "measureId": rest.get("measureId"), "origin": runner.ORIGIN_CODE}

    def test_code_measurements_come_through_untouched(self):
        merged = runner.merge_measurements([self._code("x", "y")], [])

        assert [m["origin"] for m in merged] == [runner.ORIGIN_CODE]

    def test_the_file_overrides_the_one_beneath_it(self):
        merged = runner.merge_measurements(
            [self._code("x", "y")], [{"a": _ref("x"), "b": _ref("y"), "placement": 12}],
        )

        assert len(merged) == 1
        assert merged[0]["origin"] == runner.ORIGIN_OVERRIDDEN
        # What the file says wins over what the code said.
        assert merged[0]["placement"] == 12

    def test_measuring_a_to_b_is_measuring_b_to_a(self):
        merged = runner.merge_measurements(
            [self._code("x", "y")], [{"a": _ref("y"), "b": _ref("x"), "placement": 3}],
        )

        assert len(merged) == 1
        assert merged[0]["origin"] == runner.ORIGIN_OVERRIDDEN

    def test_an_override_stays_attached_when_it_is_read_back(self):
        # What the identity rule is for: the file's entry finds the same code
        # measurement again, however many the algorithm emitted around it.
        code = [self._code("x", "y")]
        once = runner.merge_measurements(code, [{"a": _ref("x"), "b": _ref("y"), "placement": 7}])
        twice = runner.merge_measurements(code, once)

        assert len(twice) == 1
        assert twice[0]["placement"] == 7

    def test_an_id_tells_two_of_the_same_pair_apart(self):
        merged = runner.merge_measurements(
            [self._code("x", "y"), self._code("x", "y", measureId="second")],
            [{"a": _ref("x"), "b": _ref("y"), "measureId": "second", "placement": 1}],
        )

        origins = [m["origin"] for m in merged]
        assert origins == [runner.ORIGIN_CODE, runner.ORIGIN_OVERRIDDEN]

    def test_the_file_may_add_measurements_of_its_own(self):
        merged = runner.merge_measurements([], [{"a": _ref("p"), "b": _ref("q")}])

        assert [m["origin"] for m in merged] == [runner.ORIGIN_FILE]

    def test_the_file_may_delete_one_the_code_asks_for(self):
        # Without this, the only way to be rid of a code measurement is to change the code.
        # It is kept, marked deleted, so the viewer can list it greyed and put it back.
        merged = runner.merge_measurements(
            [self._code("x", "y")], [{"a": _ref("x"), "b": _ref("y"), "suppressed": True}],
        )

        assert [(m["origin"], m["suppressed"]) for m in merged] == [(runner.ORIGIN_DELETED, True)]

    def test_suppressing_something_that_is_not_there_adds_nothing(self):
        merged = runner.merge_measurements([], [{"a": _ref("x"), "b": _ref("y"), "suppressed": True}])

        assert merged == []

    def test_a_repeated_identity_lets_the_later_one_win(self):
        # A mistake rather than a case to resolve, and not worth refusing the
        # whole file over.
        merged = runner.merge_measurements([], [
            {"a": _ref("x"), "b": _ref("y"), "placement": 1},
            {"a": _ref("x"), "b": _ref("y"), "placement": 2},
        ])

        assert len(merged) == 1
        assert merged[0]["placement"] == 2

    def test_code_order_is_kept_and_the_file_follows(self):
        merged = runner.merge_measurements(
            [self._code("a", "b"), self._code("c", "d")], [{"a": _ref("e"), "b": _ref("f")}],
        )

        assert _feature_names(merged) == [("a", "b"), ("c", "d"), ("e", "f")]


# A viewport is named by its label (drawing.viewport_names); these are the long-face layout one
# timber gets. Positions ("0.0.0") are still accepted when writing measurements.
FRONT, RIGHT = ViewportId("Front"), ViewportId("Right")


class TestMeasurementsThroughADrawing:
    def _front(self, drawing):
        return next(v for v in drawing["viewports"] if v["id"] == str(FRONT))["measurements"]

    def test_a_measurement_rides_on_the_viewport_it_is_drawn_in(self, example):
        frame = _posts_with(lambda face, timber: [Drawing(
            name="post", timbers=[timber("posts/fl")],
            measurements={FRONT: [Measure(anchor_a=face("rptw.front"), anchor_b=face("rptw.back"))]},
        )])

        drawing = runner.collect_drawings(frame, example)[0]

        assert [m["origin"] for m in self._front(drawing)] == [runner.ORIGIN_CODE]
        # And nowhere else: the same anchors elsewhere would be another dimension.
        for viewport in drawing["viewports"]:
            if viewport["id"] != str(FRONT):
                assert viewport["measurements"] == []

    def test_the_same_pair_in_two_viewports_are_two_measurements(self, example):
        # Neither overrides the other; they have different numbers.
        frame = _posts_with(lambda face, timber: [Drawing(
            name="post", timbers=[timber("posts/fl")],
            measurements={
                FRONT: [Measure(anchor_a=face("rptw.front"), anchor_b=face("rptw.back"))],
                RIGHT: [Measure(anchor_a=face("rptw.front"), anchor_b=face("rptw.back"))],
            },
        )])

        drawing = runner.collect_drawings(frame, example)[0]
        by_id = {v["id"]: v["measurements"] for v in drawing["viewports"]}

        assert len(by_id[str(FRONT)]) == 1
        assert len(by_id[str(RIGHT)]) == 1

    def test_an_override_only_reaches_its_own_viewport(self, example):
        frame = _posts_with(lambda face, timber: [Drawing(
            name="post", timbers=[timber("posts/fl")],
            measurements={
                FRONT: [Measure(anchor_a=face("rptw.front"), anchor_b=face("rptw.back"))],
                RIGHT: [Measure(anchor_a=face("rptw.front"), anchor_b=face("rptw.back"))],
            },
        )])
        _write_file(example, [_override("sheet", "post", [
            {"id": str(FRONT), "measurements": [
                {"a": _ref("rptw.front", timber="posts/fl#0", csg_path=UNCUT),
                 "b": _ref("rptw.back", timber="posts/fl#0", csg_path=UNCUT)}]},
        ])])

        drawing = runner.collect_drawings(frame, example)[0]
        by_id = {v["id"]: v["measurements"] for v in drawing["viewports"]}

        assert by_id[str(FRONT)][0]["origin"] == runner.ORIGIN_OVERRIDDEN
        assert by_id[str(RIGHT)][0]["origin"] == runner.ORIGIN_CODE

    def test_adding_a_measurement_does_not_freeze_the_drawing(self, example):
        # The reason measurements merge where everything else replaces: an
        # override of the whole drawing would take its layout with it.
        frame = _posts_with(lambda face, timber: [Drawing(
            name="post", timbers=[timber("posts/fl")],
            measurements={FRONT: [Measure(anchor_a=face("rptw.front"), anchor_b=face("rptw.back"))]},
        )])
        _write_file(example, [_override("sheet", "post", [
            {"id": str(FRONT), "measurements": [{"a": _ref("p"), "b": _ref("q")}]},
        ])])

        drawing = runner.collect_drawings(frame, example)[0]

        assert [m["origin"] for m in self._front(drawing)] == [
            runner.ORIGIN_CODE, runner.ORIGIN_FILE,
        ]
        assert len(drawing["viewports"]) > 1, "the code's layout survived"

    def test_a_file_saved_before_viewports_had_names_still_lands_on_its_view(self, example):
        # Saved by position ("0.0.0" is Front in the long-face layout); read onto the view of that name.
        frame = _posts_with(lambda face, timber: [Drawing(
            name="post", timbers=[timber("posts/fl")],
            measurements={FRONT: [Measure(anchor_a=face("rptw.front"), anchor_b=face("rptw.back"))]},
        )])
        _write_file(example, [_override("sheet", "post", [
            {"id": "0.0.0", "measurements": [{"a": _ref("p"), "b": _ref("q")}]},
        ])])

        drawing = runner.collect_drawings(frame, example)[0]

        assert [m["origin"] for m in self._front(drawing)] == [runner.ORIGIN_CODE, runner.ORIGIN_FILE]
        assert "unplaceableMeasurements" not in drawing or not drawing["unplaceableMeasurements"]

    def test_a_measurement_for_a_viewport_that_is_gone_is_not_shown(self, example):
        # An override naming a viewport the code's layout does not produce.
        frame = _frame(lambda timber: [Drawing(name="post", timbers=[timber("posts/fl")])])
        _write_file(example, [_override("sheet", "post", [
            {"id": "nowhere", "measurements": [{"a": _ref("x"), "b": _ref("y")}]},
        ])])

        drawing = runner.collect_drawings(frame, example)[0]

        assert all(v["measurements"] == [] for v in drawing["viewports"])
        assert "nowhere" in drawing["unplaceableMeasurements"]

    def test_a_measurement_that_cannot_be_placed_is_not_lost(self, example):
        # The viewport may come back when the code changes, and a save that
        # dropped it would have deleted it from the file for good.
        written = runner.write_drawings_file(example, [{
            "id": "sheet", runner.OVERRIDES_KEY: "post", "origin": runner.ORIGIN_OVERRIDDEN,
            "viewports": [],
            "unplaceableMeasurements": {
                "nowhere": [{"a": _ref("x"), "b": _ref("y"), "origin": runner.ORIGIN_FILE}],
            },
        }])

        saved = json.loads(Path(written).read_text())["drawings"][0]
        assert saved["viewports"][0]["id"] == "nowhere"
        assert _feature_names(saved["viewports"][0]["measurements"]) == [("x", "y")]

    def test_saving_leaves_the_algorithms_measurements_out(self, example):
        # They would stop following the algorithm the moment the frame changed.
        runner.write_drawings_file(example, [{
            "id": "sheet", runner.OVERRIDES_KEY: "post", "origin": runner.ORIGIN_OVERRIDDEN,
            "viewports": [{"id": "front", "measurements": [
                {"a": _ref("x"), "b": _ref("y"), "origin": runner.ORIGIN_CODE},
                {"a": _ref("p"), "b": _ref("q"), "origin": runner.ORIGIN_FILE},
            ]}],
        }])

        saved = json.loads(runner._drawings_file_path(example).read_text())["drawings"][0]
        kept = saved["viewports"][0]["measurements"]
        assert _feature_names(kept) == [("p", "q")]

    def test_an_override_saves_viewport_ids_and_nothing_else(self, example):
        # The layout is the code's; writing it out would freeze it.
        runner.write_drawings_file(example, [{
            "id": "sheet", runner.OVERRIDES_KEY: "post", "origin": runner.ORIGIN_OVERRIDDEN,
            "viewports": [{
                "id": "front", "rect": [0, 0, 1, 1], "camera": {"extent": 2},
                "measurements": [{"a": _ref("p"), "b": _ref("q"), "origin": runner.ORIGIN_FILE}],
            }],
        }])

        saved = json.loads(runner._drawings_file_path(example).read_text())["drawings"][0]
        assert sorted(saved["viewports"][0]) == ["id", "measurements"]

    def test_a_drawing_of_its_own_saves_its_whole_layout(self, example):
        runner.write_drawings_file(example, [{
            "id": "sheet", "origin": runner.ORIGIN_FILE,
            "page": {"width": 0.42, "height": 0.297},
            "viewports": [
                {"id": "front", "rect": [0, 0, 1, 1],
                 "measurements": [{"a": _ref("x"), "b": _ref("y"), "origin": runner.ORIGIN_FILE}]},
                {"id": "right", "rect": [0, 0, 1, 1],
                 "measurements": [{"a": _ref("p"), "b": _ref("q"), "origin": runner.ORIGIN_FILE}]},
            ],
        }])

        saved = json.loads(runner._drawings_file_path(example).read_text())["drawings"][0]

        assert [v["id"] for v in saved["viewports"]] == ["front", "right"]
        assert saved["viewports"][0]["rect"] == [0, 0, 1, 1]
        assert "origin" not in saved["viewports"][0]["measurements"][0]

    def test_what_is_saved_comes_back_where_it_was(self, example):
        runner.write_drawings_file(example, [{
            "id": "sheet", "name": "sheet", "origin": runner.ORIGIN_FILE,
            "page": {"width": 0.42, "height": 0.297},
            "viewports": [{"id": "front", "rect": [0, 0, 1, 1],
                           "measurements": [{"a": _ref("x"), "b": _ref("y"), "origin": runner.ORIGIN_FILE}]}],
        }])

        drawing = runner.collect_drawings(_frame(), example)[0]
        front = next(v for v in drawing["viewports"] if v["id"] == "front")

        assert _feature_names(front["measurements"]) == [("x", "y")]

    def test_a_drawing_of_its_own_lays_itself_out(self, example):
        # How a drawing is set up to test with: it is not an override at all.
        _write_file(example, [_sheet("test sheet", viewports=[{"id": "only", "rect": [0, 0, 1, 1]}])])

        drawing = runner.collect_drawings(_frame(), example)[0]

        assert [v["id"] for v in drawing["viewports"]] == ["only"]
        assert drawing["origin"] == runner.ORIGIN_FILE


class TestSingleFeaturePath:
    """A reference to a feature: instructions for finding it again."""

    def test_it_addresses_by_name_and_never_by_position(self):
        # The property the whole thing rests on. A position stops meaning what
        # it meant the moment a joint is added above it.
        reference = SingleFeaturePath(
            timber=ResolvedTimberPath("posts/fl"),
            ref=FeatureRef(csg_path=["tenon_cut"], feature="tenon_front"),
            feature_type="FACE",
        )

        assert reference.identity() == ("posts/fl#0", ("tenon_cut",), "tenon_front", "FACE")

    def test_a_list_of_steps_becomes_a_tuple(self):
        assert isinstance(
            SingleFeaturePath(ResolvedTimberPath("t"), FeatureRef(["a", "b"])).csg_path, tuple)

    def test_the_same_label_on_a_face_and_an_edge_are_different_features(self):
        # One label can name both, and measuring to the wrong one does not look
        # wrong on screen.
        assert _path("x", kind="FACE").identity() != _path("x", kind="EDGE").identity()

    def test_two_timbers_of_one_ticket_path_are_told_apart(self):
        assert _path("x", timber="posts/fl#0").identity() != _path("x", timber="posts/fl#1").identity()

    def test_a_separator_in_a_ticket_path_cannot_collapse_two_references(self):
        # Why identity is a tuple and not a joined string: ticket paths contain
        # slashes themselves.
        one = SingleFeaturePath(timber=ResolvedTimberPath("posts/fl"), ref=FeatureRef(["cut"]))
        other = SingleFeaturePath(timber=ResolvedTimberPath("posts"), ref=FeatureRef(["fl", "cut"]))

        assert one.identity() != other.identity()

    def test_it_describes_itself_as_a_trail(self):
        assert _path("tenon_front", csg_path=("tenon_cut",)).describe() == (
            "posts/fl#0 > tenon_cut > tenon_front"
        )

    def test_a_reference_to_a_whole_node_needs_no_feature(self):
        assert SingleFeaturePath(
            timber=ResolvedTimberPath("posts/fl"), ref=FeatureRef(csg_path=["tenon_cut"]),
        ).describe() == "posts/fl#0 > tenon_cut"

    def test_the_wire_form_round_trips_into_the_same_identity(self):
        reference = SingleFeaturePath(ResolvedTimberPath("posts/fl"), FeatureRef(("cut",), "x"), "FACE")
        on_the_wire = runner.serialize_feature_path(reference)

        assert runner.deserialize_feature_path(on_the_wire).identity() == reference.identity()

    def test_a_measurement_is_the_same_measured_either_way_round(self):
        found = {}
        frame = _posts_with(lambda face, timber: found.update(x=face("rptw.front"), y=face("rptw.back")) or [])
        there = Measure(anchor_a=found["x"], anchor_b=found["y"])
        back = Measure(anchor_a=found["y"], anchor_b=found["x"])

        assert there.identity(frame) == back.identity(frame)

    def test_an_id_still_separates_two_of_the_same_pair(self):
        found = {}
        frame = _posts_with(lambda face, timber: found.update(x=face("rptw.front"), y=face("rptw.back")) or [])

        assert (Measure(anchor_a=found["x"], anchor_b=found["y"]).identity(frame)
                != Measure(anchor_a=found["x"], anchor_b=found["y"],
                           measure_id=MeasurementId("2")).identity(frame))


class TestResolvingATimberPath:
    """A name becomes a particular timber only against a frame."""

    def test_a_name_alone_says_nothing_about_which(self):
        # TimberPath deliberately has no occurrence: which of two timbers
        # sharing a name is not a question a name can answer.
        assert not hasattr(TimberPath("posts/fl"), "occurrence")

    def test_resolving_finds_the_timber(self):
        frame = _frame()

        assert frame.resolve_timber_path(TimberPath("posts/fl")) == [
            ResolvedTimberPath("posts/fl", 0),
        ]

    def test_a_name_matching_nothing_resolves_to_nothing(self):
        assert _frame().resolve_timber_path(TimberPath("nowhere")) == []

    def test_a_name_may_match_several(self, recwarn):
        # And returns all of them, rather than quietly picking the first.
        frame = _frame(paths=("posts/fl", "posts/fl"))

        assert frame.resolve_timber_path(TimberPath("posts/fl")) == [
            ResolvedTimberPath("posts/fl", 0),
            ResolvedTimberPath("posts/fl", 1),
        ]

    def test_a_duplicated_name_is_warned_about(self):
        # It is the moment a stable reference turns into an order-dependent one.
        frame = _frame(paths=("posts/fl", "posts/fl"))

        with pytest.warns(UserWarning, match="share the path"):
            frame.resolve_timber_path(TimberPath("posts/fl"))

    def test_distinct_names_are_not_warned_about(self, recwarn):
        _frame().resolve_timber_path(TimberPath("posts/fl"))

        assert not [w for w in recwarn if "share the path" in str(w.message)]

    def test_a_resolved_path_prints_as_the_member_key(self):
        # The form kigumi has always used, so one convention rather than two.
        assert str(ResolvedTimberPath("posts/fl", 1)) == "posts/fl#1"

    def test_it_reads_back_what_it_printed(self):
        original = ResolvedTimberPath("posts/fl", 2)

        assert ResolvedTimberPath.parse(str(original)) == original

    def test_a_name_written_without_an_occurrence_means_the_first(self):
        # So a reference hand-written in the drawings file matches the
        # canonical form rather than silently being a different one.
        assert ResolvedTimberPath.parse("posts/fl") == ResolvedTimberPath("posts/fl", 0)

    def test_a_name_containing_a_hash_survives_the_round_trip(self):
        assert ResolvedTimberPath.parse("odd#name#3") == ResolvedTimberPath("odd#name", 3)

    def test_it_can_give_back_the_name_it_was_resolved_from(self):
        assert ResolvedTimberPath("posts/fl", 1).timber_path == TimberPath("posts/fl")

    def test_a_hand_written_reference_matches_the_canonical_one(self):
        # The two forms are one reference, decided in one place.
        short = runner.deserialize_feature_path({"timber": "posts/fl", "csgPath": ["cut"]}).identity()
        canonical = runner.deserialize_feature_path({"timber": "posts/fl#0", "csgPath": ["cut"]}).identity()

        assert short == canonical


class TestIdentifiers:
    def test_two_kinds_of_name_are_not_interchangeable(self):
        # Both wrap a string; only the type says they are different things.
        from kumiki.identity import DrawingId, MeasurementId, ViewportId

        assert DrawingId("front") != ViewportId("front")
        assert ViewportId("front") != MeasurementId("front")

    def test_an_identifier_prints_as_its_name(self):
        from kumiki.identity import DrawingId

        assert str(DrawingId("post 1")) == "post 1"
        assert f"{DrawingId('post 1')}" == "post 1"

    def test_a_drawing_names_itself_when_it_is_not_given_an_id(self):
        from kumiki.identity import DrawingId

        assert Drawing(name="post 1").drawing_id == DrawingId("post 1")

    def test_a_drawing_holds_its_timbers_as_given(self):
        post = _post("posts/fl")
        (held,) = Drawing(name="d", timbers=[post]).timbers

        assert held is post


class TestPuttingAPairInOneOrder:
    """sort_key, which exists so A to B and B to A are one measurement.

    identity() nests differently per shape -- a face's third element is a
    feature's name, a derived edge's is a whole parent reference -- so Python
    will not order one against the other. This is flat strings instead.
    """

    def _single(self, feature, *csg_path):
        from kumiki.identity import FeatureRef, ResolvedTimberPath, SingleFeaturePath

        return SingleFeaturePath(timber=ResolvedTimberPath("posts/fl"),
                                 ref=FeatureRef(csg_path=csg_path, feature=feature))

    def _derived(self, one, other):
        from kumiki.identity import DerivedFeaturePath, FeatureRef, ResolvedTimberPath

        return DerivedFeaturePath(timber=ResolvedTimberPath("posts/fl"),
                                  a=FeatureRef(csg_path=("cut",), feature=one),
                                  b=FeatureRef(csg_path=("cut",), feature=other))

    def test_a_face_and_a_derived_edge_can_be_ordered_against_each_other(self):
        """The pair that raised: a dimension from a face to an edge."""
        face, edge = self._single("top", "cut"), self._derived("a", "b")

        assert sorted((face, edge), key=lambda p: p.sort_key) == \
               sorted((edge, face), key=lambda p: p.sort_key)

    def test_a_longer_path_cannot_read_as_a_shorter_one_plus_a_feature(self):
        """What the length prefix is for: these two would otherwise flatten alike."""
        deep = self._single(None, "a", "b", "c")
        shallow = self._single("c", "a", "b")

        assert deep.identity() != shallow.identity()
        assert deep.sort_key != shallow.sort_key

    def test_measuring_a_to_b_is_measuring_b_to_a(self):
        from kumiki.drawings.measure import Measure, MeasurementKind, MeasurementPlacement

        frame, found = mortise_and_tenon_handles()
        face, edge = found["tenon_left"], found["shoulder_edge"]
        kind = MeasurementKind.parse("projected_perpendicular_distance")

        one = Measure(face, edge, kind=kind, placement=MeasurementPlacement(offset=12.0))
        other = Measure(edge, face, kind=kind, placement=MeasurementPlacement(offset=-12.0))

        assert one.identity(frame) == other.identity(frame)
        # The offset follows the swap, so both name the same line on the sheet.
        assert (present(present(one.wire_anchors(frame))[2]).offset
                == present(present(other.wire_anchors(frame))[2]).offset)


class TestResolvingAnchors:
    """Finding the feature a measurement names, and where it is."""

    @pytest.fixture
    def measured(self):
        path = Path(__file__).resolve().parent.parent / "kigumi" / "test-fixtures" / "measured_frame.py"
        return load_module("measured_fixture", path).build_frame()

    def _anchor(self, timber, csg_path, feature):
        return {"timber": timber, "csgPath": list(csg_path), "feature": feature, "type": "FACE"}

    def test_it_finds_a_declared_face(self, measured):
        found = _resolve_anchor(runner,
            measured, self._anchor("butt_timber#0", ("tenon_waste", "tenon"), "tenon_top"),
        )

        assert found is not None
        assert found["geometry"]["kind"] == "plane"

    def test_the_geometry_comes_back_in_world_space(self, measured):
        # The CSG tree is timber-local, so anything comparing two timbers has to
        # be lifted through the timber's transform first. Compared against the
        # local value rather than against another feature: a tenon's tip and the
        # mortise floor it seats on genuinely do land in the same place, so two
        # features agreeing proves nothing either way.
        from kumiki.csg.cutcsg import csg_children
        from kumiki.csg.feature_extent import FeatureExtents

        def local_anchor(timber_path, feature_name):
            cut = next(c for c in measured.cut_timbers if c.timber.ticket.path == timber_path)
            found = []

            def walk(csg):
                for feature in csg.get_declared_features():
                    if feature.name == feature_name:
                        extent = FeatureExtents(None, cut.timber).of(feature, csg)
                        anchor = None if extent is None else extent.anchor()
                        if anchor is not None:
                            found.append([float(v) for v in anchor])
                for child in csg_children(csg):
                    walk(child)

            for one in cut.cuts:
                if getattr(one, "negative_csg", None) is not None:
                    walk(one.negative_csg)
            return found[0]

        world = _resolve_anchor(runner,
            measured, self._anchor("receiving_timber#0", ("mortise_hole",), "mortise_bottom"),
        )["at"]

        assert world != local_anchor("receiving_timber", "mortise_bottom")

    def test_a_path_steps_through_unlabelled_nodes(self, measured):
        # A path names the labelled nodes only; the intermediates are what it
        # skips, and they are the ones most likely to move.
        assert _resolve_anchor(runner,
            measured, self._anchor("butt_timber#0", ("tenon_waste", "tenon"), "tenon_left"),
        ) is not None

    def test_a_feature_that_is_not_there_does_not_resolve(self, measured):
        assert _resolve_anchor(runner,
            measured, self._anchor("butt_timber#0", ("tenon_waste", "tenon"), "no_such_face"),
        ) is None

    def test_a_wrong_path_does_not_find_the_feature_elsewhere(self, measured):
        # A labelled node that does not match means the wrong branch, so the
        # walk stops rather than hunting the whole tree for the name.
        assert _resolve_anchor(runner,
            measured, self._anchor("butt_timber#0", ("mortise_hole",), "tenon_top"),
        ) is None

    def test_a_timber_that_is_gone_does_not_resolve(self, measured):
        assert _resolve_anchor(runner,
            measured, self._anchor("no_such_timber#0", ("tenon_waste",), "tenon_top"),
        ) is None

    def test_an_unbounded_feature_has_geometry_but_no_anchor_point(self, measured):
        # The shoulder is a half space: a plane to measure against, and no
        # bounded extent to hang a label on. Where to draw it has to come from
        # the geometry and the other anchor instead.
        found = _resolve_anchor(runner,
            measured, self._anchor("butt_timber#0", ("tenon_waste", "shoulder"), "shoulder"),
        )

        assert found["geometry"]["kind"] == "plane"

    def test_a_drawing_carries_its_measurements_resolved(self, measured):
        drawings = runner.collect_drawings(measured, None)
        tenon = next(d for d in drawings if d["id"] == "tenon")
        front = next(v for v in tenon["viewports"] if v["id"] == str(FRONT))

        assert len(front["measurements"]) == 1
        assert "unresolved" not in front["measurements"][0]
        assert front["measurements"][0]["a"]["geometry"]["kind"] == "plane"

    def test_a_measurement_that_cannot_be_found_says_so(self, measured):
        broken = runner._resolve_measurement(measured, {
            "a": self._anchor("butt_timber#0", ("tenon_waste", "tenon"), "tenon_top"),
            "b": self._anchor("butt_timber#0", ("tenon_waste", "tenon"), "gone"),
        })

        assert broken["unresolved"] == ["b"]

    def test_an_anchor_lands_on_the_timber_not_on_the_cutter(self, measured):
        # The mortise cutter is extended past the timber so the cut comes out
        # clean, which puts its declared face anchor hundreds of metres away.
        # The anchor has to come from the region cropped to the timber instead.
        found = _resolve_anchor(runner,
            measured, self._anchor("receiving_timber#0", ("mortise_hole",), "mortise_front"),
        )

        assert all(abs(component) < 2.0 for component in found["at"])

    def test_an_unbounded_feature_still_gets_an_anchor(self, measured):
        # A half space has no extent of its own; cropping to the timber gives
        # it one.
        found = _resolve_anchor(runner,
            measured, self._anchor("butt_timber#0", ("tenon_waste", "shoulder"), "shoulder"),
        )

        assert found["at"] is not None
        assert all(abs(component) < 2.0 for component in found["at"])


class TestTellingIdenticalJointsApart:
    """Two of the same joint on one timber, told apart by the order cut.

    A brace carries a tenon at each end. Both are the same joint, so both label
    their cut the same and both declare a face called `tenon_front` under the
    same path -- 0.66m apart. Before the occurrence, a reference to one of them
    quietly resolved to whichever was cut first.
    """

    INNER = ("tenon_cut", "tenon_waste", "tenon_cropped", "tenon")

    def _frame(self):
        from patterns.mixed.mortise_and_tenon_joints_patterns import example_brace_joint

        return example_brace_joint()

    def _anchor(self, runner, frame, first):
        path = (first,) + self.INNER if first else self.INNER
        return _resolve_anchor(runner, frame, {
            "timber": "brace_timber#0",
            "csgPath": list(path),
            "feature": "tenon_front",
            "featureType": "FACE",
        })

    def test_the_two_tenons_resolve_to_different_places(self):
        runner = _load_runner()
        frame = self._frame()

        first = self._anchor(runner, frame, "mortise_and_tenon#0")["at"]
        second = self._anchor(runner, frame, "mortise_and_tenon#1")["at"]

        assert first is not None and second is not None
        apart = max(abs(a - b) for a, b in zip(first, second))
        assert apart > 0.1, f"expected two different tenons, got {first} and {second}"

    def test_no_occurrence_means_the_first(self):
        # What a reference written before joints were numbered meant, and what
        # first-wins would have found anyway.
        runner = _load_runner()
        frame = self._frame()

        assert (self._anchor(runner, frame, "mortise_and_tenon")["at"]
                == self._anchor(runner, frame, "mortise_and_tenon#0")["at"])

    def test_a_path_below_the_joint_still_resolves(self):
        # The older form, which names no cutting: every cut is searched, as
        # before. Saved drawings are written this way.
        runner = _load_runner()
        frame = self._frame()

        assert self._anchor(runner, frame, None)["at"] is not None

    def test_an_occurrence_that_is_not_there_breaks_honestly(self):
        # Rather than falling back to another cut, which would measure
        # something real and wrong.
        runner = _load_runner()

        assert self._anchor(runner, self._frame(), "mortise_and_tenon#7") is None

    def test_the_timber_lists_both_and_says_so(self):
        frame = self._frame()
        brace = next(ct for ct in frame.cut_timbers
                     if "brace" in str(getattr(ct.timber, "ticket", "")))

        with pytest.warns(UserWarning, match="share the name"):
            matches = brace.resolve_joint_path(JointPath("mortise_and_tenon"))

        assert [str(m) for m in matches] == ["mortise_and_tenon#0", "mortise_and_tenon#1"]


class TestResolvedJointPath:
    def test_it_round_trips(self):
        assert ResolvedJointPath.parse("mortise_and_tenon#2") == ResolvedJointPath("mortise_and_tenon", 2)
        assert str(ResolvedJointPath("mortise_and_tenon", 2)) == "mortise_and_tenon#2"

    def test_a_bare_name_is_the_first(self):
        assert ResolvedJointPath.parse("mortise_and_tenon").occurrence == 0

    def test_a_name_containing_a_hash_survives(self):
        # Split from the right, so only the final #n is the occurrence.
        assert ResolvedJointPath.parse("odd#name#3") == ResolvedJointPath("odd#name", 3)

    def test_the_name_alone_cannot_say_which(self):
        assert str(ResolvedJointPath("mortise_and_tenon", 1).joint_path) == "mortise_and_tenon"


class TestDerivedFeaturePath:
    """An edge, referenced by the two faces that form it."""

    def _ref(self, path, feature):
        return FeatureRef(csg_path=path, feature=feature)

    def _edge(self, timber=ResolvedTimberPath("posts/fl")):
        return DerivedFeaturePath(
            timber=timber,
            a=self._ref(("mortise_and_tenon#0", "mortise_hole"), "mortise_right"),
            b=self._ref(("timber (rough, extended)",), "rptw.left"),
        )

    def test_either_way_round_is_the_same_edge(self):
        # Deriving sorts its parents, so a reference must too, or the same edge
        # written twice would read as two.
        forwards = self._edge()
        backwards = DerivedFeaturePath(
            timber=ResolvedTimberPath("posts/fl"),
            a=self._ref(("timber (rough, extended)",), "rptw.left"),
            b=self._ref(("mortise_and_tenon#0", "mortise_hole"), "mortise_right"),
        )

        assert forwards.identity() == backwards.identity()

    def test_it_is_an_edge_by_construction(self):
        assert self._edge().feature_type == "EDGE"

    def test_it_is_not_a_single_feature_path(self):
        # The point of the split: a face cannot carry a second parent, and an
        # edge cannot be missing one.
        assert isinstance(self._edge(), FeaturePath)
        assert not isinstance(self._edge(), SingleFeaturePath)

    def test_two_timbers_are_not_confusable(self):
        assert self._edge("posts/fl").identity() != self._edge("posts/fr").identity()

    def test_the_wire_form_round_trips(self):
        reference = self._edge()

        on_the_wire = runner.serialize_feature_path(reference)

        assert on_the_wire["kind"] == "edge"
        assert runner.deserialize_feature_path(on_the_wire).identity() == reference.identity()

    def test_a_single_path_still_reads_without_a_kind(self):
        # Every reference saved before edges existed is this shape.
        older = {"timber": "posts/fl#0", "csgPath": ["cut"], "feature": "x", "type": "FACE"}

        read = runner.deserialize_feature_path(older)

        assert isinstance(read, SingleFeaturePath)
        assert read.identity() == ("posts/fl#0", ("cut",), "x", "FACE")


VIEWPORT = "Front"  # the first pane a default layout produces, by its name


class TestChangingAndRemovingAMeasurement:
    """Editing one that is already there, from the viewer.

    Deliberately not add_measurement with different fields. An add replaces
    whatever measured that pair, so a viewer that changed a kind by adding could
    not tell its undo stack whether a dimension had been edited or made -- and
    dragging one would push a create.
    """

    def _frame(self):
        return _plan_frame()

    def _measure(self, feature_b="right"):
        return {
            "a": {"timber": "post#0", "csgPath": ["cut"], "feature": "left", "type": "FACE"},
            "b": {"timber": "post#0", "csgPath": ["cut"], "feature": feature_b, "type": "FACE"},
            "kind": None,
            "measureId": None,
        }

    def _measurements(self, frame, pending):
        drawings = runner.collect_drawings(frame, None, pending)
        plan = next(d for d in drawings if d["id"] == "plan")
        return next(v for v in plan["viewports"] if v["id"] == VIEWPORT)["measurements"]

    def test_a_change_lands_on_the_measurement_already_there(self):
        runner = _load_runner()
        frame, pending = self._frame(), []
        runner.add_measurement(frame, None, pending, "plan", VIEWPORT, self._measure())

        runner.update_measurement(
            frame, None, pending, "plan", VIEWPORT, self._measure(),
            {"kind": "projected_vertical_distance"})

        held = self._measurements(frame, pending)
        assert len(held) == 1
        assert held[0]["kind"] == "projected_vertical_distance"

    def test_a_change_does_not_disturb_what_it_measures(self):
        runner = _load_runner()
        frame, pending = self._frame(), []
        runner.add_measurement(frame, None, pending, "plan", VIEWPORT, self._measure())

        runner.update_measurement(
            frame, None, pending, "plan", VIEWPORT, self._measure(),
            {"placement": {"offset": 12.0}})

        held = self._measurements(frame, pending)[0]
        assert held["a"]["feature"] == "left"
        assert held["b"]["feature"] == "right"
        assert held["placement"] == {"offset": 12.0}

    def test_a_plane_can_be_written_by_a_change(self):
        runner = _load_runner()
        frame, pending = self._frame(), []
        runner.add_measurement(frame, None, pending, "plan", VIEWPORT, self._measure())

        runner.update_measurement(
            frame, None, pending, "plan", VIEWPORT, self._measure(),
            {"plane": {"at": [0, 0, 0], "normal": [0, 1, 0]}})

        assert self._measurements(frame, pending)[0]["plane"]["normal"] == [0, 1, 0]

    def test_changing_one_of_two_leaves_the_other_alone(self):
        runner = _load_runner()
        frame, pending = self._frame(), []
        runner.add_measurement(frame, None, pending, "plan", VIEWPORT, self._measure())
        runner.add_measurement(frame, None, pending, "plan", VIEWPORT, self._measure("top"))

        runner.update_measurement(
            frame, None, pending, "plan", VIEWPORT, self._measure(),
            {"kind": "projected_angle"})

        by_feature = {m["b"]["feature"]: m for m in self._measurements(frame, pending)}
        assert by_feature["right"]["kind"] == "projected_angle"
        assert by_feature["top"]["kind"] is None

    def test_deleting_one_the_file_owns_takes_it_away(self):
        runner = _load_runner()
        frame, pending = self._frame(), []
        runner.add_measurement(frame, None, pending, "plan", VIEWPORT, self._measure())

        runner.delete_measurement(frame, None, pending, "plan", VIEWPORT, self._measure())

        assert self._measurements(frame, pending) == []

    def test_deleting_leaves_its_neighbours(self):
        runner = _load_runner()
        frame, pending = self._frame(), []
        runner.add_measurement(frame, None, pending, "plan", VIEWPORT, self._measure())
        runner.add_measurement(frame, None, pending, "plan", VIEWPORT, self._measure("top"))

        runner.delete_measurement(frame, None, pending, "plan", VIEWPORT, self._measure())

        held = self._measurements(frame, pending)
        assert [m["b"]["feature"] for m in held] == ["top"]


class TestMovingAMeasurementTheCodeNamesTheKindOf:
    """A move overrides it rather than drawing a second one beside it.

    An override matches on kind too, so the entry a move makes has to carry the code's kind.
    It once carried only the anchors, and a measurement whose code named its kind was drawn twice.
    """

    def _frame(self):
        from kumiki.drawings.measure import MeasurementKind

        kind = MeasurementKind.parse("projected_perpendicular_distance")
        return _posts_with(lambda face, timber: [Drawing(
            name="plan",
            timbers=(timber("post"),),
            measurements={ViewportId(VIEWPORT): [
                Measure(anchor_a=face("rptw.left", "post"), anchor_b=face("rptw.right", "post"), kind=kind)]},
        )], paths=("post",))

    def _wire(self):
        # What the viewer sends with a move: the ends and the id, not the kind.
        return {
            "a": _ref("rptw.left", timber="post#0", csg_path=UNCUT),
            "b": _ref("rptw.right", timber="post#0", csg_path=UNCUT),
            "measureId": None,
        }

    def _measurements(self, frame, pending, source=None):
        drawings = runner.collect_drawings(frame, source, pending)
        plan = next(d for d in drawings if d["id"] == "plan")
        return next(v for v in plan["viewports"] if v["id"] == VIEWPORT)["measurements"]

    def _move(self, frame, pending, offset):
        runner.update_measurement(
            frame, None, pending, "plan", VIEWPORT, self._wire(), {"placement": {"offset": offset}})

    def test_moving_it_overrides_it(self):
        frame, pending = self._frame(), []

        self._move(frame, pending, 9.0)

        (moved,) = self._measurements(frame, pending)
        assert moved["origin"] == runner.ORIGIN_OVERRIDDEN
        assert moved["placement"] == {"offset": 9.0}

    def test_moving_it_again_moves_the_same_one(self):
        frame, pending = self._frame(), []

        self._move(frame, pending, 9.0)
        self._move(frame, pending, 12.0)

        (moved,) = self._measurements(frame, pending)
        assert moved["placement"] == {"offset": 12.0}

    def test_the_move_is_saved_and_comes_back_as_one(self, tmp_path):
        frame, pending = self._frame(), []
        self._move(frame, pending, 9.0)
        source = tmp_path / "frame.py"

        runner.write_drawings_file(source, runner.collect_drawings(frame, None, pending))

        (moved,) = self._measurements(frame, [], source)
        assert moved["origin"] == runner.ORIGIN_OVERRIDDEN and moved["placement"] == {"offset": 9.0}


class TestDeletingAMeasurementTheCodeAsksFor:
    """Marked deleted in the file: listed greyed, and can be put back."""

    def _frame(self):
        return _posts_with(lambda face, timber: [Drawing(
            name="plan",
            timbers=(timber("post"),),
            measurements={ViewportId(VIEWPORT): [
                Measure(anchor_a=face("rptw.left", "post"), anchor_b=face("rptw.right", "post"))]},
        )], paths=("post",))

    def _wire(self):
        return {
            "a": _ref("rptw.left", timber="post#0", csg_path=UNCUT),
            "b": _ref("rptw.right", timber="post#0", csg_path=UNCUT),
            "measureId": None,
        }

    def _measurements(self, frame, pending):
        drawings = runner.collect_drawings(frame, None, pending)
        plan = next(d for d in drawings if d["id"] == "plan")
        return next(v for v in plan["viewports"] if v["id"] == VIEWPORT)["measurements"]

    def _origins(self, frame, pending):
        return [m["origin"] for m in self._measurements(frame, pending)]

    def test_the_code_measurement_is_there_to_begin_with(self):
        assert self._origins(self._frame(), []) == [runner.ORIGIN_CODE]

    def test_deleting_it_marks_it_deleted(self):
        frame, pending = self._frame(), []

        runner.delete_measurement(frame, None, pending, "plan", VIEWPORT, self._wire())

        assert self._origins(frame, pending) == [runner.ORIGIN_DELETED]

    def test_deleting_one_already_deleted_does_nothing(self):
        frame, pending = self._frame(), []
        runner.delete_measurement(frame, None, pending, "plan", VIEWPORT, self._wire())
        before = [dict(d) for d in pending]

        assert runner.delete_measurement(frame, None, pending, "plan", VIEWPORT, self._wire()) is None
        assert self._origins(frame, pending) == [runner.ORIGIN_DELETED]
        assert [dict(d) for d in pending] == before

    def test_putting_it_back_brings_the_code_s_own(self):
        frame, pending = self._frame(), []
        runner.delete_measurement(frame, None, pending, "plan", VIEWPORT, self._wire())

        runner.restore_measurement(frame, None, pending, "plan", VIEWPORT, self._wire())

        assert self._origins(frame, pending) == [runner.ORIGIN_CODE]

    def test_putting_back_one_that_is_not_deleted_does_nothing(self):
        frame, pending = self._frame(), []

        assert runner.restore_measurement(frame, None, pending, "plan", VIEWPORT, self._wire()) is None
        assert pending == []

    def test_deleting_a_changed_one_puts_the_code_s_back(self):
        frame, pending = self._frame(), []
        runner.update_measurement(
            frame, None, pending, "plan", VIEWPORT, self._wire(),
            {"placement": {"offset": 9.0}})
        assert self._origins(frame, pending) == [runner.ORIGIN_OVERRIDDEN]

        runner.delete_measurement(frame, None, pending, "plan", VIEWPORT, self._wire())

        (back,) = self._measurements(frame, pending)
        assert back["origin"] == runner.ORIGIN_CODE and back.get("placement") != {"offset": 9.0}

    def test_and_deleting_it_again_deletes_it(self):
        frame, pending = self._frame(), []
        runner.update_measurement(
            frame, None, pending, "plan", VIEWPORT, self._wire(),
            {"placement": {"offset": 9.0}})
        runner.delete_measurement(frame, None, pending, "plan", VIEWPORT, self._wire())

        runner.delete_measurement(frame, None, pending, "plan", VIEWPORT, self._wire())

        assert self._origins(frame, pending) == [runner.ORIGIN_DELETED]

    def test_a_deletion_is_saved_and_comes_back(self, tmp_path):
        frame, pending = self._frame(), []
        runner.delete_measurement(frame, None, pending, "plan", VIEWPORT, self._wire())
        source = tmp_path / "frame.py"

        runner.write_drawings_file(source, runner.collect_drawings(frame, None, pending))

        assert self._origins_from_file(frame, source) == [runner.ORIGIN_DELETED]

    def test_a_change_is_saved_and_comes_back(self, tmp_path):
        # Saving used to write the merged drawing whole, without saying what it
        # overrides: read back it was a second drawing, and the change was gone.
        frame, pending = self._frame(), []
        runner.update_measurement(
            frame, None, pending, "plan", VIEWPORT, self._wire(),
            {"placement": {"offset": 9.0}})
        source = tmp_path / "frame.py"

        runner.write_drawings_file(source, runner.collect_drawings(frame, None, pending))

        drawings = runner.collect_drawings(frame, source, [])
        assert [(d["id"], d["origin"]) for d in drawings] == [("plan", runner.ORIGIN_OVERRIDDEN)]
        (measure,) = next(v for v in drawings[0]["viewports"] if v["id"] == VIEWPORT)["measurements"]
        assert measure["placement"] == {"offset": 9.0}

    def _origins_from_file(self, frame, source):
        drawings = runner.collect_drawings(frame, source, [])
        plan = next(d for d in drawings if d["id"] == "plan")
        return [m["origin"] for m in next(v for v in plan["viewports"] if v["id"] == VIEWPORT)["measurements"]]


class TestAddingAMeasurement:
    """Putting a measurement on a viewport, from the viewer."""

    def _frame(self):
        # No timbers: nothing here resolves an anchor, and a drawing is all the
        # measurement needs somewhere to live.
        return _plan_frame()

    def _measure(self):
        return {
            "a": {"timber": "post#0", "csgPath": ["cut"], "feature": "left", "type": "FACE"},
            "b": {"timber": "post#0", "csgPath": ["cut"], "feature": "right", "type": "FACE"},
            "kind": None,
            "measureId": None,
        }

    def test_a_code_drawing_gets_an_override_to_hold_it(self):
        # The code drawing cannot hold it -- it is code -- so the file does,
        # while the code keeps the layout.
        runner = _load_runner()
        frame = self._frame()
        pending = []

        holder = runner.add_measurement(frame, None, pending, "plan", "front", self._measure())

        assert holder[runner.OVERRIDES_KEY] == "plan"
        assert holder in pending
        assert holder["viewports"][0]["id"] == "front"
        assert len(holder["viewports"][0]["measurements"]) == 1

    def test_the_drawing_still_shows_as_the_codes_own_layout(self):
        runner = _load_runner()
        frame = self._frame()
        pending = []
        runner.add_measurement(frame, None, pending, "plan", "front", self._measure())

        scenes = runner.collect_drawings(frame, None, pending)
        plan = next(d for d in scenes if d["id"] == "plan")

        assert plan["origin"] == runner.ORIGIN_OVERRIDDEN
        assert plan["dirty"] is True

    def test_a_second_measurement_of_the_same_pair_replaces_the_first(self):
        # Two dimensions between one pair drawn on top of each other is not
        # something anyone means to ask for.
        runner = _load_runner()
        frame = self._frame()
        pending = []
        runner.add_measurement(frame, None, pending, "plan", "front", self._measure())

        second = dict(self._measure(), kind="projected_horizontal_distance")
        holder = runner.add_measurement(frame, None, pending, "plan", "front", second)

        measures = holder["viewports"][0]["measurements"]
        assert len(measures) == 1
        assert measures[0]["kind"] == "projected_horizontal_distance"

    def test_a_different_pair_sits_beside_it(self):
        runner = _load_runner()
        frame = self._frame()
        pending = []
        runner.add_measurement(frame, None, pending, "plan", "front", self._measure())

        other = dict(self._measure())
        other["b"] = dict(other["b"], feature="top")
        holder = runner.add_measurement(frame, None, pending, "plan", "front", other)

        assert len(holder["viewports"][0]["measurements"]) == 2

    def test_another_viewport_is_another_place(self):
        # A measurement lives in the viewport it is drawn in; the same pair in
        # the plan is a different dimension with a different number.
        runner = _load_runner()
        frame = self._frame()
        pending = []
        runner.add_measurement(frame, None, pending, "plan", "front", self._measure())

        holder = runner.add_measurement(frame, None, pending, "plan", "top", self._measure())

        assert {v["id"] for v in holder["viewports"]} == {"front", "top"}

    def test_measuring_on_a_drawing_that_is_not_there(self):
        runner = _load_runner()

        with pytest.raises(ValueError, match="No drawing"):
            runner.add_measurement(self._frame(), None, [], "nope", "front", self._measure())


class TestAMeasurementMadeInTheViewer:
    """The whole way from a pick to a dimension on the sheet."""

    def _fixture_frame(self):
        import importlib.util
        path = (Path(__file__).resolve().parent.parent
                / "kigumi" / "test-fixtures" / "measured_frame.py")
        return load_module("kigumi_measured_fixture", path).build_frame()

    def _anchor(self, cut, feature):
        return {"timber": "butt_timber#0", "csgPath": list(cut),
                "feature": feature, "type": "FACE"}

    def test_it_lands_on_the_drawing_the_code_laid_out(self):
        runner = _load_runner()
        frame = self._fixture_frame()
        scenes = runner.collect_drawings(frame, None, [])
        drawing = next(d for d in scenes if d["viewports"])
        viewport = drawing["viewports"][0]["id"]
        pending = []

        runner.add_measurement(frame, None, pending, drawing["id"], viewport, {
            "a": self._anchor(("tenon_waste", "tenon"), "tenon_top"),
            "b": self._anchor(("tenon_waste", "shoulder"), "shoulder"),
            "kind": None, "measureId": None,
        })

        after = next(d for d in runner.collect_drawings(frame, None, pending)
                     if d["id"] == drawing["id"])
        drawn = [m for v in after["viewports"] for m in (v.get("measurements") or [])]

        assert len(drawn) >= 1
        # The layout is still the code's, and the measurement is the file's.
        assert len(after["viewports"]) == len(drawing["viewports"])
        assert after["origin"] == runner.ORIGIN_OVERRIDDEN
        assert after["dirty"] is True

    def test_both_ends_resolve_to_somewhere(self):
        # A measurement that cannot find its features is shown as broken, so
        # this is the difference between a dimension and a complaint.
        runner = _load_runner()
        frame = self._fixture_frame()
        scenes = runner.collect_drawings(frame, None, [])
        drawing = next(d for d in scenes if d["viewports"])
        pending = []

        runner.add_measurement(frame, None, pending, drawing["id"],
                               drawing["viewports"][0]["id"], {
            "a": self._anchor(("tenon_waste", "tenon"), "tenon_top"),
            "b": self._anchor(("tenon_waste", "shoulder"), "shoulder"),
            "kind": None, "measureId": None,
        })

        after = next(d for d in runner.collect_drawings(frame, None, pending)
                     if d["id"] == drawing["id"])
        made = next(m for v in after["viewports"] for m in (v.get("measurements") or [])
                    if m["a"].get("feature") == "tenon_top")

        assert made["a"].get("at") is not None
        assert made["b"].get("at") is not None


class TestTheReservedDrawingForTheThreeDView:
    """Measurements that belong to the model rather than to any drawing of it."""

    def _frame(self):
        return _plan_frame()

    def _measure(self):
        return {
            "a": {"timber": "post#0", "csgPath": ["cut"], "feature": "left", "type": "FACE"},
            "b": {"timber": "post#0", "csgPath": ["cut"], "feature": "right", "type": "FACE"},
            "kind": None, "measureId": None,
            "plane": {"at": [0, 0, 0], "normal": [0, 1, 0]},
        }

    def test_it_is_not_there_until_something_needs_it(self):
        # An empty drawing in every listing is a drawing nobody asked for.
        ids = [d["id"] for d in runner.collect_drawings(self._frame(), None, [])]

        assert runner.THREE_D_MEASUREMENTS_ID not in ids

    def test_measuring_in_the_3d_view_makes_it(self):
        frame, pending = self._frame(), []

        runner.add_measurement(
            frame, None, pending, runner.THREE_D_MEASUREMENTS_ID,
            runner.THREE_D_MEASUREMENTS_VIEWPORT, self._measure())

        ids = [d["id"] for d in runner.collect_drawings(frame, None, pending)]
        assert runner.THREE_D_MEASUREMENTS_ID in ids

    def test_and_the_measurement_is_on_it(self):
        frame, pending = self._frame(), []

        runner.add_measurement(
            frame, None, pending, runner.THREE_D_MEASUREMENTS_ID,
            runner.THREE_D_MEASUREMENTS_VIEWPORT, self._measure())

        held = next(d for d in runner.collect_drawings(frame, None, pending)
                    if d["id"] == runner.THREE_D_MEASUREMENTS_ID)
        measures = held["viewports"][0]["measurements"]
        assert len(measures) == 1
        assert measures[0]["plane"]["normal"] == [0, 1, 0]

    def test_its_viewport_declares_no_camera(self):
        # The 3D view's camera belongs to the viewer and changes constantly, so
        # there is nothing to declare -- each measurement carries its own plane.
        frame, pending = self._frame(), []

        runner.add_measurement(
            frame, None, pending, runner.THREE_D_MEASUREMENTS_ID,
            runner.THREE_D_MEASUREMENTS_VIEWPORT, self._measure())

        held = next(d for d in runner.collect_drawings(frame, None, pending)
                    if d["id"] == runner.THREE_D_MEASUREMENTS_ID)
        assert held["viewports"][0].get("camera") is None

    def test_a_second_measurement_joins_the_first(self):
        frame, pending = self._frame(), []
        runner.add_measurement(
            frame, None, pending, runner.THREE_D_MEASUREMENTS_ID,
            runner.THREE_D_MEASUREMENTS_VIEWPORT, self._measure())

        other = dict(self._measure())
        other["b"] = {"timber": "post#0", "csgPath": ["cut"], "feature": "top", "type": "FACE"}
        runner.add_measurement(
            frame, None, pending, runner.THREE_D_MEASUREMENTS_ID,
            runner.THREE_D_MEASUREMENTS_VIEWPORT, other)

        held = next(d for d in runner.collect_drawings(frame, None, pending)
                    if d["id"] == runner.THREE_D_MEASUREMENTS_ID)
        assert len(held["viewports"][0]["measurements"]) == 2

    def _change(self, change, frame, path, pending):
        change(frame, path, pending, runner.THREE_D_MEASUREMENTS_ID,
               runner.THREE_D_MEASUREMENTS_VIEWPORT, self._measure())
        return next((d for d in runner.collect_drawings(frame, path, pending)
                     if d["id"] == runner.THREE_D_MEASUREMENTS_ID), None)

    def test_deleting_the_last_one_saved_is_unsaved_work_and_saving_it_deletes_the_file(self, tmp_path):
        frame, path, pending = self._frame(), tmp_path / "frame.py", []
        self._change(runner.add_measurement, frame, path, pending)
        written = Path(runner.write_drawings_file(path, runner.collect_drawings(frame, path, pending)))
        assert written.exists()

        held = self._change(runner.delete_measurement, frame, path, pending := [])

        assert held is not None and held["dirty"] is True
        runner.write_drawings_file(path, runner.collect_drawings(frame, path, pending))
        assert not written.exists()
        assert runner.collect_drawings(frame, path, []) == runner.collect_drawings(frame, None, [])
        # With no file there is still nothing to write.
        runner.write_drawings_file(path, runner.collect_drawings(frame, path, []))
        assert not written.exists()

    def test_saving_no_3d_measurements_keeps_the_file_s_other_drawings(self, tmp_path):
        frame, path, pending = self._frame(), tmp_path / "frame.py", []
        self._change(runner.add_measurement, frame, path, pending)
        pending.append({"id": "mine", "name": "mine", "origin": runner.ORIGIN_FILE, "viewports": []})
        written = Path(runner.write_drawings_file(path, runner.collect_drawings(frame, path, pending)))

        self._change(runner.delete_measurement, frame, path, pending := [])
        runner.write_drawings_file(path, runner.collect_drawings(frame, path, pending))

        assert [d["id"] for d in json.loads(written.read_text())["drawings"]] == ["mine"]

    def test_deleting_the_only_one_before_it_was_saved_leaves_nothing_to_save(self, tmp_path):
        frame, path, pending = self._frame(), tmp_path / "frame.py", []
        self._change(runner.add_measurement, frame, path, pending)

        assert self._change(runner.delete_measurement, frame, path, pending) is None
        assert pending == []

    def test_any_other_unknown_drawing_is_still_refused(self):
        # Only this one id is reserved. A typo should not quietly make a drawing.
        with pytest.raises(ValueError, match="No drawing"):
            runner.add_measurement(
                self._frame(), None, [], "not-a-drawing", "front", self._measure())


class TestMovingAMeasurement:
    """Dragging a dimension writes where it now sits, and nothing else."""

    def _frame(self):
        return _plan_frame()

    def _measure(self):
        return {
            "a": {"timber": "post#0", "csgPath": ["cut"], "feature": "left", "type": "FACE"},
            "b": {"timber": "post#0", "csgPath": ["cut"], "feature": "right", "type": "FACE"},
            "kind": None, "measureId": None,
        }

    def _held(self, frame, pending):
        drawings = runner.collect_drawings(frame, None, pending)
        plan = next(d for d in drawings if d["id"] == "plan")
        return next(v for v in plan["viewports"] if v["id"] == VIEWPORT)["measurements"][0]

    def test_the_placement_is_written(self):
        frame, pending = self._frame(), []
        runner.add_measurement(frame, None, pending, "plan", VIEWPORT, self._measure())

        runner.update_measurement(
            frame, None, pending, "plan", VIEWPORT, self._measure(),
            {"placement": {"offset": -42.0}})

        assert self._held(frame, pending)["placement"] == {"offset": -42.0}

    def test_moving_it_does_not_change_what_it_measures(self):
        # Where a dimension sits and what it measures are separate, which is why
        # placement is not part of a measurement's identity.
        frame, pending = self._frame(), []
        runner.add_measurement(
            frame, None, pending, "plan", VIEWPORT,
            dict(self._measure(), kind="projected_vertical_distance"))

        runner.update_measurement(
            frame, None, pending, "plan", VIEWPORT, self._measure(),
            {"placement": {"offset": 12.0}})

        held = self._held(frame, pending)
        assert held["kind"] == "projected_vertical_distance"
        assert held["a"]["feature"] == "left"
        assert held["b"]["feature"] == "right"

    def test_moving_it_back_restores_the_offset(self):
        # What undo sends: the placement it had before.
        frame, pending = self._frame(), []
        runner.add_measurement(frame, None, pending, "plan", VIEWPORT, self._measure())
        runner.update_measurement(
            frame, None, pending, "plan", VIEWPORT, self._measure(),
            {"placement": {"offset": 30.0}})

        runner.update_measurement(
            frame, None, pending, "plan", VIEWPORT, self._measure(),
            {"placement": None})

        assert self._held(frame, pending)["placement"] is None


def test_an_angle_s_flip_is_the_measurement_s_own_and_one_left_in_its_placement_is_ignored(monkeypatch):
    from kumiki.drawings import kigumi_measuring_helpers
    from kumiki.drawings.measure import ViewAxes

    frame, faces = mortise_and_tenon_handles()
    wire = present(runner._serialize_code_measure(Measure(faces["tenon_left"], faces["shoulder_edge"], flip=True), frame))
    assert wire["flip"] is True and wire["placement"] is None

    asked = []
    real = kigumi_measuring_helpers.place_pair
    monkeypatch.setattr(kigumi_measuring_helpers, "place_pair", lambda *args: asked.append(args[-1]) or real(*args))
    runner._resolve_measurement(frame, wire, ViewAxes())
    runner._resolve_measurement(frame, {**wire, "flip": None, "placement": {"flip": True}}, ViewAxes())
    assert asked == [True, False]
