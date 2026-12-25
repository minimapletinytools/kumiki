"""Tests for cut_practice_plain_board_joint_on_touching_timbers and PanelBoardArrangement.check_touching."""

import pytest

from kumiki.assembly import AssemblyStage
from kumiki.construction import KumikiArrangementError, PanelBoardArrangement
from kumiki.joints.workshop.board import cut_practice_plain_board_joint_on_touching_timbers
from kumiki.rule import Matrix, scalar
from kumiki.ticket import BoardTicket
from kumiki.timber import Board, CutTimber, Frame, Orientation, TimberFace, Transform, create_v3, solve_frame_assembly
from kumiki.timber_shavings import find_touching_faces


def _board(name, position, orientation=None, width=scalar(20), thickness=scalar(5), length=scalar(100)):
    """Return a board of the given size whose bottom is at `position`."""
    return Board(
        length=length,
        size=Matrix([width, thickness]),
        transform=Transform(position=position, orientation=orientation or Orientation.identity()),
        ticket=BoardTicket(path=name),
    )


def _join(*boards):
    return cut_practice_plain_board_joint_on_touching_timbers(PanelBoardArrangement(boards=list(boards)))


def test_edge_joined_boards_keep_their_shape_and_part_along_the_shared_face_normal():
    first = _board("first", create_v3(0, 0, 0))
    second = _board("second", create_v3(20, 0, 30))
    joint = _join(first, second)
    assert joint.ticket.joint_type == "plain_board"
    assert set(joint.cuttings) == {"first", "second"}
    assert find_touching_faces(first, second) == (TimberFace.RIGHT, TimberFace.LEFT)

    # Each board leaves away from the other, along the x axis.
    for name, direction in (("first", create_v3(-1, 0, 0)), ("second", create_v3(1, 0, 0))):
        freedom = joint.cuttings[name].assembly_freedom
        assert freedom is not None and len(freedom.translations) == 1 and freedom.rotations == ()
        assert freedom.translations[0].direction.equals(direction)

    # Nothing is removed: points just inside the shared face are still in the first board.
    cut_first = CutTimber(first, cuts=[joint.cuttings["first"]]).render_timber_with_cuts_csg_local()
    assert cut_first.contains_point(create_v3(scalar("9.9"), 0, 50))
    assert cut_first.contains_point(create_v3(scalar("-9.9"), 0, 50))
    assert not cut_first.contains_point(create_v3(scalar("10.1"), 0, 50))
    assert joint.cuttings["second"].get_negative_csg_local() is None


def test_face_laminated_and_end_for_end_boards_are_joined():
    first = _board("first", create_v3(0, 0, 0))
    assert set(_join(first, _board("second", create_v3(5, 5, 0))).cuttings) == {"first", "second"}
    flipped = Orientation.from_z_and_x(Matrix([0, 0, -1]), Matrix([1, 0, 0]))
    _join(first, _board("second", create_v3(20, 0, 100), orientation=flipped))


@pytest.mark.parametrize("position, touching", [
    (create_v3(20, 0, 0), True),
    (create_v3(20, 0, 99), True),
    (create_v3(0, 5, 0), True),
    (create_v3(0, 0, 100), True),      # end to end
    (create_v3(21, 0, 0), False),      # a gap
    (create_v3(19, 0, 0), False),      # overlapping
    (create_v3(20, 0, 100), False),    # meeting along a line only
    (create_v3(20, 5, 0), False),      # meeting along an arris only
])
def test_check_touching(position, touching):
    arrangement = PanelBoardArrangement(boards=[_board("first", create_v3(0, 0, 0)), _board("second", position)])
    error = arrangement.check_touching()
    assert (error is None) == touching
    if not touching:
        assert error is not None and "touching" in error
        with pytest.raises(KumikiArrangementError, match="touching"):
            cut_practice_plain_board_joint_on_touching_timbers(arrangement)


def test_check_touching_looks_at_each_board_and_the_next():
    boards = [_board(f"board_{i}", create_v3(20 * i, 0, 0)) for i in range(3)]
    assert PanelBoardArrangement(boards=boards).check_touching() is None
    error = PanelBoardArrangement(boards=[boards[0], boards[2], boards[1]]).check_touching()
    assert error is not None and "board 0" in error
    assert PanelBoardArrangement(boards=boards[:1]).check_touching() is not None


def test_crossing_boards_touch_where_one_lies_on_the_other():
    first = _board("first", create_v3(0, 0, 0))
    across = Orientation.from_z_and_x(Matrix([1, 0, 0]), Matrix([0, 0, -1]))
    assert PanelBoardArrangement(boards=[first, _board("second", create_v3(-50, 5, 50), orientation=across)]).check_touching() is None
    assert PanelBoardArrangement(boards=[first, _board("second", create_v3(-50, 0, 50), orientation=across)]).check_touching() is not None


def test_joint_takes_exactly_two_boards():
    boards = [_board(f"board_{i}", create_v3(20 * i, 0, 0)) for i in range(3)]
    with pytest.raises(KumikiArrangementError, match="exactly two"):
        _join(*boards)


def test_two_joined_boards_come_apart_in_the_assembly_solver():
    first = _board("first", create_v3(0, 0, 0))
    second = _board("second", create_v3(20, 0, 0))
    frame = Frame.from_joints([_join(first, second)], name="panel")

    proposed = solve_frame_assembly(frame.with_assembly_beta([]))
    assert proposed is not None and not proposed.problems and not proposed.warnings

    # The second board leaves alone, away from the first along the normal of the shared face.
    solution = solve_frame_assembly(frame.with_assembly_beta([AssemblyStage("second", members=second, min_travel=scalar(10))]))
    assert solution is not None
    assert [problem.message for problem in solution.problems] == []
    assert list(solution.warnings) == []
    movements = [movement for step in solution.steps for movement in step.movements]
    assert [movement.member_key for movement in movements] == [second.ticket.kumiki_id]
    assert tuple(float(x) for x in movements[0].direction) == (1, 0, 0)
    assert float(movements[0].distance) == 10
