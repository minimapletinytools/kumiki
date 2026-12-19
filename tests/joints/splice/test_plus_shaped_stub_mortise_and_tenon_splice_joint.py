"""
Tests for cut_plus_shaped_stub_mortise_and_tenon_splice_joint_on_coaxial_matched_timbers
"""

import pytest
from kumiki import *
from kumiki.construction import KumikiArrangementError

CUT = cut_plus_shaped_stub_mortise_and_tenon_splice_joint_on_coaxial_matched_timbers
W, H = inches(4), inches(6)
DEPTH = inches(2)


def _timbers(timber1_end=TimberEnd.TOP):
    """Return two 4x6 timbers along +X overlapping by 16", timber1's joined end at x = 4"."""
    length = inches(30)
    if timber1_end == TimberEnd.TOP:
        timber1 = create_timber(length=length, size=create_v2(W, H), bottom_position=create_v3(-length + inches(4), 0, 0),
                                length_direction=create_v3(1, 0, 0), width_direction=create_v3(0, 1, 0), ticket="timber1")
    else:
        timber1 = create_timber(length=length, size=create_v2(W, H), bottom_position=create_v3(inches(4), 0, 0),
                                length_direction=create_v3(-1, 0, 0), width_direction=create_v3(0, -1, 0), ticket="timber1")
    timber2 = create_timber(length=length, size=create_v2(W, H), bottom_position=create_v3(-inches(12), 0, 0),
                            length_direction=create_v3(1, 0, 0), width_direction=create_v3(0, 1, 0), ticket="timber2")
    return timber1, timber2


def _arrangement(timber1, timber2, timber1_end=TimberEnd.TOP, front=TimberLongFace.FRONT, top=TimberLongFace.RIGHT):
    return SpliceJointTimberArrangement(timber1=timber1, timber2=timber2, timber1_end=timber1_end,
                                        timber2_end=TimberEnd.BOTTOM, front_face_on_timber1=front, top_face_on_timber1=top)


def _solids(timber1, timber2, joint, timber1_end):
    """Return (in_timber1, in_timber2) taking (u, x, y) in inches: u toward timber1's end from it, (x, y) timber1-local."""
    csgs = {t.ticket.path: CutTimber.from_joints(t, [joint]).render_timber_with_cuts_csg_local() for t in (timber1, timber2)}
    end_dir = timber1.get_face_direction_global(timber1_end)
    end = timber1.get_bottom_position_global() + (timber1.get_length_direction_global() * timber1.length if timber1_end == TimberEnd.TOP else create_v3(0, 0, 0))

    def tester(timber):
        def inside(u, x, y):
            point = (end + end_dir * inches(1) * u + timber1.get_width_direction_global() * inches(1) * x
                     + timber1.get_height_direction_global() * inches(1) * y)
            return csgs[timber.ticket.path].contains_point(timber.transform.global_to_local(point))
        return inside

    return tester(timber1), tester(timber2)


def _half(n):
    return scalar(n) / scalar(2)


@pytest.mark.parametrize("timber1_end", [TimberEnd.TOP, TimberEnd.BOTTOM])
def test_plus_tenon_and_the_corner_blocks_around_it(timber1_end):
    """Front FRONT (+y), top RIGHT (+x). The front side stub is x from -1 to 0, the top side stub y from 0 to 2."""
    timber1, timber2 = _timbers(timber1_end)
    joint = CUT(_arrangement(timber1, timber2, timber1_end), DEPTH, front_side_stub_width=inches(1),
                top_side_stub_width=inches(2), plus_front_offset=inches(1), plus_top_offset=-inches(1, 2))
    assert set(joint.cuttings) == {"timber1", "timber2"} and not joint.jointAccessories
    in1, in2 = _solids(timber1, timber2, joint, timber1_end)

    in_the_plus = [(-_half(1), -_half(5)), (-_half(1), _half(5)), (_half(3), 1), (-_half(3), 1), (-_half(1), 1)]
    in_the_blocks = [(1, -1), (_half(3), _half(5)), (-_half(3), -1), (-_half(3), _half(5))]
    # Along the tenon, from just past the shoulder to just short of the tip.
    for u in (-_half(7) / 2, -1, -scalar(1) / 4):
        for x, y in in_the_plus:
            assert in1(u, x, y) and not in2(u, x, y)
        for x, y in in_the_blocks:
            assert in2(u, x, y) and not in1(u, x, y)
    # Behind the shoulder all is timber1; past the tip all is timber2.
    for x, y in in_the_plus + in_the_blocks:
        assert in1(-_half(5), x, y) and not in2(-_half(5), x, y)
        assert in2(_half(1), x, y) and not in1(_half(1), x, y)


def test_defaults_center_a_plus_of_one_width_with_its_tip_at_the_end():
    timber1, timber2 = _timbers()
    joint = CUT(_arrangement(timber1, timber2), DEPTH, front_side_stub_width=inches(1))
    in1, _in2 = _solids(timber1, timber2, joint, TimberEnd.TOP)
    for x, y in ((0, _half(5)), (_half(3), 0), (_half(1) / 2, -_half(5)), (-_half(3), -_half(1) / 2)):
        assert in1(-1, x, y)
    for x, y in ((1, 1), (-1, -1), (1, -2), (-_half(3), 2)):
        assert not in1(-1, x, y)


def test_shoulder_set_back_from_the_end():
    timber1, timber2 = _timbers()
    joint = CUT(_arrangement(timber1, timber2), DEPTH, front_side_stub_width=inches(1),
                timber1_shoulder_position_from_timber1_end=inches(5))
    in1, in2 = _solids(timber1, timber2, joint, TimberEnd.TOP)
    assert in1(-4, 0, 0) and not in2(-4, 0, 0)
    assert in2(-4, 1, 1) and not in1(-4, 1, 1)
    assert in2(-_half(5), 0, 0) and not in1(-_half(5), 0, 0)
    assert in1(-_half(11), 1, 1)


def test_timbers_pull_apart_along_their_length():
    timber1, timber2 = _timbers()
    joint = CUT(_arrangement(timber1, timber2), DEPTH, front_side_stub_width=inches(1))
    freedom1, freedom2 = (joint.cuttings[name].assembly_freedom for name in ("timber1", "timber2"))
    assert freedom1 is not None and freedom2 is not None
    slide = freedom1.translations[0]
    assert slide.direction.equals(create_v3(-1, 0, 0))
    assert safe_equality_test(slide.freed_after, DEPTH)
    assert freedom2.translations[0].direction.equals(create_v3(1, 0, 0))


def test_invalid_arguments_raise():
    timber1, timber2 = _timbers()
    arrangement = _arrangement(timber1, timber2)
    with pytest.raises(KumikiArrangementError, match="front face"):
        CUT(arrangement, DEPTH, front_side_stub_width=inches(4))
    with pytest.raises(KumikiArrangementError, match="top face"):
        CUT(arrangement, DEPTH, front_side_stub_width=inches(1), plus_front_offset=inches(3))
    with pytest.raises(KumikiArrangementError, match="at least depth"):
        CUT(arrangement, DEPTH, front_side_stub_width=inches(1), timber1_shoulder_position_from_timber1_end=inches(1))
    with pytest.raises(KumikiArrangementError, match="adjacent"):
        CUT(_arrangement(timber1, timber2, top=TimberLongFace.BACK), DEPTH, front_side_stub_width=inches(1))
