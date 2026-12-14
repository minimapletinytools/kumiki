"""
Tests for cut_practice_stub_tenoned_scarf_joint_on_aligned_timbers
"""

from typing import Any, Dict

import numpy as np
import pytest
from kumiki import *
from kumiki.construction import KumikiArrangementError
from kumiki.rule import as_ndarray

CUT = cut_practice_stub_tenoned_scarf_joint_on_aligned_timbers
SCARF, SHOULDER, STEP, CENTER = inches(14), inches(1), inches(1), inches(10)
STUB_WIDTH, STUB_DEPTH, PIN, PIN_LENGTH = inches(1), inches(3, 4), inches(1), inches(2)
ORIENTATIONS = [
    (TimberEnd.TOP, TimberLongFace.FRONT, None),
    (TimberEnd.TOP, TimberLongFace.FRONT, TimberLongFace.LEFT),
    (TimberEnd.TOP, TimberLongFace.RIGHT, TimberLongFace.FRONT),
    (TimberEnd.BOTTOM, TimberLongFace.BACK, None),
]


class Scarf:
    """A cut joint, probed at (u, v, w): into timber1 from the joint center, toward the top face, toward the front face."""

    def __init__(self, timber1_end=TimberEnd.TOP, front=TimberLongFace.FRONT, top=None, **kwargs):
        length = inches(40)
        along = create_v3(1, 0, 0) if timber1_end == TimberEnd.TOP else create_v3(-1, 0, 0)
        end = create_v3(inches(4), 0, 0)
        bottom = end - along * length if timber1_end == TimberEnd.TOP else end
        self.timber1 = create_timber(length=length, size=create_v2(inches(4), inches(6)), bottom_position=bottom,
                                     length_direction=along, width_direction=create_v3(0, 1, 0), ticket="timber1")
        self.timber2 = create_timber(length=length, size=create_v2(inches(4), inches(6)), bottom_position=create_v3(-inches(16), 0, 0),
                                     length_direction=create_v3(1, 0, 0), width_direction=create_v3(0, 1, 0), ticket="timber2")
        arrangement = SpliceJointTimberArrangement(
            timber1=self.timber1, timber2=self.timber2, timber1_end=timber1_end, timber2_end=TimberEnd.BOTTOM,
            front_face_on_timber1=front, top_face_on_timber1=top)
        sizes: Dict[str, Any] = dict(
            scarf_length=SCARF, shoulder_height=SHOULDER, step_length=STEP,
            stub_tenons=SpliceLapStubTenonParameters.single_stub_tenon(STUB_WIDTH), stub_tenon_depth=STUB_DEPTH,
            joint_center_relative_to_timber1_end=CENTER, pin_size=PIN, pin_length=PIN_LENGTH)
        self.joint = CUT(arrangement, **{**sizes, **kwargs})
        top = top or front.rotate_right()
        self.half_height = float(self.timber1.get_size_in_face_normal_axis(top)) / 2
        self.half_depth = float(self.timber1.get_size_in_face_normal_axis(front)) / 2
        self.axes = [as_ndarray(d) for d in (-self.timber1.get_face_direction_global(timber1_end),
                                             self.timber1.get_face_direction_global(top),
                                             self.timber1.get_face_direction_global(front))]
        self.center = as_ndarray(end) + self.axes[0] * float(CENTER)
        self.bodies = {t.ticket.path: (t, CutTimber.from_joints(t, [self.joint]).render_timber_with_cuts_csg_local())
                       for t in (self.timber1, self.timber2)}
        self.pins = self.joint.jointAccessories

    def owners(self, u, v, w):
        """Return what holds the point: timber names and pin names."""
        point = create_v3(*(self.center + sum(axis * float(x) for axis, x in zip(self.axes, (u, v, w)))))
        found = [name for name, (timber, body) in self.bodies.items() if body.contains_point(timber.transform.global_to_local(point))]
        for name, pin in self.pins.items():
            assert isinstance(pin, Peg)
            if pin.get_csg_local().contains_point(pin.transform.global_to_local(point)):
                found.append(name)
        return found


@pytest.mark.parametrize("timber1_end, front, top", ORIENTATIONS)
def test_every_point_is_in_one_timber_or_a_pin(timber1_end, front, top):
    scarf = Scarf(timber1_end, front, top)
    rng = np.random.default_rng(0)
    for _ in range(600):
        u = rng.uniform(-0.7, 0.7) * float(SCARF)
        v, w = rng.uniform(-0.98, 0.98) * scarf.half_height, rng.uniform(-0.98, 0.98) * scarf.half_depth
        assert len(scarf.owners(u, v, w)) == 1, (u, v, w)


@pytest.mark.parametrize("timber1_end, front, top", ORIENTATIONS)
def test_timber1_is_below_the_scarf_and_the_step_hooks(timber1_end, front, top):
    scarf = Scarf(timber1_end, front, top)
    h, d = scarf.half_height, 0.8 * scarf.half_depth
    half, shoulder, half_step = float(SCARF) / 2, float(SHOULDER), float(STEP) / 2
    # Either side of each shoulder, in the tip that meets it.
    assert scarf.owners(0.95 * half, h - 0.5 * shoulder, d) == ["timber2"]
    assert scarf.owners(1.05 * half, h - 0.5 * shoulder, d) == ["timber1"]
    assert scarf.owners(-0.95 * half, -h + 0.5 * shoulder, d) == ["timber1"]
    assert scarf.owners(-1.05 * half, -h + 0.5 * shoulder, d) == ["timber2"]
    # At 45 degrees the step rises its own length toward timber1's tip: timber1 is higher past it.
    assert scarf.owners(1.2 * half_step, -0.3 * half_step, d) == ["timber2"]
    assert scarf.owners(-1.2 * half_step, 0.3 * half_step, d) == ["timber1"]
    # The step's face passes through the joint center.
    assert scarf.owners(0.2 * half_step, 0, d) == ["timber2"]
    assert scarf.owners(-0.2 * half_step, 0, d) == ["timber1"]


def test_the_stub_tenons_enter_the_shoulders():
    scarf = Scarf()
    h, half = scarf.half_height, float(SCARF) / 2
    inside, beside = 0.4 * float(STUB_WIDTH), 0.6 * float(STUB_WIDTH)
    middle, past = half + 0.5 * float(STUB_DEPTH), half + 1.1 * float(STUB_DEPTH)
    low, high = -h + 0.5 * float(SHOULDER), h - 0.5 * float(SHOULDER)
    assert scarf.owners(-middle, low, inside) == ["timber1"]
    assert scarf.owners(-middle, low, beside) == ["timber2"]
    assert scarf.owners(-past, low, inside) == ["timber2"]
    assert scarf.owners(middle, high, inside) == ["timber2"]
    assert scarf.owners(middle, high, beside) == ["timber1"]
    assert scarf.owners(past, high, inside) == ["timber1"]
    # Above the tip's height the shoulder is whole.
    assert scarf.owners(-middle, low + float(SHOULDER), inside) == ["timber2"]

    plain = Scarf(stub_tenons=None)
    assert plain.owners(-middle, low, inside) == ["timber2"]
    assert plain.owners(middle, high, inside) == ["timber1"]


def test_each_pin_is_half_in_each_timber():
    scarf = Scarf()
    assert sorted(scarf.pins) == ["pin_1", "pin_2"]
    half, half_step, h = float(SCARF) / 2, float(STEP) / 2, scarf.half_height
    u = half_step + (half - half_step) / 2
    v = ((h - float(SHOULDER)) - half_step) / 2
    reach = 0.45 * float(PIN_LENGTH)
    for name, sign in (("pin_1", 1), ("pin_2", -1)):
        assert scarf.owners(sign * u, sign * v + reach, 0) == [name]
        assert scarf.owners(sign * u, sign * v - reach, 0) == [name]
        assert name not in scarf.owners(sign * u, sign * v + 1.2 * reach, 0)
        assert name not in scarf.owners(sign * u + 0.6 * float(PIN), sign * v, 0)


def test_a_steeper_step_is_taller():
    scarf = Scarf(step_angle=degrees(60))
    half_step, d = float(STEP) / 2, 0.8 * scarf.half_depth
    # Past the step's high corner, just under where a 60 degree step ends and above a 45 degree one.
    assert scarf.owners(-1.2 * half_step, 1.5 * half_step, d) == ["timber1"]
    assert Scarf().owners(-1.2 * half_step, 1.5 * half_step, d) == ["timber2"]


def test_timber2_lifts_off_timber1():
    scarf = Scarf()
    freedom = scarf.joint.cuttings[scarf.timber2.ticket.path].assembly_freedom
    assert freedom is not None
    assert len(freedom.translations) == 1
    assert np.allclose(as_ndarray(freedom.translations[0].direction), scarf.axes[1])


@pytest.mark.parametrize("kwargs, message", [
    (dict(shoulder_height=inches(0)), "shoulder_height must be positive"),
    (dict(step_length=inches(14)), "step_length must be less than scarf_length"),
    (dict(step_angle=degrees(90)), "step_angle"),
    (dict(shoulder_height=inches(3)), "no height to slope"),
    (dict(pin_length=inches(5)), "pin_length runs out"),
    (dict(stub_tenon_depth=inches(0)), "stub_tenon_depth must be positive"),
])
def test_bad_sizes_are_refused(kwargs, message):
    with pytest.raises(KumikiArrangementError, match=message):
        Scarf(**kwargs)


def test_the_basic_joint_scales_with_the_timbers():
    timber1 = create_timber(length=inches(40), size=create_v2(inches(4), inches(6)), bottom_position=create_v3(-inches(40), 0, 0),
                            length_direction=create_v3(1, 0, 0), width_direction=create_v3(0, 1, 0), ticket="timber1")
    timber2 = create_timber(length=inches(40), size=create_v2(inches(4), inches(6)), bottom_position=create_v3(0, 0, 0),
                            length_direction=create_v3(1, 0, 0), width_direction=create_v3(0, 1, 0), ticket="timber2")
    joint = cut_basic_practice_stub_tenoned_scarf_joint_on_aligned_timbers(SpliceJointTimberArrangement(
        timber1=timber1, timber2=timber2, timber1_end=TimberEnd.TOP, timber2_end=TimberEnd.BOTTOM))
    assert len(joint.cuttings) == 2
    pins = list(joint.jointAccessories.values())
    assert len(pins) == 2
    for pin in pins:
        assert isinstance(pin, Peg)
        # Front is FRONT: T is 6" and W, toward RIGHT, is 4".
        assert float(pin.size) == pytest.approx(float(inches(6)) / 4)
        assert float(pin.forward_length) == pytest.approx(float(inches(4)) / 3)
