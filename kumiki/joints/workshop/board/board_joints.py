"""
Kumiki - Board joint construction functions
Contains functions for creating joints between boards.
"""

from kumiki.construction import arrangement_check, arrangement_error
from dataclasses import replace
from typing import Dict, List, Tuple, Union, Optional

from kumiki.timber import AssemblyFreedom, Board, FrameWarning, TimberFace, TimberLongFace, Cutting, Joint, JointTicket, Ordering, PerfectTimberWithin
from kumiki.rule import (
    Numeric,
    V3,
    Matrix,
    cos,
    tan,
    scalar,
    create_v2,
    create_v3,
    Comparison,
    safe_compare,
    safe_dot_product,
    safe_normalize_vector,
    safe_equality_test,
)
from kumiki.csg.cutcsg import (
    CutCSGLabel,
    RectangularPrism,
    ConvexPolygonExtrusion,
    SolidUnion,
    Difference,
    Intersection,
    HalfSpace,
    FeatureOverride,
    FeatureProperties,
    adopt_csg,
    measured_against,
    side_key,
)
from kumiki.construction import (
    Transform,
    Orientation,
    ButtJointBoardArrangement,
    PanelBoardArrangement,
    ExtendedTimberArrangement,
)
from kumiki.measuring import locate_face
from kumiki.user_warnings import warn_user
from kumiki.csg.print_clearance import with_print_clearance, with_print_clearance_on_contacts


def cut_tongue_and_groove_joint(
    tongue_board: Board,
    groove_board: Board,
    tongue_depth: Numeric,
    tongue_width: Numeric,
    tongue_center_offset: Numeric = scalar(0),
    groove_extra_depth: Numeric = scalar(0),
) -> Joint:
    """
    Cuts a tongue and groove joint between two boards. The tongue and groove run
    length-wise on the boards with tongue_depth in the X axis and tongue_width
    in the Y axis; hence the tongue and grooves are always on the left/right
    side faces of the board.

    The tongue is centered on the left or right side face of tongue_board and
    the tip of the tongue lines up with that side face.

    The side is determined by the position of the groove board: if the groove
    board is to the left of the tongue board the tongue is cut on the left face
    of the tongue board and the groove is cut on the right face of the groove
    board, and vice versa.

    The groove on the groove board is aligned to the tongue.

    The groove board must overlap the tongue board by at least tongue_depth so
    enough wood is available to cut the groove.

    [![Tongue and groove](../../../assets/joint-drawings/tongue-and-groove.svg)](../../../assets/joint-drawings/tongue-and-groove.svg)

    Args:
        tongue_board: Board with the protruding tongue on one of its side faces.
        groove_board: Board with the recessed groove that receives the tongue.
        tongue_depth: Depth of the tongue in the X direction.
        tongue_width: Width of the tongue in the Y direction.
        tongue_center_offset: Offset of the tongue center along the board Y axis (default 0).
        groove_extra_depth: Extra depth to cut into the groove board beyond tongue_depth.

    Returns:
        Joint with one Cutting per board, both labeled "tongue_and_groove".
    """
    for r in range(3):
        for c in range(3):
            assert safe_equality_test(
                tongue_board.transform.orientation.matrix[r, c],
                groove_board.transform.orientation.matrix[r, c],
            ), "tongue board and groove board must have the same orientation"

    if not safe_compare(tongue_board.size[0] - tongue_board.size[1], 0, Comparison.GT):
        warn_user(
            f"{tongue_board.ticket.path} is thicker than it is wide: is the board "
            "oriented the way you meant?"
        )

    groove_pos_in_tongue_local = tongue_board.transform.global_to_local(
        groove_board.transform.position
    )
    groove_x_in_tongue_local = groove_pos_in_tongue_local[0]
    groove_y_in_tongue_local = groove_pos_in_tongue_local[1]

    tongue_half_width = tongue_board.size[0] / scalar(2)
    tongue_half_thickness = tongue_board.size[1] / scalar(2)
    groove_half_width = groove_board.size[0] / scalar(2)
    groove_half_thickness = groove_board.size[1] / scalar(2)

    if safe_compare(groove_x_in_tongue_local, 0, Comparison.LT):
        side_sign = scalar(-1)
        x_overlap = (groove_x_in_tongue_local + groove_half_width) - (-tongue_half_width)
    else:
        side_sign = scalar(1)
        x_overlap = tongue_half_width - (groove_x_in_tongue_local - groove_half_width)

    if not safe_compare(x_overlap - tongue_depth, 0, Comparison.GE):
        warn_user(
            f"{groove_board.ticket.path} doesn't overlap {tongue_board.ticket.path} by the "
            "tongue's depth, so the groove is not cut to its full depth",
            FrameWarning,
        )

    tongue_y_low = tongue_center_offset - tongue_width / scalar(2)
    tongue_y_high = tongue_center_offset + tongue_width / scalar(2)

    groove_y_low = groove_y_in_tongue_local - groove_half_thickness
    groove_y_high = groove_y_in_tongue_local + groove_half_thickness

    tongue_board_y_low = -tongue_half_thickness
    tongue_board_y_high = tongue_half_thickness

    no_thickness_overlap = (
        safe_compare(groove_y_high - tongue_board_y_low, 0, Comparison.LE)
        or safe_compare(groove_y_low - tongue_board_y_high, 0, Comparison.GE)
    )
    assert not no_thickness_overlap, (
        "groove board does not overlap tongue board at all, cannot cut joint"
    )

    if safe_compare(groove_y_low - tongue_y_low, 0, Comparison.GT) or safe_compare(
        tongue_y_high - groove_y_high, 0, Comparison.GT
    ):
        warn_user(
            f"{groove_board.ticket.path} doesn't cover the whole tongue of "
            f"{tongue_board.ticket.path}, so the groove may be incomplete",
            FrameWarning,
        )

    face_x = side_sign * tongue_half_width
    inside_x = face_x - side_sign * tongue_depth
    ref_x_center = (face_x + inside_x) / scalar(2)
    ref_x_size = tongue_depth

    top_neg_y_low = tongue_y_high
    top_neg_y_high = tongue_board_y_high
    top_neg_y_size = top_neg_y_high - top_neg_y_low
    top_neg_y_center = (top_neg_y_low + top_neg_y_high) / scalar(2)

    top_neg_prism = RectangularPrism(
        size=Matrix([ref_x_size, top_neg_y_size]),
        transform=Transform(
            position=Matrix([ref_x_center, top_neg_y_center, scalar(0)]),
            orientation=Orientation.identity(),
        ),
        start_distance=scalar(0),
        end_distance=tongue_board.length,
        label=CutCSGLabel("tongue_top_remove"),
    )

    bot_neg_y_low = tongue_board_y_low
    bot_neg_y_high = tongue_y_low
    bot_neg_y_size = bot_neg_y_high - bot_neg_y_low
    bot_neg_y_center = (bot_neg_y_low + bot_neg_y_high) / scalar(2)

    bot_neg_prism = RectangularPrism(
        size=Matrix([ref_x_size, bot_neg_y_size]),
        transform=Transform(
            position=Matrix([ref_x_center, bot_neg_y_center, scalar(0)]),
            orientation=Orientation.identity(),
        ),
        start_distance=scalar(0),
        end_distance=tongue_board.length,
        label=CutCSGLabel("tongue_bottom_remove"),
    )

    tongue_neg_csg = SolidUnion(
        children=[top_neg_prism, bot_neg_prism],
        label=CutCSGLabel("tongue_and_groove"),
    )

    tongue_cutting = Cutting(
        timber=tongue_board,
        negative_csg=tongue_neg_csg,
        label=CutCSGLabel("tongue_and_groove"),
    )

    tongue_prism_center_tongue_local = Matrix(
        [ref_x_center, tongue_center_offset, scalar(0)]
    )
    tongue_prism_center_global = tongue_board.transform.local_to_global(
        tongue_prism_center_tongue_local
    )
    tongue_prism_center_groove_local = groove_board.transform.global_to_local(
        tongue_prism_center_global
    )

    groove_x_size = tongue_depth + groove_extra_depth
    groove_x_center = (
        tongue_prism_center_groove_local[0]
        + side_sign * groove_extra_depth / scalar(2)
    )
    groove_y_center = tongue_prism_center_groove_local[1]
    groove_y_size = tongue_width

    groove_prism = RectangularPrism(
        size=Matrix([groove_x_size, groove_y_size]),
        transform=Transform(
            position=Matrix([groove_x_center, groove_y_center, scalar(0)]),
            orientation=Orientation.identity(),
        ),
        start_distance=scalar(0),
        end_distance=groove_board.length,
        label=CutCSGLabel("groove"),
    )

    groove_outer_face_x = -side_sign * groove_half_width
    groove_mouth_x = (
        tongue_prism_center_groove_local[0]
        - side_sign * tongue_depth / scalar(2)
    )
    trim_x_center = (groove_outer_face_x + groove_mouth_x) / scalar(2)
    trim_x_size = side_sign * (groove_mouth_x - groove_outer_face_x)

    trim_prism = RectangularPrism(
        size=Matrix([trim_x_size, groove_board.size[1]]),
        transform=Transform(
            position=Matrix([trim_x_center, scalar(0), scalar(0)]),
            orientation=Orientation.identity(),
        ),
        start_distance=scalar(0),
        end_distance=groove_board.length,
        label=CutCSGLabel("groove_excess_trim"),
    )

    groove_neg_csg = SolidUnion(
        children=[groove_prism, trim_prism],
        label=CutCSGLabel("tongue_and_groove"),
    )

    groove_cutting = Cutting(
        timber=groove_board,
        negative_csg=groove_neg_csg,
        label=CutCSGLabel("tongue_and_groove"),
    )

    groove_local_x_global = groove_board.get_width_direction_global()
    tongue_escape_direction = groove_local_x_global * (-side_sign)
    length_direction_global = tongue_board.get_length_direction_global()
    tongue_cutting = replace(
        tongue_cutting,
        assembly_freedom=AssemblyFreedom.combine(
            AssemblyFreedom.translation(tongue_escape_direction, freed_after=tongue_depth),
            AssemblyFreedom.bidirectional_translation(length_direction_global, freed_after=tongue_board.length),
        ),
    )
    groove_cutting = replace(
        groove_cutting,
        assembly_freedom=AssemblyFreedom.combine(
            AssemblyFreedom.translation(-tongue_escape_direction, freed_after=tongue_depth),
            AssemblyFreedom.bidirectional_translation(length_direction_global, freed_after=groove_board.length),
        ),
    )

    return Joint(
        cuttings={
            tongue_board.ticket.path: tongue_cutting,
            groove_board.ticket.path: with_print_clearance(groove_cutting),
        },
        ticket=JointTicket(joint_type="tongue_and_groove"),
    )


def _panel_bounds_in_first_board_local(board_list: List[Board]) -> Tuple[Tuple[Numeric, Numeric], Tuple[Numeric, Numeric], Tuple[Numeric, Numeric]]:
    """Return the (min, max) of a coplanar panel of boards along the first board's local x (width), y (thickness) and z (length)."""
    ref = board_list[0]
    min_x, max_x = -ref.size[0] / scalar(2), ref.size[0] / scalar(2)
    min_z, max_z = scalar(0), ref.length
    for b in board_list[1:]:
        pos_in_ref_local = ref.transform.global_to_local(b.transform.position)
        min_x = min(min_x, pos_in_ref_local[0] - b.size[0] / scalar(2))
        max_x = max(max_x, pos_in_ref_local[0] + b.size[0] / scalar(2))
        min_z = min(min_z, pos_in_ref_local[2])
        max_z = max(max_z, pos_in_ref_local[2] + b.length)
    return (min_x, max_x), (-ref.size[1] / scalar(2), ref.size[1] / scalar(2)), (min_z, max_z)


def _box_in_first_board_local(min_x: Numeric, max_x: Numeric, min_y: Numeric, max_y: Numeric, min_z: Numeric, max_z: Numeric, label: str) -> RectangularPrism:
    """Return the box between the given bounds, in the first board's local space."""
    return RectangularPrism(
        size=Matrix([max_x - min_x, max_y - min_y]),
        transform=Transform(
            position=Matrix([(min_x + max_x) / scalar(2), (min_y + max_y) / scalar(2), min_z]),
            orientation=Orientation.identity(),
        ),
        start_distance=scalar(0),
        end_distance=max_z - min_z,
        label=CutCSGLabel(label),
    )


def _off_the_panel_edge(ref: Board, timber: PerfectTimberWithin, x_bounds: Tuple[Numeric, Numeric], z_bounds: Tuple[Numeric, Numeric]) -> AssemblyFreedom:
    """Return the freedom of `timber` to pull straight off the panel edge it holds, out of its groove.

    The bounds are the panel's along `ref`'s local x (width) and z (length).
    """
    corners = [
        ref.transform.global_to_local(timber.transform.local_to_global(create_v3(x, y, z)))
        for x in (-timber.size[0] / scalar(2), timber.size[0] / scalar(2))
        for y in (-timber.size[1] / scalar(2), timber.size[1] / scalar(2))
        for z in (scalar(0), timber.length)
    ]
    # Per edge of the panel, how far the timber reaches in past it. The edge it holds is the shallowest.
    reaches = []
    for axis, (low, high), direction in ((0, x_bounds, create_v3(1, 0, 0)), (2, z_bounds, create_v3(0, 0, 1))):
        reaches.append((max(corner[axis] for corner in corners) - low, -direction))
        reaches.append((high - min(corner[axis] for corner in corners), direction))
    depth, outward = min(reaches, key=lambda reach: float(reach[0]))
    return AssemblyFreedom.translation(ref.transform.orientation.matrix * outward, freed_after=max(depth, scalar(0)))


def cut_practice_board_in_grooved_rectangular_frame_joint_on_face_aligned_timbers(
    boards: PanelBoardArrangement,
    frame_timbers: ExtendedTimberArrangement,
) -> Joint:
    """
    fits boards in between the timbers using the board_in_groove_joint

    All timbers must be face aligned and in particluar form a rectangular frame around the boards

    The groove position and depths are based on the boards so the boards are expected to be positioned and sized to where they will fit, in particular no cuts are made on the boards.

    The boards are all expected to be the same thickness and coplanar and form a "rectangle" shape.

    [![Board in a grooved frame](../../../assets/joint-drawings/grooved-frame.svg)](../../../assets/joint-drawings/grooved-frame.svg)

    Args:
        boards: Panel of boards to be fitted into the grooves.
        frame_timbers: The surrounding frame timbers (top/bottom/left/right) that will have grooves cut to receive the board panel's edges. The function will do its best to guess which side the grooves go based on the relative position of the boards and frame timbers.
    """
    arrangement_check(boards.check_parallal_coplanar_and_same_thickness(), boards)

    board_list = boards.boards
    ref = board_list[0]

    arrangement_check(
        ExtendedTimberArrangement(timbers=[ref, *frame_timbers.timbers]).check_face_aligned()
    )

    (min_x, max_x), (min_y, max_y), (min_z, max_z) = _panel_bounds_in_first_board_local(board_list)
    groove_prism_ref_local = _box_in_first_board_local(min_x, max_x, min_y, max_y, min_z, max_z, "board_groove")

    cuttings: Dict[str, Cutting] = {}
    for timber in frame_timbers.timbers:
        groove_in_timber_local = adopt_csg(
            ref.transform, timber.transform, groove_prism_ref_local
        )
        cuttings[timber.ticket.path] = with_print_clearance(Cutting(
            timber=timber,
            negative_csg=groove_in_timber_local,
            label=CutCSGLabel("board_in_grooved_frame"),
            assembly_freedom=_off_the_panel_edge(ref, timber, (min_x, max_x), (min_z, max_z)),
        ))

    for board in board_list:
        cuttings[board.ticket.path] = Cutting(
            timber=board,
            negative_csg=None,
            label=CutCSGLabel("board_in_grooved_frame"),
            # With every frame timber off, the boards only touch.
            assembly_freedom=AssemblyFreedom.bidirectional_translation(ref.get_face_direction_global(TimberLongFace.FRONT), freed_after=ref.size[1]),
            assembly_ordering=Ordering(suborder=1),
        )

    return Joint(
        cuttings=cuttings,
        ticket=JointTicket(joint_type="board_in_grooved_frame"),
    )


def cut_practice_board_in_rebate_joint_on_face_aligned_timbers(
    boards: PanelBoardArrangement,
    frame_timbers: ExtendedTimberArrangement,
) -> Joint:
    """
    Seat a panel of boards in a rebate cut into the timbers around and under it.

    A rebate is an L-shaped cut: a ledge the boards rest on and a wall at their edge, open above, so the boards
    drop in from the top. Each timber loses whatever of it lies in the panel's outline, from the boards' bottom
    face upward: a timber under the panel is lowered by the boards' thickness. The boards are not cut; place and
    size them where they sit, reaching into the timbers by the width of the ledge.

    Args:
        boards: Parallel, coplanar boards of one thickness forming a rectangle. `top_face_on_first_board` is the
            broad face of the first board that faces up, where the boards drop in from.
        frame_timbers: The timbers to rebate, face-aligned with the boards.
    """
    arrangement_check(boards.check_parallal_coplanar_and_same_thickness(), boards)
    arrangement_check(boards.check_top_face_is_a_broad_face(), boards)
    top_face = boards.top_face_on_first_board
    assert top_face is not None

    board_list = boards.boards
    ref = board_list[0]

    arrangement_check(
        ExtendedTimberArrangement(timbers=[ref, *frame_timbers.timbers]).check_face_aligned()
    )

    (min_x, max_x), (min_y, max_y), (min_z, max_z) = _panel_bounds_in_first_board_local(board_list)

    # Open the cut on the top side, past the far corner of every timber.
    top_sign = 1 if top_face is TimberLongFace.FRONT else -1
    for timber in frame_timbers.timbers:
        for x in (-timber.size[0] / scalar(2), timber.size[0] / scalar(2)):
            for y in (-timber.size[1] / scalar(2), timber.size[1] / scalar(2)):
                for z in (scalar(0), timber.length):
                    corner_y = ref.transform.global_to_local(timber.transform.local_to_global(Matrix([x, y, z])))[1]
                    if top_sign > 0:
                        max_y = max(max_y, corner_y)
                    else:
                        min_y = min(min_y, corner_y)

    rebate_prism_ref_local = _box_in_first_board_local(min_x, max_x, min_y, max_y, min_z, max_z, "board_rebate")

    top_direction_global = ref.get_face_direction_global(top_face)
    board_thickness = ref.size[1]

    cuttings: Dict[str, Cutting] = {}
    for timber in frame_timbers.timbers:
        cuttings[timber.ticket.path] = with_print_clearance(Cutting(
            timber=timber,
            negative_csg=adopt_csg(ref.transform, timber.transform, rebate_prism_ref_local),
            label=CutCSGLabel("board_in_rebate"),
            assembly_freedom=AssemblyFreedom.translation(-top_direction_global, freed_after=board_thickness),
        ))

    for board in board_list:
        cuttings[board.ticket.path] = Cutting(
            timber=board,
            negative_csg=None,
            label=CutCSGLabel("board_in_rebate"),
            assembly_freedom=AssemblyFreedom.translation(top_direction_global, freed_after=board_thickness),
        )

    return Joint(
        cuttings=cuttings,
        ticket=JointTicket(joint_type="board_in_rebate"),
    )


def cut_practice_board_in_dado_joint_on_plane_aligned_timbers(
    boards: PanelBoardArrangement,
    dado_timbers: ExtendedTimberArrangement,
    dado_depth: Numeric = scalar(0),
):
    """Cuts boards to fit in dados on dado_timbers. Not implemented yet: calling it raises an AssertionError.

    TODO add extra width and horizontal axis extra depth args to allow for expansion.

    Args:
        boards: A list of boards to be fitted into the dados
        dado_timbers: A list of timbers that will have dados cut to receive the boards. Dados are measured from
            the perfect timber within of the dado timbers!
        dado_depth: The depth of the dados, from the face of each timber's perfect timber within. The boards are
            cut to fit this depth exactly
    """
    assert False, "not implemented yet"
