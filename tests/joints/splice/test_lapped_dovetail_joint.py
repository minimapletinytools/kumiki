"""
Tests for the lapped dovetail splice joint (Koshikake Mechigai Ari Tsugi).
"""

from dataclasses import replace

import numpy as np
import pytest
from manifold3d import Manifold, Mesh64

from kumiki import *
from kumiki.example_shavings import create_canonical_example_splice_joint_timbers


def _arrangement() -> SpliceJointTimberArrangement:
    return replace(create_canonical_example_splice_joint_timbers(), front_face_on_timber1=TimberLongFace.RIGHT)


def _cut(**overrides) -> Joint:
    sizes = dict(dovetail_small_width=inches(1), dovetail_angle=atan(scalar(1, 4)), dovetail_length=inches(3),
                 lap_length=inches(2), dovetail_depth=inches(2))
    sizes.update(overrides)
    return cut_half_lapped_stub_tenoned_dovetail_joint_on_face_aligned_timbers(arrangement=_arrangement(), **sizes)


def _solids(joint: Joint) -> list:
    meshes = [cut.get_triangle_mesh_global() for cut in Frame.from_joints([joint]).cut_timbers]
    assert all(mesh.is_watertight and len(mesh.split(only_watertight=False)) == 1 for mesh in meshes)
    return [Manifold(Mesh64(vert_properties=np.array(np.asarray(mesh.vertices), dtype=np.float64, order="C"),
                            tri_verts=np.array(np.asarray(mesh.faces), dtype=np.uint64, order="C"))) for mesh in meshes]


@pytest.mark.parametrize("stub_tenons", [None, SpliceLapStubTenonParameters.single_stub_tenon(inches(1))],
                         ids=["without_stub_tenon", "with_stub_tenon"])
def test_the_two_halves_fill_the_timbers_without_overlapping(stub_tenons):
    arrangement = _arrangement()
    first, second = _solids(_cut(stub_tenons=stub_tenons))
    assert abs((first ^ second).volume()) < 1e-12
    whole = sum(float(giraffe_evalf(timber.size[0] * timber.size[1] * timber.length))
                for timber in (arrangement.timber1, arrangement.timber2))
    assert (first + second).volume() == pytest.approx(whole, rel=1e-9)


def test_the_dovetail_widens_from_the_lap_to_its_tip():
    arrangement = _arrangement()
    joint = _cut()
    dovetail = CutTimber(arrangement.timber1, cuts=[joint.cuttings[arrangement.timber1.ticket.path]])
    mesh = dovetail.get_triangle_mesh_global()
    along = np.asarray(mesh.vertices) @ np.array(arrangement.timber2.get_face_direction_global(arrangement.timber2_end).T.tolist()[0], dtype=float)
    across = np.abs(np.asarray(mesh.vertices) @ np.array(
        arrangement.timber1.get_face_direction_global(TimberLongFace.RIGHT.rotate_right()).T.tolist()[0], dtype=float))
    # The timbers meet at the origin; the tongue runs 2" of lap, then 3" of dovetail, into timber2.
    tip, lap_end = -float(inches(5)), -float(inches(2))
    assert across[np.isclose(along, tip)].max() == pytest.approx(float(inches(5, 4)))
    assert across[np.isclose(along, lap_end)].min() == pytest.approx(float(inches(1, 2)))


def test_it_lifts_out_along_its_front_face():
    arrangement = _arrangement()
    joint = _cut()
    freedom = joint.cuttings[arrangement.timber1.ticket.path].assembly_freedom
    assert freedom is not None
    assert freedom.translations[0].freed_after == inches(2)
    assert joint.ticket.joint_type == "lapped_dovetail"


@pytest.mark.parametrize("overrides", [
    dict(dovetail_small_width=inches(0)),
    dict(dovetail_length=inches(-1)),
    dict(dovetail_angle=degrees(0)),
    dict(dovetail_angle=degrees(90)),
    dict(dovetail_angle=degrees(45)),  # 7" wide at the tip of a 5" timber
    dict(dovetail_depth=inches(0)),
    dict(lap_length=inches(0), stub_tenons=SpliceLapStubTenonParameters.single_stub_tenon(inches(1))),
])
def test_sizes_that_cannot_be_cut_are_refused(overrides):
    with pytest.raises(ValueError):
        _cut(**overrides)


def test_the_tongue_face_must_be_set():
    with pytest.raises(KumikiArrangementError):
        cut_half_lapped_stub_tenoned_dovetail_joint_on_face_aligned_timbers(
            arrangement=replace(_arrangement(), front_face_on_timber1=None),
            dovetail_small_width=inches(1), dovetail_angle=atan(scalar(1, 4)), dovetail_length=inches(3))


def test_basic_versions_size_the_joint_from_the_timbers():
    arrangement = replace(_arrangement(), front_face_on_timber1=None)
    stubbed = _solids(cut_basic_half_lapped_stub_tenoned_dovetail_joint_on_face_aligned_timbers(arrangement))
    plain = _solids(cut_basic_half_lapped_dovetail_joint_on_face_aligned_timbers(arrangement))
    for first, second in (stubbed, plain):
        assert abs((first ^ second).volume()) < 1e-12
    # The stub tenon is the only difference: wood the dovetail timber keeps and the receiving timber gives up.
    # The basic sizes default the front face to RIGHT: the stub is 1/4 the width across it wide, as long
    # as the lap (1/2 that width), and half the timber's thickness through the front face deep.
    timber = arrangement.timber1
    width = timber.get_size_in_face_normal_axis(TimberLongFace.RIGHT.rotate_right())
    thickness = timber.get_size_in_face_normal_axis(TimberLongFace.RIGHT)
    stub = float(giraffe_evalf(width * scalar(1, 4) * width * scalar(1, 2) * thickness * scalar(1, 2)))
    for with_stub, without in zip(stubbed, plain):
        assert abs(with_stub.volume() - without.volume()) == pytest.approx(stub, rel=1e-9)
