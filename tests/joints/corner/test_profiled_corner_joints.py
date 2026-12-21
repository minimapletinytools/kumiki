"""Tests for the hammerhead and gooseneck corner joints and the single-profile variants."""

import pytest
from kumiki import *
from kumiki.joints.workshop.basic_joints import (
    cut_basic_practice_gooseneck_corner_joint,
    cut_basic_practice_hammerhead_corner_joint,
)
from tests.joints.corner.test_dovetail_corner_joint import _make_corner_arrangement, _render_cutting

# 6x6 timbers: the corner square is |u|, |v|, |w| <= 3, with the shoulder at u = 3.
HALF = 3.0
MARGIN = 0.05


def _arrangement():
    return _make_corner_arrangement(create_v3(1, 0, 0), create_v3(0, 1, 0))


def _material(arrangement, joint, name):
    """Return at(u, v, w) -> (in the profiled timber, in the socket timber).

    u runs along timber1's arm, v along timber2's, w toward front_face_on_timber1.
    """
    timber1, timber2 = arrangement.timber1, arrangement.timber2
    u_axis = -timber1.get_face_direction_global(arrangement.timber1_end)
    v_axis = -timber2.get_face_direction_global(arrangement.timber2_end)
    w_axis = timber1.get_face_direction_global(arrangement.front_face_on_timber1)
    render1 = _render_cutting(joint.cuttings[f"{name}_timber"])
    render2 = _render_cutting(joint.cuttings["socket_timber"])

    def at(u, v, w):
        point = u_axis * scalar(u) + v_axis * scalar(v) + w_axis * scalar(w)
        return (render1.contains_point(timber1.transform.global_to_local(point)),
                render2.contains_point(timber2.transform.global_to_local(point)))
    return at


def _assert_profile(at, half_width_at, depth, center_w=0.0):
    """Check both timbers against a profile whose half width `half_width_at(penetration)` is centered on `center_w`."""
    for penetration in (MARGIN, depth / 3, depth * 0.6, depth - MARGIN):
        u = HALF - penetration
        half_width = half_width_at(penetration)
        for v in (-HALF + MARGIN, 0, HALF - MARGIN):
            assert at(u, v, center_w) == (True, False)
            assert at(u, v, center_w + half_width - MARGIN) == (True, False)
            assert at(u, v, center_w - half_width + MARGIN) == (True, False)
            assert at(u, v, center_w + half_width + MARGIN) == (False, True)
            assert at(u, v, center_w - half_width - MARGIN) == (False, True)
    assert at(HALF - depth - MARGIN, 0, center_w) == (False, True)


def _hammerhead_half_width(hammerhead, depth):
    neck_length = depth - float(hammerhead.hammer_head_length)
    small, large = float(hammerhead.hammer_small_width) / 2, float(hammerhead.hammer_large_width) / 2
    return lambda penetration: min(large, max(small, small + penetration - neck_length))


def _gooseneck_half_width(gooseneck, depth):
    head_length = float(gooseneck.gooseneck_head_length)
    small, large = float(gooseneck.gooseneck_small_width) / 2, float(gooseneck.gooseneck_large_width) / 2

    def half_width(penetration):
        along_head = penetration - (depth - head_length)
        return small if along_head < 0 else large - (large - small) * along_head / head_length
    return half_width


HAMMERHEAD = SingleHammerheadSizeParameter(
    hammer_large_width=scalar(3), hammer_small_width=scalar(1), hammer_head_length=scalar(2),
    hammer_total_length=scalar(4))
GOOSENECK = SingleGooseneckSizeParameter(
    gooseneck_length=scalar(4), gooseneck_small_width=scalar(1), gooseneck_large_width=scalar(3),
    gooseneck_head_length=scalar(2))


def test_hammerhead_tapers_out_at_45_degrees_from_its_neck():
    arrangement = _arrangement()
    joint = cut_practice_single_hammerhead_corner_joint(arrangement, HAMMERHEAD)
    assert joint.ticket.joint_type == "hammerhead_corner"
    _assert_profile(_material(arrangement, joint, "hammerhead"), _hammerhead_half_width(HAMMERHEAD, 4.0), 4.0)


def test_gooseneck_steps_out_and_narrows_to_its_tip():
    arrangement = _arrangement()
    joint = cut_practice_single_gooseneck_corner_joint(arrangement, GOOSENECK)
    assert joint.ticket.joint_type == "gooseneck_corner"
    _assert_profile(_material(arrangement, joint, "gooseneck"), _gooseneck_half_width(GOOSENECK, 4.0), 4.0)


def test_lateral_offset_moves_a_single_profile_toward_the_front_face():
    arrangement = _arrangement()
    small = SingleHammerheadSizeParameter(
        hammer_large_width=scalar(2), hammer_small_width=scalar(1), hammer_head_length=scalar(2),
        hammer_total_length=scalar(4))
    joint = cut_practice_single_hammerhead_corner_joint(arrangement, small, lateral_offset=scalar(1))
    _assert_profile(_material(arrangement, joint, "hammerhead"), _hammerhead_half_width(small, 4.0), 4.0, center_w=1.0)


def test_single_dovetail_is_centered_and_through():
    arrangement = _arrangement()
    dovetail = SingleDovetailSizeParameter(angle=atan(scalar(1, 8)), small_width=scalar(1))
    joint = cut_single_dovetail_corner_joint(arrangement, dovetail)
    at = _material(arrangement, joint, "dovetail")
    for penetration in (MARGIN, 3.0, 6.0 - MARGIN):
        half_width = 0.5 + penetration / 8
        assert at(HALF - penetration, 0, half_width - MARGIN) == (True, False)
        assert at(HALF - penetration, 0, -half_width - MARGIN) == (False, True)


def test_a_head_as_long_as_the_depth_has_no_neck():
    arrangement = _arrangement()
    gooseneck = SingleGooseneckSizeParameter(
        gooseneck_length=scalar(4), gooseneck_small_width=scalar(1), gooseneck_large_width=scalar(3),
        gooseneck_head_length=scalar(4))
    joint = cut_practice_single_gooseneck_corner_joint(arrangement, gooseneck)
    _assert_profile(_material(arrangement, joint, "gooseneck"), _gooseneck_half_width(gooseneck, 4.0), 4.0)


def test_several_profiles_are_laid_out_from_the_front_face():
    arrangement = _arrangement()
    small = SingleGooseneckSizeParameter(
        gooseneck_length=scalar(3), gooseneck_small_width=scalar(1), gooseneck_large_width=scalar(2),
        gooseneck_head_length=scalar(1))
    joint = cut_practice_gooseneck_corner_joint(arrangement, [scalar(3, 2), scalar(3)], [small, small])
    at = _material(arrangement, joint, "gooseneck")
    for center_w in (1.5, -1.5):
        _assert_profile(at, _gooseneck_half_width(small, 3.0), 3.0, center_w=center_w)


def test_basic_variants_cut_one_centered_half_blind_profile():
    arrangement = _arrangement()
    for cut, name in ((cut_basic_practice_hammerhead_corner_joint, "hammerhead"),
                      (cut_basic_practice_gooseneck_corner_joint, "gooseneck")):
        at = _material(arrangement, cut(arrangement), name)
        assert at(HALF - 2, 0, 0) == (True, False)
        assert at(HALF - 2, 0, 0.75 - MARGIN) == (True, False)
        # Two thirds into timber2, and a quarter of timber1 wide at the neck.
        assert at(HALF - 4 - MARGIN, 0, 0) == (False, True)
        assert at(HALF - MARGIN, 0, 0.75 + MARGIN) == (False, True)


def test_profiles_slide_apart_along_timber2():
    joint = cut_practice_single_hammerhead_corner_joint(_arrangement(), HAMMERHEAD)
    for cutting in joint.cuttings.values():
        assert cutting.assembly_freedom is not None


@pytest.mark.parametrize("hammerhead, message", [
    (SingleHammerheadSizeParameter(scalar(1), scalar(1), scalar(2), scalar(4)), "hammer_large_width"),
    (SingleHammerheadSizeParameter(scalar(3), scalar(1), scalar(1), scalar(4)), "45 degree taper"),
    (SingleHammerheadSizeParameter(scalar(3), scalar(1), scalar(5), scalar(4)), "must be <= hammer_total_length"),
    (SingleHammerheadSizeParameter(scalar(3), scalar(1), scalar(2), scalar(7)), "timber2 thickness"),
    (SingleHammerheadSizeParameter(scalar(7), scalar(1), scalar(4), scalar(5)), "crosses front_face_on_timber1"),
])
def test_hammerhead_sizes_that_do_not_fit_are_refused(hammerhead, message):
    with pytest.raises(AssertionError, match=message):
        cut_practice_single_hammerhead_corner_joint(_arrangement(), hammerhead)


@pytest.mark.parametrize("gooseneck, message", [
    (SingleGooseneckSizeParameter(scalar(4), scalar(1), scalar(1), scalar(2)), "gooseneck_large_width"),
    (SingleGooseneckSizeParameter(scalar(4), scalar(1), scalar(3), scalar(5)), "must be <= gooseneck_length"),
])
def test_gooseneck_sizes_that_do_not_fit_are_refused(gooseneck, message):
    with pytest.raises(AssertionError, match=message):
        cut_practice_single_gooseneck_corner_joint(_arrangement(), gooseneck)


def test_japanese_names_are_aliases():
    assert cut_practice_木口蟻_joint is cut_practice_hammerhead_corner_joint
    assert cut_practice_single_kiguchi_ari_joint is cut_practice_single_hammerhead_corner_joint
    assert cut_practice_鎌枘組み_joint is cut_practice_gooseneck_corner_joint
    assert cut_practice_single_kama_hozo_kumi_joint is cut_practice_single_gooseneck_corner_joint


@pytest.mark.parametrize("cut, size, name", [
    (cut_practice_single_hammerhead_corner_joint, HAMMERHEAD, "hammerhead"),
    (cut_practice_single_gooseneck_corner_joint, GOOSENECK, "gooseneck"),
    (cut_single_dovetail_corner_joint, SingleDovetailSizeParameter(atan(scalar(1, 8)), scalar(1), scalar(4)), "dovetail"),
])
def test_length_stops_the_profile_short_of_the_inside_of_the_corner(cut, size, name):
    import dataclasses
    arrangement = _arrangement()
    field = {"hammerhead": "hammer_depth", "gooseneck": "gooseneck_depth", "dovetail": "length"}[name]
    at = _material(arrangement, cut(arrangement, dataclasses.replace(size, **{field: scalar(4)})), name)
    # timber2's end face is at v = -3, so the profile runs to v = 1.
    for v in (-HALF + MARGIN, 0, 1 - MARGIN):
        assert at(HALF - 1, v, 0) == (True, False)
    for v in (1 + MARGIN, HALF - MARGIN):
        assert at(HALF - 1, v, 0) == (False, True)


def test_length_is_measured_along_timber2_at_an_angle():
    import dataclasses
    from kumiki.example_shavings import create_canonical_example_corner_joint_timbers
    arrangement = create_canonical_example_corner_joint_timbers(corner_angle=degrees(120))
    size = SingleHammerheadSizeParameter(inches(2), inches(1), inches(3, 2), inches(5, 2))
    through = cut_practice_single_hammerhead_corner_joint(arrangement, size)
    short = cut_practice_single_hammerhead_corner_joint(arrangement, dataclasses.replace(size, hammer_depth=inches(2)))
    # A point on the profile's axis, `back` from timber2's end face along timber2.
    timber1, timber2 = arrangement.timber1, arrangement.timber2
    end_direction = timber2.get_face_direction_global(arrangement.timber2_end)
    into = -timber1.get_face_direction_global(arrangement.timber1_end)

    def in_socket_timber(joint, back):
        cutting = joint.cuttings["socket_timber"]
        end_distance = cutting.maybe_top_end_cut_distance_from_bottom \
            if arrangement.timber2_end == TimberEnd.TOP else cutting.maybe_bottom_end_cut_distance_from_bottom
        end_point = timber2.transform.local_to_global(create_v3(0, 0, end_distance))
        # Just inside the face the profile enters through.
        entry = timber2.get_closest_oriented_long_face_from_global_direction(into)
        half = timber2.get_size_in_face_normal_axis(entry) / 2
        point = end_point - end_direction * back + timber2.get_face_direction_global(entry) * (half - inches(1, 4))
        return _render_cutting(cutting).contains_point(timber2.transform.global_to_local(point))

    assert not in_socket_timber(through, inches(3))
    assert not in_socket_timber(short, inches(1))
    assert in_socket_timber(short, inches(3))


def test_length_longer_than_timber1_is_refused():
    import dataclasses
    with pytest.raises(AssertionError, match="hammer_depth"):
        cut_practice_single_hammerhead_corner_joint(_arrangement(), dataclasses.replace(HAMMERHEAD, hammer_depth=scalar(7)))
