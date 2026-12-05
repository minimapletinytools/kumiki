"""A 6' bench from 2x10s: a seat with rounded ends on two legs, each joined to it with two wedged
through tenons, and a 2x4 stretcher between the legs with a tusked tenon at each end."""

from typing import Optional

from kumiki import *

board_2x10 = create_v2(inches(9.25), inches(1.5))
seat_length = feet(6)
leg_height = feet(1)
leg_inset = feet(1)  # from each end of the seat to the leg
tenon_offset = inches(2.5)  # each tenon's center from the leg's center
end_radius = inches(8)  # the arc rounding each end of the seat
board_2x4 = create_v2(inches(1.5), inches(3.5))
stretcher_height = inches(4)  # from the floor to the stretcher's center
stretcher_stickout = inches(2.5)  # how far each tenon comes out past its leg
wedges = WedgeParameters(
    paired_edge_inset=inches(1, 4),
    tenon_kerf_size=inches(1, 16),
    wedge_length=inches(1),
    wedge_angle=degrees(6),
    mortise_side_angle=degrees(2),
)


@frame
def bench(k: Optional[Kiwari] = None) -> Frame:
    seat = create_axis_aligned_timber(
        bottom_position=create_v3(-seat_length / 2, 0, leg_height + board_2x10[1] / 2),
        length=seat_length,
        size=board_2x10,
        length_direction=TimberFace.RIGHT,
        width_direction=TimberFace.FRONT,
        ticket=TimberTicket(path="Seat"),
    )

    joints = [
        cut_practice_rounded_end_decoration(seat, rounded_face=TimberFace.FRONT, rounded_end=end,
                                            radius=end_radius, distance_from_end=end_radius)
        for end in (TimberFace.TOP, TimberFace.BOTTOM)
    ]
    leg_x = seat_length / 2 - leg_inset
    legs = []
    for name, x in (("Leg West", -leg_x), ("Leg East", leg_x)):
        leg = create_axis_aligned_timber(
            bottom_position=create_v3(x, 0, 0),
            length=leg_height,
            size=board_2x10,
            length_direction=TimberFace.TOP,
            width_direction=TimberFace.FRONT,
            ticket=TimberTicket(path=name),
        )
        legs.append(leg)
        arrangement = ButtJointTimberArrangement(leg, seat, TimberEnd.TOP)
        tenons = [
            cut_mortise_and_tenon_joint_on_face_aligned_timbers(
                arrangement,
                tenon_position=create_v2(offset, 0),
                tenon_width_relative_to_joint=inches(3, 4),
                tenon_height_relative_to_joint=inches(2),
                tenon_length=board_2x10[1],
                mortise_depth=None,
                wedge_parameters=wedges,
                relief=None,
                inset_shoulder_relief_style=InsetShoulderReliefStyle.NoRelief,
            )
            for offset in (-tenon_offset, tenon_offset)
        ]
        joints.append(merge_mortise_and_tenon_joints(tenons, relief=None))

    # Long enough to come through both legs and stick out past them.
    stretcher_length = 2 * (leg_x + board_2x10[1] / 2 + stretcher_stickout)
    stretcher = create_axis_aligned_timber(
        bottom_position=create_v3(-stretcher_length / 2, 0, stretcher_height),
        length=stretcher_length,
        size=board_2x4,
        length_direction=TimberFace.RIGHT,
        width_direction=TimberFace.FRONT,
        ticket=TimberTicket(path="Stretcher"),
    )
    for leg, end in ((legs[0], TimberEnd.BOTTOM), (legs[1], TimberEnd.TOP)):
        joints.append(cut_practice_tusked_mortise_and_tenon_joint_on_plane_aligned_timbers(
            ButtJointTimberArrangement(stretcher, leg, end, front_face_on_butt_timber=TimberLongFace.RIGHT,
                                       top_face_on_butt_timber=TimberLongFace.FRONT),
            tenon_width_relative_to_joint=inches(2.5),
            tenon_height_relative_to_joint=inches(1),
            tenon_length_past_opposite_shoulder=stretcher_stickout,
            tusk_parameters=TuskParameters(
                tusk_thickness=inches(5, 8), tusk_small_width=inches(1, 2),
                tusk_angle=degrees(8), entry_face=TuskEntryFace.Top),
        ))

    return Frame.from_joints(joints, name="Bench", kiwari=k)
