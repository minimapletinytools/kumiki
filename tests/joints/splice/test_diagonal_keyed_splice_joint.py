"""
Tests for cut_practice_blind_stub_tenoned_diagonal_keyed_splice_joint_on_aligned_timbers
"""

import pytest
from kumiki import *

W, H = inches(4), inches(6)
LAP, D = inches(10), inches(1)
TENON_W, TENON_INSET = inches(1, 2), inches(1, 2)
KEY = create_v2(inches(1), inches(1, 2))


def _timbers(timber1_end: TimberEnd):
    """Return two 4x6 timbers along +X overlapping by 20", joined at timber1's `timber1_end`."""
    length = inches(30)
    if timber1_end == TimberEnd.TOP:
        timber1 = create_timber(length=length, size=create_v2(W, H), bottom_position=create_v3(-length + inches(4), 0, 0),
                                length_direction=create_v3(1, 0, 0), width_direction=create_v3(0, 1, 0), ticket="timber1")
    else:
        timber1 = create_timber(length=length, size=create_v2(W, H), bottom_position=create_v3(inches(4), 0, 0),
                                length_direction=create_v3(-1, 0, 0), width_direction=create_v3(0, -1, 0), ticket="timber1")
    timber2 = create_timber(length=length, size=create_v2(W, H), bottom_position=create_v3(-inches(16), 0, 0),
                            length_direction=create_v3(1, 0, 0), width_direction=create_v3(0, 1, 0), ticket="timber2")
    return timber1, timber2


def _arrangement(timber1, timber2, timber1_end=TimberEnd.TOP, front=TimberLongFace.FRONT, top=TimberLongFace.LEFT):
    return SpliceJointTimberArrangement(
        timber1=timber1, timber2=timber2, timber1_end=timber1_end, timber2_end=TimberEnd.BOTTOM,
        front_face_on_timber1=front, top_face_on_timber1=top,
    )


def _cut(timber1_end=TimberEnd.TOP, front=TimberLongFace.FRONT, top=TimberLongFace.LEFT, center=LAP / 2 + D):
    timber1, timber2 = _timbers(timber1_end)
    joint = cut_practice_blind_stub_tenoned_diagonal_keyed_splice_joint_on_aligned_timbers(
        _arrangement(timber1, timber2, timber1_end, front, top), LAP, KEY, TENON_W, D, TENON_INSET,
        joint_center_relative_to_timber1_end=center,
    )
    return timber1, timber2, joint


def _solids(timber1, timber2, joint):
    """Return (in_timber1, in_timber2) tests taking (u, x, y): u toward timber1's end from it, (x, y) timber1-local."""
    csgs = [
        CutTimber(t, cuts=[joint.cuttings[t.ticket.path]]).render_timber_with_cuts_csg_local()
        for t in (timber1, timber2)
    ]
    end_dir = timber1.get_face_direction_global(TimberEnd.TOP)
    end = timber1.get_bottom_position_global() + end_dir * timber1.length
    if joint.cuttings[timber1.ticket.path].get_maybe_bottom_end_cut() is not None:
        end_dir = -end_dir
        end = timber1.get_bottom_position_global()

    def point(u, x, y):
        return end + end_dir * u + timber1.get_width_direction_global() * x + timber1.get_height_direction_global() * y

    def in_timber(i):
        timber = (timber1, timber2)[i]
        return lambda u, x, y: csgs[i].contains_point(timber.transform.global_to_local(point(u, x, y)))

    return in_timber(0), in_timber(1)


@pytest.mark.parametrize("timber1_end", [TimberEnd.TOP, TimberEnd.BOTTOM])
def test_halves_tenons_mortises_and_key(timber1_end):
    """Each timber keeps its half over the lap, its L tenon past it, and a mortise for the other's tenon."""
    timber1, timber2, joint = _cut(timber1_end)
    in1, in2 = _solids(timber1, timber2, joint)
    # Front FRONT, top LEFT: timber1 keeps the (-x, +y) corner, timber2 (+x, -y).
    near1 = (-W / 2 + inches(1, 4), H / 2 - inches(1, 4))
    near2 = (W / 2 - inches(1, 4), -H / 2 + inches(1, 4))

    lap_u = -D - inches(2)
    assert in1(lap_u, *near1) and not in1(lap_u, *near2)
    assert in2(lap_u, *near2) and not in2(lap_u, *near1)

    # timber1's tenon, u in [-D, 0]: a leg 3/4" in from the -x face.
    tenon_u = -D / 2
    on_leg = (-W / 2 + inches(3, 4), scalar(0))
    outside_leg = (-W / 2 + inches(1, 4), scalar(0))
    assert in1(tenon_u, *on_leg) and not in2(tenon_u, *on_leg)
    assert not in1(tenon_u, *outside_leg) and in2(tenon_u, *outside_leg)
    assert not in1(tenon_u, *near2) and in2(tenon_u, *near2)
    assert not in1(inches(1, 2), *on_leg)

    # timber2's tenon, u in [-2D - LAP, -D - LAP], mirrors it.
    tenon2_u = -D - LAP - D / 2
    on_leg2 = (W / 2 - inches(3, 4), scalar(0))
    assert in2(tenon2_u, *on_leg2) and not in1(tenon2_u, *on_leg2)
    assert not in2(tenon2_u - D, *on_leg2)

    # The key slot crosses the split plane at the middle of the lap.
    key_u = -D - LAP / 2
    assert not in1(key_u, scalar(0), scalar(0)) and not in2(key_u, scalar(0), scalar(0))
    assert in1(key_u + KEY[0], *near1) and in2(key_u + KEY[0], *near2)

    key = joint.jointAccessories["key"]
    assert isinstance(key, CSGAccessory)


def test_front_and_top_swapped_give_the_same_joint():
    """Which of the two faces is front and which is top doesn't change the halves."""
    a = _cut(front=TimberLongFace.FRONT, top=TimberLongFace.LEFT)
    b = _cut(front=TimberLongFace.LEFT, top=TimberLongFace.FRONT)
    in_a = _solids(*a)
    in_b = _solids(*b)
    for u in (-D / 2, -D - inches(3), -D - LAP - D / 2):
        for x, y in ((-inches(1), inches(2)), (inches(1), -inches(2)), (-inches(3, 2), scalar(0))):
            assert in_a[0](u, x, y) == in_b[0](u, x, y)
            assert in_a[1](u, x, y) == in_b[1](u, x, y)


def test_front_and_top_faces_pick_timber1_half():
    """timber1 keeps the half whose outside is its front and top faces."""
    timber1, timber2, joint = _cut(front=TimberLongFace.BACK, top=TimberLongFace.RIGHT)
    in1, _ = _solids(timber1, timber2, joint)
    assert in1(-D - inches(2), W / 2 - inches(1, 4), -H / 2 + inches(1, 4))
    assert not in1(-D - inches(2), -W / 2 + inches(1, 4), H / 2 - inches(1, 4))


def test_parameter_validation():
    timber1, timber2 = _timbers(TimberEnd.TOP)
    arrangement = _arrangement(timber1, timber2)
    cut = cut_practice_blind_stub_tenoned_diagonal_keyed_splice_joint_on_aligned_timbers
    with pytest.raises(ValueError):
        cut(arrangement, LAP, KEY, inches(2), D, inches(1))
    with pytest.raises(ValueError):
        cut(arrangement, LAP, create_v2(LAP, inches(1, 2)), TENON_W, D, TENON_INSET)
    with pytest.raises(ValueError):
        cut(arrangement, LAP, KEY, TENON_W, scalar(0), TENON_INSET)
    for front, top in ((TimberLongFace.FRONT, TimberLongFace.BACK), (TimberLongFace.FRONT, TimberLongFace.FRONT), (TimberLongFace.FRONT, None)):
        with pytest.raises(ValueError):
            cut(_arrangement(timber1, timber2, front=front, top=top), LAP, KEY, TENON_W, D, TENON_INSET)


def test_key_symmetric_stickout():
    """The key reaches past each diagonal edge by key_symmetric_stickout."""
    timber1, timber2 = _timbers(TimberEnd.TOP)
    stickout = inches(1)
    joint = cut_practice_blind_stub_tenoned_diagonal_keyed_splice_joint_on_aligned_timbers(
        _arrangement(timber1, timber2), LAP, KEY, TENON_W, D, TENON_INSET, key_symmetric_stickout=stickout,
    )
    key = joint.jointAccessories["key"]
    assert isinstance(key, CSGAccessory)
    prism = key.positive_csg
    assert isinstance(prism, RectangularPrism)
    half_diagonal = sqrt(W * W + H * H) / 2
    assert safe_equality_test(prism.end_distance, half_diagonal + stickout)
    assert safe_equality_test(prism.start_distance, -half_diagonal - stickout)
    with pytest.raises(ValueError):
        cut_practice_blind_stub_tenoned_diagonal_keyed_splice_joint_on_aligned_timbers(
            _arrangement(timber1, timber2), LAP, KEY, TENON_W, D, TENON_INSET, key_symmetric_stickout=-stickout,
        )


def test_print_clearance_moves_one_side_of_each_contact():
    """Mortises, shoulders and key slots clear on both timbers; the split face on timber1 only."""
    import warnings
    from kumiki.blueprint import _cut_timber_to_trimesh
    from kumiki.csg.feature_extent import timber_reach
    from kumiki.csg.print_clearance import apply_print_clearance
    timber1, timber2, joint = _cut()
    clearance = inches(1, 32)

    def cleared(timber):
        local = CutTimber.from_joints(timber, [joint]).render_timber_with_cuts_csg_local()
        return apply_print_clearance(local, clearance, create_v3(0, 0, timber.length / 2), timber_reach(timber))

    end_dir = timber1.get_length_direction_global()
    end = timber1.get_bottom_position_global() + end_dir * timber1.length
    x_dir, y_dir = timber1.get_width_direction_global(), timber1.get_height_direction_global()
    n = (x_dir * -H + y_dir * W) / sqrt(W * W + H * H)  # across the split plane, toward timber1's half

    def cleared_contains(timber, csg, u, offset):
        return csg.contains_point(timber.transform.global_to_local(end + end_dir * u + n * offset))

    lap_u = -D - inches(2)
    csg1, csg2 = cleared(timber1), cleared(timber2)
    # The split face: timber1's moves back, timber2's stays.
    assert not cleared_contains(timber1, csg1, lap_u, clearance / 2)
    assert cleared_contains(timber1, csg1, lap_u, clearance * 2)
    assert cleared_contains(timber2, csg2, lap_u, -clearance / 2)
    # Each timber's shoulder moves back from the other's half end.
    shoulder2_u = -D + clearance / 2   # just past timber2's shoulder, on timber1's side
    assert not cleared_contains(timber2, csg2, shoulder2_u, inches(1))
    assert cleared_contains(timber2, csg2, shoulder2_u + clearance * 2, inches(1))
    shoulder1_u = -D - LAP - clearance / 2
    assert not cleared_contains(timber1, csg1, shoulder1_u, -inches(1))
    assert cleared_contains(timber1, csg1, shoulder1_u - clearance * 2, -inches(1))

    for timber in (timber1, timber2):
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            plain = _cut_timber_to_trimesh(CutTimber.from_joints(timber, [joint]), local=True)
            loose = _cut_timber_to_trimesh(CutTimber.from_joints(timber, [joint]), local=True, clearance=clearance)
        assert loose.volume < plain.volume
        assert loose.is_watertight and len(loose.split(only_watertight=False)) == 1


def test_joint_center_moves_the_joint_in():
    """The middle of the lap sits that far in from timber1's end, and timber1 is cut at its tenon tip."""
    back = inches(2)
    timber1, timber2, joint = _cut(center=LAP / 2 + D + back)
    in1, in2 = _solids(timber1, timber2, joint)
    on_leg = (-W / 2 + inches(3, 4), scalar(0))
    # u is measured from timber1's original end here.
    assert in1(-back - D / 2, *on_leg) and not in2(-back - D / 2, *on_leg)
    assert not in1(-back / 2, *on_leg)
    assert in2(-back / 2, *on_leg)


@pytest.mark.parametrize("timber1_end", [TimberEnd.TOP, TimberEnd.BOTTOM])
def test_key_leaves_then_timbers_slide_tenon_depth_then_part_either_of_two_ways(timber1_end):
    """Each step clears, and the timbers cannot part across their length before the slide is done."""
    import numpy as np
    from manifold3d import Manifold, Mesh64
    from kumiki.assembly import StatedAssembly
    from kumiki.csg.triangles import triangulate_cutcsg
    from kumiki.blueprint import _cut_timber_to_trimesh

    def solid(mesh):
        return Manifold(Mesh64(vert_properties=np.array(mesh.vertices, dtype=np.float64, order="C"),
                               tri_verts=np.array(mesh.faces, dtype=np.uint64, order="C")))

    def vector(v):
        return np.array(v, dtype=float).ravel()

    timber1, timber2, joint = _cut(timber1_end)
    solution = solve_frame_assembly(Frame.from_joints([joint]).with_assembly_beta())
    assert solution is not None and not solution.problems

    assembly = joint.assembly
    assert isinstance(assembly, StatedAssembly)
    to_global = np.array(timber1.transform.orientation.matrix, dtype=float).reshape(3, 3)

    def travel(step):
        return to_global @ vector(step.motion.axis_direction) * float(step.motion.slide)

    (key_out,) = assembly.states[assembly.start_state]
    (slide,) = assembly.states[key_out.to]
    ways = assembly.states[slide.to]
    assert key_out.mover == "key" and key_out.leaves
    assert slide.mover == timber2.ticket.path and not slide.leaves
    assert travel(slide) == pytest.approx(vector(timber1.get_face_direction_global(timber1_end)) * float(D))
    assert len(ways) == 2 and all(step.leaves for step in ways)
    outward = [vector(timber1.get_face_direction_global(face)) for face in (TimberLongFace.FRONT, TimberLongFace.LEFT)]
    for step, out in zip(ways, outward):
        assert vector(to_global @ vector(step.motion.axis_direction)) == pytest.approx(-out)

    still, goes = [solid(_cut_timber_to_trimesh(CutTimber.from_joints(t, [joint]))) for t in (timber1, timber2)]
    key = joint.jointAccessories["key"]
    assert isinstance(key, CSGAccessory)
    key_mesh = triangulate_cutcsg(key.positive_csg).mesh.copy()
    matrix = np.eye(4)
    matrix[:3, :3] = np.array(key.transform.orientation.matrix, dtype=float).reshape(3, 3)
    matrix[:3, 3] = vector(key.transform.position)
    key_solid = solid(key_mesh.apply_transform(matrix))

    def overlap(a, b, by):
        return max(abs((a ^ b.translate(list(by * beat / 12))).volume()) for beat in range(13))

    sliver = 100e-9
    assert overlap(still + goes, key_solid, travel(key_out)) < sliver
    assert overlap(still, goes, travel(slide)) < sliver
    # The key locks the slide.
    assert overlap(key_solid, goes, travel(slide)) > sliver
    for step in ways:
        assert overlap(still, goes.translate(list(travel(slide) * 0.9)), travel(step)) > sliver
        assert overlap(still, goes.translate(list(travel(slide))), travel(step)) < sliver


@pytest.mark.parametrize("local", [True, False])
@pytest.mark.parametrize("clearance", [None, inches(1, 32)])
def test_no_skin_is_left_across_the_tenon_base(local, clearance):
    """At each tenon's base the half's end faces out and nothing faces back into the lap."""
    import numpy as np
    from kumiki.blueprint import _cut_timber_to_trimesh
    from patterns.splice.diagonal_keyed_splice_joint_patterns import create_diagonal_keyed_splice_example

    frame = create_diagonal_keyed_splice_example()
    depth = 0.0254
    for index, cut in enumerate(frame.cut_timbers):
        mesh = _cut_timber_to_trimesh(cut, local=local, clearance=clearance)
        axis = np.array([0.0, 0.0, 1.0]) if local else np.array(cut.timber.get_length_direction_global(), dtype=float).ravel()
        outward = axis if index == 0 else -axis
        reach = mesh.vertices @ outward
        base = reach.max() - depth
        on_base = np.abs(mesh.triangles_center @ outward - base) < 1e-6
        facing = mesh.face_normals @ outward
        assert mesh.area_faces[on_base & (facing > 0.999)].sum() > 0
        # Clearance moves the split face but not the tenon, a step as wide as the clearance.
        step = float(clearance or 0) * 4 * 0.0254 * np.sqrt(2)
        assert mesh.area_faces[on_base & (facing < -0.999)].sum() < step + 1e-9
        half_end = (4 * 4 / 2 - 2.5) * 0.0254 ** 2
        if clearance is None:
            assert mesh.area_faces[on_base & (facing > 0.999)].sum() == pytest.approx(half_end, rel=1e-3)
