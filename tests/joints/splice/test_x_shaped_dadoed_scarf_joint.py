"""
Tests for cut_practice_x_shaped_dadoed_scarf_joint_on_coaxial_matched_timbers
"""

import warnings

import pytest
from kumiki import *

W, H = inches(4), inches(6)
LENGTH = inches(8)
DADO_WIDTH = inches(1, 2)
DADO_DEPTH = inches(1, 2)

# (x, y) timber1-local, on a 45 degree X: inside a front or side tongue clear of its ridges, and
# in the strip beside the X face where the ridge of a front or side tongue is.
FRONT_CORE = (scalar(0), inches(2))
SIDE_CORE = (inches(3, 2), scalar(0))
FRONT_RIDGE = (inches(1), inches(13, 10))
SIDE_RIDGE = (inches(13, 10), inches(1))


def _timbers(timber1_end=TimberEnd.TOP, size=None, timber2_shift=None, diameter=None):
    """Return two timbers along +X overlapping by 16", timber1's joined end at x = 4"."""
    length = inches(30)
    size = create_v2(W, H) if size is None else size
    if timber1_end == TimberEnd.TOP:
        timber1 = create_timber(length=length, size=size, bottom_position=create_v3(-length + inches(4), 0, 0),
                                length_direction=create_v3(1, 0, 0), width_direction=create_v3(0, 1, 0), ticket="timber1")
    else:
        timber1 = create_timber(length=length, size=size, bottom_position=create_v3(inches(4), 0, 0),
                                length_direction=create_v3(-1, 0, 0), width_direction=create_v3(0, -1, 0), ticket="timber1")
    timber2 = create_timber(length=length, size=size,
                            bottom_position=create_v3(-inches(12), 0, 0) + (timber2_shift if timber2_shift is not None else create_v3(0, 0, 0)),
                            length_direction=create_v3(1, 0, 0), width_direction=create_v3(0, 1, 0), ticket="timber2")
    if diameter is not None:
        return RoundTimber.from_perfect_timber_within(timber1, diameter), RoundTimber.from_perfect_timber_within(timber2, diameter)
    return timber1, timber2


def _arrangement(timber1, timber2, timber1_end=TimberEnd.TOP, front=None):
    return SpliceJointTimberArrangement(timber1=timber1, timber2=timber2, timber1_end=timber1_end,
                                        timber2_end=TimberEnd.BOTTOM, front_face_on_timber1=front)


def _cut(timber1, timber2, timber1_end=TimberEnd.TOP, front=None, **overrides):
    parameters = dict(length=LENGTH, dado_width=DADO_WIDTH, dado_depth=DADO_DEPTH)
    parameters.update(overrides)
    return cut_practice_x_shaped_dadoed_scarf_joint_on_coaxial_matched_timbers(
        _arrangement(timber1, timber2, timber1_end, front), **parameters)


def _solids(timber1, timber2, joint, timber1_end=TimberEnd.TOP):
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
def test_tongues_ridges_and_dadoes(timber1_end):
    """Timber1 keeps the front and back quadrants and timber2 the sides; each tongue's ridge sits in the other's shoulder."""
    timber1, timber2 = _timbers(timber1_end)
    joint = _cut(timber1, timber2, timber1_end)
    in1, in2 = _solids(timber1, timber2, joint, timber1_end)
    assert len(joint.cuttings) == 2 and not joint.jointAccessories
    # The shoulders are half the length either side of timber1's end.
    shoulder1, shoulder2 = -LENGTH / 2, LENGTH / 2
    step = inches(1, 4)

    for sign in (1, -1):
        front_core = (FRONT_CORE[0], sign * FRONT_CORE[1])
        side_core = (sign * SIDE_CORE[0], SIDE_CORE[1])
        front_ridge = (sign * FRONT_RIDGE[0], sign * FRONT_RIDGE[1])
        side_ridge = (sign * SIDE_RIDGE[0], -sign * SIDE_RIDGE[1])
        # Between the shoulders each quadrant is one timber's tongue.
        for u in (shoulder1 + step, scalar(0), shoulder2 - step):
            for point in (front_core, front_ridge):
                assert in1(u, *point) and not in2(u, *point)
            for point in (side_core, side_ridge):
                assert in2(u, *point) and not in1(u, *point)
        # Timber1's shoulder: timber2's tongue stops at it, and its ridge runs on into the dado.
        assert in1(shoulder1 - step, *side_core) and not in2(shoulder1 - step, *side_core)
        assert in2(shoulder1 - step, *side_ridge) and not in1(shoulder1 - step, *side_ridge)
        assert in1(shoulder1 - DADO_DEPTH - step, *side_ridge) and not in2(shoulder1 - DADO_DEPTH - step, *side_ridge)
        # Timber2's shoulder, the same way round.
        assert in2(shoulder2 + step, *front_core) and not in1(shoulder2 + step, *front_core)
        assert in1(shoulder2 + step, *front_ridge) and not in2(shoulder2 + step, *front_ridge)
        assert in2(shoulder2 + DADO_DEPTH + step, *front_ridge) and not in1(shoulder2 + DADO_DEPTH + step, *front_ridge)

    # Timber1 is timber2 turned end for end and a quarter turn, inside the square both share.
    for u in (shoulder1 - inches(3, 8), shoulder1 + step, inches(1), shoulder2 + inches(3, 8)):
        for x, y in (FRONT_CORE, SIDE_CORE, FRONT_RIDGE, SIDE_RIDGE, (-inches(3, 2), inches(1, 4)), (inches(1, 2), -inches(7, 4))):
            assert in1(u, x, y) != in2(u, x, y)
            assert in1(u, x, y) == in2(-u, -y, x)

    end_cut = joint.cuttings["timber1"].maybe_top_end_cut_distance_from_bottom if timber1_end == TimberEnd.TOP \
        else joint.cuttings["timber1"].maybe_bottom_end_cut_distance_from_bottom
    assert end_cut == pytest.approx(timber1.length + shoulder2 + DADO_DEPTH if timber1_end == TimberEnd.TOP else -shoulder2 - DADO_DEPTH)


def test_front_face_picks_timber1_tongues():
    timber1, timber2 = _timbers()
    joint = _cut(timber1, timber2, front=TimberLongFace.RIGHT)
    in1, in2 = _solids(timber1, timber2, joint)
    assert in1(scalar(0), *SIDE_CORE) and not in2(scalar(0), *SIDE_CORE)
    assert in2(scalar(0), *FRONT_CORE) and not in1(scalar(0), *FRONT_CORE)


def test_cut_x_to_timber_edges():
    """On a 4x6 the X runs to the long edges instead of at 45 degrees; on a square timber it is the same cut."""
    timber1, timber2 = _timbers()
    # Between the 45 degree line and the diagonal to the (RIGHT, FRONT) edge.
    between = (inches(3, 2), inches(2))
    in1, in2 = _solids(timber1, timber2, _cut(timber1, timber2))
    assert in1(scalar(0), *between) and not in2(scalar(0), *between)
    in1, in2 = _solids(timber1, timber2, _cut(timber1, timber2, cut_x_to_timber_edges=True))
    assert in2(scalar(0), *between) and not in1(scalar(0), *between)

    square1, square2 = _timbers(size=create_v2(W, W))
    plain = _solids(square1, square2, _cut(square1, square2))
    to_edges = _solids(square1, square2, _cut(square1, square2, cut_x_to_timber_edges=True))
    for u in (-LENGTH / 2 - inches(1, 4), scalar(0), LENGTH / 2 + inches(1, 4)):
        for point in (FRONT_CORE[0], inches(3, 2)), SIDE_CORE, FRONT_RIDGE, SIDE_RIDGE:
            assert plain[0](u, *point) == to_edges[0](u, *point)
            assert plain[1](u, *point) == to_edges[1](u, *point)


def test_cuts_run_out_to_a_round_timber():
    """On an 8" round with a 4x4 perfect timber within, the tongues and dadoes reach the bark."""
    timber1, timber2 = _timbers(size=create_v2(W, W), diameter=inches(8))
    joint = _cut(timber1, timber2)
    in1, in2 = _solids(timber1, timber2, joint)
    front, side = (scalar(0), inches(7, 2)), (inches(7, 2), scalar(0))
    assert in1(scalar(0), *front) and not in2(scalar(0), *front)
    assert in2(scalar(0), *side) and not in1(scalar(0), *side)
    # Timber2's ridge in timber1's dado, outside the perfect timber within.
    ridge = (inches(14, 5), inches(5, 2))
    in_dado = -LENGTH / 2 - inches(1, 4)
    assert in2(in_dado, *ridge) and not in1(in_dado, *ridge)
    assert in1(in_dado, *side) and not in2(in_dado, *side)


def test_joint_center_moves_the_joint_in():
    timber1, timber2 = _timbers()
    back = inches(2)
    joint = _cut(timber1, timber2, joint_center_relative_to_timber1_end=back)
    in1, in2 = _solids(timber1, timber2, joint)
    step = inches(1, 4)
    assert in2(-back - LENGTH / 2 + step, *SIDE_CORE) and in1(-back - LENGTH / 2 - step, *SIDE_CORE)
    assert in1(-back + LENGTH / 2 - step, *FRONT_CORE) and in2(-back + LENGTH / 2 + step, *FRONT_CORE)


def test_parameter_validation():
    timber1, timber2 = _timbers()
    with pytest.raises(ValueError, match="length"):
        _cut(timber1, timber2, length=scalar(0))
    with pytest.raises(ValueError, match="dado_depth"):
        _cut(timber1, timber2, dado_depth=scalar(0))
    with pytest.raises(ValueError, match="dado_width"):
        _cut(timber1, timber2, dado_width=inches(3, 2))
    off_axis1, off_axis2 = _timbers(timber2_shift=create_v3(0, inches(1), 0))
    with pytest.raises(ValueError, match="coaxial"):
        _cut(off_axis1, off_axis2)


def test_print_clearance_exports_whole_timbers():
    """The dadoes, and timber1's X faces, shoulders and tongue tips, take the clearance; both exports stay one watertight piece."""
    from kumiki.blueprint import _cut_timber_to_trimesh
    timber1, timber2 = _timbers()
    joint = _cut(timber1, timber2)
    for timber in (timber1, timber2):
        cut = CutTimber.from_joints(timber, [joint])
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            plain = _cut_timber_to_trimesh(cut, local=True)
            loose = _cut_timber_to_trimesh(cut, local=True, clearance=inches(1, 32))
        assert plain.is_watertight and len(plain.split(only_watertight=False)) == 1
        assert loose.is_watertight and len(loose.split(only_watertight=False)) == 1
        assert loose.volume < plain.volume
