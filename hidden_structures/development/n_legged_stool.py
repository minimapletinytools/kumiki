# Last checked on kumiki 0.9.0
"""Purpose
-------
Explore a round-seat stool with a variable number of splayed legs.

Concepts demonstrated — overview
-------------------------------
Development example; furniture; non-square construction; structural and sizing Kiwari.

Concepts demonstrated — details
------------------------------
Kiwari changes the leg count, seat and member dimensions, stretcher height, and splay angle.
Circular placement and round timbers demonstrate radial layouts and a stretcher ring. This
remains outside the public example catalog.
Recipe notes
------------
N-Legged Stool Structure

An n-legged stool consisting of a round flat seat, n legs arranged with circular
symmetry splaying out, and a ring of stretchers. The seat is a board cut to a disc;
the legs and stretchers are round timbers. It is short and stout.
"""

from typing import Optional

from kumiki import *
from kumiki.ticket import TimberTicket

@frame
def n_legged_stool(k: Optional[Kiwari] = None) -> Frame:
    k = kiwari(
        legs=kiwari.count(4, minimum=3, maximum=12, about="How many legs the stool stands on"),
        stool_height=kiwari.length(mm(280), about="Floor to the top of the seat"),
        seat_diameter=kiwari.length(mm(300)),
        seat_thickness=kiwari.length(mm(45)),
        leg_diameter=kiwari.length(mm(48)),
        stretcher_diameter=kiwari.length(mm(24)),
        stretcher_height=kiwari.length(mm(90), about="Floor to the stretcher ring"),
        splay_angle=kiwari.angle(degrees(14), minimum=0, maximum=degrees(45),
                          about="How far the legs lean out"),
    ).resolve(k)

    n_int = k.count("legs")

    stool_height: Numeric = k.length("stool_height")
    seat_diameter: Numeric = k.length("seat_diameter")
    seat_thickness: Numeric = k.length("seat_thickness")
    leg_diameter: Numeric = k.length("leg_diameter")
    stretcher_diameter: Numeric = k.length("stretcher_diameter")
    stretcher_height: Numeric = k.length("stretcher_height")
    leg_top_radius: Numeric = seat_diameter / scalar(3)
    splay_angle_rad = k.angle("splay_angle")

    # 1. Stool Seat
    # The seat is a square board along the X axis, cut round below.
    # Thickness is vertical (local X) and depth is horizontal (local Y).
    seat = create_timber(
        bottom_position=create_v3(-seat_diameter / scalar(2), scalar(0), stool_height - seat_thickness / scalar(2)),
        length=seat_diameter,
        size=create_v2(seat_thickness, seat_diameter),
        length_direction=create_v3(scalar(1), scalar(0), scalar(0)),
        width_direction=create_v3(scalar(0), scalar(0), scalar(1)),
        ticket=TimberTicket(path="Seat"),
    )

    # 2. Stool Legs
    cos_splay = cos(splay_angle_rad)
    sin_splay = sin(splay_angle_rad)

    # Leg length is calculated so the leg centerline hits the ground (Z=0) exactly.
    # The vertical distance from seat underside to ground is stool_height - seat_thickness.
    vertical_leg_height = stool_height - seat_thickness
    leg_length = vertical_leg_height / cos_splay

    legs = []
    theta_step = pi * scalar(2) / n_int

    for i in range(n_int):
        theta_i = i * theta_step
        cos_t = cos(theta_i)
        sin_t = sin(theta_i)

        # The top point of leg centerline (under the seat)
        leg_top_pos = create_v3(leg_top_radius * cos_t, leg_top_radius * sin_t, vertical_leg_height)

        # The length direction (local +Z axis) points generally upward towards the seat,
        # but tilted inward so that going from bottom to top goes towards the center.
        # So it has negative radial component, positive vertical component.
        length_direction = create_v3(-sin_splay * cos_t, -sin_splay * sin_t, cos_splay)

        # The width direction (local +X axis, RIGHT face) points towards the center.
        # This is orthogonal to length_direction.
        width_direction = create_v3(-cos_splay * cos_t, -cos_splay * sin_t, -sin_splay)

        # Bottom position of the leg
        leg_bottom_pos = leg_top_pos - length_direction * leg_length

        leg_perfect = create_timber(
            bottom_position=leg_bottom_pos,
            length=leg_length,
            size=create_v2(leg_diameter, leg_diameter),
            length_direction=length_direction,
            width_direction=width_direction,
            ticket=TimberTicket(path=f"Leg {i+1}"),
        )
        leg = RoundTimber.from_perfect_timber_within(leg_perfect, leg_diameter)
        legs.append(leg)

    # 3. Stretchers (connecting legs in a ring)
    # Stretchers are placed at stretcher_height.
    # The parameter along the leg length is determined by stretcher_height / cos_splay.
    t_stretcher = stretcher_height / cos_splay
    stretcher_centers = []
    for i in range(n_int):
        # Position along the leg's centerline
        theta_i = i * theta_step
        cos_t = cos(theta_i)
        sin_t = sin(theta_i)
        leg_top_pos = create_v3(leg_top_radius * cos_t, leg_top_radius * sin_t, vertical_leg_height)
        length_direction = create_v3(-sin_splay * cos_t, -sin_splay * sin_t, cos_splay)
        leg_bottom_pos = leg_top_pos - length_direction * leg_length

        pt = leg_bottom_pos + length_direction * t_stretcher
        stretcher_centers.append(pt)

    stretchers = []
    for i in range(n_int):
        pt_start = stretcher_centers[i]
        pt_end = stretcher_centers[(i + 1) % n_int]

        # Stretcher spans from leg i to leg i+1
        diff = pt_end - pt_start
        stretcher_len = diff.norm()
        stretcher_dir = diff / stretcher_len

        # Since it is horizontal, width direction is up
        stretcher_perfect = create_timber(
            bottom_position=pt_start,
            length=stretcher_len,
            size=create_v2(stretcher_diameter, stretcher_diameter),
            length_direction=stretcher_dir,
            width_direction=create_v3(scalar(0), scalar(0), scalar(1)),
            ticket=TimberTicket(path=f"Stretcher {i+1}"),
        )
        stretcher = RoundTimber.from_perfect_timber_within(stretcher_perfect, stretcher_diameter)
        stretchers.append(stretcher)

    # 4. Jointing everything together
    # The seat's corners come off, leaving a disc.
    seat_center = create_v3(scalar(0), scalar(0), stool_height - seat_thickness / scalar(2))
    up = create_v3(scalar(0), scalar(0), scalar(1))
    outside_the_disc = Difference(
        RectangularPrism(size=create_v2(seat_diameter * 2, seat_diameter * 2),
                         transform=Transform(position=seat_center, orientation=Orientation.identity()),
                         start_distance=-seat_thickness, end_distance=seat_thickness),
        [Cylinder(axis_direction=up, radius=seat_diameter / scalar(2), position=seat_center)],
        label=CutCSGLabel("seat_corners"),
    )
    joints = [Joint(
        cuttings={"Seat": Cutting(timber=seat, negative_csg=adopt_csg(None, seat.transform, outside_the_disc),
                                  label=CutCSGLabel("round_seat"))},
        ticket=JointTicket(joint_type="round_seat"),
    )]

    # Legs to Seat: through-mortise-and-tenon
    # Tenon diameter = leg_diameter * 0.7
    leg_tenon_diameter = leg_diameter * scalar(7, 10)
    # tenon length must go through seat thickness (plus extra)
    leg_tenon_length = seat_thickness * scalar(1,2)

    for i in range(n_int):
        leg = legs[i]
        arrangement = ButtJointTimberArrangement(
            receiving_timber=seat,
            butt_timber=leg,
            butt_timber_end=TimberEnd.TOP,
        )
        joint = cut_round_mortise_and_tenon_joint(
            arrangement=arrangement,
            diameter=leg_tenon_diameter,
            tenon_length=leg_tenon_length,
            mortise_depth=seat_thickness * scalar(1/2),
            mortise_shoulder_distance_from_centerline_or_centerplane = seat_thickness * scalar(3,8),
            set_mortise_shoulder_parallel_to_face=TimberLongFace.RIGHT
        )
        joints.append(joint)

    # Stretchers to Legs: basic mortise-and-tenon
    stretcher_tenon_diameter = stretcher_diameter * scalar(6, 10)
    stretcher_tenon_length = leg_diameter * scalar(1, 4)
    stretcher_mortise_depth = stretcher_tenon_length

    for i in range(n_int):
        stretcher = stretchers[i]
        leg_start = legs[i]
        leg_end = legs[(i + 1) % n_int]

        # Joint at start of stretcher i (into leg i)
        arr_start = ButtJointTimberArrangement(
            receiving_timber=leg_start,
            butt_timber=stretcher,
            butt_timber_end=TimberEnd.BOTTOM,
        )
        joint_start = cut_round_mortise_and_tenon_joint(
            arrangement=arr_start,
            diameter=stretcher_tenon_diameter,
            tenon_length=stretcher_tenon_length,
            mortise_depth=stretcher_mortise_depth,
            mortise_shoulder_distance_from_centerline_or_centerplane = leg_diameter * scalar(3,8),
        )
        joints.append(joint_start)

        # Joint at end of stretcher i (into leg i+1)
        arr_end = ButtJointTimberArrangement(
            receiving_timber=leg_end,
            butt_timber=stretcher,
            butt_timber_end=TimberEnd.TOP,
        )
        joint_end = cut_round_mortise_and_tenon_joint(
            arrangement=arr_end,
            diameter=stretcher_tenon_diameter,
            tenon_length=stretcher_tenon_length,
            mortise_depth=stretcher_mortise_depth,
            mortise_shoulder_distance_from_centerline_or_centerplane = leg_diameter * scalar(3,8),
        )
        joints.append(joint_end)

    return Frame.from_joints(joints, name=f"{n_int}-Legged Stool", kiwari=k).with_assembly_beta()
