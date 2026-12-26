"""
Tests that the assembly plans written into example frames still take them apart.
"""

import importlib.util
import warnings
from pathlib import Path

from typing import Optional

import pytest

from kumiki import *
from kumiki.ticket import TimberTicket
from kumiki.timber import solve_frame_assembly
from kumiki_designs import EXAMPLES as DESIGNS

def _frame(path: str, function: str):
    """Build `function` of the frame file at `path`, a path in kumiki-designs' examples."""
    spec = importlib.util.spec_from_file_location("planned_" + Path(path).stem, DESIGNS / path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return getattr(module, function)()


def _assembly_preview_demo() -> Frame:
    """An H-frame like my_cute_frame with a brace butted to one side and a four-stage assembly plan."""
    timber_size = Matrix([mm(90), mm(90)])

    side_length = mm(600)
    side_spacing = mm(500)
    end_inset = mm(100)

    tenon_width_relative_to_joint = mm(80)
    tenon_height_relative_to_joint = mm(40)
    tenon_length = mm(75)
    mortise_depth = tenon_length + mm(6)

    peg_diameter = mm(15)
    peg_draw_bore_offset = mm(2)

    brace_length = mm(250)

    left_side = create_axis_aligned_timber(
        bottom_position=create_v3(-side_spacing / 2, -side_length / 2, scalar(0)),
        length=side_length,
        size=timber_size,
        length_direction=TimberFace.FRONT,
        width_direction=TimberFace.RIGHT,
        ticket="Left Side",
    )
    right_side = create_axis_aligned_timber(
        bottom_position=create_v3(side_spacing / 2, -side_length / 2, scalar(0)),
        length=side_length,
        size=timber_size,
        length_direction=TimberFace.FRONT,
        width_direction=TimberFace.RIGHT,
        ticket="Right Side",
    )

    cross_length = side_spacing
    cross_y_front = side_length / 2 - end_inset
    cross_y_back = -cross_y_front

    back_cross = create_axis_aligned_timber(
        bottom_position=create_v3(-cross_length / 2, cross_y_back, scalar(0)),
        length=cross_length,
        size=timber_size,
        length_direction=TimberFace.RIGHT,
        width_direction=TimberFace.FRONT,
        ticket="Back Cross",
    )
    front_cross = create_axis_aligned_timber(
        bottom_position=create_v3(-cross_length / 2, cross_y_front, scalar(0)),
        length=cross_length,
        size=timber_size,
        length_direction=TimberFace.RIGHT,
        width_direction=TimberFace.FRONT,
        ticket="Front Cross",
    )

    # A short brace butted rigidly onto the outside of the right side; it rides
    # along when the right side is extracted, then pulls off at order 3.
    brace = create_axis_aligned_timber(
        bottom_position=create_v3(side_spacing / 2, scalar(0), scalar(0)),
        length=brace_length,
        size=timber_size,
        length_direction=TimberFace.RIGHT,
        width_direction=TimberFace.FRONT,
        ticket="Brace",
    )

    peg_params = SimplePegParameters(
        shape=PegShape.ROUND,
        peg_positions=[(tenon_length / 2, scalar(0))],
        size=peg_diameter,
        depth=None,
        tenon_hole_offset=peg_draw_bore_offset,
    )

    def mortise_into_side(cross, cross_end, side):
        return cut_mortise_and_tenon_joint_on_face_aligned_timbers(
            arrangement=ButtJointTimberArrangement(
                receiving_timber=side,
                butt_timber=cross,
                butt_timber_end=cross_end,
                front_face_on_butt_timber=TimberLongFace.FRONT,
            ),
            tenon_width_relative_to_joint=tenon_width_relative_to_joint,
            tenon_height_relative_to_joint=tenon_height_relative_to_joint,
            tenon_length=tenon_length,
            mortise_depth=mortise_depth,
            peg_parameters=peg_params,
        )

    joints = [
        mortise_into_side(back_cross, TimberEnd.TOP, right_side),
        mortise_into_side(front_cross, TimberEnd.TOP, right_side),
        mortise_into_side(front_cross, TimberEnd.BOTTOM, left_side),
        cut_plain_butt_joint_on_face_aligned_timbers(
            arrangement=ButtJointTimberArrangement(
                receiving_timber=right_side,
                butt_timber=brace,
                butt_timber_end=TimberEnd.BOTTOM,
                front_face_on_butt_timber=TimberLongFace.FRONT,
            ),
        ),
        mortise_into_side(back_cross, TimberEnd.BOTTOM, left_side),
    ]
    return Frame.from_joints(joints, name="Assembly Preview Demo").with_assembly_beta([
        AssemblyStage("right side", members=AssemblyUnit([right_side, brace])),
        AssemblyStage("front cross", members=front_cross),
        AssemblyStage("back cross", members=back_cross),
        # A butt joint is free at once: the distance is what shows it apart.
        AssemblyStage("brace", members=brace, min_travel=mm(150)),
    ])


def _simple_simultaneous_assembly(k: Optional[Kiwari] = None) -> Frame:
    """A ring of timbers, each tenoned into the next, so none can leave alone."""
    k = kiwari(
        timbers=kiwari.count(4, minimum=3, maximum=16,
                      about="How many timbers go round the cycle"),
        timber_size=kiwari.point2(create_v2(inches(2), inches(2))),
        radius=kiwari.length(inches(13), about="How far out the timbers sit"),
    ).resolve(k)

    n_int = k.count("timbers")

    timber_size = k.v2("timber_size")

    radius = k.length("radius")

    # Angle of each sector
    theta_rad = pi * scalar(2) / n_int
    
    # Distance between successive points A_i and A_{i+1}
    s = scalar(2) * radius * sin(theta_rad / scalar(2))

    # Total length of each timber: we extend it past A_{i+1} by an inset.
    # This ensures there is receiving wood to hold the mortise for timber_{i+1}.
    inset = timber_size[0] * scalar(2)
    length = s + inset

    # Create the timbers
    timbers = []
    for i in range(n_int):
        # Position of A_i (bottom position of timber i)
        angle_i = i * theta_rad
        pos_x = radius * cos(angle_i)
        pos_y = radius * sin(angle_i)
        bottom_position = create_v3(pos_x, pos_y, scalar(0))

        # Direction of timber i (from A_i to A_{i+1})
        # The angle of the vector A_{i+1} - A_i is i * theta_rad + theta_rad / 2 + pi / 2.
        dir_angle = i * theta_rad + theta_rad / scalar(2) + pi / scalar(2)
        length_direction = create_v3(cos(dir_angle), sin(dir_angle), scalar(0))

        # The width direction (local X face) points up (global +Z).
        width_direction = create_v3(scalar(0), scalar(0), scalar(1))

        # Create timber
        timber = create_timber(
            bottom_position=bottom_position,
            length=length,
            size=timber_size,
            length_direction=length_direction,
            width_direction=width_direction,
            ticket=TimberTicket(path=f"Timber {i+1}"),
        )
        timbers.append(timber)

    # Cut the joints
    joints = []
    # Joint configuration:
    # Tenon is at the bottom end of timber_{i+1} (butt timber)
    # Mortise is in timber_i (receiving timber) at distance s along its centerline.
    # Tenon dimensions: standard 1/3 of face width.
    tenon_w = timber_size[0] / scalar(3)
    tenon_h = timber_size[1] * scalar(2, 3)
    tenon_size = create_v2(tenon_w, tenon_h)
    tenon_len = timber_size[1] * scalar(3, 4)
    mortise_d = tenon_len + mm(5)

    for i in range(n_int):
        recv_timber = timbers[i]
        butt_timber = timbers[(i + 1) % n_int]

        # The arrangement
        arrangement = ButtJointTimberArrangement(
            receiving_timber=recv_timber,
            butt_timber=butt_timber,
            butt_timber_end=TimberEnd.BOTTOM,
            front_face_on_butt_timber=TimberLongFace.LEFT,
        )

        # Cut the mortise and tenon joint
        # Note: since the intersection is at distance s along recv_timber,
        # the mortise will be cut automatically at the correct position.
        joint = cut_mortise_and_tenon_joint(
            arrangement=arrangement,
            tenon_size=tenon_size,
            tenon_length=tenon_len,
            mortise_depth=mortise_d,
            mortise_shoulder_distance_from_centerline_or_centerplane = timber_size[0] / scalar(2),
            bore_mortise_perpendicular_to_face = True
        )
        joints.append(joint)

    return Frame.from_joints(joints, name=f"Simple Assembly Test ({n_int}-gon)", kiwari=k).with_assembly_beta()


@pytest.mark.parametrize("build, stages", [
    (lambda: _frame("structures/tinyhouse120.py", "example"), 16),
    (lambda: _assembly_preview_demo(), 4),
], ids=["tinyhouse120", "assembly_preview_demo"])
def test_the_frames_plan_takes_it_apart(build, stages):
    frame = build()
    solution = solve_frame_assembly(frame)
    assert solution is not None and not solution.proposed
    assert [problem.message for problem in solution.problems] == []
    assert len(solution.stages) == stages
    # Every stage moves something, and nothing is left joined.
    assert {step.stage for step in solution.steps} == set(range(stages))
    assert not [warning for warning in solution.warnings if warning.startswith("in no stage")]


def test_the_tiny_house_front_and_back_walls_leave_whole_and_evenly():
    frame = _frame("structures/tinyhouse120.py", "example")
    solution = solve_frame_assembly(frame)
    assert solution is not None
    names = {cut.timber.ticket.kumiki_id: cut.timber.ticket.path for cut in frame.cut_timbers}
    walls = [step for step in solution.steps if step.name == "front and back walls"][-1]
    moved = {names[m.member_key]: (tuple(round(float(x), 6) for x in m.direction), round(float(m.distance), 6))
             for m in walls.movements if m.member_key in names}
    front = {name: move for name, move in moved.items() if name.startswith(("Front", "Mid-Height Front"))}
    back = {name: move for name, move in moved.items() if name.startswith(("Back", "Mid-Height Back"))}
    assert len(front) == 12 and len(back) == 11 and len(moved) == 23
    # Away from each other, by the same distance.
    assert {direction for direction, _ in front.values()} == {(0.0, -1.0, 0.0)}
    assert {direction for direction, _ in back.values()} == {(0.0, 1.0, 0.0)}
    assert len({distance for _, distance in moved.values()}) == 1


def test_the_three_piece_luban_lock_is_unlocked_by_a_turn():
    """Nothing can leave until 'x' turns a quarter about its cylinder, which stays joined."""
    frame = _frame("actually_kumiki/luban_lock_2.py", "example")
    solution = solve_frame_assembly(frame)
    assert solution is not None and not solution.problems and not solution.warnings
    names = {cut.timber.ticket.kumiki_id: cut.timber.ticket.path for cut in frame.cut_timbers}
    done = [[(names[m.member_key], None if m.rotation is None else round(float(m.rotation.angle), 6),
              tuple(round(float(x), 6) for x in m.direction)) for m in step.movements] for step in solution.steps]
    assert done[0] == [("x", 1.570796, (1.0, 0.0, 0.0))]
    assert done[1] == [("y", None, (1.0, 0.0, 0.0))]
    assert len(done) == 3
    # The turn is about the cylinder's own axis.
    turn = solution.steps[0].movements[0].rotation
    assert turn is not None
    assert [round(float(turn.axis_position[i]), 6) for i in (1, 2)] == [-0.00635, 0.00635]


@pytest.mark.parametrize("build, timbers", [
    (lambda: _frame("actually_kumiki/luban_lock_1.py", "example"), 6),
    (lambda: _simple_simultaneous_assembly(), 4),
], ids=["luban_lock_1", "simple_simultaneous_assembly"])
def test_interlocked_pieces_with_no_plan_all_move_out_at_once(build, timbers):
    """No piece can leave while the others stay: the proposed plan moves them all in one step."""
    solution = solve_frame_assembly(build())
    assert solution is not None and solution.proposed and not solution.problems
    assert [len(step.movements) for step in solution.steps] == [timbers]
    assert len({round(float(movement.distance), 6) for movement in solution.steps[0].movements}) == 1


def test_the_stool_comes_apart_in_one_step_at_three_speeds():
    """Seat, legs and stretchers hold each other: they all move at once, each kind its own distance."""
    solution = solve_frame_assembly(_frame("furniture/n_legged_stool.py", "n_legged_stool"))
    assert solution is not None and solution.proposed and not solution.problems and not solution.warnings
    assert [len(step.movements) for step in solution.steps] == [9]
    assert len({round(float(movement.distance), 6) for movement in solution.steps[0].movements}) == 3
    # Its seat is cut round by a joint of one timber, which is nothing to warn about.
    assert any(len(joint.cuttings) == 1 for joint in _frame(
        "furniture/n_legged_stool.py", "n_legged_stool").source_joints)
