"""Tests for the shot timeline and the placing of members along it (tools/shorts)."""

import numpy as np
import pytest

from patterns import basic_joints_patterns as basic
from tools.shorts.shot import Segment, Shot, State, Tween, after
from tools.shorts.svg_backend import Subject, view_axes


def _shot(segments, **more):
    return Shot(name="t", build=lambda: None, segments=segments, fps=10, **more)


def test_values_hold_until_a_segment_changes_them():
    keys = _shot([Segment(1, assembly=1, caption="a"), Segment(1, azimuth=90), Segment(1, caption="")]).keys()
    assert [key.assembly for key in keys] == [0, 1, 1, 1]
    assert [key.azimuth for key in keys] == [0, 0, 90, 90]
    assert [key.caption for key in keys] == ["a", "a", "", ""]


def test_every_frame_is_between_its_segments_ends():
    states = _shot([Segment(1, assembly=1, ease="linear"), Segment(0.5)]).states()
    assert len(states) == 15
    assert states[4].assembly == pytest.approx(0.5)
    assert states[9].assembly == 1
    assert states[10] == states[14]


def test_a_tween_keeps_its_own_time_across_segments():
    shot = _shot([Segment(2, assembly=1, azimuth=Tween(360, delay=1, seconds=3), ease="linear"), Segment(2, assembly=0, ease="linear")])
    assert shot.key_times() == [0, 1, 2, 4]
    assert shot.at(1).azimuth == 0 and shot.at(1).assembly == pytest.approx(0.5)
    assert shot.at(2.5).azimuth == pytest.approx(180) and shot.at(2.5).assembly == pytest.approx(0.75)
    assert shot.at(4).azimuth == 360 and shot.at(4).assembly == 0


def test_a_tween_past_the_last_segment_lengthens_the_shot():
    shot = _shot([Segment(1, zoom=Tween(2, seconds=1.5))])
    assert shot.seconds() == 1.5 and len(shot.states()) == 15
    assert shot.states()[-1].zoom == 2


def test_a_later_change_starts_from_where_the_value_is():
    shot = _shot([Segment(1, zoom=Tween(3, seconds=2), ease="linear"), Segment(1, zoom=1, ease="linear")], start=State(zoom=1.0))
    assert shot.at(1).zoom == pytest.approx(2)
    assert shot.at(1.5).zoom == pytest.approx(1.5)


def test_named_stages_are_placed_where_their_last_step_ends():
    stages = ["top", "legs", "legs", "posts"]
    shot = _shot([Segment(1, assembly=after("top")), Segment(1, assembly=Tween(after("legs"), delay=0.5)), Segment(1, assembly=after(3))])
    with pytest.raises(ValueError, match="with_stages"):
        shot.keys()
    assert [segment.assembly if not isinstance(segment.assembly, Tween) else segment.assembly.to
            for segment in shot.with_stages(stages).segments] == [0.25, 0.75, 1.0]
    with pytest.raises(ValueError, match="roof"):
        _shot([Segment(1, assembly=after("roof"))]).with_stages(stages)


def test_whole_number_ends_are_still_passed_through_smoothly():
    states = _shot([Segment(1, assembly=1, azimuth=360), Segment(1, assembly=0, azimuth=0, ease="linear")]).states()
    assert states[14].assembly == pytest.approx(0.5)
    assert states[14].azimuth == pytest.approx(180)


def test_whole_number_params_stay_whole():
    shot = _shot([Segment(1, params={"laps": 6, "size": 9.0}, ease="linear")], start=State(params={"laps": 2, "size": 3.0}))
    laps = [state.params["laps"] for state in shot.states()]
    assert all(isinstance(value, int) for value in laps)
    assert laps[0] == 2 and laps[-1] == 6 and laps == sorted(laps)
    assert shot.states()[4].params["size"] == pytest.approx(6.0)


def test_a_full_turn_ends_where_it_began():
    for a, b in zip(view_axes((-1, -1, 1)), view_axes((-1, -1, 1), azimuth=360)):
        assert np.allclose(a, b)
    toward, right, up = view_axes((-1, -1, 1), azimuth=90)
    assert np.allclose(toward, np.array([1, -1, 1]) / np.sqrt(3))
    assert right @ up == pytest.approx(0) and up[2] > 0


def test_members_start_in_place_and_end_apart():
    subject = Subject(basic.example_basic_mortise_and_tenon_joint(), gap=0.8)
    assert subject.steps
    start, end = subject.placements(0), subject.placements(1)
    for key, _, _, placement in subject.parts:
        assert np.allclose(start[key][1], np.asarray(placement.position, float).ravel())
    moved = [key for key in start if not np.allclose(start[key][1], end[key][1])]
    assert moved
    half = subject.placements(0.5)
    assert any(not np.allclose(half[key][1], end[key][1]) for key in moved)


def test_a_timber_moves_in_every_step_it_is_in():
    from kumiki_designs.examples.woodworking.doublesawhorseworkbench import build_double_sawhorse_workbench
    subject = Subject(build_double_sawhorse_workbench(), gap=0.3)
    timbers = {key for key, kind, _, _ in subject.parts if kind == "timber"}
    seen, again = set(), set()
    for step in subject.steps:
        keys = {move.member_key for move in step.movements} & timbers
        again |= keys & seen
        seen |= keys
    assert again
    last = 1 - 1 / len(subject.steps)
    before, end = subject.placements(last), subject.placements(1)
    moves_last = {move.member_key for move in subject.steps[-1].movements}
    for key in again & moves_last:
        assert not np.allclose(before[key][1], end[key][1])


def test_a_peg_that_has_left_stays_where_it_went():
    subject = Subject(basic.example_basic_tusked_mortise_and_tenon_joint(), gap=0.8)
    first = {move.member_key for move in subject.steps[0].movements}
    assert len(subject.steps) > 1 and first
    one_step = subject.placements(1 / len(subject.steps))
    end = subject.placements(1)
    for key in first:
        assert np.allclose(one_step[key][1], end[key][1])


def test_each_step_eases_by_itself():
    joint = basic.example_basic_mortise_and_tenon_joint()
    plain, eased = Subject(joint, gap=0.8), Subject(joint, gap=0.8, ease="smooth")
    key = plain.steps[0].movements[0].member_key

    def travel(subject, assembly):
        return np.linalg.norm(subject.placements(assembly)[key][1] - subject.placements(0)[key][1])

    step = 1 / len(plain.steps)
    assert 0 < travel(eased, step / 4) < travel(plain, step / 4)
    assert travel(eased, step / 2) == pytest.approx(travel(plain, step / 2))
    assert travel(eased, step) == pytest.approx(travel(plain, step))


def test_the_frame_the_app_opens_is_valid_python():
    from tools.shorts.app_backend import FRAME_FILE

    source = FRAME_FILE.format(name="kanawa_tsugi", root="/a 'quoted' root", params="/tmp/params.json")
    compile(source, "shot_frame.py", "exec")
    assert "from tools.shorts.shots.kanawa_tsugi import SHOT" in source


def test_a_step_waits_at_its_end():
    joint = basic.example_basic_mortise_and_tenon_joint()
    plain, paused = Subject(joint, gap=0.8), Subject(joint, gap=0.8, pause=0.5)
    key = plain.steps[0].movements[0].member_key
    step = 1 / len(plain.steps)
    assert np.allclose(paused.placements(step / 2)[key][1], plain.placements(step)[key][1])
    assert np.allclose(paused.placements(step * 0.9)[key][1], plain.placements(step)[key][1])
    assert np.allclose(paused.placements(step / 4)[key][1], plain.placements(step / 2)[key][1])
