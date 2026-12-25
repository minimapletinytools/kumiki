# Last checked on kumiki 0.9.17
"""Purpose
-------
Build a coffee table held together by Japanese joinery: ten kinds of joint and no fasteners.
Use it to see how splices, corner, cross and board joints are fitted around shared timbers.

Concepts demonstrated — overview
-------------------------------
Furniture; small structure; orthogonal, face-aligned frame; splices; boards; decorative cuts.

Concepts demonstrated — details
------------------------------
Legs stand inside the corners of a footprint and are split with `split_timber`, then spliced with
a four-sided gooseneck (shiho kama tsugi). Plates, girts and rafters are placed from other timbers
with `attach_face_aligned_timber`; the top boards are `Board`s placed directly.

The long plates are split between two rafters and spliced with a hakosen tsugi, its keyed faces
turned in and down. They sit on the legs with pegged mortise and tenons and meet the short plates
in mitered and keyed laps of three fingers. The girts go into the legs as nuki ends (sage kama),
below the leg splices. The rafters sit a quarter of their height into the plates, the outer
two in cross laps with narrowed mouths and the middle one in cross laps with X-shaped notches (tasuki
gake watari ago), and run an inch past them. Each top board slides toward the middle of the
table: on the middle rafter along a stopped sliding dovetail, locked by a loose key, and on the
outer rafters into blind housed dovetails (yose ari). The key is drawn 1 mm, so it presses the
two boards together where they meet in a tongue and groove.

Legs are 4 mm narrower than the plates, which leaves a step where they meet.

Three woods, light, medium and dark, are laid out so that the two timbers at every joint differ, except the
two top boards, which are both light. Each peg, wedge and key is of the wood its joint's timbers are not.

Several joints are the basic variants, sized from their timbers. Sizes and offsets are source
constants; it does not expose Kiwari controls.

`japanese_coffee_table.md` beside this file lists the prompts it was written from.
"""

__title__ = {"en": "Japanese joinery coffee table", "ja": "継手仕口のコーヒーテーブル"}

from dataclasses import replace
from typing import List, Optional, Tuple

from kumiki import *
from kumiki.timber import compute_timber_orientation


LIGHT_WOOD = "hinoki"
MEDIUM_WOOD = "white_oak"
DARK_WOOD = "black_cherry"


@frame
def japanese_coffee_table(k: Optional[Kiwari] = None) -> Frame:
    # The long sides are the front and back (along X), the short sides the left and right (along Y).
    base_length = inches(40)
    base_width = inches(20)

    leg_height = inches(25, 2)
    # Where the splice's goosenecks end. They reach down twice the leg's width from here.
    leg_splice_height = inches(23, 2)

    plate_size = create_v2(inches(5, 2), inches(5, 2))
    # A leg is narrower than the plate it carries: a step where they meet.
    reveal = mm(4)
    leg_size = create_v2(plate_size[0] - reveal, plate_size[0] - reveal)
    peg_size = mm(15)
    plate_overhang = inches(3)

    girt_size = create_v2(inches(2), inches(1))   # 2 tall, 1 thick
    girt_height = inches(5, 2)

    footprint = Footprint([
        create_v2(0, 0),                      # 0: front left
        create_v2(base_length, 0),            # 1: front right
        create_v2(base_length, base_width),   # 2: back right
        create_v2(0, base_width),             # 3: back left
    ])  # type: ignore[arg-type]

    def leg(corner: int, name: str, lower_wood: str, upper_wood: str) -> Tuple[Timber, Timber]:
        whole = create_vertical_timber_on_footprint_corner(
            footprint, corner, leg_height, FootprintLocation.INSIDE, leg_size, ticket=name)
        return split_timber(whole, leg_splice_height,
                            ticket1=TimberTicket(path=f"{name} (lower)", material=lower_wood, tags=(GenericTag("leg"),)),
                            ticket2=TimberTicket(path=f"{name} (upper)", material=upper_wood, tags=(GenericTag("leg"),)))

    front_left_lower, front_left_upper = leg(0, "Front Left Leg", LIGHT_WOOD, DARK_WOOD)
    front_right_lower, front_right_upper = leg(1, "Front Right Leg", DARK_WOOD, LIGHT_WOOD)
    back_right_lower, back_right_upper = leg(2, "Back Right Leg", DARK_WOOD, LIGHT_WOOD)
    back_left_lower, back_left_upper = leg(3, "Back Left Leg", LIGHT_WOOD, DARK_WOOD)

    def toward(timber: Timber, other: Timber) -> TimberLongFace:
        return timber.get_closest_oriented_long_face_from_global_direction(
            other.get_bottom_position_global() - timber.get_bottom_position_global())

    def plate(left_leg: Timber, right_leg: Timber, name: str) -> Timber:
        return attach_face_aligned_timber(
            original_timber=left_leg,
            size=plate_size,
            original_timber_long_face_that_attached_timber_points_to=toward(left_leg, right_leg),
            attached_timber_length_or_target=right_leg,
            attached_timber_stickout=Stickout.symmetric(plate_overhang, StickoutReference.OUTSIDE),
            original_timber_end_to_measure_from_for_length_position=TimberEnd.TOP,
            length_position_measurement=-plate_size[1] / 2,
            ticket=name,
        )

    front_plate = plate(front_left_upper, front_right_upper, "Front Plate")
    back_plate = plate(back_left_upper, back_right_upper, "Back Plate")

    def girt(front_leg: Timber, back_leg: Timber, name: str, wood: str) -> Timber:
        return attach_face_aligned_timber(
            original_timber=front_leg,
            size=girt_size,
            original_timber_long_face_that_attached_timber_points_to=toward(front_leg, back_leg),
            attached_timber_length_or_target=back_leg,
            original_timber_end_to_measure_from_for_length_position=TimberEnd.BOTTOM,
            length_position_measurement=girt_height,
            ticket=TimberTicket(path=name, material=wood, tags=(GenericTag("girt"),)),
        )

    left_girt = girt(front_left_lower, back_left_lower, "Left Girt", DARK_WOOD)
    right_girt = girt(front_right_lower, back_right_lower, "Right Girt", LIGHT_WOOD)

    # -- The short plates and the rafters run front to back, placed along the front plate -------
    rafter_size = create_v2(inches(3, 2), inches(2))   # 1 1/2 wide, 2 tall
    # A rafter is let a quarter of its height into the plates and stands the rest above them.
    rafter_overlap = rafter_size[1] / 4
    rafter_rise = plate_size[1] / 2 + rafter_size[1] / 2 - rafter_overlap
    rafter_overhang = inches(1)
    # Just inside the legs, clear of their tenons.
    rafter_gap_from_leg = inches(1, 2)

    def across(distance_from_left_end: Numeric, size: V2, rise: Numeric, overhang: Numeric, name: str, tag: str,
               wood: str) -> Timber:
        return attach_face_aligned_timber(
            original_timber=front_plate,
            size=size,
            original_timber_long_face_that_attached_timber_points_to=toward(front_plate, back_plate),
            attached_timber_length_or_target=back_plate,
            attached_timber_stickout=Stickout.symmetric(overhang, StickoutReference.OUTSIDE),
            original_timber_end_to_measure_from_for_length_position=TimberEnd.BOTTOM,
            length_position_measurement=distance_from_left_end,
            lateral_position_measurement=-rise,   # the lateral axis points down here
            ticket=TimberTicket(path=name, material=wood, tags=(GenericTag(tag),)),
        )

    frame_length = front_plate.length
    left_plate = across(plate_size[0] / 2, plate_size, scalar(0), scalar(0), "Left Plate", "plate", DARK_WOOD)
    right_plate = across(frame_length - plate_size[0] / 2, plate_size, scalar(0), scalar(0), "Right Plate", "plate", LIGHT_WOOD)

    first_rafter_position = plate_overhang + leg_size[0] + rafter_gap_from_leg + rafter_size[0] / 2
    left_rafter = across(first_rafter_position, rafter_size, rafter_rise, rafter_overhang, "Left Rafter", "rafter", MEDIUM_WOOD)
    middle_rafter = across(frame_length / 2, rafter_size, rafter_rise, rafter_overhang, "Middle Rafter", "rafter", MEDIUM_WOOD)
    right_rafter = across(frame_length - first_rafter_position, rafter_size, rafter_rise, rafter_overhang, "Right Rafter", "rafter", MEDIUM_WOOD)

    # -- The two top boards run the long way, lowered onto the rafters by the dovetail's depth ----
    top_thickness = inches(7, 8)
    # Past the plates. The top is larger than the base all round and covers the rafter ends.
    top_overhang_ends = inches(5)
    top_overhang_sides = inches(4)
    dovetail_depth = inches(3, 8)
    tongue_depth = top_thickness / 3

    top_length = frame_length + top_overhang_ends * 2
    half_top_width = base_width / 2 + top_overhang_sides
    rafter_top = leg_height + plate_size[1] + rafter_size[1] - rafter_overlap
    top_centre_height = rafter_top - dovetail_depth + top_thickness / 2
    top_left_end = -plate_overhang - top_overhang_ends
    along_x, along_y = create_v3(1, 0, 0), create_v3(0, 1, 0)

    def top_board(width: Numeric, centre_y: Numeric, name: str, wood: str) -> Board:
        return Board(
            length=top_length,
            size=create_v2(width, top_thickness),
            transform=Transform(position=create_v3(top_left_end, centre_y, top_centre_height),
                                orientation=compute_timber_orientation(along_x, along_y)),
            ticket=BoardTicket(path=name, material=wood, tags=(GenericTag("top"),)),
        )

    # The front board carries the tongue, so it is wider by the tongue's depth.
    front_top = top_board(half_top_width + tongue_depth,
                          base_width / 2 - half_top_width / 2 + tongue_depth / 2, "Front Top", LIGHT_WOOD)
    back_top = top_board(half_top_width, base_width / 2 + half_top_width / 2, "Back Top", LIGHT_WOOD)

    joints: List[Joint] = []
    up = create_v3(0, 0, 1)

    def face_toward(timber: PerfectTimberWithin, direction: V3) -> TimberLongFace:
        return timber.get_closest_oriented_long_face_from_global_direction(direction)

    # -- Legs: a four-sided gooseneck splice (shiho kama tsugi) with dadoes ------------------------
    leg_width = leg_size[0]
    gooseneck_length = leg_width * 2
    for lower, upper in ((front_left_lower, front_left_upper), (front_right_lower, front_right_upper),
                         (back_right_lower, back_right_upper), (back_left_lower, back_left_upper)):
        joints.append(cut_practice_four_sided_gooseneck_with_dadoes_splice_joint_on_coaxial_matched_timbers(
            SpliceJointTimberArrangement(timber1=lower, timber2=upper, timber1_end=TimberEnd.TOP, timber2_end=TimberEnd.BOTTOM),
            gooseneck_length=gooseneck_length,
            timber1_shoulder_position_from_timber1_end=gooseneck_length,
            gooseneck_small_width=leg_width / 4,
            gooseneck_large_width=leg_width / 2,
            gooseneck_head_length=gooseneck_length / 3,
            dado_depth=leg_width / 4,
            dado_width=leg_width / 8,
        ))

    # -- Long plates: split between two rafters and spliced with a hakosen tsugi ----------------
    # Midway between the left and middle rafters on the front plate, and between the middle and
    # right ones on the back plate, so no rafter sits on a splice.
    splice_position = (first_rafter_position + frame_length / 2) / 2
    front_plate_left, front_plate_right = split_timber(
        front_plate, splice_position,
        ticket1=TimberTicket(path="Front Plate (left)", material=LIGHT_WOOD, tags=(GenericTag("plate"),)),
        ticket2=TimberTicket(path="Front Plate (right)", material=DARK_WOOD, tags=(GenericTag("plate"),)))
    back_plate_left, back_plate_right = split_timber(
        back_plate, frame_length - splice_position,
        ticket1=TimberTicket(path="Back Plate (left)", material=LIGHT_WOOD, tags=(GenericTag("plate"),)),
        ticket2=TimberTicket(path="Back Plate (right)", material=DARK_WOOD, tags=(GenericTag("plate"),)))
    # The two keyed faces look into the table and down, so the outside and the top show one square line.
    for left_piece, right_piece, inward in ((front_plate_left, front_plate_right, along_y),
                                            (back_plate_left, back_plate_right, -along_y)):
        joints.append(cut_basic_practice_hakosen_tsugi_on_coaxial_matched_square_timbers(SpliceJointTimberArrangement(
            timber1=left_piece, timber2=right_piece, timber1_end=TimberEnd.TOP, timber2_end=TimberEnd.BOTTOM,
            front_face_on_timber1=face_toward(left_piece, inward),
            top_face_on_timber1=face_toward(left_piece, -up))))

    # -- Legs into the long plates: pegged mortise and tenon --------------------------------------
    for upper_leg, plate_half in ((front_left_upper, front_plate_left), (front_right_upper, front_plate_right),
                                  (back_right_upper, back_plate_right), (back_left_upper, back_plate_left)):
        # The basic tenon's proportions, written out so the peg can be sized: 3/4 of the leg along
        # the plate, 1/3 of it across, 3/4 of the way up through the plate.
        tenon_length = plate_size[1] * scalar(3, 4)
        outward = -along_y if upper_leg in (front_left_upper, front_right_upper) else along_y
        joints.append(cut_mortise_and_tenon_joint_on_face_aligned_timbers(
            # The peg goes in through the face of the plate that looks out of the table.
            ButtJointTimberArrangement(butt_timber=upper_leg, receiving_timber=plate_half, butt_timber_end=TimberEnd.TOP,
                                       front_face_on_butt_timber=face_toward(upper_leg, outward)),
            tenon_length=tenon_length,
            tenon_width_relative_to_joint=leg_size[0] * scalar(3, 4),   # along the plate
            tenon_height_relative_to_joint=leg_size[1] / 3,             # across it
            mortise_depth=tenon_length,
            peg_parameters=SimplePegParameters(
                shape=PegShape.SQUARE, size=peg_size,
                peg_positions=[(tenon_length / 2, scalar(0))]),
        ))

    # -- Plate corners: mitered and keyed lap (hako aikaki shachi sen shiguchi) -------------------
    for long_half, long_end, short_plate, short_end in (
            (front_plate_left, TimberEnd.BOTTOM, left_plate, TimberEnd.BOTTOM),
            (front_plate_right, TimberEnd.TOP, right_plate, TimberEnd.BOTTOM),
            (back_plate_right, TimberEnd.TOP, right_plate, TimberEnd.TOP),
            (back_plate_left, TimberEnd.BOTTOM, left_plate, TimberEnd.TOP)):
        joints.append(cut_mitered_and_keyed_lap_joint_on_plane_aligned_timbers(
            CornerJointTimberArrangement(
                timber1=long_half, timber2=short_plate, timber1_end=long_end, timber2_end=short_end,
                front_face_on_timber1=face_toward(long_half, up)),
            num_laps=3))

    # -- Girts into the legs: nuki end (sage kama), wedged from above ----------------------------
    for girt_timber, front_leg, back_leg in ((left_girt, front_left_lower, back_left_lower),
                                             (right_girt, front_right_lower, back_right_lower)):
        for girt_end, leg_timber in ((TimberEnd.BOTTOM, front_leg), (TimberEnd.TOP, back_leg)):
            joints.append(cut_basic_nuki_end_joint_on_face_aligned_timbers(ButtJointTimberArrangement(
                butt_timber=girt_timber, receiving_timber=leg_timber, butt_timber_end=girt_end,
                top_face_on_butt_timber=face_toward(girt_timber, up))))

    # -- Rafters onto the plates: cross laps, X-shaped notches in the middle, narrowed mouths outside --
    for rafter, plate_halves in ((left_rafter, (front_plate_left, back_plate_left)),
                                 (middle_rafter, (front_plate_right, back_plate_left)),
                                 (right_rafter, (front_plate_right, back_plate_right))):
        cut_lap = (cut_basic_practice_cross_lap_joint_with_X_shaped_notch_on_face_aligned_timbers
                   if rafter is middle_rafter else cut_basic_cross_lap_joint)
        for plate_half in plate_halves:
            joints.append(cut_lap(CrossJointTimberArrangement(
                timber1=plate_half, timber2=rafter, front_face_on_timber1=face_toward(plate_half, up))))

    # -- Top boards onto the rafters: a keyed sliding dovetail in the middle, yose ari outside ----
    dovetail_inset = inches(1)
    # A loose key across each dovetail, let into the board from below beside the rafter. Its housing
    # in the board is drawn toward the outside, so driving it in pushes the board toward the middle
    # of the table, against the other board.
    key_draw = mm(-1)
    key = SlidingDovetailKeyParameters(
        key_width=inches(1, 2), key_length=rafter_size[0]*2, key_depth=inches(1, 4),
        key_start_position_past_top_face_on_butt_timber=rafter_size[0]*0.5,
        key_offset_from_front_face_on_butt_timber=inches(4),
        housing_draw_offset=key_draw)
    yose_ari_length = inches(2)
    yose_ari_offset = inches(2)
    seam_y = base_width / 2
    for board, outer_end, inward in ((front_top, TimberFace.BOTTOM, along_y), (back_top, TimberFace.TOP, -along_y)):
        # The middle rafter: a keyed sliding dovetail.
        joints.append(cut_practice_sliding_dovetail_joint_with_locking_keys(
            ButtJointBoardArrangement(
                butt_timber=middle_rafter, receiving_timber=board,
                butt_timber_face=middle_rafter.get_closest_oriented_face_from_global_direction(up),
                front_face_on_butt_timber=outer_end,
                top_face_on_butt_timber=middle_rafter.get_closest_oriented_face_from_global_direction(along_x)),
            dovetail_depth=dovetail_depth,
            dovetail_small_width=rafter_size[0] / 2,
            dovetail_angle=atan(scalar(1, 6)),
            keys=[key],
            # Stopped short of the outer end only: with no length given the dovetail runs on to
            # the rafter's far end, so the two boards share one tail and neither cut removes
            # the other's.
            shorten_dovetail_by=dovetail_inset,
        ))
        # The outer rafters: blind housed dovetails (yose ari). The board drops over the tenons,
        # then slides toward the middle of the table.
        for rafter in (left_rafter, right_rafter):
            joint = cut_practice_blind_housed_dovetail_board_joint_on_plane_aligned_timbers(
                ButtJointBoardArrangement(
                    butt_timber=rafter, receiving_timber=board,
                    butt_timber_face=rafter.get_closest_oriented_face_from_global_direction(up),
                    top_face_on_butt_timber=outer_end),
                dovetail_small_width=rafter_size[0] / 2,
                dovetail_angle=atan(scalar(1, 6)),
                dovetail_length=yose_ari_length,
                dovetail_depth=dovetail_depth,
                dovetail_offset_from_top_face=yose_ari_offset,
            )
            # The cut lowers the whole rafter around its tenon; keep it to this board's half, so
            # it leaves the other board's tenon standing.
            cutting = joint.cuttings[rafter.ticket.path]
            this_half = adopt_csg(None, rafter.transform, HalfSpace(normal=-inward, offset=safe_dot_product(-inward, along_y) * seam_y))
            joints.append(replace(joint, cuttings={
                **joint.cuttings,
                rafter.ticket.path: replace(cutting, negative_csg=Intersection(cutting.negative_csg, this_half)),
            }))

    # -- The two boards to each other: tongue and groove ------------------------------------------
    joints.append(cut_basic_tongue_and_groove_joint(front_top, back_top))

    # -- Rounded ends on the boards --------------------------------------------------------------
    rounded_end_radius = inches(18)
    for board in (front_top, back_top):
        for end in (TimberFace.BOTTOM, TimberFace.TOP):
            joints.append(cut_practice_rounded_end_decoration(
                timber=board, rounded_face=TimberFace.FRONT, rounded_end=end,
                radius=rounded_end_radius, distance_from_end=rounded_end_radius))

    joints = [with_accessories_of_the_other_wood(joint) for joint in joints]
    frame = Frame.from_joints(joints, name="Japanese joinery coffee table")
    return replace(with_disassembly(frame), footprints=[footprint])


def with_accessories_of_the_other_wood(joint: Joint) -> Joint:
    """Return the joint with its pegs, wedges and keys made of a wood none of its timbers is."""
    used = [cutting.timber.ticket.material for cutting in joint.cuttings.values()]
    wood = next(wood for wood in (MEDIUM_WOOD, LIGHT_WOOD, DARK_WOOD) if MaterialName(wood) not in used)
    return replace(joint, jointAccessories={
        name: replace(accessory, ticket=replace(accessory.ticket, material=wood))
        for name, accessory in joint.jointAccessories.items()})


def with_disassembly(frame: Frame) -> Frame:
    """Return the table taken apart: the top with its rafters, the stretchers, the legs, then each of
    those sets into its timbers."""
    tagged, named = frame.timbers_tagged, frame.timbers_matching
    top = [*tagged("top"), *tagged("rafter")]
    return frame.with_assembly_beta([
        # High enough that its rafters, dropped out later, stay clear of the plates.
        AssemblyStage("top and rafters", members=AssemblyUnit(top), min_travel=inches(16)),
        # The end plates slide out of the corner laps; each spliced plate then lifts off its leg tenons.
        AssemblyStage("stretchers", min_travel=inches(6), members=[
            *named("Left Plate", "Right Plate"), AssemblyUnit(named("Front Plate*")), AssemblyUnit(named("Back Plate*"))]),
        # A girt is tenoned into a leg at each end, so it only comes free as its legs part.
        AssemblyStage("legs", members=[*tagged("leg"), *tagged("girt")], min_travel=inches(6)),
        # Each board slides 2 inches off its yose ari, still on the middle rafter's dovetail; the outer
        # rafters then drop out, and the boards slide the rest of the way off the middle rafter.
        AssemblyStage("top boards and rafters", members=top, min_travel=inches(4)),
        AssemblyStage("plate splices", members=named("Front Plate*", "Back Plate*"), min_travel=inches(4)),
    ])
