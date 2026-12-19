# Last checked on kumiki 0.9.0
"""Purpose
-------
Exercise a three-piece puzzle that requires rotation before translation to disassemble.

Concepts demonstrated — overview
-------------------------------
Development fixture; small puzzle; axis-oriented members; rotational assembly freedoms.

Concepts demonstrated — details
------------------------------
Custom prism and cylinder cuts define the lock. The assembly sequence rotates one piece and then
extracts the others along different axes. Dimensions are source constants; assembly tests use
this fixture.
Recipe notes
------------
Three-piece Luban lock (鲁班锁三通) / burr puzzle cross.

Three 1×1×3 timbers form a cross around the origin:
  - Timber 'x' runs along the X axis, centered at the origin
  - Timber 'y' runs along the Y axis, centered at the origin
  - Timber 'z' runs along the Z axis, centered at the origin

Timber 'x' cut:
  In the middle third (X ∈ [-0.5, +0.5]):
  Looking along the X axis, the cross-section is split into 4 quadrants (each 1/2 × 1/2):
    - (+y, +z): removed (negative 1/2 × 1/2 × 1 prism)
    - (-y, -z): removed (negative 1/2 × 1/2 × 1 prism)
    - (+y, -z): removed (negative 1/2 × 1/2 × 1 prism)
    - (-y, +z): positive cylinder with parallel length axis
      (negative 1/2 × 1/2 × 1 prism minus positive cylinder)

Disassembly: 'x' turns 90° about the cylinder axis, 'y' slides out along +X,
then 'z' slides out along +Y. The X-Y joint is a StatedAssembly: the turn does not part it.
"""

from typing import Optional

from kumiki import *
from kumiki.csg.cutcsg import RectangularPrism, Cylinder, Difference, SolidUnion
from kumiki.assembly import AssemblyMotion, RotationDof, StatedAssembly, StatedStep


# --- Dimensions -----------------------------------------------------------

side = inches(1)
freeme = inches(0.5)
length = inches(3)
block_size = create_v2(side, side)


@frame
def example(k: Optional[Kiwari] = None) -> Frame:
    # Half-length offset so bottom_position puts the timber centroid at (0, 0, 0)
    half_len = length / scalar(2)

    # -- X-axis timber ------------------------------------------------------
    # Length runs along +X, width along +Y, height along +Z.
    # Centered at the origin: X in [-1.5, +1.5], Y in [-0.5, +0.5], Z in [-0.5, +0.5].
    x_timber = create_timber(
        length=length,
        size=block_size,
        bottom_position=create_v3(-half_len, scalar(0), scalar(0)),
        length_direction=create_v3(scalar(1), scalar(0), scalar(0)),
        width_direction=create_v3(scalar(0), scalar(1), scalar(0)),
        ticket=TimberTicket(path="x", tags=(GenericTag("x-axis"),)),
    )

    # -- Y-axis timber ------------------------------------------------------
    # Length runs along +Y, width along +Z, height along +X.
    # Centered at the origin: X in [-0.5, +0.5], Y in [-1.5, +1.5], Z in [-0.5, +0.5].
    y_timber = create_timber(
        length=length,
        size=block_size,
        bottom_position=create_v3(scalar(0), -half_len, scalar(0)),
        length_direction=create_v3(scalar(0), scalar(1), scalar(0)),
        width_direction=create_v3(scalar(0), scalar(0), scalar(1)),
        ticket=TimberTicket(path="y", tags=(GenericTag("y-axis"),)),
    )

    # -- Z-axis timber ------------------------------------------------------
    # Length runs along +Z, width along +X, height along +Y.
    # Centered at the origin: X in [-0.5, +0.5], Y in [-0.5, +0.5], Z in [-1.5, +1.5].
    z_timber = create_timber(
        length=length,
        size=block_size,
        bottom_position=create_v3(scalar(0), scalar(0), -half_len),
        length_direction=create_v3(scalar(0), scalar(0), scalar(1)),
        width_direction=create_v3(scalar(1), scalar(0), scalar(0)),
        ticket=TimberTicket(path="z", tags=(GenericTag("z-axis"),)),
    )

    # -- Timber 'x' joint cut -----------------------------------------------
    # In x_timber local coordinates:
    #   - local Z is along +X (length axis), running from 0 to 3 inches
    #   - middle third is local Z in [1", 2"] (length = 1")
    #   - local X is along +Y (width axis), in [-0.5", +0.5"]
    #   - local Y is along +Z (height axis), in [-0.5", +0.5"]
    #
    # The middle third is divided into 4 quadrants (each 1/2" × 1/2" cross section):
    #   1. (+y, +z) section: local X in [0, 0.5], local Y in [0, 0.5] (center at +1/4, +1/4)
    #   2. (-y, -z) section: local X in [-0.5, 0], local Y in [-0.5, 0] (center at -1/4, -1/4)
    #   3. (+y, -z) section: local X in [0, 0.5], local Y in [-0.5, 0] (center at +1/4, -1/4)
    #   4. (-y, +z) section: local X in [-0.5, 0], local Y in [0, 0.5] (center at -1/4, +1/4)
    quadrant_size = create_v2(inches(1, 2), inches(1, 2))
    quarter = inches(1, 4)
    third_start = inches(1)
    third_len = inches(1)

    # 1. (+y, +z) section - removed
    p_pos_y_pos_z = RectangularPrism(
        size=quadrant_size,
        transform=Transform(
            position=create_v3(quarter, quarter, third_start),
            orientation=Orientation.identity(),
        ),
        start_distance=scalar(0),
        end_distance=third_len,
    )

    # 2. (-y, -z) section - removed
    p_neg_y_neg_z = RectangularPrism(
        size=quadrant_size,
        transform=Transform(
            position=create_v3(-quarter, -quarter, third_start),
            orientation=Orientation.identity(),
        ),
        start_distance=scalar(0),
        end_distance=third_len,
    )

    # 3. (+y, -z) section - removed
    p_pos_y_neg_z = RectangularPrism(
        size=quadrant_size,
        transform=Transform(
            position=create_v3(quarter, -quarter, third_start),
            orientation=Orientation.identity(),
        ),
        start_distance=scalar(0),
        end_distance=third_len,
    )

    # 4. (-y, +z) section - negative prism minus positive cylinder
    p_neg_y_pos_z = RectangularPrism(
        size=quadrant_size,
        transform=Transform(
            position=create_v3(-quarter, quarter, third_start),
            orientation=Orientation.identity(),
        ),
        start_distance=scalar(0),
        end_distance=third_len,
    )

    cyl_neg_y_pos_z = Cylinder(
        axis_direction=create_v3(scalar(0), scalar(0), scalar(1)),
        radius=quarter,
        position=create_v3(-quarter, quarter, third_start),
        start_distance=scalar(0),
        end_distance=third_len,
    )

    # Shavings/waste around the cylinder to be removed
    cut_neg_y_pos_z = Difference(base=p_neg_y_pos_z, subtract=[cyl_neg_y_pos_z])

    # Combined negative CSG for timber 'x'
    x_negative_csg = SolidUnion([
        p_pos_y_pos_z,
        p_neg_y_neg_z,
        p_pos_y_neg_z,
        cut_neg_y_pos_z,
    ])

    x_joint = Joint(
        cuttings={"x": Cutting(timber=x_timber, negative_csg=x_negative_csg)},
        ticket=JointTicket(path="x_joint"),
    )

    # -- Timber 'y' joint cut -----------------------------------------------
    # In y_timber local coordinates:
    #   - local Z is along +Y (length axis), running from 0 to 3 inches
    #   - middle third is local Z in [1", 2"] (length = 1")
    #   - local X is along +Z (height axis in global), in [-0.5", +0.5"]
    #   - local Y is along +X (width axis in global), in [-0.5", +0.5"]
    #
    # Looking down the Y axis, we split the center into 4 quadrants:
    # Keep (+x, -z) [local Y > 0, local X < 0], and remove the other 3 quadrants:
    #   1. (+x, +z) section: local Y in [0, 0.5], local X in [0, 0.5] (center at +1/4, +1/4)
    #   2. (-x, +z) section: local Y in [-0.5, 0], local X in [0, 0.5] (center at -1/4, +1/4)
    #   3. (-x, -z) section: local Y in [-0.5, 0], local X in [-0.5, 0] (center at -1/4, -1/4)

    # 1. (+x, +z) section - removed
    p_pos_x_pos_z = RectangularPrism(
        size=quadrant_size,
        transform=Transform(
            position=create_v3(quarter, quarter, third_start),
            orientation=Orientation.identity(),
        ),
        start_distance=scalar(0),
        end_distance=third_len,
    )

    # 2. (-x, +z) section - removed
    p_neg_x_pos_z = RectangularPrism(
        size=quadrant_size,
        transform=Transform(
            position=create_v3(quarter, -quarter, third_start),
            orientation=Orientation.identity(),
        ),
        start_distance=scalar(0),
        end_distance=third_len,
    )

    # 3. (-x, -z) section - removed
    p_neg_x_neg_z = RectangularPrism(
        size=quadrant_size,
        transform=Transform(
            position=create_v3(-quarter, -quarter, third_start),
            orientation=Orientation.identity(),
        ),
        start_distance=scalar(0),
        end_distance=third_len,
    )

    # Combined negative CSG for timber 'y'
    y_negative_csg = SolidUnion([
        p_pos_x_pos_z,
        p_neg_x_pos_z,
        p_neg_x_neg_z,
    ])

    y_joint = Joint(
        cuttings={"y": Cutting(timber=y_timber, negative_csg=y_negative_csg)},
        ticket=JointTicket(path="y_joint"),
    )

    # -- Timber 'z' joint cut -----------------------------------------------
    # In z_timber local coordinates:
    #   - local Z is along +Z (length axis), running from 0 to 3 inches
    #   - middle third is local Z in [1", 2"] (length = 1")
    #   - local X is along +X (width axis in global), in [-0.5", +0.5"]
    #   - local Y is along +Y (height axis in global), in [-0.5", +0.5"]
    #
    # Looking down the Z axis, we:
    #   - Keep (-x, +y) quadrant [local X < 0, local Y > 0] across full middle third Z ∈ [1, 2]
    #   - Keep (-x, -y, -z) octant [local X < 0, local Y < 0, local Z ∈ [1.0, 1.5]]
    #   - Keep (+x, +y, +z) octant [local X > 0, local Y > 0, local Z ∈ [1.5, 2.0]]
    #   - Remove everything else:
    #       1. (+x, -y) quadrant across full middle third Z ∈ [1, 2]
    #       2. (+x, +y, -z) octant: local X > 0, local Y > 0, local Z ∈ [1.0, 1.5]
    #       3. (-x, -y, +z) octant: local X < 0, local Y < 0, local Z ∈ [1.5, 2.0]
    half_inch = inches(1, 2)
    octant_start = inches(3, 2)  # 1.5 inches from bottom

    # 1. (+x, -y) quadrant - removed across full middle third
    p_pos_x_neg_y = RectangularPrism(
        size=quadrant_size,
        transform=Transform(
            position=create_v3(quarter, -quarter, third_start),
            orientation=Orientation.identity(),
        ),
        start_distance=scalar(0),
        end_distance=third_len,
    )

    # 2. (+x, +y, -z) octant - removed (leaving +x, +y, +z filled)
    p_pos_x_pos_y_neg_z = RectangularPrism(
        size=quadrant_size,
        transform=Transform(
            position=create_v3(quarter, quarter, third_start),
            orientation=Orientation.identity(),
        ),
        start_distance=scalar(0),
        end_distance=half_inch,
    )

    # 3. (-x, -y, +z) octant - removed
    p_neg_x_neg_y_pos_z = RectangularPrism(
        size=quadrant_size,
        transform=Transform(
            position=create_v3(-quarter, -quarter, octant_start),
            orientation=Orientation.identity(),
        ),
        start_distance=scalar(0),
        end_distance=half_inch,
    )

    # Combined negative CSG for timber 'z'
    z_negative_csg = SolidUnion([
        p_pos_x_neg_y,
        p_pos_x_pos_y_neg_z,
        p_neg_x_neg_y_pos_z,
    ])

    # -- How it comes apart ---------------------------------------------------
    # 'x' turns a quarter about its cylinder, which lets 'y' slide out along +X; 'z' then lifts off
    # 'x' along +Y.
    PX = create_v3(scalar(1), scalar(0), scalar(0))
    PY = create_v3(scalar(0), scalar(1), scalar(0))
    # The cylinder's axis in x_timber's own frame, where its length is local Z.
    cylinder_point = create_v3(-quarter, quarter, scalar(0))
    along_x_timber = create_v3(scalar(0), scalar(0), scalar(1))

    # X and Y: a table, since the turn does not part them. It only opens the way for 'y'.
    x_and_y = Joint(
        cuttings={
            "x": Cutting(timber=x_timber, negative_csg=x_negative_csg),
            "y": Cutting(timber=y_timber),
        },
        ticket=JointTicket(path="x_and_y"),
        assembly=StatedAssembly(reference="x", states={
            "assembled": [StatedStep("x", AssemblyMotion.turn_about(cylinder_point, along_x_timber, degrees(90)), to="turned")],
            "turned": [StatedStep("y", AssemblyMotion.slide_along(along_x_timber, freeme), to="apart", leaves=True)],
        }),
    )

    # Y and Z: 'y' slides out along +X.
    y_and_z = Joint(
        cuttings={
            "y": Cutting(timber=y_timber, negative_csg=y_negative_csg,
                         assembly_freedom=AssemblyFreedom.translation(PX, freeme)),
            "z": Cutting(timber=z_timber),
        },
        ticket=JointTicket(path="y_and_z"),
    )

    # Z and X: 'z' lifts off along +Y. 'x' may turn about its cylinder here, which frees nothing.
    cylinder_point_global = create_v3(scalar(0), -quarter, quarter)
    z_and_x = Joint(
        cuttings={
            "z": Cutting(timber=z_timber, negative_csg=z_negative_csg,
                         assembly_freedom=AssemblyFreedom.translation(PY, freeme)),
            "x": Cutting(timber=x_timber, assembly_freedom=AssemblyFreedom(rotations=(
                RotationDof(axis_position=cylinder_point_global, axis_direction=PX, freed_after_angle=None),
            ))),
        },
        ticket=JointTicket(path="z_and_x"),
    )

    # Each piece travels its own length, to be seen clear of the others.
    return Frame.from_joints(
        [x_and_y, y_and_z, z_and_x],
        name="luban_lock_2",
    ).with_assembly_beta([
        AssemblyStage("y slides out", members=[y_timber], min_travel=length/2),
        AssemblyStage("x and z part", members=[x_timber, z_timber], min_travel=length/2),
    ])



