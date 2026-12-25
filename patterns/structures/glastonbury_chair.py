# Last checked on kumiki 0.9.22
"""Purpose
-------
Build a Glastonbury chair, the 16th-century English knockdown chair after the abbot's chair
from Glastonbury Abbey.

Concepts demonstrated — overview
--------------------------------
Furniture; knockdown construction; boards at several angles on shared round tenons; no metal.

Concepts demonstrated — details
-------------------------------
Each side of the chair is five flat boards: two crossed legs, a seat rail, a back rail and an
arm. Four cross rails (leg stretcher, top and bottom rails of the back, front rail of the seat)
end in round tenons that pass through two or three of these boards, each at its own angle, and
are locked outside by a wedge (tusk) through the tenon. The tusked joint is cut against the outer
board, and plain round through mortises take the tenon through the boards inside it. The seat
and back boards float in grooves in the seat rails and back rails. Knock out the eight wedges and
a side lifts off; the boards slide out; the other side lifts off the rails.

Recipe notes
------------
After the 1:10 drawings by Peter Barclay (greydragon.org/furniture/glastonbury/glastonburychair3.html).
From the drawings: side boards 1" x 3" (legs 25-1/2" long, seat rails 17-1/2", back rails 19-1/2",
holes 1" from their ends), arm 27" long; the legs cross 11-1/4" down from their top holes; seat
holes 17-1/2" above the floor; leg stretcher 2-1/4" square, top rail of the back 1-1/4" x 3-1/2",
bottom rail of the back and front rail of the seat 1-1/4" x 2-3/4", 15-1/2" and 13-1/2" between
shoulders; round tenons 1-1/8" across, standing 2-1/2" past the outer board (4-1/2" or 5-1/2"
past the rail); seat board 14-1/2" x 14", back board 16-1/2" x 14-1/4", both in 1/2" grooves.
Ours: the back leans 8 degrees (measured off the drawings' side view; the hole spacings alone
would stand it nearly upright), so the arm's holes are about 24-7/8" apart where the arm
drawing says 23-1/2"; the arm's carved outline is cut as straight lines on an 8"-deep board;
boards are 1" thick and the seat and back boards 1/2"; the wedges' taper; the back board's
corner notches clear the seat rails. Board ends are left square, and the carving is left off.
"""

__title__ = {"en": "Glastonbury chair", "ja": "グラストンベリー・チェア"}

from dataclasses import replace
from typing import Optional

from kumiki import *


GLASTONBURY = kiwari(
    back_lean=kiwari.angle(degrees(8), minimum=degrees(0), maximum=degrees(20),
                           about="How far the back leans back from upright"),
)

board_thickness = inches(1)
board_width = inches(3)
leg_length = inches(25.5)
seat_rail_hole_spacing = inches(15.5)
back_rail_hole_spacing = inches(17.5)
leg_top_hole_to_crossing = inches(11.25)
hole_to_board_end = inches(1)
arm_hole_to_end = inches(1.75)
arm_depth = inches(8)
arm_hole_above_lower_edge = inches(1.5)
# The arm's outline in its own plane, as (along the arm from its front end, up from its lower edge).
arm_outline_front = [(inches(0), inches(5)), (inches(3.25), arm_depth)]
arm_scroll_back = (inches(8.375), arm_depth)
arm_scroll_foot = (inches(10.75), inches(5.5))
arm_back_height = inches(3)
seat_hole_height = inches(17.5)

stretcher_size = create_v2(inches(2.25), inches(2.25))
top_back_rail_size = create_v2(inches(1.25), inches(3.5))
seat_level_rail_size = create_v2(inches(1.25), inches(2.75))

tenon_diameter = inches(9, 8)
tenon_stickout = inches(2.5)
wedge = TuskParameters(tusk_thickness=inches(1, 2), tusk_small_width=inches(5, 8), tusk_angle=degrees(15),
                       tusk_tip_stickout=inches(5, 8), tusk_back_stickout=inches(5, 8))

panel_thickness = inches(1, 2)
groove_depth = inches(1, 2)
panel_clearance = inches(1, 16)
seat_board_depth = inches(14)
back_board_notch = create_v2(inches(3, 2) + panel_clearance, inches(3, 4))


def _side_board(name: str, start: V2, end: V2, x: Numeric, start_overhang: Numeric, length: Numeric,
                tag: str) -> Timber:
    """Return a 1" x 3" board in the side plane at lateral center `x`, along the line from hole `start`
    to hole `end`, beginning `start_overhang` before `start`.

    `start` and `end` are (y, z) points in world space; the board's thickness runs along world X.
    """
    along = (end - start) / sqrt((end - start).dot(end - start))
    origin = start - along * start_overhang
    return create_timber(
        bottom_position=create_v3(x, origin[0], origin[1]),
        length=length,
        size=create_v2(board_thickness, board_width),
        length_direction=create_v3(0, along[0], along[1]),
        width_direction=create_v3(1, 0, 0),
        ticket=TimberTicket(path=name, tags=(tag,)),
    )


def _arm(name: str, front_hole: V2, back_hole: V2, x: Numeric) -> tuple:
    """Return an arm at lateral center `x` and the joint that cuts its outline.

    The arm is an 8"-deep board along the line from `front_hole` to `back_hole` ((y, z), world),
    rising at the front to a scroll above the hole line and tapering to 3" at the back.
    """
    span = sqrt((back_hole - front_hole).dot(back_hole - front_hole))
    along = (back_hole - front_hole) / span
    rise = create_v2(-along[1], along[0])
    if rise[1] < 0:
        rise = -rise
    length = span + 2 * arm_hole_to_end
    origin = front_hole - along * arm_hole_to_end + rise * (arm_depth / 2 - arm_hole_above_lower_edge)
    arm = create_timber(
        bottom_position=create_v3(x, origin[0], origin[1]),
        length=length,
        size=create_v2(board_thickness, arm_depth),
        length_direction=create_v3(0, along[0], along[1]),
        width_direction=create_v3(1, 0, 0),
        ticket=TimberTicket(path=name, tags=("arm",)),
    )
    # Outline points go to the arm's local (Z, Y): Z along it from the front end, Y across it.
    up_sign = 1 if arm.get_height_direction_global().dot(create_v3(0, rise[0], rise[1])) > 0 else -1

    def local(along_arm, up_from_edge):
        return create_v2(along_arm, up_sign * (up_from_edge - arm_depth / 2))

    above = arm_depth + inches(1)
    wastes = [
        [(-inches(1), arm_outline_front[0][1]), (-inches(1), above), (arm_outline_front[1][0], above),
         arm_outline_front[1]],
        [arm_scroll_back, (arm_scroll_back[0], above), (arm_scroll_foot[0], above), arm_scroll_foot],
        [arm_scroll_foot, (arm_scroll_foot[0], above), (length + inches(1), above),
         (length + inches(1), arm_back_height)],
    ]
    profile_axes = Orientation.from_x_and_y(x_direction=create_v3(0, 0, 1), y_direction=create_v3(0, 1, 0))
    pieces = []
    for waste in wastes:
        points = [local(a, u) for a, u in waste]
        area = sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(points, points[1:] + points[:1]))
        pieces.append(ConvexPolygonExtrusion(
            points=points if area > 0 else points[::-1],
            transform=Transform(position=create_v3(0, 0, 0), orientation=profile_axes),
            start_distance=-board_thickness, end_distance=board_thickness,
        ))
    outline = Joint(
        cuttings={name: Cutting(timber=arm, negative_csg=SolidUnion(children=pieces), label=CutCSGLabel("arm_outline"))},
        ticket=JointTicket(joint_type="arm_outline"),
    )
    return arm, outline


def _rail(name: str, hole: V2, size: V2, width_direction: V3, half_length: Numeric) -> Timber:
    """Return a cross rail along world +X through the side holes at `hole` (y, z), centered on X = 0."""
    return create_timber(
        bottom_position=create_v3(-half_length, hole[0], hole[1]),
        length=2 * half_length,
        size=size,
        length_direction=create_v3(1, 0, 0),
        width_direction=width_direction,
        ticket=TimberTicket(path=name, tags=("rail",)),
    )


def _through_rail_joints(rail: Timber, boards_inside_out: list, entry_direction: V3) -> list:
    """Return the joints taking one end of `rail` through its stack of side boards.

    `boards_inside_out` lists the boards from the rail's shoulder outwards. The tusked tenon is
    cut against the outer board; each board inside it gets a round through mortise.
    `entry_direction` is the world direction the wedge is driven in from.
    """
    outer = boards_inside_out[-1]
    end = TimberEnd.TOP if float(outer.get_bottom_position_global()[0]) > 0 else TimberEnd.BOTTOM
    inner_count = len(boards_inside_out) - 1
    entry_face = rail.get_closest_oriented_long_face_from_global_direction(-entry_direction)
    joints = [cut_practice_round_tusked_mortise_and_tenon_joint(
        ButtJointTimberArrangement(butt_timber=rail, receiving_timber=outer, butt_timber_end=end,
                                   top_face_on_butt_timber=entry_face),
        diameter=tenon_diameter,
        tenon_length_past_opposite_shoulder=tenon_stickout,
        tusk_parameters=replace(wedge, entry_face=TuskEntryFace.Top),
        mortise_shoulder_inset=-board_thickness * inner_count,
        relief=None,
    )]
    tenon_length = board_thickness * len(boards_inside_out) + tenon_stickout
    for i, board in enumerate(boards_inside_out[:-1]):
        joints.append(cut_round_mortise_and_tenon_joint(
            ButtJointTimberArrangement(butt_timber=rail, receiving_timber=board, butt_timber_end=end),
            diameter=tenon_diameter,
            tenon_length=tenon_length,
            mortise_shoulder_distance_from_centerline_or_centerplane=board_thickness * (i + scalar(1, 2)),
            relief=None,
        ))
    return joints


def _groove(rail: Timber, board: Timber, board_leaves: V3) -> Joint:
    """Return the groove in `rail` that `board` floats in; the board leaves it toward `board_leaves`."""
    joint = cut_free_house_joint(housing_timber=rail, housed_timbers=[board])
    freedoms = {"housing_timber": AssemblyFreedom.translation(-board_leaves, freed_after=groove_depth),
                "housed_timber_1": AssemblyFreedom.translation(board_leaves, freed_after=groove_depth)}
    return replace(joint, cuttings={key: replace(cutting, assembly_freedom=freedoms[key])
                                    for key, cutting in joint.cuttings.items()})


@frame
def glastonbury_chair(k: Optional[Kiwari] = None) -> Frame:
    """Build the chair: two side frames of five boards, four tusked cross rails, a seat board and a back board."""
    k = GLASTONBURY.resolve(k)
    lean = k.angle("back_lean")

    # Holes in the side plane, as (y, z): the front is toward -Y.
    seat_front = create_v2(-seat_rail_hole_spacing / 2, seat_hole_height)
    seat_back = create_v2(seat_rail_hole_spacing / 2, seat_hole_height)
    back_up = create_v2(sin(lean), cos(lean))
    back_top = seat_back + back_up * back_rail_hole_spacing
    crossing_drop = sqrt(leg_top_hole_to_crossing ** 2 - (seat_rail_hole_spacing / 2) ** 2)
    crossing = create_v2(0, seat_hole_height - crossing_drop)
    back_hole_to_crossing = sqrt((crossing - seat_back).dot(crossing - seat_back))
    back_foot = seat_front + (crossing - seat_front) * (leg_length / leg_top_hole_to_crossing)
    front_foot = seat_back + (crossing - seat_back) * (leg_length / back_hole_to_crossing)

    # Boards lie in three layers each side, from the inside out; X is each layer's center.
    layer = [inches(6.75) + board_thickness * (i + scalar(1, 2)) for i in range(3)]
    arms = {side: _arm(f"{side} Arm", seat_front, back_top, sign * layer[2])
            for side, sign in (("Right", 1), ("Left", -1))}
    sides = {}
    for side, sign in (("Right", 1), ("Left", -1)):
        sides[side] = {
            "seat rail": _side_board(f"{side} Seat Rail", seat_front, seat_back, sign * layer[0], hole_to_board_end,
                                     seat_rail_hole_spacing + 2 * hole_to_board_end, "seat rail"),
            "back rail": _side_board(f"{side} Back Rail", seat_back, back_top, sign * layer[1], hole_to_board_end,
                                     back_rail_hole_spacing + 2 * hole_to_board_end, "back rail"),
            "back leg": _side_board(f"{side} Back Leg", seat_front, back_foot, sign * layer[1], hole_to_board_end,
                                    leg_length, "leg"),
            "arm": arms[side][0],
            "front leg": _side_board(f"{side} Front Leg", seat_back, front_foot, sign * layer[2], hole_to_board_end,
                                     leg_length, "leg"),
        }

    rail_half_length = layer[2] + board_thickness / 2 + tenon_stickout + inches(1)
    back_normal = create_v3(0, -cos(lean), sin(lean))
    up, forward = create_v3(0, 0, 1), create_v3(0, -1, 0)
    stretcher = _rail("Leg Stretcher", crossing, stretcher_size, create_v3(0, 1, 0), rail_half_length)
    top_back_rail = _rail("Top Back Rail", back_top, top_back_rail_size, back_normal, rail_half_length)
    bottom_back_rail = _rail("Bottom Back Rail", seat_back, seat_level_rail_size, back_normal, rail_half_length)
    front_seat_rail = _rail("Front Seat Rail", seat_front, seat_level_rail_size, create_v3(0, 1, 0), rail_half_length)

    joints = [outline for _, outline in arms.values()]
    for boards in sides.values():
        joints += _through_rail_joints(stretcher, [boards["back leg"], boards["front leg"]], -up)
        joints += _through_rail_joints(top_back_rail, [boards["back rail"], boards["arm"]], -up)
        joints += _through_rail_joints(
            bottom_back_rail, [boards["seat rail"], boards["back rail"], boards["front leg"]], -up)
        # The drawings turn this wedge a quarter turn: it goes in from the front.
        joints += _through_rail_joints(
            front_seat_rail, [boards["seat rail"], boards["back leg"], boards["arm"]], -forward)

    # The legs' feet are cut level with the floor.
    for boards in sides.values():
        for leg in (boards["back leg"], boards["front leg"]):
            floor = HalfSpace(normal=create_v3(0, 0, -1), offset=0)
            joints.append(Joint(
                cuttings={leg.ticket.path: Cutting(timber=leg, negative_csg=adopt_csg(None, leg.transform, floor),
                                                   label=CutCSGLabel("floor_cut"))},
                ticket=JointTicket(joint_type="floor_cut"),
            ))

    # The seat board spans the seat rails' grooves, between the front rail and the bottom rail of the back.
    seat_board_width = 2 * (layer[0] - board_thickness / 2 + groove_depth)
    seat_board = create_timber(
        bottom_position=create_v3(0, -seat_board_depth / 2, seat_hole_height + inches(1) - panel_thickness / 2),
        length=seat_board_depth,
        size=create_v2(seat_board_width, panel_thickness),
        length_direction=create_v3(0, 1, 0),
        width_direction=create_v3(1, 0, 0),
        ticket=TimberTicket(path="Seat Board", tags=("board",)),
    )

    # The back board stands in the back rails' grooves, between the rails of the back.
    back_board_bottom = seat_level_rail_size[1] / 2 + panel_clearance
    back_board_height = back_rail_hole_spacing - top_back_rail_size[1] / 2 - panel_clearance - back_board_bottom
    back_board_width = 2 * (layer[1] - board_thickness / 2 + groove_depth)
    back_board_base = seat_back + back_up * back_board_bottom
    back_board = create_timber(
        bottom_position=create_v3(0, back_board_base[0], back_board_base[1]),
        length=back_board_height,
        size=create_v2(back_board_width, panel_thickness),
        length_direction=create_v3(0, back_up[0], back_up[1]),
        width_direction=create_v3(1, 0, 0),
        ticket=TimberTicket(path="Back Board", tags=("board",)),
    )
    # Its bottom corners are notched clear of the seat rails' back ends (board-local: X across, Z up).
    notches = [RectangularPrism(
        size=create_v2(back_board_notch[0], panel_thickness * 2),
        transform=Transform(position=create_v3(sign * (back_board_width - back_board_notch[0]) / 2, 0, 0),
                            orientation=Orientation.identity()),
        start_distance=-back_board_notch[1], end_distance=back_board_notch[1],
    ) for sign in (1, -1)]
    back_notch_joint = Joint(
        cuttings={"Back Board": Cutting(timber=back_board, negative_csg=SolidUnion(children=notches),
                                        label=CutCSGLabel("seat_rail_notches"))},
        ticket=JointTicket(joint_type="seat_rail_notches"),
    )
    joints.append(back_notch_joint)
    notched_back_board = CutTimber.from_joints(back_board, [back_notch_joint])

    for side, sign in (("Right", 1), ("Left", -1)):
        leaving = create_v3(-sign, 0, 0)
        joints.append(_groove(sides[side]["seat rail"], seat_board, leaving))
        joints.append(_groove(sides[side]["back rail"], notched_back_board, leaving))

    frame = Frame.from_joints(joints, name="Glastonbury chair", kiwari=k)
    # Knock out the wedges and lift the right side off, slide the boards out, then lift the left side off.
    return frame.with_assembly_beta([
        AssemblyStage("right side", members=AssemblyUnit(list(sides["Right"].values())), min_travel=inches(18)),
        AssemblyStage("seat and back boards", members=[seat_board, back_board], min_travel=inches(8)),
        AssemblyStage("left side", members=AssemblyUnit(list(sides["Left"].values())), min_travel=inches(18)),
    ])
