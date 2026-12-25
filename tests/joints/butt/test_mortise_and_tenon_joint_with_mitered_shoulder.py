from dataclasses import replace
from itertools import combinations

import numpy as np
import pytest
from manifold3d import Manifold, Mesh64

from kumiki import (
    CutTimber, Frame, KumikiArrangementError, TenonMeeting, TimberLongFace,
    absolute_tenon_position_from_relative_to_front_and_top_face_of_arrangement, create_v2, create_v3,
    cut_basic_practice_double_butt_mortise_and_tenon_joint_with_mitered_shoulders_on_outside_faces_on_face_aligned_timbers,
    cut_basic_practice_mortise_and_tenon_joint_with_mitered_shoulder_on_front_face_on_face_aligned_timbers,
    cut_practice_double_butt_mortise_and_tenon_joint_with_mitered_shoulders_on_outside_faces_on_face_aligned_timbers,
    cut_practice_gejian_sun_on_face_aligned_timbers,
    cut_practice_mortise_and_tenon_joint_with_mitered_shoulder_on_front_face_on_face_aligned_timbers,
    cut_practice_格肩榫_on_face_aligned_timbers, inches, safe_dot_product, solve_frame_assembly,
)
from kumiki.example_shavings import (
    create_canonical_example_butt_joint_timbers, create_canonical_example_opposing_double_butt_joint_timbers,
    create_canonical_example_orthogonal_double_butt_joint_timbers,
)
from kumiki.kigumi_at_home import RenderMode, _cut_timber_to_trimesh


def _owners(joint, point_inches):
    """Return the keys of the cut timbers holding the global point, given in inches."""
    point = create_v3(*[inches(v) for v in point_inches])
    return sorted(key for key, cutting in joint.cuttings.items()
                  if CutTimber(cutting.timber, cuts=[cutting]).render_timber_with_cuts_csg_local().contains_point(
                      cutting.timber.transform.global_to_local(point)))


def _assert_comes_apart_cleanly(joint, stock_volume):
    frame = Frame.from_joints([joint])
    solution = solve_frame_assembly(frame.with_assembly_beta())
    assert solution is not None and solution.failure is None
    meshes = {ct.timber.ticket.kumiki_id: _cut_timber_to_trimesh(ct, RenderMode.FULL_CUTS) for ct in frame.cut_timbers}
    assert all(mesh.is_volume and len(mesh.split(only_watertight=False)) == 1 for mesh in meshes.values())
    assert sum(mesh.volume for mesh in meshes.values()) == pytest.approx(stock_volume)
    solids = {key: Manifold(Mesh64(vert_properties=np.array(mesh.vertices, dtype=np.float64, order="C"),
                                  tri_verts=np.array(mesh.faces, dtype=np.uint64, order="C"))) for key, mesh in meshes.items()}
    for step in solution.steps:
        for _ in range(32):
            for move in step.movements:
                solids[move.member_key] = solids[move.member_key].translate(
                    [float(v) * float(move.distance) / 32 for v in move.direction])
            for a, b in combinations(solids.values(), 2):
                assert abs((a ^ b).volume()) < 1e-10


# The canonical butt: a 4" x 5" receiving timber along X and a rail along Y whose end meets it at
# y = -2.5", both 4" thick in Z with the front face at z = +2".
@pytest.mark.parametrize("shorten_by, at_the_point", [(0, "butt_timber"), (inches(1.5), "receiving_timber")])
def test_one_rail_keeps_a_mitered_skin_and_a_tenon(shorten_by, at_the_point):
    arrangement = create_canonical_example_butt_joint_timbers(timber_length=inches(24))
    assert cut_practice_格肩榫_on_face_aligned_timbers is cut_practice_mortise_and_tenon_joint_with_mitered_shoulder_on_front_face_on_face_aligned_timbers
    assert cut_practice_gejian_sun_on_face_aligned_timbers is cut_practice_mortise_and_tenon_joint_with_mitered_shoulder_on_front_face_on_face_aligned_timbers
    joint = cut_practice_mortise_and_tenon_joint_with_mitered_shoulder_on_front_face_on_face_aligned_timbers(
        arrangement, inches(3), inches(1), inches(3), inches(0.75), shorten_mitered_shoulder_by=shorten_by)
    assert set(joint.cuttings) == {"receiving_timber", "butt_timber"}
    for point, owner in [
        ((0, -2, 1.9), "butt_timber"), ((2.2, -2, 1.9), "receiving_timber"),  # inside and outside the 45-degree side
        ((0, -0.5, 1.9), at_the_point),                                        # near the point of the triangle
        ((0, -2, 1.1), "receiving_timber"),                                    # wood between skin and tenon
        ((0, 0.4, 0), "butt_timber"), ((0, 0.6, 0), "receiving_timber"),       # tenon tip 3" in
        ((1.4, -1, 0), "butt_timber"), ((1.6, -1, 0), "receiving_timber"),     # tenon 3" wide
        ((0, -1, -0.6), "receiving_timber"),                                   # tenon 1" thick, centered
    ]:
        assert _owners(joint, point) == [owner], point
    _assert_comes_apart_cleanly(joint, 2 * inches(4) * inches(5) * inches(24) - inches(4) * inches(5) * inches(14.5))


def test_one_rail_basic_recipe_and_rejections():
    arrangement = create_canonical_example_butt_joint_timbers(timber_length=inches(24))
    joint = cut_basic_practice_mortise_and_tenon_joint_with_mitered_shoulder_on_front_face_on_face_aligned_timbers(arrangement)
    assert _owners(joint, (0, -2, 1.9)) == ["butt_timber"]
    with pytest.raises(AssertionError, match="in front of the tenon"):
        cut_practice_mortise_and_tenon_joint_with_mitered_shoulder_on_front_face_on_face_aligned_timbers(
            arrangement, inches(3), inches(1), inches(3), inches(2))
    with pytest.raises(AssertionError, match="parallel to both timbers"):
        cut_practice_mortise_and_tenon_joint_with_mitered_shoulder_on_front_face_on_face_aligned_timbers(
            replace(arrangement, front_face_on_butt_timber=TimberLongFace.FRONT),
            inches(3), inches(1), inches(3), inches(0.75))
    recessed = replace(arrangement.butt_timber, size=create_v2(inches(3), inches(5)))
    with pytest.raises(AssertionError, match="flush"):
        cut_practice_mortise_and_tenon_joint_with_mitered_shoulder_on_front_face_on_face_aligned_timbers(
            replace(arrangement, butt_timber=recessed), inches(3), inches(0.75), inches(3), inches(0.5))


def test_tenon_position_from_the_front_and_top_faces():
    arrangement = replace(create_canonical_example_butt_joint_timbers(timber_length=inches(24)),
                          top_face_on_butt_timber=TimberLongFace.FRONT)
    rail = arrangement.butt_timber
    assert arrangement.front_face_on_butt_timber is not None
    front = rail.get_face_direction_global(arrangement.front_face_on_butt_timber)
    top = rail.get_face_direction_global(TimberLongFace.FRONT)
    position = absolute_tenon_position_from_relative_to_front_and_top_face_of_arrangement(
        arrangement, distance_from_front_face=inches(2.5), distance_from_top_face=inches(2))
    offset = rail.get_width_direction_global() * position[0] + rail.get_height_direction_global() * position[1]
    # The rail is 4" from front to back and 5" from top to bottom.
    assert safe_dot_product(offset, front) == pytest.approx(inches(-0.5))
    assert safe_dot_product(offset, top) == pytest.approx(inches(0.5))

    joint = cut_practice_mortise_and_tenon_joint_with_mitered_shoulder_on_front_face_on_face_aligned_timbers(
        arrangement, inches(3), inches(1), inches(3), inches(0.75), tenon_position=position)
    toward_top = float(top[0])
    for along_leg, z, owner in [
        (1.9, -0.5, "butt_timber"), (-1.1, -0.5, "receiving_timber"),  # tenon 1/2" toward the top face
        (0, -0.9, "butt_timber"), (0, 0.1, "receiving_timber"),        # and 1/2" away from the front face
        (0, 1.9, "butt_timber"),                                       # the miter's tip stays on the centerline
    ]:
        assert _owners(joint, (along_leg * toward_top, -0.5, z)) == [owner], (along_leg, z)
    _assert_comes_apart_cleanly(joint, 2 * inches(4) * inches(5) * inches(24) - inches(4) * inches(5) * inches(14.5))

    with pytest.raises(AssertionError, match="fit across the rail"):
        cut_practice_mortise_and_tenon_joint_with_mitered_shoulder_on_front_face_on_face_aligned_timbers(
            arrangement, inches(3), inches(1), inches(3), inches(0.75),
            tenon_position=absolute_tenon_position_from_relative_to_front_and_top_face_of_arrangement(
                arrangement, distance_from_top_face=inches(1)))
    with pytest.raises(AssertionError, match="needs top_face_on_butt_timber"):
        absolute_tenon_position_from_relative_to_front_and_top_face_of_arrangement(
            replace(arrangement, top_face_on_butt_timber=None), distance_from_top_face=inches(2))


# The canonical corner: a 3" leg on x, y in [0, 3"], rail 1 arriving along +X on y in [0, 1.5"],
# rail 2 along +Y on x in [0, 1.5"], both 2.5" tall about z = 0.
@pytest.mark.parametrize("meeting", list(TenonMeeting))
def test_two_rails_share_the_leg(meeting):
    arrangement = create_canonical_example_orthogonal_double_butt_joint_timbers()
    joint = cut_practice_double_butt_mortise_and_tenon_joint_with_mitered_shoulders_on_outside_faces_on_face_aligned_timbers(
        arrangement, inches(1.5), inches(0.5), inches(0.375), meeting)
    assert set(joint.cuttings) == {"receiving_timber", "butt_timber_1", "butt_timber_2"}
    mitered = meeting == TenonMeeting.MITERED
    for point, owner in [
        ((2.5, 0.1, 0), "butt_timber_1"), ((0.1, 2.5, 0), "butt_timber_2"),    # each skin on its outside face
        ((2.5, 0.1, 1.2), "receiving_timber"),
        ((2, 0.75, 0), "butt_timber_1"), ((0.75, 2, 0), "butt_timber_2"),      # each tenon near its shoulder
        ((0.9, 0.6, 0), "butt_timber_1"),                                      # where the tenons cross
        ((0.6, 0.9, 0), "butt_timber_2" if mitered else "butt_timber_1"),
        ((0.25, 0.75, 0), "receiving_timber" if mitered else "butt_timber_1"), # the long tenon runs through
        ((0.75, 1.25, 0), "butt_timber_2"),
    ]:
        assert _owners(joint, point) == [owner], point
    stock = inches(3) * inches(3) * inches(10) + 2 * inches(1.5) * inches(2.5) * inches(10)
    _assert_comes_apart_cleanly(joint, stock)


def test_two_rails_basic_recipe_and_rejections():
    arrangement = create_canonical_example_orthogonal_double_butt_joint_timbers()
    joint = cut_basic_practice_double_butt_mortise_and_tenon_joint_with_mitered_shoulders_on_outside_faces_on_face_aligned_timbers(arrangement)
    assert _owners(joint, (2.5, 0.1, 0)) == ["butt_timber_1"]
    with pytest.raises(KumikiArrangementError, match="orthogonal"):
        cut_basic_practice_double_butt_mortise_and_tenon_joint_with_mitered_shoulders_on_outside_faces_on_face_aligned_timbers(
            create_canonical_example_opposing_double_butt_joint_timbers())
    with pytest.raises(AssertionError, match="no room"):
        cut_practice_double_butt_mortise_and_tenon_joint_with_mitered_shoulders_on_outside_faces_on_face_aligned_timbers(
            arrangement, inches(1.5), inches(0.5), inches(0.375), TenonMeeting.LONG_AND_SHORT,
            butt_timber_1_tenon_position=create_v2(inches(9), 0))
