"""
Canonical example timber arrangements for joint demonstrations.

Contains factory functions that create standard 4"x5"x4' timber arrangements
used by the example scripts. The joint arrangement dataclasses themselves
live in construction.py.
"""

from typing import Optional, Tuple
from dataclasses import dataclass

from kumiki.kiwari import Kiwari, kiwari

from kumiki.timber import (
    Timber, TimberEnd, TimberFace, TimberLongFace,
    Board, create_timber, compute_timber_orientation, safe_normalize_vector,
    RoundTimber, MeshTimber, RegularPolygonTimber,
)
from kumiki.rule import (
    V2, V3, Numeric, Transform, create_v2, create_v3, inches, radians, scalar,
)
from kumiki.ticket import BoardTicket
from kumiki.construction import (
    ButtJointTimberArrangement,
    ButtJointBoardArrangement,
    DoubleButtJointTimberArrangement,
    SpliceJointTimberArrangement,
    CornerJointTimberArrangement,
    TriCornerArrangement,
    CrossJointTimberArrangement,
    BraceJointTimberArrangement,
)


# Standard dimensions for canonical example joints: 4" x 5" x 4'
_CANONICAL_EXAMPLE_TIMBER_WIDTH = inches(4)    # X dimension (inches)
_CANONICAL_EXAMPLE_TIMBER_HEIGHT = inches(5)   # Y dimension (inches)
_CANONICAL_EXAMPLE_TIMBER_LENGTH = inches(48)  # 4 feet = 48 inches
_CANONICAL_EXAMPLE_TIMBER_SIZE = create_v2(_CANONICAL_EXAMPLE_TIMBER_WIDTH, _CANONICAL_EXAMPLE_TIMBER_HEIGHT)


CanonicalSquareRoughHalfSizes = Tuple[Numeric, Numeric, Numeric, Numeric]
CanonicalExampleTimber = Timber | MeshTimber | RoundTimber | RegularPolygonTimber


@dataclass(frozen=True)
class PerfectTimberConfig:
    pass


@dataclass(frozen=True)
class RoundTimberConfig:
    diameter: Numeric


@dataclass(frozen=True)
class RoughTimberConfig:
    half_sizes: CanonicalSquareRoughHalfSizes


CanonicalExampleTimberConfig = PerfectTimberConfig | RoundTimberConfig | RoughTimberConfig


def _resolve_canonical_timber_dimensions(
    timber_size: Optional[V2],
    timber_length: Optional[Numeric],
) -> Tuple[V2, Numeric]:
    resolved_size = timber_size if timber_size is not None else _CANONICAL_EXAMPLE_TIMBER_SIZE
    resolved_length = timber_length if timber_length is not None else _CANONICAL_EXAMPLE_TIMBER_LENGTH
    return resolved_size, resolved_length


def _resolve_canonical_timber_config(
    timber_config: Optional[CanonicalExampleTimberConfig],
) -> CanonicalExampleTimberConfig:
    return timber_config if timber_config is not None else PerfectTimberConfig()


def _create_configurable_example_timber(
    *,
    length: Numeric,
    size: V2,
    bottom_position: V3,
    length_direction: V3,
    width_direction: V3,
    ticket: str,
    timber_config: CanonicalExampleTimberConfig,
) -> CanonicalExampleTimber:
    base_timber = create_timber(
        length=length,
        size=size,
        bottom_position=bottom_position,
        length_direction=length_direction,
        width_direction=width_direction,
        ticket=ticket,
    )

    if isinstance(timber_config, PerfectTimberConfig):
        return base_timber

    if isinstance(timber_config, RoughTimberConfig):
        right_half, left_half, front_half, back_half = timber_config.half_sizes
        return Timber(
            length=length,
            size=size,
            transform=base_timber.transform,
            ticket=base_timber.ticket,
            rough_half_sizes=(create_v2(right_half, left_half), create_v2(front_half, back_half)),
        )

    if isinstance(timber_config, RoundTimberConfig):
        return RoundTimber(
            length=length,
            size=size,
            transform=base_timber.transform,
            ticket=base_timber.ticket,
            diameter=timber_config.diameter,
        )

    raise ValueError(f"Unsupported timber config '{timber_config}'")


def create_canonical_example_butt_joint_timbers(
    position: Optional[V3] = None,
    timber_size: Optional[V2] = None,
    timber_length: Optional[Numeric] = None,
    timber_config: Optional[CanonicalExampleTimberConfig] = None,
) -> ButtJointTimberArrangement:
    """
    Create a canonical butt joint timber arrangement. 
    All canonical example joints are 4"x5"x4' timbers.
    The receiving timber is in the X axis direction with its center point at the position.
    The butt timber is in the Y axis direction with its center point at the position.
    Both timbers have their RIGHT face pointing in the +Z direction.
    
    Args:
        position: Center position of the joint. Defaults to origin.
    """
    if position is None:
        position = create_v3(scalar(0), scalar(0), scalar(0))
    resolved_size, resolved_length = _resolve_canonical_timber_dimensions(timber_size, timber_length)
    resolved_timber_config = _resolve_canonical_timber_config(timber_config)
    
    # Receiving timber: runs along X axis, center at position
    # Center at position means bottom_position is at position - length/2 in length direction
    receiving_bottom = position + create_v3(-resolved_length / scalar(2), scalar(0), scalar(0))
    receiving_timber = _create_configurable_example_timber(
        length=resolved_length,
        size=resolved_size,
        bottom_position=receiving_bottom,
        length_direction=create_v3(scalar(1), scalar(0), scalar(0)),  # +X direction
        width_direction=create_v3(scalar(0), scalar(0), scalar(1)),   # RIGHT face points in +Z
        ticket="receiving_timber",
        timber_config=resolved_timber_config,
    )
    
    # Butt timber: runs along Y axis, center at position
    # The butt timber's top end meets the receiving timber
    butt_bottom = position + create_v3(scalar(0), -resolved_length / scalar(2), scalar(0))
    butt_timber = _create_configurable_example_timber(
        length=resolved_length,
        size=resolved_size,
        bottom_position=butt_bottom,
        length_direction=create_v3(scalar(0), scalar(1), scalar(0)),  # +Y direction
        width_direction=create_v3(scalar(0), scalar(0), scalar(1)),   # RIGHT face points in +Z
        ticket="butt_timber",
        timber_config=resolved_timber_config,
    )
    
    return ButtJointTimberArrangement(
        butt_timber=butt_timber,
        receiving_timber=receiving_timber,
        butt_timber_end=TimberEnd.TOP,
        front_face_on_butt_timber=TimberLongFace.RIGHT
    )


def create_canonical_example_splice_joint_timbers(
    position: Optional[V3] = None,
    timber_size: Optional[V2] = None,
    timber_length: Optional[Numeric] = None,
    timber_config: Optional[CanonicalExampleTimberConfig] = None,
) -> SpliceJointTimberArrangement:
    """
    Create a canonical splice joint timber arrangement. 
    All canonical example joints are 4"x5"x4' timbers.
    timber1 is to the left of the position and timber2 is to the right of the position.
    both timbers have their centerlines intersecting the position.
    both timbers have their RIGHT face pointing in the +Z direction.
    
    Args:
        position: Center position of the joint. Defaults to origin.
    """
    if position is None:
        position = create_v3(scalar(0), scalar(0), scalar(0))
    resolved_size, resolved_length = _resolve_canonical_timber_dimensions(timber_size, timber_length)
    resolved_timber_config = _resolve_canonical_timber_config(timber_config)
    
    # timber1: to the left of position (runs in +X direction from left)
    # Centerline intersects position means the TOP end is at position
    timber1_bottom = position + create_v3(-resolved_length, scalar(0), scalar(0))
    timber1 = _create_configurable_example_timber(
        length=resolved_length,
        size=resolved_size,
        bottom_position=timber1_bottom,
        length_direction=create_v3(scalar(1), scalar(0), scalar(0)),  # +X direction
        width_direction=create_v3(scalar(0), scalar(0), scalar(1)),   # RIGHT face points in +Z
        ticket="timber1",
        timber_config=resolved_timber_config,
    )
    
    # timber2: to the right of position (runs in +X direction from position)
    # Centerline intersects position means the BOTTOM end is at position
    timber2_bottom = position
    timber2 = _create_configurable_example_timber(
        length=resolved_length,
        size=resolved_size,
        bottom_position=timber2_bottom,
        length_direction=create_v3(scalar(1), scalar(0), scalar(0)),  # +X direction
        width_direction=create_v3(scalar(0), scalar(0), scalar(1)),   # RIGHT face points in +Z
        ticket="timber2",
        timber_config=resolved_timber_config,
    )
    
    return SpliceJointTimberArrangement(
        timber1=timber1,
        timber2=timber2,
        timber1_end=TimberEnd.TOP,
        timber2_end=TimberEnd.BOTTOM,
        front_face_on_timber1=TimberLongFace.RIGHT
    )


def create_canonical_example_tri_corner_timbers() -> TriCornerArrangement:
    """Place a post below two horizontal rails with their common outside corner at the origin."""
    side = inches(4)
    axes = (create_v3(0, 0, -1), create_v3(0, 1, 0), create_v3(1, 0, 0))

    def member(axis: int) -> Timber:
        width = axes[(axis + 1) % 3]
        height = axes[(axis + 2) % 3]
        return create_timber(length=inches(12), size=create_v2(side, side),
                             bottom_position=(width + height) * (side / 2),
                             length_direction=axes[axis], width_direction=width,
                             ticket=f"timber{axis + 1}")

    return TriCornerArrangement(member(0), member(1), member(2),
                                TimberEnd.BOTTOM, TimberEnd.BOTTOM, TimberEnd.BOTTOM)


def create_canonical_example_leg_and_apron_tri_corner_timbers() -> TriCornerArrangement:
    """Place a 3" square leg below two 1-1/4" x 3" aprons, flush outside, with their common outside corner at the origin."""
    leg_side, thickness, height = inches(3), inches(5, 4), inches(3)
    down, along_y, along_x = create_v3(0, 0, -1), create_v3(0, 1, 0), create_v3(1, 0, 0)

    def member(axis: V3, width: V3, height_direction: V3, size: V2, ticket: str) -> Timber:
        return create_timber(length=inches(8), size=size,
                             bottom_position=width * (size[0] / 2) + height_direction * (size[1] / 2),
                             length_direction=axis, width_direction=width, ticket=ticket)

    return TriCornerArrangement(member(down, along_y, along_x, create_v2(leg_side, leg_side), "timber1"),
                                member(along_y, along_x, down, create_v2(thickness, height), "timber2"),
                                member(along_x, down, along_y, create_v2(height, thickness), "timber3"),
                                TimberEnd.BOTTOM, TimberEnd.BOTTOM, TimberEnd.BOTTOM)


def create_canonical_example_orthogonal_double_butt_joint_timbers() -> DoubleButtJointTimberArrangement:
    """Place a 3" square leg along Z with two 1-1/2" x 2-1/2" rails entering it along +X and +Y.

    Each rail's outside face is flush with the leg's, and both rails are centered on the origin's height.
    """
    leg_side, thickness, height, length = inches(3), inches(3, 2), inches(5, 2), inches(10)
    up, along_x, along_y = create_v3(0, 0, 1), create_v3(1, 0, 0), create_v3(0, 1, 0)
    leg = create_timber(length=length, size=create_v2(leg_side, leg_side),
                        bottom_position=create_v3(leg_side / 2, leg_side / 2, -length / 2),
                        length_direction=up, width_direction=along_x, ticket="receiving_timber")

    def rail(axis: V3, across: V3, ticket: str) -> Timber:
        return create_timber(length=length, size=create_v2(thickness, height),
                             bottom_position=axis * (leg_side + length) + across * (thickness / 2),
                             length_direction=-axis, width_direction=across, ticket=ticket)

    return DoubleButtJointTimberArrangement(
        butt_timber_1=rail(along_x, along_y, "butt_timber_1"), butt_timber_2=rail(along_y, along_x, "butt_timber_2"),
        receiving_timber=leg, butt_timber_1_end=TimberEnd.TOP, butt_timber_2_end=TimberEnd.TOP)


def create_canonical_example_corner_joint_timbers(
    corner_angle: Optional[Numeric] = None,
    position: Optional[V3] = None,
    timber_size: Optional[V2] = None,
    timber_length: Optional[Numeric] = None,
    timber_config: Optional[CanonicalExampleTimberConfig] = None,
) -> CornerJointTimberArrangement:
    """
    Create a canonical corner joint timber arrangement at an angle.
    All canonical example joints are 4"x5"x4' timbers.
    timber1 points in the +Y direction and has its bottom point at the position.
    timber2 has its bottom point at the position and is rotated CLOCKWISE around the +Z axis by the given angle (that is to say +90deg would be pointing in the +X direction)
    both timbers have their RIGHT face pointing in the +Z direction.
    
    Args:
        corner_angle: Angle in radians for timber2 rotation. Defaults to pi/2 (90 degrees).
        position: Bottom position where timbers meet. Defaults to origin.
    """
    from .rule import sin, cos, pi
    
    # Default to 90 degrees (pi/2 radians)
    if corner_angle is None:
        corner_angle = radians(pi / scalar(2))
    
    if position is None:
        position = create_v3(scalar(0), scalar(0), scalar(0))
    resolved_size, resolved_length = _resolve_canonical_timber_dimensions(timber_size, timber_length)
    resolved_timber_config = _resolve_canonical_timber_config(timber_config)
    
    # timber1: points in +Y direction, bottom at position
    timber1 = _create_configurable_example_timber(
        length=resolved_length,
        size=resolved_size,
        bottom_position=position,
        length_direction=create_v3(scalar(0), scalar(1), scalar(0)),  # +Y direction
        width_direction=create_v3(scalar(0), scalar(0), scalar(1)),   # RIGHT face points in +Z
        ticket="timber1",
        timber_config=resolved_timber_config,
    )
    
    # timber2: rotated CLOCKWISE around +Z axis by corner_angle from +Y direction
    # Clockwise rotation by angle θ: (0,1,0) -> (sin(θ), cos(θ), 0)
    # At θ=90°: sin(90°)=1, cos(90°)=0 -> (1, 0, 0) = +X direction ✓
    timber2_length_direction = create_v3(sin(corner_angle), cos(corner_angle), scalar(0))
    timber2 = _create_configurable_example_timber(
        length=resolved_length,
        size=resolved_size,
        bottom_position=position,
        length_direction=timber2_length_direction,
        width_direction=create_v3(scalar(0), scalar(0), scalar(1)),   # RIGHT face points in +Z
        ticket="timber2",
        timber_config=resolved_timber_config,
    )
    
    return CornerJointTimberArrangement(
        timber1=timber1,
        timber2=timber2,
        timber1_end=TimberEnd.BOTTOM,
        timber2_end=TimberEnd.BOTTOM,
        front_face_on_timber1=TimberLongFace.RIGHT
    )


def create_canonical_example_right_angle_corner_joint_timbers(
    position: Optional[V3] = None,
    timber_size: Optional[V2] = None,
    timber_length: Optional[Numeric] = None,
    timber_config: Optional[CanonicalExampleTimberConfig] = None,
) -> CornerJointTimberArrangement:
    """
    Create a canonical corner joint timber arrangement at a right angle (90 degrees).
    All canonical example joints are 4"x5"x4' timbers.
    timber1 points in the +Y direction and has its bottom point at the position.
    timber2 points in the +X direction and has its bottom point at the position.
    both timbers have their RIGHT face pointing in the +Z direction.
    
    Args:
        position: Bottom position where timbers meet. Defaults to origin.
    """
    from .rule import pi
    return create_canonical_example_corner_joint_timbers(
        corner_angle=radians(pi / scalar(2)),
        position=position,
        timber_size=timber_size,
        timber_length=timber_length,
        timber_config=timber_config,
    )


def create_canonical_example_cross_joint_timbers(
    lateral_offset: Numeric = scalar(0),
    position: Optional[V3] = None,
    timber_size: Optional[V2] = None,
    timber_length: Optional[Numeric] = None,
    timber_config: Optional[CanonicalExampleTimberConfig] = None,
) -> CrossJointTimberArrangement:
    """
    Create a canonical cross joint timber arrangement.
    All canonical example joints are 4"x5"x4' timbers.
    timber1 points in the +X direction and has its centerpoint at the position.
    timber2 points in the +Y direction and has its centerpoint at the position + lateral_offset in the +Z direction.
    both timbers have their RIGHT face pointing in the +Z direction.
    
    Args:
        lateral_offset: Vertical offset for timber2 in +Z direction. Defaults to 0.
        position: Center position of the joint. Defaults to origin.
    """
    if position is None:
        position = create_v3(scalar(0), scalar(0), scalar(0))
    resolved_size, resolved_length = _resolve_canonical_timber_dimensions(timber_size, timber_length)
    resolved_timber_config = _resolve_canonical_timber_config(timber_config)
    
    # timber1: points in +X direction, centerpoint at position
    # If centerpoint is at position and length is L, bottom is at position + (-L/2, 0, 0)
    timber1_bottom = position + create_v3(-resolved_length / scalar(2), scalar(0), scalar(0))
    timber1 = _create_configurable_example_timber(
        length=resolved_length,
        size=resolved_size,
        bottom_position=timber1_bottom,
        length_direction=create_v3(scalar(1), scalar(0), scalar(0)),  # +X direction
        width_direction=create_v3(scalar(0), scalar(0), scalar(1)),   # RIGHT face points in +Z
        ticket="timber1",
        timber_config=resolved_timber_config,
    )
    
    # timber2: points in +Y direction, centerpoint at position + (0, 0, lateral_offset)
    # If centerpoint is at position + (0, 0, lateral_offset) and length is L, bottom is at position + (0, -L/2, lateral_offset)
    timber2_bottom = position + create_v3(scalar(0), -resolved_length / scalar(2), lateral_offset)
    timber2 = _create_configurable_example_timber(
        length=resolved_length,
        size=resolved_size,
        bottom_position=timber2_bottom,
        length_direction=create_v3(scalar(0), scalar(1), scalar(0)),  # +Y direction
        width_direction=create_v3(scalar(0), scalar(0), scalar(1)),   # RIGHT face points in +Z
        ticket="timber2",
        timber_config=resolved_timber_config,
    )
    
    return CrossJointTimberArrangement(
        timber1=timber1,
        timber2=timber2
    )


def create_canonical_example_brace_joint_timbers(
    position: Optional[V3] = None,
    timber_size: Optional[V2] = None,
    timber_length: Optional[Numeric] = None,
    timber_config: Optional[CanonicalExampleTimberConfig] = None,
) -> BraceJointTimberArrangement:
    """
    Create a canonical brace joint timber arrangement.
    All canonical example joints are 4"x5"x4' timbers.
    
    Creates a corner joint (two 90-degree timbers) plus a third brace timber
    that connects the midpoints of the two corner timbers.
    
    timber1 points in the +Y direction and has its bottom point at the position.
    timber2 points in the +X direction and has its bottom point at the position.
    Both timbers have their RIGHT face pointing in the +Z direction.
    
    The brace timber connects the midpoints of timber1 and timber2,
    running diagonally from timber1's midpoint to timber2's midpoint.
    The brace timber is aligned in the same plane as the corner timbers
    (RIGHT face pointing in +Z direction).
    
    Args:
        position: Bottom position where corner timbers meet. Defaults to origin.
    """
    from .rule import sqrt
    
    if position is None:
        position = create_v3(scalar(0), scalar(0), scalar(0))
    resolved_size, resolved_length = _resolve_canonical_timber_dimensions(timber_size, timber_length)
    resolved_timber_config = _resolve_canonical_timber_config(timber_config)
    
    # Create the two corner timbers (same as right angle corner joint)
    corner_arrangement = create_canonical_example_right_angle_corner_joint_timbers(
        position=position,
        timber_size=resolved_size,
        timber_length=resolved_length,
        timber_config=resolved_timber_config,
    )
    timber1 = corner_arrangement.timber1
    timber2 = corner_arrangement.timber2
    
    # Calculate midpoints of timber1 and timber2
    # timber1 midpoint: position + (length/2) * (0, 1, 0) = position + (0, length/2, 0)
    timber1_midpoint = position + create_v3(
        scalar(0),
        resolved_length / scalar(2),
        scalar(0)
    )
    
    # timber2 midpoint: position + (length/2) * (1, 0, 0) = position + (length/2, 0, 0)
    timber2_midpoint = position + create_v3(
        resolved_length / scalar(2),
        scalar(0),
        scalar(0)
    )
    
    # Calculate brace direction (from timber1 midpoint to timber2 midpoint)
    brace_direction_vector = timber2_midpoint - timber1_midpoint
    # Normalize the direction
    brace_length_direction = safe_normalize_vector(brace_direction_vector)
    
    # Calculate the length of the brace (distance between midpoints)
    # Distance = sqrt((length/2)^2 + (length/2)^2) = length / sqrt(2)
    brace_length = resolved_length / sqrt(scalar(2))
    
    # Create the brace timber
    # Bottom position is at timber1's midpoint
    # Length direction points from timber1 midpoint to timber2 midpoint
    # RIGHT face points in +Z direction (same plane as corner timbers)
    brace_timber = _create_configurable_example_timber(
        length=brace_length,
        size=resolved_size,
        bottom_position=timber1_midpoint,
        length_direction=brace_length_direction,
        width_direction=create_v3(scalar(0), scalar(0), scalar(1)),  # RIGHT face points in +Z
        ticket="brace_timber",
        timber_config=resolved_timber_config,
    )
    
    return BraceJointTimberArrangement(
        timber1=timber1,
        timber2=timber2,
        brace_timber=brace_timber,
        timber1_end=corner_arrangement.timber1_end,
        timber2_end=corner_arrangement.timber2_end,
        front_face_on_timber1=corner_arrangement.front_face_on_timber1
    )


def create_canonical_example_opposing_double_butt_joint_timbers(
    position: Optional[V3] = None,
    timber_size: Optional[V2] = None,
    timber_length: Optional[Numeric] = None,
    timber_config: Optional[CanonicalExampleTimberConfig] = None,
) -> DoubleButtJointTimberArrangement:
    """
    Create a canonical opposing double butt joint timber arrangement.
    All canonical example joints are 4"x5"x4' timbers.
    The receiving timber (post) runs along the X axis with its center at the position.
    butt_timber_1 runs along +Y with its TOP end meeting the post center.
    butt_timber_2 runs along -Y with its TOP end meeting the post center (antiparallel).
    All timbers have their RIGHT face pointing in the +Z direction.

    Args:
        position: Center position of the joint. Defaults to origin.
    """
    if position is None:
        position = create_v3(scalar(0), scalar(0), scalar(0))
    resolved_size, resolved_length = _resolve_canonical_timber_dimensions(timber_size, timber_length)
    resolved_timber_config = _resolve_canonical_timber_config(timber_config)

    # Receiving timber (post): runs along X axis, center at position
    receiving_bottom = position + create_v3(-resolved_length / scalar(2), scalar(0), scalar(0))
    receiving_timber = _create_configurable_example_timber(
        length=resolved_length,
        size=resolved_size,
        bottom_position=receiving_bottom,
        length_direction=create_v3(scalar(1), scalar(0), scalar(0)),
        width_direction=create_v3(scalar(0), scalar(0), scalar(1)),
        ticket="receiving_timber",
        timber_config=resolved_timber_config,
    )

    # butt_timber_1: runs along +Y, TOP end meets post center
    butt1_bottom = position + create_v3(scalar(0), -resolved_length / scalar(2), scalar(0))
    butt_timber_1 = _create_configurable_example_timber(
        length=resolved_length,
        size=resolved_size,
        bottom_position=butt1_bottom,
        length_direction=create_v3(scalar(0), scalar(1), scalar(0)),
        width_direction=create_v3(scalar(0), scalar(0), scalar(1)),
        ticket="butt_timber_1",
        timber_config=resolved_timber_config,
    )

    # butt_timber_2: runs along -Y, TOP end meets post center (antiparallel to butt_timber_1)
    butt2_bottom = position + create_v3(scalar(0), resolved_length / scalar(2), scalar(0))
    butt_timber_2 = _create_configurable_example_timber(
        length=resolved_length,
        size=resolved_size,
        bottom_position=butt2_bottom,
        length_direction=create_v3(scalar(0), scalar(-1), scalar(0)),
        width_direction=create_v3(scalar(0), scalar(0), scalar(1)),
        ticket="butt_timber_2",
        timber_config=resolved_timber_config,
    )

    return DoubleButtJointTimberArrangement(
        butt_timber_1=butt_timber_1,
        butt_timber_2=butt_timber_2,
        receiving_timber=receiving_timber,
        butt_timber_1_end=TimberEnd.TOP,
        butt_timber_2_end=TimberEnd.TOP,
        front_face_on_butt_timber_1=TimberLongFace.RIGHT,
    )


# ============================================================================
# Canonical example board arrangements
# ============================================================================

# Standard dimensions for canonical example board joints: 1" x 6" x 1' boards
# (1" thick, 6" wide, 12" long -- a standard "1x6" board).
_CANONICAL_EXAMPLE_BOARD_WIDTH = inches(6)      # X dimension (inches)
_CANONICAL_EXAMPLE_BOARD_THICKNESS = inches(1)  # Y dimension (inches)
_CANONICAL_EXAMPLE_BOARD_LENGTH = inches(12)    # 1 foot
_CANONICAL_EXAMPLE_BOARD_SIZE = create_v2(_CANONICAL_EXAMPLE_BOARD_WIDTH, _CANONICAL_EXAMPLE_BOARD_THICKNESS)


def _resolve_canonical_board_dimensions(
    board_size: Optional[V2],
    board_length: Optional[Numeric],
) -> Tuple[V2, Numeric]:
    resolved_size = board_size if board_size is not None else _CANONICAL_EXAMPLE_BOARD_SIZE
    resolved_length = board_length if board_length is not None else _CANONICAL_EXAMPLE_BOARD_LENGTH
    return resolved_size, resolved_length


def _create_example_board(
    *,
    length: Numeric,
    size: V2,
    bottom_position: V3,
    length_direction: V3,
    width_direction: V3,
    ticket: str,
) -> Board:
    orientation = compute_timber_orientation(length_direction, width_direction)
    return Board(
        length=length,
        size=size,
        transform=Transform(position=bottom_position, orientation=orientation),
        ticket=BoardTicket(path=ticket),
    )


def create_canonical_example_board_butt_joint_boards_side_to_face(
    position: Optional[V3] = None,
    board_size: Optional[V2] = None,
    board_length: Optional[Numeric] = None,
) -> ButtJointBoardArrangement:
    """
    Create a canonical board butt joint arrangement where butt_timber's RIGHT
    face (a side/edge face, running its thickness x length) butts into
    receiving_timber's FRONT face (a broad face, running its width x length).

    All canonical example board joints are 1"x6"x1' boards (1" thick, 6" wide,
    12" long).

    receiving_timber has identity orientation: length runs along +Z, width
    along +X, so its FRONT face points in the +Y direction.
    butt_timber's length runs along +X, its RIGHT face points in the -Y
    direction (directly into receiving_timber's FRONT face), and its TOP end
    (front_face_on_butt_timber) points in the +Z direction.
    Both boards' centerlines cross at position.

    Args:
        position: Center position of the joint. Defaults to origin.
        board_size: Optional (width, thickness) override. Defaults to 6"x1".
        board_length: Optional length override. Defaults to 12".
    """
    if position is None:
        position = create_v3(scalar(0), scalar(0), scalar(0))
    resolved_size, resolved_length = _resolve_canonical_board_dimensions(board_size, board_length)

    # receiving_timber: identity orientation, length along +Z, center at position.
    receiving_bottom = position + create_v3(scalar(0), scalar(0), -resolved_length / scalar(2))
    receiving_timber = _create_example_board(
        length=resolved_length,
        size=resolved_size,
        bottom_position=receiving_bottom,
        length_direction=create_v3(scalar(0), scalar(0), scalar(1)),
        width_direction=create_v3(scalar(1), scalar(0), scalar(0)),
        ticket="receiving_timber",
    )

    # butt_timber: length along +X, RIGHT face (width axis) points -Y directly
    # into receiving_timber's FRONT face; center at position.
    butt_bottom = position + create_v3(-resolved_length / scalar(2), scalar(0), scalar(0))
    butt_timber = _create_example_board(
        length=resolved_length,
        size=resolved_size,
        bottom_position=butt_bottom,
        length_direction=create_v3(scalar(1), scalar(0), scalar(0)),
        width_direction=create_v3(scalar(0), scalar(-1), scalar(0)),
        ticket="butt_timber",
    )

    return ButtJointBoardArrangement(
        butt_timber=butt_timber,
        receiving_timber=receiving_timber,
        butt_timber_face=TimberFace.RIGHT,
        front_face_on_butt_timber=TimberFace.TOP,
    )


def create_canonical_example_board_butt_joint_boards_end_to_face(
    position: Optional[V3] = None,
    board_size: Optional[V2] = None,
    board_length: Optional[Numeric] = None,
) -> ButtJointBoardArrangement:
    """
    Create a canonical board butt joint arrangement where butt_timber's TOP
    end (the classic shelf-end-into-case-side configuration) butts into
    receiving_timber's FRONT face (a broad face, running its width x length).

    All canonical example board joints are 1"x6"x1' boards (1" thick, 6" wide,
    12" long).

    receiving_timber has identity orientation: length runs along +Z, width
    along +X, so its FRONT face points in the +Y direction.
    butt_timber's length runs along -Y so its TOP end points directly into
    receiving_timber's FRONT face, and its RIGHT face (front_face_on_butt_timber)
    points in the +Z direction.
    Both boards' centerlines cross at position.

    Args:
        position: Center position of the joint. Defaults to origin.
        board_size: Optional (width, thickness) override. Defaults to 6"x1".
        board_length: Optional length override. Defaults to 12".
    """
    if position is None:
        position = create_v3(scalar(0), scalar(0), scalar(0))
    resolved_size, resolved_length = _resolve_canonical_board_dimensions(board_size, board_length)

    # receiving_timber: identity orientation, length along +Z, center at position.
    receiving_bottom = position + create_v3(scalar(0), scalar(0), -resolved_length / scalar(2))
    receiving_timber = _create_example_board(
        length=resolved_length,
        size=resolved_size,
        bottom_position=receiving_bottom,
        length_direction=create_v3(scalar(0), scalar(0), scalar(1)),
        width_direction=create_v3(scalar(1), scalar(0), scalar(0)),
        ticket="receiving_timber",
    )

    # butt_timber: length along -Y so its TOP end points directly into
    # receiving_timber's FRONT face; center at position.
    butt_bottom = position + create_v3(scalar(0), resolved_length / scalar(2), scalar(0))
    butt_timber = _create_example_board(
        length=resolved_length,
        size=resolved_size,
        bottom_position=butt_bottom,
        length_direction=create_v3(scalar(0), scalar(-1), scalar(0)),
        width_direction=create_v3(scalar(0), scalar(0), scalar(1)),
        ticket="butt_timber",
    )

    return ButtJointBoardArrangement(
        butt_timber=butt_timber,
        receiving_timber=receiving_timber,
        butt_timber_face=TimberFace.TOP,
        front_face_on_butt_timber=TimberFace.RIGHT,
    )


# ---------------------------------------------------------------------------
# Parameters the patterns share
# ---------------------------------------------------------------------------

# "Show this joint cut on round stock" is the same question asked of a dozen
# different joints, so it is declared once rather than a dozen times.
ROUND_STOCK = kiwari(
    round_timbers=kiwari.flag(False, about="Cut the joint on round stock instead of square"),
)
