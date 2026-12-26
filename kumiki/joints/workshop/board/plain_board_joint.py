"""
Kumiki - Plain board joint: two touching boards joined with glue alone.
"""

from kumiki.assembly import AssemblyFreedom
from kumiki.construction import PanelBoardArrangement, arrangement_check
from kumiki.csg.cutcsg import CutCSGLabel, HalfSpace
from kumiki.csg.print_clearance import with_print_clearance
from kumiki.rule import safe_dot_product, scalar
from kumiki.timber import Cutting, Joint, JointTicket
from kumiki.timber_shavings import find_touching_faces


def cut_practice_plain_board_joint_on_touching_timbers(arrangement: PanelBoardArrangement) -> Joint:
    """Join two touching boards with glue alone, such as two boards edge-joined in a panel.

    No material is removed. The boards come apart along the normal of the face they share.

    Args:
        arrangement: Exactly two touching boards.

    Returns:
        Joint of type "plain_board" with one Cutting per board.
    """
    arrangement_check(
        None if len(arrangement.boards) == 2 else f"boards must be exactly two boards (got {len(arrangement.boards)})",
        arrangement,
    )
    arrangement_check(arrangement.check_touching(), arrangement)
    board_a, board_b = arrangement.boards
    faces = find_touching_faces(board_a, board_b)
    assert faces is not None
    normal_global = board_a.get_face_direction_global(faces[0])

    # board_a's shared face takes the print clearance: it is cut again where it is.
    normal_a_local = board_a.transform.orientation.matrix.T * normal_global
    middle_a_global = board_a.get_bottom_position_global() + board_a.get_length_direction_global() * (board_a.length / scalar(2))
    face_offset_a_local = (safe_dot_product(middle_a_global - board_a.transform.position, normal_global)
                           + board_a.get_size_in_direction_3d(normal_global) / scalar(2))
    return Joint(
        cuttings={
            board_a.ticket.path: Cutting(
                timber=board_a,
                negative_csg=with_print_clearance(HalfSpace(normal=normal_a_local, offset=face_offset_a_local)),
                assembly_freedom=AssemblyFreedom.translation(-normal_global, freed_after=scalar(0)),
                label=CutCSGLabel("touching_face_cut"),
            ),
            board_b.ticket.path: Cutting(
                timber=board_b,
                negative_csg=None,
                assembly_freedom=AssemblyFreedom.translation(normal_global, freed_after=scalar(0)),
                label=CutCSGLabel("touching_face_cut"),
            ),
        },
        ticket=JointTicket(joint_type="plain_board"),
    )
