"""Tests for the shot timeline and the placing of members along it (tools/shorts)."""

import numpy as np
import pytest

from patterns import basic_joints_patterns as basic
from tools.shorts.shot import Segment, Shot, State
from tools.shorts.svg_backend import Subject, view_axes


def _shot(segments, **more):
    return Shot(name="t", build=lambda: None, segments=segments, fps=10, **more)


def test_values_hold_until_a_segment_changes_them():
    keys = _shot([Segment(1, assembly=1, caption="a"), Segment(1, azimuth=90), Segment(1, caption="")]).keys()
    assert [key.assembly for key in keys] == [0, 1, 1, 1]
    assert [key.azimuth for key in keys] == [0, 0, 90, 90]
    assert [key.caption for key in keys] == ["", "a", "a", ""]


def test_every_frame_is_between_its_segments_ends():
    states = _shot([Segment(1, assembly=1, ease="linear"), Segment(0.5)]).states()
    assert len(states) == 15
    assert states[4].assembly == pytest.approx(0.5)
    assert states[9].assembly == 1
    assert states[10] == states[14]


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
