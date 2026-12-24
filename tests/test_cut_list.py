"""create_rough_cut_list: the rough stock a frame needs."""

import pytest

from kumiki import *


def _timber(length, size, direction=TimberFace.TOP, at=(0, 0, 0), **ticket):
    return create_axis_aligned_timber(bottom_position=create_v3(*at), length=length, size=create_v2(*size),
                                      length_direction=direction, ticket=TimberTicket(**ticket))


def _frame(*timbers):
    return Frame(cut_timbers=[CutTimber(timber) for timber in timbers])


def test_same_size_pieces_are_listed_together_whichever_way_they_are_turned():
    cut_list = create_rough_cut_list(_frame(
        _timber(feet(3), (inches(4), inches(6)), path="a"),
        _timber(feet(8), (inches(4), inches(6)), path="long", at=(1, 0, 0)),
        _timber(feet(3), (inches(6), inches(4)), TimberFace.RIGHT, path="b", at=(2, 0, 0)),
    ))
    assert [(item.quantity, item.names) for item in cut_list] == [(1, ("long",)), (2, ("a", "b"))]
    assert (cut_list.items[1].thickness, cut_list.items[1].width, cut_list.items[1].length) == pytest.approx((inches(4), inches(6), feet(3)))


def test_materials_are_listed_apart():
    size = (inches(4), inches(4))
    cut_list = create_rough_cut_list(_frame(_timber(1, size, path="a", material="white_oak"),
                                   _timber(1, size, path="b", material="pine", at=(1, 0, 0))))
    assert [item.material for item in cut_list] == ["white_oak", "pine"]


def test_length_includes_the_tenon():
    post = _timber(feet(3), (inches(4), inches(4)), path="post")
    # The beam's own length starts at the post's face, so its tenon is extra.
    beam = _timber(feet(2), (inches(4), inches(4)), TimberFace.RIGHT, at=(inches(2), 0, feet(1)), path="beam")
    joint = cut_mortise_and_tenon_joint_on_plane_aligned_timbers(
        ButtJointTimberArrangement(butt_timber=beam, receiving_timber=post, butt_timber_end=TimberEnd.BOTTOM,
                                   front_face_on_butt_timber=TimberLongFace.FRONT),
        tenon_size=create_v2(inches(2), inches(2)), tenon_length=inches(3), mortise_depth=inches(3))
    lengths = {item.names: item.length for item in create_rough_cut_list(Frame.from_joints([joint]))}
    assert lengths[("beam",)] == pytest.approx(feet(2) + inches(3))
    assert lengths[("post",)] == pytest.approx(feet(3))


def test_an_angled_end_is_measured_to_its_long_point():
    size = (inches(4), inches(4))
    first = _timber(feet(2), size, TimberFace.RIGHT, path="first")
    second = _timber(feet(2), size, TimberFace.BACK, path="second")
    joint = cut_basic_plain_miter_joint(CornerJointTimberArrangement(
        timber1=first, timber2=second, timber1_end=TimberEnd.BOTTOM, timber2_end=TimberEnd.BOTTOM))
    for item in create_rough_cut_list(Frame.from_joints([joint])):
        assert item.length == pytest.approx(feet(2) + inches(2))


def test_format_cut_list():
    cut_list = create_rough_cut_list(_frame(_timber(feet(3), (inches(4), inches(6)), path="a"),
                                   _timber(feet(3), (inches(4), inches(6)), path="b", at=(1, 0, 0))))
    assert format_cut_list(cut_list, '"').splitlines() == [
        "Qty  Thickness  Width  Length  Pieces",
        '2    4"         6"     36"     a, b',
    ]
