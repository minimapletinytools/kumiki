"""
Tests for cut_practice_four_sided_gooseneck_with_dadoes_splice_joint_on_coaxial_matched_timbers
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


CUT = cut_practice_four_sided_gooseneck_with_dadoes_splice_joint_on_coaxial_matched_timbers
INSET = inches(1, 8)


def _cut(arrangement, shoulder=LENGTH, **dado):
    return CUT(arrangement, LENGTH, shoulder, SMALL, LARGE, HEAD, **dado)


@pytest.mark.parametrize("timber1_end", [TimberEnd.TOP, TimberEnd.BOTTOM])
def test_a_gooseneck_shows_on_every_face(timber1_end):
    """Front FRONT (+y), top RIGHT (+x): one bar joins those faces' middles, the other the BACK and LEFT faces' middles."""
    timber1, timber2 = _timbers(timber1_end)
    joint = _cut(_arrangement(timber1, timber2, timber1_end, front=TimberLongFace.FRONT, top=TimberLongFace.RIGHT))
    assert set(joint.cuttings) == {"timber1", "timber2"} and not joint.jointAccessories
    in1, in2 = _solids(timber1, timber2, joint, timber1_end)
    neck_u, head_u = -LENGTH + inches(1), -HEAD + INSET
    # A little way along its bar from each face's middle: that (x, y), and the direction along the face.
    step = scalar(1, 20)
    faces = {
        "front": ((W / 2 * step, H / 2 * (1 - step)), (1, 0), scalar(1)),
        "back": ((-W / 2 * step, -H / 2 * (1 - step)), (1, 0), scalar(1)),
        # The RIGHT and LEFT faces show the widths scaled by front depth / top depth = H / W.
        "right": ((W / 2 * (1 - step), H / 2 * step), (0, 1), H / W),
        "left": ((-W / 2 * (1 - step), -H / 2 * step), (0, 1), H / W),
    }
    for (x, y), (ax, ay), scale in faces.values():
        def along(offset):
            return (x + ax * offset * scale, y + ay * offset * scale)
        # Neck: timber1 within small_width of the middle, timber2 beside it.
        for side in (1, -1):
            assert in1(neck_u, *along(side * (SMALL / 2 - INSET))) and not in2(neck_u, *along(side * (SMALL / 2 - INSET)))
            assert not in1(neck_u, *along(side * (SMALL / 2 + 2 * INSET))) and in2(neck_u, *along(side * (SMALL / 2 + 2 * INSET)))
            # Head: wider than the neck where they meet, and no wider than large_width.
            assert in1(head_u, *along(side * (LARGE / 2 - 2 * INSET))) and not in2(head_u, *along(side * (LARGE / 2 - 2 * INSET)))
            assert not in1(head_u, *along(side * (LARGE / 2 + INSET))) and in2(head_u, *along(side * (LARGE / 2 + INSET)))
        # The head narrows back to small_width at the tip.
        assert not in1(-INSET, *along(SMALL / 2 + 2 * INSET)) and in1(-INSET, *along(scalar(0)))
    # Between the bars and outside them, timber2 has everything past the shoulder.
    for point in ((scalar(0), scalar(0)), (W / 2 - INSET, H / 2 - INSET), (-W / 2 + INSET, -H / 2 + INSET)):
        assert not in1(neck_u, *point) and in2(neck_u, *point)
    # Behind the shoulder timber1 is whole; past the tips timber2 is.
    assert in1(-LENGTH - INSET, W / 2 - INSET, H / 2 - INSET) and not in2(-LENGTH - INSET, scalar(0), scalar(0))
    assert not in1(INSET, scalar(0), H / 2 - INSET) and in2(INSET, scalar(0), H / 2 - INSET)


def test_the_timbers_slide_apart_along_the_diagonal():
    """Each bar is the same all the way along the line from the front face's middle to the top face's middle."""
    timber1, timber2 = _timbers()
    joint = _cut(_arrangement(timber1, timber2, front=TimberLongFace.FRONT, top=TimberLongFace.RIGHT))
    in1, in2 = _solids(timber1, timber2, joint, TimberEnd.TOP)
    slide = (W / 2, -H / 2)
    for u in (-LENGTH + inches(1), -HEAD + INSET, -inches(1)):
        for start in ((inches(1, 4), H / 2), (-inches(3, 8), H / 2), (-W / 2, -inches(1, 4)), (inches(3, 4), H / 2)):
            owners = {(in1(u, start[0] + slide[0] * t, start[1] + slide[1] * t), in2(u, start[0] + slide[0] * t, start[1] + slide[1] * t))
                      for t in (scalar(1, 10), scalar(3, 10), scalar(1, 2), scalar(7, 10))
                      if abs(start[0] + slide[0] * t) < W / 2 and abs(start[1] + slide[1] * t) < H / 2}
            assert len(owners) == 1 and owners < {(True, False), (False, True)}
    freedoms = joint.cuttings["timber2"].assembly_freedom.translations
    assert len(freedoms) == 2
    for freedom in freedoms:
        assert safe_zero_test(safe_dot_product(freedom.direction, timber1.get_length_direction_global()))


def test_front_and_top_faces_pick_the_diagonal():
    """Unset, front is FRONT and top is FRONT.rotate_right(). Turning top to the other side turns the slide."""
    timber1, timber2 = _timbers()
    default = _solids(timber1, timber2, _cut(_arrangement(timber1, timber2)), TimberEnd.TOP)[0]
    stated = _solids(timber1, timber2, _cut(_arrangement(timber1, timber2, front=TimberLongFace.FRONT,
                                                         top=TimberLongFace.FRONT.rotate_right())), TimberEnd.TOP)[0]
    right = _solids(timber1, timber2, _cut(_arrangement(timber1, timber2, front=TimberLongFace.FRONT, top=TimberLongFace.RIGHT)), TimberEnd.TOP)[0]
    left = _solids(timber1, timber2, _cut(_arrangement(timber1, timber2, front=TimberLongFace.FRONT, top=TimberLongFace.LEFT)), TimberEnd.TOP)[0]
    u = -LENGTH + inches(1)
    # Halfway along the bar from the FRONT face's middle to the RIGHT face's, and its mirror.
    toward_right, toward_left = (W / 4, H / 4), (-W / 4, H / 4)
    assert right(u, *toward_right) and not right(u, *toward_left)
    assert left(u, *toward_left) and not left(u, *toward_right)
    for point in (toward_right, toward_left):
        assert default(u, *point) == stated(u, *point)


def test_shoulder_position_moves_the_joint_in():
    timber1, timber2 = _timbers()
    back = inches(2)
    in1, in2 = _solids(timber1, timber2, _cut(_arrangement(timber1, timber2), LENGTH + back), TimberEnd.TOP)
    assert not in1(-back / 2, scalar(0), H / 2 - INSET) and in2(-back / 2, scalar(0), H / 2 - INSET)
    assert in1(-back - INSET, scalar(0), H / 2 - INSET)
    assert in1(-LENGTH - back - INSET, scalar(0), scalar(0)) and not in1(-LENGTH - back + INSET, scalar(0), scalar(0))


def test_dadoes_stand_at_all_four_edges():
    """Front FRONT, top RIGHT: a slab through the centerline reaches the FRONT/LEFT and BACK/RIGHT edges, a wedge fills the other two."""
    timber1, timber2 = _timbers()
    arrangement = _arrangement(timber1, timber2, front=TimberLongFace.FRONT, top=TimberLongFace.RIGHT)
    depth, width = inches(1), inches(1, 2)
    in1, in2 = _solids(timber1, timber2, _cut(arrangement, dado_depth=depth, dado_width=width), TimberEnd.TOP)
    plain = _solids(timber1, timber2, _cut(arrangement), TimberEnd.TOP)[0]
    in_dado, past_dado = -LENGTH + depth - INSET, -LENGTH + depth + INSET
    for point in ((scalar(0), scalar(0)), (-W / 2 + width - INSET, H / 2 - INSET), (W / 2 - width + INSET, -H / 2 + INSET)):
        assert in1(in_dado, *point) and not in2(in_dado, *point) and not plain(in_dado, *point)
        assert not in1(past_dado, *point) and in2(past_dado, *point)
    assert not in1(in_dado, -W / 2 + width + 2 * INSET, H / 2 - INSET)
    # The wedges outside the bars, at the FRONT/RIGHT and BACK/LEFT edges: dado_width on the front
    # and back faces, scaled by H / W on the other two.
    for sign in (1, -1):
        for point in ((sign * (W / 2 - width + INSET), sign * (H / 2 - INSET / 2)),
                      (sign * (W / 2 - INSET / 2), sign * (H / 2 - width * H / W + INSET))):
            assert in1(in_dado, *point) and not in2(in_dado, *point) and not plain(in_dado, *point)
            assert not in1(past_dado, *point) and in2(past_dado, *point)
        assert not in1(in_dado, sign * (W / 2 - width - 2 * INSET), sign * (H / 2 - INSET / 2))
    # Beside the necks timber2 comes down to the shoulder.
    assert not in1(in_dado, SMALL / 2 + 2 * INSET, H / 2 - INSET / 2) and in2(in_dado, SMALL / 2 + 2 * INSET, H / 2 - INSET / 2)
    # A dado with only one of its sizes is no dado.
    only_depth = _solids(timber1, timber2, _cut(arrangement, dado_depth=depth), TimberEnd.TOP)[0]
    assert not only_depth(in_dado, scalar(0), scalar(0))


def test_parameter_validation():
    timber1, timber2 = _timbers()
    arrangement = _arrangement(timber1, timber2)
    for arguments in (
        (LENGTH, LENGTH - inches(1), SMALL, LARGE, HEAD),  # goosenecks past timber1's end
        (LENGTH, LENGTH, LARGE, SMALL, HEAD),              # large not larger than small
        (LENGTH, LENGTH, SMALL, SMALL, HEAD),
        (LENGTH, LENGTH, SMALL, LARGE, LENGTH),            # head as long as the gooseneck
        (LENGTH, LENGTH, SMALL, LARGE, scalar(0)),
        (LENGTH, LENGTH, scalar(0), LARGE, HEAD),
        (LENGTH, LENGTH, SMALL, W, HEAD),                  # large as wide as the front face
    ):
        with pytest.raises(ValueError):
            CUT(arrangement, *arguments)
    with pytest.raises(ValueError, match="dado_width"):
        _cut(arrangement, dado_depth=inches(1), dado_width=W / 2 - LARGE / 2 + INSET)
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


@pytest.mark.parametrize("dado", [{}, {"dado_depth": inches(1), "dado_width": inches(1, 2)}])
def test_print_clearance_exports_whole_timbers(dado):
    """Timber2's sockets take the clearance, timber1's goosenecks none; both exports stay one watertight piece."""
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


def test_oblique_extrusion_matches_the_profile_on_its_plane():
    """A square drawn on z = 0 and swept along (1, 0, 1) has the square as its section at z = 0, sheared at z = 1."""
    from kumiki.joints.workshop.shavings.shavings import extrude_profile_obliquely
    square = [[create_v2(0, 0), create_v2(2, 0), create_v2(2, 2), create_v2(0, 2)]]
    solid = extrude_profile_obliquely(square, create_v3(0, 0, 0), create_v3(1, 0, 0), create_v3(0, 1, 0), create_v3(1, 0, 1))
    for z, shift in ((0, 0), (1, 1), (-3, -3)):
        assert solid.contains_point(create_v3(shift + scalar(1, 10), 1, z)) and solid.contains_point(create_v3(shift + scalar(19, 10), 1, z))
        assert not solid.contains_point(create_v3(shift - scalar(1, 10), 1, z)) and not solid.contains_point(create_v3(shift + scalar(21, 10), 1, z))
        assert not solid.contains_point(create_v3(shift + 1, scalar(21, 10), z))
