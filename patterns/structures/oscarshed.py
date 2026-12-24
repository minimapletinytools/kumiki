# Last checked on kumiki 0.9.0
"""Purpose
-------
Build a small rectangular shed with a single-pitch roof.

Concepts demonstrated — overview
-------------------------------
Standard timber-frame structure; small building; orthogonal walls; sloping rafters.

Concepts demonstrated — details
------------------------------
An 8-by-4-foot footprint supports mudsills, posts, beams, and infill members. Five parallel
rafters span unequal-height top plates to form a single-pitch roof; housing cuts seat them in
the plates. The two sides and three back bays are filled with 1x6 boards set into grooves
in the frame, and each floor bay between the joists is 2x6 boards dropped into a rebate in the frame. Dimensions and counts are source constants. Drawings: the whole frame, each wall,
the floor, the roof and each distinct piece, every view fitted to its timbers.
Recipe notes
------------
Oscar's Shed - A simple timber frame shed structure
Built using the Kumiki API
"""

__title__ = {"en": "Oscar's shed", "ja": "オスカーの小屋"}

from dataclasses import replace
from typing import Optional

from kumiki import *
from kumiki.timber import Frame
from kumiki.ticket import TimberTicket
from kumiki.csg.required_features import required_features
from kumiki.joints.workshop.basic_joints import cut_basic_mitered_and_keyed_lap_joint_on_plane_aligned_timbers


# ============================================================================
# PARAMETERS - Modify these to adjust the shed design
# ============================================================================

# Footprint dimensions (using dimensional helpers)
# the "front/back" of the shed is along the X axis (i.e. the front is wider than it is deep)
# the "sides" of the shed are along the Y axis
base_width = feet(8)      # Long dimension (X direction)
base_length = feet(4)     # Short dimension (Y direction)

# Post parameters
post_inset = inches(5)      # 3 inch inset from corners (2 inches is half the width of a 4x4 post so 2+3=5)

# erhm, look too hard about these measurements. The actual height of the posts gets determined by joints. These #s are just here for initial placement of the posts.
post_back_height = feet(4)   # Height of back posts
post_front_height = feet(5)   # Height of front posts

# Timber size definitions using dimensional helpers
# Format: (vertical dimension, horizontal depth)
small_timber_size = create_v2(inches(4), inches(scalar(5, 2)))   # 4" vertical x 2.5" depth
med_timber_size = create_v2(inches(4), inches(4))                   # 4" x 4"
big_timber_size = create_v2(inches(6), inches(4))                   # 6" vertical x 4" depth

# Wall boards: nominal 1x6 (actual 3/4" x 5-1/2"), set into a groove this deep all round.
wall_board_width = inches(scalar(11, 2))
wall_board_thickness = inches(scalar(3, 4))
wall_board_groove_depth = inches(scalar(1, 2))

# Floor boards: nominal 2x6 (actual 1-1/2" x 5-1/2"), each end resting on a ledge this wide.
floor_board_width = inches(scalar(11, 2))
floor_board_thickness = inches(scalar(3, 2))
floor_board_ledge_width = inches(scalar(1, 2))


def _boards_in_grooved_frame(
    frame_timbers: list,
    start: V3,
    width_direction: V3,
    width: Numeric,
    height: Numeric,
    name: str,
    bottom_groove_depth: Numeric = wall_board_groove_depth,
) -> Joint:
    """Return a joint filling an opening with horizontal 1x6 boards set into a groove in `frame_timbers`.

    `start` is the opening's bottom corner where the boards begin, on the boards' centre plane;
    the boards run along `width_direction` (unit, horizontal) for `width` and stack up for `height`.
    Full boards stack from the bottom and the top one is ripped to what is left.
    `bottom_groove_depth` is how far the bottom board reaches below the opening: 0 when it rests on the floor.
    """
    up = create_v3(scalar(0), scalar(0), scalar(1))
    stack = height + wall_board_groove_depth + bottom_groove_depth
    full_boards = int(stack // wall_board_width)
    widths = [wall_board_width] * full_boards
    if stack - full_boards * wall_board_width > 0:
        widths.append(stack - full_boards * wall_board_width)
    boards = []
    offset = -bottom_groove_depth
    for i, board_width in enumerate(widths, start=1):
        boards.append(Board(
            length=width + 2 * wall_board_groove_depth,
            size=create_v2(board_width, wall_board_thickness),
            transform=Transform(
                position=start + up * (offset + board_width / scalar(2)) - width_direction * wall_board_groove_depth,
                orientation=Orientation.from_z_and_x(width_direction, up),
            ),
            ticket=BoardTicket(path=f"{name} {i}", tags=("board", "1x6")),
        ))
        offset += board_width
    return cut_practice_board_in_grooved_rectangular_frame_joint_on_face_aligned_timbers(
        boards=PanelBoardArrangement(boards=boards),
        frame_timbers=ExtendedTimberArrangement(timbers=frame_timbers),
    )


def _floor_boards_in_rebate(frame_timbers: list, corner: V3, width: Numeric, depth: Numeric, name: str) -> Joint:
    """Return a joint flooring an opening with 2x6 boards dropped into a rebate in `frame_timbers`.

    `corner` is the opening's front-left corner at the height of the floor's top; the opening runs `width`
    along X and `depth` along Y. The boards run along X, each end on a ledge, and fill `depth` without
    reaching past it. They are ripped to one width, the fewest boards no wider than a 2x6.
    """
    along_x = create_v3(scalar(1), scalar(0), scalar(0))
    along_y = create_v3(scalar(0), scalar(1), scalar(0))
    up = create_v3(scalar(0), scalar(0), scalar(1))
    board_count = -int(-depth // floor_board_width)
    board_width = depth / board_count
    start = corner - along_x * floor_board_ledge_width - up * (floor_board_thickness / scalar(2))
    boards = [
        Board(
            length=width + 2 * floor_board_ledge_width,
            size=create_v2(board_width, floor_board_thickness),
            transform=Transform(
                position=start + along_y * (board_width * i + board_width / scalar(2)),
                orientation=Orientation.from_z_and_x(along_x, along_y),
            ),
            ticket=BoardTicket(path=f"{name} {i + 1}", tags=("board", "2x6")),
        )
        for i in range(board_count)
    ]
    return cut_practice_board_in_rebate_joint_on_face_aligned_timbers(
        boards=PanelBoardArrangement(boards=boards, top_face_on_first_board=TimberLongFace.FRONT),
        frame_timbers=ExtendedTimberArrangement(timbers=frame_timbers),
    )


def create_oscarshed(center: Optional[V3] = None) -> Frame:
    """
    Create Oscar's Shed structure.
    
    Args:
        center: Optional center position for the structure (default: origin)
    
    Returns:
        Frame: Frame object containing all cut timbers and accessories for the complete shed
    """
    # Note: Dimensions are already in meters from dimensional helpers
    
    # Default center to origin if not provided
    if center is None:
        center = create_v3(scalar(0), scalar(0), scalar(0))
    
    # ============================================================================
    # BUILD THE STRUCTURE
    # ============================================================================

    # Create the footprint (rectangular, counter-clockwise from bottom-left)
    # Offset by center position (only x and y components)
    footprint_corners = [
        create_v2(center[0] + scalar(0), center[1] + scalar(0)),     # Corner 0: Front-left
        create_v2(center[0] + base_width, center[1] + scalar(0)),      # Corner 1: Front-right
        create_v2(center[0] + base_width, center[1] + base_length),      # Corner 2: Back-right
        create_v2(center[0] + scalar(0), center[1] + base_length)      # Corner 3: Back-left
    ]
    footprint = Footprint(footprint_corners)  # type: ignore[arg-type]

    # ============================================================================
    # Create mudsills on all 4 sides (INSIDE the footprint)
    # ============================================================================
    
    mudsill_size = big_timber_size

    # Front mudsill (corner 0 to corner 1) - along X axis
    # Length is automatically calculated from boundary side
    mudsill_front = create_horizontal_timber_on_footprint(
        footprint, 0, FootprintLocation.INSIDE, mudsill_size,
        ticket=TimberTicket(path="Front Mudsill", tags=("mudsill", "4x6"))
    )

    # Right mudsill (corner 1 to corner 2) - along Y axis
    mudsill_right = create_horizontal_timber_on_footprint(
        footprint, 1, FootprintLocation.INSIDE, mudsill_size,
        ticket=TimberTicket(path="Right Mudsill", tags=("mudsill", "4x6"))
    )

    # Back mudsill (corner 2 to corner 3) - along X axis
    mudsill_back = create_horizontal_timber_on_footprint(
        footprint, 2, FootprintLocation.INSIDE, mudsill_size,
        ticket=TimberTicket(path="Back Mudsill", tags=("mudsill", "4x6"))
    )

    # Left mudsill (corner 3 to corner 0) - along Y axis
    mudsill_left = create_horizontal_timber_on_footprint(
        footprint, 3, FootprintLocation.INSIDE, mudsill_size,
        ticket=TimberTicket(path="Left Mudsill", tags=("mudsill", "4x6"))
    )

    # ============================================================================
    # Create miter joints at all four corners of the mudsill rectangle
    # ============================================================================
    
    # Corner 0 (front-left): Front mudsill BOTTOM meets Left mudsill TOP
    # Front mudsill goes from corner 0 to corner 1 (BOTTOM=corner 0, TOP=corner 1)
    # Left mudsill goes from corner 3 to corner 0 (BOTTOM=corner 3, TOP=corner 0)
    joint_corner_0 = cut_basic_mitered_and_keyed_lap_joint_on_plane_aligned_timbers(
        arrangement=CornerJointTimberArrangement(
            timber1=mudsill_front,
            timber2=mudsill_left,
            timber1_end=TimberEnd.BOTTOM,
            timber2_end=TimberEnd.TOP,
            front_face_on_timber1=TimberLongFace.RIGHT,
        ),
    )
    
    # Corner 1 (front-right): Front mudsill TOP meets Right mudsill BOTTOM
    # Front mudsill goes from corner 0 to corner 1 (BOTTOM=corner 0, TOP=corner 1)
    # Right mudsill goes from corner 1 to corner 2 (BOTTOM=corner 1, TOP=corner 2)
    joint_corner_1 = cut_basic_mitered_and_keyed_lap_joint_on_plane_aligned_timbers(
        arrangement=CornerJointTimberArrangement(
            timber1=mudsill_front,
            timber2=mudsill_right,
            timber1_end=TimberEnd.TOP,
            timber2_end=TimberEnd.BOTTOM,
            front_face_on_timber1=TimberLongFace.RIGHT,
        ),
    )
    
    # Corner 2 (back-right): Right mudsill TOP meets Back mudsill BOTTOM
    # Right mudsill goes from corner 1 to corner 2 (BOTTOM=corner 1, TOP=corner 2)
    # Back mudsill goes from corner 2 to corner 3 (BOTTOM=corner 2, TOP=corner 3)
    joint_corner_2 = cut_basic_mitered_and_keyed_lap_joint_on_plane_aligned_timbers(
        arrangement=CornerJointTimberArrangement(
            timber1=mudsill_right,
            timber2=mudsill_back,
            timber1_end=TimberEnd.TOP,
            timber2_end=TimberEnd.BOTTOM,
            front_face_on_timber1=TimberLongFace.RIGHT,
        ),
    )
    
    # Corner 3 (back-left): Back mudsill TOP meets Left mudsill BOTTOM
    # Back mudsill goes from corner 2 to corner 3 (BOTTOM=corner 2, TOP=corner 3)
    # Left mudsill goes from corner 3 to corner 0 (BOTTOM=corner 3, TOP=corner 0)
    joint_corner_3 = cut_basic_mitered_and_keyed_lap_joint_on_plane_aligned_timbers(
        arrangement=CornerJointTimberArrangement(
            timber1=mudsill_back,
            timber2=mudsill_left,
            timber1_end=TimberEnd.TOP,
            timber2_end=TimberEnd.BOTTOM,
            front_face_on_timber1=TimberLongFace.RIGHT,
        ),
    )

    # ============================================================================
    # Create posts at corners (inset 6 inches from corners on long side)
    # ============================================================================

    # Post size: 4" x 4" (med_timber_size)
    post_size = med_timber_size
    
    # Front-left post (on front boundary side, inset from left corner)
    # Side 0 goes from corner 0 (front-left) to corner 1 (front-right)
    post_front_left = create_vertical_timber_on_footprint_side(
        footprint,
        side_index=0,
        distance_along_side=post_inset,
        length=post_front_height,
        location_type=FootprintLocation.INSIDE,
        size=post_size,
        ticket=TimberTicket(path="Front Left Post", tags=("post", "4x4"))
    )

    # Front-right post (on front boundary side, inset from right corner)
    post_front_right = create_vertical_timber_on_footprint_side(
        footprint,
        side_index=0,
        distance_along_side=base_width - post_inset,
        length=post_front_height,
        location_type=FootprintLocation.INSIDE,
        size=post_size,
        ticket=TimberTicket(path="Front Right Post", tags=("post", "4x4"))
    )

    # Back-right post (on back boundary side, inset from right corner)
    # Side 2 goes from corner 2 (back-right) to corner 3 (back-left)
    post_back_right = create_vertical_timber_on_footprint_side(
        footprint,
        side_index=2,
        distance_along_side=post_inset,
        length=post_back_height,
        location_type=FootprintLocation.INSIDE,
        size=post_size,
        ticket=TimberTicket(path="Back Right Post", tags=("post", "4x4"))
    )

    # Back-left post (on back boundary side, inset from left corner)
    post_back_left = create_vertical_timber_on_footprint_side(
        footprint,
        side_index=2,
        distance_along_side=base_width - post_inset,
        length=post_back_height,
        location_type=FootprintLocation.INSIDE,
        size=post_size,
        ticket=TimberTicket(path="Back Left Post", tags=("post", "4x4"))
    )

    # ============================================================================
    # Create additional back posts for uniform spacing
    # ============================================================================
    
    # Calculate positions for 2 additional back posts
    # We want 4 posts total with uniform spacing between them
    # The outer posts are at post_inset and (base_width - post_inset)
    # Space between outer posts: base_width - 2*post_inset
    # With 4 posts, there are 3 equal gaps
    
    back_post_spacing = (base_width - 2 * post_inset) / 3
    
    # Middle-right post (2nd from right)
    post_back_middle_right_position = post_inset + back_post_spacing
    
    post_back_middle_right = create_vertical_timber_on_footprint_side(
        footprint,
        side_index=2,  # Back side
        distance_along_side=post_back_middle_right_position,
        length=post_back_height,
        location_type=FootprintLocation.INSIDE,
        size=post_size,
        ticket=TimberTicket(path="Back Middle-Right Post", tags=("post", "4x4"))
    )

    # Middle-left post (3rd from right)
    post_back_middle_left_position = post_inset + 2 * back_post_spacing

    post_back_middle_left = create_vertical_timber_on_footprint_side(
        footprint,
        side_index=2,  # Back side
        distance_along_side=post_back_middle_left_position,
        length=post_back_height,
        location_type=FootprintLocation.INSIDE,
        size=post_size,
        ticket=TimberTicket(path="Back Middle-Left Post", tags=("post", "4x4"))
    )

    # ============================================================================
    # Create mortise and tenon joints where corner posts meet mudsills
    # ============================================================================
    # Each corner post's bottom end has a tenon that goes into the mudsill
    # Tenon size: 1x2 inches (2" along X axis, 1" along Y axis)
    # Tenon offset: 1" towards center (for clearance from miter joints)
    # Tenon length: 2 inches
    # Mortise depth: 3 inches (through mortise since mudsill is 4" deep)
    
    tenon_width_relative_to_joint = inches(2)
    tenon_height_relative_to_joint = inches(1)
    tenon_length = inches(3)
    mortise_depth = inches(3.5)
    
    # Front-left post (left side, offset +1" towards center/right)
    tenon_offset_left = Matrix([inches(1), scalar(0)])  # +1" in X
    joint_post_front_left = cut_mortise_and_tenon_joint_on_face_aligned_timbers(
        arrangement=ButtJointTimberArrangement(
            receiving_timber=mudsill_front,
            butt_timber=post_front_left,
            butt_timber_end=TimberEnd.BOTTOM,
            front_face_on_butt_timber=None,
        ),
        tenon_width_relative_to_joint=tenon_width_relative_to_joint,
        tenon_height_relative_to_joint=tenon_height_relative_to_joint,
        tenon_length=tenon_length,
        mortise_depth=mortise_depth,
        tenon_position=tenon_offset_left,
    )
    
    # Front-right post (right side, offset -1" towards center/left)
    tenon_offset_right = Matrix([inches(-1), scalar(0)])  # -1" in X
    joint_post_front_right = cut_mortise_and_tenon_joint_on_face_aligned_timbers(
        arrangement=ButtJointTimberArrangement(
            receiving_timber=mudsill_front,
            butt_timber=post_front_right,
            butt_timber_end=TimberEnd.BOTTOM,
            front_face_on_butt_timber=None,
        ),
        tenon_width_relative_to_joint=tenon_width_relative_to_joint,
        tenon_height_relative_to_joint=tenon_height_relative_to_joint,
        tenon_length=tenon_length,
        mortise_depth=mortise_depth,
        tenon_position=tenon_offset_right,
    )
    
    # Back-right post (right side, offset -1" towards center/left)
    joint_post_back_right = cut_mortise_and_tenon_joint_on_face_aligned_timbers(
        arrangement=ButtJointTimberArrangement(
            receiving_timber=mudsill_back,
            butt_timber=post_back_right,
            butt_timber_end=TimberEnd.BOTTOM,
            front_face_on_butt_timber=None,
        ),
        tenon_width_relative_to_joint=tenon_width_relative_to_joint,
        tenon_height_relative_to_joint=tenon_height_relative_to_joint,
        tenon_length=tenon_length,
        mortise_depth=mortise_depth,
        tenon_position=tenon_offset_left,
    )
    
    # Back-left post (left side, offset +1" towards center/right)
    joint_post_back_left = cut_mortise_and_tenon_joint_on_face_aligned_timbers(
        arrangement=ButtJointTimberArrangement(
            receiving_timber=mudsill_back,
            butt_timber=post_back_left,
            butt_timber_end=TimberEnd.BOTTOM,
            front_face_on_butt_timber=None,
        ),
        tenon_width_relative_to_joint=tenon_width_relative_to_joint,
        tenon_height_relative_to_joint=tenon_height_relative_to_joint,
        tenon_length=tenon_length,
        mortise_depth=mortise_depth,
        tenon_position=tenon_offset_right,
    )
    
    # ============================================================================
    # Create mortise and tenon joints for middle back posts with back mudsill
    # ============================================================================
    # Middle posts get mortise and tenon joints (no offset needed since not at corners)
    # Tenon size: 2" x 1" (2" along X axis - mudsill direction, 1" along Y)
    # Tenon length: 3 inches
    # Mortise depth: 3.5 inches
    # No peg (peg_parameters=None)
    
    middle_post_tenon_width_relative_to_joint = inches(2)
    middle_post_tenon_height_relative_to_joint = inches(1)
    middle_post_tenon_length = inches(3)
    middle_post_mortise_depth = inches(3.5)
    
    # Back middle-right post
    joint_post_back_middle_right = cut_mortise_and_tenon_joint_on_face_aligned_timbers(
        arrangement=ButtJointTimberArrangement(
            receiving_timber=mudsill_back,
            butt_timber=post_back_middle_right,
            butt_timber_end=TimberEnd.BOTTOM,
            front_face_on_butt_timber=None,
        ),
        tenon_width_relative_to_joint=middle_post_tenon_width_relative_to_joint,
        tenon_height_relative_to_joint=middle_post_tenon_height_relative_to_joint,
        tenon_length=middle_post_tenon_length,
        mortise_depth=middle_post_mortise_depth,
    )
    
    # Back middle-left post
    joint_post_back_middle_left = cut_mortise_and_tenon_joint_on_face_aligned_timbers(
        arrangement=ButtJointTimberArrangement(
            receiving_timber=mudsill_back,
            butt_timber=post_back_middle_left,
            butt_timber_end=TimberEnd.BOTTOM,
            front_face_on_butt_timber=None,
        ),
        tenon_width_relative_to_joint=middle_post_tenon_width_relative_to_joint,
        tenon_height_relative_to_joint=middle_post_tenon_height_relative_to_joint,
        tenon_length=middle_post_tenon_length,
        mortise_depth=middle_post_mortise_depth,
    )

    # ============================================================================
    # Create side girts (running from back to front along the short dimension)
    # ============================================================================
    
    side_girt_size = med_timber_size

    # Side girt stickout: 5 inches on back side, 0 on front side
    side_girt_stickout_back = inches(5)  # 5 inches
    side_girt_stickout = Stickout(side_girt_stickout_back, scalar(0))  # Asymmetric: 5" on back, 0 on front
    
    
    # Left side girt (connects back-left post to front-left post)
    # Top of girt aligns with top of back post
    side_girt_left = attach_face_aligned_timber(
        original_timber=post_back_left,        # Back post
        original_timber_long_face_that_attached_timber_points_to=post_back_left.get_closest_oriented_long_face_from_global_direction(post_front_left.get_bottom_position_global() - post_back_left.get_bottom_position_global()),
        attached_timber_length_or_target=post_front_left,      # Front post (target)
        attached_timber_stickout=side_girt_stickout,   # 5" stickout on back, none on front
        original_timber_end_to_measure_from_for_length_position=TimberEnd.BOTTOM,
        length_position_measurement=post_back_height,   # At top of back post
        size=side_girt_size,
        ticket=TimberTicket(path="Left Side Girt", tags=("beam", "girt", "4x4"))
    )

    # Right side girt (connects back-right post to front-right post)
    side_girt_right = attach_face_aligned_timber(
        original_timber=post_back_right,       # Back post
        original_timber_long_face_that_attached_timber_points_to=post_back_right.get_closest_oriented_long_face_from_global_direction(post_front_right.get_bottom_position_global() - post_back_right.get_bottom_position_global()),
        attached_timber_length_or_target=post_front_right,     # Front post (target)
        attached_timber_stickout=side_girt_stickout,   # 5" stickout on back, none on front
        original_timber_end_to_measure_from_for_length_position=TimberEnd.BOTTOM,
        length_position_measurement=post_back_height,   # At top of back post
        size=side_girt_size,
        ticket=TimberTicket(path="Right Side Girt", tags=("beam", "girt", "4x4"))
    )

    # ============================================================================
    # Create mortise and tenon joints where side girts meet back corner posts
    # ============================================================================
    # Back corner posts have tenons on top that go into mortises in the side girts
    # Tenon size: 1.5" x 3" (3" dimension goes from back to front along girt length)
    # Tenon length: 4.5 inches (through mortise)
    # Mortise depth: 4.5 inches
    # No peg
    
    side_girt_back_tenon_width_relative_to_joint = inches(3)
    side_girt_back_tenon_height_relative_to_joint = inches(scalar(3, 2))
    side_girt_back_tenon_length = inches(scalar(9, 2))  # 4.5 inches
    side_girt_back_mortise_depth = inches(scalar(9, 2))  # 4.5 inches (through mortise)
    
    # Back left post TOP end meets left side girt BOTTOM end
    joint_side_girt_left_back = cut_mortise_and_tenon_joint_on_face_aligned_timbers(
        arrangement=ButtJointTimberArrangement(
            receiving_timber=side_girt_left,
            butt_timber=post_back_left,
            butt_timber_end=TimberEnd.TOP,
            front_face_on_butt_timber=None,
        ),
        tenon_width_relative_to_joint=side_girt_back_tenon_width_relative_to_joint,
        tenon_height_relative_to_joint=side_girt_back_tenon_height_relative_to_joint,
        tenon_length=side_girt_back_tenon_length,
        mortise_depth=side_girt_back_mortise_depth,
    )
    
    # Back right post TOP end meets right side girt BOTTOM end
    joint_side_girt_right_back = cut_mortise_and_tenon_joint_on_face_aligned_timbers(
        arrangement=ButtJointTimberArrangement(
            receiving_timber=side_girt_right,
            butt_timber=post_back_right,
            butt_timber_end=TimberEnd.TOP,
            front_face_on_butt_timber=None,
        ),
        tenon_width_relative_to_joint=side_girt_back_tenon_width_relative_to_joint,
        tenon_height_relative_to_joint=side_girt_back_tenon_height_relative_to_joint,
        tenon_length=side_girt_back_tenon_length,
        mortise_depth=side_girt_back_mortise_depth,
    )

    # ============================================================================
    # Create mortise and tenon joints where side girts meet front posts
    # ============================================================================
    # Side girts have tenons on the front end (TOP end) that go into the front posts
    # Tenon size: 1" x 2" (1" horizontal, 2" vertical)
    # Tenon length: 3 inches
    # Mortise depth: 3 inches
    # Peg: 5/8" square peg, 1 inch from shoulder, centered
    
    side_girt_tenon_width_relative_to_joint = inches(2)
    side_girt_tenon_height_relative_to_joint = inches(1)
    side_girt_tenon_length = inches(3)
    side_girt_mortise_depth = inches(3.5)
    
    # Peg parameters: 5/8" square peg, 1" from shoulder, on centerline
    side_girt_peg_params_left = SimplePegParameters(
        shape=PegShape.SQUARE,
        peg_positions=[(inches(1), scalar(0))],  # 1" from shoulder, centered
        size=inches(scalar(5, 8)),  # 5/8" square
        depth=inches(scalar(7, 2)),
        tenon_hole_offset=inches(scalar(1, 16))
    )
    # Right side uses the same peg params (peg face comes from arrangement)
    side_girt_peg_params_right = side_girt_peg_params_left
    
    # Left side girt TOP end meets front left post
    joint_side_girt_left = cut_mortise_and_tenon_joint_on_face_aligned_timbers(
        arrangement=ButtJointTimberArrangement(
            receiving_timber=post_front_left,
            butt_timber=side_girt_left,
            butt_timber_end=TimberEnd.TOP,
            front_face_on_butt_timber=TimberLongFace.FRONT,
        ),
        tenon_width_relative_to_joint=side_girt_tenon_width_relative_to_joint,
        tenon_height_relative_to_joint=side_girt_tenon_height_relative_to_joint,
        tenon_length=side_girt_tenon_length,
        mortise_depth=side_girt_mortise_depth,
        peg_parameters=side_girt_peg_params_left,
    )
    
    # Right side girt TOP end meets front right post
    joint_side_girt_right = cut_mortise_and_tenon_joint_on_face_aligned_timbers(
        arrangement=ButtJointTimberArrangement(
            receiving_timber=post_front_right,
            butt_timber=side_girt_right,
            butt_timber_end=TimberEnd.TOP,
            front_face_on_butt_timber=TimberLongFace.BACK,
        ),
        tenon_width_relative_to_joint=side_girt_tenon_width_relative_to_joint,
        tenon_height_relative_to_joint=side_girt_tenon_height_relative_to_joint,
        tenon_length=side_girt_tenon_length,
        mortise_depth=side_girt_mortise_depth,
        peg_parameters=side_girt_peg_params_right,
    )
    
    # Collect joint accessories (pegs) for rendering
    # Accessories are already in global space, so just collect them
    side_girt_accessories = []
    if joint_side_girt_left.jointAccessories:
        side_girt_accessories.extend(joint_side_girt_left.jointAccessories.values())
    if joint_side_girt_right.jointAccessories:
        side_girt_accessories.extend(joint_side_girt_right.jointAccessories.values())

    # ============================================================================
    # Create front girt (running left to right along the long dimension)
    # ============================================================================
    
    front_girt_size = med_timber_size
    
    # Front girt is positioned 2 inches below the side girts
    # Side girts attach to front posts at post_back_height
    front_girt_drop = inches(2)
    front_girt_height_on_posts = post_back_height - front_girt_drop
    
    # Front girt stickout: symmetric on both ends (left and right)
    front_girt_stickout = Stickout.symmetric(inches(scalar(3, 2)))  # 1.5 inches
    
    # Front girt connects left front post to right front post
    front_girt = attach_face_aligned_timber(
        original_timber=post_front_left,       # Left front post
        original_timber_long_face_that_attached_timber_points_to=post_front_left.get_closest_oriented_long_face_from_global_direction(post_front_right.get_bottom_position_global() - post_front_left.get_bottom_position_global()),
        attached_timber_length_or_target=post_front_right,     # Right front post (target)
        attached_timber_stickout=front_girt_stickout,  # 1.5" stickout on both sides
        original_timber_end_to_measure_from_for_length_position=TimberEnd.BOTTOM,
        length_position_measurement=front_girt_height_on_posts,   # 2" below side girts
        size=front_girt_size,
        ticket=TimberTicket(path="Front Girt", tags=("beam", "girt", "4x4"))
    )
    
    # ============================================================================
    # Split the front girt into three pieces and rejoin with gooseneck joints
    # ============================================================================    
    # Middle section is 3 inches wide, centered
    middle_section_width = inches(3)
    
    # Calculate split positions
    # First split: left section ends where middle section begins
    first_split_distance = (front_girt.length - middle_section_width) / scalar(2)
    # Second split: middle section ends (measured from front girt start)
    second_split_distance = first_split_distance + middle_section_width
    
    # Split into three pieces
    front_girt_left_and_middle, front_girt_right = split_timber(
        front_girt,
        second_split_distance,
        ticket1="Front Girt Left+Middle (temp)",
        ticket2=TimberTicket(path="Front Girt Right", tags=("beam", "girt", "4x4"))
    )

    front_girt_left, front_girt_middle = split_timber(
        front_girt_left_and_middle,
        first_split_distance,
        ticket1=TimberTicket(path="Front Girt Left", tags=("beam", "girt", "4x4")),
        ticket2=TimberTicket(path="Front Girt Middle", tags=("beam", "girt", "4x4"))
    )
    
    # Create gooseneck joints
    # Middle section (gooseneck timber) connects to left section (receiving timber)
    # and to right section (receiving timber)
    
    # Gooseneck parameters
    gooseneck_length = inches(3)
    gooseneck_narrow_width = inches(1)  # 1 inch
    gooseneck_wide_width = inches(scalar(3, 2))  # 1.25 inches
    gooseneck_head_length = inches(1.5)  # 1 inch
    gooseneck_depth = inches(scalar(3, 2))  # 1.5 inches (reasonable default)
    lap_length = inches(scalar(1, 2))  # 1.5 inches (reasonable default)
    
    # Left gooseneck joint: middle section BOTTOM end meets left section TOP end
    front_girt_gooseneck_joint_left = cut_lapped_gooseneck_joint_on_aligned_timbers(
        arrangement=SpliceJointTimberArrangement(
            timber1=front_girt_middle,
            timber2=front_girt_left,
            timber1_end=TimberEnd.BOTTOM,
            timber2_end=TimberEnd.TOP,
            front_face_on_timber1=TimberLongFace.FRONT,
        ),
        gooseneck_length=gooseneck_length,
        gooseneck_small_width=gooseneck_narrow_width,
        gooseneck_large_width=gooseneck_wide_width,
        gooseneck_head_length=gooseneck_head_length,
        lap_length=lap_length,
        gooseneck_lateral_offset=scalar(0),
        gooseneck_depth=gooseneck_depth
    )
    
    # Right gooseneck joint: middle section TOP end meets right section BOTTOM end
    front_girt_gooseneck_joint_right = cut_lapped_gooseneck_joint_on_aligned_timbers(
        arrangement=SpliceJointTimberArrangement(
            timber1=front_girt_middle,
            timber2=front_girt_right,
            timber1_end=TimberEnd.TOP,
            timber2_end=TimberEnd.BOTTOM,
            front_face_on_timber1=TimberLongFace.FRONT,
        ),
        gooseneck_length=gooseneck_length,
        gooseneck_small_width=gooseneck_narrow_width,
        gooseneck_large_width=gooseneck_wide_width,
        gooseneck_head_length=gooseneck_head_length,
        lap_length=lap_length,
        gooseneck_lateral_offset=scalar(0),
        gooseneck_depth=gooseneck_depth
    )
    
    # ============================================================================
    # Create mortise and tenon joints where front girt pieces meet posts
    # ============================================================================
    # Tenon size: 1" x 2" (1" horizontal, 2" vertical)
    # Tenon length: 3 inches
    # Mortise depth: 3 inches
    # Peg: 5/8" square peg, 1 inch from shoulder, centered
    
    front_girt_tenon_width_relative_to_joint = inches(2)
    front_girt_tenon_height_relative_to_joint = inches(1)
    front_girt_tenon_length = inches(3)
    front_girt_mortise_depth = inches(3.5)
    
    # Peg parameters: 5/8" square peg, 1" from shoulder, on centerline
    front_girt_peg_params = SimplePegParameters(
        shape=PegShape.SQUARE,
        peg_positions=[(inches(1), scalar(0))],  # 1" from shoulder, centered
        size=inches(scalar(5, 8)),  # 5/8" square
        depth=inches(scalar(7, 2)),
        tenon_hole_offset=inches(scalar(1, 16))
    )
    
    # Left end: Front girt left piece BOTTOM meets left front post
    joint_front_girt_left = cut_mortise_and_tenon_joint_on_face_aligned_timbers(
        arrangement=ButtJointTimberArrangement(
            receiving_timber=post_front_left,
            butt_timber=front_girt_left,
            butt_timber_end=TimberEnd.BOTTOM,
            front_face_on_butt_timber=TimberLongFace.FRONT,
        ),
        tenon_width_relative_to_joint=front_girt_tenon_width_relative_to_joint,
        tenon_height_relative_to_joint=front_girt_tenon_height_relative_to_joint,
        tenon_length=front_girt_tenon_length,
        mortise_depth=front_girt_mortise_depth,
        peg_parameters=front_girt_peg_params,
    )
    
    # Right end: Front girt right piece TOP meets right front post
    joint_front_girt_right = cut_mortise_and_tenon_joint_on_face_aligned_timbers(
        arrangement=ButtJointTimberArrangement(
            receiving_timber=post_front_right,
            butt_timber=front_girt_right,
            butt_timber_end=TimberEnd.TOP,
            front_face_on_butt_timber=TimberLongFace.FRONT,
        ),
        tenon_width_relative_to_joint=front_girt_tenon_width_relative_to_joint,
        tenon_height_relative_to_joint=front_girt_tenon_height_relative_to_joint,
        tenon_length=front_girt_tenon_length,
        mortise_depth=front_girt_mortise_depth,
        peg_parameters=front_girt_peg_params,
    )
    
    # Collect cuts for each piece:
    # - Left piece: tenon cuts (BOTTOM end) + gooseneck joint cuts (TOP end)
    # - Middle piece: gooseneck joint cuts (BOTTOM end) + gooseneck joint cuts (TOP end)
    # - Right piece: tenon cuts (TOP end) + gooseneck joint cuts (BOTTOM end)
    
    # The left piece gets cuts from mortise & tenon joint and left gooseneck joint
    front_girt_left_cuts = []
    front_girt_left_cuts.append(joint_front_girt_left.cuttings[front_girt_left.ticket.path])  # Tenon cuts
    front_girt_left_cuts.append(front_girt_gooseneck_joint_left.cuttings[front_girt_left.ticket.path])  # Gooseneck cuts
    
    # The middle piece gets cuts from both gooseneck joints
    front_girt_middle_cuts = []
    # Middle piece is referenced in both joints, need to check which one has it
    if front_girt_middle.ticket.path in front_girt_gooseneck_joint_left.cuttings:
        front_girt_middle_cuts.append(front_girt_gooseneck_joint_left.cuttings[front_girt_middle.ticket.path])
    if front_girt_middle.ticket.path in front_girt_gooseneck_joint_right.cuttings:
        front_girt_middle_cuts.append(front_girt_gooseneck_joint_right.cuttings[front_girt_middle.ticket.path])
    
    # The right piece gets cuts from mortise & tenon joint and right gooseneck joint
    front_girt_right_cuts = []
    front_girt_right_cuts.append(joint_front_girt_right.cuttings[front_girt_right.ticket.path])  # Tenon cuts
    front_girt_right_cuts.append(front_girt_gooseneck_joint_right.cuttings[front_girt_right.ticket.path])  # Gooseneck cuts
    
    # Create CutTimbers for the split pieces with all their cuts
    pct_front_girt_left = CutTimber(front_girt_left, cuts=front_girt_left_cuts)
    pct_front_girt_middle = CutTimber(front_girt_middle, cuts=front_girt_middle_cuts)
    pct_front_girt_right = CutTimber(front_girt_right, cuts=front_girt_right_cuts)
    
    # Collect joint accessories (pegs) for rendering
    # Accessories are already in global space, so just collect them
    front_girt_accessories = []
    if joint_front_girt_left.jointAccessories:
        front_girt_accessories.extend(joint_front_girt_left.jointAccessories.values())
    if joint_front_girt_right.jointAccessories:
        front_girt_accessories.extend(joint_front_girt_right.jointAccessories.values())

    # ============================================================================
    # Create top plates (running left to right on top of posts)
    # ============================================================================
    
    # Top plate size: 6" x 4" (same as mudsills, 6" vertical)
    top_plate_size = big_timber_size
    
    # Top plate stickout: 1 foot on each side (symmetric)
    top_plate_stickout = Stickout.symmetric(feet(1))
    
    # Front top plate (connects left front post to right front post)
    # Sits on top of the front posts
    top_plate_front = attach_face_aligned_timber(
        original_timber=post_front_left,       # Left front post
        original_timber_long_face_that_attached_timber_points_to=post_front_left.get_closest_oriented_long_face_from_global_direction(post_front_right.get_bottom_position_global() - post_front_left.get_bottom_position_global()),
        attached_timber_length_or_target=post_front_right,     # Right front post (target)
        attached_timber_stickout=top_plate_stickout,   # 1 foot stickout on both sides
        original_timber_end_to_measure_from_for_length_position=TimberEnd.BOTTOM,
        length_position_measurement=post_front_height,   # At top of front post
        size=top_plate_size,
        ticket=TimberTicket(path="Front Top Plate", tags=("beam", "4x6"))
    )

    top_plate_back = attach_face_aligned_timber(
        original_timber=post_back_left,        # Left back post
        original_timber_long_face_that_attached_timber_points_to=post_back_left.get_closest_oriented_long_face_from_global_direction(post_back_right.get_bottom_position_global() - post_back_left.get_bottom_position_global()),
        attached_timber_length_or_target=post_back_right,      # Right back post (target)
        attached_timber_stickout=top_plate_stickout,   # 1 foot stickout on both sides
        original_timber_end_to_measure_from_for_length_position=TimberEnd.BOTTOM,
        length_position_measurement=post_back_height+inches(3),    # At top of back post + 3 inches to raise the back beam 2 inches above bottom of side girts
        size=top_plate_size,
        ticket=TimberTicket(path="Back Top Plate", tags=("beam", "4x6"))
    )

    # ============================================================================
    # Create mortise and tenon joints for middle back posts with back top plate
    # ============================================================================
    # Middle posts have tenons on top that go into the back top plate (back beam)
    # Tenon size: 2" x 1" (2" along X axis - top plate direction, 1" along Y)
    # Tenon length: 3 inches
    # Mortise depth: 3.5 inches
    # No peg
    
    # Back middle-right post TOP end meets back top plate
    joint_back_middle_right_to_top_plate = cut_mortise_and_tenon_joint_on_face_aligned_timbers(
        arrangement=ButtJointTimberArrangement(
            receiving_timber=top_plate_back,
            butt_timber=post_back_middle_right,
            butt_timber_end=TimberEnd.TOP,
            front_face_on_butt_timber=None,
        ),
        tenon_width_relative_to_joint=middle_post_tenon_width_relative_to_joint,
        tenon_height_relative_to_joint=middle_post_tenon_height_relative_to_joint,
        tenon_length=middle_post_tenon_length,
        mortise_depth=middle_post_mortise_depth,
    )
    
    # Back middle-left post TOP end meets back top plate
    joint_back_middle_left_to_top_plate = cut_mortise_and_tenon_joint_on_face_aligned_timbers(
        arrangement=ButtJointTimberArrangement(
            receiving_timber=top_plate_back,
            butt_timber=post_back_middle_left,
            butt_timber_end=TimberEnd.TOP,
            front_face_on_butt_timber=None,
        ),
        tenon_width_relative_to_joint=middle_post_tenon_width_relative_to_joint,
        tenon_height_relative_to_joint=middle_post_tenon_height_relative_to_joint,
        tenon_length=middle_post_tenon_length,
        mortise_depth=middle_post_mortise_depth,
    )

    # ============================================================================
    # Create mortise and tenon joints for front posts with front top plate
    # ============================================================================
    # Front posts have tenons on top that go into the front top plate
    # Use same parameters as middle posts: 2" x 1" tenon, 3" length, 3.5" depth
    
    # Front left post TOP end meets front top plate
    joint_front_left_post_to_top_plate = cut_mortise_and_tenon_joint_on_face_aligned_timbers(
        arrangement=ButtJointTimberArrangement(
            receiving_timber=top_plate_front,
            butt_timber=post_front_left,
            butt_timber_end=TimberEnd.TOP,
            front_face_on_butt_timber=None,
        ),
        tenon_width_relative_to_joint=middle_post_tenon_width_relative_to_joint,
        tenon_height_relative_to_joint=middle_post_tenon_height_relative_to_joint,
        tenon_length=middle_post_tenon_length,
        mortise_depth=middle_post_mortise_depth,
    )
    
    # Front right post TOP end meets front top plate
    joint_front_right_post_to_top_plate = cut_mortise_and_tenon_joint_on_face_aligned_timbers(
        arrangement=ButtJointTimberArrangement(
            receiving_timber=top_plate_front,
            butt_timber=post_front_right,
            butt_timber_end=TimberEnd.TOP,
            front_face_on_butt_timber=None,
        ),
        tenon_width_relative_to_joint=middle_post_tenon_width_relative_to_joint,
        tenon_height_relative_to_joint=middle_post_tenon_height_relative_to_joint,
        tenon_length=middle_post_tenon_length,
        mortise_depth=middle_post_mortise_depth,
    )

    # ============================================================================
    # Create housing joints between side girts and back top plate (back beam)
    # ============================================================================
    # The side girts are the housing timber (receiving the housed timber)
    # The back top plate is the housed timber (fitting into the pockets)
    
    joint_back_beam_left_housing = cut_plain_cross_lap_house_joint(
        CrossJointTimberArrangement(timber1=side_girt_left, timber2=top_plate_back)
    )

    joint_back_beam_right_housing = cut_plain_cross_lap_house_joint(
        CrossJointTimberArrangement(timber1=side_girt_right, timber2=top_plate_back)
    )

    # ============================================================================
    # Create mortise and tenon joints between back corner posts and back top plate
    # ============================================================================
    # Back corner posts have tenons at their TOP end that go into the back beam (back top plate)
    # Tenon size: 1" × 1.5" (1.5" side to side, 1" front to back)
    # Tenon length: 2.5 inches
    # Mortise depth: 2.5 inches
    # No peg
    
    corner_post_to_beam_tenon_width_relative_to_joint = inches(scalar(3, 2))
    corner_post_to_beam_tenon_height_relative_to_joint = inches(1)
    corner_post_to_beam_tenon_length = inches(scalar(5, 2))  # 2.5 inches
    corner_post_to_beam_mortise_depth = inches(scalar(5, 2))  # 2.5 inches
    
    # Back left corner post TOP end meets back top plate
    joint_back_left_post_to_beam = cut_mortise_and_tenon_joint_on_face_aligned_timbers(
        arrangement=ButtJointTimberArrangement(
            receiving_timber=top_plate_back,
            butt_timber=post_back_left,
            butt_timber_end=TimberEnd.TOP,
            front_face_on_butt_timber=None,
        ),
        tenon_width_relative_to_joint=corner_post_to_beam_tenon_width_relative_to_joint,
        tenon_height_relative_to_joint=corner_post_to_beam_tenon_height_relative_to_joint,
        tenon_length=corner_post_to_beam_tenon_length,
        mortise_depth=corner_post_to_beam_mortise_depth,
    )
    
    # Back right corner post TOP end meets back top plate
    joint_back_right_post_to_beam = cut_mortise_and_tenon_joint_on_face_aligned_timbers(
        arrangement=ButtJointTimberArrangement(
            receiving_timber=top_plate_back,
            butt_timber=post_back_right,
            butt_timber_end=TimberEnd.TOP,
            front_face_on_butt_timber=None,
        ),
        tenon_width_relative_to_joint=corner_post_to_beam_tenon_width_relative_to_joint,
        tenon_height_relative_to_joint=corner_post_to_beam_tenon_height_relative_to_joint,
        tenon_length=corner_post_to_beam_tenon_length,
        mortise_depth=corner_post_to_beam_mortise_depth,
    )

    # ============================================================================
    # Create joists (running from front to back, between mudsills)
    # ============================================================================
    
    # Joist size: 4" x 4"
    joist_size = med_timber_size
    joist_width = med_timber_size[0]
    
    # Calculate spacing: 3 joists with 4 equal gaps (left side, 2 between joists, right side)
    num_joists = 3
    num_gaps = 4
    gap_spacing = (base_width - num_joists * joist_width) / scalar(num_gaps)
    
    # Joist positions along X axis (from left edge, which is where mudsills start)
    joist_positions_along_mudsill = [
        gap_spacing + joist_width / scalar(2),                      # Joist 1
        scalar(2) * gap_spacing + scalar(3, 2) * joist_width,     # Joist 2
        scalar(3) * gap_spacing + scalar(5, 2) * joist_width      # Joist 3
    ]
    
    # No stickout on joists (flush with mudsills)
    joist_stickout = Stickout.nostickout()
    
    # Calculate vertical offset to make joists flush with top of mudsills
    # Top of mudsill = mudsill_centerline + mudsill_height/2
    # Top of joist = joist_centerline + joist_height/2
    # To align tops: joist_offset = (mudsill_height - joist_height) / 2
    mudsill_height = big_timber_size[0]  # 6" vertical
    joist_height = med_timber_size[0]    # 4" vertical
    joist_vertical_offset = (mudsill_height - joist_height) / scalar(2)  # = 1"
    
    # Create the 3 joists
    joists = []
    
    for i, location_along_mudsill in enumerate(joist_positions_along_mudsill, start=1):
        # Joists connect from front mudsill to back mudsill
        # Mudsills start at X=0 and run along X axis, so the location is just the X position
        
        joist = join_timbers(
            timber1=mudsill_front,             # Front mudsill (timber1)
            timber2=mudsill_back,              # Back mudsill (timber2)
            location_on_timber1=location_along_mudsill,    # Distance along front mudsill
            stickout=joist_stickout,           # No stickout
            location_on_timber2=mudsill_back.length - location_along_mudsill,    # Reversed distance along back mudsill (measured from opposite end)
            lateral_offset=joist_vertical_offset,     # Offset upward to align tops
            size=joist_size,
            orientation_width_vector=create_v3(scalar(0), scalar(0), scalar(1)),  # Face up
            ticket=TimberTicket(path=f"Joist {i}", tags=("joist", "4x4"))
        )
        joists.append(joist)


    # ============================================================================
    # Create dovetail butt joints for joists with mudsills
    # ============================================================================
    
    # Dovetail parameters
    dovetail_shoulder_inset = inches(scalar(1, 2))  # 1/2 inch shoulder inset
    dovetail_small_width = inches(scalar(3, 2))     # 1.5 inch small width
    dovetail_angle = atan(scalar(1, 8))             # 1:8 flare (1.5" to 2" over 2" length)
    dovetail_length = inches(2)                        # 2 inch long
    dovetail_depth = inches(2)                         # 2 inch deep
    
    joist_dovetail_joints = []
    
    for i, joist in enumerate(joists, start=1):
        # Create dovetail joint with front mudsill
        # Joist runs from front (BOTTOM) to back (TOP)
        # The dovetail should be visible on the RIGHT face of the joist (facing right/positive X)
        joint_front = cut_dropin_dovetail_butt_joint_on_face_aligned_timbers(
            arrangement=ButtJointTimberArrangement(
                butt_timber=joist,
                receiving_timber=mudsill_front,
                butt_timber_end=TimberEnd.BOTTOM,
                front_face_on_butt_timber=TimberLongFace.RIGHT,
            ),
            receiving_timber_shoulder_inset=dovetail_shoulder_inset,
            dovetail_length=dovetail_length,
            dovetail_small_width=dovetail_small_width,
            dovetail_angle=dovetail_angle,
            dovetail_lateral_offset=scalar(0),
            dovetail_depth=dovetail_depth
        )
        
        # Create dovetail joint with back mudsill
        joint_back = cut_dropin_dovetail_butt_joint_on_face_aligned_timbers(
            arrangement=ButtJointTimberArrangement(
                butt_timber=joist,
                receiving_timber=mudsill_back,
                butt_timber_end=TimberEnd.TOP,
                front_face_on_butt_timber=TimberLongFace.RIGHT,
            ),
            receiving_timber_shoulder_inset=dovetail_shoulder_inset,
            dovetail_length=dovetail_length,
            dovetail_small_width=dovetail_small_width,
            dovetail_angle=dovetail_angle,
            dovetail_lateral_offset=scalar(0),
            dovetail_depth=dovetail_depth
        )
        
        joist_dovetail_joints.append((joint_front, joint_back))

    # ============================================================================
    # Create rafters (running from back top plate to front top plate)
    # ============================================================================
    
    # Rafter size: 4" x 4"
    rafter_size = med_timber_size
    rafter_width = med_timber_size[0]  # Width of rafter (for spacing calculation)
    
    # Calculate positions for 5 rafters with outer faces flush with ends of top plates
    # The centerline of the first rafter is at rafter_width/2
    # The centerline of the last rafter is at (base_width - rafter_width/2)
    # Distance between outer rafter centerlines: base_width - rafter_width
    # With 5 rafters, there are 4 gaps between centerlines
    
    num_rafters = 5
    rafter_centerline_spacing = (top_plate_front.length - rafter_width) / scalar(num_rafters-1)
    
    # Rafter positions along the top plates (X axis)
    rafter_positions_along_top_plate = []
    for i in range(num_rafters):
        position = rafter_width / scalar(2) + i * rafter_centerline_spacing
        rafter_positions_along_top_plate.append(position)
    
    # Rafters have 12" stickout and are offset upwards by 3 inches from top plate centerlines
    rafter_stickout = Stickout.symmetric(inches(12))
    rafter_vertical_offset = inches(-3)
    
    # Create the 5 rafters
    rafters = []
    
    for i, location_along_top_plate in enumerate(rafter_positions_along_top_plate, start=1):
        # Rafters connect from back top plate to front top plate
        # Top plates run along X axis, so the location is the X position
        
        rafter = join_timbers(
            timber1=top_plate_back,        # Back top plate (timber1)
            timber2=top_plate_front,       # Front top plate (timber2)
            location_on_timber1=location_along_top_plate,  # Position along back top plate (reversed)
            stickout=rafter_stickout,      # 12" stickout
            location_on_timber2=location_along_top_plate,  # Same position on front top plate
            lateral_offset=rafter_vertical_offset,
            size=rafter_size,
            orientation_width_vector=create_v3(scalar(0), scalar(0), scalar(1)),  # Face up
            ticket=TimberTicket(path=f"Rafter {i}", tags=("rafter", "4x4"))
        )
        rafters.append(rafter)

    # ============================================================================
    # Create house joints for rafter pockets in top plates
    # ============================================================================
    
    # Create house joints for each rafter with both the front and back top plates
    # The top plates are the "housing timber" (receiving the pockets)
    # The rafters are the "housed timber" (fitting into the pockets)
    rafter_house_joints = []
    
    for i, rafter in enumerate(rafters, start=1):
        joint_back = cut_plain_cross_lap_house_joint(
            CrossJointTimberArrangement(timber1=top_plate_back, timber2=rafter)
        )

        joint_front = cut_plain_cross_lap_house_joint(
            CrossJointTimberArrangement(timber1=top_plate_front, timber2=rafter)
        )
        
        rafter_house_joints.append((joint_back, joint_front))

    # ============================================================================
    # Fill the two sides and the three back bays with 1x6 boards set in grooves
    # ============================================================================
    # Boards run horizontally and sit in a groove cut into the frame around each opening.
    # Every panel sits centred in its posts, so the boards are set back from the posts'
    # outer faces by the same amount on the sides as on the back.

    mudsill_top = mudsill_size[0]
    post_half = post_size[0] / scalar(2)
    side_board_plane_x = post_inset
    side_opening_y = (post_size[1], base_length - post_size[1])
    side_opening_top = post_back_height - side_girt_size[0] / scalar(2)
    back_board_plane_y = base_length - post_size[1] / scalar(2)
    back_opening_top = post_back_height + inches(3) - top_plate_size[0] / scalar(2)

    left_side_boards = _boards_in_grooved_frame(
        frame_timbers=[side_girt_left, mudsill_left, post_front_left, post_back_left],
        start=create_v3(center[0] + side_board_plane_x, center[1] + side_opening_y[0], center[2] + mudsill_top),
        width_direction=create_v3(scalar(0), scalar(1), scalar(0)),
        width=side_opening_y[1] - side_opening_y[0],
        height=side_opening_top - mudsill_top,
        name="Left Side Board",
        bottom_groove_depth=scalar(0),
    )
    right_side_boards = _boards_in_grooved_frame(
        frame_timbers=[side_girt_right, mudsill_right, post_front_right, post_back_right],
        start=create_v3(center[0] + base_width - side_board_plane_x, center[1] + side_opening_y[0], center[2] + mudsill_top),
        width_direction=create_v3(scalar(0), scalar(1), scalar(0)),
        width=side_opening_y[1] - side_opening_y[0],
        height=side_opening_top - mudsill_top,
        name="Right Side Board",
        bottom_groove_depth=scalar(0),
    )

    # Back bays, left to right along X: between each pair of neighbouring back posts.
    back_posts_along_x = [post_back_left, post_back_middle_left, post_back_middle_right, post_back_right]
    back_post_centers_x = [post_inset, post_inset + back_post_spacing, post_inset + 2 * back_post_spacing, base_width - post_inset]
    back_bay_boards = []
    for bay, (left_post, right_post) in enumerate(zip(back_posts_along_x, back_posts_along_x[1:])):
        bay_start_x = back_post_centers_x[bay] + post_half
        bay_end_x = back_post_centers_x[bay + 1] - post_half
        back_bay_boards.append(_boards_in_grooved_frame(
            frame_timbers=[top_plate_back, mudsill_back, left_post, right_post],
            start=create_v3(center[0] + bay_start_x, center[1] + back_board_plane_y, center[2] + mudsill_top),
            width_direction=create_v3(scalar(1), scalar(0), scalar(0)),
            width=bay_end_x - bay_start_x,
            height=back_opening_top - mudsill_top,
            name=f"Back Bay {bay + 1} Board",
        ))

    # ============================================================================
    # Floor each bay between the joists with 2x6 boards dropped into a rebate
    # ============================================================================
    # The boards span from one joist (or side mudsill) to the next, held by a rebate in each, their
    # tops flush with the mudsills' tops. They run up to the front and back mudsills without entering
    # them. The side wall boards stand on them.
    mudsill_depth = mudsill_size[1]
    floor_supports = [mudsill_left, *joists, mudsill_right]
    floor_support_edges_x = [
        (scalar(0), mudsill_depth),
        *((x - joist_width / scalar(2), x + joist_width / scalar(2)) for x in joist_positions_along_mudsill),
        (base_width - mudsill_depth, base_width),
    ]
    floor_bay_boards = []
    for bay, (left_support, right_support) in enumerate(zip(floor_supports, floor_supports[1:])):
        bay_start_x = floor_support_edges_x[bay][1]
        bay_end_x = floor_support_edges_x[bay + 1][0]
        floor_bay_boards.append(_floor_boards_in_rebate(
            frame_timbers=[left_support, right_support],
            corner=create_v3(center[0] + bay_start_x, center[1] + mudsill_depth, center[2] + mudsill_top),
            width=bay_end_x - bay_start_x,
            depth=base_length - 2 * mudsill_depth,
            name=f"Floor Bay {bay + 1} Board",
        ))

    # ============================================================================
    # Create Frame from joints using the new from_joints constructor
    # ============================================================================
    # The from_joints method automatically:
    # - Extracts all cut timbers from the joints
    # - Merges cuts for timbers that appear in multiple joints
    # - Collects all accessories (pegs, wedges, etc.)
    
    # Collect all joints
    all_joints = [
        # Mudsill corner miter joints
        joint_corner_0,
        joint_corner_1,
        joint_corner_2,
        joint_corner_3,
        # Post to mudsill mortise & tenon joints
        joint_post_front_left,
        joint_post_front_right,
        joint_post_back_right,
        joint_post_back_left,
        joint_post_back_middle_right,
        joint_post_back_middle_left,
        # Side girt joints
        joint_side_girt_left_back,
        joint_side_girt_right_back,
        joint_side_girt_left,
        joint_side_girt_right,
        # Front girt joints
        front_girt_gooseneck_joint_left,
        front_girt_gooseneck_joint_right,
        joint_front_girt_left,
        joint_front_girt_right,
        # Back top plate joints
        joint_back_middle_right_to_top_plate,
        joint_back_middle_left_to_top_plate,
        joint_back_beam_left_housing,
        joint_back_beam_right_housing,
        joint_back_left_post_to_beam,
        joint_back_right_post_to_beam,
        # Front top plate joints
        joint_front_left_post_to_top_plate,
        joint_front_right_post_to_top_plate,
    ]
    
    # Flatten rafter house joints (they're stored as tuples of (back_joint, front_joint))
    for joint_back, joint_front in rafter_house_joints:
        all_joints.append(joint_back)
        all_joints.append(joint_front)
    
    # Add joist dovetail joints (stored as tuples of (front_joint, back_joint))
    for joint_front, joint_back in joist_dovetail_joints:
        all_joints.append(joint_front)
        all_joints.append(joint_back)
    
    all_joints.extend([left_side_boards, right_side_boards, *back_bay_boards, *floor_bay_boards])

    # Joists now have dovetail joints, so no unjointed timbers
    unjointed_timbers = []
    
    frame = Frame.from_joints(all_joints, additional_unjointed_timbers=unjointed_timbers, name="Oscar's Shed")
    return with_disassembly(replace(frame, drawings=shed_drawings(frame)))


def with_disassembly(frame: Frame) -> Frame:
    """Return the shed taken apart: the roof, the walls lifted off whole, the posts off the wall
    boards, then the floor and the mudsills."""
    named = frame.timbers_matching
    return frame.with_assembly_beta([
        # The roof goes high enough to leave room for the walls and side girts under it.
        AssemblyStage("rafters", members=named("Rafter *"), min_travel=feet(4)),
        AssemblyStage("top plates", members=named("* Top Plate"), min_travel=feet(3)),
        AssemblyStage("posts and wall boards", min_travel=feet(scalar(3, 2)),
                      members=AssemblyUnit(named("* Post", "*Girt*", "* Side Board *", "Back Bay *"))),
        # The front posts bring the front girt with them.
        AssemblyStage("front posts off the side boards", min_travel=feet(1),
                      members=AssemblyUnit(named("Front * Post", "Front Girt *"))),
        AssemblyStage("side girts", members=named("* Side Girt"), min_travel=inches(8)),
        AssemblyStage("side boards off the back posts", min_travel=inches(6),
                      members=[AssemblyUnit(named(f"{side} Side Board *")) for side in ("Left", "Right")]),
        # The outer bays go out whole, off the middle posts, so that every post then has room to pull off its boards.
        AssemblyStage("back bays", min_travel=inches(12),
                      members=[AssemblyUnit(named("Back Left Post", "Back Bay 1 Board *")),
                               AssemblyUnit(named("Back Right Post", "Back Bay 3 Board *")), *named("Front Girt Middle")]),
        AssemblyStage("posts off the boards", members=named("* Post"), min_travel=inches(6)),
        AssemblyStage("floor boards", members=named("Floor Bay *"), min_travel=feet(1)),
        AssemblyStage("joists", members=named("Joist *"), min_travel=inches(8)),
        AssemblyStage("mudsills", members=named("* Mudsill"), min_travel=inches(8)),
    ])


# ============================================================================
# DRAWINGS
# ============================================================================
# No view is given a scale, so each fits its timbers to its part of the page.

ACROSS, DEEP, UP = create_v3(1, 0, 0), create_v3(0, 1, 0), create_v3(0, 0, 1)
ABOVE, BELOW, LEFT, RIGHT = DimensionSide.ABOVE, DimensionSide.BELOW, DimensionSide.LEFT, DimensionSide.RIGHT
ANGLE = MeasurementKind(MeasurementOperation.ANGLE, MeasurementSpace.PROJECTED)


def _ends(cut: CutTimber) -> tuple:
    """Return the two cut surfaces square to the timber that are furthest apart along it."""
    along = []
    for required in required_features(cut):
        handle = required.handle
        where = handle.feature.locate_simple_unbounded(handle.owner)
        if where is None or not hasattr(where, "normal") or "centerplane" in handle.feature.name:
            continue
        normal = [float(v) for v in where.normal]
        if abs(normal[2]) > 0.999 * sum(v * v for v in normal) ** 0.5:
            along.append((float(where.point[2]), handle))
    along.sort(key=lambda found: found[0])
    return along[0][1], along[-1][1]


def shed_drawings(frame: Frame) -> list:
    """Return the shed's drawings: the whole frame, each wall, the floor, the roof, then each distinct piece."""
    cuts = {cut.timber.ticket.path: cut for cut in frame.cut_timbers}

    def face(path: str, direction: V3):
        """The face of the timber named `path` that faces `direction`."""
        cut = cuts[path]
        return cut.face(cut.timber.get_closest_oriented_face_from_global_direction(direction))

    def span(first: str, first_toward: V3, second: str, second_toward: V3, side: DimensionSide, lane: int = 1) -> Measure:
        return Measure(face(first, first_toward), face(second, second_toward), placement=Beside(side, lane))

    def chain(paths: list, toward: V3, side: DimensionSide, lane: int = 1) -> list:
        """Each timber to the next, same edge to same edge, sharing a lane."""
        return [span(a, toward, b, toward, side, lane) for a, b in zip(paths, paths[1:])]

    def sheet(name: str, paths: list, **measurements: list) -> Drawing:
        return Drawing(name=name, timbers=[cuts[path].timber for path in paths], viewports=elevation_viewports(),
                       measurements={view.title(): measures for view, measures in measurements.items()})

    rafters = sorted((path for path in cuts if path.startswith("Rafter")))
    joists = sorted((path for path in cuts if path.startswith("Joist")))
    back_posts = ["Back Left Post", "Back Middle-Left Post", "Back Middle-Right Post", "Back Right Post"]
    front_girt = ["Front Girt Left", "Front Girt Middle", "Front Girt Right"]
    mudsills = ["Front Mudsill", "Right Mudsill", "Back Mudsill", "Left Mudsill"]

    slices = [
        sheet("Oscar's shed", list(cuts),
              front=[*chain(back_posts, -ACROSS, BELOW),
                     span("Left Mudsill", -ACROSS, "Right Mudsill", ACROSS, BELOW, 2),
                     *chain(rafters, -ACROSS, ABOVE),
                     span(rafters[0], -ACROSS, rafters[-1], ACROSS, ABOVE, 2),
                     span("Front Mudsill", -UP, "Front Girt Left", -UP, LEFT),
                     span("Front Mudsill", -UP, "Front Top Plate", UP, LEFT, 2)],
              right=[span("Front Right Post", -DEEP, "Back Right Post", -DEEP, BELOW),
                     span("Front Mudsill", -DEEP, "Back Mudsill", DEEP, BELOW, 2),
                     span("Right Mudsill", -UP, "Right Side Girt", -UP, LEFT),
                     span("Back Mudsill", -UP, "Back Top Plate", UP, LEFT, 2),
                     span("Front Mudsill", -UP, "Front Top Plate", UP, LEFT, 3),
                     # The roof's pitch, from the side girt.
                     Measure(face(rafters[-1], UP), face("Right Side Girt", UP), kind=ANGLE)],
              top=[*chain(["Left Mudsill", *joists, "Right Mudsill"], -ACROSS, BELOW),
                   span("Front Top Plate", -DEEP, "Back Top Plate", -DEEP, LEFT),
                   span(rafters[0], -DEEP, rafters[0], DEEP, LEFT, 2)]),
        sheet("Front wall", ["Front Mudsill", "Front Left Post", "Front Right Post", *front_girt, "Front Top Plate"],
              front=[span("Front Left Post", -ACROSS, "Front Right Post", ACROSS, BELOW),
                     span("Front Top Plate", -ACROSS, "Front Top Plate", ACROSS, ABOVE),
                     span("Front Mudsill", UP, "Front Girt Left", -UP, LEFT),
                     span("Front Mudsill", UP, "Front Top Plate", -UP, LEFT, 2)]),
        sheet("Back wall", ["Back Mudsill", *back_posts, "Back Top Plate"],
              front=[*chain(back_posts, -ACROSS, BELOW),
                     span("Back Left Post", -ACROSS, "Back Right Post", ACROSS, BELOW, 2),
                     span("Back Top Plate", -ACROSS, "Back Top Plate", ACROSS, ABOVE),
                     span("Back Mudsill", UP, "Back Top Plate", -UP, LEFT)]),
        *(sheet(f"{side} wall", [f"{side} Mudsill", f"Front {side} Post", f"Back {side} Post", f"{side} Side Girt"],
                right=[span(f"Front {side} Post", -DEEP, f"Back {side} Post", DEEP, BELOW),
                       span(f"{side} Mudsill", UP, f"{side} Side Girt", -UP, LEFT)])
          for side in ("Left", "Right")),
        sheet("Floor", [*mudsills, *joists],
              top=[*chain(["Left Mudsill", *joists, "Right Mudsill"], -ACROSS, BELOW),
                   span("Left Mudsill", -ACROSS, "Right Mudsill", ACROSS, BELOW, 2),
                   span("Front Mudsill", -DEEP, "Back Mudsill", DEEP, LEFT)]),
        sheet("Roof", ["Front Top Plate", "Back Top Plate", *rafters],
              top=[*chain(rafters, -ACROSS, BELOW),
                   span(rafters[0], -ACROSS, rafters[-1], ACROSS, BELOW, 2),
                   span("Front Top Plate", -DEEP, "Back Top Plate", DEEP, LEFT)]),
    ]

    pieces = []
    for group in match_timbers([cut for cut in frame.cut_timbers if "board" not in {tag.name for tag in cut.timber.ticket.tags}]):
        cut = group.representative
        count = f" ×{1 + len(group.matches)}" if group.matches else ""
        length = Measure(*_ends(cut), placement=Beside(ABOVE))
        pieces.append(Drawing(name=cut.timber.ticket.path + count, timbers=[cut.timber],
                              viewports=shop_drawing_viewports(), measurements={"Front": [length]}))
    return [*slices, *pieces]


@frame
def example(k: Optional[Kiwari] = None) -> Frame:
    """Build the oscarshed example."""
    return create_oscarshed()


# ============================================================================
# Main execution (when run as standalone script)
# ============================================================================

if __name__ == "__main__":
    print(f"Creating Oscar's Shed: 8 ft x 4 ft")
    print(f"  ({float(base_width):.3f} m x {float(base_length):.3f} m)")
    
    frame = create_oscarshed()
    
    print(f"\nCreated {len(frame.cut_timbers)} timbers and {len(frame.accessories)} accessories:")
    for ct in frame.cut_timbers:
        print(f"  - {ct.timber.ticket.path}")
    if frame.accessories:
        print(f"\nAccessories:")
        for acc in frame.accessories:
            print(f"  - {type(acc).__name__}")
    
    # ============================================================================
    # Summary
    # ============================================================================
    
    print("\n" + "="*60)
    print("OSCAR'S SHED - STRUCTURE SUMMARY")
    print("="*60)
    print(f"Footprint: {base_width} ft x {base_length} ft")
    print(f"Mudsills: 4 (all INSIDE footprint, with miter joints at all 4 corners)")
    print(f"Posts: 6 total")
    print(f"  - Front posts: 2 posts, {post_front_height} ft tall")
    print(f"  - Back posts: 4 posts, {post_back_height} ft tall (uniformly spaced)")
    print(f"  - Post inset: {post_inset} ft from corners (outer posts only)")
    print(f"Side Girts: 2 (running from back to front)")
    print(f"  - Stickout: 5 inches on back, 0 on front")
    print(f"Front Girt: 3 pieces (running left to right, joined with gooseneck joints)")
    print(f"  - Position: 2 inches below side girts")
    print(f"  - Stickout: 1.5 inches on both sides (symmetric)")
    print(f"  - Split into 3 parts: left, middle (3\" wide), and right")
    print(f"  - Joined with 2 lapped gooseneck joints (traditional Japanese joinery)")
    print(f"Top Plates: 2 (one front, one back)")
    print(f"  - Size: 6\" x 4\" (6\" vertical, same as mudsills)")
    print(f"  - Position: On top of posts with mortise & tenon joints")
    print(f"  - Front posts: 2\" x 1\" tenon, 3\" long, 3.5\" mortise depth")
    print(f"  - Back middle posts: same dimensions")
    print(f"  - Stickout: 1 foot on both sides (symmetric)")
    print(f"Joists: 3 (running from front to back between mudsills)")
    print(f"  - Size: 4\" x 4\"")
    print(f"  - Spacing: Evenly spaced with equal gaps")
    print(f"  - Position: Tops flush with tops of mudsills")
    print(f"  - No stickout (flush with mudsills lengthwise)")
    print(f"  - Joined with lapped dovetail butt joints (蟻落し) at both ends")
    print(f"    - Dovetail: 1.5\" to 2\" wide, 2\" long, 2\" deep")
    print(f"    - Shoulder inset: 0.5\" on mudsills")
    print(f"Rafters: 5 (running from back to front on top plates)")
    print(f"  - Size: 4\" x 4\"")
    print(f"  - Spacing: Uniformly spaced")
    print(f"  - Position: 2 inches above top plates (offset upwards)")
    print(f"  - Outside faces of outer rafters flush with ends of top plates")
    print(f"  - Stickout: 12 inches on both ends (symmetric)")
    print(f"  - Top plates have housed joints (rafter pockets) for each rafter")
    print(f"Wall boards: 1x6 (3/4\" x 5-1/2\"), horizontal, in 1/2\" grooves")
    print(f"  - Fill both sides and the three back bays; the last board in each is ripped to fit")
    print("="*60)

