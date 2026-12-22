"""
Tests for SpliceLapStubTenonParameters on the kanawa tsugi and the lapped gooseneck
"""

import warnings
from dataclasses import replace

import pytest
from kumiki import *
from kumiki.example_shavings import create_canonical_example_splice_joint_timbers

SL, DD = inches(10), inches(1)
# The default dado height: the rebate, 1", over cos(scarf angle).
DH = inches(1) * SL / (2 * sqrt((SL / 2) ** 2 - (inches(1) / 2) ** 2))


def test_single_and_multi_stub_tenon_positions():
    assert SpliceLapStubTenonParameters.single_stub_tenon(inches(1)).position_and_widths == [(0, inches(1))]
    multi = SpliceLapStubTenonParameters.multi_stub_tenon(inches(1, 2), 3, inches(2))
    assert [float(p) for p, _ in multi.position_and_widths] == pytest.approx([-float(inches(2)), 0, float(inches(2))])


@pytest.mark.parametrize("make", [
    lambda: SpliceLapStubTenonParameters([]),
    lambda: SpliceLapStubTenonParameters.single_stub_tenon(scalar(0)),
    lambda: SpliceLapStubTenonParameters.multi_stub_tenon(inches(1), 0, inches(2)),
    lambda: SpliceLapStubTenonParameters.multi_stub_tenon(inches(1), 2, inches(1, 2)),
])
def test_bad_stub_tenons_are_refused(make):
    with pytest.raises(ValueError):
        make()


def _owners(joint, point):
    """Return the paths of the cut timbers that hold `point`."""
    cuts = Frame.from_joints([joint]).cut_timbers
    return [c.timber.ticket.path for c in cuts
            if c.render_timber_with_cuts_csg_local().contains_point(c.timber.transform.global_to_local(point))]


def _kanawa(stubs=None, **kwargs):
    arrangement = replace(create_canonical_example_splice_joint_timbers(), front_face_on_timber1=TimberLongFace.FRONT)
    joint = cut_rebated_oblique_and_dadoed_scarf_joint_on_parallel_and_face_aligned_timbers(
        arrangement, rebated_shoulder_depth=inches(1), scarf_length=SL - 2 * DD, dado_depth=DD,
        stub_tenons=stubs, **kwargs)
    return arrangement, joint


def _kanawa_dado_point(arrangement, lateral, timber=1):
    """Return a point halfway through timber1's (or timber2's) dado, `lateral` along front_face_on_timber1's normal."""
    t1 = arrangement.timber1
    u = -t1.get_length_direction_global()
    v = t1.get_face_direction_global(TimberLongFace.FRONT.rotate_right())
    H = t1.get_size_in_face_normal_axis(TimberLongFace.LEFT)
    end = t1.get_bottom_position_global() + t1.get_length_direction_global() * t1.length
    sign = -1 if timber == 1 else 1
    return end + (u * (SL / 2 - DD / 2) + v * (H / 2 - (H / 2 - DH) / 2)) * sign \
        + t1.get_face_direction_global(TimberLongFace.FRONT) * lateral


def test_kanawa_stubs_stand_in_each_dado():
    arrangement, joint = _kanawa(SpliceLapStubTenonParameters.multi_stub_tenon(inches(3, 4), 2, inches(2)))
    for timber in (1, 2):
        own = f"timber{timber}"
        other = "timber2" if timber == 1 else "timber1"
        assert _owners(joint, _kanawa_dado_point(arrangement, inches(1), timber)) == [own]
        assert _owners(joint, _kanawa_dado_point(arrangement, -inches(1), timber)) == [own]
        assert _owners(joint, _kanawa_dado_point(arrangement, scalar(0), timber)) == [other]


def test_kanawa_without_stubs_leaves_the_dado_to_the_other_timber():
    arrangement, joint = _kanawa()
    assert _owners(joint, _kanawa_dado_point(arrangement, scalar(0))) == ["timber2"]


def test_kanawa_stub_tenon_width_is_deprecated_and_matches_a_stub_on_the_profile():
    offset = inches(1, 2)
    with pytest.warns(FutureWarning, match="stub_tenon_width is deprecated"):
        arrangement, old = _kanawa(stub_tenon_width=inches(1), lateral_offset_from_midline=offset)
    _, new = _kanawa(SpliceLapStubTenonParameters([(offset, inches(1))]), lateral_offset_from_midline=offset)
    for lateral in (offset, offset + inches(3, 4), offset - inches(3, 4)):
        point = _kanawa_dado_point(arrangement, lateral)
        assert _owners(old, point) == _owners(new, point)
    with pytest.raises(ValueError), warnings.catch_warnings():
        warnings.simplefilter("ignore", FutureWarning)
        _kanawa(SpliceLapStubTenonParameters.single_stub_tenon(inches(1)), stub_tenon_width=inches(1))


def _gooseneck(stubs, lap_length=inches(3)):
    arrangement = replace(create_canonical_example_splice_joint_timbers(), front_face_on_timber1=TimberLongFace.RIGHT)
    joint = cut_lapped_gooseneck_joint_on_aligned_timbers(
        arrangement, gooseneck_length=inches(6), gooseneck_small_width=inches(1), gooseneck_large_width=inches(3),
        gooseneck_head_length=inches(2), lap_length=lap_length, gooseneck_depth=inches(2), stub_tenons=stubs)
    return arrangement, joint


def test_gooseneck_stub_stands_in_the_gooseneck_timbers_lap():
    arrangement, joint = _gooseneck(SpliceLapStubTenonParameters.single_stub_tenon(inches(1)))
    t1 = arrangement.timber1
    face = t1.get_face_direction_global(TimberLongFace.RIGHT)
    across = t1.get_face_direction_global(TimberLongFace.RIGHT.rotate_right())
    end = t1.get_bottom_position_global() + t1.get_length_direction_global() * t1.length
    # Halfway along the lap, which runs past timber1's nominal end into timber2, and halfway through the
    # gooseneck timber's lap waste (the side away from its face).
    lap_middle = end + t1.get_length_direction_global() * inches(3, 2) - face * inches(1)
    assert _owners(joint, lap_middle) == ["timber1"]
    assert _owners(joint, lap_middle + across * inches(1)) == ["timber2"]


def test_gooseneck_stubs_need_a_lap_and_must_fit():
    with pytest.raises(ValueError):
        _gooseneck(SpliceLapStubTenonParameters.single_stub_tenon(inches(1)), lap_length=scalar(0))
    with pytest.raises(ValueError):
        _gooseneck(SpliceLapStubTenonParameters.single_stub_tenon(inches(6)))
