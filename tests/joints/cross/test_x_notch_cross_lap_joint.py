"""
Tests for the cross lap with an X-shaped notch (たすき掛渡腮 / Tasuki Gake Watari Ago)
"""

import pytest
from kumiki import *
from kumiki.example_shavings import create_canonical_example_cross_joint_timbers
from tests.testing_shavings import create_centered_horizontal_timber


def _timbers(overlap=2):
    """Return 10x10 timbers crossing at the origin: timber1 along x below, timber2 along y above."""
    timber1 = create_centered_horizontal_timber(direction='x', length=100, size=(10, 10), zoffset=-5)
    timber2 = create_centered_horizontal_timber(direction='y', length=100, size=(10, 10), zoffset=5 - overlap)
    return timber1, timber2


def _has(joint, key, x, y, z):
    cutting = joint.cuttings[key]
    solid = CutTimber(cutting.timber, cuts=[cutting]).render_timber_with_cuts_csg_local()
    return solid.contains_point(cutting.timber.transform.global_to_local(create_v3(scalar(x), scalar(y), scalar(z))))


def _cut(overlap=2, **kwargs):
    timber1, timber2 = _timbers(overlap)
    return cut_practice_cross_lap_joint_with_X_shaped_notch_on_face_aligned_timbers(
        CrossJointTimberArrangement(timber1=timber1, timber2=timber2, **kwargs))


@pytest.mark.parametrize("point, keeper", [
    ((3, 0, -1), "timberA"), ((-3, 0, -1), "timberA"),
    ((0, 3, -1), "timberB"), ((0, -3, -1), "timberB"),
    ((4, 3, -1), "timberA"), ((3, -4, -1), "timberB"),
])
def test_each_timber_keeps_the_quarters_toward_its_own_ends(point, keeper):
    joint = _cut()
    other = "timberB" if keeper == "timberA" else "timberA"
    assert _has(joint, keeper, *point)
    assert not _has(joint, other, *point)


def test_timbers_are_whole_outside_the_overlap():
    joint = _cut()
    for x, y in ((0, 3), (3, 0)):
        assert _has(joint, "timberA", x, y, -3) and not _has(joint, "timberB", x, y, -3)
        assert _has(joint, "timberB", x, y, 1) and not _has(joint, "timberA", x, y, 1)
    assert _has(joint, "timberA", 20, 3, -1)
    assert _has(joint, "timberB", 3, 20, -1)


def test_front_face_picks_the_lapped_face_when_the_timbers_overlap_fully():
    joint = _cut(overlap=10, front_face_on_timber1=None)
    assert _has(joint, "timberA", 3, 0, -5) and _has(joint, "timberB", 0, 3, -5)
    assert not _has(joint, "timberA", 0, 3, -5) and not _has(joint, "timberB", 3, 0, -5)


def test_timbers_come_apart_along_the_lap():
    joint = _cut()
    for key, direction in (("timberA", -1), ("timberB", 1)):
        freedom = joint.cuttings[key].assembly_freedom
        assert freedom is not None
        assert freedom.translations[0].direction.equals(create_v3(0, 0, direction))
        assert freedom.translations[0].freed_after == 2


def test_rejects_timbers_that_do_not_overlap():
    with pytest.raises(AssertionError):
        _cut(overlap=-1)


def test_rejects_one_timber_reaching_past_the_other():
    timber1 = create_centered_horizontal_timber(direction='x', length=100, size=(10, 10), zoffset=0)
    timber2 = create_centered_horizontal_timber(direction='y', length=100, size=(10, 4), zoffset=0)
    with pytest.raises(AssertionError, match="more than"):
        cut_practice_cross_lap_joint_with_X_shaped_notch_on_face_aligned_timbers(
            CrossJointTimberArrangement(timber1=timber1, timber2=timber2))


def test_rejects_timbers_that_are_not_face_aligned():
    arrangement = create_canonical_example_cross_joint_timbers(lateral_offset=inches(3))
    turned = create_timber(length=inches(48), size=arrangement.timber2.size, bottom_position=create_v3(0, -inches(24), inches(3)),
                           length_direction=create_v3(0, 1, 0), width_direction=create_v3(1, 0, 1) / sqrt(2))
    with pytest.raises(AssertionError, match="face-aligned"):
        cut_practice_cross_lap_joint_with_X_shaped_notch_on_face_aligned_timbers(
            CrossJointTimberArrangement(timber1=arrangement.timber1, timber2=turned))


def test_skewed_timbers_are_divided_along_the_diagonals_of_their_crossing():
    timber1 = create_timber(length=100, size=create_v2(10, 10), bottom_position=create_v3(-50, 0, -5),
                            length_direction=create_v3(1, 0, 0), width_direction=create_v3(0, 1, 0))
    timber2 = create_timber(length=100, size=create_v2(10, 10), bottom_position=create_v3(-30, -40, 3),
                            length_direction=create_v3(3, 4, 0) / 5, width_direction=create_v3(-4, 3, 0) / 5)
    joint = cut_practice_cross_lap_joint_with_X_shaped_notch_on_face_aligned_timbers(
        CrossJointTimberArrangement(timber1=timber1, timber2=timber2))
    for point, keeper, other in (((4, 0, -1), "timberA", "timberB"), ((-4, 0, -1), "timberA", "timberB"),
                                 ((2, 3, -1), "timberB", "timberA"), ((-2, -3, -1), "timberB", "timberA")):
        assert _has(joint, keeper, *point) and not _has(joint, other, *point)
