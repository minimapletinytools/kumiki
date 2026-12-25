# Last checked on kumiki 0.9.22
"""Purpose
-------
Build a workbench after Christopher Schwarz's Anarchist's Workbench: a 5"-thick top glued up from
four boards on four 5" legs, the legs tied by four stretchers near the floor that carry a tray of
tongue-and-groove boards. Each leg comes through the top with a sliding dovetail and a through
tenon, the French joint the book describes.

Concepts demonstrated — overview
--------------------------------
Furniture; workbench; a glued-up top; several tenons on one shoulder; through dovetails; drawbored
mortise and tenons; tongue-and-groove boards.

Concepts demonstrated — details
-------------------------------
The top is four 8-1/4"-wide boards glued edge to edge with plain board joints. Each leg ends in two
through tenons on one shoulder, the underside of the top: a dovetail at the top's front or back
edge, showing on that edge and widening away from it, and a rectangular tenon further in. Both
keep their cross-section all the way up, so the top drops straight onto the legs. The long and
short stretchers have barefaced tenons one lamination (1-1/4") thick and as tall as the
stretcher, drawbored with one 5/8" peg through the leg. The short stretchers' pegs are 1-1/4" above
the long stretchers', so the two pass each other inside the leg. Ten 1x6 boards, tongued and grooved
together, lie across the long stretchers as a tray. The front faces of the top, the front legs and
the front stretcher are in one plane, and so are the outer faces of the legs and the short
stretchers. The vise, planing stop and holdfast holes are not modelled.

Recipe notes
------------
Design and dimensions from "The Anarchist's Workbench" by Christopher Schwarz (Lost Art Press,
2020), which Lost Art Press gives away under the Creative Commons Attribution-NonCommercial 4.0
license (CC BY-NC 4.0): https://blog.lostartpress.com/2020/07/06/now-available-for-free-the-anarchists-workbench
From its cutting list and construction chapters: the top is 5" thick and 96" long and overhangs
the base 16" at each end; the legs are 5" x 5" with 29" below the top, making a 34" bench; the
stretchers are 2-1/2" x 4", 4" above the floor, with 3" tenons; the long stretchers are 54" between
shoulders; mortises are 3-1/8" deep; drawbore holes are 5/8", offset 1/8" toward the shoulder, 1"
from the shoulder. Changed from the book: the top is 33" from front to back, half again the book's
22", so the short stretchers are 23" between shoulders; the legs go into the top with the French
tenon and sliding dovetail joint the book describes (pages 107-109) in place of its blind
drawbored tenons, sized here, as the book gives no sizes for it; and the tray rests on top of the
long stretchers. In the book the long and short stretchers' tenons meet tip to tip inside each leg
and one is rabbeted 1/2" x 1/2" to clear the other; here the short stretchers' tenons are 2-1/2"
long instead, so they stop against the long stretchers' tenons.
"""

__title__ = {"en": "The Anarchist's Workbench", "ja": "アナキストの作業台"}

from typing import Optional

from kumiki import *


# Every thick part is glued up from 2x stock planed to this thickness.
lamination = inches(5, 4)

top_length = inches(96)
top_size = create_v2(inches(33), inches(5))      # (front to back, thick)
top_board_count = 4
leg_size = create_v2(inches(5), inches(5))
leg_height = inches(29)                          # floor to the underside of the top
end_overhang = inches(16)                        # top past the outer face of the legs
stretcher_size = create_v2(2 * lamination, inches(4))   # (thick, tall)
stretcher_height = inches(4)                     # floor to the underside of the stretchers

# The leg's two tenons, measured in from the top's edge the leg is flush with. The dovetail is
# 3" wide at the edge, 2" deep and flares 10 degrees a side; 1" of top separates it from the
# 1-1/4" x 3-1/2" tenon.
leg_dovetail_mouth_width = inches(3)
leg_dovetail_depth = inches(2)
leg_dovetail_angle = degrees(10)
leg_tenon_from_edge = inches(3)
leg_tenon_size = create_v2(inches(5, 4), inches(7, 2))   # (front to back, along the bench)

stretcher_tenon_length = inches(3)
stretcher_mortise_depth = inches(25, 8)
short_stretcher_tenon_length = inches(5, 2)

drawbore_pegs = dict(shape=PegShape.ROUND, size=inches(5, 8), tenon_hole_offset=inches(1, 8))
peg_from_shoulder = inches(1)
# The short stretchers' pegs sit this far above the middle of the stretcher and the long ones' this
# far below, so the two pass each other inside the leg. A long stretcher's joint Y points up, a
# short one's down.
peg_stagger = inches(5, 8)

# Nominal 1x6 tray boards, tongued on their right edge and grooved on their left.
tray_board_size = create_v2(inches(11, 2), inches(3, 4))   # (wide, thick)
tray_board_count = 10
tray_tongue_depth = inches(1, 4)
tray_tongue_width = inches(1, 4)


def _cut_leg_top_dovetail_and_tenon_custom_joint(leg: TimberLike, top_board: TimberLike, outward: V3) -> Joint:
    """Cut the leg's through dovetail and through tenon into the top board above it.

    Args:
        leg: A leg whose top end is against the underside of `top_board`.
        top_board: The board of the top the leg comes through.
        outward: Unit global direction from the leg toward the edge of the top it is flush with.
    """
    arrangement = ButtJointTimberArrangement(leg, top_board, TimberEnd.TOP)
    # The shoulder is the underside of the top. Its marking space's Y is `outward`, so the leg's
    # edge face is at Y = half the leg.
    shoulder = compute_butt_joint_shoulder(arrangement, top_size[1] / 2, up_direction=outward)
    edge = leg_size[1] / 2
    dovetail = ShoulderTenon(
        profile=dovetail_shoulder_tenon_profile(
            mouth_center=create_v2(edge, 0), inward=create_v2(-1, 0), length=leg_dovetail_depth,
            mouth_width=leg_dovetail_mouth_width, dovetail_angle=leg_dovetail_angle),
        length=top_size[1], name="dovetail")
    tenon = ShoulderTenon(
        profile=rectangular_shoulder_tenon_profile(
            leg_tenon_size, create_v2(edge - leg_tenon_from_edge - leg_tenon_size[0] / 2, 0)),
        length=top_size[1], name="tenon")
    return join_tenons_on_shared_shoulder(arrangement, shoulder, [dovetail, tenon])


@frame
def anarchists_workbench(k: Optional[Kiwari] = None) -> Frame:
    """Build the bench, its length along X and its front facing -Y, with the floor at Z = 0."""
    base_length = top_length - 2 * end_overhang
    half_x = base_length / 2 - leg_size[0] / 2
    half_y = top_size[0] / 2 - leg_size[1] / 2

    top_board_width = top_size[0] / top_board_count
    top_boards = [
        create_axis_aligned_timber(
            bottom_position=create_v3(-top_length / 2, -top_size[0] / 2 + top_board_width * (i + scalar(1) / 2),
                                      leg_height + top_size[1] / 2),
            length=top_length, size=create_v2(top_board_width, top_size[1]),
            length_direction=TimberFace.RIGHT, width_direction=TimberFace.FRONT,
            ticket=TimberTicket(path=f"Top/Board {i + 1}", tags=("top",)))
        for i in range(top_board_count)
    ]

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

    # The tray boards run front to back on top of the long stretchers, centered between the legs.
    # Each overlaps the next by the tongue's depth. Their thickness axis points down.
    tray_pitch = tray_board_size[0] - tray_tongue_depth
    tray_span = tray_board_size[0] + tray_pitch * (tray_board_count - 1)
    tray_z = stretcher_height + stretcher_size[1] + tray_board_size[1] / 2
    tray_orientation = Orientation.from_z_and_x(create_v3(0, 1, 0), create_v3(1, 0, 0))
    tray_boards = [
        Board(
            length=top_size[0], size=tray_board_size,
            transform=Transform(
                position=create_v3(-tray_span / 2 + tray_board_size[0] / 2 + tray_pitch * i, -top_size[0] / 2, tray_z),
                orientation=tray_orientation),
            ticket=BoardTicket(path=f"Tray/Board {i + 1}", tags=("tray",)))
        for i in range(tray_board_count)
    ]

    joints = [cut_practice_plain_board_joint(first, second) for first, second in zip(top_boards, top_boards[1:])]
    for name, leg in legs.items():
        if name.startswith("Front"):
            joints.append(_cut_leg_top_dovetail_and_tenon_custom_joint(leg, top_boards[0], create_v3(0, -1, 0)))
        else:
            joints.append(_cut_leg_top_dovetail_and_tenon_custom_joint(leg, top_boards[-1], create_v3(0, 1, 0)))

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
                peg_parameters=SimplePegParameters(peg_positions=[(peg_from_shoulder, -peg_stagger)], **drawbore_pegs)))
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
                peg_parameters=SimplePegParameters(peg_positions=[(peg_from_shoulder, -peg_stagger)], **drawbore_pegs)))

    for tongue_board, groove_board in zip(tray_boards, tray_boards[1:]):
        joints.append(cut_tongue_and_groove_joint(
            tongue_board, groove_board, tongue_depth=tray_tongue_depth, tongue_width=tray_tongue_width))

    bench = Frame.from_joints(joints, name="The Anarchist's Workbench", kiwari=k)
    # Taken apart as it goes together, backwards: the glued-up top lifts off the legs, the tray
    # boards slide out, each end (two legs and their short stretcher) slides off the long
    # stretchers, then the legs come off the short ones.
    left = [legs["Front Left"], legs["Back Left"], short_stretchers["Left"]]
    right = [legs["Front Right"], legs["Back Right"], short_stretchers["Right"]]
    return bench.with_assembly_beta([
        AssemblyStage("top", members=AssemblyUnit(top_boards), min_travel=inches(12)),
        AssemblyStage("tray", members=tray_boards, min_travel=inches(8)),
        AssemblyStage("ends", members=[AssemblyUnit(left), AssemblyUnit(right)], min_travel=inches(8)),
        AssemblyStage("legs", members=list(legs.values()), min_travel=inches(6)),
    ])
