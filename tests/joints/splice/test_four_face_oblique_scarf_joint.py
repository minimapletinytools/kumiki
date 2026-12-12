"""
Tests for cut_practice_four_face_oblique_scarf_joint_on_coaxial_matched_timbers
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


@pytest.mark.parametrize("timber1_end", [TimberEnd.TOP, TimberEnd.BOTTOM])
def test_prongs_valleys_and_identical_cuts(timber1_end):
    """Each timber's prongs fill the other's deep valleys; the shallow valley is at mid-scarf."""
    timber1, timber2 = _timbers(timber1_end)
    joint = cut_practice_four_face_oblique_scarf_joint_on_coaxial_matched_timbers(
        _arrangement(timber1, timber2, timber1_end, front=TimberLongFace.FRONT, top=TimberLongFace.RIGHT), SCARF, SCARF / 2)
    in1, in2 = _solids(timber1, timber2, joint, timber1_end)
    # Front FRONT, top RIGHT: deep valleys at the (+x, +y) and (-x, -y) edges, prongs at the others.
    inset = inches(1, 8)
    prongs = [(W / 2 - inset, -H / 2 + inset), (-W / 2 + inset, H / 2 - inset)]
    valleys = [(W / 2 - inset, H / 2 - inset), (-W / 2 + inset, -H / 2 + inset)]
    for prong in prongs:
        assert in1(-inches(1), *prong) and not in2(-inches(1), *prong)
    for valley in valleys:
        assert not in1(-SCARF + inches(1), *valley) and in2(-SCARF + inches(1), *valley)
    # The shallow valley: the centerline crosses the seam at mid-scarf.
    centre = (scalar(0), scalar(0))
    assert in1(-SCARF / 2 - inches(1, 8), *centre) and not in2(-SCARF / 2 - inches(1, 8), *centre)
    assert not in1(-SCARF / 2 + inches(1, 8), *centre) and in2(-SCARF / 2 + inches(1, 8), *centre)
    # Past the scarf each timber is whole or gone.
    assert in1(-SCARF - inches(1, 2), *centre) and not in2(-SCARF - inches(1, 2), *centre)
    assert not in1(inches(1, 2), *prongs[0]) and in2(inches(1, 2), *prongs[0])
    # Turned end for end about the x axis through the scarf's middle, timber1 is timber2.
    for u in (-SCARF + inches(1), -SCARF * 3 / 4, -SCARF / 2 + inches(1, 8), -inches(2)):
        for x, y in ((inches(1), inches(2)), (-inches(3, 2), inches(1)), (inches(3, 2), -inches(5, 2)), (scalar(0), inches(1, 2))):
            assert in1(u, x, y) == in2(-SCARF - u, x, -y)


def test_front_and_top_faces_pick_the_valleys():
    """With them unset, the deep valleys are at the FRONT/LEFT edge and its opposite (top is FRONT.rotate_right())."""
    timber1, timber2 = _timbers()
    joint = cut_practice_four_face_oblique_scarf_joint_on_coaxial_matched_timbers(_arrangement(timber1, timber2), SCARF, SCARF / 2)
    in1, _ = _solids(timber1, timber2, joint, TimberEnd.TOP)
    inset = inches(1, 8)
    assert in1(-inches(1), W / 2 - inset, H / 2 - inset)
    assert not in1(-SCARF + inches(1), -W / 2 + inset, H / 2 - inset)


def test_joint_center_moves_the_joint_in():
    timber1, timber2 = _timbers()
    back = inches(2)
    joint = cut_practice_four_face_oblique_scarf_joint_on_coaxial_matched_timbers(_arrangement(timber1, timber2), SCARF, SCARF / 2 + back)
    in1, in2 = _solids(timber1, timber2, joint, TimberEnd.TOP)
    assert not in1(-back / 2, scalar(0), scalar(0)) and in2(-back / 2, scalar(0), scalar(0))
    assert in1(-SCARF - back - inches(1, 2), scalar(0), scalar(0))


def test_parameter_validation():
    timber1, timber2 = _timbers()
    cut = cut_practice_four_face_oblique_scarf_joint_on_coaxial_matched_timbers
    with pytest.raises(ValueError):
        cut(_arrangement(timber1, timber2), scalar(0), SCARF)
    with pytest.raises(ValueError):
        cut(_arrangement(timber1, timber2, front=TimberLongFace.FRONT, top=TimberLongFace.BACK), SCARF, SCARF / 2)
    off_axis1, off_axis2 = _timbers(timber2_shift=create_v3(0, inches(1), 0))
    with pytest.raises(ValueError, match="coaxial"):
        cut(_arrangement(off_axis1, off_axis2), SCARF, SCARF / 2)
    small = create_timber(length=inches(30), size=create_v2(W, H - inches(1)), bottom_position=create_v3(-inches(12), 0, 0),
                          length_direction=create_v3(1, 0, 0), width_direction=create_v3(0, 1, 0), ticket="small")
    with pytest.raises(ValueError, match="matched"):
        cut(_arrangement(timber1, small), SCARF, SCARF / 2)


def test_print_clearance_exports_whole_timbers():
    """Timber1's scarf faces take the clearance; both exports stay one watertight piece."""
    from kumiki.blueprint import _cut_timber_to_trimesh
    timber1, timber2 = _timbers()
    joint = cut_practice_four_face_oblique_scarf_joint_on_coaxial_matched_timbers(_arrangement(timber1, timber2), SCARF, SCARF / 2)
    volumes = {}
    for timber in (timber1, timber2):
        cut = CutTimber.from_joints(timber, [joint])
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            plain = _cut_timber_to_trimesh(cut, local=True)
            loose = _cut_timber_to_trimesh(cut, local=True, clearance=inches(1, 32))
        assert plain.is_watertight and len(plain.split(only_watertight=False)) == 1
        # TODO the offset triangles leave zero-volume shells where they meet at the centerline.
        assert loose.is_watertight and len([p for p in loose.split(only_watertight=False) if abs(p.volume) > 1e-12]) == 1
        volumes[timber.ticket.path] = (plain.volume, loose.volume)
    assert volumes["timber1"][1] < volumes["timber1"][0]
    assert volumes["timber2"][1] == pytest.approx(volumes["timber2"][0], rel=1e-9)


def test_joint_is_centered_on_timber1_end_by_default():
    """With no center given both timbers run half the scarf past timber1's end and short of it."""
    timber1, timber2 = _timbers()
    joint = cut_practice_four_face_oblique_scarf_joint_on_coaxial_matched_timbers(_arrangement(timber1, timber2), SCARF)
    in1, in2 = _solids(timber1, timber2, joint, TimberEnd.TOP)
    # The centerline crosses the seam at timber1's end.
    assert in1(-inches(1, 4), scalar(0), scalar(0)) and not in2(-inches(1, 4), scalar(0), scalar(0))
    assert not in1(inches(1, 4), scalar(0), scalar(0)) and in2(inches(1, 4), scalar(0), scalar(0))
    assert not in1(SCARF / 2 + inches(1, 4), scalar(0), scalar(0)) and not in2(-SCARF / 2 - inches(1, 4), scalar(0), scalar(0))
