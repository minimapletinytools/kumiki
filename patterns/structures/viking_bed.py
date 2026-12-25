# Last checked on kumiki 0.9.22
"""Purpose
-------
Build a Viking bed after the plain beds from the Gokstad and Oseberg ship burials.

Concepts demonstrated — overview
--------------------------------
Furniture; knockdown construction; tusked through tenons; slats through mortised rails; no metal.

Concepts demonstrated — details
-------------------------------
Four posts stand at the corners. Every board runs through its posts in a tusked through tenon:
the side rails low, the end boards high, so the two tenons crossing a post never meet. Knocking out
the side rails' four tusks frees the head and foot; knocking out an end board's two tusks frees its
posts. The slats lie across the bed with their tenons through mortises in the side rails. The
middle slat's tenons run on past the rails and are tusked outside them, so the rails cannot spread.
Every tusk is driven in sideways, level with the floor, from outside the bed.

Recipe notes
------------
From Nicolaysen's plate VII of the Gokstad find (Langskibet fra Gokstad, 1882), as given by
Hoffman (1983) and at ravensgard.org/gerekr/bed.html: corner posts 70 cm high, end boards
1.09 m and side boards 2.27 m long, a board 28 cm wide (the source gives 28-30 cm). We take the
two lengths as the boards' overall lengths, through tenons included, and the 28 cm board as the
end boards. Ours: every cross-section, the heights of the rails and end boards, nine slats (as in
robin.gallowglass.org/slatbed.html), the tenon and tusk sizes. The carved post tops are left plain.
"""

__title__ = {"en": "Viking bed", "ja": "ヴァイキングの寝台"}

from dataclasses import replace
from typing import Optional

from kumiki import *


post_size = create_v2(cm(10), cm(10))
post_height = cm(70)
side_rail_size = create_v2(cm(5), cm(18))
side_rail_length = cm(227)
side_rail_top = cm(40)
end_board_size = create_v2(cm(3), cm(28))
end_board_length = cm(109)
end_board_top = cm(69)
slat_size = create_v2(cm(10), cm(3))
slat_count = 9
slat_top_below_rail_top = cm(1)

side_tenon_stickout = cm(6)
side_tenon_size = (cm(12), cm(5, 2))
# Every tusk enters through a vertical face of its tenon, so it lies level; tusk_thickness is its height.
side_tusk = TuskParameters(tusk_thickness=cm(4), tusk_small_width=cm(2), tusk_angle=degrees(5),
                           tusk_tip_stickout=cm(4), tusk_back_stickout=cm(4), entry_face=TuskEntryFace.Front)
end_tenon_size = (cm(22), cm(3, 2))
end_tenon_stickout = cm(6)
end_tusk = TuskParameters(tusk_thickness=cm(4), tusk_small_width=cm(2), tusk_angle=degrees(5),
                          tusk_tip_stickout=cm(3), tusk_back_stickout=cm(3), entry_face=TuskEntryFace.Front)
slat_tenon_size = (cm(6), cm(2))
# The middle slat is thicker than the others so its tenon is tall enough to take a level tusk.
middle_slat_size = create_v2(cm(10), cm(5))
middle_slat_tenon_size = (cm(6), cm(3))
middle_slat_stickout = cm(5)
middle_slat_tusk = TuskParameters(tusk_thickness=cm(3, 2), tusk_small_width=cm(3, 2), tusk_angle=degrees(10),
                                  entry_face=TuskEntryFace.Top)


@frame
def viking_bed(k: Optional[Kiwari] = None) -> Frame:
    """Build the bed: four posts, two end boards, two tusked side rails and nine slats, the middle one tusked."""
    # X runs across the bed, Y along it with the head toward +Y.
    inside_length = side_rail_length - 2 * (post_size[1] + side_tenon_stickout)
    inside_width = end_board_length - 2 * (post_size[0] + end_tenon_stickout)
    footprint = Footprint([
        create_v2(-inside_width / 2 - post_size[0], -inside_length / 2 - post_size[1]),
        create_v2(inside_width / 2 + post_size[0], -inside_length / 2 - post_size[1]),
        create_v2(inside_width / 2 + post_size[0], inside_length / 2 + post_size[1]),
        create_v2(-inside_width / 2 - post_size[0], inside_length / 2 + post_size[1]),
    ])
    corner_names = ["Foot Left Post", "Foot Right Post", "Head Right Post", "Head Left Post"]
    posts = {
        name: create_vertical_timber_on_footprint_corner(
            footprint, i, post_height, FootprintLocation.INSIDE, post_size,
            ticket=TimberTicket(path=name, tags=("post",)))
        for i, name in enumerate(corner_names)
    }
    post_x = inside_width / 2 + post_size[0] / 2
    post_y = inside_length / 2 + post_size[1] / 2

    side_rails = {}
    for side, sign in (("Right", 1), ("Left", -1)):
        side_rails[side] = create_axis_aligned_timber(
            bottom_position=create_v3(sign * post_x, -side_rail_length / 2, side_rail_top - side_rail_size[1] / 2),
            length=side_rail_length,
            size=side_rail_size,
            length_direction=TimberFace.FRONT,
            width_direction=TimberFace.RIGHT,
            ticket=TimberTicket(path=f"{side} Side Rail", tags=("side rail",)),
        )
    end_boards = {}
    for end, sign in (("Head", 1), ("Foot", -1)):
        end_boards[end] = create_axis_aligned_timber(
            bottom_position=create_v3(-end_board_length / 2, sign * post_y, end_board_top - end_board_size[1] / 2),
            length=end_board_length,
            size=end_board_size,
            length_direction=TimberFace.RIGHT,
            width_direction=TimberFace.FRONT,
            ticket=TimberTicket(path=f"{end} Board", tags=("end board",)),
        )

    joints = []
    # Each side rail goes through the head and foot posts; its tusks go in level from outside the bed.
    for side, rail in side_rails.items():
        outward = create_v3(1 if side == "Right" else -1, 0, 0)
        for end, rail_end in (("Head", TimberEnd.TOP), ("Foot", TimberEnd.BOTTOM)):
            post = posts[f"{end} {side} Post"]
            joints.append(cut_practice_tusked_mortise_and_tenon_joint_on_plane_aligned_timbers(
                ButtJointTimberArrangement(
                    butt_timber=rail, receiving_timber=post, butt_timber_end=rail_end,
                    front_face_on_butt_timber=rail.get_closest_oriented_long_face_from_global_direction(outward)),
                tenon_width_relative_to_joint=side_tenon_size[0],
                tenon_height_relative_to_joint=side_tenon_size[1],
                tenon_length_past_opposite_shoulder=side_tenon_stickout,
                tusk_parameters=side_tusk,
                relief=None,
            ))
    # Each end board goes through its two posts, higher up than the side rails; its tusks go in level
    # from the head or foot side.
    for end, board in end_boards.items():
        outward = create_v3(0, 1 if end == "Head" else -1, 0)
        for side, board_end in (("Right", TimberEnd.TOP), ("Left", TimberEnd.BOTTOM)):
            joints.append(cut_practice_tusked_mortise_and_tenon_joint_on_plane_aligned_timbers(
                ButtJointTimberArrangement(
                    butt_timber=board, receiving_timber=posts[f"{end} {side} Post"], butt_timber_end=board_end,
                    front_face_on_butt_timber=board.get_closest_oriented_long_face_from_global_direction(outward)),
                tenon_width_relative_to_joint=end_tenon_size[0],
                tenon_height_relative_to_joint=end_tenon_size[1],
                tenon_length_past_opposite_shoulder=end_tenon_stickout,
                tusk_parameters=end_tusk,
                relief=None,
            ))

    # The slats span the side rails, their tenons through the rails; the middle one runs past and is tusked.
    rail_outer_x = post_x + side_rail_size[0] / 2
    slat_pitch = inside_length / slat_count
    slat_top = side_rail_top - slat_top_below_rail_top
    middle = slat_count // 2
    slats = []
    for i in range(slat_count):
        overhang = middle_slat_stickout if i == middle else scalar(0)
        size = middle_slat_size if i == middle else slat_size
        slat = create_axis_aligned_timber(
            bottom_position=create_v3(-rail_outer_x - overhang, -inside_length / 2 + slat_pitch * (i + scalar(1, 2)),
                                      slat_top - size[1] / 2),
            length=2 * (rail_outer_x + overhang),
            size=size,
            length_direction=TimberFace.RIGHT,
            width_direction=TimberFace.FRONT,
            ticket=TimberTicket(path=f"Slat {i + 1}", tags=("slat",)),
        )
        slats.append(slat)
        for side, slat_end in (("Right", TimberEnd.TOP), ("Left", TimberEnd.BOTTOM)):
            arrangement = ButtJointTimberArrangement(butt_timber=slat, receiving_timber=side_rails[side],
                                                     butt_timber_end=slat_end)
            if i == middle:
                # The tusk goes in level, from the head side.
                joints.append(cut_practice_tusked_mortise_and_tenon_joint_on_plane_aligned_timbers(
                    replace(arrangement, top_face_on_butt_timber=slat.get_closest_oriented_long_face_from_global_direction(
                        create_v3(0, 1, 0))),
                    tenon_width_relative_to_joint=middle_slat_tenon_size[0],
                    tenon_height_relative_to_joint=middle_slat_tenon_size[1],
                    tenon_length_past_opposite_shoulder=middle_slat_stickout,
                    tusk_parameters=middle_slat_tusk,
                    relief=None,
                ))
            else:
                joints.append(cut_mortise_and_tenon_joint_on_face_aligned_timbers(
                    arrangement,
                    tenon_width_relative_to_joint=slat_tenon_size[0],
                    tenon_height_relative_to_joint=slat_tenon_size[1],
                    tenon_length=side_rail_size[0],
                    mortise_depth=None,
                    relief=None,
                ))

    frame = replace(Frame.from_joints(joints, name="Viking bed", kiwari=k), footprints=[footprint])
    # Knock out the rails' tusks and draw off the head and foot, then the middle slat's tusks and one rail;
    # last, the end boards' tusks come out and the end boards come out of the posts.
    return frame.with_assembly_beta([
        AssemblyStage("head", members=AssemblyUnit([posts["Head Right Post"], posts["Head Left Post"],
                                                    end_boards["Head"]]), min_travel=cm(40)),
        AssemblyStage("foot", members=AssemblyUnit([posts["Foot Right Post"], posts["Foot Left Post"],
                                                    end_boards["Foot"]]), min_travel=cm(40)),
        AssemblyStage("right side rail", members=side_rails["Right"], min_travel=cm(30)),
        AssemblyStage("slats", members=slats, min_travel=cm(25)),
        AssemblyStage("posts off the end boards", members=[posts["Head Right Post"], posts["Foot Right Post"]],
                      min_travel=cm(20)),
        AssemblyStage("end boards", members=list(end_boards.values()), min_travel=cm(20)),
    ])
