"""Ten mortise and tenon joints on the same two timbers, one after another, taken apart.

`mortise_and_tenon_tour_assembled` is the same shot with the joints together: the two are made to
be laid one over the other, this one in the lower part of the picture and that one in the upper.
"""

from dataclasses import replace

from kumiki import *
from kumiki.example_shavings import create_canonical_example_butt_joint_timbers
from kumiki.rule import degrees, inches, mm
from kumiki.timber import PegShape, TimberLongFace
from tools.shorts.shot import Segment, Shot, State, Tween

# Seconds each joint is shown, and how far the camera swings round it and back.
EACH = 2.6
SWING = 200


def _timbers():
    return create_canonical_example_butt_joint_timbers(timber_length=inches(20))


def _tenon(timbers=None, **given):
    """Cut the plain joint, a 3 inch tenon in a 3 1/2 inch mortise, with `given` changed."""
    values = dict(tenon_width_relative_to_joint=inches(3), tenon_height_relative_to_joint=inches(5, 4),
                  tenon_length=inches(3), mortise_depth=inches(7, 2))
    values.update(given)
    return cut_mortise_and_tenon_joint_on_face_aligned_timbers(timbers or _timbers(), **values)


def _pegged(shape, positions, size=inches(3, 4)):
    return _tenon(peg_parameters=SimplePegParameters(shape=shape, peg_positions=positions, size=size))


def _through_wedged():
    return _tenon(tenon_length=inches(21, 4), mortise_depth=None, wedge_parameters=WedgeParameters(
        wedge_orientation=WedgeOrientation.SPREAD_Y, paired_edge_inset=inches(1, 2), wedge_length=inches(3, 2),
        wedge_angle=degrees(8), tenon_kerf_size=mm(2), mortise_side_angle=degrees(2)))


def _tusked():
    arrangement = replace(_timbers(), top_face_on_butt_timber=TimberLongFace.FRONT)
    return cut_practice_tusked_mortise_and_tenon_joint_on_plane_aligned_timbers(
        arrangement, tenon_width_relative_to_joint=inches(3), tenon_height_relative_to_joint=inches(2),
        tenon_length_past_opposite_shoulder=inches(3),
        tusk_parameters=TuskParameters(tusk_thickness=inches(3, 2), tusk_small_width=inches(1), tusk_angle=degrees(10),
                                       tusk_tip_stickout=inches(1), tusk_back_stickout=inches(1)))


def _blind_wedged():
    return _tenon(wedge_parameters=WedgeParameters(
        wedge_orientation=WedgeOrientation.SPREAD_Y, paired_edge_inset=inches(1, 2), wedge_angle=degrees(8),
        wedge_length=inches(5, 4), wedge_extra_length=inches(1, 2), tenon_kerf_size=mm(2),
        mortise_side_angle=degrees(5)))


def _twin():
    timbers = _timbers()
    tenons = [_tenon(timbers, tenon_position=create_v2(0, offset), tenon_width_relative_to_joint=inches(1),
                     tenon_height_relative_to_joint=inches(5, 2), tenon_length=inches(2), mortise_depth=inches(9, 4),
                     relief=None, inset_shoulder_relief_style=InsetShoulderReliefStyle.NoRelief)
              for offset in (inches(-5, 4), inches(5, 4))]
    return merge_mortise_and_tenon_joints(tenons)


# (what to call it, how to cut it), in the order shown.
VARIANTS = [
    ("Blind tenon", _tenon),
    ("Through tenon", lambda: _tenon(tenon_length=inches(6), mortise_depth=None)),
    ("Square peg", lambda: _pegged(PegShape.SQUARE, [(inches(1), scalar(0))])),
    ("Round peg", lambda: _pegged(PegShape.ROUND, [(inches(1), scalar(0))])),
    ("Three pegs", lambda: _pegged(PegShape.ROUND, [(inches(3, 4), inches(-1)), (inches(3, 2), scalar(0)),
                                                    (inches(3, 4), inches(1))], size=inches(9, 16))),
    ("Wedged through tenon", _through_wedged),
    ("Tusk tenon", _tusked),
    ("Blind wedged tenon", _blind_wedged),
    ("Twin tenon", _twin),
    ("Round tenon", lambda: _tenon(tenon_width_relative_to_joint=inches(2), tenon_height_relative_to_joint=inches(2),
                                   use_round_tenon=True)),
]


def build(variant):
    return VARIANTS[variant][1]()


def segments():
    """One segment a joint: it changes at once, and the camera swings out for one and back for the next."""
    return [Segment(EACH, params={"variant": Tween(index, seconds=0)}, azimuth=SWING * ((index + 1) % 2))
            for index in range(len(VARIANTS))]


SHOT = Shot(
    title="Mortise and tenon 枘差し",
    name="mortise_and_tenon_tour",
    build=build,
    frame_on="everything",
    start=State(assembly=1, zoom=0.92, params={"variant": 0}),
    # Low in the picture: the assembled joint goes above it.
    lift=-0.10,
    description="Ten mortise and tenon joints on the same two timbers: " + ", ".join(name.lower() for name, _ in VARIANTS) + ".",
    segments=segments(),
)
