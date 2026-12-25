# 🤖🤖🤖🤖🤖🤖
# Last checked on kumiki 0.9.22
"""Purpose
-------
Build a 16th century German work table: two X-shaped trestles, one stretcher tusked through the
crossing of each, and a loose plank top. No metal.

Concepts demonstrated — overview
--------------------------------
Furniture; knock-down joinery; timbers that lean; a tusked tenon through two crossed legs.

Concepts demonstrated — details
-------------------------------
Each trestle is two legs leaning across the table, cross-halved where they cross. The stretcher
runs the length of the table through the center of both crossings. At each end its tenon passes
square through both legs where they cross, which holds the X together, and a tapered key driven
down through the tenon draws the shoulder tight against the legs. The mortise through the second
leg of each X is the first leg's mortise, cut into it by a joint of the pattern's own.
The legs are cut level at the floor and under the top, and the top only
rests on them. Knock out the keys, pull the trestles off the stretcher, and the table packs flat.

Recipe notes
------------
After the work tables in Jost Amman's Book of Trades (1568), as drawn in Thomas Rettie's "Making
a tusk tenon for knockdown furniture" (https://www.his.com/~tom/sca/tusktenons.pdf). The
dimensions are ours: a 72" by 30" top, 1-1/2" thick, 30" off the floor; 5" by 2" legs whose
feet stand 22" apart across the table; a 5-1/2" by 1-3/4" stretcher with 3" tall tenons running
5" past the legs, and 1/2" keys.
"""

__title__ = {"en": "German X-trestle work table", "ja": "ドイツのX脚の作業台"}

from typing import Optional

from kumiki import *


top_size = create_v2(inches(30), inches(3, 2))
top_length = feet(6)
table_height = inches(30)
leg_size = create_v2(inches(5), inches(2))
# Across the table, between where a leg's centerline meets the floor and where it meets the top.
leg_spread = inches(22)
# Along the table, between the two trestles' centers.
trestle_spacing = inches(54)
stretcher_size = create_v2(inches(11, 2), inches(7, 4))
tenon_height = inches(3)
tenon_past_leg = inches(5)
tusk = TuskParameters(tusk_thickness=inches(1, 2), tusk_small_width=inches(3, 4),
                      tusk_angle=degrees(8), entry_face=TuskEntryFace.Top)


def _floor_cut(timber: Timber) -> Joint:
    """Return a cut that takes away all of `timber` below the floor (z = 0), leaving it standing level."""
    name = "floor_cut"
    waste = HalfSpace(normal=create_v3(0, 0, -1), offset=scalar(0), label=CutCSGLabel(name))
    return Joint(
        cuttings={timber.ticket.path: Cutting(timber=timber, negative_csg=adopt_csg(None, timber.transform, waste),
                                              label=CutCSGLabel(name))},
        ticket=JointTicket(joint_type=name),
    )


def _mortise_through(joint: Joint, mortised: Timber, other: Timber) -> Joint:
    """Return a joint that cuts into `other` the mortise `joint` cuts into `mortised`."""
    cut = joint.cuttings[mortised.ticket.path]
    assert cut.negative_csg is not None
    name = "crossing_mortise"
    return Joint(
        cuttings={other.ticket.path: Cutting(
            timber=other, negative_csg=adopt_csg(mortised.transform, other.transform, cut.negative_csg),
            label=CutCSGLabel(name))},
        ticket=JointTicket(joint_type=name),
    )


def _resting_on(top: Timber, leg: Timber, height: Numeric) -> Joint:
    """Return a joint that cuts `leg` level at `height` (world z), under `top`, which only rests on it and lifts off."""
    up = create_v3(0, 0, 1)
    waste = HalfSpace(normal=up, offset=height, label=CutCSGLabel("top_cut"))
    return Joint(
        cuttings={
            leg.ticket.path: Cutting(timber=leg, negative_csg=adopt_csg(None, leg.transform, waste),
                                     label=CutCSGLabel("top_cut"),
                                     assembly_freedom=AssemblyFreedom.translation(-up, freed_after=scalar(0))),
            top.ticket.path: Cutting(timber=top, assembly_freedom=AssemblyFreedom.translation(up, freed_after=scalar(0))),
        },
        ticket=JointTicket(joint_type="resting_on"),
    )


@frame
def x_trestle_table(k: Optional[Kiwari] = None) -> Frame:
    """Build the table along x, its trestles across y, standing on the floor at z = 0."""
    leg_top = table_height - top_size[1]
    rise = leg_top
    run = leg_spread
    slope_length = sqrt(rise * rise + run * run)
    # Leg length past the floor and the top, cut away there.
    overrun = leg_size[0]

    # Every "Rising" leg climbs toward +y and every "Falling" leg toward -y; they cross at y = 0.
    stretcher_height = leg_top / 2
    joints = []
    trestles = []
    rising_legs = []
    falling_legs = []
    for side, x in (("West", -trestle_spacing / 2), ("East", trestle_spacing / 2)):
        legs = []
        for name, toward in (("Rising", 1), ("Falling", -1)):
            along = create_v3(0, toward * run / slope_length, rise / slope_length)
            leg = create_timber(
                length=slope_length + overrun * 2, size=leg_size,
                bottom_position=create_v3(x, -toward * run / 2, 0) - along * overrun,
                length_direction=along,
                width_direction=create_v3(0, -rise / slope_length, toward * run / slope_length),
                ticket=TimberTicket(path=f"{side} Trestle/{name} Leg", tags=("leg",)))
            joints.append(_floor_cut(leg))
            legs.append(leg)
        rising, falling = legs
        joints.append(cut_cross_lap_joint(CrossJointTimberArrangement(rising, falling)))
        trestles.append(AssemblyUnit(legs))
        rising_legs.append(rising)
        falling_legs.append(falling)

    # The stretcher's ends are its tenons' ends, past each trestle's outer face.
    stretcher_half_length = trestle_spacing / 2 + leg_size[1] / 2 + tenon_past_leg
    stretcher = create_axis_aligned_timber(
        bottom_position=create_v3(-stretcher_half_length, 0, stretcher_height),
        length=stretcher_half_length * 2, size=stretcher_size,
        length_direction=TimberFace.RIGHT, width_direction=TimberFace.TOP,
        ticket=TimberTicket(path="Stretcher", tags=("stretcher",)))
    for rising, falling, end in zip(rising_legs, falling_legs, (TimberEnd.BOTTOM, TimberEnd.TOP)):
        tusked = cut_practice_tusked_mortise_and_tenon_joint(
            ButtJointTimberArrangement(stretcher, rising, end, top_face_on_butt_timber=TimberLongFace.RIGHT),
            tenon_size=create_v2(tenon_height, stretcher_size[1]),
            tenon_length_past_opposite_shoulder=tenon_past_leg,
            tusk_parameters=tusk,
        )
        joints += [tusked, _mortise_through(tusked, rising, falling)]

    top = create_axis_aligned_timber(
        bottom_position=create_v3(-top_length / 2, 0, leg_top + top_size[1] / 2),
        length=top_length, size=top_size,
        length_direction=TimberFace.RIGHT, width_direction=TimberFace.FRONT,
        ticket=TimberTicket(path="Top", tags=("top",)))

    joints += [_resting_on(top, leg, leg_top) for leg in rising_legs + falling_legs]

    table = Frame.from_joints(joints, name="X-trestle table", kiwari=k)
    return table.with_assembly_beta([
        AssemblyStage("top", members=top, min_travel=inches(12)),
        AssemblyStage("trestles", members=trestles, min_travel=inches(12)),
        AssemblyStage("legs", members=falling_legs, min_travel=inches(6)),
    ])
