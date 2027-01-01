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
    bottom_tenon_width_relative_to_joint=inches(3), bottom_tenon_height_relative_to_joint=inches(2),
    top_tenon_width_relative_to_joint=inches(2), top_tenon_height_relative_to_joint=inches(scalar(3, 2)))
CUBIC_INCH = float(inches(1)) ** 3
cut = cut_practice_stacked_mortise_and_tenon_joint_with_house_lap_on_plane_aligned_timbers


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


def assert_nothing_overlaps(bodies):
    for (one, a), (other, b) in combinations(bodies.items(), 2):
        assert abs((a ^ b).volume()) < CUBIC_INCH / 1000, f"{one} overlaps {other}"


@pytest.mark.parametrize("end", list(TimberEnd))
@pytest.mark.parametrize("post_width", [create_v3(1, 0, 0), create_v3(0, 1, 0), create_v3(-1, 0, 0)])
def test_post_steps_in_at_each_timber(end, post_width):
    joint = cut(stack(end=end, post_width=post_width), **TENONS)
    bodies = {c.timber.ticket.path: c for c in Frame.from_joints([joint]).cut_timbers}
    assert set(bodies) == {"post", "bottom", "top"}
    assert not joint.jointAccessories

    def holders(x, y, z):
        point = create_v3(inches(x), inches(y), inches(z))
        return {name for name, body in bodies.items()
                if body.render_timber_with_cuts_csg_local().contains_point(body.timber.transform.global_to_local(point))}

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
    bodies = solids(cut(stack(), **TENONS))
    volumes = {name: body.volume() / CUBIC_INCH for name, body in bodies.items()}
    assert volumes["bottom"] == pytest.approx(6 * 6 * 30 - 6 * 4 * 2 - 3 * 2 * 4)
    assert volumes["top"] == pytest.approx(4 * 6 * 30 - 2 * 1.5 * 6)
    assert volumes["post"] == pytest.approx(6 * 6 * 30 + 3 * 2 * 4 + 2 * 1.5 * 6)


def test_stopped_top_tenon():
    bodies = solids(cut(stack(), **TENONS, top_tenon_length=inches(3), top_mortise_depth=inches(4)))
    assert_nothing_overlaps(bodies)
    assert bodies["post"].bounding_box()[5] == pytest.approx(float(inches(7)))
    assert bodies["top"].volume() / CUBIC_INCH == pytest.approx(4 * 6 * 30 - 2 * 1.5 * 4)


def test_timbers_lift_off_one_at_a_time():
    frame = Frame.from_joints([cut(stack(), **TENONS)])
    frame = frame.with_assembly_beta([AssemblyStage(name, members=frame.timbers_matching(name)) for name in ("top", "bottom")])
    solution = solve_frame_assembly(frame)
    assert solution is not None and not solution.problems
    names = {c.timber.ticket.kumiki_id: c.timber.ticket.path for c in frame.cut_timbers}
    moves = [(names[m.member_key], [float(v) for v in m.direction]) for step in solution.steps for m in step.movements]
    assert moves == [("top", pytest.approx([0, 0, 1])), ("bottom", pytest.approx([0, 0, 1]))]
    distances = [float(m.distance) for step in solution.steps for m in step.movements]
    assert distances[0] >= float(inches(6)) - 1e-9 and distances[1] >= float(inches(10)) - 1e-9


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
    with pytest.raises(AssertionError, match="larger"):
        cut(good, **{**TENONS, "top_tenon_width_relative_to_joint": inches(4)})
