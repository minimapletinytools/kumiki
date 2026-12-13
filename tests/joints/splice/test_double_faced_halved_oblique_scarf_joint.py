"""
Tests for cut_practice_double_faced_halved_rebated_and_oblique_scarf_joint_on_coaxial_matched_timbers
"""

import warnings

import pytest
from kumiki import *

W, H = inches(4), inches(6)
SCARF = inches(8)


def _timbers(timber1_end=TimberEnd.TOP, timber2_shift=None):
    """Return two 4x6 timbers along +X overlapping by 16", timber1's joined end at x = 4"."""
    length = inches(30)
    if timber1_end == TimberEnd.TOP:
        timber1 = create_timber(length=length, size=create_v2(W, H), bottom_position=create_v3(-length + inches(4), 0, 0),
                                length_direction=create_v3(1, 0, 0), width_direction=create_v3(0, 1, 0), ticket="timber1")
    else:
        timber1 = create_timber(length=length, size=create_v2(W, H), bottom_position=create_v3(inches(4), 0, 0),
                                length_direction=create_v3(-1, 0, 0), width_direction=create_v3(0, -1, 0), ticket="timber1")
    timber2 = create_timber(length=length, size=create_v2(W, H),
                            bottom_position=create_v3(-inches(12), 0, 0) + (timber2_shift if timber2_shift is not None else create_v3(0, 0, 0)),
                            length_direction=create_v3(1, 0, 0), width_direction=create_v3(0, 1, 0), ticket="timber2")
    return timber1, timber2


def _arrangement(timber1, timber2, timber1_end=TimberEnd.TOP, front=None, top=None):
    return SpliceJointTimberArrangement(timber1=timber1, timber2=timber2, timber1_end=timber1_end,
                                        timber2_end=TimberEnd.BOTTOM, front_face_on_timber1=front, top_face_on_timber1=top)


def _solids(timber1, timber2, joint, timber1_end):
    """Return (in_timber1, in_timber2) taking (u, x, y): u toward timber1's end from it, (x, y) timber1-local."""
    csgs = {t.ticket.path: CutTimber.from_joints(t, [joint]).render_timber_with_cuts_csg_local() for t in (timber1, timber2)}
    end_dir = timber1.get_face_direction_global(timber1_end)
    end = timber1.get_bottom_position_global() + (timber1.get_length_direction_global() * timber1.length if timber1_end == TimberEnd.TOP else create_v3(0, 0, 0))

    def tester(timber):
        def inside(u, x, y):
            point = end + end_dir * u + timber1.get_width_direction_global() * x + timber1.get_height_direction_global() * y
            return csgs[timber.ticket.path].contains_point(timber.transform.global_to_local(point))
        return inside

    return tester(timber1), tester(timber2)


CUT = cut_practice_double_faced_halved_rebated_and_oblique_scarf_joint_on_coaxial_matched_timbers
INSET = inches(1, 8)


@pytest.mark.parametrize("timber1_end", [TimberEnd.TOP, TimberEnd.BOTTOM])
def test_the_halves_cross_and_both_timbers_take_the_same_cut(timber1_end):
    """Front FRONT (+y), top RIGHT (+x): the front half's tip is at the +x edge, the back half's at -x."""
    timber1, timber2 = _timbers(timber1_end)
    joint = CUT(_arrangement(timber1, timber2, timber1_end, front=TimberLongFace.FRONT, top=TimberLongFace.RIGHT), SCARF, SCARF / 2)
    assert set(joint.cuttings) == {"timber1", "timber2"} and not joint.jointAccessories
    in1, in2 = _solids(timber1, timber2, joint, timber1_end)
    front, back = H / 4, -H / 4
    toward_top, away_from_top = W / 2 - INSET, -W / 2 + INSET
    # Near timber1's end, each half has timber1 only at its tip's edge.
    assert in1(-inches(1), toward_top, front) and not in2(-inches(1), toward_top, front)
    assert not in1(-inches(1), away_from_top, front) and in2(-inches(1), away_from_top, front)
    assert in1(-inches(1), away_from_top, back) and not in2(-inches(1), away_from_top, back)
    assert not in1(-inches(1), toward_top, back) and in2(-inches(1), toward_top, back)
    # Near the valleys, each half has timber2 only at its valley's edge.
    assert not in1(-SCARF + inches(1), away_from_top, front) and in2(-SCARF + inches(1), away_from_top, front)
    assert in1(-SCARF + inches(1), toward_top, front) and not in2(-SCARF + inches(1), toward_top, front)
    assert not in1(-SCARF + inches(1), toward_top, back) and in2(-SCARF + inches(1), toward_top, back)
    # The two seams cross on the centerline at mid-scarf, in both halves.
    for half in (front, back):
        assert in1(-SCARF / 2 - INSET, scalar(0), half) and not in2(-SCARF / 2 - INSET, scalar(0), half)
        assert not in1(-SCARF / 2 + INSET, scalar(0), half) and in2(-SCARF / 2 + INSET, scalar(0), half)
    # The halving plane: either side of it at one edge, the timbers swap.
    assert in1(-SCARF / 2, toward_top, INSET) and in2(-SCARF / 2, toward_top, -INSET)
    # Past the scarf each timber is whole or gone.
    assert in1(-SCARF - inches(1, 2), toward_top, back) and not in2(-SCARF - inches(1, 2), toward_top, back)
    assert not in1(inches(1, 2), toward_top, front) and in2(inches(1, 2), toward_top, front)
    # Everywhere in the scarf exactly one timber has the point, and turned end for end about the
    # axis through the scarf's middle along the top face's normal, timber1 is timber2.
    for u in (-SCARF + inches(5, 4), -SCARF * 3 / 4 + INSET, -SCARF / 2 + INSET, -inches(9, 4)):
        for x, y in ((inches(1), inches(2)), (-inches(3, 2), inches(1)), (inches(3, 2), -inches(5, 2)), (scalar(0), inches(1, 2))):
            assert in1(u, x, y) != in2(u, x, y)
            assert in1(u, x, y) == in2(-SCARF - u, x, -y)


def test_front_and_top_faces_pick_the_halving_plane_and_the_tips():
    """With them unset, front is FRONT and top is FRONT.rotate_right(); set, they turn the cut with them."""
    timber1, timber2 = _timbers()
    in1, _ = _solids(timber1, timber2, CUT(_arrangement(timber1, timber2), SCARF, SCARF / 2), TimberEnd.TOP)
    default_top = TimberLongFace.FRONT.rotate_right()
    turned = _solids(timber1, timber2, CUT(_arrangement(timber1, timber2, front=TimberLongFace.FRONT, top=default_top),
                                           SCARF, SCARF / 2), TimberEnd.TOP)[0]
    for point in ((-inches(1), W / 2 - INSET, H / 4), (-inches(1), -W / 2 + INSET, H / 4), (-inches(1), W / 2 - INSET, -H / 4)):
        assert in1(*point) == turned(*point)
    # Front RIGHT (+x), top BACK (-y): the front half is +x, and its tip is at the -y edge.
    in1, _ = _solids(timber1, timber2, CUT(_arrangement(timber1, timber2, front=TimberLongFace.RIGHT, top=TimberLongFace.BACK),
                                           SCARF, SCARF / 2), TimberEnd.TOP)
    assert in1(-inches(1), W / 4, -H / 2 + INSET) and not in1(-inches(1), W / 4, H / 2 - INSET)
    assert in1(-inches(1), -W / 4, H / 2 - INSET) and not in1(-inches(1), -W / 4, -H / 2 + INSET)


def test_joint_center_moves_the_joint_in():
    timber1, timber2 = _timbers()
    back = inches(2)
    in1, in2 = _solids(timber1, timber2, CUT(_arrangement(timber1, timber2), SCARF, SCARF / 2 + back), TimberEnd.TOP)
    assert not in1(-back / 2, scalar(0), H / 4) and in2(-back / 2, scalar(0), H / 4)
    assert in1(-SCARF - back - inches(1, 2), scalar(0), H / 4)


def test_parameter_validation():
    timber1, timber2 = _timbers()
    with pytest.raises(ValueError):
        CUT(_arrangement(timber1, timber2), scalar(0), SCARF)
    with pytest.raises(ValueError):
        CUT(_arrangement(timber1, timber2, front=TimberLongFace.FRONT, top=TimberLongFace.BACK), SCARF, SCARF / 2)
    off_axis1, off_axis2 = _timbers(timber2_shift=create_v3(0, inches(1), 0))
    with pytest.raises(ValueError, match="coaxial"):
        CUT(_arrangement(off_axis1, off_axis2), SCARF, SCARF / 2)
    small = create_timber(length=inches(30), size=create_v2(W, H - inches(1)), bottom_position=create_v3(-inches(12), 0, 0),
                          length_direction=create_v3(1, 0, 0), width_direction=create_v3(0, 1, 0), ticket="small")
    with pytest.raises(ValueError, match="matched"):
        CUT(_arrangement(timber1, small), SCARF, SCARF / 2)


def test_print_clearance_exports_whole_timbers():
    """Timber1's scarf and halving faces take the clearance; both exports stay one watertight piece."""
    from kumiki.blueprint import _cut_timber_to_trimesh
    timber1, timber2 = _timbers()
    joint = CUT(_arrangement(timber1, timber2), SCARF, SCARF / 2)
    volumes = {}
    for timber in (timber1, timber2):
        cut = CutTimber.from_joints(timber, [joint])
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            plain = _cut_timber_to_trimesh(cut, local=True)
            loose = _cut_timber_to_trimesh(cut, local=True, clearance=inches(1, 32))
        assert plain.is_watertight and len(plain.split(only_watertight=False)) == 1
        assert loose.is_watertight and len(loose.split(only_watertight=False)) == 1
        volumes[timber.ticket.path] = (plain.volume, loose.volume)
    assert volumes["timber1"][1] < volumes["timber1"][0]
    assert volumes["timber2"][1] == pytest.approx(volumes["timber2"][0], rel=1e-9)


def test_joint_is_centered_on_timber1_end_by_default():
    """With no center given each timber reaches half the scarf past timber1's end or short of it."""
    timber1, timber2 = _timbers()
    in1, in2 = _solids(timber1, timber2, CUT(_arrangement(timber1, timber2), SCARF), TimberEnd.TOP)
    for y in (H / 4, -H / 4):
        assert in1(-SCARF / 2 - inches(1, 4), scalar(0), y) and not in2(-SCARF / 2 - inches(1, 4), scalar(0), y)
        assert not in1(SCARF / 2 + inches(1, 4), scalar(0), y) and in2(SCARF / 2 + inches(1, 4), scalar(0), y)
        # Halfway across the face each half's seam is at the joint's center.
        assert in1(-inches(1, 4), scalar(0), y) and in2(inches(1, 4), scalar(0), y)
