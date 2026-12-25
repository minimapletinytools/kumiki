from dataclasses import replace
from itertools import combinations

import numpy as np
import pytest
from manifold3d import Manifold, Mesh64

from kumiki import (
    CutTimber, Frame, KumikiArrangementError, TenonMeeting, TimberLongFace, create_v2, create_v3,
    cut_basic_practice_double_mitered_shoulder_mortise_and_tenon_joint_on_face_aligned_timbers,
    cut_basic_practice_mitered_shoulder_mortise_and_tenon_joint_on_face_aligned_timbers,
    cut_practice_double_mitered_shoulder_mortise_and_tenon_joint_on_face_aligned_timbers,
    cut_practice_gejian_sun_on_face_aligned_timbers,
    cut_practice_mitered_shoulder_mortise_and_tenon_joint_on_face_aligned_timbers,
    cut_practice_格肩榫_on_face_aligned_timbers, inches, solve_frame_assembly,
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
@pytest.mark.parametrize("shoulder_length, at_the_point", [(None, "butt_timber"), (inches(1), "receiving_timber")])
def test_one_rail_keeps_a_mitered_skin_and_a_tenon(shoulder_length, at_the_point):
    arrangement = create_canonical_example_butt_joint_timbers(timber_length=inches(24))
    assert cut_practice_格肩榫_on_face_aligned_timbers is cut_practice_mitered_shoulder_mortise_and_tenon_joint_on_face_aligned_timbers
    assert cut_practice_gejian_sun_on_face_aligned_timbers is cut_practice_mitered_shoulder_mortise_and_tenon_joint_on_face_aligned_timbers
    joint = cut_practice_mitered_shoulder_mortise_and_tenon_joint_on_face_aligned_timbers(
        arrangement, create_v2(inches(3), inches(1)), inches(3), inches(0.75), miter_shoulder_length=shoulder_length)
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
    joint = cut_basic_practice_mitered_shoulder_mortise_and_tenon_joint_on_face_aligned_timbers(arrangement)
    assert _owners(joint, (0, -2, 1.9)) == ["butt_timber"]
    with pytest.raises(AssertionError, match="in front of the tenon"):
        cut_practice_mitered_shoulder_mortise_and_tenon_joint_on_face_aligned_timbers(
            arrangement, create_v2(inches(3), inches(1)), inches(3), inches(2))
    with pytest.raises(AssertionError, match="parallel to both timbers"):
        cut_practice_mitered_shoulder_mortise_and_tenon_joint_on_face_aligned_timbers(
            replace(arrangement, front_face_on_butt_timber=TimberLongFace.FRONT),
            create_v2(inches(3), inches(1)), inches(3), inches(0.75))
    recessed = replace(arrangement.butt_timber, size=create_v2(inches(3), inches(5)))
    with pytest.raises(AssertionError, match="flush"):
        cut_practice_mitered_shoulder_mortise_and_tenon_joint_on_face_aligned_timbers(
            replace(arrangement, butt_timber=recessed), create_v2(inches(3), inches(0.75)), inches(3), inches(0.5))


# The canonical corner: a 3" leg on x, y in [0, 3"], rail 1 arriving along +X on y in [0, 1.5"],
# rail 2 along +Y on x in [0, 1.5"], both 2.5" tall about z = 0.
@pytest.mark.parametrize("meeting", list(TenonMeeting))
def test_two_rails_share_the_leg(meeting):
    arrangement = create_canonical_example_orthogonal_double_butt_joint_timbers()
    joint = cut_practice_double_mitered_shoulder_mortise_and_tenon_joint_on_face_aligned_timbers(
        arrangement, create_v2(inches(1.5), inches(0.5)), inches(0.375), meeting)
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
    joint = cut_basic_practice_double_mitered_shoulder_mortise_and_tenon_joint_on_face_aligned_timbers(arrangement)
    assert _owners(joint, (2.5, 0.1, 0)) == ["butt_timber_1"]
    with pytest.raises(KumikiArrangementError, match="orthogonal"):
        cut_basic_practice_double_mitered_shoulder_mortise_and_tenon_joint_on_face_aligned_timbers(
            create_canonical_example_opposing_double_butt_joint_timbers())
    with pytest.raises(AssertionError, match="no room"):
        cut_practice_double_mitered_shoulder_mortise_and_tenon_joint_on_face_aligned_timbers(
            arrangement, create_v2(inches(1.5), inches(0.5)), inches(0.375), TenonMeeting.LONG_AND_SHORT,
            tenon_distance_from_front_face=inches(2.5))
