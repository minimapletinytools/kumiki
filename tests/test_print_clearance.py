"""Print clearance: marked faces move back on export, faces blended into the body stay put."""

import math
import warnings

import numpy as np
import pytest

from kumiki import create_v2, create_v3
from kumiki.csg.cutcsg import (ConvexPolygonExtrusion, CSGParity, Cylinder, Difference, HalfSpace, Intersection,
                               RectangularPrism, SolidUnion)
from kumiki.csg.print_clearance import apply_print_clearance, print_clearance_plan, with_print_clearance
from kumiki.csg.triangles import triangulate_cutcsg
from kumiki.rule import Orientation, Transform

C = 0.01
NEAR = create_v3(0, 0, 0.5)
REACH = 20.0


def box(low, high, **kwargs):
    """An axis-aligned box from corner `low` to corner `high`."""
    (x0, y0, z0), (x1, y1, z1) = low, high
    return RectangularPrism(size=create_v2(x1 - x0, y1 - y0),
                            transform=Transform(position=create_v3((x0 + x1) / 2, (y0 + y1) / 2, 0), orientation=Orientation()),
                            start_distance=z0, end_distance=z1, **kwargs)


def mesh(csg):
    return triangulate_cutcsg(csg).mesh


def cleared(csg, clearance=C):
    return apply_print_clearance(csg, clearance, NEAR, REACH)


@pytest.mark.parametrize("face, axis, end", [
    ("cap.0", 2, 0), ("cap.1", 2, 1),
    ("side.0", 0, 1), ("side.1", 1, 1), ("side.2", 0, 0), ("side.3", 1, 0),
])
def test_a_prism_face_moves_out_by_the_clearance_and_no_other_does(face, axis, end):
    prism = box((0, 0, 0), (1, 2, 3))
    hole = Difference(base=box((-1, -1, -1), (2, 3, 4)), subtract=[with_print_clearance(prism, face)])
    before, after = mesh(hole), mesh(cleared(hole))
    # The hole grows: its own bounds are the inner faces; compare the volume and which face moved.
    assert before.volume - after.volume == pytest.approx({0: 6, 1: 3, 2: 2}[axis] * C, rel=1e-6)
    expected = mesh(Difference(base=box((-1, -1, -1), (2, 3, 4)),
                               subtract=[box(*_grown(((0, 0, 0), (1, 2, 3)), axis, end, C))]))
    assert after.volume == pytest.approx(expected.volume, rel=1e-9)
    assert np.allclose(sorted(map(tuple, np.round(after.vertices, 9))), sorted(map(tuple, np.round(expected.vertices, 9))))


def _grown(corners, axis, end, amount):
    low, high = [list(corner) for corner in corners]
    if end:
        high[axis] += amount
    else:
        low[axis] -= amount
    return tuple(low), tuple(high)


def test_a_solid_shape_marked_shrinks():
    solid = with_print_clearance(box((0, 0, 0), (1, 1, 1)))
    assert mesh(cleared(solid)).volume == pytest.approx((1 - 2 * C) ** 3, rel=1e-9)


def test_a_mortise_grows_but_its_mouth_past_the_timber_does_not_matter():
    timber = box((-1, -1, 0), (1, 1, 2))
    waste = with_print_clearance(box((-0.2, -0.3, 1.5), (0.2, 0.3, 2.5)))  # runs out through the top
    mortised = Difference(base=timber, subtract=[waste])
    plan = {face.feature.name: face for face in print_clearance_plan(mortised, C, NEAR, REACH)}
    assert not plan["cap.1"].moved  # outside the timber: nothing there to clear
    assert plan["cap.0"].moved and plan["side.0"].moved
    hole = (0.4 + 2 * C) * (0.6 + 2 * C) * (0.5 + C)
    assert mesh(cleared(mortised)).volume == pytest.approx(8 - hole, rel=1e-6)


def test_faces_two_shapes_share_inside_the_body_stay_and_the_body_stays_one_piece():
    left, right = box((0, 0, 0), (1, 1, 1)), box((1, 0, 0), (2, 1, 1))
    body = with_print_clearance(SolidUnion(children=[left, right]))
    plan = print_clearance_plan(body, C, NEAR, REACH)
    shared = [face for face in plan if face.exposed == 0.0]
    assert len(shared) == 2 and all(not face.moved and face.fused == pytest.approx(1.0) for face in shared)
    result = mesh(cleared(body))
    assert result.volume == pytest.approx((2 - 2 * C) * (1 - 2 * C) ** 2, rel=1e-9)
    assert len(result.split(only_watertight=False)) == 1


def test_a_face_partly_blended_into_another_shape_moves_and_the_blend_is_filled_back():
    base = with_print_clearance(box((0, 0, 0), (2, 1, 1)))
    tower = box((0, 0, 1), (1, 1, 2))  # stands on half of the base's top
    body = SolidUnion(children=[base, tower])
    top = next(face for face in print_clearance_plan(body, C, NEAR, REACH) if face.feature.name == "cap.1")
    assert top.moved and top.exposed == pytest.approx(1.0) and top.fused == pytest.approx(1.0) and top.fill
    result = mesh(cleared(body))
    shrunk = (2 - 2 * C) * (1 - 2 * C) * (1 - 2 * C)
    assert result.volume == pytest.approx(shrunk + 1 * 1 * C + 1, rel=1e-6)
    assert len(result.split(only_watertight=False)) == 1  # the tower is still on the base


def test_marking_only_a_face_buried_in_the_body_is_left_quietly():
    left = with_print_clearance(box((0, 0, 0), (1, 1, 1)), "side.0")  # +x: against the right box
    body = SolidUnion(children=[left, box((1, 0, 0), (2, 1, 1))])
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        result = mesh(cleared(body))
    assert result.volume == pytest.approx(2.0, rel=1e-9)


def test_an_extrusion_side_slides_its_corners_along_the_neighbouring_sides():
    triangle = ConvexPolygonExtrusion(points=[create_v2(0, 0), create_v2(1, 0), create_v2(0, 1)],
                                      transform=Transform.identity(), start_distance=0, end_distance=1)
    hypotenuse = with_print_clearance(triangle, "side.1")
    grown = mesh(cleared(Difference(base=box((-1, -1, -1), (2, 2, 2)), subtract=[hypotenuse])))
    legs = 1 + C * math.sqrt(2)  # the hypotenuse moved out C: each leg longer by C·√2
    assert 27 - grown.volume == pytest.approx(legs * legs / 2, rel=1e-6)


@pytest.mark.parametrize("face", ["cap.0", "cap.1"])
def test_an_extrusion_cap_moves_out_of_it(face):
    square = ConvexPolygonExtrusion(points=[create_v2(0, 0), create_v2(1, 0), create_v2(1, 1), create_v2(0, 1)],
                                    transform=Transform.identity(), start_distance=-0.5, end_distance=0.5)
    assert mesh(cleared(with_print_clearance(square, face))).volume == pytest.approx(1 - C, rel=1e-6)


@pytest.mark.parametrize("face, volume", [
    ("side.0", math.pi * (0.5 + C) ** 2 * 1),  # the barrel
    ("cap.1", math.pi * 0.25 * (1 + C)),
    ("cap.0", math.pi * 0.25 * (1 + C)),
])
def test_a_cylinder_barrel_and_caps_move(face, volume):
    cylinder = Cylinder(axis_direction=create_v3(0, 0, 1), radius=0.5, position=create_v3(0, 0, 0),
                        start_distance=0, end_distance=1)
    bore = Difference(base=box((-1, -1, -1), (1, 1, 2)), subtract=[with_print_clearance(cylinder, face)])
    assert 12 - mesh(cleared(bore)).volume == pytest.approx(volume, rel=2e-2)  # a meshed circle


def test_a_half_space_moves_out_of_its_solid():
    keep_below = HalfSpace(normal=create_v3(0, 0, -1), offset=-0.5)  # z <= 0.5
    slab = Intersection(left=box((0, 0, 0), (1, 1, 1)), right=with_print_clearance(keep_below))
    assert mesh(cleared(slab)).volume == pytest.approx(0.5 - C, rel=1e-6)


def test_a_cut_out_shape_grows_and_a_solid_one_shrinks():
    inner = box((0, 0, 0), (1, 1, 1))
    nested = Difference(base=box((-1, -1, -1), (2, 2, 2)),
                        subtract=[Difference(base=with_print_clearance(box((-0.5, -0.5, -0.5), (1.5, 1.5, 1.5))),
                                             subtract=[inner])])
    grows = {face.grow for face in print_clearance_plan(nested, C, NEAR, REACH)}
    assert grows == {C}


def test_unknown_face_names_are_refused_naming_the_faces_there_are():
    with pytest.raises(ValueError, match="no face side.9.*cap.0"):
        with_print_clearance(box((0, 0, 0), (1, 1, 1)), "side.9")


def test_nothing_marked_is_the_same_tree():
    tree = Difference(base=box((0, 0, 0), (1, 1, 1)), subtract=[box((0.2, 0.2, 0.5), (0.8, 0.8, 2))])
    assert cleared(tree) is tree


def _post_and_beam():
    from kumiki import ButtJointTimberArrangement, TimberEnd, TimberTicket, create_timber, cut_basic_mortise_and_tenon_joint
    post = create_timber(bottom_position=create_v3(0, 0, 0), length=1, size=create_v2(0.1, 0.1),
                         length_direction=create_v3(0, 0, 1), width_direction=create_v3(1, 0, 0), ticket=TimberTicket("post"))
    beam = create_timber(bottom_position=create_v3(0.05, 0, 0.5), length=0.5, size=create_v2(0.1, 0.1),
                         length_direction=create_v3(1, 0, 0), width_direction=create_v3(0, 1, 0), ticket=TimberTicket("beam"))
    joint = cut_basic_mortise_and_tenon_joint(ButtJointTimberArrangement(receiving_timber=post, butt_timber=beam,
                                                                          butt_timber_end=TimberEnd.BOTTOM))
    return post, beam, joint


def _exported(cut, clearance=None, scale=1):
    from kumiki.blueprint import _cut_timber_to_trimesh
    return _cut_timber_to_trimesh(cut, local=True, clearance=clearance, scale=scale)


def test_a_joint_marked_on_its_mortise_timber_exports_a_bigger_mortise_and_leaves_the_tenon():
    from kumiki import CutTimber, MortiseAndTenonFeatures as MT
    post, beam, joint = _post_and_beam()
    marked = with_print_clearance(joint, on=post)
    clearance = 0.0005
    plain, loose = _exported(CutTimber.from_joints(post, [joint])), _exported(CutTimber.from_joints(post, [marked]), clearance)
    taken = plain.volume - loose.volume
    # The mortise's walls and floor each moved back by the clearance: roughly its inner area times it.
    outside = 2 * 0.1 * 0.1 + 4 * 0.1 * 1.0
    inner = plain.area - outside  # the cavity's walls and floor, less its mouth
    assert 0.5 * inner * clearance < taken < 1.5 * inner * clearance
    assert loose.is_watertight and len(loose.split(only_watertight=False)) == 1
    tenon = _exported(CutTimber.from_joints(beam, [marked]), clearance)
    assert tenon.volume == pytest.approx(_exported(CutTimber.from_joints(beam, [joint])).volume, rel=1e-9)
    assert marked.feature(MT.MORTISE_LEFT, on=post) is not None  # its features are the joint's still


def test_a_joint_marked_on_its_tenon_timber_exports_a_smaller_tenon():
    from kumiki import CutTimber
    post, beam, joint = _post_and_beam()
    marked = with_print_clearance(joint, on=beam)
    plain, loose = _exported(CutTimber.from_joints(beam, [joint])), _exported(CutTimber.from_joints(beam, [marked]), 0.0005)
    assert 0 < plain.volume - loose.volume
    assert loose.is_watertight and len(loose.split(only_watertight=False)) == 1


def _unmarked(joint):
    """The joint with every print clearance mark taken off its cuts."""
    from dataclasses import replace
    from kumiki.csg.cutcsg import map_feature_properties
    return replace(joint, cuttings={key: replace(cutting, negative_csg=map_feature_properties(
        cutting.negative_csg, lambda properties: replace(properties, print_clearance=False)))
        if cutting.negative_csg is not None else cutting for key, cutting in joint.cuttings.items()})


def test_a_mortise_and_tenon_marks_its_mortise_and_not_its_tenon():
    from kumiki import CutTimber
    post, beam, joint = _post_and_beam()
    plain = _unmarked(joint)
    assert _exported(CutTimber.from_joints(post, [joint]), 0.0005).volume < _exported(CutTimber.from_joints(post, [plain]), 0.0005).volume
    assert _exported(CutTimber.from_joints(beam, [joint]), 0.0005).volume == pytest.approx(
        _exported(CutTimber.from_joints(beam, [plain])).volume, rel=1e-9)


def test_a_joint_face_named_marks_only_that_face_and_a_missing_name_is_refused():
    from kumiki import CutTimber, MortiseAndTenonFeatures as MT
    post, _, joint = _post_and_beam()
    joint = _unmarked(joint)
    one_wall = with_print_clearance(joint, MT.MORTISE_LEFT, on=post)
    whole = with_print_clearance(joint, on=post)
    plain = _exported(CutTimber.from_joints(post, [joint])).volume
    one = plain - _exported(CutTimber.from_joints(post, [one_wall]), 0.0005).volume
    every = plain - _exported(CutTimber.from_joints(post, [whole]), 0.0005).volume
    assert 0 < one < every
    with pytest.raises(ValueError, match="no face nonsense"):
        with_print_clearance(joint, "nonsense", on=post)


def test_without_a_clearance_the_export_is_as_drawn():
    from kumiki import CutTimber
    post, _, joint = _post_and_beam()
    cut = CutTimber.from_joints(post, [with_print_clearance(joint)])
    assert _exported(cut).volume == pytest.approx(_exported(CutTimber.from_joints(post, [joint])).volume, rel=1e-12)


def test_a_frame_exported_with_a_clearance_clears_only_what_is_marked(tmp_path):
    from kumiki import Frame
    from kumiki.blueprint import export_frame_stl
    import trimesh
    post, beam, joint = _post_and_beam()
    frame = Frame.from_joints([with_print_clearance(joint, on=post)])
    def volume(path):
        loaded = trimesh.load(path)
        assert isinstance(loaded, trimesh.Trimesh)
        return loaded.volume

    plain = {path.stem: volume(path) for path in export_frame_stl(frame, tmp_path / "plain")}
    loose = {path.stem: volume(path) for path in export_frame_stl(frame, tmp_path / "loose", clearance=0.0005)}
    assert loose["post"] < plain["post"]
    assert loose["beam"] == pytest.approx(plain["beam"], rel=1e-9)


def test_a_scaled_export_scales_the_part_but_not_the_clearance():
    from kumiki import CutTimber
    post, _, joint = _post_and_beam()
    plain, marked = CutTimber.from_joints(post, [joint]), CutTimber.from_joints(post, [with_print_clearance(joint, on=post)])
    assert _exported(plain, scale=0.1).volume == pytest.approx(_exported(plain).volume * 0.001, rel=1e-9)
    small_taken = _exported(plain, scale=0.1).volume - _exported(marked, 0.0005, scale=0.1).volume
    # At a tenth of the size the 0.5 mm clearance is 5 mm of the full-size part.
    full_taken = _exported(plain).volume - _exported(marked, 0.005).volume
    assert small_taken == pytest.approx(full_taken * 0.001, rel=1e-6)


def test_a_frame_exports_scaled_in_every_mesh_format(tmp_path):
    from kumiki import Frame
    from kumiki.blueprint import export_frame_obj, export_frame_stl
    import trimesh
    _, _, joint = _post_and_beam()
    frame = Frame.from_joints([joint])
    for export in (export_frame_stl, export_frame_obj):
        full, half = (sorted(export(frame, tmp_path / f"{export.__name__}{scale}", scale=scale)) for scale in (1, 0.5))
        for a, b in zip(full, half):
            assert trimesh.load(b).extents == pytest.approx(trimesh.load(a).extents * 0.5)
    with pytest.raises(ValueError, match="must be positive"):
        export_frame_stl(frame, tmp_path / "bad", scale=0)


def test_the_runner_takes_a_positive_clearance_and_ignores_none():
    from tests.test_kigumi_kiwari_protocol import runner
    assert runner._clearance_kwargs({"clearance": 0.0002}) == {"clearance": 0.0002}
    assert runner._clearance_kwargs({}) == {} and runner._clearance_kwargs({"clearance": 0}) == {}
    with pytest.raises(ValueError, match="must be a number"):
        runner._clearance_kwargs({"clearance": "lots"})


def test_the_runner_takes_a_scale_other_than_one():
    from tests.test_kigumi_kiwari_protocol import runner
    assert runner._scale_kwargs({"scale": 0.1}) == {"scale": 0.1}
    assert runner._scale_kwargs({}) == {} and runner._scale_kwargs({"scale": 1}) == {}
    for bad in ("lots", 0, -2):
        with pytest.raises(ValueError, match="scale"):
            runner._scale_kwargs({"scale": bad})


def test_an_extrusion_with_a_repeated_corner_clears_and_stays_valid():
    triangle = [create_v2(0, 0), create_v2(0, 0), create_v2(1, 0), create_v2(0, 1)]
    solid = ConvexPolygonExtrusion(points=triangle, transform=Transform.identity(), start_distance=0, end_distance=1)
    moved = cleared(with_print_clearance(solid))
    assert moved.is_valid()
    assert mesh(moved).volume < mesh(solid).volume


def test_a_loft_side_and_caps_move_square_to_themselves():
    from kumiki.csg.cutcsg import ConvexPolygonSimpleLoft
    square = lambda h: [create_v2(-h, -h), create_v2(h, -h), create_v2(h, h), create_v2(-h, h)]
    loft = ConvexPolygonSimpleLoft(bottom_points=square(1), top_points=square(0.5), bottom_points_z_pos=0, top_points_z_pos=1)
    hole = Difference(base=box((-2, -2, -1), (2, 2, 2)), subtract=[with_print_clearance(loft)])
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        taken = mesh(hole).volume - mesh(cleared(hole)).volume
    exposed = mesh(loft).area  # every face of the hole is open, so all of it moves
    assert taken == pytest.approx(exposed * C, rel=0.05)


def _keyed_lap():
    from dataclasses import replace
    from kumiki import TimberLongFace, cut_mitered_and_keyed_lap_joint_on_plane_aligned_timbers, inches
    from kumiki.example_shavings import create_canonical_example_right_angle_corner_joint_timbers
    from kumiki.rule import scalar
    arrangement = replace(create_canonical_example_right_angle_corner_joint_timbers(), front_face_on_timber1=TimberLongFace.RIGHT)
    return cut_mitered_and_keyed_lap_joint_on_plane_aligned_timbers(
        arrangement=arrangement, num_laps=3, lap_thickness=inches(scalar(3, 4)),
        lap_start_distance_from_reference_miter_face=inches(scalar(1, 2)), distance_between_lap_and_outside=inches(scalar(1, 2)))


def test_a_keyed_lap_takes_clearance_on_both_timbers():
    from kumiki import CutTimber
    joint = _keyed_lap()
    for cutting in joint.cuttings.values():
        cut = CutTimber.from_joints(cutting.timber, [joint])
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            loose = _exported(cut, 0.0005)
        assert loose.volume < _exported(cut).volume


def test_a_cutting_without_clearance_is_exported_as_drawn_with_a_warning():
    from dataclasses import replace
    from kumiki import CutTimber
    from kumiki.csg.print_clearance import without_print_clearance
    post, _, joint = _post_and_beam()
    joint = replace(joint, cuttings={key: without_print_clearance(cutting, "this one can't yet") if cutting.timber is post else cutting
                                     for key, cutting in joint.cuttings.items()})
    cut = CutTimber.from_joints(post, [joint])
    with pytest.warns(UserWarning, match="this one can't yet.*exported as drawn"):
        loose = _exported(cut, 0.0005)
    assert loose.volume == pytest.approx(_exported(cut).volume, rel=1e-12)
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        _exported(cut)  # no clearance asked for: no warning


def test_a_multi_cross_lap_takes_clearance_on_every_timber():
    from kumiki import CutTimber
    from patterns.cross.multi_cross_lap_joint_patterns import multi_cross_lap
    joint = multi_cross_lap()
    assert not any(cutting.print_clearance_unsupported for cutting in joint.cuttings.values())
    for timber in {id(c.timber): c.timber for c in joint.cuttings.values()}.values():
        cut = CutTimber.from_joints(timber, [joint])
        assert _exported(cut, 0.0005).volume < _exported(cut).volume


def _cross_lap(**kwargs):
    from kumiki import cut_plain_cross_lap_joint
    from kumiki.example_shavings import create_canonical_example_cross_joint_timbers
    return cut_plain_cross_lap_joint(create_canonical_example_cross_joint_timbers(), **kwargs)


def test_a_cross_lap_s_second_timber_clears_its_walls_against_the_first_s_uncut_sides():
    from kumiki import CutTimber
    from kumiki.csg.print_clearance import with_print_clearance_on_contacts
    joint = _cross_lap()
    second = joint.cuttings["timberB"]
    cut, unmarked = CutTimber.from_joints(second.timber, [joint]), CutTimber.from_joints(second.timber, [_unmarked(joint)])
    taken = _exported(cut).volume - _exported(cut, 0.0005).volume
    assert taken > 0
    assert _exported(unmarked, 0.0005).volume == pytest.approx(_exported(unmarked).volume, rel=1e-12)
    # Only its walls: its floor lies on the first timber's floor, which takes the clearance there.
    walls = with_print_clearance_on_contacts(_unmarked(joint))
    walls_cut = CutTimber.from_joints(second.timber, [walls])
    assert _exported(walls_cut).volume - _exported(walls_cut, 0.0005).volume == pytest.approx(taken, rel=1e-9)


def test_contacts_clear_a_seat_too():
    # A tenon's shoulders sit on the post's uncut face: a seat, which takes clearance like any contact.
    from kumiki import CutTimber
    from kumiki.csg.print_clearance import with_print_clearance_on_contacts
    post, beam, joint = _post_and_beam()
    contacts = with_print_clearance_on_contacts(joint)
    assert _exported(CutTimber.from_joints(beam, [contacts]), 0.0005).volume < \
        _exported(CutTimber.from_joints(beam, [joint])).volume - 1e-7


def _extent(mesh, timber):
    along = mesh.vertices @ np.array([float(v) for v in timber.get_length_direction_global()])
    return float(along.min()), float(along.max())


def test_contacts_unmark_a_marked_face_that_touches_nothing():
    # A corner lap marks timberA's whole cut, its end cut too; that end, flush with timberB's outside,
    # touches nothing, so it stays put.
    from kumiki import CutTimber, cut_plain_corner_lap_joint_on_plane_aligned_timbers
    from kumiki.example_shavings import create_canonical_example_right_angle_corner_joint_timbers
    joint = cut_plain_corner_lap_joint_on_plane_aligned_timbers(create_canonical_example_right_angle_corner_joint_timbers())
    timber = joint.cuttings["timberA"].timber
    cut = CutTimber.from_joints(timber, [joint])
    assert _extent(_exported(cut, 0.0005), timber) == pytest.approx(_extent(_exported(cut), timber), abs=1e-9)
    assert _exported(cut, 0.0005).volume < _exported(cut).volume


def test_a_plain_butt_clears_its_butting_end():
    from kumiki import CutTimber, cut_plain_butt_joint_on_face_aligned_timbers
    from kumiki.example_shavings import create_canonical_example_butt_joint_timbers
    arrangement = create_canonical_example_butt_joint_timbers()
    joint = cut_plain_butt_joint_on_face_aligned_timbers(arrangement)
    butt = CutTimber.from_joints(arrangement.butt_timber, [joint])
    size = arrangement.butt_timber.size
    assert _exported(butt).volume - _exported(butt, 0.0005).volume == pytest.approx(
        float(size[0] * size[1]) * 0.0005, rel=1e-6)


def test_a_keyed_lap_s_keyways_take_clearance_in_both_timbers():
    from kumiki.csg.cutcsg import CutCSGLabel, walk_csg_with_parity
    joint = _keyed_lap()
    for cutting in joint.cuttings.values():
        slots = [node for node, _ in walk_csg_with_parity(cutting.negative_csg) if node.label == CutCSGLabel("key_slot")]
        assert slots and all(f.properties.print_clearance for slot in slots for f in slot.get_declared_features()
                             if f.name.startswith("side."))
