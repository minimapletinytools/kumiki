"""Tests for several tenons on one shoulder: join_tenons_on_shared_shoulder and its profiles."""

import numpy as np
import pytest
from manifold3d import Manifold, Mesh64

from kumiki import (
    ButtJointTimberArrangement, Frame, ShoulderTenon, TimberEnd, TimberFace, TimberTicket, compute_butt_joint_shoulder,
    create_axis_aligned_timber, create_v2, create_v3, degrees, dovetail_shoulder_tenon_profile, inches,
    join_tenons_on_shared_shoulder, rectangular_shoulder_tenon_profile,
)
from kumiki.kigumi_at_home import RenderMode, _cut_timber_to_trimesh


def _solid(cut_timber) -> Manifold:
    mesh = _cut_timber_to_trimesh(cut_timber, RenderMode.FULL_CUTS)
    return Manifold(Mesh64(vert_properties=np.array(mesh.vertices, dtype=np.float64, order="C"),
                           tri_verts=np.array(mesh.faces, dtype=np.uint64, order="C")))


def _leg_and_top():
    """Return a 5" leg standing under a 5"-thick top, the leg's front face flush with the top's front edge."""
    top = create_axis_aligned_timber(
        bottom_position=create_v3(-inches(20), inches(4), inches(63, 2)), length=inches(40), size=create_v2(inches(13), inches(5)),
        length_direction=TimberFace.RIGHT, width_direction=TimberFace.FRONT, ticket=TimberTicket(path="top"))
    leg = create_axis_aligned_timber(
        bottom_position=create_v3(0, 0, 0), length=inches(29), size=create_v2(inches(5), inches(5)),
        length_direction=TimberFace.TOP, width_direction=TimberFace.RIGHT, ticket=TimberTicket(path="leg"))
    return leg, top


def _dovetail_and_tenon(tenon_length=inches(5), mortise_depth=None):
    leg, top = _leg_and_top()
    arrangement = ButtJointTimberArrangement(leg, top, TimberEnd.TOP)
    shoulder = compute_butt_joint_shoulder(arrangement, inches(5, 2), up_direction=create_v3(0, -1, 0))
    tenons = [
        ShoulderTenon(dovetail_shoulder_tenon_profile(create_v2(inches(5, 2), 0), create_v2(-1, 0), inches(2), inches(3),
                                                      degrees(10)), tenon_length, mortise_depth, name="dovetail"),
        ShoulderTenon(rectangular_shoulder_tenon_profile(create_v2(inches(5, 4), inches(7, 2)), create_v2(-inches(9, 8), 0)),
                      tenon_length, mortise_depth, name="tenon"),
    ]
    return leg, top, arrangement, shoulder, tenons


def test_dovetail_profile_widens_away_from_its_mouth():
    corners = dovetail_shoulder_tenon_profile(create_v2(0, 0), create_v2(1, 0), 6, 2, degrees(45))
    widths = sorted({round(float(abs(corner[1])) * 2, 9) for corner in corners})
    assert widths == [2.0, 14.0]


def test_through_tenons_fill_their_mortises():
    leg, top, arrangement, shoulder, tenons = _dovetail_and_tenon()
    joint = join_tenons_on_shared_shoulder(arrangement, shoulder, tenons)
    frame = Frame.from_joints([joint], name="leg")
    cut = {c.timber.ticket.path: c for c in frame.cut_timbers}
    leg_solid, top_solid = _solid(cut["leg"]), _solid(cut["top"])
    assert (leg_solid ^ top_solid).volume() < 1e-9
    # The top loses what the leg keeps above the shoulder: the two tenons, 5" tall.
    inch3 = 0.0254 ** 3
    dovetail_area = (3 + (3 + 2 * 2 * np.tan(np.radians(10)))) / 2 * 2
    tenons_volume = (dovetail_area + 1.25 * 3.5) * 5 * inch3
    assert leg_solid.volume() == pytest.approx((5 * 5 * 29) * inch3 + tenons_volume, rel=1e-6)
    assert top_solid.volume() == pytest.approx(40 * 13 * 5 * inch3 - tenons_volume, rel=1e-6)


def test_the_top_lifts_off_along_the_leg():
    _, top, arrangement, shoulder, tenons = _dovetail_and_tenon()
    joint = join_tenons_on_shared_shoulder(arrangement, shoulder, tenons)
    freedom = joint.cuttings["top"].assembly_freedom
    assert freedom is not None and len(freedom.translations) == 1
    assert [round(float(x), 9) for x in freedom.translations[0].direction] == [0, 0, 1]
    assert float(freedom.translations[0].freed_after) == pytest.approx(5 * 0.0254)


def test_blind_mortises_stop_at_their_depth():
    leg, top, arrangement, shoulder, tenons = _dovetail_and_tenon(tenon_length=inches(3), mortise_depth=inches(25, 8))
    joint = join_tenons_on_shared_shoulder(arrangement, shoulder, tenons)
    top_cut = _solid(Frame.from_joints([joint], name="leg").cut_timbers[1])
    # The top's upper face is whole.
    probe = Manifold.cube([0.3, 0.1, 0.001]).translate([-0.15, -0.05, 34 * 0.0254 - 0.001])
    assert (top_cut ^ probe).volume() == pytest.approx(probe.volume(), rel=1e-6)


def test_a_profile_outside_the_leg_is_rejected():
    leg, top, arrangement, shoulder, _ = _dovetail_and_tenon()
    too_wide = ShoulderTenon(rectangular_shoulder_tenon_profile(create_v2(inches(6), inches(1)), create_v2(0, 0)), inches(5))
    with pytest.raises(ValueError, match="outside"):
        join_tenons_on_shared_shoulder(arrangement, shoulder, [too_wide])


def test_no_tenons_is_rejected():
    _, _, arrangement, shoulder, _ = _dovetail_and_tenon()
    with pytest.raises(ValueError, match="at least one tenon"):
        join_tenons_on_shared_shoulder(arrangement, shoulder, [])
