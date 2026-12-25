# Last checked on kumiki 0.9.22
"""Purpose
-------
Build Christopher Schwarz's Anarchist's Workbench: a laminated 5"-thick top on four 5" legs, the
legs tied by four stretchers near the floor, every joint a drawbored mortise and tenon.

Concepts demonstrated — overview
--------------------------------
Furniture; workbench; laminated softwood; drawbored mortise and tenons; a top seated on the legs.

Concepts demonstrated — details
-------------------------------
Each leg ends in a 2-1/2" x 5" tenon, as wide as the leg, which stops 3" into the underside of the
top and is drawbored with two 5/8" pegs driven in from the front or back edge of the top. The long
and short stretchers have barefaced tenons one lamination (1-1/4") thick and as tall as the
stretcher, drawbored with one 5/8" peg through the leg. The front faces of the top, the front legs
and the front stretcher are in one plane, and so are the outer faces of the legs and the short
stretchers. The vise, planing stop, holdfast holes and shelf are not modelled.

Recipe notes
------------
Design and dimensions from "The Anarchist's Workbench" by Christopher Schwarz (Lost Art Press,
2020), which Lost Art Press gives away under the Creative Commons Attribution-NonCommercial 4.0
license (CC BY-NC 4.0): https://blog.lostartpress.com/2020/07/06/now-available-for-free-the-anarchists-workbench
From its cutting list and construction chapters: the top is 5" x 22" x 96" and overhangs the base
16" at each end; the legs are 5" x 5" with 29" below the top, making a 34" bench; the stretchers are
2-1/2" x 4", 4" above the floor, with 3" tenons; the long stretchers are 54" between shoulders and
the short ones 12"; mortises are 3-1/8" deep; drawbore holes are 5/8", offset 1/8" toward the
shoulder, 1" from the shoulder. In the book the long and short stretchers' tenons meet tip to tip
inside each leg and one is rabbeted 1/2" x 1/2" to clear the other; here the short stretchers'
tenons are 2-1/2" long instead, so they stop against the long stretchers' tenons.
"""

__title__ = {"en": "The Anarchist's Workbench", "ja": "アナキストの作業台"}

from typing import Optional

from kumiki import *


# Every thick part is glued up from 2x stock planed to this thickness.
lamination = inches(5, 4)

top_length = inches(96)
top_size = create_v2(inches(22), inches(5))      # (front to back, thick)
leg_size = create_v2(inches(5), inches(5))
leg_height = inches(29)                          # floor to the underside of the top
end_overhang = inches(16)                        # top past the outer face of the legs
stretcher_size = create_v2(2 * lamination, inches(4))   # (thick, tall)
stretcher_height = inches(4)                     # floor to the underside of the stretchers

leg_tenon_thickness = 2 * lamination             # the leg's two middle laminations
leg_tenon_length = inches(3)
leg_mortise_depth = inches(25, 8)
stretcher_tenon_length = inches(3)
stretcher_mortise_depth = inches(25, 8)
short_stretcher_tenon_length = inches(5, 2)

drawbore_pegs = dict(shape=PegShape.ROUND, size=inches(5, 8), tenon_hole_offset=inches(1, 8))
peg_from_shoulder = inches(1)
# How far the short stretchers' pegs sit above the long ones'. Their local Y points down.
short_peg_raise = inches(7, 8)
# The top's pegs are 1-1/4" in from each end of its mortise and go 6" into the top.
top_peg_spread = leg_size[0] / 2 - inches(5, 4)
top_peg_depth = inches(6)


@frame
def anarchists_workbench(k: Optional[Kiwari] = None) -> Frame:
    """Build the bench, its length along X and its front facing -Y, with the floor at Z = 0."""
    base_length = top_length - 2 * end_overhang
    half_x = base_length / 2 - leg_size[0] / 2
    half_y = top_size[0] / 2 - leg_size[1] / 2

    top = create_axis_aligned_timber(
        bottom_position=create_v3(-top_length / 2, 0, leg_height + top_size[1] / 2),
        length=top_length, size=top_size,
        length_direction=TimberFace.RIGHT, width_direction=TimberFace.FRONT,
        ticket=TimberTicket(path="Top", tags=("top",)))

    legs = {}
    for name, x, y in (("Front Left", -half_x, -half_y), ("Front Right", half_x, -half_y),
                       ("Back Left", -half_x, half_y), ("Back Right", half_x, half_y)):
        legs[name] = create_axis_aligned_timber(
            bottom_position=create_v3(x, y, 0), length=leg_height, size=leg_size,
            length_direction=TimberFace.TOP, width_direction=TimberFace.RIGHT,
            ticket=TimberTicket(path=f"{name} Leg", tags=("leg",)))

    stretcher_z = stretcher_height + stretcher_size[1] / 2
    long_stretchers = {}
    for side, y in (("Front", -top_size[0] / 2 + stretcher_size[0] / 2),
                    ("Back", top_size[0] / 2 - stretcher_size[0] / 2)):
        long_stretchers[side] = create_axis_aligned_timber(
            bottom_position=create_v3(-half_x, y, stretcher_z), length=2 * half_x, size=stretcher_size,
            length_direction=TimberFace.RIGHT, width_direction=TimberFace.FRONT,
            ticket=TimberTicket(path=f"{side} Stretcher", tags=("long stretcher",)))
    short_stretchers = {}
    for side, x in (("Left", -base_length / 2 + stretcher_size[0] / 2),
                    ("Right", base_length / 2 - stretcher_size[0] / 2)):
        short_stretchers[side] = create_axis_aligned_timber(
            bottom_position=create_v3(x, -half_y, stretcher_z), length=2 * half_y, size=stretcher_size,
            length_direction=TimberFace.FRONT, width_direction=TimberFace.RIGHT,
            ticket=TimberTicket(path=f"{side} End Stretcher", tags=("short stretcher",)))

    joints = []
    for name, leg in legs.items():
        # Pegs go in from the top's front edge over the front legs and its back edge over the back.
        outer_face = TimberLongFace.BACK if name.startswith("Front") else TimberLongFace.FRONT
        joints.append(cut_mortise_and_tenon_joint_on_face_aligned_timbers(
            ButtJointTimberArrangement(leg, top, TimberEnd.TOP, front_face_on_butt_timber=outer_face),
            tenon_length=leg_tenon_length,
            tenon_width_relative_to_joint=leg_size[0],
            tenon_height_relative_to_joint=leg_tenon_thickness,
            mortise_depth=leg_mortise_depth,
            peg_parameters=SimplePegParameters(
                peg_positions=[(peg_from_shoulder, -top_peg_spread), (peg_from_shoulder, top_peg_spread)],
                depth=top_peg_depth, **drawbore_pegs)))

    # A stretcher's tenon is its inner lamination: the one toward the middle of the bench.
    inward = (stretcher_size[0] - lamination) / 2
    for side, stretcher in long_stretchers.items():
        tenon_x = inward if side == "Front" else -inward
        for end, corner in ((TimberEnd.BOTTOM, "Left"), (TimberEnd.TOP, "Right")):
            joints.append(cut_mortise_and_tenon_joint_on_face_aligned_timbers(
                ButtJointTimberArrangement(stretcher, legs[f"{side} {corner}"], end,
                                           front_face_on_butt_timber=TimberLongFace.LEFT if side == "Front" else TimberLongFace.RIGHT),
                tenon_length=stretcher_tenon_length,
                tenon_width_relative_to_joint=stretcher_size[1],
                tenon_height_relative_to_joint=lamination,
                tenon_position=create_v2(tenon_x, 0),
                mortise_depth=stretcher_mortise_depth,
                peg_parameters=SimplePegParameters(peg_positions=[(peg_from_shoulder, 0)], **drawbore_pegs)))
    for side, stretcher in short_stretchers.items():
        tenon_x = inward if side == "Left" else -inward
        for end, row in ((TimberEnd.BOTTOM, "Front"), (TimberEnd.TOP, "Back")):
            joints.append(cut_mortise_and_tenon_joint_on_face_aligned_timbers(
                ButtJointTimberArrangement(stretcher, legs[f"{row} {side}"], end,
                                           front_face_on_butt_timber=TimberLongFace.LEFT if side == "Left" else TimberLongFace.RIGHT),
                tenon_length=short_stretcher_tenon_length,
                tenon_width_relative_to_joint=stretcher_size[1],
                tenon_height_relative_to_joint=lamination,
                tenon_position=create_v2(tenon_x, 0),
                mortise_depth=short_stretcher_tenon_length + inches(1, 8),
                peg_parameters=SimplePegParameters(peg_positions=[(peg_from_shoulder, -short_peg_raise)], **drawbore_pegs)))

    bench = Frame.from_joints(joints, name="The Anarchist's Workbench", kiwari=k)
    # Taken apart as it goes together, backwards: the top lifts off the base, each end (two legs and
    # their short stretcher) slides off the long stretchers, then the legs come off the short ones.
    left = [legs["Front Left"], legs["Back Left"], short_stretchers["Left"]]
    right = [legs["Front Right"], legs["Back Right"], short_stretchers["Right"]]
    return bench.with_assembly_beta([
        AssemblyStage("top", members=top, min_travel=inches(12)),
        AssemblyStage("ends", members=[AssemblyUnit(left), AssemblyUnit(right)], min_travel=inches(8)),
        AssemblyStage("legs", members=list(legs.values()), min_travel=inches(6)),
    ])
