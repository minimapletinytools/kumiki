# Last checked on kumiki 0.9.17
"""Purpose
-------
Exercise the assembly preview timeline on a small frame.

Concepts demonstrated — overview
-------------------------------
Development example; simple frame; an assembly plan; angled brace.

Concepts demonstrated — details
------------------------------
The frame's assembly plan takes it apart in four stages. Dimensions are source constants; this
is a viewer-behaviour fixture rather than a construction template.
Recipe notes
------------
Assembly preview demo: an H-frame with a disassembly sequence.

Joint cut functions say how their joints come apart (which way each member leaves, and that pegs
come out first), so the plan only names who leaves in each stage:

- right side: its pegs pop, then the right side slides +X off both cross-timber tenons. The brace
  goes with it as one unit, still butted to it.
- front cross: its peg pops, then the front cross slides out of the left side's mortise.
- back cross: the last peg pops, then the back cross leaves the left side.
- brace: it comes off the right side it left with.
"""

from kumiki import *


# --- Dimensions (same H-frame as my_cute_frame) ------------------------------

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


@frame
def assembly_preview_demo(k: Optional[Kiwari] = None) -> Frame:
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
