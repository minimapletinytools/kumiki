"""Arrangement and attachment errors name the timbers they are about."""

import warnings
from dataclasses import replace

import pytest

from kumiki import *


def _post_and_rail():
    post = create_axis_aligned_timber(create_v3(0, 0, 0), m(1), create_v2(mm(90), mm(90)),
                                      TimberFace.TOP, TimberFace.RIGHT, ticket='post')
    rail = create_axis_aligned_timber(create_v3(-m(0.5), 0, m(1)), m(1), create_v2(mm(90), mm(90)),
                                      TimberFace.RIGHT, TimberFace.FRONT, ticket='top rail')
    return post, rail


def test_a_failed_arrangement_check_names_its_timbers():
    post, rail = _post_and_rail()
    arrangement = ButtJointTimberArrangement(butt_timber=post, receiving_timber=rail, butt_timber_end=TimberEnd.TOP,
                                             front_face_on_butt_timber=TimberLongFace.RIGHT)
    with pytest.raises(KumikiArrangementError) as raised:
        arrangement_check(arrangement.check_plane_aligned(), arrangement)
    assert str(raised.value).startswith(
        "ButtJointTimberArrangement (butt_timber 'post', receiving_timber 'top rail'): front_face_on_butt_timber (RIGHT)")
    assert str(raised.value).endswith("use FRONT or BACK")


def test_an_error_about_no_arrangement_is_as_given():
    with pytest.raises(KumikiArrangementError, match="^tenon too long$"):
        arrangement_check("tenon too long")


def test_an_attached_timber_with_no_length_says_which_and_why():
    post, _ = _post_and_rail()
    with warnings.catch_warnings():
        warnings.simplefilter('ignore')
        with pytest.raises(KumikiArrangementError) as raised:
            attach_plane_aligned_timber(post, create_v2(mm(50), mm(50)), TimberLongFace.FRONT, pi / 2, -m(0.1), ticket='brace')
    message = str(raised.value)
    assert "the attached timber 'brace' would have no length" in message
    assert "'post's FRONT face or its opposite" in message
    assert "must be more than 0" in message


def _moved(timber, by):
    return replace(timber, transform=Transform(position=timber.transform.position + by, orientation=timber.transform.orientation))


def test_a_butt_timber_extended_past_its_ends_must_reach_the_receiving_timber():
    from kumiki.example_shavings import create_canonical_example_butt_joint_timbers
    arrangement = create_canonical_example_butt_joint_timbers()
    assert arrangement.check_timbers_intersect() is None
    butt = arrangement.butt_timber
    # Short of the receiving timber, or past it along its own length: extended, it still reaches.
    assert replace(arrangement, butt_timber=_moved(butt, butt.get_length_direction_global() * 5)).check_timbers_intersect() is None
    # Beside it, or the receiving timber ending before the butt arrives: it doesn't.
    beside = replace(arrangement, butt_timber=_moved(butt, butt.get_width_direction_global() * m(1)))
    assert beside.check_timbers_intersect().startswith(
        "butt_timber and receiving_timber don't intersect, even with butt_timber extended past its ends (a ")
    receiving = arrangement.receiving_timber
    short = replace(arrangement, receiving_timber=_moved(receiving, receiving.get_length_direction_global() * (receiving.length + m(1))))
    assert short.check_timbers_intersect() is not None


@pytest.mark.parametrize("make, extended", [
    ("create_canonical_example_right_angle_corner_joint_timbers", True),
    ("create_canonical_example_splice_joint_timbers", True),
    ("create_canonical_example_cross_joint_timbers", False),
])
def test_two_timbers_that_dont_meet_are_caught(make, extended):
    import kumiki.example_shavings as examples
    arrangement = getattr(examples, make)()
    assert arrangement.check_timbers_intersect() is None
    apart = replace(arrangement, timber2=_moved(arrangement.timber2, arrangement.timber2.get_width_direction_global() * m(1)))
    error = apart.check_timbers_intersect()
    assert error.startswith("timber1 and timber2 don't intersect")
    assert ("extended past their ends" in error) == extended


def test_crossing_timbers_must_overlap_not_just_touch():
    from kumiki.example_shavings import create_canonical_example_cross_joint_timbers
    arrangement = create_canonical_example_cross_joint_timbers()
    t1, t2 = arrangement.timber1, arrangement.timber2
    normal = arrangement.compute_normalized_timber_cross_product()
    # Stacked so their faces just meet: no overlap.
    reach = (t1.get_size_in_direction_3d(normal) + t2.get_size_in_direction_3d(normal)) / 2
    gap = safe_dot_product(t2.get_bottom_position_global() - t1.get_bottom_position_global(), normal)
    stacked = replace(arrangement, timber2=_moved(t2, normal * (reach - gap)))
    assert stacked.check_timbers_intersect().endswith("(they only touch)")
