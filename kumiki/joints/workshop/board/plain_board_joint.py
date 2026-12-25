"""
Kumiki - Plain board joint: two touching timbers glued face to face, with no cuts.
"""

from typing import Optional, Tuple

from kumiki.construction import arrangement_error
from kumiki.rule import Comparison, Direction3D, Numeric, safe_compare, safe_dot_product, scalar
from kumiki.timber import (
    AssemblyFreedom,
    Board,
    Cutting,
    Joint,
    JointTicket,
    Timber,
    TimberLike,
    TimberLongFace,
)
from kumiki.timber_shavings import are_timbers_parallel


def _interval_along(timber: TimberLike, direction: Direction3D) -> Tuple[Numeric, Numeric]:
    """Return the (low, high) extent of `timber`'s box along the unit global `direction`."""
    middle = timber.get_bottom_position_global() + timber.get_length_direction_global() * (timber.length / scalar(2))
    center = safe_dot_product(middle, direction)
    half = timber.get_size_in_direction_3d(direction) / scalar(2)
    return center - half, center + half


def _overlap(first: Tuple[Numeric, Numeric], second: Tuple[Numeric, Numeric]) -> Numeric:
    """Return how far two (low, high) intervals overlap; zero or less when they don't."""
    return min(first[1], second[1]) - max(first[0], second[0])


def _find_contact_face(timber_a: TimberLike, timber_b: TimberLike) -> Optional[Tuple[TimberLongFace, TimberLongFace]]:
    """Return the long face of `timber_a` and the long face of `timber_b` that lie on one plane
    facing each other and share some area, or None if no such pair exists."""
    length_direction = timber_a.get_length_direction_global()
    for face_a in TimberLongFace:
        normal = timber_a.get_face_direction_global(face_a)
        face_b = timber_b.get_closest_oriented_long_face_from_global_direction(-normal)
        if not safe_compare(safe_dot_product(timber_b.get_face_direction_global(face_b), normal), scalar(-1),
                            Comparison.EQ):
            continue
        # The two faces are on one plane when A's box ends where B's begins along the normal.
        if not safe_compare(_interval_along(timber_a, normal)[1], _interval_along(timber_b, normal)[0], Comparison.EQ):
            continue
        across = timber_a.get_face_direction_global(face_a.rotate_right())
        if (safe_compare(_overlap(_interval_along(timber_a, length_direction),
                                  _interval_along(timber_b, length_direction)), scalar(0), Comparison.GT)
                and safe_compare(_overlap(_interval_along(timber_a, across),
                                          _interval_along(timber_b, across)), scalar(0), Comparison.GT)):
            return face_a, face_b
    return None


def cut_practice_plain_board_joint_on_touching_timbers(timber_a: TimberLike, timber_b: TimberLike) -> Joint:
    """Glue two touching timbers together where a long face of one lies flat on a long face of the other.

    Nothing is cut. Timbers are touching when they share a surface but do not overlap. Here the timbers
    must run parallel and the shared surface must be part of a long face of each: edge-joined boards in
    a panel, or laminations face to face. Neither timber can leave the joint on its own, so the assembly
    plan must take both out together, in one AssemblyUnit.

    Args:
        timber_a: One of the two timbers. A rectangular perfect timber or board.
        timber_b: The other.

    Returns:
        Joint of type "plain_board" with one Cutting per timber, each removing nothing.

    Raises:
        KumikiArrangementError: if the timbers aren't rectangular and perfect, don't run parallel,
            or aren't touching on a long face of each.
    """
    names = f"'{timber_a.ticket.path}' and '{timber_b.ticket.path}'"
    for timber in (timber_a, timber_b):
        if not isinstance(timber, (Timber, Board)) or not timber.is_perfect_timber():
            raise arrangement_error(f"plain board joint: '{timber.ticket.path}' must be a perfect rectangular timber")
    if not are_timbers_parallel(timber_a, timber_b):
        raise arrangement_error(f"plain board joint: {names} must run parallel")
    if _find_contact_face(timber_a, timber_b) is None:
        raise arrangement_error(
            f"plain board joint: {names} must be touching face to face: a long face of one on the same plane "
            "as a long face of the other, with some area in common and no overlap"
        )

    glued = AssemblyFreedom()
    return Joint(
        cuttings={
            timber_a.ticket.path: Cutting(timber=timber_a, assembly_freedom=glued),
            timber_b.ticket.path: Cutting(timber=timber_b, assembly_freedom=glued),
        },
        ticket=JointTicket(joint_type="plain_board"),
    )
