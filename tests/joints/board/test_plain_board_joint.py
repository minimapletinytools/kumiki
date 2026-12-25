"""Tests for cut_practice_plain_board_joint_on_touching_timbers."""

import pytest

from kumiki.assembly import AssemblyStage, AssemblyUnit
from kumiki.construction import KumikiArrangementError
from kumiki.joints.workshop.board import cut_practice_plain_board_joint_on_touching_timbers
from kumiki.rule import Matrix, scalar
from kumiki.ticket import BoardTicket
from kumiki.timber import Board, Frame, Orientation, Transform, create_v3, solve_frame_assembly


def _board(name, position, orientation=None, width=scalar(20), thickness=scalar(5), length=scalar(100)):
    """Return a board of the given size whose bottom is at `position`."""
    return Board(
        length=length,
        size=Matrix([width, thickness]),
        transform=Transform(position=position, orientation=orientation or Orientation.identity()),
        ticket=BoardTicket(path=name),
    )


def test_edge_joined_boards_are_glued_with_no_cuts():
    first = _board("first", create_v3(0, 0, 0))
    second = _board("second", create_v3(20, 0, 30))
    joint = cut_practice_plain_board_joint_on_touching_timbers(first, second)
    assert joint.ticket.joint_type == "plain_board"
    assert set(joint.cuttings) == {"first", "second"}
    for cutting in joint.cuttings.values():
        assert cutting.get_negative_csg_local() is None
        assert cutting.assembly_freedom is not None
        assert cutting.assembly_freedom.translations == ()
        assert cutting.assembly_freedom.rotations == ()


def test_face_laminated_boards_are_glued():
    first = _board("first", create_v3(0, 0, 0))
    second = _board("second", create_v3(5, 5, 0))
    joint = cut_practice_plain_board_joint_on_touching_timbers(first, second)
    assert set(joint.cuttings) == {"first", "second"}


def test_board_turned_end_for_end_still_touches():
    first = _board("first", create_v3(0, 0, 0))
    flipped = Orientation.from_z_and_x(Matrix([0, 0, -1]), Matrix([1, 0, 0]))
    second = _board("second", create_v3(20, 0, 100), orientation=flipped)
    cut_practice_plain_board_joint_on_touching_timbers(first, second)


@pytest.mark.parametrize("position, reason", [
    (create_v3(21, 0, 0), "a gap between the edges"),
    (create_v3(19, 0, 0), "overlapping boards"),
    (create_v3(20, 0, 100), "end to end, touching only along a line"),
    (create_v3(20, 5, 0), "touching only along an arris"),
])
def test_boards_that_do_not_touch_face_to_face_are_rejected(position, reason):
    first = _board("first", create_v3(0, 0, 0))
    second = _board("second", position)
    with pytest.raises(KumikiArrangementError, match="face to face"):
        cut_practice_plain_board_joint_on_touching_timbers(first, second)


def test_crossing_boards_are_rejected():
    first = _board("first", create_v3(0, 0, 0))
    across = Orientation.from_z_and_x(Matrix([1, 0, 0]), Matrix([0, 0, -1]))
    second = _board("second", create_v3(-50, 0, 50), orientation=across)
    with pytest.raises(KumikiArrangementError, match="parallel"):
        cut_practice_plain_board_joint_on_touching_timbers(first, second)


def test_glued_panel_leaves_as_one_unit():
    boards = [_board(f"board_{i}", create_v3(20 * i, 0, 0)) for i in range(3)]
    joints = [cut_practice_plain_board_joint_on_touching_timbers(a, b) for a, b in zip(boards, boards[1:])]
    frame = Frame.from_joints(joints, name="panel")

    one_board = solve_frame_assembly(frame.with_assembly_beta([AssemblyStage("one", members=boards[0])]))
    assert one_board is not None and one_board.problems, "a glued board must not leave the panel on its own"

    whole = solve_frame_assembly(frame.with_assembly_beta([AssemblyStage("panel", members=AssemblyUnit(boards))]))
    assert whole is not None and not whole.problems
    assert not [warning for warning in whole.warnings if warning.startswith("in no stage")]
