"""Tests for cut_nuki_end_joint_on_face_aligned_timbers."""

import pytest
from kumiki import *
from kumiki.joints.workshop.shavings.build_a_butt import DovetailTenonWedgeAccessoryParameters
from kumiki.timber import CSGAccessory

# Post: 6x6 up +Z, x and y in [-3, 3]. Nuki: 2 wide (y) by 4 tall (z in [18, 22]), running +X
# from the post's face at x=3; its FRONT face points +Z.


def _post():
    return create_timber(length=40, size=create_v2(6, 6), bottom_position=create_v3(0, 0, 0),
                         length_direction=create_v3(0, 0, 1), width_direction=create_v3(1, 0, 0), ticket="post")


def _arrangement(y=0, size=None, top_face=TimberLongFace.FRONT):
    nuki = create_timber(length=20, size=create_v2(2, 4) if size is None else size,
                         bottom_position=create_v3(3, y, 20),
                         length_direction=create_v3(1, 0, 0), width_direction=create_v3(0, 1, 0), ticket="nuki")
    return ButtJointTimberArrangement(butt_timber=nuki, receiving_timber=_post(),
                                      butt_timber_end=TimberEnd.BOTTOM, top_face_on_butt_timber=top_face)


def _cut(arrangement=None, dovetail_depth=1):
    return cut_nuki_end_joint_on_face_aligned_timbers(
        arrangement or _arrangement(), tenon_depth=4, dovetail_depth=dovetail_depth,
        wedge_accessory_parameters=DovetailTenonWedgeAccessoryParameters(wedge_back_extra_length=1))


def _occupants(joint: Joint, point: V3) -> list[str]:
    """Return the names of the timbers and accessories whose solid contains the global `point`."""
    names = []
    for name, cutting in joint.cuttings.items():
        body = CutTimber(cutting.timber, cuts=[cutting]).render_timber_with_cuts_csg_local()
        if body.contains_point(cutting.timber.transform.global_to_local(point)):
            names.append(name)
    for name, accessory in joint.jointAccessories.items():
        assert isinstance(accessory, CSGAccessory)
        if accessory.get_csg_local().contains_point(accessory.transform.global_to_local(point)):
            names.append(name)
    return names


def _assert_nothing_overlaps(joint):
    seen = set()
    x = -3.93
    while x < 6:
        z = 15.07
        while z < 26:
            for y in (0.03, 0.87):
                occupants = _occupants(joint, create_v3(x, y, z))
                assert len(occupants) <= 1, (x, y, z, occupants)
                seen.update(occupants)
            z += 0.41
        x += 0.41
    assert seen == {"post", "nuki", "wedge"}


def test_nuki_end_joint_keeps_the_full_section_at_the_tip():
    joint = _cut()
    assert set(joint.cuttings) == {"post", "nuki"}
    assert set(joint.jointAccessories) == {"wedge"}
    assert joint.ticket.joint_type == "nuki_end"

    # The nuki goes 4 into the post, to x=-1. Its underside rises from z=18 at the tip to z=19
    # at the shoulder (x=3).
    for point, expected in [
        ((-0.5, 0, 18.3), ["nuki"]),
        ((2.5, 0, 18.3), ["post"]),
        ((2.5, 0, 19.1), ["nuki"]),
        ((4, 0, 18.3), ["nuki"]),       # outside the post the nuki is whole
        ((0, 0.9, 20), ["nuki"]),       # and it is its full width inside
        ((0, 1.5, 20), ["post"]),
        ((-2, 0, 20), ["post"]),        # past the tip
        ((0, 0, 22.5), ["wedge"]),
        ((3.5, 0, 22.5), ["wedge"]),    # back extra length
    ]:
        assert _occupants(joint, create_v3(*point)) == expected, point
    _assert_nothing_overlaps(joint)


def test_basic_nuki_end_joint_sizes_from_the_timbers():
    joint = cut_basic_nuki_end_joint_on_face_aligned_timbers(_arrangement(top_face=None))
    # 2/3 of the way into the post (to x=-1), undercut by 4/5 at the shoulder, wedge on the +Z side.
    for point, expected in [
        ((-0.5, 0, 18.3), ["nuki"]),
        ((2.8, 0, 18.3), ["post"]),
        ((-1.5, 0, 20), ["post"]),
        ((0, 0, 22.5), ["wedge"]),
    ]:
        assert _occupants(joint, create_v3(*point)) == expected, point
    _assert_nothing_overlaps(joint)


def test_invalid_nuki_end_joints_raise():
    with pytest.raises(KumikiArrangementError, match="centered"):
        _cut(_arrangement(y=1))
    with pytest.raises(KumikiArrangementError, match="wider"):
        _cut(_arrangement(size=create_v2(7, 4)))
    with pytest.raises(KumikiArrangementError, match="top_face_on_butt_timber"):
        _cut(_arrangement(top_face=None))
    with pytest.raises(AssertionError, match="dovetail_depth"):
        _cut(dovetail_depth=4)
