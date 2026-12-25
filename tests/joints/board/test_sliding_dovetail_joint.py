"""Tests for the sliding dovetail joint with locking keys."""

import warnings
from dataclasses import replace

import pytest

from kumiki.example_shavings import create_canonical_example_board_butt_joint_boards_end_to_face
from kumiki.joints.workshop.board import (
    SlidingDovetailKeyParameters,
    cut_practice_sliding_dovetail_joint_on_orthogonal_boards,
    cut_practice_sliding_dovetail_joint_with_locking_keys,
)
from kumiki.rule import create_v3, degrees, inches, safe_equality_test, tan
from kumiki.timber import CutTimber, TimberFace


def _arrangement():
    """Return the end-to-face boards: the butt board comes in along -Y, slides along Z and has its top face toward -X."""
    return replace(create_canonical_example_board_butt_joint_boards_end_to_face(),
                   top_face_on_butt_timber=TimberFace.FRONT)


def _key(**changes):
    """Return a key 1/2" wide, 1" long and 1/4" deep, its tip 1/4" past the top face and its middle 1" in from the front."""
    return replace(SlidingDovetailKeyParameters(
        key_width=inches(1, 2), key_length=inches(1), key_depth=inches(1, 4),
        key_start_position_past_top_face_on_butt_timber=inches(1, 4),
        key_offset_from_front_face_on_butt_timber=inches(1)), **changes)


def _cut(keys, arrangement=None):
    return cut_practice_sliding_dovetail_joint_with_locking_keys(
        arrangement or _arrangement(), inches(1, 4), inches(1, 2), degrees(10), keys)


def _contains(joint, timber):
    """Return a test of whether a point, in eighths of an inch, is in `timber` as the joint cuts it."""
    csg = CutTimber(timber, cuts=[joint.cuttings[timber.ticket.path]]).render_timber_with_cuts_csg_local()
    return lambda x, y, z: csg.contains_point(
        timber.transform.global_to_local(create_v3(inches(x, 8), inches(y, 8), inches(z, 8))))


@pytest.mark.parametrize("angle", [0, 10, 30, 45])
def test_dovetail_angle_leans_each_side_out_from_perpendicular(angle):
    arrangement = _arrangement()
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        joint = cut_practice_sliding_dovetail_joint_on_orthogonal_boards(
            arrangement, inches(1, 4), inches(1, 2), degrees(angle))
    in_butt = _contains(joint, arrangement.butt_timber)
    # In eighths of an inch, the dovetail is 4 wide at the shoulder (y = 4) and 2 deep.
    for depth in (0.1, 1, 1.9):
        edge = 2 + depth * tan(degrees(angle))
        for side in (-1, 1):
            assert in_butt(side * (edge - 0.02), 4 - depth, 0)
            assert not in_butt(side * (edge + 0.02), 4 - depth, 0)


@pytest.mark.parametrize("angle", [-1, 90])
def test_dovetail_angle_out_of_range(angle):
    with pytest.raises(ValueError, match="dovetail_angle"):
        cut_practice_sliding_dovetail_joint_on_orthogonal_boards(
            _arrangement(), inches(1, 4), inches(1, 2), degrees(angle))


def test_wide_dovetail_angle_warns():
    with pytest.warns(UserWarning, match="0 is perpendicular"):
        cut_practice_sliding_dovetail_joint_on_orthogonal_boards(
            _arrangement(), inches(1, 4), inches(1, 2), degrees(80))


def test_keys_and_their_housings():
    arrangement = _arrangement()
    joint = _cut([_key(), _key(key_offset_from_front_face_on_butt_timber=inches(5))], arrangement)
    assert set(joint.cuttings) == {"butt_timber", "receiving_timber"}
    assert set(joint.jointAccessories) == {"key0", "key1"}
    in_butt = _contains(joint, arrangement.butt_timber)
    in_receiving = _contains(joint, arrangement.receiving_timber)

    # The keys are 1/8" to 3/8" into the receiving board (y from 4 to 2), at z = 16 and z = -16.
    for z in (16, -16):
        # the key itself: x from -6 (its tip) to 2
        assert not in_butt(0, 3, z)
        assert not in_receiving(0, 3, z)
        assert not in_receiving(-5, 3, z)
        # the housing above the tip, to x = -14
        assert not in_receiving(-13, 3, z)
        assert in_receiving(-15, 3, z)
        # below the key's bottom end
        assert in_receiving(3, 3, z)
        # deeper than the key
        assert in_receiving(-5, 1, z)
    # the dovetail between and beside the keys
    for z in (0, 12, 20):
        assert in_butt(0, 3, z)
        assert in_receiving(-5, 3, z)


def test_key_slides_out_toward_the_top_face_before_the_boards_part():
    joint = _cut([_key()])
    key = joint.jointAccessories["key0"]
    slide = key.assembly_freedom.translations[0]
    assert slide.direction.equals(create_v3(-1, 0, 0))
    assert safe_equality_test(slide.freed_after, inches(1))
    assert key.assembly_ordering.suborder < joint.cuttings["butt_timber"].assembly_ordering.suborder


def test_extra_housing_space():
    arrangement = _arrangement()
    joint = _cut([_key(top_extra_housing_space=inches(2), bottom_extra_housing_space=inches(1, 4))], arrangement)
    in_receiving = _contains(joint, arrangement.receiving_timber)
    assert not in_receiving(-21, 3, 16)
    assert in_receiving(-23, 3, 16)
    assert not in_receiving(3, 3, 16)
    assert in_receiving(5, 3, 16)


def test_warns_when_the_key_cannot_go_in():
    with pytest.warns(UserWarning, match="top_extra_housing_space"):
        _cut([_key(top_extra_housing_space=inches(1, 2))])


def test_needs_top_face_and_keys():
    with pytest.raises(Exception, match="top_face_on_butt_timber"):
        _cut([_key()], create_canonical_example_board_butt_joint_boards_end_to_face())
    with pytest.raises(AssertionError):
        _cut([])
    with pytest.raises(AssertionError):
        replace(_arrangement(), top_face_on_butt_timber=TimberFace.RIGHT)


def test_dovetail_leaves_by_the_open_end_of_its_housing():
    arrangement = _arrangement()
    joint = _cut([_key()], arrangement)
    in_receiving = _contains(joint, arrangement.receiving_timber)
    # The housing stops at the butt board's front face (z = 24) and is open at the back.
    assert in_receiving(0, 3, 25)
    assert not in_receiving(0, 3, -47)
    slide = joint.cuttings["butt_timber"].assembly_freedom.translations[0]
    assert slide.direction.equals(create_v3(0, 0, -1))
    assert safe_equality_test(slide.freed_after, inches(9))
    assert joint.cuttings["receiving_timber"].assembly_freedom.translations[0].direction.equals(create_v3(0, 0, 1))


def test_draw_offset_moves_the_housing_alone_toward_the_front_face():
    arrangement = _arrangement()
    joint = _cut([_key(housing_draw_offset=inches(1, 8))], arrangement)
    in_butt = _contains(joint, arrangement.butt_timber)
    in_receiving = _contains(joint, arrangement.receiving_timber)
    # The slot stays at z from 14 to 18; the housing is now from 15 to 19.
    assert not in_butt(0, 3, 14.5) and in_butt(0, 3, 18.5)
    assert in_receiving(-5, 3, 14.5) and not in_receiving(-5, 3, 18.5)
