"""Tests for cut_practice_nuki_joint_on_plane_aligned_timbers."""

import math
from dataclasses import replace

import numpy as np
import pytest
from kumiki import *
from tests.joints.assembly_steps import slides_of
from kumiki.assembly import Ordering
from kumiki.timber import CSGAccessory

# Post: 6x6 up +Z, x and y in [-3, 3]. Nuki: 2 wide (y) by 4 tall, through the post at z in [18, 22].
# tan(TAPER) is 1/6, so a wedge thickens by 1 over the post's width.
TAPER = math.atan(1 / 6)


def _post(**changes):
    post = create_timber(length=40, size=create_v2(6, 6), bottom_position=create_v3(0, 0, 0),
                         length_direction=create_v3(0, 0, 1), width_direction=create_v3(1, 0, 0), ticket="post")
    return replace(post, **changes) if changes else post


def _nuki(direction=None, center=None, size=None):
    direction = create_v3(1, 0, 0) if direction is None else direction
    center = create_v3(0, 0, 20) if center is None else center
    return create_timber(length=40, size=create_v2(2, 4) if size is None else size,
                         bottom_position=center - direction * 20,
                         length_direction=direction, width_direction=create_v3(0, 1, 0), ticket="nuki")


def _cut(post=None, nuki=None, style=NukiWedgeStyle.DOUBLE_OVERLAP, small=1, front=0, back=0, **kwargs):
    return cut_practice_nuki_joint_on_plane_aligned_timbers(
        CrossJointTimberArrangement(timber1=post or _post(), timber2=nuki or _nuki()),
        NukiWedgeParameters(wedge_small_width=small, wedge_angle=TAPER, wedge_style=style,
                            wedge_front_stickout=front, wedge_back_stickout=back),
        **kwargs)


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


def _grid(xs=(-5.93, 6), zs=(15.07, 28), ys=(0.03, 0.87), step=0.41):
    for y in ys:
        x = xs[0]
        while x < xs[1]:
            z = zs[0]
            while z < zs[1]:
                yield x, y, z
                z += step
            x += step


def test_double_wedge_nuki_joint():
    joint = _cut(notch_depth=1, front=scalar(1, 2), back=1)

    assert set(joint.cuttings) == {"post", "nuki"}
    assert set(joint.jointAccessories) == {"wedge_on_nuki", "wedge_on_post"}
    for accessory in joint.jointAccessories.values():
        assert accessory.assembly_ordering == Ordering(0, -1)

    # The gap over the nuki is 2 * 1 + 6 * tan(TAPER) = 3: the mortise runs from z=18 to z=25.
    for point, expected in [
        ((0, 0, 17.5), ["post"]),            # under the mortise
        ((0, 0, 18.5), ["post"]),            # the ridge, in the nuki's notch
        ((4, 0, 18.5), ["nuki"]),            # the nuki's full height outside the post
        ((0, 0, 20), ["nuki"]),
        ((0, 2, 20), ["post"]),              # mortise cheek
        ((-2, 0, 23.5), ["wedge_on_nuki"]),  # each wedge is thick at its own driven side
        ((2, 0, 23.5), ["wedge_on_post"]),
        ((0, 0, 22.5), ["wedge_on_nuki"]),
        ((0, 0, 24.5), ["wedge_on_post"]),
        ((0, 0, 25.5), ["post"]),            # over the mortise
        ((-3.5, 0, 22.5), ["wedge_on_nuki"]),  # back stickout of 1
        ((3.3, 0, 22.2), ["wedge_on_nuki"]),   # front stickout of 1/2
        ((3.7, 0, 22.2), []),
        ((3.5, 0, 24.5), ["wedge_on_post"]),
        ((-3.3, 0, 24.8), ["wedge_on_post"]),
    ]:
        assert _occupants(joint, create_v3(*point)) == expected, point

    # Inside the post the mortise is filled exactly once; nothing overlaps anywhere.
    for x, y, z in _grid():
        occupants = _occupants(joint, create_v3(x, y, z))
        assert len(occupants) <= 1, (x, y, z, occupants)
        if abs(x) < 3 and 18 < z < 25:
            assert len(occupants) == 1, (x, y, z)

    wedge_escape = joint.jointAccessories["wedge_on_nuki"].assembly_freedom.translations[0]
    assert float(wedge_escape.direction[0]) == pytest.approx(-1)
    assert float(wedge_escape.freed_after) == pytest.approx(7.5)


def test_double_no_overlap_wedges_stop_inside_the_post():
    joint = _cut(style=NukiWedgeStyle.DOUBLE_NO_OVERLAP, notch_depth=1, front=2, back=scalar(3, 2))
    assert set(joint.jointAccessories) == {"wedge_from_nuki_bottom_side", "wedge_from_nuki_top_side"}

    # The gap is wedge_small_width: the mortise runs from z=18 to z=23. Each wedge is 1 thick at
    # the post's face, 2/3 at its tip 2 inside, and 5/4 at its back 3/2 outside.
    for side, name in [(1, "wedge_from_nuki_bottom_side"), (-1, "wedge_from_nuki_top_side")]:
        for (x, z), expected in [
            ((-2.9, 22.9), [name]),
            ((-1.1, 22.6), [name]),
            ((-1.1, 22.8), []),      # over the wedge's slope
            ((-0.9, 22.1), []),      # past its tip
            ((-4.4, 23.2), [name]),  # thicker than the gap outside the post
            ((-4.6, 22.5), []),
            ((0, 23.1), ["post"]),
        ]:
            assert _occupants(joint, create_v3(side * x, 0, z)) == expected, (side, x, z)

    for x, y, z in _grid():
        assert len(_occupants(joint, create_v3(x, y, z))) <= 1, (x, y, z)

    escape = joint.jointAccessories["wedge_from_nuki_bottom_side"].assembly_freedom.translations[0]
    assert float(escape.direction[0]) == pytest.approx(-1)
    assert float(escape.freed_after) == pytest.approx(3.5)


def test_double_no_overlap_wedges_must_not_meet():
    _cut(style=NukiWedgeStyle.DOUBLE_NO_OVERLAP, front=3)
    with pytest.raises(AssertionError, match="not to overlap"):
        _cut(style=NukiWedgeStyle.DOUBLE_NO_OVERLAP, front=scalar(7, 2))
    with pytest.raises(AssertionError, match="wedge gap, wedge_small_width"):
        _cut(style=NukiWedgeStyle.DOUBLE_NO_OVERLAP, small=scalar(1, 2), front=1, notch_depth=scalar(3, 4))


@pytest.mark.parametrize("style,side", [
    (NukiWedgeStyle.SINGLE_FROM_NUKI_BOTTOM_SIDE, 1),
    (NukiWedgeStyle.SINGLE_FROM_NUKI_TOP_SIDE, -1),
])
def test_single_wedge_nuki_joint_slopes_the_mortise_and_leaves_a_ridge(style, side):
    """`side` is +1 when the wedge is driven toward +X, the nuki's top end."""
    joint = _cut(style=style, notch_depth=scalar(1, 2), notch_width=2, back=1)
    assert set(joint.jointAccessories) == {"wedge"}

    # The wedge is 2 thick where it enters and 1 where it leaves; the mortise slopes with it.
    for (x, y, z), expected in [
        ((-2.5, 0, 23.8), ["wedge"]),
        ((2.5, 0, 23.8), ["post"]),
        ((2.5, 0, 22.9), ["wedge"]),
        ((-3.5, 0, 23.9), ["wedge"]),   # back stickout
        ((0, 0, 18.25), ["post"]),      # the ridge is 2 wide
        ((2, 0, 18.25), ["nuki"]),
        ((0, 0, 18.75), ["nuki"]),
    ]:
        assert _occupants(joint, create_v3(side * x, y, z)) == expected, (x, y, z)

    for x, y, z in _grid():
        occupants = _occupants(joint, create_v3(x, y, z))
        assert len(occupants) <= 1, (x, y, z, occupants)
        if abs(x) < 3 and 18 < z < 23:
            assert len(occupants) == 1, (x, y, z)


def test_mortise_runs_through_a_rough_post():
    rough_post = _post(rough_half_sizes=(create_v2(4, 4), create_v2(4, 4)))
    joint = _cut(post=rough_post, style=NukiWedgeStyle.SINGLE_FROM_NUKI_BOTTOM_SIDE)
    body = CutTimber(rough_post, cuts=[joint.cuttings["post"]]).render_timber_with_cuts_csg_local()

    def in_post(x, y, z):
        return body.contains_point(rough_post.transform.global_to_local(create_v3(x, y, z)))

    assert in_post(3.5, 2, 20)
    assert not in_post(3.5, 0, 20) and not in_post(-3.5, 0, 20)
    # The slope keeps rising on the entry side and holds at wedge_small_width past the far face.
    assert not in_post(-3.5, 0, 24.05)
    assert not in_post(3.5, 0, 22.9)
    assert in_post(3.5, 0, 23.1)


@pytest.mark.parametrize("style", list(NukiWedgeStyle))
@pytest.mark.parametrize("lean_degrees", [70, 110])
def test_nuki_through_a_leaning_post_does_not_overlap(style, lean_degrees):
    lean = math.radians(lean_degrees)
    nuki = _nuki(direction=create_v3(math.sin(lean), 0, math.cos(lean)))
    joint = _cut(nuki=nuki, style=style, notch_depth=scalar(1, 2), notch_width=3, front=scalar(1, 2), back=1)

    assert _occupants(joint, create_v3(0, 0, 20)) == ["nuki"]
    seen = set()
    for x, y, z in _grid(zs=(13.07, 30)):
        occupants = _occupants(joint, create_v3(x, y, z))
        assert len(occupants) <= 1, (x, y, z, occupants)
        seen.update(occupants)
    assert seen == set(joint.cuttings) | set(joint.jointAccessories)

    # The ridge, just above the nuki's bottom face where the post's centerline meets it.
    up = create_v3(-math.cos(lean), 0, math.sin(lean))
    on_ridge = create_v3(0, 0, 20) + up * (-2 + 0.25) + nuki.get_length_direction_global() * (-1.75 / math.tan(lean))
    assert _occupants(joint, on_ridge) == ["post"]


def test_no_notch_leaves_the_nuki_uncut_and_free_along_its_length():
    joint = _cut()
    assert joint.cuttings["nuki"].negative_csg is None
    assert _occupants(joint, create_v3(0, 0, 18.5)) == ["nuki"]
    # Either way along the nuki.
    assert len(joint.assembly.states[list(joint.assembly.states)[-1]]) == 2
    (direction, _, _), = slides_of(joint, "nuki", "post")
    assert abs(direction[0]) == pytest.approx(1) and direction[2] == pytest.approx(0)


def test_notched_nuki_lifts_off_the_ridge_then_slides_out():
    joint = _cut(notch_depth=1)
    (lift, height, exact), (out, _, _) = slides_of(joint, "nuki", "post")
    assert np.allclose(lift, [0, 0, 1]) and exact and height == pytest.approx(1)
    assert abs(out[0]) == pytest.approx(1) and out[2] == pytest.approx(0)


def test_invalid_arrangements_raise():
    with pytest.raises(KumikiArrangementError, match="center"):
        _cut(nuki=_nuki(center=create_v3(0, 1, 20)))
    with pytest.raises(KumikiArrangementError, match="wider"):
        _cut(nuki=_nuki(size=create_v2(7, 4)))
    with pytest.raises(KumikiArrangementError, match="perfect"):
        _cut(nuki=replace(_nuki(), rough_half_sizes=(create_v2(2, 2), create_v2(3, 3))))
    with pytest.raises(KumikiArrangementError, match="parallel"):
        _cut(nuki=_nuki(direction=create_v3(0, 0, 1)))


def test_invalid_parameters_raise():
    with pytest.raises(AssertionError, match="notch_depth"):
        _cut(notch_depth=4)
    with pytest.raises(AssertionError, match="notch_width"):
        _cut(notch_depth=1, notch_width=7)
    with pytest.raises(AssertionError, match="wedge gap"):
        _cut(style=NukiWedgeStyle.SINGLE_FROM_NUKI_TOP_SIDE, small=scalar(1, 4), notch_depth=scalar(1, 2))
    with pytest.raises(AssertionError, match="wedge_front_stickout"):
        _cut(front=7)


def test_notch_depth_is_limited_by_the_room_the_wedges_leave():
    """A single wedge leaves wedge_small_width; a double leaves the whole gap, 2 * 1/4 + 1 here."""
    single = NukiWedgeStyle.SINGLE_FROM_NUKI_BOTTOM_SIDE
    _cut(style=single, small=scalar(1, 2), notch_depth=scalar(1, 2))
    with pytest.raises(AssertionError, match="wedge gap, wedge_small_width"):
        _cut(style=single, small=scalar(1, 2), notch_depth=scalar(3, 4))
    _cut(small=scalar(1, 4), notch_depth=1.4)
    with pytest.raises(AssertionError, match="wedge gap, 2"):
        _cut(small=scalar(1, 4), notch_depth=1.6)


def test_basic_nuki_joint_sizes_from_the_timbers():
    joint = cut_basic_practice_nuki_joint_on_plane_aligned_timbers(
        CrossJointTimberArrangement(timber1=_post(), timber2=_nuki()))
    assert set(joint.jointAccessories) == {"wedge_on_nuki", "wedge_on_post"}

    # The notch is 4/5 deep (a fifth of the nuki's 4) and 4.8 wide (4/5 of the post's 6).
    for point, expected in [
        ((2, 0, 18.5), ["post"]),
        ((2.7, 0, 18.5), ["nuki"]),
        ((0, 0, 18.9), ["nuki"]),
        ((0, 0, 22.4), ["wedge_on_nuki"]),   # thin end is 4/5 thick
        ((-3.5, 0, 22.4), ["wedge_on_nuki"]),
    ]:
        assert _occupants(joint, create_v3(*point)) == expected, point
    for x, y, z in _grid():
        assert len(_occupants(joint, create_v3(x, y, z))) <= 1, (x, y, z)
