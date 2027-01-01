"""Tests for a post tenoned through two stacked timbers."""

from dataclasses import replace
from itertools import combinations

import numpy as np
import pytest
from manifold3d import Manifold, Mesh64

from kumiki import *
from kumiki import AssemblyStage, KumikiArrangementError, solve_frame_assembly
from kumiki.kigumi_at_home import RenderMode, _cut_timber_to_trimesh

LENGTH = inches(30)
TENONS = dict(
    bottom_tenon_width_relative_to_timber1_in_joint=inches(3), bottom_tenon_height_relative_to_timber1_in_joint=inches(2),
    top_tenon_height_relative_to_timber2_in_joint=inches(2), top_tenon_width_relative_to_timber2_in_joint=inches(scalar(3, 2)))
CUBIC_INCH = float(inches(1)) ** 3
cut = cut_practice_stacked_mortise_and_tenon_joint_with_house_lap_on_plane_aligned_timbers


def cut_cog(arrangement, top_timber_mouth_width=inches(3), **options):
    return cut_practice_stacked_mortise_and_tenon_joint_with_cog_lap_on_face_aligned_timbers(
        arrangement, top_timber_mouth_width, **options)


def stack(housing=inches(2), end=TimberEnd.TOP, lean=scalar(0), post_width=create_v3(1, 0, 0), rough=scalar(0)):
    """A 6x6 post whose end is at the origin, a 6x6 beam on it along X, and a 4x6 beam along Y, housed
    `housing` deep. The post leans by `lean` along the bottom beam, and the top beam turns with it.
    Every timber's real sides stand `rough` outside its nominal ones."""
    up = create_v3(0, 0, 1)
    out = create_v3(sin(lean), 0, cos(lean))
    top_width = create_v3(cos(lean), 0, -sin(lean))

    def member(name, size, position, direction, width):
        half = (create_v2(size[0] / 2 + rough, size[0] / 2 + rough), create_v2(size[1] / 2 + rough, size[1] / 2 + rough))
        timber = create_timber(length=LENGTH, size=size, bottom_position=position, length_direction=direction,
                               width_direction=width, ticket=name)
        return replace(timber, rough_half_sizes=half) if rough else timber

    post_length_direction = out if end == TimberEnd.TOP else -out
    return CrossCapJointTimberArrangement(
        post_timber=member("post", create_v2(inches(6), inches(6)),
                           -out * LENGTH if end == TimberEnd.TOP else create_v3(0, 0, 0),
                           post_length_direction, top_width if lean else post_width),
        post_timber_end=end,
        cross_timber_1=member("bottom", create_v2(inches(6), inches(6)),
                              create_v3(-LENGTH / 2, 0, inches(3)), create_v3(1, 0, 0), up),
        cross_timber_2=member("top", create_v2(inches(4), inches(6)),
                              out * (inches(9) - housing) - create_v3(0, LENGTH / 2, 0), create_v3(0, 1, 0), top_width))


def solids(joint):
    """Each timber's cut body as a manifold in world space, by name."""
    found = {}
    for cut_timber in Frame.from_joints([joint]).cut_timbers:
        mesh = _cut_timber_to_trimesh(cut_timber, RenderMode.FULL_CUTS)
        found[cut_timber.timber.ticket.path] = Manifold(Mesh64(
            vert_properties=np.array(mesh.vertices, dtype=np.float64, order="C"),
            tri_verts=np.array(mesh.faces, dtype=np.uint64, order="C")))
    return found


def volumes(bodies):
    return {name: body.volume() / CUBIC_INCH for name, body in bodies.items()}


def holder_at(joint):
    """Return a function giving the names of the timbers with wood at a point, in world inches."""
    bodies = {c.timber.ticket.path: (c.timber, c.render_timber_with_cuts_csg_local()) for c in Frame.from_joints([joint]).cut_timbers}

    def holders(x, y, z):
        point = create_v3(inches(x), inches(y), inches(z))
        return {name for name, (timber, csg) in bodies.items() if csg.contains_point(timber.transform.global_to_local(point))}

    return holders


def assert_nothing_overlaps(bodies):
    for (one, a), (other, b) in combinations(bodies.items(), 2):
        assert abs((a ^ b).volume()) < CUBIC_INCH / 1000, f"{one} overlaps {other}"


@pytest.mark.parametrize("end", list(TimberEnd))
@pytest.mark.parametrize("post_width", [create_v3(1, 0, 0), create_v3(0, 1, 0), create_v3(-1, 0, 0)])
def test_post_steps_in_at_each_timber(end, post_width):
    joint = cut(stack(end=end, post_width=post_width), **TENONS)
    assert {c.timber.ticket.path for c in joint.cuttings.values()} == {"post", "bottom", "top"}
    assert not joint.jointAccessories
    holders = holder_at(joint)

    # Inside both tenons, in the bottom tenon's width and height only, and outside both.
    for z, beam in ((1, "bottom"), (3.5, "bottom"), (4.5, "top"), (9.5, "top")):
        assert holders(0.9, 0.7, z) == {"post"}
        assert holders(1.4, 0, z) == ({"post"} if beam == "bottom" else {beam})
        assert holders(0, 0.9, z) == ({"post"} if beam == "bottom" else {beam})
        assert holders(1.6, 1.1, z) == {beam}
    assert holders(2.9, 2.9, -0.1) == {"post"}
    assert holders(0, 0, 10.1) == set()
    # The bottom timber stands either side of the top one, up to its own top.
    assert holders(1.9, 0, 5.5) == {"top"}
    assert holders(2.1, 0, 5.5) == {"bottom"}


@pytest.mark.parametrize("lean", [scalar(0), degrees(10), degrees(-10)], ids=["square", "leaning", "leaning_back"])
@pytest.mark.parametrize("rough", [scalar(0), inches(scalar(1, 4))], ids=["perfect", "rough"])
def test_timbers_fit_without_overlapping(lean, rough):
    bodies = solids(cut(stack(lean=lean, rough=rough), **TENONS))
    assert_nothing_overlaps(bodies)
    for name, body in bodies.items():
        assert len(body.decompose()) == 1, name


def test_wood_removed_matches_the_housing_and_mortises():
    assert volumes(solids(cut(stack(), **TENONS))) == pytest.approx({
        "bottom": 6 * 6 * 30 - 6 * 4 * 2 - 3 * 2 * 4,
        "top": 4 * 6 * 30 - 2 * 1.5 * 6,
        "post": 6 * 6 * 30 + 3 * 2 * 4 + 2 * 1.5 * 6})


def test_stopped_top_tenon():
    bodies = solids(cut(stack(), **TENONS, top_tenon_length=inches(3), top_mortise_depth=inches(4)))
    assert_nothing_overlaps(bodies)
    assert bodies["post"].bounding_box()[5] == pytest.approx(float(inches(7)))
    assert bodies["top"].volume() / CUBIC_INCH == pytest.approx(4 * 6 * 30 - 2 * 1.5 * 4)


@pytest.mark.parametrize("cutter, top_lift", [(cut, 6), (cut_cog, 6)], ids=["house", "cog"])
def test_timbers_lift_off_one_at_a_time(cutter, top_lift):
    frame = Frame.from_joints([cutter(stack(), **TENONS)])
    frame = frame.with_assembly_beta([AssemblyStage(name, members=frame.timbers_matching(name)) for name in ("top", "bottom")])
    solution = solve_frame_assembly(frame)
    assert solution is not None and not solution.problems
    names = {c.timber.ticket.kumiki_id: c.timber.ticket.path for c in frame.cut_timbers}
    moves = [(names[m.member_key], [float(v) for v in m.direction]) for step in solution.steps for m in step.movements]
    assert moves == [("top", pytest.approx([0, 0, 1])), ("bottom", pytest.approx([0, 0, 1]))]
    distances = [float(m.distance) for step in solution.steps for m in step.movements]
    assert distances[0] >= float(inches(top_lift)) - 1e-9 and distances[1] >= float(inches(10)) - 1e-9


def test_rejects_timbers_that_do_not_stack():
    good = stack()
    with pytest.raises(KumikiArrangementError, match="nearer the post"):
        cut(replace(good, cross_timber_1=good.cross_timber_2, cross_timber_2=good.cross_timber_1), **TENONS)
    with pytest.raises(KumikiArrangementError, match="cross_timber_1 and cross_timber_2 don't intersect"):
        cut(stack(housing=scalar(0)), **TENONS)
    twisted = replace(good.post_timber, transform=Transform(
        position=good.post_timber.transform.position,
        orientation=Orientation.from_z_and_x(create_v3(0, 0, 1), create_v3(cos(degrees(30)), sin(degrees(30)), 0))))
    with pytest.raises(KumikiArrangementError, match="plane-aligned"):
        cut(replace(good, post_timber=twisted), **TENONS)
    with pytest.raises(AssertionError, match="within the bottom tenon"):
        cut(good, **{**TENONS, "top_tenon_height_relative_to_timber2_in_joint": inches(4)})


@pytest.mark.parametrize("cutter", [cut, cut_cog], ids=["house", "cog"])
def test_top_tenon_carries_the_bottom_ones_height_straight_up_by_default(cutter):
    sizes = {name: size for name, size in TENONS.items() if name != "top_tenon_width_relative_to_timber2_in_joint"}
    holders = holder_at(cutter(stack(), **sizes))
    # The tenon stays 2" across the bottom beam all the way up, and narrows from 3" to 2" along it.
    for z, beam in ((2, "bottom"), (8, "top")):
        assert holders(0, 0.99, z) == {"post"} and holders(0, 1.01, z) == {beam}
    assert holders(0.99, 0, 8) == {"post"} and holders(1.01, 0, 8) == {"top"}
    del sizes["top_tenon_height_relative_to_timber2_in_joint"]
    with pytest.raises(TypeError, match="top_tenon_height"):
        cutter(stack(), **sizes)


@pytest.mark.parametrize("cutter, mouth", [(cut, {}), (cut_cog, dict(top_timber_mouth_width=inches(4)))], ids=["house", "cog"])
def test_tenon_positions_are_in_the_posts_axes(cutter, mouth):
    # The post's RIGHT faces world +Y, and its FRONT world -X.
    joint = cutter(stack(post_width=create_v3(0, 1, 0)), **TENONS, **mouth,
                   bottom_tenon_position=create_v2(inches(scalar(1, 2)), inches(-1)),
                   top_tenon_position_relative_to_bottom_tenon_position=create_v2(inches(scalar(1, 4)), inches(scalar(1, 2))))
    assert_nothing_overlaps(solids(joint))
    holders = holder_at(joint)
    # The bottom tenon spans x -0.5..2.5 and y -0.5..1.5, and the top one x -0.5..1.5 and y 0..1.5.
    for x, y, inside in ((-0.4, 0.5, True), (-0.6, 0.5, False), (2.4, 0.5, True), (2.6, 0.5, False),
                         (1, -0.4, True), (1, -0.6, False), (1, 1.4, True), (1, 1.6, False)):
        assert holders(x, y, 2) == ({"post"} if inside else {"bottom"}), (x, y)
    for x, y, inside in ((-0.4, 0.5, True), (-0.6, 0.5, False), (1.4, 0.5, True), (1.6, 0.5, False),
                         (1, 0.1, True), (1, -0.1, False), (1, 1.4, True), (1, 1.6, False)):
        assert holders(x, y, 8) == ({"post"} if inside else {"top"}), (x, y)


@pytest.mark.parametrize("cutter", [cut, cut_cog], ids=["house", "cog"])
def test_top_tenon_may_not_slide_off_the_bottom_one(cutter):
    def shifted(x, y):
        return cutter(stack(), **TENONS, top_tenon_position_relative_to_bottom_tenon_position=create_v2(inches(x), inches(y)))

    shifted(0.5, -0.25)
    for x, y in ((0.6, 0), (0, -0.3)):
        with pytest.raises(AssertionError, match="within the bottom tenon"):
            shifted(x, y)


@pytest.mark.parametrize("end", list(TimberEnd))
def test_cog_fills_the_mouth_and_the_tenon_steps_in_at_its_top(end):
    joint = cut_cog(stack(end=end), **TENONS)
    assert not joint.jointAccessories
    holders = holder_at(joint)
    # Up the middle of the post, the tenon keeps its full width through the cog, up to the bottom timber's top.
    for z in (1, 3.5, 4.5, 5.9):
        assert holders(1.4, 0.9, z) == {"post"}
    assert holders(1.4, 0.5, 6.1) == {"top"} and holders(0.9, 0.7, 6.1) == {"post"}
    # Either side of the cog, the top timber sits down into the bottom one.
    assert holders(1.7, 1.4, 4.1) == {"bottom"} and holders(1.7, 1.6, 4.1) == {"top"}
    assert holders(1.7, 1.6, 3.9) == {"bottom"} and holders(1.7, 2.9, 5.9) == {"top"}


@pytest.mark.parametrize("rough", [scalar(0), inches(scalar(1, 4))], ids=["perfect", "rough"])
@pytest.mark.parametrize("end", list(TimberEnd))
def test_cogged_timbers_fit_without_overlapping(end, rough):
    bodies = solids(cut_cog(stack(end=end, rough=rough), **TENONS))
    assert_nothing_overlaps(bodies)
    assert all(len(body.decompose()) == 1 for body in bodies.values())
    if not rough:
        assert volumes(bodies) == pytest.approx({
            "bottom": 6 * 6 * 30 - 3 * 2 * 6 - 2 * 4 * 2 * 1.5,
            "top": 4 * 6 * 30 - 4 * 3 * 2 - 2 * 1.5 * 4,
            "post": 6 * 6 * 30 + 3 * 2 * 6 + 2 * 1.5 * 4})


def test_cog_rejects_what_does_not_fit():
    with pytest.raises(AssertionError, match="inside the cog"):
        cut_cog(stack(), **{**TENONS, "bottom_tenon_height_relative_to_timber1_in_joint": inches(3)})
    with pytest.raises(AssertionError, match="inside the cog"):
        cut_cog(stack(), **TENONS, bottom_tenon_position=create_v2(0, inches(1)))
    with pytest.raises(KumikiArrangementError, match="face-aligned|orthogonal"):
        cut_cog(stack(lean=degrees(10)), **TENONS)
    with pytest.raises(AssertionError, match="wood above"):
        thin = replace(stack().cross_timber_2, size=create_v2(inches(4), inches(2)),
                       transform=Transform(position=create_v3(0, -LENGTH / 2, inches(5)),
                                           orientation=stack().cross_timber_2.transform.orientation))
        cut_cog(replace(stack(), cross_timber_2=thin), **TENONS)


@pytest.mark.parametrize("cutter", [
    cut_basic_practice_stacked_mortise_and_tenon_joint_with_house_lap_on_plane_aligned_timbers,
    cut_basic_practice_stacked_mortise_and_tenon_joint_with_cog_lap_on_face_aligned_timbers], ids=["house", "cog"])
def test_basic_sizes_come_from_the_timbers(cutter):
    joint = cutter(stack())
    assert_nothing_overlaps(solids(joint))
    holders = holder_at(joint)
    # Bottom tenon 3" along the bottom beam by 2" across; top tenon 4/3" by 1-1/2".
    assert holders(1.49, 0.99, 2) == {"post"} and holders(1.51, 0, 2) == {"bottom"} and holders(0, 1.01, 2) == {"bottom"}
    assert holders(0.66, 0.74, 9.9) == {"post"} and holders(0.67, 0, 9.9) == {"top"} and holders(0, 0.76, 9.9) == {"top"}


def test_cross_timbers_need_not_be_plane_aligned_with_each_other():
    leaning = stack(lean=degrees(10))
    assert not are_timbers_plane_aligned(leaning.cross_timber_1, leaning.cross_timber_2)
    assert leaning.check_cross_timbers_plane_aligned_with_post() is None
