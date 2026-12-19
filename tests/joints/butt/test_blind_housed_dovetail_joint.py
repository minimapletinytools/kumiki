"""
Tests for cut_practice_blind_housed_dovetail_joint_on_plane_aligned_timbers and its board version
"""

import numpy as np
from kumiki.rule import as_ndarray
import pytest
from dataclasses import replace
from kumiki import *
from tests.joints.assembly_steps import slides_of
from kumiki.construction import KumikiArrangementError

CUT = cut_practice_blind_housed_dovetail_joint_on_plane_aligned_timbers
CUT_BOARD = cut_practice_blind_housed_dovetail_board_joint_on_plane_aligned_timbers
# Flare 1/2" over the depth: 1" wide at the shoulder, 2" at the tip.
SIZES = dict(dovetail_small_width=inches(1), dovetail_angle=atan(scalar(1, 4)), dovetail_depth=inches(2),
             dovetail_length=inches(1), dovetail_offset_from_top_face=inches(1, 2))


def _timbers(lean=None):
    """Return a 4x4 beam along +X with its top at z = 4", and a 4x4 post rising from z = 2" inside it."""
    size = create_v2(inches(4), inches(4))
    beam = create_timber(length=inches(30), size=size, bottom_position=create_v3(-inches(15), 0, inches(2)),
                         length_direction=create_v3(1, 0, 0), width_direction=create_v3(0, 1, 0), ticket="beam")
    up, across = (create_v3(0, 0, 1), create_v3(1, 0, 0)) if lean is None else (
        create_v3(sin(lean), 0, cos(lean)), create_v3(cos(lean), 0, -sin(lean)))
    post = create_timber(length=inches(20), size=size, bottom_position=create_v3(0, 0, inches(2)),
                         length_direction=up, width_direction=across, ticket="post")
    return post, beam


def _arrangement(post, beam, front=TimberLongFace.FRONT, top=TimberLongFace.RIGHT):
    """Top face toward +X, front face toward +Y."""
    return ButtJointTimberArrangement(butt_timber=post, receiving_timber=beam, butt_timber_end=TimberEnd.BOTTOM,
                                      front_face_on_butt_timber=front, top_face_on_butt_timber=top)


def _solids(post, beam, joint):
    """Return (in_post, in_beam) taking global (x, y, z) in inches."""
    def tester(timber):
        csg = CutTimber.from_joints(timber, [joint]).render_timber_with_cuts_csg_local()
        return lambda x, y, z: csg.contains_point(timber.transform.global_to_local(
            create_v3(inches(1) * scalar(x), inches(1) * scalar(y), inches(1) * scalar(z))))
    return tester(post), tester(beam)


def _q(n, d=1):
    return scalar(n) / scalar(d)


def test_dovetail_housing_and_entry_mortise():
    """The dovetail is x from 1/2 to 3/2 and the entry mortise x from -1/2 to 1/2, both z from 2 to 4."""
    post, beam = _timbers()
    joint = CUT(_arrangement(post, beam), **SIZES)
    assert set(joint.cuttings) == {"post", "beam"} and not joint.jointAccessories
    in_post, in_beam = _solids(post, beam, joint)
    # The dovetail: narrow at the shoulder, wide at its tip.
    assert in_post(1, 0, _q(39, 10)) and not in_beam(1, 0, _q(39, 10))
    assert in_post(1, _q(9, 10), _q(21, 10)) and not in_beam(1, _q(9, 10), _q(21, 10))
    assert not in_post(1, _q(9, 10), _q(39, 10)) and in_beam(1, _q(9, 10), _q(39, 10))
    # Wood stays between the dovetail and the top face, and under the tip.
    assert not in_post(_q(19, 10), 0, _q(39, 10)) and in_beam(_q(19, 10), 0, _q(39, 10))
    assert not in_post(1, 0, _q(19, 10)) and in_beam(1, 0, _q(19, 10))
    # The entry mortise is empty, as wide as the tip, and one dovetail long.
    assert not in_post(0, _q(9, 10), _q(39, 10)) and not in_beam(0, _q(9, 10), _q(39, 10))
    assert in_beam(0, _q(11, 10), _q(39, 10)) and in_beam(-_q(6, 10), 0, _q(39, 10))
    # The post stands on the beam around them.
    assert in_post(0, 0, _q(41, 10)) and in_post(_q(19, 10), 0, _q(41, 10))


def test_extra_length_extends_the_entry_mortise():
    post, beam = _timbers()
    joint = CUT(_arrangement(post, beam), **SIZES, dovetail_housing_extra_length=inches(1, 2))
    _in_post, in_beam = _solids(post, beam, joint)
    assert not in_beam(-_q(9, 10), 0, _q(39, 10)) and in_beam(-_q(11, 10), 0, _q(39, 10))


def test_taper_narrows_the_dovetail_toward_the_top_face():
    post, beam = _timbers()
    straight = _solids(post, beam, CUT(_arrangement(post, beam), **SIZES))
    tapered = _solids(post, beam, CUT(_arrangement(post, beam), **SIZES, dovetail_taper_angle=atan(scalar(1, 4))))
    near_top, at_back = (_q(14, 10), _q(4, 10), _q(395, 100)), (_q(55, 100), _q(4, 10), _q(395, 100))
    assert straight[0](*near_top) and not tapered[0](*near_top) and tapered[1](*near_top)
    assert straight[0](*at_back) and tapered[0](*at_back)


@pytest.mark.parametrize("front, side", [(TimberLongFace.FRONT, 1), (TimberLongFace.BACK, -1)])
def test_lateral_offset_moves_the_dovetail_toward_the_front_face(front, side):
    post, beam = _timbers()
    joint = CUT(_arrangement(post, beam, front=front), **SIZES, dovetail_lateral_offset=inches(1, 2))
    in_post, _in_beam = _solids(post, beam, joint)
    assert in_post(1, side * _q(13, 10), _q(21, 10)) and not in_post(1, -side * _q(8, 10), _q(21, 10))


def test_leaning_post_keeps_its_dovetail_square_to_the_beam():
    post, beam = _timbers(lean=degrees(30))
    joint = CUT(_arrangement(post, beam), **SIZES)
    in_post, in_beam = _solids(post, beam, joint)
    # The top face meets the beam at x = 2 sqrt(3); the dovetail runs 1/2 to 3/2 back from there.
    assert in_post(_q(21, 10), 0, _q(35, 10)) and not in_beam(_q(21, 10), 0, _q(35, 10))
    assert not in_post(_q(32, 10), 0, _q(39, 10)) and in_beam(_q(32, 10), 0, _q(39, 10))


def test_post_slides_back_into_the_entry_mortise_then_lifts_out():
    post, beam = _timbers()
    joint = CUT(_arrangement(post, beam), **SIZES)
    (back, length, exact), (up, depth, _) = slides_of(joint, "post", "beam")
    assert exact and length == pytest.approx(float(SIZES["dovetail_length"]))
    assert back[2] == pytest.approx(0) and abs(back @ as_ndarray(beam.get_length_direction_global())) == pytest.approx(1)
    assert np.allclose(up, [0, 0, 1]) and depth >= float(SIZES["dovetail_depth"]) - 1e-9


def test_unset_faces_default_to_the_plane_of_the_timbers():
    post, beam = _timbers()
    joint = CUT(ButtJointTimberArrangement(butt_timber=post, receiving_timber=beam, butt_timber_end=TimberEnd.BOTTOM), **SIZES)
    in_post, _in_beam = _solids(post, beam, joint)
    # The dovetail is on one side of the post's middle, along the beam.
    assert in_post(1, 0, _q(39, 10)) != in_post(-1, 0, _q(39, 10))


def test_board_arrangement_of_a_butt_arrangement():
    post, beam = _timbers()
    board = _arrangement(post, beam).to_board_arrangement()
    assert board == ButtJointBoardArrangement(butt_timber=post, receiving_timber=beam, butt_timber_face=TimberFace.BOTTOM,
                                              front_face_on_butt_timber=TimberFace.FRONT, top_face_on_butt_timber=TimberFace.RIGHT)
    in_post, in_beam = _solids(post, beam, CUT_BOARD(board, **SIZES))
    assert in_post(1, 0, _q(39, 10)) and not in_beam(0, 0, _q(39, 10))


def test_invalid_arguments():
    post, beam = _timbers()
    arrangement = _arrangement(post, beam)
    with pytest.raises(KumikiArrangementError, match="top_face_on_butt_timber is required"):
        CUT_BOARD(replace(arrangement.to_board_arrangement(), top_face_on_butt_timber=None), **SIZES)
    with pytest.raises(KumikiArrangementError, match="thickness"):
        CUT(arrangement, **{**SIZES, "dovetail_depth": inches(4), "dovetail_angle": scalar(0)})
    with pytest.raises(KumikiArrangementError, match="fit across"):
        CUT(arrangement, **SIZES, dovetail_lateral_offset=inches(3, 2))
    with pytest.raises(KumikiArrangementError, match="runs past"):
        CUT(arrangement, **{**SIZES, "dovetail_length": inches(4)})
    with pytest.raises(KumikiArrangementError, match="closes the dovetail"):
        CUT(arrangement, **SIZES, dovetail_taper_angle=atan(scalar(1)))
    with pytest.raises(KumikiArrangementError, match="Timbers must be plane-aligned"):
        skew = create_timber(length=inches(20), size=create_v2(inches(4), inches(4)), bottom_position=create_v3(0, 0, inches(2)),
                             length_direction=create_v3(0, 0, 1), width_direction=create_v3(1, 1, 0), ticket="post")
        CUT(_arrangement(skew, beam), **SIZES)


def test_entry_mortise_past_the_post_warns():
    post, beam = _timbers()
    with pytest.warns(UserWarning, match="entry mortise runs past"):
        CUT(_arrangement(post, beam), **{**SIZES, "dovetail_length": inches(3, 2), "dovetail_offset_from_top_face": inches(3, 2)})
