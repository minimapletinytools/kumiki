"""The runner running a frame's finishing routines and its tools."""

import pytest

from tests.test_kigumi_kiwari_protocol import _put_kumiki_back, runner, workspace  # noqa: F401 (fixtures)

SOURCE = '''
from kumiki import *


def _show(*, kigumi):
    block = RectangularPrism(size=create_v2(mm(10), mm(10)), transform=Transform.identity(),
                             start_distance=0, end_distance=mm(10))
    kigumi.add_extra_accessory(CSGAccessory(transform=Transform.identity(), positive_csg=block), name="block")
    return "shown"


@frame
def posts(k: Optional[Kiwari] = None) -> Frame:
    post = create_timber(bottom_position=create_v3(0, 0, 0), length=mm(1000), size=create_v2(mm(100), mm(100)),
                         length_direction=create_v3(0, 0, 1), width_direction=create_v3(1, 0, 0), ticket="post")
    frame = Frame(cut_timbers=[CutTimber(post, cuts=[])], name="posts",
                  tools=[Tool("count", "How many timbers", lambda: f"{len(frame.cut_timbers)} timbers"),
                         Tool("not text", "Returns a number", lambda: 42),
                         Tool("show", "Shows a block", _show),
                         Tool("clear", "Shows nothing", lambda *, kigumi: kigumi.remove_all_extra_accessories() or "cleared"),
                         Tool("times", "The timber count times a factor", lambda t: f"{len(frame.cut_timbers) * t.count('factor')}",
                              kiwari=kiwari(factor=kiwari.count(2, minimum=1)))])

    def later(finishing: Finishing) -> None:
        for name in ("first", "second"):
            finishing.add_drawing(Drawing(name=name, timbers=[post]))

    return frame.with_finishing(later)
'''


class _Context:
    def __init__(self, cancel_after=None):
        self.reports = []
        self._cancel_after = cancel_after

    def should_cancel(self):
        return self._cancel_after is not None and len(self.reports) >= self._cancel_after

    def progress(self, done, total=None, label=None):
        self.report(done=done, total=total, label=label)

    def report(self, **fields):
        self.reports.append(fields)


@pytest.fixture
def slot(workspace):  # noqa: F811
    path = workspace / "posts.py"
    path.write_text(SOURCE)
    return runner.load_slot_state(str(path))


def test_drawings_come_once_the_finishing_work_runs(slot):
    assert runner.collect_drawings(slot.frame, slot.file_path) == []
    context = _Context()

    assert runner._run_finishing(slot, context) == {"drawings": ["first", "second"]}

    assert [d["name"] for d in runner.collect_drawings(slot.frame, slot.file_path)] == ["first", "second"]
    assert [report["drawing"] for report in context.reports] == ["first", "second"]


def test_cancelled_work_stops_at_its_next_drawing(slot):
    from kumiki.finishing import FinishingCancelled  # the kumiki the runner loaded

    with pytest.raises(FinishingCancelled):
        runner._run_finishing(slot, _Context(cancel_after=1))

    assert [drawing.name for drawing in slot.frame.drawings] == ["first"]


def _wait_for(job):
    import time
    deadline = time.monotonic() + 10
    while job.state == "running" and time.monotonic() < deadline:
        time.sleep(0.01)
    assert job.state != "running"


def test_finishing_runs_once_and_a_cancelled_run_starts_over(slot):
    first = runner._start_finishing(slot, "posts")
    # Cancelled directly: the job can finish before cancel_job would reach it.
    first.cancel_event.set()
    _wait_for(first)

    again = runner._start_finishing(slot, "posts")
    _wait_for(again)

    assert again is not first
    assert runner._start_finishing(slot, "posts") is again
    assert [drawing.name for drawing in slot.frame.drawings] == ["first", "second"]


def test_an_override_of_a_drawing_still_to_come_does_not_dangle(slot, workspace):  # noqa: F811
    override = {"id": "o", "name": "first", runner.OVERRIDES_KEY: "first", "viewports": []}

    (waiting,) = runner.collect_drawings(slot.frame, slot.file_path, [override], finishing=True)
    (gone,) = runner.collect_drawings(slot.frame, slot.file_path, [override])

    assert not waiting.get("dangling")
    assert gone["dangling"]


def test_a_tool_runs_and_gives_its_text(slot):
    assert runner.run_tool(slot, "count") == {"name": "count", "output": "1 timbers", "extraAccessories": []}


def test_a_tool_must_give_text(slot):
    with pytest.raises(TypeError, match="expected str"):
        runner.run_tool(slot, "not text")


def test_an_unknown_tool_says_what_there_is(slot):
    with pytest.raises(ValueError, match="count"):
        runner.run_tool(slot, "nope")


def test_a_tool_s_parameters_go_to_the_viewer_as_a_kiwari_section(slot):
    tools = {tool["name"]: tool for tool in runner._serialize_tools(slot.frame)}

    assert "kiwari" not in tools["count"]
    section = tools["times"]["kiwari"]
    assert section["id"] == "tool:times" and [entry["key"] for entry in section["schema"]] == ["factor"]


def test_a_tool_runs_with_the_values_it_is_sent(slot):
    assert runner.run_tool(slot, "times")["output"] == "2"
    assert runner.run_tool(slot, "times", {"factor": {"value": 3}})["output"] == "3"
    with pytest.raises(ValueError, match="at least 1"):
        runner.run_tool(slot, "times", {"factor": {"value": 0}})


def test_extra_accessories_a_tool_shows_stay_until_removed_or_rebuilt(slot):
    shown = runner.run_tool(slot, "show")["extraAccessories"]
    assert [(mesh["memberName"], mesh["memberType"], mesh["extraAccessory"]) for mesh in shown] == [("block", "accessory", True)]
    key = shown[0]["memberKey"]
    again = runner.run_tool(slot, "show")["extraAccessories"]
    assert [mesh["memberKey"] for mesh in again] == [key, again[1]["memberKey"]] and again[1]["memberKey"] != key

    state = runner.RunnerState(slots={"main": slot}, active_slot="main")
    geometry = runner.build_real_geometry(state, slot)
    assert {mesh["memberKey"] for mesh in geometry["meshes"] if mesh.get("extraAccessory")} == {key, again[1]["memberKey"]}
    assert geometry["removedKeys"] == []

    assert runner.remove_extra_accessories(slot, [key])["extraAccessories"] == [again[1]]
    assert key not in slot.mesh_cache
    assert runner.run_tool(slot, "clear")["extraAccessories"] == []
    assert not any(cached.startswith(runner.EXTRA_ACCESSORY_KEY_PREFIX) for cached in slot.mesh_cache)


def test_a_rebuilt_frame_has_no_extra_accessories(slot):
    runner.run_tool(slot, "show")
    assert runner.load_slot_state(str(slot.file_path)).extra_accessories == []


def test_a_drawings_scene_is_worked_out_once_while_others_arrive(slot, monkeypatch):
    runner._run_finishing(slot, _Context())
    made = []
    from_code = runner._drawing_from_code
    monkeypatch.setattr(runner, "_drawing_from_code", lambda *a, **k: made.append(1) or from_code(*a, **k))

    first = runner._slot_drawings(slot)
    first[0]["name"] = "changed by the caller"
    again = runner._slot_drawings(slot)

    assert len(made) == 2
    assert [d["name"] for d in again] == ["first", "second"]
    assert again == runner.collect_drawings(slot.frame, slot.file_path)


def test_a_frame_checks_a_drawing_against_its_timbers_once(slot, monkeypatch):
    from dataclasses import replace
    from kumiki import Drawing
    frame = slot.frame
    drawing = Drawing(name="one", timbers=[frame.cut_timbers[0].timber])
    asked = []
    cut_timber_of = type(frame).cut_timber_of
    monkeypatch.setattr(type(frame), "cut_timber_of", lambda self, t: asked.append(1) or cut_timber_of(self, t))

    with_one = replace(frame, drawings=[drawing])
    replace(with_one, drawings=[*with_one.drawings, Drawing(name="two", timbers=drawing.timbers)])

    assert len(asked) == 2
