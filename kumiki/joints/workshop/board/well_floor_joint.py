"""
Kumiki - Well floor (우물마루 / umulmaru): floor boards with a tongue on each end, held in grooves
in the two timbers they span.
"""

from typing import Dict, List, Optional, Tuple

from kumiki.assembly import Ordering
from kumiki.construction import arrangement_error
from kumiki.csg.cutcsg import CutCSG, CutCSGLabel, RectangularPrism, SolidUnion, adopt_csg
from kumiki.csg.print_clearance import with_print_clearance
from kumiki.rule import (
    Comparison,
    Direction3D,
    Matrix,
    Numeric,
    Orientation,
    Transform,
    V3,
    are_vectors_parallel,
    are_vectors_perpendicular,
    create_v3,
    cross_product,
    safe_compare,
    safe_dot_product,
    safe_equality_test,
    safe_normalize_vector,
    scalar,
)
from kumiki.ticket import BoardTicket
from kumiki.timber import AssemblyFreedom, Board, Cutting, Joint, JointTicket, PerfectTimberWithin, TimberLongFace
from kumiki.timber_shavings import are_timbers_plane_aligned


def _thickness_axis(board: Board, up_global: Direction3D) -> int:
    """Return which of `board`'s size axes (0: local X, 1: local Y) runs along `up_global`."""
    if are_vectors_parallel(board.get_width_direction_global(), up_global):
        return 0
    if are_vectors_parallel(board.get_height_direction_global(), up_global):
        return 1
    raise arrangement_error(
        f"{board.ticket.path} must lie flat between the side timbers: neither of its faces is parallel to their shared plane")


def _plan_corners_global(board: Board, up_global: Direction3D) -> List[V3]:
    """Return the four corners of `board` seen from above, at the middle of its thickness: two at its bottom end, then two at its top end."""
    width_axis = 1 - _thickness_axis(board, up_global)
    width_direction = board.get_width_direction_global() if width_axis == 0 else board.get_height_direction_global()
    half_width = board.size[width_axis] / scalar(2)
    bottom = board.get_bottom_position_global()
    top = bottom + board.get_length_direction_global() * board.length
    return [bottom - width_direction * half_width, bottom + width_direction * half_width,
            top - width_direction * half_width, top + width_direction * half_width]


def _infer_up_global(side_timber_1: PerfectTimberWithin, boards: List[Board]) -> Direction3D:
    """Return the normal of the face of `side_timber_1` the boards sit nearest, taken as the floor's top."""
    board_length = boards[0].get_length_direction_global()
    candidates = [direction for direction in (side_timber_1.get_width_direction_global(), side_timber_1.get_height_direction_global())
                  if are_vectors_perpendicular(direction, board_length)]
    if len(candidates) != 1:
        raise arrangement_error(
            "top_face_on_side_timber1 can't be inferred: the boards must run across side_timber_1, parallel to one pair of its faces")
    up = candidates[0]
    offset = safe_dot_product(boards[0].get_bottom_position_global() - side_timber_1.get_bottom_position_global(), up)
    if safe_equality_test(offset, scalar(0)):
        raise arrangement_error(
            "top_face_on_side_timber1 can't be inferred: the boards are centred on side_timber_1, so set it")
    return up if safe_compare(offset, 0, Comparison.GT) else -up


def cut_practice_well_floor_joint(
    side_timber_1: PerfectTimberWithin,
    side_timber_2: PerfectTimberWithin,
    boards: List[Board],
    groove_width: Numeric,
    groove_depth: Numeric,
    top_face_on_side_timber1: Optional[TimberLongFace] = None,
) -> Joint:
    """
    Cuts a well floor (우물마루 / Umulmaru): boards spanning two side timbers, a tongue on each board
    end held in a groove in each timber, so the boards slide in along the timbers.

    Seen along the side timbers, each board is a 凸: its lower `groove_width` runs on into each
    timber by up to `groove_depth`, and the rest of its thickness stops at the timber's face.

    The first board is the makjang (막장), the last one fitted. It is left uncut and drops in from
    above (막덮장 / makdeopjang): over its width the timbers are cut open from the groove up to
    their top faces. The other boards go in there and slide along the grooves to their places.

    The boards are expected where they will sit, their ends inside the side timbers. The grooves
    are placed from them: the bottom of the groove is the underside of the boards.

    Args:
        side_timber_1: One of the two timbers the boards span. They must be plane aligned.
        side_timber_2: The other.
        boards: The floor boards, the makjang first. Each runs from one side timber to the other,
            and all have the same thickness and lie in one plane. A board's thickness is its size
            across the plane the two side timbers share.
        groove_width: Height of the grooves, which is the thickness of the tongues. Less than the
            boards' thickness.
        groove_depth: How far the grooves go into the side timbers from their faces. No board end
            may reach deeper.
        top_face_on_side_timber1: The face of side_timber_1 that is the top of the floor. None
            takes the face the boards sit nearest.

    Returns:
        Joint with one Cutting per side timber and per board.
    """
    if not boards:
        raise ValueError("boards must not be empty")
    if not safe_compare(groove_width, 0, Comparison.GT):
        raise ValueError(f"groove_width must be positive, got {groove_width}")
    if not safe_compare(groove_depth, 0, Comparison.GT):
        raise ValueError(f"groove_depth must be positive, got {groove_depth}")
    if not are_timbers_plane_aligned(side_timber_1, side_timber_2):
        raise arrangement_error("the side timbers must be plane aligned")

    if top_face_on_side_timber1 is None:
        up_global = _infer_up_global(side_timber_1, boards)
    else:
        up_global = side_timber_1.get_face_direction_global(top_face_on_side_timber1)
    side_timbers = [side_timber_1, side_timber_2]
    for timber in side_timbers:
        if not are_vectors_perpendicular(timber.get_length_direction_global(), up_global) or not any(
                are_vectors_parallel(direction, up_global)
                for direction in (timber.get_width_direction_global(), timber.get_height_direction_global())):
            raise arrangement_error(f"{timber.ticket.path} has no face parallel to the floor's top")

    board_thickness = boards[0].size[_thickness_axis(boards[0], up_global)]
    floor_bottom_height = safe_dot_product(boards[0].get_bottom_position_global(), up_global) - board_thickness / scalar(2)
    for board in boards:
        if not are_vectors_perpendicular(board.get_length_direction_global(), up_global):
            raise arrangement_error(f"{board.ticket.path} must run across the side timbers, in their shared plane")
        thickness = board.size[_thickness_axis(board, up_global)]
        if not safe_equality_test(thickness, board_thickness):
            raise arrangement_error(
                f"all boards must have the same thickness ({board.ticket.path} has {thickness}, {boards[0].ticket.path} has {board_thickness})")
        bottom_height = safe_dot_product(board.get_bottom_position_global(), up_global) - thickness / scalar(2)
        if not safe_equality_test(bottom_height, floor_bottom_height):
            raise arrangement_error(f"{board.ticket.path} is not in one plane with {boards[0].ticket.path}")
    if not safe_compare(board_thickness - groove_width, 0, Comparison.GT):
        raise ValueError(
            f"groove_width ({groove_width}) must be less than the boards' thickness ({board_thickness}), which leaves the tongues their shoulders")

    makjang = boards[0]
    all_corners_global = [corner for board in boards for corner in _plan_corners_global(board, up_global)]
    floor_centre_global = sum(all_corners_global[1:], all_corners_global[0]) / scalar(len(all_corners_global))

    side_negative_csgs: List[CutCSG] = []
    side_freedoms: List[AssemblyFreedom] = []
    board_negative_csgs: Dict[str, List[CutCSG]] = {board.ticket.path: [] for board in boards}

    for timber in side_timbers:
        length_direction = timber.get_length_direction_global()
        to_boards = safe_normalize_vector(cross_product(up_global, length_direction))
        if safe_compare(safe_dot_product(floor_centre_global - timber.get_bottom_position_global(), to_boards), 0, Comparison.LT):
            to_boards = -to_boards
        inner_face = timber.get_closest_oriented_long_face_from_global_direction(to_boards)
        half_width = timber.get_size_in_face_normal_axis(inner_face) / scalar(2)
        half_height = timber.get_size_in_direction_3d(up_global) / scalar(2)

        # On the inner face at the height of the centreline: +X toward the boards, +Z along the timber.
        marking_space = Transform(
            position=timber.get_bottom_position_global() + to_boards * half_width,
            orientation=Orientation.from_z_and_x(length_direction, to_boards),
        )
        up_sign = safe_dot_product(cross_product(length_direction, to_boards), up_global)

        def depth_and_along(point_global: V3) -> Tuple[Numeric, Numeric]:
            """Return how far into the timber from its inner face `point_global` is, and where along the timber."""
            local = marking_space.global_to_local(point_global)
            return -local[0], local[2]

        def box(depths: Tuple[Numeric, Numeric], heights: Tuple[Numeric, Numeric], along: Tuple[Numeric, Numeric],
                label: str) -> CutCSG:
            """Return a box in global space: `depths` into the timber, `heights` above its centreline, `along` its length."""
            prism = RectangularPrism(
                size=Matrix([depths[1] - depths[0], heights[1] - heights[0]]),
                transform=Transform(
                    position=create_v3(-(depths[0] + depths[1]) / scalar(2), up_sign * (heights[0] + heights[1]) / scalar(2), along[0]),
                    orientation=Orientation.identity(),
                ),
                start_distance=scalar(0),
                end_distance=along[1] - along[0],
                label=CutCSGLabel(label),
            )
            return adopt_csg(marking_space, None, prism)

        def end_in_timber(board: Board) -> List[Tuple[Numeric, Numeric]]:
            """Return (depth, along) of the two corners of the end of `board` that is in this timber."""
            corners = [depth_and_along(corner) for corner in _plan_corners_global(board, up_global)]
            bottom_end, top_end = corners[:2], corners[2:]
            end = bottom_end if safe_compare(bottom_end[0][0] + bottom_end[1][0], top_end[0][0] + top_end[1][0], Comparison.GT) else top_end
            for depth, _along in end:
                if not safe_compare(depth, 0, Comparison.GT):
                    raise arrangement_error(f"{board.ticket.path} doesn't reach into {timber.ticket.path}")
                if safe_compare(depth, groove_depth, Comparison.GT):
                    raise arrangement_error(
                        f"{board.ticket.path} reaches {depth} into {timber.ticket.path}, deeper than groove_depth ({groove_depth})")
            return end

        def span_along(board: Board) -> Tuple[Numeric, Numeric]:
            """Return the stretch of this timber's inner face that `board` crosses."""
            corners = [depth_and_along(corner) for corner in _plan_corners_global(board, up_global)]
            crossings = []
            for (depth_a, along_a), (depth_b, along_b) in ((corners[0], corners[2]), (corners[1], corners[3])):
                t = depth_a / (depth_a - depth_b)
                crossings.append(along_a + (along_b - along_a) * t)
            alongs = crossings + [along for _depth, along in end_in_timber(board)]
            return min(alongs), max(alongs)

        spans = [span_along(board) for board in boards]
        floor_span = (min(low for low, _high in spans), max(high for _low, high in spans))
        groove_bottom = safe_dot_product(makjang.get_bottom_position_global() - timber.get_bottom_position_global(), up_global) \
            - board_thickness / scalar(2)
        groove_top = groove_bottom + groove_width
        board_top = groove_bottom + board_thickness
        if not safe_compare(groove_top, half_height, Comparison.LT):
            raise arrangement_error(f"the groove would break through the top of {timber.ticket.path}: lower the boards")
        if safe_compare(groove_bottom, -half_height, Comparison.LT):
            raise arrangement_error(f"the boards sit below {timber.ticket.path}")
        if not safe_compare(groove_depth, half_width * scalar(2), Comparison.LT):
            raise ValueError(f"groove_depth ({groove_depth}) must be less than the width of {timber.ticket.path}")

        groove = box((scalar(0), groove_depth), (groove_bottom, groove_top), floor_span, "groove")
        makjang_opening = box((scalar(0), groove_depth), (groove_top, max(board_top, half_height)), spans[0], "makjang_opening")
        side_negative_csgs.append(adopt_csg(None, timber.transform, SolidUnion(children=[groove, makjang_opening])))
        side_freedoms.append(AssemblyFreedom.translation(-to_boards, freed_after=groove_depth))

        for board, span in zip(boards[1:], spans[1:]):
            shoulder = box((scalar(0), groove_depth), (groove_top, board_top), span, "tongue_shoulder")
            board_negative_csgs[board.ticket.path].append(adopt_csg(None, board.transform, shoulder))

    cuttings: Dict[str, Cutting] = {}
    for timber, negative_csg, freedom in zip(side_timbers, side_negative_csgs, side_freedoms):
        cuttings[timber.ticket.path] = with_print_clearance(Cutting(
            timber=timber,
            negative_csg=negative_csg,
            label=CutCSGLabel("well_floor_groove"),
            assembly_freedom=freedom,
        ))

    slide_direction = side_timber_1.get_length_direction_global()
    makjang_along = safe_dot_product(makjang.get_bottom_position_global(), slide_direction)
    cuttings[makjang.ticket.path] = Cutting(
        timber=makjang,
        negative_csg=None,
        label=CutCSGLabel("makjang"),
        assembly_freedom=AssemblyFreedom.translation(up_global, freed_after=board_thickness - groove_width),
        assembly_ordering=Ordering(0, 0),
    )
    by_distance = sorted(
        boards[1:], key=lambda board: abs(float(safe_dot_product(board.get_bottom_position_global(), slide_direction) - makjang_along)))
    for step, board in enumerate(by_distance, start=1):
        to_makjang = makjang_along - safe_dot_product(board.get_bottom_position_global(), slide_direction)
        cuttings[board.ticket.path] = Cutting(
            timber=board,
            negative_csg=SolidUnion(children=board_negative_csgs[board.ticket.path]),
            label=CutCSGLabel("tongue_waste"),
            # Out the way it went in: along the grooves to the makjang's opening.
            assembly_freedom=AssemblyFreedom.translation(
                slide_direction if safe_compare(to_makjang, 0, Comparison.GT) else -slide_direction, freed_after=abs(to_makjang)),
            assembly_ordering=Ordering(0, step),
        )

    return Joint(cuttings=cuttings, ticket=JointTicket(joint_type="well_floor"))


def make_practice_simple_well_floor(
    side_timber_1: PerfectTimberWithin,
    side_timber_2: PerfectTimberWithin,
    front_timber: PerfectTimberWithin,
    back_timber: PerfectTimberWithin,
    top_face_on_side_timber1: TimberLongFace,
    board_count: int,
    board_depth: Numeric,
    groove_width: Numeric,
    groove_depth: Numeric,
    board_path: str = "floor_board",
) -> Tuple[List[Board], Joint]:
    """
    Makes the boards of a well floor (우물마루 / Umulmaru) and joins them to the side timbers with
    cut_practice_well_floor_joint. "Simple": the last board drops in from above (막덮장 / makdeopjang) and
    the floor is not tapered.

    The boards run square to side_timber_1, fill the space between the front and back timbers,
    and are flush with the top face of side_timber_1. Each is long enough for its tongues to
    reach `groove_depth` into both side timbers. The front and back timbers are not cut.

    Args:
        side_timber_1: One of the two timbers the boards span. They must be plane aligned.
        side_timber_2: The other.
        front_timber: The boards start from this timber's face. The makjang (막장), the last board
            fitted, is the one against it.
        back_timber: The boards reach this timber's face. Both faces must be square to side_timber_1.
        top_face_on_side_timber1: The face of side_timber_1 that is the top of the floor.
        board_count: How many boards. Their width is the space between front and back divided by it.
        board_depth: Thickness of the boards, down from the top face of side_timber_1.
        groove_width: Height of the grooves, which is the thickness of the tongues.
        groove_depth: How far the grooves go into the side timbers.
        board_path: The boards' ticket paths are this, an underscore and a number from 0.

    Returns:
        (the boards, the makjang first; the joint)
    """
    if board_count < 1:
        raise ValueError(f"board_count must be at least 1, got {board_count}")
    up_global = side_timber_1.get_face_direction_global(top_face_on_side_timber1)
    along = side_timber_1.get_length_direction_global()

    def face_along(timber: PerfectTimberWithin, toward: Direction3D, name: str) -> Numeric:
        """Return where along side_timber_1 the face of `timber` looking `toward` is."""
        face = timber.get_closest_oriented_face_from_global_direction(toward)
        if not are_vectors_parallel(timber.get_face_direction_global(face), along):
            raise arrangement_error(f"{name} must have a face square to side_timber_1")
        centre = timber.get_bottom_position_global() + timber.get_length_direction_global() * timber.length / scalar(2)
        return safe_dot_product(centre - side_timber_1.get_bottom_position_global(), along) \
            + safe_dot_product(toward, along) * timber.get_size_in_face_normal_axis(face) / scalar(2)

    front_centre = front_timber.get_bottom_position_global() + front_timber.get_length_direction_global() * front_timber.length / scalar(2)
    back_centre = back_timber.get_bottom_position_global() + back_timber.get_length_direction_global() * back_timber.length / scalar(2)
    front_to_back = along if safe_compare(safe_dot_product(back_centre - front_centre, along), 0, Comparison.GT) else -along
    front_along = face_along(front_timber, front_to_back, "front_timber")
    back_along = face_along(back_timber, -front_to_back, "back_timber")
    board_width = (back_along - front_along) * safe_dot_product(front_to_back, along) / scalar(board_count)
    if not safe_compare(board_width, 0, Comparison.GT):
        raise ValueError("there is no space between front_timber and back_timber")

    # Across the floor from side_timber_1 to side_timber_2, square to side_timber_1.
    across = safe_normalize_vector(cross_product(up_global, along))
    centre_2 = side_timber_2.get_bottom_position_global() + side_timber_2.get_length_direction_global() * side_timber_2.length / scalar(2)
    if safe_compare(safe_dot_product(centre_2 - side_timber_1.get_bottom_position_global(), across), 0, Comparison.LT):
        across = -across
    inner_face_1 = side_timber_1.get_closest_oriented_long_face_from_global_direction(across)
    start_across = side_timber_1.get_size_in_face_normal_axis(inner_face_1) / scalar(2) - groove_depth

    inner_normal_2 = side_timber_2.get_face_direction_global(side_timber_2.get_closest_oriented_long_face_from_global_direction(-across))
    inner_point_2 = side_timber_2.get_bottom_position_global() + inner_normal_2 * side_timber_2.get_size_in_direction_3d(inner_normal_2) / scalar(2)

    def reach_across(at_along: Numeric) -> Numeric:
        """Return how far `across` from side_timber_1's centreline the inner face of side_timber_2 is, at `at_along`."""
        origin = side_timber_1.get_bottom_position_global() + along * at_along
        return safe_dot_product(inner_point_2 - origin, inner_normal_2) / safe_dot_product(across, inner_normal_2)

    top_height = side_timber_1.get_size_in_face_normal_axis(top_face_on_side_timber1) / scalar(2)
    board_orientation = Orientation.from_z_and_x(across, front_to_back)
    step = safe_dot_product(front_to_back, along) * board_width
    boards: List[Board] = []
    for index in range(board_count):
        low = front_along + step * scalar(index)
        high = front_along + step * scalar(index + 1)
        # Where side_timber_2 is not parallel, the corner that goes deepest reaches groove_depth.
        end_across = min(reach_across(low), reach_across(high)) + groove_depth
        position = side_timber_1.get_bottom_position_global() + along * (low + high) / scalar(2) \
            + across * start_across + up_global * (top_height - board_depth / scalar(2))
        boards.append(Board(
            length=end_across - start_across,
            size=Matrix([board_width, board_depth]),
            transform=Transform(position=position, orientation=board_orientation),
            ticket=BoardTicket(path=f"{board_path}_{index}"),
        ))

    joint = cut_practice_well_floor_joint(
        side_timber_1=side_timber_1,
        side_timber_2=side_timber_2,
        boards=boards,
        groove_width=groove_width,
        groove_depth=groove_depth,
        top_face_on_side_timber1=top_face_on_side_timber1,
    )
    return boards, joint


# Aliases for the Korean name
cut_practice_umulmaru_joint = cut_practice_well_floor_joint
make_practice_simple_umulmaru_floor = make_practice_simple_well_floor
