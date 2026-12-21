"""
Tests for cut_practice_L_shaped_dadoed_and_rebated_scarf_joint_on_coaxial_matched_timbers
"""

import numpy as np
import pytest
from kumiki import *
from tests.joints.assembly_steps import slides_of
from kumiki.construction import KumikiArrangementError
from kumiki.joints.workshop import basic_joints as basic
from kumiki.rule import as_ndarray

CUT = cut_practice_L_shaped_dadoed_and_rebated_scarf_joint_on_coaxial_matched_timbers
W, H = inches(4), inches(6)
SCARF, SHOULDER, DADO_DEPTH, CENTER = inches(16), inches(1), inches(3, 2), inches(10)
FRONT_WALL, TOP_WALL = inches(2), inches(3, 2)
# The tip tongues' thickness: the shoulder depth measured across the timber.
DADO = float(SHOULDER) / float(np.sqrt(1 - (float(SHOULDER) / float(SCARF)) ** 2))
DADO_DEPTH = float(DADO_DEPTH)
# SCARF is between the tips; scarf_length is between the shoulders, a dado depth in from each.
BETWEEN_SHOULDERS = SCARF - inches(3)
ORIENTATIONS = [
    (TimberEnd.TOP, TimberLongFace.FRONT, None),
    (TimberEnd.TOP, TimberLongFace.FRONT, TimberLongFace.LEFT),
    (TimberEnd.TOP, TimberLongFace.RIGHT, TimberLongFace.FRONT),
    (TimberEnd.BOTTOM, TimberLongFace.BACK, None),
]


def splice(timber1_end=TimberEnd.TOP, front=TimberLongFace.FRONT, top=None, size=(W, H)):
    length = inches(40)
    along = create_v3(1, 0, 0) if timber1_end == TimberEnd.TOP else create_v3(-1, 0, 0)
    end = create_v3(inches(4), 0, 0)
    bottom = end - along * length if timber1_end == TimberEnd.TOP else end
    timber1 = create_timber(length=length, size=create_v2(*size), bottom_position=bottom,
                            length_direction=along, width_direction=create_v3(0, 1, 0), ticket="timber1")
    timber2 = create_timber(length=length, size=create_v2(*size), bottom_position=create_v3(-inches(16), 0, 0),
                            length_direction=create_v3(1, 0, 0), width_direction=create_v3(0, 1, 0), ticket="timber2")
    return SpliceJointTimberArrangement(
        timber1=timber1, timber2=timber2, timber1_end=timber1_end, timber2_end=TimberEnd.BOTTOM,
        front_face_on_timber1=front, top_face_on_timber1=top)


class Scarf:
    """
    A cut joint, probed at (u, v, w): into timber1 from the keys, toward the top face from the front
    face's joint centerline, toward the front face from the top face's.
    """

    def __init__(self, timber1_end=TimberEnd.TOP, front=TimberLongFace.FRONT, top=None, **kwargs):
        arrangement = splice(timber1_end, front, top)
        self.timber1, self.timber2 = arrangement.timber1, arrangement.timber2
        self.joint = CUT(arrangement, **{**dict(
            scarf_length=BETWEEN_SHOULDERS, rebated_shoulder_depth=SHOULDER, dado_depth=DADO_DEPTH,
            front_face_joint_centerline_lateral_distance_from_outer_face=FRONT_WALL,
            top_face_joint_centerline_lateral_distance_from_outer_face=TOP_WALL,
            joint_center_relative_to_timber1_end=CENTER), **kwargs})
        top = top or front.rotate_right()
        self.height = float(self.timber1.get_size_in_face_normal_axis(top))
        self.depth = float(self.timber1.get_size_in_face_normal_axis(front))
        # From the joint centerlines to the top and front faces.
        self.to_top = self.height - float(FRONT_WALL)
        self.to_front = self.depth - float(TOP_WALL)
        self.axes = [as_ndarray(d) for d in (-self.timber1.get_face_direction_global(timber1_end),
                                             self.timber1.get_face_direction_global(top),
                                             self.timber1.get_face_direction_global(front))]
        self.center = (np.array([float(inches(4)), 0, 0]) + self.axes[0] * float(CENTER)
                       + self.axes[1] * (float(FRONT_WALL) - self.height / 2) + self.axes[2] * (float(TOP_WALL) - self.depth / 2))
        self.bodies = {t.ticket.path: (t, CutTimber.from_joints(t, [self.joint]).render_timber_with_cuts_csg_local())
                       for t in (self.timber1, self.timber2)}
        self.pegs = self.joint.jointAccessories

    def owners(self, u, v, w):
        """Return what holds the point: timber names and key names."""
        point = create_v3(*(self.center + sum(axis * float(x) for axis, x in zip(self.axes, (u, v, w)))))
        found = [name for name, (timber, body) in self.bodies.items() if body.contains_point(timber.transform.global_to_local(point))]
        for name, peg in self.pegs.items():
            assert isinstance(peg, (Peg, CSGAccessory))
            if peg.get_csg_local().contains_point(peg.transform.global_to_local(point)):
                found.append(name)
        return found

    def in_the_shared_corner(self, u, v, w):
        """Return whether the point may be in the empty corner the two key holes share."""
        reach = float(DADO)
        return abs(u) < float(SHOULDER) and abs(v) < reach and abs(w) < reach


@pytest.mark.parametrize("timber1_end, front, top", ORIENTATIONS)
def test_every_point_is_in_one_timber_or_one_key(timber1_end, front, top):
    scarf = Scarf(timber1_end, front, top)
    rng = np.random.default_rng(0)
    for _ in range(600):
        u = rng.uniform(-0.7, 0.7) * float(SCARF)
        v = rng.uniform(-0.98 * float(FRONT_WALL), 0.98 * scarf.to_top)
        w = rng.uniform(-0.98 * float(TOP_WALL), 0.98 * scarf.to_front)
        owners = scarf.owners(u, v, w)
        assert len(owners) == 1 or (owners == [] and scarf.in_the_shared_corner(u, v, w)), (u, v, w)


def test_every_point_is_in_one_timber_or_one_key_with_a_wide_key():
    scarf = Scarf(rebated_shoulder_width=inches(2))
    assert all(isinstance(peg, CSGAccessory) for peg in scarf.pegs.values())
    assert all(isinstance(peg, Peg) for peg in Scarf().pegs.values())
    rng = np.random.default_rng(1)
    for _ in range(600):
        u = rng.uniform(-0.7, 0.7) * float(SCARF)
        v = rng.uniform(-0.98 * float(FRONT_WALL), 0.98 * scarf.to_top)
        w = rng.uniform(-0.98 * float(TOP_WALL), 0.98 * scarf.to_front)
        owners = scarf.owners(u, v, w)
        assert len(owners) == 1 or (owners == [] and abs(u) < 2 * float(SHOULDER) and abs(v) < DADO and abs(w) < DADO), (u, v, w)


@pytest.mark.parametrize("timber1_end, front, top", ORIENTATIONS)
def test_timber1_is_the_tongue_in_the_front_top_corner(timber1_end, front, top):
    scarf = Scarf(timber1_end, front, top)
    above, ahead, below, behind = 0.8 * scarf.to_top, 0.8 * scarf.to_front, -0.8 * float(FRONT_WALL), -0.8 * float(TOP_WALL)
    for u in (-inches(4), inches(4)):
        assert scarf.owners(u, above, ahead) == ["timber1"]
        assert scarf.owners(u, above, behind) == ["timber2"]
        assert scarf.owners(u, below, ahead) == ["timber2"]
        assert scarf.owners(u, below, behind) == ["timber2"]


def test_the_back_and_bottom_faces_show_one_square_line():
    scarf = Scarf()
    bottom, back = -0.99 * float(FRONT_WALL), -0.99 * float(TOP_WALL)
    line = float(SCARF) / 2 - DADO_DEPTH
    for v, w in [(bottom, 0.9 * scarf.to_front), (bottom, 0), (bottom, back), (0, back), (0.9 * scarf.to_top, back)]:
        for u in np.linspace(-0.7, 0.7, 29) * float(SCARF):
            if abs(u - line) > 1e-3:
                assert scarf.owners(u, v, w) == (["timber1"] if u > line else ["timber2"]), (u, v, w)


def test_both_scarfs_hook_at_the_rebated_shoulders():
    scarf = Scarf()
    low, mid, high = -float(inches(1, 4)), float(inches(1, 4)), float(inches(3, 4))
    # Seen on the front face, then on the top face: timber1's tongue is thicker on the tip side of the keys.
    for at in (lambda u, x: (u, x, 0.6 * scarf.to_front), lambda u, x: (u, 0.6 * scarf.to_top, x)):
        assert scarf.owners(*at(-inches(1), low)) == ["timber1"]
        assert scarf.owners(*at(inches(1), low)) == ["timber2"]
        assert scarf.owners(*at(inches(1), mid)) == ["timber2"]
        assert scarf.owners(*at(inches(1), high)) == ["timber1"]


def test_a_key_enters_from_each_face_and_stops_short_of_the_other():
    scarf = Scarf()
    assert scarf.owners(0, 0, 0.6 * scarf.to_front) == ["front_peg"]
    assert scarf.owners(0, 0, 1.1 * scarf.to_front) == ["front_peg"]
    assert scarf.owners(0, 0.6 * scarf.to_top, 0) == ["top_peg"]
    assert scarf.owners(0, 1.1 * scarf.to_top, 0) == ["top_peg"]
    # The corner the two holes share is empty, and the L closes both holes.
    assert scarf.owners(0, 0, 0) == []
    assert scarf.owners(0, 0, -0.6 * float(TOP_WALL)) == ["timber2"]
    assert scarf.owners(0, -0.6 * float(FRONT_WALL), 0) == ["timber2"]


def test_the_joint_centerlines_set_the_thickness_of_the_l():
    thin, thick = Scarf(), Scarf(front_face_joint_centerline_lateral_distance_from_outer_face=inches(5, 2),
                                 top_face_joint_centerline_lateral_distance_from_outer_face=inches(2))
    u = float(SCARF) / 2 - DADO_DEPTH - float(inches(1, 10))
    low, high = float(inches(1, 4)), float(inches(3, 4))
    # Just past timber1's shoulder the scarf is on the joint centerline; probes are from the thin joint's.
    assert thin.owners(u, low, 0.6 * thin.to_front) == ["timber1"]
    assert thick.owners(u, low, 0.6 * thin.to_front) == ["timber2"]
    assert thick.owners(u, high, 0.6 * thin.to_front) == ["timber1"]
    assert thin.owners(u, 0.6 * thin.to_top, low) == ["timber1"]
    assert thick.owners(u, 0.6 * thin.to_top, low) == ["timber2"]
    assert thick.owners(u, 0.6 * thin.to_top, high) == ["timber1"]


def test_the_tip_tongues_follow_both_scarfs():
    scarf = Scarf()
    half, inside, thin, thick = float(SCARF) / 2, DADO_DEPTH / 2, DADO / 2, DADO * 1.25
    # Timber1's tip: a strip along each scarf, housed by timber2.
    tip = -half + inside
    assert scarf.owners(tip, thin, 0.9 * scarf.to_front) == ["timber1"]
    assert scarf.owners(tip, 0.9 * scarf.to_top, thin) == ["timber1"]
    assert scarf.owners(tip, thick, thick) == ["timber2"]
    assert scarf.owners(tip - DADO_DEPTH, thin, thin) == ["timber2"]
    # Timber2's tip: the same around the outside of the corner, in timber1's shoulder.
    tip = half - inside
    assert scarf.owners(tip, -thin, 0.9 * scarf.to_front) == ["timber2"]
    assert scarf.owners(tip, 0.9 * scarf.to_top, -thin) == ["timber2"]
    assert scarf.owners(tip, -thin, -thin) == ["timber2"]
    assert scarf.owners(tip, -thick, 0.9 * scarf.to_front) == ["timber1"]
    assert scarf.owners(tip, 0.9 * scarf.to_top, -thick) == ["timber1"]
    assert scarf.owners(tip + DADO_DEPTH, -thin, -thin) == ["timber1"]


def test_the_timbers_come_apart_along_both_scarfs():
    scarf = Scarf()
    (direction, distance, exact), (sideways, _, _) = slides_of(scarf.joint, "timber1", "timber2")
    lean = float(SHOULDER) / float(SCARF)
    run = np.sqrt(1 - lean ** 2)
    assert direction @ scarf.axes[0] > 0
    # Square to both scarf faces' normals.
    assert abs(direction @ (lean * scarf.axes[0] + run * scarf.axes[1])) < 1e-9
    assert abs(direction @ (lean * scarf.axes[0] + run * scarf.axes[2])) < 1e-9
    # Far enough along the timbers for the tongues to clear the dadoes, then off sideways.
    assert exact and distance * (direction @ scarf.axes[0]) == pytest.approx(DADO_DEPTH)
    assert abs(sideways @ scarf.axes[0]) < 1e-9


@pytest.mark.parametrize("kwargs, message", [
    (dict(rebated_shoulder_depth=inches(0)), "rebated_shoulder_depth must be positive"),
    (dict(dado_depth=inches(0)), "dado_depth must be positive"),
    (dict(scarf_length=inches(1, 2)), "rebated_shoulder_depth must be less than scarf_length"),
    (dict(rebated_shoulder_width=inches(0)), "rebated_shoulder_width must be positive"),
    (dict(rebated_shoulder_width=inches(14)), "dado_depth must end short of the rebated shoulders"),
    (dict(front_face_joint_centerline_lateral_distance_from_outer_face=inches(1, 2)),
     "front_face_joint_centerline_lateral_distance_from_outer_face must be more than"),
    (dict(top_face_joint_centerline_lateral_distance_from_outer_face=inches(11, 2)),
     "top_face_joint_centerline_lateral_distance_from_outer_face must leave"),
])
def test_bad_sizes_are_refused(kwargs, message):
    with pytest.raises(KumikiArrangementError, match=message):
        Scarf(**kwargs)


def test_the_top_face_must_be_next_to_the_front_face():
    with pytest.raises(KumikiArrangementError, match="adjacent"):
        Scarf(front=TimberLongFace.FRONT, top=TimberLongFace.BACK)


def test_the_timbers_must_share_a_centerline():
    arrangement = splice()
    moved = create_timber(length=inches(40), size=create_v2(W, H), bottom_position=create_v3(-inches(16), inches(1), 0),
                          length_direction=create_v3(1, 0, 0), width_direction=create_v3(0, 1, 0), ticket="timber2")
    with pytest.raises(KumikiArrangementError, match="coaxial"):
        basic.cut_basic_practice_L_shaped_dadoed_and_rebated_scarf_joint_on_coaxial_matched_timbers(
            replace(arrangement, timber2=moved))


def test_hakosen_tsugi_wants_square_timbers():
    kwargs = dict(scarf_length=BETWEEN_SHOULDERS, rebated_shoulder_depth=inches(1, 2), dado_depth=inches(1, 2),
                  front_face_joint_centerline_lateral_distance_from_outer_face=inches(4, 3),
                  top_face_joint_centerline_lateral_distance_from_outer_face=inches(4, 3))
    joint = cut_practice_hakosen_tsugi_on_coaxial_matched_square_timbers(splice(size=(W, W)), **kwargs)
    assert set(joint.jointAccessories) == {"front_peg", "top_peg"}
    with pytest.raises(KumikiArrangementError, match="square"):
        cut_practice_hakosen_tsugi_on_coaxial_matched_square_timbers(splice(), **kwargs)
    with pytest.raises(KumikiArrangementError, match="square"):
        cut_basic_practice_hakosen_tsugi_on_coaxial_matched_square_timbers(splice())


def sizes_passed_by_the_basic_version(monkeypatch, cut, arrangement):
    seen = {}
    monkeypatch.setattr(basic, "cut_practice_L_shaped_dadoed_and_rebated_scarf_joint_on_coaxial_matched_timbers",
                        lambda arrangement, **kwargs: seen.update(kwargs))
    cut(arrangement)
    return {name: float(value) for name, value in seen.items()}


def test_the_basic_hakosen_tsugi_follows_the_book(monkeypatch):
    width = float(W)
    seen = sizes_passed_by_the_basic_version(
        monkeypatch, basic.cut_basic_practice_hakosen_tsugi_on_coaxial_matched_square_timbers, splice(size=(W, W)))
    assert seen["scarf_length"] == pytest.approx(2.5 * width - width / 4)
    assert seen["dado_depth"] == pytest.approx(width / 8)
    assert seen["front_face_joint_centerline_lateral_distance_from_outer_face"] == pytest.approx(width / 3)
    assert seen["top_face_joint_centerline_lateral_distance_from_outer_face"] == pytest.approx(width / 3)
    # The dado width, the shoulder depth measured across the timber, is a sixth of the face.
    lean = seen["rebated_shoulder_depth"] / (seen["scarf_length"] + 2 * seen["dado_depth"])
    assert seen["rebated_shoulder_depth"] / np.sqrt(1 - lean ** 2) == pytest.approx(width / 6)


def test_the_basic_version_sizes_oblong_timbers_from_both_faces(monkeypatch):
    # FRONT's normal is along the 6" height, so the front face is 4" wide and the top face 6".
    narrow, wide = float(W), float(H)
    seen = sizes_passed_by_the_basic_version(
        monkeypatch, basic.cut_basic_practice_L_shaped_dadoed_and_rebated_scarf_joint_on_coaxial_matched_timbers, splice())
    assert seen["scarf_length"] == pytest.approx(2.5 * wide - narrow / 4)
    # No deeper than the keys are wide, or the timbers could not close up to come apart.
    assert seen["dado_depth"] == pytest.approx(narrow / 8)
    lean = seen["rebated_shoulder_depth"] / (seen["scarf_length"] + 2 * seen["dado_depth"])
    dado = seen["rebated_shoulder_depth"] / np.sqrt(1 - lean ** 2)
    assert dado == pytest.approx(narrow / 6)
    assert seen["front_face_joint_centerline_lateral_distance_from_outer_face"] == pytest.approx(narrow / 2 - dado)
    assert seen["top_face_joint_centerline_lateral_distance_from_outer_face"] == pytest.approx(wide / 2 - dado)


def test_the_basic_version_cuts_two_keys():
    joint = basic.cut_basic_practice_L_shaped_dadoed_and_rebated_scarf_joint_on_coaxial_matched_timbers(splice())
    assert set(joint.cuttings) == {"timber1", "timber2"}
    assert all(isinstance(peg, Peg) for peg in joint.jointAccessories.values())
