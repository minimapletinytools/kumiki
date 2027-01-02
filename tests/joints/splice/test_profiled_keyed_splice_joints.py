"""Tests for the dovetail and hammerhead keyed butt splices."""

import math
import warnings

import pytest
from kumiki import *
from kumiki.joints.workshop.basic_joints import (
    cut_basic_practice_dovetail_keyed_butt_splice_joint_on_parallel_and_face_aligned_timbers,
    cut_basic_practice_hammerhead_keyed_butt_splice_joint_on_parallel_and_face_aligned_timbers,
)

# Timbers are 4" across the front face and 6" thick under it.
WIDTH, THICKNESS = 4.0, 6.0
MARGIN = 0.05

DOVETAIL = DovetailSpliceKeySizeParameter(angle=degrees(15), small_width=inches(1), total_length=inches(6), depth=inches(1))
HAMMERHEAD = HammerheadSpliceKeySizeParameter(
    hammer_large_width=inches(2), hammer_small_width=inches(1), hammer_head_length=inches(3, 2),
    hammer_total_length=inches(6), hammer_depth=inches(1))


def _arrangement(timber1_end=TimberEnd.TOP, timber2_size=None, timber2_shift=None, top_face=None):
    """Return two timbers butted end to end along X at the origin, front faces up."""
    length = inches(30)
    size = create_v2(inches(WIDTH), inches(THICKNESS))
    up = timber1_end == TimberEnd.TOP
    timber1 = create_timber(length=length, size=size, bottom_position=create_v3(-length if up else 0, 0, 0),
                            length_direction=create_v3(1 if up else -1, 0, 0), width_direction=create_v3(0, 1, 0),
                            ticket="timber1")
    timber2 = create_timber(length=length, size=size if timber2_size is None else timber2_size,
                            bottom_position=timber2_shift if timber2_shift is not None else create_v3(0, 0, 0),
                            length_direction=create_v3(1, 0, 0), width_direction=create_v3(0, 1, 0), ticket="timber2")
    return SpliceJointTimberArrangement(timber1=timber1, timber2=timber2, timber1_end=timber1_end,
                                        timber2_end=TimberEnd.BOTTOM, front_face_on_timber1=TimberLongFace.FRONT,
                                        top_face_on_timber1=top_face)


def _material(arrangement, joint):
    """Return at(u, s, d) -> (in timber1, in timber2, in a key), in inches.

    u runs along the timbers from timber1's end into timber2, s from timber1's centerline toward
    its RIGHT face, d down from the front face.
    """
    timber1, timber2 = arrangement.timber1, arrangement.timber2
    u_axis = timber1.get_face_direction_global(arrangement.timber1_end)
    s_axis = timber1.get_face_direction_global(TimberLongFace.RIGHT)
    d_axis = -timber1.get_face_direction_global(TimberLongFace.FRONT)
    end = timber1.get_bottom_position_global() + (
        timber1.get_length_direction_global() * timber1.length if arrangement.timber1_end == TimberEnd.TOP else create_v3(0, 0, 0))
    origin = end - d_axis * timber1.get_size_in_face_normal_axis(TimberLongFace.FRONT) / 2
    csgs = [(t, CutTimber.from_joints(t, [joint]).render_timber_with_cuts_csg_local()) for t in (timber1, timber2)]

    def at(u, s, d):
        point = origin + u_axis * inches(u) + s_axis * inches(s) + d_axis * inches(d)
        return (*(csg.contains_point(t.transform.global_to_local(point)) for t, csg in csgs),
                any(key.get_csg_local().contains_point(key.transform.global_to_local(point))
                    for key in joint.jointAccessories.values()))
    return at


def _dovetail_half_width(key=DOVETAIL):
    return lambda along: float(key.small_width) / float(inches(1)) / 2 + along * math.tan(float(key.angle))


def _hammerhead_half_width(key=HAMMERHEAD):
    inch = float(inches(1))
    small, large = float(key.hammer_small_width) / inch / 2, float(key.hammer_large_width) / inch / 2
    neck = float(key.hammer_total_length / 2 - key.hammer_head_length) / inch
    return lambda along: min(large, max(small, small + along - neck))


def _assert_key(at, half_width_at, length, depth, center_s=0.0, splice_u=0.0):
    """Check both timbers and the key against a key of half width `half_width_at(distance from the splice)`."""
    for sign, wood in ((-1, (True, False, False)), (1, (False, True, False))):
        for along in (MARGIN, length / 3, length * 0.7, length - MARGIN):
            u = splice_u + sign * along
            half_width = half_width_at(along)
            for d in (MARGIN, depth - MARGIN):
                for s in (0, half_width - MARGIN, -half_width + MARGIN):
                    assert at(u, center_s + s, d) == (False, False, True)
                for s in (half_width + MARGIN, -half_width - MARGIN):
                    assert at(u, center_s + s, d) == wood
            if depth < THICKNESS:
                assert at(u, center_s, depth + MARGIN) == wood
        assert at(splice_u + sign * (length + MARGIN), center_s, MARGIN) == wood


@pytest.mark.parametrize("timber1_end", [TimberEnd.TOP, TimberEnd.BOTTOM])
def test_dovetail_key_and_its_sockets(timber1_end):
    arrangement = _arrangement(timber1_end)
    joint = cut_practice_single_dovetail_keyed_butt_splice_joint_on_parallel_and_face_aligned_timbers(arrangement, DOVETAIL)
    assert list(joint.cuttings) == ["timber1", "timber2"]
    assert list(joint.jointAccessories) == ["key0"] and isinstance(joint.jointAccessories["key0"], CSGAccessory)
    _assert_key(_material(arrangement, joint), _dovetail_half_width(), 3.0, 1.0)

    # Both timbers are cut at timber1's end, and the key lifts out of the front face.
    timber1_cut, timber2_cut = joint.cuttings["timber1"], joint.cuttings["timber2"]
    if timber1_end == TimberEnd.TOP:
        assert timber1_cut.maybe_top_end_cut_distance_from_bottom == arrangement.timber1.length
    else:
        assert timber1_cut.maybe_bottom_end_cut_distance_from_bottom == 0
    assert timber2_cut.maybe_bottom_end_cut_distance_from_bottom == 0
    freedom = joint.jointAccessories["key0"].assembly_freedom
    assert freedom is not None
    assert freedom.translations[0].direction.equals(arrangement.timber1.get_face_direction_global(TimberLongFace.FRONT))
    assert freedom.translations[0].freed_after == inches(1)


@pytest.mark.parametrize("timber1_end", [TimberEnd.TOP, TimberEnd.BOTTOM])
def test_hammerhead_key_and_its_sockets(timber1_end):
    arrangement = _arrangement(timber1_end)
    joint = cut_practice_single_hammerhead_keyed_butt_splice_joint_on_parallel_and_face_aligned_timbers(arrangement, HAMMERHEAD)
    assert list(joint.jointAccessories) == ["key0"]
    _assert_key(_material(arrangement, joint), _hammerhead_half_width(), 3.0, 1.0)


def test_keys_are_laid_out_from_the_side_face():
    """Distances run from timber1's RIGHT face by default, and from top_face_on_timber1 when set."""
    key = DovetailSpliceKeySizeParameter(angle=degrees(10), small_width=inches(1, 2), total_length=inches(4), depth=inches(1))
    half_width = _dovetail_half_width(key)
    for top_face, side_sign in ((None, 1), (TimberLongFace.LEFT, -1)):
        arrangement = _arrangement(top_face=top_face)
        joint = cut_practice_dovetail_keyed_butt_splice_joint_on_parallel_and_face_aligned_timbers(
            arrangement, [inches(1), inches(2)], [key, key])
        assert list(joint.jointAccessories) == ["key0", "key1"]
        at = _material(arrangement, joint)
        for distance in (1.0, 3.0):
            _assert_key(at, half_width, 2.0, 1.0, center_s=side_sign * (WIDTH / 2 - distance))
        # Between the keys is wood.
        assert at(-1.0, 0, MARGIN) == (True, False, False)

    arrangement = _arrangement()
    offset = cut_practice_single_dovetail_keyed_butt_splice_joint_on_parallel_and_face_aligned_timbers(
        arrangement, key, lateral_offset=inches(1))
    _assert_key(_material(arrangement, offset), half_width, 2.0, 1.0, center_s=1.0)


def test_joint_center_and_through_depth():
    arrangement = _arrangement()
    through = HammerheadSpliceKeySizeParameter(
        hammer_large_width=inches(2), hammer_small_width=inches(1), hammer_head_length=inches(3, 2),
        hammer_total_length=inches(6))
    joint = cut_practice_single_hammerhead_keyed_butt_splice_joint_on_parallel_and_face_aligned_timbers(
        arrangement, through, joint_center_relative_to_timber1_end=inches(2))
    at = _material(arrangement, joint)
    _assert_key(at, _hammerhead_half_width(through), 3.0, THICKNESS, splice_u=-2.0)
    assert joint.cuttings["timber1"].maybe_top_end_cut_distance_from_bottom == arrangement.timber1.length - inches(2)
    assert joint.cuttings["timber2"].maybe_bottom_end_cut_distance_from_bottom == -inches(2)


def test_basic_joints_and_japanese_names():
    arrangement = _arrangement()
    dovetail = cut_basic_practice_dovetail_keyed_butt_splice_joint_on_parallel_and_face_aligned_timbers(arrangement)
    _assert_key(_material(arrangement, dovetail),
                _dovetail_half_width(DovetailSpliceKeySizeParameter(degrees(15), inches(1), inches(4))), 2.0, 2.0)
    hammerhead = cut_basic_practice_hammerhead_keyed_butt_splice_joint_on_parallel_and_face_aligned_timbers(arrangement)
    _assert_key(_material(arrangement, hammerhead), _hammerhead_half_width(HammerheadSpliceKeySizeParameter(
        inches(2), inches(1), inches(1), inches(4))), 2.0, 2.0)
    assert (cut_practice_chigiri_tsugi_on_parallel_and_face_aligned_timbers
            is cut_practice_single_dovetail_keyed_butt_splice_joint_on_parallel_and_face_aligned_timbers)


def test_invalid_keys_and_arrangements_raise():
    arrangement = _arrangement()
    cut = cut_practice_dovetail_keyed_butt_splice_joint_on_parallel_and_face_aligned_timbers
    with pytest.raises(AssertionError, match="same length"):
        cut(arrangement, [inches(2)], [DOVETAIL, DOVETAIL])
    with pytest.raises(AssertionError, match="crosses the side face"):
        cut(arrangement, [inches(1, 2)], [DOVETAIL])
    with pytest.raises(AssertionError, match="overlaps"):
        cut(arrangement, [inches(3, 2), inches(1)], [DOVETAIL, DOVETAIL])
    with pytest.raises(AssertionError, match="runs past the face opposite"):
        cut(arrangement, [inches(7, 2)], [DOVETAIL])
    with pytest.raises(AssertionError, match="depth"):
        cut(arrangement, [inches(2)], [DovetailSpliceKeySizeParameter(degrees(15), inches(1), inches(6), depth=inches(7))])
    with pytest.raises(AssertionError, match="total_length"):
        cut(arrangement, [inches(2)], [DovetailSpliceKeySizeParameter(degrees(15), inches(1), inches(80))])
    with pytest.raises(AssertionError, match="hammer_head_length"):
        cut_practice_single_hammerhead_keyed_butt_splice_joint_on_parallel_and_face_aligned_timbers(
            arrangement, HammerheadSpliceKeySizeParameter(inches(2), inches(1), inches(4), inches(6)))

    narrow = _arrangement(timber2_size=create_v2(inches(2), inches(THICKNESS)))
    with pytest.raises(AssertionError, match="timber2"):
        cut(narrow, [inches(2)], [DOVETAIL])
    stepped = _arrangement(timber2_shift=create_v3(0, 0, inches(1)))
    with pytest.raises(ValueError, match="flush"):
        cut(stepped, [inches(2)], [DOVETAIL])


@pytest.mark.parametrize("cut, key", [
    (cut_practice_single_dovetail_keyed_butt_splice_joint_on_parallel_and_face_aligned_timbers, DOVETAIL),
    (cut_practice_single_hammerhead_keyed_butt_splice_joint_on_parallel_and_face_aligned_timbers, HAMMERHEAD),
])
def test_print_clearance_opens_the_sockets(cut, key):
    from kumiki.blueprint import _cut_timber_to_trimesh
    arrangement = _arrangement()
    joint = cut(arrangement, key)
    for timber in (arrangement.timber1, arrangement.timber2):
        cut_timber = CutTimber.from_joints(timber, [joint])
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            plain = _cut_timber_to_trimesh(cut_timber, local=True)
            loose = _cut_timber_to_trimesh(cut_timber, local=True, clearance=inches(1, 32))
        assert plain.is_watertight and len(plain.split(only_watertight=False)) == 1
        assert loose.is_watertight and len(loose.split(only_watertight=False)) == 1
        assert loose.volume < plain.volume
