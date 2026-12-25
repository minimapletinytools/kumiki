# Last checked on kumiki 0.9.0
"""Tongue-and-groove board joint example using PatternBook."""

__title__ = {"en": "Board joints", "ja": "板の仕口"}

from dataclasses import replace
from enum import Enum
from typing import Optional

from kumiki import *
from kumiki.construction import CornerJointTimberArrangement, ExtendedTimberArrangement, PanelBoardArrangement
from kumiki.example_shavings import (
    create_canonical_example_board_butt_joint_boards_side_to_face,
    create_canonical_example_board_butt_joint_boards_end_to_face,
)
from kumiki.rule import degrees, feet, inches, Matrix
from kumiki.ticket import BoardTicket, TimberTicket
from kumiki.timber import Board, Frame, Orientation, Timber, TimberEnd, TimberLongFace, Transform, create_v2, create_v3

pattern_folders(KUMIKI_PATTERN_FOLDERS)


@pattern('board/tongue_and_groove', name={"en": "Tongue and groove", "ja": "本実"}, tags=["main"])
def example_tongue_and_groove(position=None) -> Joint:
    """Single tongue-and-groove pattern with one tongue board and one groove board."""
    if position is None:
        position = create_v3(inches(0), inches(0), inches(0))

    board_width = inches(7)
    board_thickness = inches(3, 4)
    board_length = feet(4)

    overlap = inches(1)
    center_offset_x = board_width - overlap

    tongue_board = Board(
        length=board_length,
        size=Matrix([board_width, board_thickness]),
        transform=Transform(position=position, orientation=Orientation.identity()),
        ticket=BoardTicket(path="tongue_board"),
    )

    groove_board = Board(
        length=board_length,
        size=Matrix([board_width, board_thickness]),
        transform=Transform(
            position=position + create_v3(center_offset_x, inches(0), inches(0)),
            orientation=Orientation.identity(),
        ),
        ticket=BoardTicket(path="groove_board"),
    )

    return cut_tongue_and_groove_joint(
        tongue_board=tongue_board,
        groove_board=groove_board,
        tongue_depth=inches(1, 4),
        tongue_width=inches(1, 4),
        tongue_center_offset=inches(0),
        groove_extra_depth=inches(0),
    )


@pattern('board/plain_board', name={"en": "Plain board joint", "ja": "芋矧ぎ"}, tags=["main"])
def example_plain_board_joint() -> Frame:
    """Four boards glued edge to edge into a panel."""
    board_width = inches(6)
    boards = [
        Board(
            length=feet(3),
            size=Matrix([board_width, inches(3, 4)]),
            transform=Transform(position=create_v3(board_width * i, inches(0), inches(0)), orientation=Orientation.identity()),
            ticket=BoardTicket(path=f"board_{i + 1}"),
        )
        for i in range(4)
    ]
    joints = [
        cut_practice_plain_board_joint_on_touching_timbers(PanelBoardArrangement(boards=[first, second]))
        for first, second in zip(boards, boards[1:])
    ]
    return Frame.from_joints(joints, name="Plain board joint")


class BoardOrientation(Enum):
    """Which way the boards run inside the frame."""
    VERTICAL = "vertical"
    HORIZONTAL = "horizontal"


GROOVED_FRAME = kiwari(
    frame_width=kiwari.length(inches(24), minimum=inches(6), about="Outside width of the frame"),
    frame_height=kiwari.length(inches(40), minimum=inches(6), about="Outside height of the frame"),
    board_orientation=kiwari.choice(BoardOrientation, BoardOrientation.VERTICAL),
    n_boards=kiwari.count(4, minimum=1, maximum=20, about="How many boards fill the opening"),
)


@pattern('board/board_in_grooved_frame', name={"en": "Board in a grooved frame", "ja": "溝付きの枠にはめた板"}, tags=["main"], kiwari=GROOVED_FRAME)
def example_board_in_grooved_frame(k: Optional[Kiwari]=None) -> Frame:
    """Boards fitted into a grooved rectangular frame."""
    k = GROOVED_FRAME.resolve(k)
    frame_width = k.length("frame_width")
    frame_height = k.length("frame_height")
    board_orientation = k.choice("board_orientation", BoardOrientation)
    n_boards = k.count("n_boards")
    member_size = inches(2)
    board_thickness = inches(3, 4)
    groove_depth = inches(3, 8)

    inner_x_min = member_size
    inner_x_max = frame_width - member_size
    inner_z_min = member_size
    inner_z_max = frame_height - member_size

    stile_orient = Orientation.identity()
    left_stile = Timber(
        length=frame_height,
        size=Matrix([member_size, member_size]),
        transform=Transform(
            position=create_v3(member_size / 2, inches(0), inches(0)),
            orientation=stile_orient,
        ),
        ticket=TimberTicket(path="left_stile"),
    )
    right_stile = Timber(
        length=frame_height,
        size=Matrix([member_size, member_size]),
        transform=Transform(
            position=create_v3(frame_width - member_size / 2, inches(0), inches(0)),
            orientation=stile_orient,
        ),
        ticket=TimberTicket(path="right_stile"),
    )

    rail_orient = Orientation.from_z_and_x(Matrix([1, 0, 0]), Matrix([0, 0, 1]))
    bot_rail = Timber(
        length=frame_width,
        size=Matrix([member_size, member_size]),
        transform=Transform(
            position=create_v3(inches(0), inches(0), member_size / 2),
            orientation=rail_orient,
        ),
        ticket=TimberTicket(path="bottom_rail"),
    )
    top_rail = Timber(
        length=frame_width,
        size=Matrix([member_size, member_size]),
        transform=Transform(
            position=create_v3(inches(0), inches(0), frame_height - member_size / 2),
            orientation=rail_orient,
        ),
        ticket=TimberTicket(path="top_rail"),
    )

    if board_orientation is BoardOrientation.VERTICAL:
        board_length = (inner_z_max - inner_z_min) + 2 * groove_depth
        board_width = (inner_x_max - inner_x_min + 2 * groove_depth) / n_boards
        x_start = inner_x_min - groove_depth
        boards = [
            Board(
                length=board_length,
                size=Matrix([board_width, board_thickness]),
                transform=Transform(
                    position=create_v3(
                        x_start + board_width / 2 + board_width * i,
                        inches(0),
                        inner_z_min - groove_depth,
                    ),
                    orientation=Orientation.identity(),
                ),
                ticket=BoardTicket(path=f"board_{i + 1}"),
            )
            for i in range(n_boards)
        ]
        board_joint = cut_practice_board_in_grooved_rectangular_frame_joint_on_face_aligned_timbers(
            boards=PanelBoardArrangement(boards=boards),
            frame_timbers=ExtendedTimberArrangement(timbers=[top_rail, bot_rail, left_stile, right_stile]),
        )
    else:
        board_orient = Orientation.from_z_and_x(Matrix([1, 0, 0]), Matrix([0, 0, 1]))
        board_length = (inner_x_max - inner_x_min) + 2 * groove_depth
        board_width = (inner_z_max - inner_z_min + 2 * groove_depth) / n_boards
        z_start = inner_z_min - groove_depth
        boards = [
            Board(
                length=board_length,
                size=Matrix([board_width, board_thickness]),
                transform=Transform(
                    position=create_v3(
                        inner_x_min - groove_depth,
                        inches(0),
                        z_start + board_width / 2 + board_width * i,
                    ),
                    orientation=board_orient,
                ),
                ticket=BoardTicket(path=f"board_{i + 1}"),
            )
            for i in range(n_boards)
        ]
        board_joint = cut_practice_board_in_grooved_rectangular_frame_joint_on_face_aligned_timbers(
            boards=PanelBoardArrangement(boards=boards),
            frame_timbers=ExtendedTimberArrangement(timbers=[right_stile, left_stile, bot_rail, top_rail]),
        )

    miter_bl = cut_plain_miter_joint_on_face_aligned_timbers(
        CornerJointTimberArrangement(
            timber1=bot_rail, timber2=left_stile,
            timber1_end=TimberEnd.BOTTOM, timber2_end=TimberEnd.BOTTOM,
        )
    )
    miter_br = cut_plain_miter_joint_on_face_aligned_timbers(
        CornerJointTimberArrangement(
            timber1=bot_rail, timber2=right_stile,
            timber1_end=TimberEnd.TOP, timber2_end=TimberEnd.BOTTOM,
        )
    )
    miter_tl = cut_plain_miter_joint_on_face_aligned_timbers(
        CornerJointTimberArrangement(
            timber1=top_rail, timber2=left_stile,
            timber1_end=TimberEnd.BOTTOM, timber2_end=TimberEnd.TOP,
        )
    )
    miter_tr = cut_plain_miter_joint_on_face_aligned_timbers(
        CornerJointTimberArrangement(
            timber1=top_rail, timber2=right_stile,
            timber1_end=TimberEnd.TOP, timber2_end=TimberEnd.TOP,
        )
    )

    return Frame.from_joints(
        [board_joint, miter_bl, miter_br, miter_tl, miter_tr],
        name="Board in Grooved Frame",
    )


REBATED_FRAME = kiwari(
    frame_width=kiwari.length(inches(24), minimum=inches(6), about="Outside width of the frame"),
    frame_length=kiwari.length(inches(40), minimum=inches(6), about="Outside length of the frame"),
    n_boards=kiwari.count(4, minimum=1, maximum=20, about="How many boards fill the opening"),
)


@pattern('board/board_in_rebate', name={"en": "Board in a rebate", "ja": "決りに落とし込んだ板"}, tags=["main"], kiwari=REBATED_FRAME)
def example_board_in_rebate(k: Optional[Kiwari]=None) -> Frame:
    """Boards dropped into a rebate around a frame lying flat."""
    k = REBATED_FRAME.resolve(k)
    frame_width = k.length("frame_width")
    frame_length = k.length("frame_length")
    n_boards = k.count("n_boards")
    member_size = inches(2)
    board_thickness = inches(3, 4)
    ledge_width = inches(3, 8)

    along_x = create_v3(1, 0, 0)
    along_y = create_v3(0, 1, 0)

    def member(path: str, start: V3, direction: V3, across: V3, length: Numeric) -> Timber:
        return Timber(
            length=length,
            size=Matrix([member_size, member_size]),
            transform=Transform(position=start, orientation=Orientation.from_z_and_x(direction, across)),
            ticket=TimberTicket(path=path),
        )

    mid_height = member_size / 2
    left_stile = member("left_stile", create_v3(member_size / 2, inches(0), mid_height), along_y, along_x, frame_length)
    right_stile = member("right_stile", create_v3(frame_width - member_size / 2, inches(0), mid_height), along_y, along_x, frame_length)
    bot_rail = member("bottom_rail", create_v3(inches(0), member_size / 2, mid_height), along_x, along_y, frame_width)
    top_rail = member("top_rail", create_v3(inches(0), frame_length - member_size / 2, mid_height), along_x, along_y, frame_width)

    # The boards run the frame's length, their tops flush with the frame's top, and reach onto the ledge all round.
    board_length = frame_length - 2 * member_size + 2 * ledge_width
    board_width = (frame_width - 2 * member_size + 2 * ledge_width) / n_boards
    boards = [
        Board(
            length=board_length,
            size=Matrix([board_width, board_thickness]),
            transform=Transform(
                position=create_v3(
                    member_size - ledge_width + board_width / 2 + board_width * i,
                    member_size - ledge_width,
                    member_size - board_thickness / 2,
                ),
                orientation=Orientation.from_z_and_x(along_y, -along_x),
            ),
            ticket=BoardTicket(path=f"board_{i + 1}"),
        )
        for i in range(n_boards)
    ]
    board_joint = cut_practice_board_in_rebate_joint_on_face_aligned_timbers(
        boards=PanelBoardArrangement(boards=boards, top_face_on_first_board=TimberLongFace.FRONT),
        frame_timbers=ExtendedTimberArrangement(timbers=[left_stile, right_stile, bot_rail, top_rail]),
    )

    miters = [
        cut_plain_miter_joint_on_face_aligned_timbers(CornerJointTimberArrangement(
            timber1=rail, timber2=stile, timber1_end=rail_end, timber2_end=stile_end,
        ))
        for rail, stile, rail_end, stile_end in (
            (bot_rail, left_stile, TimberEnd.BOTTOM, TimberEnd.BOTTOM),
            (bot_rail, right_stile, TimberEnd.TOP, TimberEnd.BOTTOM),
            (top_rail, left_stile, TimberEnd.BOTTOM, TimberEnd.TOP),
            (top_rail, right_stile, TimberEnd.TOP, TimberEnd.TOP),
        )
    ]

    return Frame.from_joints([board_joint, *miters], name="Board in Rebate")


def _joint_with_ticket_prefix(joint, prefix: str):
    new_cuttings = {}
    for name, cutting in joint.cuttings.items():
        new_ticket = replace(cutting.timber.ticket, path=f"{prefix}{name}")
        new_timber = replace(cutting.timber, ticket=new_ticket)
        new_cuttings[new_ticket.path] = replace(cutting, timber=new_timber)
    return replace(joint, cuttings=new_cuttings)


def example_sliding_dovetail_boards() -> Frame:
    dovetail_depth = inches(1, 4)
    dovetail_small_width = inches(1, 2)
    dovetail_angle = degrees(10)

    side_to_face_arrangement = create_canonical_example_board_butt_joint_boards_side_to_face(
        position=create_v3(inches(0), inches(0), inches(0)),
    )
    side_to_face_joint = cut_practice_sliding_dovetail_joint_on_orthogonal_boards(
        side_to_face_arrangement,
        dovetail_depth=dovetail_depth,
        dovetail_small_width=dovetail_small_width,
        dovetail_angle=dovetail_angle,
    )

    end_to_face_arrangement = create_canonical_example_board_butt_joint_boards_end_to_face(
        position=create_v3(inches(24), inches(0), inches(0)),
    )
    end_to_face_joint = cut_practice_sliding_dovetail_joint_on_orthogonal_boards(
        end_to_face_arrangement,
        dovetail_depth=dovetail_depth,
        dovetail_small_width=dovetail_small_width,
        dovetail_angle=dovetail_angle,
        dovetail_length=inches(3),
        shorten_dovetail_by=inches(1),
        extend_front_dovetail_housing_by=inches(1, 2),
    )

    return Frame.from_joints(
        [
            _joint_with_ticket_prefix(side_to_face_joint, "side_to_face_"),
            _joint_with_ticket_prefix(end_to_face_joint, "end_to_face_"),
        ],
        name="Sliding Dovetail Boards",
    )




SLIDING_DOVETAIL = kiwari(
    depth=kiwari.length(inches(1, 4)),
    width=kiwari.length(inches(1, 2)),
    angle=kiwari.angle(degrees(10)),
)


@pattern("board/sliding_dovetail/side_to_face", name={"en": "Side to face", "ja": "側面から平面へ"}, kiwari=SLIDING_DOVETAIL)
def sliding_dovetail_side_to_face(k: Optional[Kiwari] = None) -> Joint:
    k = SLIDING_DOVETAIL.resolve(k)
    return cut_practice_sliding_dovetail_joint_on_orthogonal_boards(
        create_canonical_example_board_butt_joint_boards_side_to_face(),
        k.length("depth"), k.length("width"), k.angle("angle"))


@pattern("board/sliding_dovetail/end_to_face", name={"en": "End to face", "ja": "木口から平面へ"}, kiwari=SLIDING_DOVETAIL)
def sliding_dovetail_end_to_face(k: Optional[Kiwari] = None) -> Joint:
    k = SLIDING_DOVETAIL.resolve(k)
    return cut_practice_sliding_dovetail_joint_on_orthogonal_boards(
        create_canonical_example_board_butt_joint_boards_end_to_face(),
        k.length("depth"), k.length("width"), k.angle("angle"))


SLIDING_DOVETAIL_KEYS = kiwari(
    key_width=kiwari.length(inches(1, 2), minimum=inches(1, 8), about="The keys' size along the slide"),
    key_length=kiwari.length(inches(3, 2), minimum=inches(1, 2), about="The keys' size across the dovetail"),
    key_depth=kiwari.length(inches(1, 4), minimum=inches(1, 8), about="How far the keys go into the receiving board"),
    tip_position=kiwari.length(inches(1, 4), about="How far the keys' tips sit past the butt board's top face"),
)


@pattern("board/sliding_dovetail/end_to_face_with_locking_keys",
         name={"en": "End to face, with locking keys", "ja": "木口から平面へ、栓付き"}, kiwari=SLIDING_DOVETAIL_KEYS)
def sliding_dovetail_end_to_face_with_locking_keys(k: Optional[Kiwari] = None) -> Joint:
    k = SLIDING_DOVETAIL_KEYS.resolve(k)
    arrangement = create_canonical_example_board_butt_joint_boards_end_to_face()
    # One key an inch in from each edge of the butt board.
    keys = [SlidingDovetailKeyParameters(
        key_width=k.length("key_width"), key_length=k.length("key_length"), key_depth=k.length("key_depth"),
        key_start_position_past_top_face_on_butt_timber=k.length("tip_position"),
        key_offset_from_front_face_on_butt_timber=offset,
    ) for offset in (inches(1), inches(5))]
    return cut_practice_sliding_dovetail_joint_with_locking_keys(
        replace(arrangement, top_face_on_butt_timber=TimberFace.FRONT),
        dovetail_depth=inches(1, 4), dovetail_small_width=inches(1, 2), dovetail_angle=degrees(10), keys=keys)


BLIND_HOUSED_DOVETAIL = kiwari(
    small_width=kiwari.length(inches(3, 8), minimum=inches(1, 8), maximum=inches(3, 4), about="The dovetail's width at the shoulder"),
    depth=kiwari.length(inches(1, 2), minimum=inches(1, 8), maximum=inches(7, 8), about="How far the dovetail goes into the receiving board"),
    length=kiwari.length(inches(2), minimum=inches(1, 2), maximum=inches(5, 2), about="The dovetail's length along its slide"),
    offset_from_top_face=kiwari.length(inches(1), minimum=inches(0), maximum=inches(1), about="How far the dovetail sits in from the butt board's top face"),
)


@pattern("board/blind_housed_dovetail", name={"en": "Blind housed dovetail", "ja": "寄せ蟻"}, kiwari=BLIND_HOUSED_DOVETAIL)
def blind_housed_dovetail_end_to_face(k: Optional[Kiwari] = None) -> Joint:
    k = BLIND_HOUSED_DOVETAIL.resolve(k)
    arrangement = create_canonical_example_board_butt_joint_boards_end_to_face()
    return cut_practice_blind_housed_dovetail_board_joint_on_plane_aligned_timbers(
        replace(arrangement, top_face_on_butt_timber=TimberFace.RIGHT, front_face_on_butt_timber=TimberFace.FRONT),
        dovetail_small_width=k.length("small_width"), dovetail_angle=atan(scalar(1, 6)), dovetail_depth=k.length("depth"),
        dovetail_length=k.length("length"), dovetail_offset_from_top_face=k.length("offset_from_top_face"))


WELL_FLOOR = kiwari(
    board_count=kiwari.count(5, minimum=1, maximum=20, about="How many boards fill the floor"),
    board_depth=kiwari.length(inches(3, 2), minimum=inches(1, 2), about="Thickness of the boards"),
    groove_width=kiwari.length(inches(1, 2), minimum=inches(1, 8), about="Height of the grooves: the thickness of the tongues"),
    groove_depth=kiwari.length(inches(3, 4), minimum=inches(1, 8), about="How far the grooves go into the side timbers"),
)


@pattern('board/well_floor', name={"en": "Well floor", "ko": "우물마루"}, tags=["main"], kiwari=WELL_FLOOR)
def example_well_floor(k: Optional[Kiwari] = None) -> Frame:
    """A well floor (우물마루 / umulmaru): boards tongued into grooves in the two side timbers.

    The board against the front timber is the makjang (막장): it drops in from above, and the
    others slide in along the grooves.
    """
    k = WELL_FLOOR.resolve(k)
    member_size = create_v2(inches(4), inches(4))
    floor_length = inches(40)
    floor_width = inches(30)

    # Side timbers run along +Y, with their BACK faces up; front and back timbers run between them.
    side_orientation = Orientation.from_z_and_x(Matrix([0, 1, 0]), Matrix([1, 0, 0]))
    cross_orientation = Orientation.from_z_and_x(Matrix([1, 0, 0]), Matrix([0, 1, 0]))

    def member(path: str, position, length, orientation) -> Timber:
        return Timber(length=length, size=member_size, transform=Transform(position=position, orientation=orientation),
                      ticket=TimberTicket(path=path))

    side_1 = member("side_timber_1", create_v3(inches(0), inches(0), inches(0)), floor_length, side_orientation)
    side_2 = member("side_timber_2", create_v3(floor_width, inches(0), inches(0)), floor_length, side_orientation)
    front = member("front_timber", create_v3(inches(2), inches(2), inches(0)), floor_width - inches(4), cross_orientation)
    back = member("back_timber", create_v3(inches(2), floor_length - inches(2), inches(0)), floor_width - inches(4), cross_orientation)

    _boards, floor = make_practice_simple_well_floor(
        side_timber_1=side_1,
        side_timber_2=side_2,
        front_timber=front,
        back_timber=back,
        top_face_on_side_timber1=TimberLongFace.BACK,
        board_count=k.count("board_count"),
        board_depth=k.length("board_depth"),
        groove_width=k.length("groove_width"),
        groove_depth=k.length("groove_depth"),
    )
    return Frame.from_joints([floor], additional_unjointed_timbers=[front, back])
