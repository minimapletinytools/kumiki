from itertools import combinations

import numpy as np
import pytest
from manifold3d import Manifold, Mesh64

from kumiki import (
    CutTimber, Frame, HangingKeyParameters, create_v2, create_v3,
    cut_basic_practice_embracing_shoulder_joint_on_face_aligned_timbers,
    cut_practice_baojian_sun_on_face_aligned_timbers, cut_practice_embracing_shoulder_joint_on_face_aligned_timbers,
    cut_practice_抱肩榫_on_face_aligned_timbers, inches, solve_frame_assembly,
)
from kumiki.example_shavings import (
    create_canonical_example_leg_and_apron_tri_corner_timbers, create_canonical_example_tri_corner_timbers,
)
from kumiki.kigumi_at_home import RenderMode, _cut_timber_to_trimesh


def _solids(frame):
    meshes = {ct.timber.ticket.kumiki_id: _cut_timber_to_trimesh(ct, RenderMode.FULL_CUTS) for ct in frame.cut_timbers}
    assert all(mesh.is_volume and len(mesh.split(only_watertight=False)) == 1 for mesh in meshes.values())
    return {key: Manifold(Mesh64(vert_properties=np.array(mesh.vertices, dtype=np.float64, order="C"),
                                 tri_verts=np.array(mesh.faces, dtype=np.uint64, order="C"))) for key, mesh in meshes.items()}


def _owners(joint, arrangement, point_inches):
    """Return the indexes of the timbers holding the point, given in inches along apron 2, apron 3 and down the leg."""
    point = create_v3(inches(point_inches[1]), inches(point_inches[0]), -inches(point_inches[2]))
    owners = []
    for i, (timber, _) in enumerate(arrangement.members):
        solid = CutTimber(timber, cuts=[joint.cuttings[f"timber{i + 1}"]]).render_timber_with_cuts_csg_local()
        if solid.contains_point(timber.transform.global_to_local(point)):
            owners.append(i)
    return owners


def test_shoulders_tongues_keys_and_leg_tenons_fall_where_laid_out():
    arrangement = create_canonical_example_leg_and_apron_tri_corner_timbers()
    assert cut_practice_抱肩榫_on_face_aligned_timbers is cut_practice_embracing_shoulder_joint_on_face_aligned_timbers
    assert cut_practice_baojian_sun_on_face_aligned_timbers is cut_practice_embracing_shoulder_joint_on_face_aligned_timbers
    joint = cut_practice_embracing_shoulder_joint_on_face_aligned_timbers(
        arrangement, inches(0.25), inches(0.375), key=HangingKeyParameters(inches(0.5), inches(0.375)),
        leg_tenon_size=create_v2(inches(0.75), inches(0.375)), leg_long_tenon_length=inches(1.5),
        leg_short_tenon_length=inches(0.75))
    assert set(joint.cuttings) == {"timber1", "timber2", "timber3"}
    for point, owner in [
        ((2, 0.1, 1), 1), ((2, 0.1, 2.5), 0),        # apron above its miter line, leg shoulder below
        ((0.1, 2, 1), 2), ((0.1, 2, 2.5), 0),
        ((2, 0.4, 2.5), 1), ((2, 0.7, 2.5), 0),      # the tongue behind the miter, the leg behind the tongue
        ((0.4, 2, 2.5), 2),
        ((0.5, 0.3, 0.1), 1), ((0.3, 0.5, 0.1), 2),  # the aprons miter to each other at the corner
        ((2.125, 1.1, 0.5), 0), ((1.6, 1.1, 0.5), 1),  # a hanging key stands in apron 2's back
        ((1.1, 2.125, 0.5), 0),
        ((2.5, 1.4, -1.4), 0), ((1.4, 2.5, -0.7), 0),  # long and short tenons above the aprons
    ]:
        assert _owners(joint, arrangement, point) == [owner], point
    for point in [(1.4, 2.5, -0.8), (2.5, 2.5, -0.1), (2.5, 1.4, -1.6)]:
        assert _owners(joint, arrangement, point) == [], point


@pytest.mark.parametrize("keyed", [True, False])
def test_aprons_lift_off_the_leg_without_touching(keyed):
    arrangement = create_canonical_example_leg_and_apron_tri_corner_timbers()
    key = HangingKeyParameters(inches(0.5), inches(0.375)) if keyed else None
    joint = cut_practice_embracing_shoulder_joint_on_face_aligned_timbers(arrangement, inches(0.25), inches(0.375), key=key)
    frame = Frame.from_joints([joint])
    solution = solve_frame_assembly(frame.with_assembly_beta())
    assert solution is not None and solution.failure is None
    solids = _solids(frame)
    # A 3" leg and two 1-1/4" x 3" aprons, 8" long: each apron's stock crosses the leg's once.
    stock = inches(3) * inches(3) * inches(8) + 2 * inches(1.25) * inches(3) * inches(8)
    crossed = 2 * inches(1.25) * inches(3) * inches(3)
    assert sum(solid.volume() for solid in solids.values()) == pytest.approx(stock - crossed)
    for step in solution.steps:
        for _ in range(48):
            for move in step.movements:
                solids[move.member_key] = solids[move.member_key].translate(
                    [float(v) * float(move.distance) / 48 for v in move.direction])
            for a, b in combinations(solids.values(), 2):
                assert abs((a ^ b).volume()) < 1e-10
    lifted = [move for step in solution.steps for move in step.movements]
    if keyed:
        assert all(abs(float(move.direction[2])) == pytest.approx(1) for move in lifted)


def test_basic_recipe_and_rejections():
    arrangement = create_canonical_example_leg_and_apron_tri_corner_timbers()
    joint = cut_basic_practice_embracing_shoulder_joint_on_face_aligned_timbers(arrangement)
    assert _owners(joint, arrangement, (2.5, 1.4, -1.4)) == [0]
    with pytest.raises(AssertionError, match="thinner than the leg"):
        cut_basic_practice_embracing_shoulder_joint_on_face_aligned_timbers(create_canonical_example_tri_corner_timbers())
    with pytest.raises(AssertionError, match="within the apron's thickness"):
        cut_practice_embracing_shoulder_joint_on_face_aligned_timbers(
            arrangement, inches(0.5), inches(0.5), key=HangingKeyParameters(inches(0.5), inches(0.5)))
    with pytest.raises(AssertionError, match="stand clear of the aprons"):
        cut_practice_embracing_shoulder_joint_on_face_aligned_timbers(
            arrangement, inches(0.25), inches(0.375), leg_tenon_size=create_v2(inches(0.75), inches(0.375)),
            leg_tenon_distance_from_outer_faces=inches(1), leg_long_tenon_length=inches(1), leg_short_tenon_length=inches(0.5))
