# Last checked on kumiki 0.9.0
"""Purpose
-------
Build a straightforward workshop sawhorse from feet, posts, a stretcher, and a top beam.

Concepts demonstrated — overview
-------------------------------
Furniture; sawhorse; simple example; face-aligned, axis-oriented construction.

Concepts demonstrated — details
------------------------------
Pegged mortise-and-tenon joints connect the orthogonal members. A rectangular footprint
establishes placement. Member sizes and joint proportions are source constants, not Kiwari
parameters.
Recipe notes
------------
Sawhorse Example - A simple sawhorse structure with mortise and tenon joints

This example creates a sawhorse with:
- Two horizontal beams (feet) on a 3.5ft x 2ft footprint
- Two vertical posts connecting the beams
- A horizontal stretcher between the posts
- A top plate spanning across the posts, its ends cut at 75 degrees
- An arch cut under each foot

All joints are mortise and tenon with pegs.
"""

__title__ = {"en": "Sawhorse", "ja": "馬（作業台）"}

from kumiki import *

# Define timber dimensions
beam_size = Matrix([inches(4), inches(6)])  # 4x6 with 6" in Z
post_size = Matrix([inches(4), inches(4)])  # 4x4
stretcher_size = Matrix([inches(4), inches(4)])  # 4x4
plate_size = Matrix([inches(4), inches(6)])  # 4x6 with 6" in Y

# Define dimensions
footprint_width = feet(scalar(7, 2))  # 3.5 feet in X
footprint_length = feet(2)  # 2 feet in Y
beam_length = feet(2)  # 2 feet in Y direction
post_height = feet(2)  # 2 feet tall
plate_length = feet(5)  # 5 feet in X direction

# Joint parameters
tenon_thickness = inches(1)
tenon_width = inches(3)
tenon_length = inches(3)
mortise_depth = tenon_length + inches(0.25)
peg_diameter = inches(scalar(5, 8))
peg_distance_from_shoulder = inches(1)

# Decorative cuts
foot_arch_length = inches(16)
foot_arch_height = inches(scalar(3, 2))
plate_end_angle = degrees(75)  # between each end cut and the plate's bottom face


def create_sawhorse() -> Frame:
    """
    Create a complete sawhorse structure with mortise and tenon joints with pegs.
    
    Returns:
        Frame: Frame object containing all cut timbers for the complete sawhorse
    """
    
    # Calculate beam positions on the inside of the footprint
    # Footprint X spans from -footprint_width/2 to +footprint_width/2
    # Beams are 4" wide, positioned inside the footprint edges
    beam_offset_x = footprint_width / 2 - beam_size[0] / 2
    
    # Create left beam (4x6, runs in Y direction, 6" dimension in Z)
    left_beam = create_axis_aligned_timber(
        bottom_position=create_v3(-beam_offset_x, -beam_length / 2, scalar(0)),
        length=beam_length,
        size=beam_size,
        length_direction=TimberFace.FRONT,  # Y direction
        width_direction=TimberFace.RIGHT,   # X direction (width is 4")
        ticket="Left Beam"
    )
    
    # Create right beam (4x6, runs in Y direction, 6" dimension in Z)
    right_beam = create_axis_aligned_timber(
        bottom_position=create_v3(beam_offset_x, -beam_length / 2, scalar(0)),
        length=beam_length,
        size=beam_size,
        length_direction=TimberFace.FRONT,  # Y direction
        width_direction=TimberFace.RIGHT,   # X direction (width is 4")
        ticket="Right Beam"
    )
    
    # Create left post (4x4, vertical, centered on left beam)
    left_post = create_axis_aligned_timber(
        bottom_position=create_v3(-beam_offset_x, scalar(0), beam_size[1]),  # Start at top of beam
        length=post_height,
        size=post_size,
        length_direction=TimberFace.TOP,    # Z direction
        width_direction=TimberFace.RIGHT,   # X direction
        ticket="Left Post"
    )
    
    # Create right post (4x4, vertical, centered on right beam)
    right_post = create_axis_aligned_timber(
        bottom_position=create_v3(beam_offset_x, scalar(0), beam_size[1]),  # Start at top of beam
        length=post_height,
        size=post_size,
        length_direction=TimberFace.TOP,    # Z direction
        width_direction=TimberFace.RIGHT,   # X direction
        ticket="Right Post"
    )
    
    # Create stretcher (4x4, horizontal, connects the two posts at their midpoint)
    # Stretcher runs in X direction between the posts
    stretcher_z_position = beam_size[1] + post_height / 2  # Middle of posts
    stretcher_length = 2 * beam_offset_x  # Distance between post centers
    
    stretcher = create_axis_aligned_timber(
        bottom_position=create_v3(-beam_offset_x, scalar(0), stretcher_z_position),
        length=stretcher_length,
        size=stretcher_size,
        length_direction=TimberFace.RIGHT,  # X direction
        width_direction=TimberFace.FRONT,   # Y direction
        ticket="Stretcher"
    )
    
    # Create top plate (4x6 with 6" in Y, 5ft long in X direction)
    plate_z_position = beam_size[1] + post_height  # Top of posts
    
    plate = create_axis_aligned_timber(
        bottom_position=create_v3(-plate_length / 2, scalar(0), plate_z_position),
        length=plate_length,
        size=plate_size,
        length_direction=TimberFace.RIGHT,  # X direction (5ft long)
        width_direction=TimberFace.FRONT,   # Y direction (6" wide)
        ticket="Top Plate"
    )
    
    # ============================================================================
    # Create joints with pegs
    # ============================================================================
    
    # ============================================================================
    # Peg parameters for all joints
    # ============================================================================
    # Base peg parameters: 5/8" diameter, 1" from shoulder, centered on tenon
    base_peg_params = SimplePegParameters(
        shape=PegShape.ROUND,
        peg_positions=[(peg_distance_from_shoulder, scalar(0))],  # 1" from shoulder, centered
        size=peg_diameter,
        depth=None,  # Through peg
        tenon_hole_offset=scalar(0)
    )
    
    # Joint 1 & 2: Posts into beams
    # Post: length=Z (TOP), width=X (RIGHT), depth=Y (FRONT)
    # Beam: length=Y (FRONT)
    # Tenon at post BOTTOM going up into beam - peg goes through RIGHT face
    peg_params_post_beam = base_peg_params  # Already has RIGHT face

    left_beam_post_joint = cut_mortise_and_tenon_joint_on_face_aligned_timbers(
        arrangement=ButtJointTimberArrangement(
            receiving_timber=left_beam,
            butt_timber=left_post,
            butt_timber_end=TimberEnd.BOTTOM,
            front_face_on_butt_timber=TimberLongFace.RIGHT,
        ),
        tenon_width_relative_to_joint=tenon_width,
        tenon_height_relative_to_joint=tenon_thickness,
        tenon_length=tenon_length,
        mortise_depth=None,  # Through mortise
        peg_parameters=peg_params_post_beam,
    )

    right_beam_post_joint = cut_mortise_and_tenon_joint_on_face_aligned_timbers(
        arrangement=ButtJointTimberArrangement(
            receiving_timber=right_beam,
            butt_timber=right_post,
            butt_timber_end=TimberEnd.BOTTOM,
            front_face_on_butt_timber=TimberLongFace.RIGHT,
        ),
        tenon_width_relative_to_joint=tenon_width,
        tenon_height_relative_to_joint=tenon_thickness,
        tenon_length=tenon_length,
        mortise_depth=None,  # Through mortise
        peg_parameters=peg_params_post_beam,
    )
    
    # Joint 3 & 4: Stretcher into posts (wedged half-dovetail through mortise & tenon)
    # Stretcher: length=X (RIGHT), width=Y (FRONT), depth=Z
    # Post: length=Z (TOP), mortise on LEFT/RIGHT face
    # Dovetail's flat "top" is flush with the stretcher's TOP face; the sloped
    # side kicks outward on the BOTTOM, giving the joint pull-out resistance.
    # The tenon passes all the way through the post (4" thick) with extra stickout
    # past the far face, and is locked with a wedge driven in from the far side.
    dovetail_depth_for_stretcher = inches(scalar(1, 2))
    stretcher_tenon_depth = post_size[0] + inches(1)  # through post + 1" stickout
    stretcher_wedge_params = DovetailTenonWedgeAccessoryParameters(
        wedge_from_receiving_timber_side=True,
        wedge_tip_stickout=inches(1),
        wedge_back_extra_length=inches(1),
    )

    left_post_stretcher_joint = cut_wedged_half_dovetail_mortise_and_tenon_joint_on_face_aligned_timbers(
        arrangement=ButtJointTimberArrangement(
            receiving_timber=left_post,
            butt_timber=stretcher,
            butt_timber_end=TimberEnd.BOTTOM,  # Left end of stretcher
            front_face_on_butt_timber=TimberLongFace.LEFT,
            top_face_on_butt_timber=TimberLongFace.FRONT,
        ),
        tenon_size=Matrix([tenon_thickness, tenon_width]),  # 1" x 3" (3" in post's Z direction)
        tenon_depth=stretcher_tenon_depth,
        dovetail_depth=dovetail_depth_for_stretcher,
        wedge_accessory_parameters=stretcher_wedge_params,
    )

    right_post_stretcher_joint = cut_wedged_half_dovetail_mortise_and_tenon_joint_on_face_aligned_timbers(
        arrangement=ButtJointTimberArrangement(
            receiving_timber=right_post,
            butt_timber=stretcher,
            butt_timber_end=TimberEnd.TOP,  # Right end of stretcher
            front_face_on_butt_timber=TimberLongFace.LEFT,
            top_face_on_butt_timber=TimberLongFace.FRONT,
        ),
        tenon_size=Matrix([tenon_thickness, tenon_width]),  # 1" x 3" (3" in post's Z direction)
        tenon_depth=stretcher_tenon_depth,
        dovetail_depth=dovetail_depth_for_stretcher,
        wedge_accessory_parameters=stretcher_wedge_params,
    )

    # Joint 5 & 6: Posts into plate
    # Post: length=Z (TOP), width=X (RIGHT), depth=Y (FRONT)
    # Plate: length=X (RIGHT)
    # Tenon at post TOP going up into plate - peg goes through FRONT face
    peg_params_post_plate = base_peg_params

    left_post_plate_joint = cut_mortise_and_tenon_joint_on_face_aligned_timbers(
        arrangement=ButtJointTimberArrangement(
            receiving_timber=plate,
            butt_timber=left_post,
            butt_timber_end=TimberEnd.TOP,
            front_face_on_butt_timber=TimberLongFace.FRONT,
        ),
        tenon_width_relative_to_joint=tenon_width,
        tenon_height_relative_to_joint=tenon_thickness,
        tenon_length=tenon_length,
        mortise_depth=mortise_depth,
        peg_parameters=peg_params_post_plate,
    )

    right_post_plate_joint = cut_mortise_and_tenon_joint_on_face_aligned_timbers(
        arrangement=ButtJointTimberArrangement(
            receiving_timber=plate,
            butt_timber=right_post,
            butt_timber_end=TimberEnd.TOP,
            front_face_on_butt_timber=TimberLongFace.FRONT,
        ),
        tenon_width_relative_to_joint=tenon_width,
        tenon_height_relative_to_joint=tenon_thickness,
        tenon_length=tenon_length,
        mortise_depth=mortise_depth,
        peg_parameters=peg_params_post_plate,
    )
    
    # ============================================================================
    # Decorative cuts
    # ============================================================================
    # Arches under the feet
    left_foot_arch = cut_practice_circular_arc_side_cut_decoration(
        timber=left_beam,
        cut_face=TimberLongFace.FRONT,  # FRONT faces down
        position_from_bottom=beam_length / 2,
        arc_length=foot_arch_length,
        arc_height=foot_arch_height,
    )
    right_foot_arch = cut_practice_circular_arc_side_cut_decoration(
        timber=right_beam,
        cut_face=TimberLongFace.FRONT,
        position_from_bottom=beam_length / 2,
        arc_length=foot_arch_length,
        arc_height=foot_arch_height,
    )

    # Angled plate ends: the top keeps its full length, the bottom is shorter
    plate_end_cut_angle = degrees(90) - plate_end_angle
    plate_end_cut_position = plate_size[1] / 2 * tan(plate_end_cut_angle)
    plate_end_cuts = [
        cut_practice_straight_angled_end_cut_decoration(
            timber=plate,
            front_face=TimberFace.RIGHT,
            position_from_end=plate_end_cut_position,
            angle=plate_end_cut_angle,
            angle_towards_face=TimberFace.BACK,  # BACK faces down
            timber_end=plate_end,
        )
        for plate_end in (TimberEnd.BOTTOM, TimberEnd.TOP)
    ]

    # ============================================================================
    # Create Frame from joints using the new from_joints constructor
    # ============================================================================
    # The from_joints method automatically:
    # - Extracts all cut timbers from the joints
    # - Merges cuts for timbers that appear in multiple joints
    # - Collects all accessories (pegs, wedges, etc.)
    
    all_joints = [
        left_beam_post_joint,
        right_beam_post_joint,
        left_post_stretcher_joint,
        right_post_stretcher_joint,
        left_post_plate_joint,
        right_post_plate_joint,
        left_foot_arch,
        right_foot_arch,
        *plate_end_cuts,
    ]
    
    return Frame.from_joints(all_joints, name="Sawhorse")


@frame
def example(k: Optional[Kiwari] = None) -> Frame:
    """Build the horsey example example."""
    return create_sawhorse()


def main():
    """Main function that creates and returns the sawhorse frame."""
    frame = create_sawhorse()
    
    print(f"Created sawhorse '{frame.name}' with {len(frame.cut_timbers)} timbers:")
    print()
    
    for i, cut_timber in enumerate(frame.cut_timbers):
        timber = cut_timber.timber
        print(f"{i+1}. {timber.ticket.path}")
        print(f"   Length: {float(timber.length):.3f}m ({float(timber.length) / 0.0254:.1f} inches)")
        print(f"   Size: {float(timber.size[0]):.3f}m x {float(timber.size[1]):.3f}m "
              f"({float(timber.size[0]) / 0.0254:.1f}\" x {float(timber.size[1]) / 0.0254:.1f}\")")
        print(f"   Position: ({float(timber.get_bottom_position_global()[0]):.3f}, "
              f"{float(timber.get_bottom_position_global()[1]):.3f}, "
              f"{float(timber.get_bottom_position_global()[2]):.3f}) meters")
        print(f"   Cuts: {len(cut_timber.cuts)}")
        print()
    
    print(f"Total accessories (pegs, etc.): {len(frame.accessories)}")
    
    return frame


if __name__ == "__main__":
    frame = main()
    print(f"\nFrame '{frame.name}' ready for rendering or further processing.")

