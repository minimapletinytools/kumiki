"""
Tests for cut_practice_diagonal_keyed_splice_joint_with_blind_stub_tenons
"""

import pytest
from kumiki import *

W, H = inches(4), inches(6)
LAP, D = inches(10), inches(1)
TENON_W, TENON_INSET = inches(1, 2), inches(1, 2)
KEY = create_v2(inches(1), inches(1, 2))


def _timbers(timber1_end: TimberEnd):
    """Return two 4x6 timbers along +X overlapping by 20", joined at timber1's `timber1_end`."""
    length = inches(30)
    if timber1_end == TimberEnd.TOP:
        timber1 = create_timber(length=length, size=create_v2(W, H), bottom_position=create_v3(-length + inches(4), 0, 0),
                                length_direction=create_v3(1, 0, 0), width_direction=create_v3(0, 1, 0), ticket="timber1")
    else:
        timber1 = create_timber(length=length, size=create_v2(W, H), bottom_position=create_v3(inches(4), 0, 0),
                                length_direction=create_v3(-1, 0, 0), width_direction=create_v3(0, -1, 0), ticket="timber1")
    timber2 = create_timber(length=length, size=create_v2(W, H), bottom_position=create_v3(-inches(16), 0, 0),
                            length_direction=create_v3(1, 0, 0), width_direction=create_v3(0, 1, 0), ticket="timber2")
    return timber1, timber2


def _cut(timber1_end=TimberEnd.TOP, diagonal=TimberLongEdge.RIGHT_FRONT, front=None):
    timber1, timber2 = _timbers(timber1_end)
    arrangement = SpliceJointTimberArrangement(
        timber1=timber1, timber2=timber2, timber1_end=timber1_end, timber2_end=TimberEnd.BOTTOM,
        front_face_on_timber1=front,
    )
    joint = cut_practice_diagonal_keyed_splice_joint_with_blind_stub_tenons(
        arrangement, diagonal, LAP, KEY, TENON_W, D, TENON_INSET,
    )
    return timber1, timber2, joint


def _solids(timber1, timber2, joint):
    """Return (in_timber1, in_timber2) tests taking (u, x, y): u toward timber1's end from it, (x, y) timber1-local."""
    csgs = [
        CutTimber(t, cuts=[joint.cuttings[t.ticket.path]]).render_timber_with_cuts_csg_local()
        for t in (timber1, timber2)
    ]
    end_dir = timber1.get_face_direction_global(TimberEnd.TOP)
    end = timber1.get_bottom_position_global() + end_dir * timber1.length
    if joint.cuttings[timber1.ticket.path].get_maybe_bottom_end_cut() is not None:
        end_dir = -end_dir
        end = timber1.get_bottom_position_global()

    def point(u, x, y):
        return end + end_dir * u + timber1.get_width_direction_global() * x + timber1.get_height_direction_global() * y

    def in_timber(i):
        timber = (timber1, timber2)[i]
        return lambda u, x, y: csgs[i].contains_point(timber.transform.global_to_local(point(u, x, y)))

    return in_timber(0), in_timber(1)


@pytest.mark.parametrize("timber1_end", [TimberEnd.TOP, TimberEnd.BOTTOM])
def test_halves_tenons_mortises_and_key(timber1_end):
    """Each timber keeps its half over the lap, its L tenon past it, and a mortise for the other's tenon."""
    timber1, timber2, joint = _cut(timber1_end)
    in1, in2 = _solids(timber1, timber2, joint)
    # RIGHT_FRONT diagonal, front FRONT: timber1 keeps the (-x, +y) corner, timber2 (+x, -y).
    near1 = (-W / 2 + inches(1, 4), H / 2 - inches(1, 4))
    near2 = (W / 2 - inches(1, 4), -H / 2 + inches(1, 4))

    lap_u = -D - inches(2)
    assert in1(lap_u, *near1) and not in1(lap_u, *near2)
    assert in2(lap_u, *near2) and not in2(lap_u, *near1)

    # timber1's tenon, u in [-D, 0]: a leg 3/4" in from the -x face.
    tenon_u = -D / 2
    on_leg = (-W / 2 + inches(3, 4), scalar(0))
    outside_leg = (-W / 2 + inches(1, 4), scalar(0))
    assert in1(tenon_u, *on_leg) and not in2(tenon_u, *on_leg)
    assert not in1(tenon_u, *outside_leg) and in2(tenon_u, *outside_leg)
    assert not in1(tenon_u, *near2) and in2(tenon_u, *near2)
    assert not in1(inches(1, 2), *on_leg)

    # timber2's tenon, u in [-2D - LAP, -D - LAP], mirrors it.
    tenon2_u = -D - LAP - D / 2
    on_leg2 = (W / 2 - inches(3, 4), scalar(0))
    assert in2(tenon2_u, *on_leg2) and not in1(tenon2_u, *on_leg2)
    assert not in2(tenon2_u - D, *on_leg2)

    # The key slot crosses the split plane at the middle of the lap.
    key_u = -D - LAP / 2
    assert not in1(key_u, scalar(0), scalar(0)) and not in2(key_u, scalar(0), scalar(0))
    assert in1(key_u + KEY[0], *near1) and in2(key_u + KEY[0], *near2)

    key = joint.jointAccessories["key"]
    assert isinstance(key, CSGAccessory)


def test_opposite_edges_give_the_same_joint():
    """RIGHT_FRONT and LEFT_BACK name the same split plane."""
    a = _cut(diagonal=TimberLongEdge.RIGHT_FRONT)
    b = _cut(diagonal=TimberLongEdge.LEFT_BACK)
    in_a = _solids(*a)
    in_b = _solids(*b)
    for u in (-D / 2, -D - inches(3), -D - LAP - D / 2):
        for x, y in ((-inches(1), inches(2)), (inches(1), -inches(2)), (-inches(3, 2), scalar(0))):
            assert in_a[0](u, x, y) == in_b[0](u, x, y)
            assert in_a[1](u, x, y) == in_b[1](u, x, y)


def test_front_face_picks_timber1_half():
    """timber1 keeps the half on its front face's side."""
    timber1, timber2, joint = _cut(front=TimberLongFace.BACK)
    in1, _ = _solids(timber1, timber2, joint)
    assert in1(-D - inches(2), W / 2 - inches(1, 4), -H / 2 + inches(1, 4))
    assert not in1(-D - inches(2), -W / 2 + inches(1, 4), H / 2 - inches(1, 4))


def test_parameter_validation():
    timber1, timber2 = _timbers(TimberEnd.TOP)
    arrangement = SpliceJointTimberArrangement(timber1=timber1, timber2=timber2, timber1_end=TimberEnd.TOP, timber2_end=TimberEnd.BOTTOM)
    edge = TimberLongEdge.RIGHT_FRONT
    with pytest.raises(ValueError):
        cut_practice_diagonal_keyed_splice_joint_with_blind_stub_tenons(arrangement, edge, LAP, KEY, inches(2), D, inches(1))
    with pytest.raises(ValueError):
        cut_practice_diagonal_keyed_splice_joint_with_blind_stub_tenons(arrangement, edge, LAP, create_v2(LAP, inches(1, 2)), TENON_W, D, TENON_INSET)
    with pytest.raises(ValueError):
        cut_practice_diagonal_keyed_splice_joint_with_blind_stub_tenons(arrangement, edge, LAP, KEY, TENON_W, scalar(0), TENON_INSET)
