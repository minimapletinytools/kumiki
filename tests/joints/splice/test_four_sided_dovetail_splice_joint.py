"""
Tests for cut_practice_four_sided_dovetail_splice_joint_on_coaxial_matched_timbers
"""

import math

import pytest
from kumiki import *
from kumiki.construction import KumikiArrangementError

CUT = cut_practice_four_sided_dovetail_splice_joint_on_coaxial_matched_timbers
W, H = inches(4), inches(6)
LENGTH, SMALL, ANGLE = inches(4), inches(1), atan(scalar(1, 8))
# The wide end: 1" + 2 * 4" / 8.
LARGE = inches(2)
INSET = inches(1, 8)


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
def test_a_dovetail_shows_on_every_face(timber1_end):
    """Front FRONT (+y), top RIGHT (+x): one bar joins those faces' middles, the other the BACK and LEFT faces' middles."""
    timber1, timber2 = _timbers(timber1_end)
    joint = CUT(_arrangement(timber1, timber2, timber1_end), SMALL, ANGLE, LENGTH, LENGTH)
    assert set(joint.cuttings) == {"timber1", "timber2"} and not joint.jointAccessories
    in1, in2 = _solids(timber1, timber2, joint, timber1_end)
    shoulder_u, tip_u = -LENGTH + INSET, -INSET
    step = scalar(1, 20)
    # A little way along its bar from each face's middle, the direction along the face, and the widths' scale there.
    faces = {
        "front": ((W / 2 * step, H / 2 * (1 - step)), (1, 0), scalar(1)),
        "back": ((-W / 2 * step, -H / 2 * (1 - step)), (1, 0), scalar(1)),
        "right": ((W / 2 * (1 - step), H / 2 * step), (0, 1), H / W),
        "left": ((-W / 2 * (1 - step), -H / 2 * step), (0, 1), H / W),
    }
    for (x, y), (ax, ay), scale in faces.values():
        def along(offset):
            return (x + ax * offset * scale, y + ay * offset * scale)
        for side in (1, -1):
            # Narrow at the shoulder: timber1 within small_width of the middle, timber2 beside it.
            assert in1(shoulder_u, *along(side * (SMALL / 2 - INSET))) and not in2(shoulder_u, *along(side * (SMALL / 2 - INSET)))
            assert not in1(shoulder_u, *along(side * (SMALL / 2 + 2 * INSET))) and in2(shoulder_u, *along(side * (SMALL / 2 + 2 * INSET)))
            # Wide at the tip, and no wider than the large width.
            assert in1(tip_u, *along(side * (LARGE / 2 - 2 * INSET))) and not in2(tip_u, *along(side * (LARGE / 2 - 2 * INSET)))
            assert not in1(tip_u, *along(side * (LARGE / 2 + INSET))) and in2(tip_u, *along(side * (LARGE / 2 + INSET)))
    # Between the bars and outside them, timber2 has everything past the shoulder.
    for point in ((scalar(0), scalar(0)), (W / 2 - INSET, H / 2 - INSET), (-W / 2 + INSET, -H / 2 + INSET)):
        assert not in1(shoulder_u, *point) and in2(shoulder_u, *point)
    # Behind the shoulder timber1 is whole; past the tips timber2 is.
    assert in1(-LENGTH - INSET, W / 2 - INSET, H / 2 - INSET) and not in2(-LENGTH - INSET, scalar(0), scalar(0))
    assert not in1(INSET, scalar(0), H / 2 - INSET) and in2(INSET, scalar(0), H / 2 - INSET)


def test_the_timbers_slide_apart_along_the_diagonal():
    timber1, timber2 = _timbers()
    joint = CUT(_arrangement(timber1, timber2), SMALL, ANGLE, LENGTH, LENGTH)
    freedoms = joint.cuttings["timber2"].assembly_freedom.translations
    assert len(freedoms) == 2
    for freedom in freedoms:
        assert safe_zero_test(safe_dot_product(freedom.direction, timber1.get_length_direction_global()))
    assert joint.ticket.joint_type == "four_sided_dovetail_splice"


def test_the_angle_sets_the_wide_end():
    timber1, timber2 = _timbers()
    steeper = atan(scalar(1, 4))
    in1, _ = _solids(timber1, timber2, CUT(_arrangement(timber1, timber2), SMALL, steeper, LENGTH, LENGTH), TimberEnd.TOP)
    gentle, _ = _solids(timber1, timber2, CUT(_arrangement(timber1, timber2), SMALL, ANGLE, LENGTH, LENGTH), TimberEnd.TOP)
    # On the front face at the tip, 1.25" from the middle: inside a 3" wide end, outside a 2" one.
    point = (-INSET, inches(5, 4), H / 2 - INSET)
    assert in1(*point) and not gentle(*point)


def test_shoulder_position_moves_the_joint_in():
    timber1, timber2 = _timbers()
    back = inches(2)
    in1, in2 = _solids(timber1, timber2, CUT(_arrangement(timber1, timber2), SMALL, ANGLE, LENGTH, LENGTH + back), TimberEnd.TOP)
    assert not in1(-back / 2, scalar(0), H / 2 - INSET) and in2(-back / 2, scalar(0), H / 2 - INSET)
    assert in1(-back - INSET, scalar(0), H / 2 - INSET)
    assert in1(-LENGTH - back - INSET, scalar(0), scalar(0)) and not in1(-LENGTH - back + INSET, scalar(0), scalar(0))


@pytest.mark.parametrize("args, message", [
    ((inches(0), ANGLE, LENGTH, LENGTH), "dovetail_small_width must be positive"),
    ((SMALL, degrees(0), LENGTH, LENGTH), "dovetail_angle"),
    ((SMALL, degrees(45), LENGTH, LENGTH), "wide end"),
    ((SMALL, ANGLE, LENGTH, inches(3)), "at least dovetail_length"),
])
def test_bad_sizes_are_refused(args, message):
    timber1, timber2 = _timbers()
    with pytest.raises(KumikiArrangementError, match=message):
        CUT(_arrangement(timber1, timber2), *args)


def test_the_basic_joint_scales_with_the_front_face():
    timber1, timber2 = _timbers()
    joint = cut_basic_practice_four_sided_dovetail_splice_joint_on_coaxial_matched_timbers(_arrangement(timber1, timber2))
    in1, in2 = _solids(timber1, timber2, joint, TimberEnd.TOP)
    # The front face is 4" wide: dovetails 4" long, 1" at the shoulder and 7/3" at the tip.
    assert in1(-inches(4) + INSET, scalar(0), H / 2 - INSET) and in1(-inches(4) - INSET, W / 2 - INSET, H / 2 - INSET)
    assert in1(-INSET, inches(1), H / 2 - INSET) and not in1(-INSET, inches(5, 4), H / 2 - INSET)
    assert math.isclose(float(inches(1) + 2 * inches(4) / 6), float(inches(7, 3)))
