"""Tests for the well floor: cut_practice_well_floor_joint and make_practice_simple_well_floor."""

from dataclasses import replace

import pytest

import kumiki
from kumiki.joints.workshop.board import cut_practice_well_floor_joint, make_practice_simple_well_floor
from kumiki.rule import Matrix, Orientation, Transform, create_v3, degrees, safe_equality_test, scalar
from kumiki.ticket import TimberTicket
from kumiki.timber import CutTimber, Timber, TimberLongFace


# Side timbers run along +Y, 4 x 4, their inner faces at x = 2 and x = 28 and their tops at z = 2.
# Front and back timbers leave y = 4 to 36 for the boards.
def _timber(path, position, length, length_direction, width_direction):
    return Timber(
        length=scalar(length),
        size=Matrix([scalar(4), scalar(4)]),
        transform=Transform(position=create_v3(*[scalar(v) for v in position]),
                            orientation=Orientation.from_z_and_x(Matrix(length_direction), Matrix(width_direction))),
        ticket=TimberTicket(path=path),
    )


def _frame_timbers():
    side_1 = _timber("side_1", (0, 0, 0), 40, [0, 1, 0], [1, 0, 0])
    side_2 = _timber("side_2", (30, 0, 0), 40, [0, 1, 0], [1, 0, 0])
    front = _timber("front", (2, 2, 0), 26, [1, 0, 0], [0, 1, 0])
    back = _timber("back", (2, 38, 0), 26, [1, 0, 0], [0, 1, 0])
    return side_1, side_2, front, back


def _top_face(timber):
    return timber.get_closest_oriented_long_face_from_global_direction(create_v3(0, 0, 1))


def _floor(board_count=4, board_depth=2, groove_width=1, groove_depth=1):
    side_1, side_2, front, back = _frame_timbers()
    boards, joint = make_practice_simple_well_floor(
        side_1, side_2, front, back, _top_face(side_1), board_count=board_count,
        board_depth=scalar(board_depth), groove_width=scalar(groove_width), groove_depth=scalar(groove_depth))
    return side_1, side_2, boards, joint


def _contains(joint, timber):
    csg = CutTimber(timber, cuts=[joint.cuttings[timber.ticket.path]]).render_timber_with_cuts_csg_local()
    return lambda x, y, z: csg.contains_point(timber.transform.global_to_local(create_v3(scalar(x), scalar(y), scalar(z))))


def _half(n):
    return scalar(n) / scalar(2)


def test_make_simple_well_floor_boards():
    side_1, side_2, boards, joint = _floor()

    assert joint.ticket.joint_type == "well_floor"
    assert [board.ticket.path for board in boards] == [f"floor_board_{i}" for i in range(4)]
    assert set(joint.cuttings) == {"side_1", "side_2", *[board.ticket.path for board in boards]}
    for index, board in enumerate(boards):
        # 8 wide, 2 thick, from 1 inside side_1's face to 1 inside side_2's, flush with the tops.
        assert safe_equality_test(board.size[0], scalar(8)) and safe_equality_test(board.size[1], scalar(2))
        assert safe_equality_test(board.length, scalar(28))
        assert board.get_bottom_position_global().equals(create_v3(scalar(1), scalar(8 + 8 * index), scalar(1)))
    # The makjang is the board against the front timber, and is not cut.
    assert joint.cuttings["floor_board_0"].negative_csg is None


def test_well_floor_geometry():
    side_1, side_2, boards, joint = _floor()
    in_side_1, in_side_2 = _contains(joint, side_1), _contains(joint, side_2)
    in_makjang, in_board = _contains(joint, boards[0]), _contains(joint, boards[2])

    for in_side, in_groove_x, past_groove_x in ((in_side_1, _half(3), _half(1)), (in_side_2, _half(57), _half(59))):
        # A board that slides (y = 24): its tongue is in the groove, the lip above it is the timber's.
        assert not in_side(in_groove_x, 24, _half(1)) and in_board(in_groove_x, 24, _half(1))
        assert in_side(in_groove_x, 24, _half(3)) and not in_board(in_groove_x, 24, _half(3))
        # The groove is groove_depth deep and its bottom is the boards' underside.
        assert in_side(past_groove_x, 24, _half(1)) and not in_board(past_groove_x, 24, _half(1))
        assert in_side(in_groove_x, 24, -_half(1))
        # The makjang (y = 8): the timber is open to its top, and the board fills it.
        assert not in_side(in_groove_x, 8, _half(1)) and in_makjang(in_groove_x, 8, _half(1))
        assert not in_side(in_groove_x, 8, _half(3)) and in_makjang(in_groove_x, 8, _half(3))
        assert in_side(past_groove_x, 8, _half(3))
        # The groove stops where the boards do.
        assert in_side(in_groove_x, 3, _half(1)) and in_side(in_groove_x, 37, _half(1))
    # Between the side timbers a board is whole.
    assert in_board(15, 24, _half(3)) and in_board(15, 24, _half(1))


def test_top_face_inferred_from_the_boards():
    side_1, side_2, boards, joint = _floor()
    inferred = cut_practice_well_floor_joint(side_1, side_2, boards, groove_width=scalar(1), groove_depth=scalar(1))
    in_given, in_inferred = _contains(joint, side_1), _contains(inferred, side_1)
    for point in ((_half(3), 24, _half(1)), (_half(3), 24, _half(3)), (_half(3), 8, _half(3)), (_half(1), 24, _half(1))):
        assert in_given(*point) == in_inferred(*point)


def test_boards_come_out_makjang_first_then_along_the_grooves():
    side_1, _side_2, boards, joint = _floor()
    makjang = joint.cuttings["floor_board_0"]
    assert makjang.assembly_freedom.translations[0].direction.equals(create_v3(0, 0, 1))
    assert makjang.assembly_ordering.suborder == 0
    for index in (1, 2, 3):
        cutting = joint.cuttings[f"floor_board_{index}"]
        slide = cutting.assembly_freedom.translations[0]
        assert slide.direction.equals(create_v3(0, -1, 0))
        assert safe_equality_test(slide.freed_after, scalar(8 * index))
        assert cutting.assembly_ordering.suborder == index
    assert joint.cuttings["side_1"].assembly_freedom.translations[0].direction.equals(create_v3(-1, 0, 0))


def test_side_timbers_need_not_be_parallel():
    side_1, _side_2, front, back = _frame_timbers()
    # side_2 turned 5 degrees in the floor's plane, opening toward the back.
    angle = degrees(5)
    from kumiki.rule import cos, sin
    side_2 = _timber("side_2", (30, 0, 0), 40, [sin(angle), cos(angle), 0], [cos(angle), -sin(angle), 0])
    boards, joint = make_practice_simple_well_floor(
        side_1, side_2, front, back, _top_face(side_1), board_count=4,
        board_depth=scalar(2), groove_width=scalar(1), groove_depth=scalar(1))

    lengths = [float(board.length) for board in boards]
    assert lengths == sorted(lengths) and lengths[0] < lengths[-1]
    in_side_2, in_board = _contains(joint, side_2), _contains(joint, boards[2])
    # Just inside the end of board 2, at its front edge, where it goes deepest into side_2.
    end_x = float(boards[2].get_bottom_position_global()[0]) + lengths[2] - 0.05
    assert in_board(end_x, 20.05, 0.5) and not in_side_2(end_x, 20.05, 0.5)
    assert not in_board(end_x, 20.05, 1.5) and in_side_2(end_x, 20.05, 1.5)


def test_invalid_floors_raise():
    side_1, side_2, boards, _joint = _floor()
    with pytest.raises(ValueError, match="less than the boards' thickness"):
        cut_practice_well_floor_joint(side_1, side_2, boards, groove_width=scalar(2), groove_depth=scalar(1))
    with pytest.raises(ValueError, match="deeper than groove_depth"):
        cut_practice_well_floor_joint(side_1, side_2, boards, groove_width=scalar(1), groove_depth=_half(1))
    thicker = replace(boards[1], size=Matrix([scalar(8), scalar(3)]))
    with pytest.raises(ValueError, match="same thickness"):
        cut_practice_well_floor_joint(side_1, side_2, [boards[0], thicker], groove_width=scalar(1), groove_depth=scalar(1))
    short = replace(boards[1], length=scalar(20))
    with pytest.raises(ValueError, match="doesn't reach into side_2"):
        cut_practice_well_floor_joint(side_1, side_2, [boards[0], short], groove_width=scalar(1), groove_depth=scalar(1))
    with pytest.raises(ValueError, match="break through the top"):
        raised = [replace(board, transform=Transform(position=board.transform.position + create_v3(0, 0, scalar(1)),
                                                     orientation=board.transform.orientation)) for board in boards]
        cut_practice_well_floor_joint(side_1, side_2, raised, groove_width=scalar(1), groove_depth=scalar(1),
                             top_face_on_side_timber1=_top_face(side_1))


def test_korean_name_aliases():
    assert kumiki.cut_practice_umulmaru_joint is kumiki.cut_practice_well_floor_joint
    assert kumiki.make_practice_simple_umulmaru_floor is kumiki.make_practice_simple_well_floor
