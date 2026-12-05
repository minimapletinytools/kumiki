"""A 6' bench from 2x10s: a seat on two legs, each joined to it with two wedged through tenons."""

from typing import Optional

from kumiki import *

board_2x10 = create_v2(inches(9.25), inches(1.5))
seat_length = feet(6)
leg_height = feet(1)
leg_inset = feet(1)  # from each end of the seat to the leg
tenon_offset = inches(2.5)  # each tenon's center from the leg's center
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

    joints = []
    leg_x = seat_length / 2 - leg_inset
    for name, x in (("Leg West", -leg_x), ("Leg East", leg_x)):
        leg = create_axis_aligned_timber(
            bottom_position=create_v3(x, 0, 0),
            length=leg_height,
            size=board_2x10,
            length_direction=TimberFace.TOP,
            width_direction=TimberFace.FRONT,
            ticket=TimberTicket(path=name),
        )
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

    return Frame.from_joints(joints, name="Bench", kiwari=k)
