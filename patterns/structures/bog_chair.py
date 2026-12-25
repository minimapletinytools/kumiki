# Last checked on kumiki 0.9.22
"""Purpose
-------
Build a bog chair (stargazer chair): two boards and one through mortise and tenon, no metal.

Concepts demonstrated — overview
--------------------------------
Furniture; boards at an angle to the floor; a knock-down chair that folds flat.

Concepts demonstrated — details
-------------------------------
The seat's narrow end is one long tenon that passes through a slot in the back and runs on down
to the floor. The shoulder where the seat widens bears on the back's front face, and the slot's
lower edge bears on the tenon, so the two boards hold each other up under a sitter. The two
boards are square to each other, the back at 68 degrees to the floor and the seat at 22, so the
slot goes straight through the back. Where the boards meet the floor they are cut level.

Recipe notes
------------
Our own model, from the dimensions published in the Bog chair plan by Craftsmanspace
(https://www.craftsmanspace.com/node/55, CC BY-NC-ND 3.0): seat 1200 by 300 mm, back 1300 by
300 mm, both 50 mm thick; the tenon 160 mm wide and 850 mm long; the slot 160 by 50 mm, starting
320 mm from the back's lower end; the seat's front corners rounded to 70 mm. The chair comes out
about 484 mm high and 1114 mm long. The back's carving and its shaped top are left off, and the
pointed arch cut from its foot is drawn as a round-topped notch.
"""

__title__ = {"en": "Bog chair", "ja": "二枚板の椅子"}

from typing import Optional

from kumiki import *
from kumiki.csg.pathcsg import Path as ProfilePath


board_width = mm(300)
board_thickness = mm(50)
seat_length = mm(1200)
back_length = mm(1300)
tenon_width = mm(160)
tenon_length = mm(850)
# From the back's lower end to the slot's lower edge.
slot_start = mm(320)
back_angle = degrees(68)
corner_radius = mm(70)
# The notch cut from the back's foot, between its two feet.
notch_width = mm(120)
notch_height = mm(163)


def _cut(timber: Timber, name: str, negative: CutCSG) -> Joint:
    """Return a joint of one timber that takes `negative` (timber-local) away from it."""
    return Joint(
        cuttings={timber.ticket.path: Cutting(timber=timber, negative_csg=negative, label=CutCSGLabel(name))},
        ticket=JointTicket(joint_type=name),
    )


def _cut_floor_custom_joint(timber: Timber) -> Joint:
    """Return a cut that takes away all of `timber` below the floor (z = 0), leaving it standing level."""
    below = HalfSpace(normal=create_v3(0, 0, -1), offset=scalar(0), label=CutCSGLabel("floor"))
    return _cut(timber, "floor_cut", adopt_csg(None, timber.transform, below))


def _cut_board_face_profile_custom_joint(timber: Timber, name: str, corners: List[V2], arc: ArcSegment) -> Joint:
    """Return a cut through a board's thickness, shaped by `arc` and then `corners` back to its start.

    Points are (across the board, along it): timber-local X and Z.
    """
    points = [arc.end, *corners, arc.start]
    loop = ProfilePath([arc] + [StraightSegment(p, q) for p, q in zip(points, points[1:])])
    if safe_compare(loop.signed_area(), 0, Comparison.LT):
        loop = loop.reversed()
    # Its 2D axes are the board's X and Z, so it is extruded along the board's -Y, through it.
    waste = PathExtrusion(
        path=loop,
        transform=Transform(position=create_v3(0, 0, 0),
                            orientation=Orientation.from_x_and_y(create_v3(1, 0, 0), create_v3(0, 0, 1))),
        start_distance=-board_thickness, end_distance=board_thickness, label=CutCSGLabel(name))
    return _cut(timber, name, waste)


def _cut_rounded_corner_custom_joint(timber: Timber, side: int, end: Numeric) -> Joint:
    """Return a cut that rounds a board's corner at `end` (timber-local Z) to `corner_radius`.

    `side` is -1 or +1: the board's edge along local -X or +X.
    """
    margin = board_thickness
    edge = side * board_width / 2
    centre = create_v2(edge - side * corner_radius, end - corner_radius)
    arc = ArcSegment(center=centre, radius=corner_radius,
                     start_angle=degrees(0) if side > 0 else degrees(90), sweep_angle=degrees(90))
    corners = [create_v2(arc.end[0], end + margin) if side > 0 else create_v2(edge - margin, end - corner_radius),
               create_v2(edge + side * margin, end + margin),
               create_v2(edge + margin, end - corner_radius) if side > 0 else create_v2(arc.start[0], end + margin)]
    return _cut_board_face_profile_custom_joint(timber, "rounded_corner", corners, arc)


@frame
def bog_chair(k: Optional[Kiwari] = None) -> Frame:
    """Build the chair facing +x, its width along y, standing on the floor at z = 0."""
    # Up the back from its foot, and up the seat from its back end toward the front.
    up_back = create_v3(-cos(back_angle), 0, sin(back_angle))
    up_seat = create_v3(sin(back_angle), 0, cos(back_angle))
    across = create_v3(0, 1, 0)

    # The seat's centerline crosses the back's at the slot's middle, `slot_middle` up the back.
    slot_middle = slot_start + board_thickness / 2
    # The shoulder lies on the back's front face; the tenon runs from it to the seat's back end.
    seat_end_to_crossing = tenon_length - board_thickness / 2
    seat_end = create_v3(0, 0, slot_middle * sin(back_angle) - seat_end_to_crossing * cos(back_angle))
    crossing = seat_end + up_seat * seat_end_to_crossing
    back_foot = crossing - up_back * slot_middle

    seat = create_timber(length=seat_length, size=create_v2(board_width, board_thickness),
                         bottom_position=seat_end, length_direction=up_seat, width_direction=across,
                         ticket=TimberTicket(path="Seat", tags=("seat",)))
    back = create_timber(length=back_length, size=create_v2(board_width, board_thickness),
                         bottom_position=back_foot, length_direction=up_back, width_direction=across,
                         ticket=TimberTicket(path="Back", tags=("back",)))

    joints = [
        cut_mortise_and_tenon_joint_on_plane_aligned_timbers(
            ButtJointTimberArrangement(seat, back, TimberEnd.BOTTOM),
            tenon_width_relative_to_joint=board_thickness,
            tenon_height_relative_to_joint=tenon_width,
            tenon_length=tenon_length,
            mortise_depth=None,
            relief=None,
        ),
        _cut_floor_custom_joint(seat),
        _cut_floor_custom_joint(back),
    ]
    joints += [_cut_rounded_corner_custom_joint(seat, side, seat_length) for side in (-1, 1)]

    # A notch up from the back's foot: straight sides and a round top.
    notch_radius = notch_width / 2
    notch_top = ArcSegment(center=create_v2(0, notch_height - notch_radius), radius=notch_radius,
                           start_angle=degrees(0), sweep_angle=degrees(180))
    below_foot = -board_thickness
    joints.append(_cut_board_face_profile_custom_joint(back, "foot_notch", [
        create_v2(-notch_radius, below_foot), create_v2(notch_radius, below_foot)], notch_top))

    chair = Frame.from_joints(joints, name="Bog chair", kiwari=k)
    return chair.with_assembly_beta([
        AssemblyStage("seat", members=seat, min_travel=tenon_length + mm(100)),
    ])
