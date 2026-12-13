"""
Tests for cut_practice_diagonal_gooseneck_with_dadoes_splice_joint_on_coaxial_matched_timbers
"""

import warnings

import pytest
from kumiki import *

W, H = inches(4), inches(6)
LENGTH, SMALL, LARGE, HEAD = inches(8), inches(1), inches(2), inches(3)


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


CUT = cut_practice_diagonal_gooseneck_with_dadoes_splice_joint_on_coaxial_matched_timbers
INSET = inches(1, 8)
DIAGONAL = sqrt(W * W + H * H)
# Half the 4x6 section's extent square to the slide.
HALF_SPAN = W * H / DIAGONAL
# How far along the slide from the middle the +across long edge sits; the other is as far the other way.
EDGE_ALONG = (W * W - H * H) / (2 * DIAGONAL)


def _cut(arrangement, shoulder=LENGTH, **dado):
    return CUT(arrangement, LENGTH, shoulder, SMALL, LARGE, HEAD, **dado)


def _at(across, along, top_sign=1):
    """Return timber1-local (x, y) `across` square to the slide and `along` it, for front FRONT (+y) and top RIGHT (+x) or LEFT."""
    return (top_sign * (across * H + along * W) / DIAGONAL, (-across * W + along * H) / DIAGONAL)


@pytest.mark.parametrize("timber1_end", [TimberEnd.TOP, TimberEnd.BOTTOM])
def test_one_gooseneck_runs_from_edge_to_edge(timber1_end):
    """Front FRONT, top RIGHT: the gooseneck runs from the FRONT/RIGHT long edge to the BACK/LEFT one, its widths square to that run."""
    timber1, timber2 = _timbers(timber1_end)
    joint = _cut(_arrangement(timber1, timber2, timber1_end, front=TimberLongFace.FRONT, top=TimberLongFace.RIGHT))
    assert set(joint.cuttings) == {"timber1", "timber2"} and not joint.jointAccessories
    in1, in2 = _solids(timber1, timber2, joint, timber1_end)
    neck_u, head_u = -LENGTH + inches(1), -HEAD + INSET
    # At the middle, and part of the way to either edge.
    for along in (scalar(0), DIAGONAL * scalar(1, 5), -DIAGONAL * scalar(1, 5)):
        for side in (1, -1):
            assert in1(neck_u, *_at(side * (SMALL / 2 - INSET), along)) and not in2(neck_u, *_at(side * (SMALL / 2 - INSET), along))
            assert not in1(neck_u, *_at(side * (SMALL / 2 + INSET), along)) and in2(neck_u, *_at(side * (SMALL / 2 + INSET), along))
            # Head: wider than the neck where they meet, and no wider than large_width.
            assert in1(head_u, *_at(side * (LARGE / 2 - 2 * INSET), along)) and not in2(head_u, *_at(side * (LARGE / 2 - 2 * INSET), along))
            assert not in1(head_u, *_at(side * (LARGE / 2 + INSET), along)) and in2(head_u, *_at(side * (LARGE / 2 + INSET), along))
            # The head narrows back to small_width at the tip.
            assert not in1(-INSET, *_at(side * (SMALL / 2 + 2 * INSET), along))
        assert in1(-INSET, *_at(scalar(0), along))
    # At the two edges the gooseneck doesn't reach, timber2 has everything past the shoulder.
    for side in (1, -1):
        edge = _at(side * (HALF_SPAN - INSET), side * EDGE_ALONG)
        assert not in1(neck_u, *edge) and in2(neck_u, *edge)
    # Behind the shoulder timber1 is whole; past the tip timber2 is.
    assert in1(-LENGTH - INSET, W / 2 - INSET, -H / 2 + INSET) and not in2(-LENGTH - INSET, scalar(0), scalar(0))
    assert not in1(INSET, scalar(0), scalar(0)) and in2(INSET, scalar(0), scalar(0))


def test_the_timbers_slide_apart_along_the_diagonal():
    timber1, timber2 = _timbers()
    joint = _cut(_arrangement(timber1, timber2, front=TimberLongFace.FRONT, top=TimberLongFace.RIGHT))
    slide = timber1.get_width_direction_global() * W + timber1.get_height_direction_global() * H
    freedoms = joint.cuttings["timber2"].assembly_freedom.translations
    assert len(freedoms) == 2
    for freedom in freedoms:
        assert safe_zero_test(safe_dot_product(freedom.direction, timber1.get_length_direction_global()))
        assert safe_zero_test(cross_product(freedom.direction, slide).norm())


def test_front_and_top_faces_pick_the_diagonal():
    """Unset, front is FRONT and top is FRONT.rotate_right(). Turning top to the other side turns the gooseneck to the other diagonal."""
    timber1, timber2 = _timbers()
    default = _solids(timber1, timber2, _cut(_arrangement(timber1, timber2)), TimberEnd.TOP)[0]
    stated = _solids(timber1, timber2, _cut(_arrangement(timber1, timber2, front=TimberLongFace.FRONT,
                                                         top=TimberLongFace.FRONT.rotate_right())), TimberEnd.TOP)[0]
    right = _solids(timber1, timber2, _cut(_arrangement(timber1, timber2, front=TimberLongFace.FRONT, top=TimberLongFace.RIGHT)), TimberEnd.TOP)[0]
    left = _solids(timber1, timber2, _cut(_arrangement(timber1, timber2, front=TimberLongFace.FRONT, top=TimberLongFace.LEFT)), TimberEnd.TOP)[0]
    u = -LENGTH + inches(1)
    # Just inside the FRONT/RIGHT long edge, and just inside the FRONT/LEFT one.
    front_right, front_left = (W / 2 - INSET, H / 2 - INSET), (-W / 2 + INSET, H / 2 - INSET)
    assert right(u, *front_right) and not right(u, *front_left)
    assert left(u, *front_left) and not left(u, *front_right)
    for point in (front_right, front_left):
        assert default(u, *point) == stated(u, *point)


def test_shoulder_position_moves_the_joint_in():
    timber1, timber2 = _timbers()
    back = inches(2)
    arrangement = _arrangement(timber1, timber2, front=TimberLongFace.FRONT, top=TimberLongFace.RIGHT)
    in1, in2 = _solids(timber1, timber2, _cut(arrangement, LENGTH + back), TimberEnd.TOP)
    assert not in1(-back / 2, scalar(0), scalar(0)) and in2(-back / 2, scalar(0), scalar(0))
    assert in1(-back - INSET, scalar(0), scalar(0))
    corner = (W / 2 - INSET, -H / 2 + INSET)
    for point in (corner, (-corner[0], -corner[1])):
        assert in1(-LENGTH - back - INSET, *point) and not in1(-LENGTH - back + INSET, *point)


def test_dadoes_stand_at_the_two_edges_the_gooseneck_misses():
    """Front FRONT, top RIGHT: dadoes at the BACK/RIGHT and FRONT/LEFT long edges, dado_width in from each, square to the slide."""
    timber1, timber2 = _timbers()
    arrangement = _arrangement(timber1, timber2, front=TimberLongFace.FRONT, top=TimberLongFace.RIGHT)
    depth, width = inches(1), inches(3, 4)
    in1, in2 = _solids(timber1, timber2, _cut(arrangement, dado_depth=depth, dado_width=width), TimberEnd.TOP)
    plain = _solids(timber1, timber2, _cut(arrangement), TimberEnd.TOP)[0]
    in_dado, past_dado = -LENGTH + depth - INSET, -LENGTH + depth + INSET
    for side in (1, -1):
        for point in (_at(side * (HALF_SPAN - INSET), side * EDGE_ALONG), _at(side * (HALF_SPAN - width + INSET), side * EDGE_ALONG)):
            assert in1(in_dado, *point) and not in2(in_dado, *point) and not plain(in_dado, *point)
            assert not in1(past_dado, *point) and in2(past_dado, *point)
        # Between a dado and the neck timber2 comes down to the shoulder.
        between = _at(side * (HALF_SPAN - width - INSET), side * EDGE_ALONG)
        assert not in1(in_dado, *between) and in2(in_dado, *between)
    # A dado with only one of its sizes is no dado.
    only_depth = _solids(timber1, timber2, _cut(arrangement, dado_depth=depth), TimberEnd.TOP)[0]
    assert not only_depth(in_dado, *_at(HALF_SPAN - INSET, EDGE_ALONG))


def test_parameter_validation():
    timber1, timber2 = _timbers()
    arrangement = _arrangement(timber1, timber2)
    for arguments in (
        (LENGTH, LENGTH - inches(1), SMALL, LARGE, HEAD),   # gooseneck past timber1's end
        (LENGTH, LENGTH, LARGE, SMALL, HEAD),               # large not larger than small
        (LENGTH, LENGTH, SMALL, SMALL, HEAD),
        (LENGTH, LENGTH, SMALL, LARGE, LENGTH),             # head as long as the gooseneck
        (LENGTH, LENGTH, SMALL, LARGE, scalar(0)),
        (LENGTH, LENGTH, scalar(0), LARGE, HEAD),
        (LENGTH, LENGTH, SMALL, 2 * HALF_SPAN, HEAD),       # large as wide as the section square to the slide
    ):
        with pytest.raises(ValueError):
            CUT(arrangement, *arguments)
    with pytest.raises(ValueError, match="dado_width"):
        _cut(arrangement, dado_depth=inches(1), dado_width=HALF_SPAN - LARGE / 2 + INSET)
    with pytest.raises(ValueError, match="dado_depth"):
        _cut(arrangement, dado_depth=LENGTH + INSET, dado_width=inches(1, 2))
    with pytest.raises(ValueError):
        _cut(_arrangement(timber1, timber2, front=TimberLongFace.FRONT, top=TimberLongFace.BACK))
    off_axis1, off_axis2 = _timbers(timber2_shift=create_v3(0, inches(1), 0))
    with pytest.raises(ValueError, match="coaxial"):
        _cut(_arrangement(off_axis1, off_axis2))
    small = create_timber(length=inches(30), size=create_v2(W, H - inches(1)), bottom_position=create_v3(-inches(12), 0, 0),
                          length_direction=create_v3(1, 0, 0), width_direction=create_v3(0, 1, 0), ticket="small")
    with pytest.raises(ValueError, match="matched"):
        _cut(_arrangement(timber1, small))


@pytest.mark.parametrize("dado", [{}, {"dado_depth": inches(1), "dado_width": inches(3, 4)}])
def test_print_clearance_exports_whole_timbers(dado):
    """Timber2's socket takes the clearance, timber1's gooseneck none; both exports stay one watertight piece."""
    from kumiki.blueprint import _cut_timber_to_trimesh
    timber1, timber2 = _timbers()
    joint = _cut(_arrangement(timber1, timber2), **dado)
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
    assert volumes["timber2"][1] < volumes["timber2"][0]
    # Timber1 gives only at its shoulder, which bears on timber2's end.
    assert volumes["timber1"][0] - volumes["timber1"][1] <= W * H * inches(1, 32)
