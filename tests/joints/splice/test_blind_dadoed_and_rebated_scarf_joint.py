"""
Tests for cut_practice_blind_dadoed_and_rebated_scarf_joint_on_parallel_and_face_aligned_timbers
"""

import numpy as np
import pytest
from kumiki import *
from tests.joints.assembly_steps import slides_of
from kumiki.construction import KumikiArrangementError
from kumiki.rule import as_ndarray

CUT = cut_practice_blind_dadoed_and_rebated_scarf_joint_on_parallel_and_face_aligned_timbers
W, H = inches(4), inches(6)
SCARF, SHOULDER, DADO_DEPTH, CENTER = inches(16), inches(1), inches(3, 2), inches(10)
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


class Scarf:
    """A cut joint, probed at (u, v, w): into timber1 from the peg, toward the top face, toward the front face."""

    def __init__(self, timber1_end=TimberEnd.TOP, front=TimberLongFace.FRONT, top=None, **kwargs):
        length = inches(40)
        along = create_v3(1, 0, 0) if timber1_end == TimberEnd.TOP else create_v3(-1, 0, 0)
        end = create_v3(inches(4), 0, 0)
        bottom = end - along * length if timber1_end == TimberEnd.TOP else end
        self.timber1 = create_timber(length=length, size=create_v2(W, H), bottom_position=bottom,
                                     length_direction=along, width_direction=create_v3(0, 1, 0), ticket="timber1")
        self.timber2 = create_timber(length=length, size=create_v2(W, H), bottom_position=create_v3(-inches(16), 0, 0),
                                     length_direction=create_v3(1, 0, 0), width_direction=create_v3(0, 1, 0), ticket="timber2")
        arrangement = SpliceJointTimberArrangement(
            timber1=self.timber1, timber2=self.timber2, timber1_end=timber1_end, timber2_end=TimberEnd.BOTTOM,
            front_face_on_timber1=front, top_face_on_timber1=top)
        self.joint = CUT(arrangement, **{**dict(rebated_shoulder_depth=SHOULDER, scarf_length=BETWEEN_SHOULDERS, dado_depth=DADO_DEPTH,
                                               joint_center_relative_to_timber1_end=CENTER), **kwargs})
        top = top or front.rotate_right()
        self.half_height = float(self.timber1.get_size_in_face_normal_axis(top)) / 2
        self.half_depth = float(self.timber1.get_size_in_face_normal_axis(front)) / 2
        self.axes = [as_ndarray(d) for d in (-self.timber1.get_face_direction_global(timber1_end),
                                             self.timber1.get_face_direction_global(top),
                                             self.timber1.get_face_direction_global(front))]
        self.center = as_ndarray(end) + self.axes[0] * float(CENTER)
        self.bodies = {t.ticket.path: (t, CutTimber.from_joints(t, [self.joint]).render_timber_with_cuts_csg_local())
                       for t in (self.timber1, self.timber2)}
        peg = self.joint.jointAccessories["peg"]
        assert isinstance(peg, (Peg, CSGAccessory))
        self.peg = peg

    def owners(self, u, v, w):
        """Return what holds the point: timber names, and "peg" for the peg."""
        point = create_v3(*(self.center + sum(axis * float(x) for axis, x in zip(self.axes, (u, v, w)))))
        found = [name for name, (timber, body) in self.bodies.items() if body.contains_point(timber.transform.global_to_local(point))]
        if self.peg.get_csg_local().contains_point(self.peg.transform.global_to_local(point)):
            found.append("peg")
        return found


@pytest.mark.parametrize("timber1_end, front, top", ORIENTATIONS)
def test_every_point_is_in_one_timber_or_the_peg(timber1_end, front, top):
    scarf = Scarf(timber1_end, front, top, top_side_middle_cut_lateral_offset=inches(1, 4))
    rng = np.random.default_rng(0)
    for _ in range(600):
        u = rng.uniform(-0.7, 0.7) * float(SCARF)
        v, w = rng.uniform(-0.98, 0.98) * scarf.half_height, rng.uniform(-0.98, 0.98) * scarf.half_depth
        assert len(scarf.owners(u, v, w)) == 1, (u, v, w)


@pytest.mark.parametrize("kwargs", [
    dict(rebated_shoulder_width=inches(2)),
    dict(rebated_shoulder_width=inches(1, 2)),
    dict(top_dado_width=inches(1, 2)),
    dict(rebated_shoulder_width=inches(3, 2), top_dado_width=inches(3, 2)),
], ids=["wide hole", "narrow hole", "thin top dado", "both"])
def test_every_point_is_in_one_timber_or_the_peg_with_the_widths_set(kwargs):
    scarf = Scarf(**kwargs)
    rng = np.random.default_rng(1)
    for _ in range(600):
        u = rng.uniform(-0.7, 0.7) * float(SCARF)
        v, w = rng.uniform(-0.98, 0.98) * scarf.half_height, rng.uniform(-0.98, 0.98) * scarf.half_depth
        assert len(scarf.owners(u, v, w)) == 1, (u, v, w)


def test_the_peg_hole_is_as_wide_as_the_rebated_shoulder_width():
    width = inches(2)
    scarf = Scarf(rebated_shoulder_width=width)
    assert isinstance(scarf.peg, CSGAccessory)
    assert isinstance(Scarf().peg, Peg)
    # Along the scarf from the peg's center, at mid depth of the front half.
    angle = float(np.arcsin(float(SHOULDER) / float(SCARF)))
    along = lambda distance: (float(distance) * np.cos(angle), -float(distance) * np.sin(angle), 0.5 * scarf.half_depth)
    assert scarf.owners(*along(0.45 * width)) == ["peg"]
    assert scarf.owners(*along(-0.45 * width)) == ["peg"]
    assert scarf.owners(*along(0.55 * width)) != ["peg"]
    assert scarf.owners(*along(-0.55 * width)) != ["peg"]


def test_the_top_dado_width_is_the_tip_tongues_thickness_on_the_top_face():
    thin = inches(1, 2)
    scarf = Scarf(top_dado_width=thin)
    h, tip = scarf.half_height, -float(SCARF) / 2 + DADO_DEPTH / 2
    assert float(thin) < DADO
    assert scarf.owners(tip, 0.9 * h, 0.9 * float(thin)) == ["timber1"]
    assert scarf.owners(tip, 0.9 * h, 1.1 * float(thin)) == ["timber2"]
    # Unset, it is the front dado width.
    assert Scarf().owners(tip, 0.9 * h, 1.1 * float(thin)) == ["timber1"]


@pytest.mark.parametrize("timber1_end, front, top", ORIENTATIONS)
def test_timber1_is_the_tongue_in_the_front_top_corner(timber1_end, front, top):
    scarf = Scarf(timber1_end, front, top)
    h, d = scarf.half_height, scarf.half_depth
    for u in (-inches(4), inches(4)):
        assert scarf.owners(u, 0.8 * h, 0.5 * d) == ["timber1"]
        assert scarf.owners(u, 0.8 * h, -0.5 * d) == ["timber2"]
        assert scarf.owners(u, -0.8 * h, 0.5 * d) == ["timber2"]
        assert scarf.owners(u, -0.8 * h, -0.5 * d) == ["timber2"]


def test_the_back_and_bottom_faces_show_one_square_line():
    scarf = Scarf()
    h, d = scarf.half_height, scarf.half_depth
    line = float(SCARF) / 2 - DADO_DEPTH
    for v, w in [(-0.99 * h, 0.9 * d), (-0.99 * h, 0), (-0.99 * h, -0.9 * d), (0, -0.99 * d), (0.9 * h, -0.99 * d)]:
        for u in np.linspace(-0.7, 0.7, 29) * float(SCARF):
            if abs(u - line) > 1e-3:
                assert scarf.owners(u, v, w) == (["timber1"] if u > line else ["timber2"]), (u, v, w)


def test_the_scarf_hooks_at_the_rebated_shoulders():
    scarf = Scarf()
    d = scarf.half_depth
    # Timber1's tongue is thicker on the tip side of the peg than on its shoulder side.
    assert scarf.owners(-inches(1), -inches(1, 4), 0.5 * d) == ["timber1"]
    assert scarf.owners(inches(1), -inches(1, 4), 0.5 * d) == ["timber2"]
    assert scarf.owners(inches(1), inches(1, 4), 0.5 * d) == ["timber2"]
    assert scarf.owners(inches(1), inches(3, 4), 0.5 * d) == ["timber1"]


def test_the_peg_hole_stops_at_the_middle_cut():
    scarf = Scarf()
    d = scarf.half_depth
    assert scarf.owners(0, 0, 0.5 * d) == ["peg"]
    assert scarf.owners(0, 0, 1.2 * d) == ["peg"]
    assert scarf.owners(0, 0, -0.1 * d) == ["timber2"]


def test_the_middle_cut_moves_away_from_the_front_face():
    offset = inches(1, 2)
    scarf = Scarf(top_side_middle_cut_lateral_offset=offset)
    h = scarf.half_height
    assert scarf.owners(0, 0.8 * h, -float(offset) + 1e-3) == ["timber1"]
    assert scarf.owners(0, 0.8 * h, -float(offset) - 1e-3) == ["timber2"]


def test_the_tip_tongues_follow_both_faces_of_the_scarf():
    scarf = Scarf()
    h, d = scarf.half_height, scarf.half_depth
    half, inside, thin, thick = float(SCARF) / 2, DADO_DEPTH / 2, float(DADO) / 2, float(DADO) * 1.5
    # Timber1's tip: a strip along the scarf and one along the middle cut, housed by timber2.
    tip = -half + inside
    assert scarf.owners(tip, thin, 0.9 * d) == ["timber1"]
    assert scarf.owners(tip, 0.9 * h, thin) == ["timber1"]
    assert scarf.owners(tip, thick, thick) == ["timber2"]
    assert scarf.owners(tip - DADO_DEPTH, thin, thin) == ["timber2"]
    # Timber2's tip: the same around the outside of the corner, in timber1's shoulder.
    tip = half - inside
    assert scarf.owners(tip, -thin, 0.9 * d) == ["timber2"]
    assert scarf.owners(tip, 0.9 * h, -thin) == ["timber2"]
    assert scarf.owners(tip, -thin, -thin) == ["timber2"]
    assert scarf.owners(tip, -thick, 0.9 * d) == ["timber1"]
    assert scarf.owners(tip, 0.9 * h, -thick) == ["timber1"]
    assert scarf.owners(tip + DADO_DEPTH, -thin, -thin) == ["timber1"]


def test_the_timbers_slide_along_the_scarf_then_part_sideways():
    scarf = Scarf()
    (along, distance, exact), (sideways, _, _) = slides_of(scarf.joint, "timber1", "timber2")
    assert along @ scarf.axes[0] > 0
    assert abs(along @ scarf.axes[2]) < 1e-9
    # Far enough along the timbers for the tongues to clear the dadoes.
    assert exact and distance * (along @ scarf.axes[0]) == pytest.approx(DADO_DEPTH)
    assert abs(sideways @ scarf.axes[0]) < 1e-9


@pytest.mark.parametrize("kwargs, message", [
    (dict(rebated_shoulder_depth=inches(0)), "rebated_shoulder_depth must be positive"),
    (dict(dado_depth=inches(0)), "dado_depth must be positive"),
    (dict(scarf_length=inches(1, 2)), "rebated_shoulder_depth must be less than scarf_length"),
    (dict(rebated_shoulder_width=inches(0)), "rebated_shoulder_width must be positive"),
    (dict(top_dado_width=inches(0)), "top_dado_width must be positive"),
    (dict(rebated_shoulder_width=inches(14)), "dado_depth must end short of the rebated shoulders"),
    (dict(top_side_middle_cut_lateral_offset=inches(5, 2)), "top_side_middle_cut_lateral_offset must leave"),
    (dict(rebated_shoulder_depth=inches(2), scarf_length=inches(40)), "too large for the timber"),
])
def test_bad_sizes_are_refused(kwargs, message):
    with pytest.raises(KumikiArrangementError, match=message):
        Scarf(**kwargs)


def test_the_top_face_must_be_next_to_the_front_face():
    with pytest.raises(KumikiArrangementError, match="adjacent"):
        Scarf(front=TimberLongFace.FRONT, top=TimberLongFace.BACK)


def test_the_basic_version_cuts_a_scarf_with_a_peg():
    timbers = Scarf()
    joint = cut_basic_practice_blind_dadoed_and_rebated_scarf_joint_on_parallel_and_face_aligned_timbers(SpliceJointTimberArrangement(
        timber1=timbers.timber1, timber2=timbers.timber2, timber1_end=TimberEnd.TOP, timber2_end=TimberEnd.BOTTOM))
    assert set(joint.cuttings) == {"timber1", "timber2"}
    assert "peg" in joint.jointAccessories


def test_the_basic_version_is_sized_from_the_front_and_top_faces_widths(monkeypatch):
    import kumiki.joints.workshop.basic_joints as basic
    seen = {}
    monkeypatch.setattr(basic, "cut_practice_blind_dadoed_and_rebated_scarf_joint_on_parallel_and_face_aligned_timbers",
                        lambda arrangement, **kwargs: seen.update(kwargs))
    timbers = Scarf()
    basic.cut_basic_practice_blind_dadoed_and_rebated_scarf_joint_on_parallel_and_face_aligned_timbers(SpliceJointTimberArrangement(
        timber1=timbers.timber1, timber2=timbers.timber2, timber1_end=TimberEnd.TOP, timber2_end=TimberEnd.BOTTOM))
    # Front face FRONT, top face RIGHT: the front face is W wide and the top face H.
    assert seen == dict(scarf_length=2 * W - W / 4, rebated_shoulder_depth=W / 7, rebated_shoulder_width=W / 6, dado_depth=W / 8)


def _square_pair(size2=None, shift=0):
    size = create_v2(inches(5), inches(5))
    timber1 = create_timber(length=inches(40), size=size, bottom_position=create_v3(-inches(40), 0, 0),
                            length_direction=create_v3(1, 0, 0), width_direction=create_v3(0, 1, 0), ticket="timber1")
    timber2 = create_timber(length=inches(40), size=size2 if size2 is not None else size, bottom_position=create_v3(0, shift, 0),
                            length_direction=create_v3(1, 0, 0), width_direction=create_v3(0, 1, 0), ticket="timber2")
    return SpliceJointTimberArrangement(timber1=timber1, timber2=timber2, timber1_end=TimberEnd.TOP, timber2_end=TimberEnd.BOTTOM,
                                        front_face_on_timber1=TimberLongFace.FRONT)


def test_hako_kakushi_tsugi_is_the_same_cut_on_square_timbers():
    arrangement = _square_pair()
    sizes = dict(rebated_shoulder_depth=SHOULDER, scarf_length=BETWEEN_SHOULDERS, dado_depth=DADO_DEPTH)
    hako = cut_practice_hako_kakushi_tsugi_on_coaxial_matched_square_timbers(arrangement, **sizes)
    assert hako == CUT(arrangement, **sizes)
    basic = cut_basic_practice_hako_kakushi_tsugi_on_coaxial_matched_square_timbers(arrangement)
    assert basic == cut_basic_practice_blind_dadoed_and_rebated_scarf_joint_on_parallel_and_face_aligned_timbers(arrangement)


@pytest.mark.parametrize("arrangement, message", [
    (lambda: Scarf().joint and SpliceJointTimberArrangement(
        timber1=Scarf().timber1, timber2=Scarf().timber2, timber1_end=TimberEnd.TOP, timber2_end=TimberEnd.BOTTOM,
        front_face_on_timber1=TimberLongFace.FRONT), "square"),
    (lambda: _square_pair(size2=create_v2(inches(5), inches(6))), "matched"),
    (lambda: _square_pair(shift=inches(1)), "coaxial"),
], ids=["not square", "not matched", "not coaxial"])
def test_hako_kakushi_tsugi_wants_coaxial_matched_square_timbers(arrangement, message):
    for cut in (lambda a: cut_practice_hako_kakushi_tsugi_on_coaxial_matched_square_timbers(
                    a, rebated_shoulder_depth=SHOULDER, scarf_length=BETWEEN_SHOULDERS, dado_depth=DADO_DEPTH),
                cut_basic_practice_hako_kakushi_tsugi_on_coaxial_matched_square_timbers):
        with pytest.raises(KumikiArrangementError, match=message):
            cut(arrangement())
