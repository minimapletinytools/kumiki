<!-- 🧑🧑🧑🧑🤖🤖 -->
# Kumiki Usage Instructions

## Background

Before designing, read `.kigumi/docs/concepts.md`. If the folder has no `.venv/` or `.kigumi/kigumi.yaml`, it is not set up yet: ask the user to run Initialize Project from Kigumi (in its sidebar, or the Kigumi menu in the app), rather than making the venv yourself.

### Projects

A project is one folder: its frame files, a `.venv` with kumiki, and `.kigumi/`. Kigumi has one open at a time. In the Kigumi app, `list_projects`, `new_project`, `open_project` and `close_project` manage them; use them only when the user asks, since switching closes the open project's tabs and views. The exception is when no project is open and the request needs one (making a frame, or fixing a shared one): then call `open_project` with `default: true`, which opens the user's default project, making it the first time, and tell them you did. Shared frames (opened from a link) are read-only: to change or fix one, copy it into the project with `copy_shared_to_project` and work on the copy. Without those tools, ask the user to use File > New Project… or Open Project….

### Nudging the user to update kumiki

kumiki version is locked in per workspace. Check daily if there is a new version of kumiki available and frequently nudge the user to update. Especially when starting a new frame. There will be frequent breaking changes so after updating kumiki attempt run each frame in the project to fix them.


## General Usage Pattern *START HERE*

Unless the user is specific about what they want, always follow the following implementation pattern:

- for structures, define a `Footprint` for the whole structure
- create initial timbers by placing posts vertically on the footprint or place mudsilles horizontally on the footprint
- for timbers spanning between existing timbers always use the join_timbers method
- only create timbers manually if the above methods are insufficient
- at this point, you can show the user the design and confirm it's what they are looking for
- once all timbers are in place, create joints binding everything together
- iterate with the user until they are satisfied

For the signatures of what a frame most often uses, and a complete small frame, see `api_cheat_sheet.md`.

In addition, validate changes you make:

- run the frame code using python to ensure there are no errors
- use command `kigumi.automationOpenFileInViewer` with `filePath: "/absolute/path/to/frame.py"` to reload the frame after making changes
- use command `kigumi.automationReadSessionLogs` to get logs filtering for errors and warnings to validate your changes
- use command `kigumi.captureScreenshot` to get a screenshot of the rendered frame

## Developing a Shared Concept Design Language with the User

Once again, review docs/concepts.md to understand the core concepts of Kumiki, this will help tremendously when implementing Kumiki designs.

The user will NOT be familiar with all the concepts, you may need to educate the user.

### slow prompting

It's best to slow the user down and break the above into several steps. So if the user asks for "build me a house", pause them and ask a series of questions such as

- what is the footprint of the house
- what size do you want for the mudsills and what is their maximum length

Then, create the footprint and mudsills for the house and proceed asking more questions to finish the structure. Don't ask too many questions at once. Ask -> build -> validate -> ask again.

### ORIENTATION 

When the user instructs you, they may reference features, for example, they may request: "make the front face of the timber wider".

In these cases "front" may have many interpretations, for example:

- the local FRONT face of the timber
- the face aligning most closely with the global FRONT direction
- the face aligning most closely with whatever direction the user happens to be looking at the frame from
- the face aligning with the "front" feature of the structure
- the face aliginging with the outside of the structure relative to its footprint
- some other interpretation

In all cases, make your best interpretation based on the context of the request as well as previous requests.
If in doubt, ask the user to clarify.
You can always instruct the user to click on the feature they are referring to in the kigumi viewer and read off what its label is so that they can give you an unambiguous local feature of the timber.

### copied selection prompts from the viewer

If the user prompts you to do something with their current selection, you may use the MCP tool to view it. If you don't have access to it, instead instruct the user to press the "copy for ai" button or right click on the element and choose "copy for ai" to get information about it.


## Imports

Import via the top-level `kumiki` module:
```python
from kumiki import *
```

## Recording the kumiki version

The first line of every frame or pattern file names the last kumiki version it ran correctly on:

```python
# Last checked on kumiki 0.9.0
```

- Put it in every new frame or pattern file.
- After running a file and finding that it works, set it to the installed version
  (`python -c "import kumiki; print(kumiki.__version__)"`). Don't change it in a file you have not run.
- When a file breaks on a newer kumiki, it tells you which changes to look through: the ones made
  since that version.

## Numeric Values

- **Always use rule types (rule.py) -- never Python floats.**
- Use the `inches()` and `feet()` helpers for imperial measurements:
  ```python
  inches(3)               # 3 inches
  inches(3, 2)            # 3/2 inches = 1.5"
  feet(7, 2)    # 3.5 feet
  scalar(7,2)           # 3.5
  scalar(3.5)           # also OK
  ```
- Use `mm()`, `cm()` and `m()` for metric
- Use `degrees()` and `radians()` for angles: `degrees(45, 2)` is 22.5 degrees
- Use `Matrix([...])` for vectors, always with `scalar` values

## Creating Timbers

Timbers for a typical structure are usually defined

- first create a `Footprint` for the footprint of the structure
- then use methods in `footprint.py` to define timbers directly on the footprint (touching the ground)
    - `create_horizontal_timber_on_footprint`
    - `create_vertical_timber_on_footprint`
    - placing on the inside of the footprint should be the default behavior
- use methods in `construction.py` to define remaining timbers based on existing timbers
    - `join_face_aligned_on_face_aligned_timbers` for connecting timbers at right angles
    - `join_timbers` for simple connections between two timbers
    - `create_axis_aligned_timber` for timbers aligned to cartesian axis
    - `create_timber` for arbitrarily aligned timbers

`bottom_position` is the center of the timber's bottom end, not a corner (concepts.md, "timber position and orientation"): a timber lying on the ground at Z = 0 is half below it. Raise it by half its height.

## Example frames

Kumiki ships example frames in `patterns/structures/` (in the installed package, `kumiki/patterns/structures/`). To write a new frame, start from the nearest one:

- `my_cute_frame.py`: the smallest complete frame, four timbers in an H with pegged mortise and tenon joints.
- `horsey_example.py`: a sawhorse: feet, posts, a stretcher and a top plate, all pegged mortise and tenons.

More designs are in the `kumiki-designs` package (`pip install kumiki-designs`), in `kumiki_designs/examples/` of the installed package:

- `sawhorse/doublesawhorseworkbench.py`: a double sawhorse workbench.
- `sawhorse/dovetailed_sawhorse.py`: a beam on edge with four splayed legs in sliding dovetails, sized by kiwari parameters.
- `furniture/coffee_table.py`: a small table.
- `shed/oscarshed.py`: a shed with posts on mudsills.
- `shed/tinyhouse120.py`: a tiny house with posts on the ground and floor beams into them.
- `shed/12x16_shed.py`: a 12x16 shed after Jack Sobon's: base, floor joists, mudsill joints, two doorways.

## Cutting Joints

Once timbers have been laid out, use the various `cut_*` methods to cut joints joining the timbers. There are many types of joints.

Most plain joints have a `cut_basic_plain_*` variation inside of basic_joints.py which take minimal parameters. Always use the basic variants until the user provides specific requirements.

### finding joint parameters

Joint parameters are always set relative to one of the features on one of the timbers in the arrangement. Oftentimes the user will want to set the parameter relative to some other feature. Use the methods in measuring.py to convert measurements between features.

### default joints for generic designs

If the user does not specify which joint, use the following (or one of its variants) as defaults:

- for butt joints use cut_basic_mortise_and_tenon_joint
- for corner joints use cut_basic_plain_miter_joint or cut_plain_corner_lap_joint_on_plane_aligned_timbers
- for splice joint use cut_basic_plain_splice_lap_joint_on_aligned_timbers
- for cross joints use cut_basic_plain_cross_lap_joint_on_face_aligned_timbers

The basic variants of all joints provide sensible defaults for most parameters. If there are specific needs that aren't met by the defaults, use the non basic variants next, and then finally explore using other joints all together.

### default joints for timber frames

- for beam-to-post joints use cut_mortise_and_tenon_joint, with a peg if the beam butts into the post, and without a peg if the beam sits above the post
- for tie-beams or beams under substantial loads, consider using cut_wedged_half_dovetail_mortise_and_tenon_joint_on_face_aligned_timbers instead as it's much stronger
- for rafter-to-rafter joints use cut_tongue_and_fork_corner_joint_on_plane_aligned_timbers
- for mudsill splice joints use cut_lapped_gooseneck_joint_on_aligned_timbers with the gooseneck facing upwards
- for mudsill corner joints use either
    - cut_plain_corner_lap_joint_on_plane_aligned_timbers (simplest)
    - cut_mortise_and_tenon_joint (more complicated)
    - cut_mitered_and_keyed_lap_joint_on_plane_aligned_timbers (most complicated, no end grain exposed)
- for joist-to-beam or joist-to-mudsill joints use
    - cut_dropin_housed_butt_joint_on_face_aligned_timbers (simplest)
    - cut_dropin_dovetail_butt_joint_on_face_aligned_timbers (if joist needs to resist spreading forces)

### user specified joints

The user may ask for a specific joint. This joint may not exist by name in code because:

1. it does exist but it's named something else
2. it doesn't exist

do your best to determine if the joint exists as a different name and use that. If you're uncertain or if you think the joint does not exist, check back in with the user and simply say that kumiki may not support the joint you asked for and provide some suggestions for alternative joints.

#### custom joints

Another option is to attempt to implement a custom joint for the user to meet their specific use case. Take a look at existing kumiki joint code to decide how to best implement a custom joint for them.
It is best not to make custom joints have too many parameters and instead focus on meeting the users exact use case. When implementig, reference existing similar joints for implemnetation details.

Optional style rule: name a custom joint function `_cut_<what>_custom_joint`, for example `_cut_board_face_profile_custom_joint`, so it reads like kumiki's own `cut_..._joint` functions and is plainly marked as written for this design.

Implementing joints is NOT EASY especially on more complicated joints so AVOID this option unless the user really wants you to try. Please notify the user that your attempt is very likely to fail or require iteration to get right so as to set their expectations correctly.

In addition, invite them to open up a feature request issue on kumiki https://github.com/minimapletinytools/kumiki/issues

## Combining everything into a Frame

Mark the function that builds your frame with `@frame`. Kigumi finds it and renders it when your file is opened. It takes the values for its parameters (see below), returns them on the Frame, and must be annotated exactly `(k: Kiwari) -> Frame` (`Optional[Kiwari]` is fine).

Use `Frame.from_joints` to merge cuts on shared timbers across multiple joints.

Do not build a frame with `Frame(cut_timbers=[...])` or assemble `CutTimber`s by hand: the frame then has no record of its joints, and a cut or an accessory is easy to drop. Pass timbers that have no joints as `additional_unjointed_timbers`, and add footprints or drawings afterwards with `dataclasses.replace(frame, footprints=[...])`.

```python
@frame
def my_frame(k: Optional[Kiwari] = None) -> Frame:
    k = PARAMS.resolve(k)
    # establish footprint
    # create timbers
    # create joints
    # merge into a frame and return the results, with the parameters it was built from
    return Frame.from_joints([joint1, joint2, joint3], name="my_frame", kiwari=k)
```

A file may mark any number of frames. Kigumi builds them all and shows them together, each where it was built. Each has its own parameters, or shares them with the frames whose kiwari was resolved from the same kiwari object.

Older files name their one frame `example` or `build_frame` instead of marking it. Kigumi still picks those up, with a warning; that will be removed, so write `@frame` in new files.

## Adding Drawings

A frame can carry drawings: `Frame(..., drawings=[...])`, or `dataclasses.replace(frame, drawings=[...])`. 

```python
post = frame.cut_timber_of(post_timber)
shoulder = tenon_joint.feature(MortiseAndTenonFeatures.SHOULDER)   # a feature the joint names
bottom = post.face(TimberFace.BOTTOM)                               # a timber's own face
shop = Drawing(
    name="post",
    timbers=[post.timber],
    viewports=shop_drawing_viewports(),   # views named "Front", "Right", "Back", "Left", "Preview"; elevation_viewports() for a whole frame
    measurements={"Front": [Measure(bottom, shoulder, placement=Beside(DimensionSide.BELOW, lane=1))]},
)
```

A dimension's `placement` is `Auto()` (the default, placed clear of the work), `Beside(side, lane)` (a side of the work, lane 1 nearest), or `Offset(distance)`. `post.edge(a, b)` is the line where two faces meet. A view of your own is `Viewport(label="Detail", camera=View.of_face(post.timber, TimberFace.FRONT, scale=1/5))`. The `describe` tool with a timber lists the feature names there are to measure.

### Drawing by hand

The best way to add drawings to to manually add them in code. Examples:
- `patterns/structures/my_cute_frame.py` for a small frame
- `kumiki_designs/examples/structures/12x16_shed.py` for a large one whose views follow its joints
- `kumiki_designs/examples/other/cat_corner_cot.py` for a large one with helpers):

#### What Timbers to draw

Drawings are made from Timber selections. A typical set of drawings include:

- **One drawing per distinct piece.** `match_timbers(frame.cut_timbers)` groups identical, turned and mirrored pieces; draw the representative and put the count in the drawing's name ("Rafter ×7"). 
- **An overview sheet**: `View.world("front")`, `"right"` and `"top"` of the members, with the overall sizes and the heights that matter, from the ground.
- **A sheet per slice**: Timbers may be grouped into slices which typically sets of coplanar timbers. These slices are similar to the full frame overview sheet but give more detail than a single overview sheet can.

##### measuring modes

when measuring a series of features along 1 axis, measurements can be placed in one of the following ways:
- from one feature: all measurements taken from one point, often the timber end sholuder, but other features could be used too
- ladder: from the previous 

when measuring parallel timbers in a slice, measurements can be done in one of the following ways
- centerline to centerline
- edge to same edge
- inside/outside edge to inside/outside edge



##### slice and overview drawing requirements

- a typical slice drawing will contain front, side, top views, and a perspective view
- measure each set of parallel timbers from centerline to centerline, or edge to same edge,
- if there are only 2 timbers in the series being measured, then inside/outside edge to inside/outside edge is appropriate
- for edge to edge measurements, if there are multiple valid choices, bias towards edges adjacent to reference faces.
- roof pitches are typically measured from a horizontal axis, you'll have to pick a horizontal timber to serve as that axis, or a vertical one if no horizontal one exists
- a slice drawing should ensure that all timbers can be positioned meaning
    - every team in every series of parallel timber has its position in that dimension measured to something
    - every timber end is either flush with the bottom, butting against another timber, or has its length marked
    - every angled series of timbers has one measurement against a horizonal or vertical timber

##### single timber drawing requirements
- a typical timber drawing will contain 2-4 views of the timber horizontally on each of its long faces
- optionally, place 1 3d view of the timber in a right side collumn viewport
- end face views are only needed if they contain measurements that can't be taken from the long face views
- size viewports so that the timber is well sized but there is still space to place measurements
- position viewports so as not to waste too much space, e.g. horizontal long timber views can be stacked vertically whereas on end views can be placed horizontally. Try a few configurations to find something that looks nice.

##### joint feature measurement placement

###### mortise and tenons
- mortise and tenon measurements should alwasy have their length/width/depth measured directly on the mortise/timber prism CSG, rather than inferred from measuring the 2 sides of the prism from another feature
- a timber will often contain a series of mortises along its length
    - by default these mortise can have their length position marked in a ladder always from the same edge
    - marking from center to center is also ok
    - marking from one feature is also ok
- mortises can have their lateral position marked from the reference face of the timber
    - by default, to the closest edge to the reference face
    - center to center is also ok
    - never measure to the opposite side of the mortise from the reference face
- tenons are always have their closer face marked from the reference face
    - never measure to the opposite side of the tenon from the reference face
- for other joint types, measure all features from the reference face and single nearby feature such as a shoulder plane

###### peg holes
- peg holes positions are always measured from their centers to a nearby feature
- alwasy mark peg hole sizes directly on the peg hole prism CSG rather than inferred from measuring the 2 sides of the prism from another feature
- if there are multiple peg holes of the same size, only one needs its size marked
- peg holes on tenons can be marked relative to the tenon
- peg holes on tenons that are clearly centered laterally do not need to be measured

###### general guidance
- angles should be marked from a nearby feature

###### checking for completeness
Use **`unknown_features(frame, drawing)`** (`kumiki.drawings.auto_drawings`) to ask the feature solver what features in the drawing are still unknown.

  ```python
  from kumiki.drawings.auto_drawings import unknown_features
  for drawing in frame.drawings:
      if len(drawing.timbers) == 1:
          for gap in unknown_features(frame, drawing):
              print(drawing.name, gap.handle.feature.name, gap.free, "" if gap.seen else "(not in a view)")
  ```

- If using this for a slice drawing, you only need to pass in the timber end cuts, shoulder planes, and perfect timber within long faces as features to be known. 
- typically every feature in a drawing should be known
- depending on the context, some features do not need to be known, for example if:
    - it can be inferred from similar feature measurements in the drawnig
    - it can be inferred from another drawing
    - it's a purely decorative feature

#### Placing measurements

- **A side for each kind**: positions from the datum below the work; sizes (a mortise's length, a tenon's) above; positions across the face on the left or right, whichever end of the piece the feature is nearer.
- **Lanes nest**: the shortest on lane 1, each longer one a lane further out, so their lines never cross. Overall lengths go outermost.
- **Short dimensions can share a lane** where they sit at different places along the piece (each mortise's length on lane 1 above). A long dimension never shares a lane with short ones on its side: it would run over them.
- **A chain shares one lane.**
- **End views**: the tenon's size below and right on lane 1, its offsets from the reference faces on lane 2. Offsets from a timber's long face currently land on the work in an end view, whichever side they're given.


### Measurements: the tool, or the code

- **To answer a question or show something for now** ("how far is it from post to post?"), use the `measure` tool. It draws the dimension in the view and returns the value. It is not saved.
- **For a measurement that is part of the design**, change the frame's code: `Measure(...)` in a `Drawing`, or `frame.with_measurements([...])` for the 3D view.

Measurements in the 3D view are usually short lived; those on drawings are usually kept. Text that measures nothing is a `Note`. It goes in the same lists as a `Measure`, and only in code.

### Automatic Drawings

DEPRECATED: `with_auto_drawings`, `with_drawings`, `plan_drawing` and `piece_drawing` (`kumiki.drawings.auto_drawings`) generate drawings, but don't use them in new frames. Draw by hand instead.

### Deferring drawing generation and other slow work.

Generating drawings can take seconds. Put that work in a finishing routine: a function inside the frame function, handed a `Finishing`. Kigumi shows the frame first, then runs the routine in the background and lists each drawing as it is added.

```python
@frame
def shed(k: Optional[Kiwari] = None) -> Frame:
    frame = Frame.from_joints(joints, kiwari=k)
    groups = match_timbers(frame.cut_timbers)

    def later(finishing: Finishing) -> None:
        for done, group in enumerate(groups):
            finishing.progress(done, len(groups), group.representative.timber.ticket.path)
            finishing.add_drawing(generate_drawings(group))

    return frame.with_finishing(later)
```

### Tools

Experimental: how tools are declared may change in a patch release.

A frame can offer tools: functions Kigumi runs on demand, from its Kiwari tab, each returning text to show. Give each a name and a description. A tool is written inside the frame function, so it can use what the build computed:

```python
frame = replace(frame, tools=[Tool("leg report", "How many legs, and how long",
                                   lambda: f"{len(legs)} legs, {leg_length} long")])
```

A tool can take parameters of its own, set in Kigumi before it runs: declare them as a kiwari, and `run` is given the resolved values.

```python
EXPORT = kiwari(scale=kiwari.number(1000, minimum=0, about="Model units to the file's"))

Tool("export", "Write the frame to an STL", lambda t: export(frame, t.number("scale")), kiwari=EXPORT)
```

## Adding an Assembly (BETA)

A frame can be "disassembled" by providing a set of steps. `frame.with_assembly_beta()` proposes a disassembly from the joints however this is often ugly in which case you can propose your own.

Stages are in disassembly order (roof first). Give timbers and joints by reference, not by name: pass the timber and joint objects you already hold, or lists of them. `frame.timbers_matching("Back Rafter *")` is only a helper that looks such timbers up by ticket path (likewise `timbers_tagged`, `joints_matching`, `joints_of`, `joints_between`); it returns the same objects.

```python
frame = frame.with_assembly_beta([
    AssemblyStage("rafters", members=frame.timbers_matching("* Rafter *"), min_travel=feet(2)),   # each leaves on its own
    AssemblyStage("plates", members=frame.timbers_matching("Top Plate *"), min_travel=feet(1)),
    # a ring no single timber can leave: slide each wall out whole, then take it apart
    AssemblyStage("front and back walls", members=[AssemblyUnit(frame.timbers_matching("Front*")), AssemblyUnit(frame.timbers_matching("Back*"))], min_travel=feet(3)),
    AssemblyStage("posts", members=[front_left_post, front_right_post, back_posts]),   # the timbers themselves, or lists of them
])
```

- wrap timbers in `AssemblyUnit(...)` to disassemble it as one rigid set. Units of one stage move together by at least `min_travel`
- test with `try_frame_stage(frame, stage)` (`kumiki.timber`)
- `solve_frame_assembly(frame).problems` should be empty when you are done if everything is to be dissasembled.
- You can guide steps with `moves=[AssemblyMotion.slide_along(direction, distance)]`. Use  `override=AssemblyOverride.PERSUADE, joints=frame.joints_between(a, b)` to skip checks on just those joints and `UNCHECKED` to skip all checks on joints touching those timbers. Persuading may be useful when real world tolerances allow something that the joint rules do not.

Generally speaking, frame dissasembly best with simple unit and member groupings. For a timber framed structure, dissasembly from top to bottom. For example, starting with the rafters, then the top plates, then the walls, then the mudsills, etc. See `kumiki_designs/examples/structures/tinyhouse120.py` for a whole house example.

## Parameterizing with Kiwari

A file can expose numbers for the user to adjust in Kigumi's parameters panel.
Declare them with a **kiwari** (木割 -- the traditional system that sets every
member's dimension from a small set of base numbers). A `@frame` lays the values
it is handed over your defaults with `resolve`, and returns the result on its
Frame:

```python
STOOL = kiwari(
    legs=kiwari.count(4, minimum=3, maximum=12, about="How many legs"),
    seat_height=kiwari.length(mm(450), about="Floor to the top of the seat"),
    splay=kiwari.angle(degrees(10)),
    butt_end=kiwari.choice(TimberEnd, TimberEnd.TOP),
)


@frame
def stool(k: Optional[Kiwari] = None) -> Frame:
    k = STOOL.resolve(k)
    for i in range(k.count("legs")):
        ...
    return Frame.from_joints(joints, name="stool", kiwari=k)
```

Declare with `kiwari.length`, `.angle`, `.count`, `.number`, `.flag`, `.text`,
`.choice` (pass the Enum class), `.point2`, `.point3` and `.ratio` (two numbers
in boxes named by `parts`, e.g. `kiwari.ratio((1, 6), parts=("rise", "run"))`).
Read back with the matching accessor: `k.length("seat_height")`,
`k.count("legs")`, `k.choice("butt_end")`, `k.ratio("slope")` (rise over run). 
Any of them takes `hidden=True` to keep it off the panel; the frame still reads it.

The user types `450mm`, `18in`, `1 1/4"` or `2'6"` and the panel reads it; a bare
number takes whichever unit the viewer is set to. Formulas are not supported.

Changing parameters in Kigumi does not edit your file. Saving them writes
`<yourfile>.parameters.json` beside it, holding only the values that differ
from what the code says, and it is loaded automatically next time.

# Code Style Guide

## give timbers descriptive names

Timbers should have descriptive names, typically identifying their purpose and location. Use N/S/W/E convention for location when appropriate, for example "corner_post_NW".

## optionally tag timbers into groups

Timbers can be tagged through their ticket. Timbers on structures often come in sets which share common poperties and each such set should have a tag. For example "posts" "rafter" "corner post" "mudsill" "girt" etc. 

## define varibales for lumber sizes

Avoid inline sizes for timber dimensions. Even if the timber is only used once. Create a clearly variable based on the timber name or tag to define the timber size. 
Joint configuration paraemters can be inlined if they are used only once. If they are shared across several joints, make them into a variable. 

### be mindful of nominal lumber sizes

Lumber sizes are often specified in nominal dimensions and not their actual dimensions. This will often be the case for standard dimension construction lumber. For example, if the author says "2x4", they are most likely referring to a nominal 2x4 timber which is in actuality closer to 1.5" x 3.5". In general, reduce both nominoal dimension by 0.5" for standard construction lumber to get their acutal dimensions. To make matters a little more confusing, we have the concept of "rough" dimensions in kumiki, which allows the actual dimension of the lumber to be larger than the perfect timber within dimension of the lumber from which all measurements are made. By default, make all timbers perfect (rough and perfect dimensions are the same) unless the users asks otherwise. 

# Validation Workflow

When authoring a frame for the user, always test your changes. There are several ways to do this:

## Using the MCP

The MCP will have tools exposed allowing you to browse the user's sessions, read the log and take screenshots.

The MCP is NOT available in the VSCode extension. Only the web browser and standalone app.

## Headlessly using Kumiki

The Kumiki project will output a Frame object. You can then introspect this Frame object to see its contents and validate it based on this. Please do not hesitate to write small validation scripts in python to do this.

In addition, Kumiki ships with a headless rendering utility (`kumiki.kigumi_at_home`) allowing you to take screenshots of the frame directly, without needing the Kigumi VS Code viewer or any VS Code commands at all:

```python
from kumiki.kigumi_at_home import render_frame_to_png

render_frame_to_png(frame, "/tmp/my_frame.png")
```

By default this renders the whole frame from a 3/4 isometric angle, auto-framed to fit. Useful options:

- `camera_angle=CameraAngle.TOP` (also FRONT/BACK/LEFT/RIGHT/BOTTOM/ISO_*) for a fixed view
- `focus_timbers=[some_cut_timber, ...]` to zoom the camera onto specific timbers only (pass either `CutTimber` objects or their `.timber.ticket.kumiki_id`); use `unfocused_style=UnfocusedStyle.GHOSTED` to keep the rest faintly visible for context instead of hiding it
- `render_mode=RenderMode.BOUNDING_BOX` for a fast approximate render instead of the fully-cut geometry
- `geometry_style=GeometryStyle.NONE, show_edges=True` for a wireframe-only (hidden-line) render

By default this uses `render_backend=RenderBackend.MATPLOTLIB` (requires `pip install kumiki[render-matplotlib]`), which never opens a window and can be called as many times as you like in the same process. There's also `render_backend=RenderBackend.TRIMESH_PYGLET` (requires `pip install kumiki[render]`), which is correctly z-buffered but opens a real window and is only reliable for the *first* render call in a process on macOS (see the module docstring for why) -- if you use that backend and need several renders in one session, invoke this function from a fresh `python3` subprocess each time rather than calling it repeatedly in a long-lived process.

After taking a screenshot, alwasy make sure to show it to the user in the agent chat window so the user can see your progress.

# Updating Kumiki

Breaking API changes should always be accompanied by a minor version bump, however patch version bumps my introduce breaking behavior changes. In any case, refer to the [CHANGELOG.md](https://github.com/minimapletinytools/kumiki/blob/main/CHANGELOG.md) to see what breaking changes were introduced and fix accordingly. There may also be API deprecations. If deprecated API usage is detected, always update to the suggested new API.

# Common Design Patterns

## locating (measuring) and marking

Use methods in measuring.py to convert "locations" measured relative from one timber into "markings" on another timber which can then return measurements relative to any feature of that timber.
This is very useful as many functions take input parameters in local space of one timber, but we may want to take those measurements from another timber.

## splicing patterns

When members exceed a certain length it may be desireable to splice the member for the following reasons:

- very long timbers are harder to work with physically
- warping is more pronounced on very long timbers
- it is harder to source very long timbers

In these case, a splice joint is used. There are many types of splice joints. You will choose which splice joint to use based on the following:

- directional load requirements of the joint
- which direction the spliced timber will be typically seen from in the structure
- size of the timber being joined
- desired difficulty and complexity of the joint

Here are some typical guidelines:

- for mudsills which are usually bolted to the foundation and experience no loads except during disaster scenarios
    - use `cut_plain_splice_lap_joint_on_aligned_timbers` for simple construction
    - use `cut_lapped_gooseneck_joint_on_aligned_timbers` for premium construction
    - you can even use `cut_plain_butt_splice_joint_on_aligned_timbers` 🫠
- use `cut_plain_butt_splice_joint_on_aligned_timbers` as a placeholder in other scenarios until more splice joint types are added
    - otherwise never use `cut_plain_butt_splice_joint_on_aligned_timbers` as it resists no loads whatsoever

## mortise and tenon joint patterns

### sizing 

As a general rule of thumb, the tenon should be 1/3 the width of the face its entering into in the mortise timber. Specifically, the tenon width and the width of wood housing on either side of the mortise hole should be similar in width. 

Thus, when butting a smaller timber into a larger one, you may want to do a "barefaced" tenon, where one side of the tenon is flush with one face of the tenon timber. Just make sure the side of the timber it is flush with is the side closer to the center of the mortise timber.

The height (the axis that aligns with the length axis of the mortise timber) should be slightly less than the height or width (depending on orientation) of the tenon timber. Bigger tenons are stronger and making it slightly smaller creates a nice lip on the shoulder that looks nicer. 

For angled mortise and tenons, especially when doing corner braces, by default set `bore_mortise_perpendicular_to_face` to `True`

### positioning

Although tenon position argument is specified in the tenon timber's local coordinates, it is often desireable to position the tenon in the mortise timbers coordinate as the positioning of the mortise hole is more structurally impactful. In general

1. if the tenon timber is roughly in the middle (in both length and width) of the mortise timber, just set the tenon to be located at 0,0 for simplicity
2. if the tenon is off to the side width wise (as in, in the orthogonal direction to centerline of the mortise timber), locate the tenon to be at the centerline of the mortise timber 
3. if the tenon is off to the end of the mortise timber, locate the tenon as far away from the end as possible to prevent the mortise from blowing out at the end

If you need to position the mortise from a long face of the mortise timber, you can using measuring.py to locate a distance away from the long face (locate_into_face) on the mortise timber and then mark it onto the tenon timber (mark_plane_from_edge_in_direction) which can then be used to get the relative measurement needed by the joint function.

### pegs and wedges

Pegs are typically 1/3 the size of the width of the tenon face they are entering into. Wedges are typically 2-6mm.

As a rule of thumb, a peg of size X must have at least 1.5*X material in the tenon beyond the peg hole and at least x material between the peg and the shoulder on the mortise timber. e.g. a peg of size 1 inch should be positioned at 1.5" away from the shoulder and the tenon should be at least 3.5" long.

Wedges are usually placed within 1/4 from the outside faces of the tenon. They must always be placed such that the wedge is peprendicular to the grain in the mortise timber such that when you drive in the wedge it pushes in the length direction of mortise timber to avoid splitting it.



### mortise timbers with multiple intersecting tenons

A mortise timber may have several mortise and tenon joints coming into it from different faces. We need to be careful so that the tenon geometry does not intersect in the timber. There are a few ways to deal with this:

- Sometimes, there is enough space to offset the tenons in the length axis of the mortise timber to prevent them from intersecting
- You can make the tenon shorter so that they don't intersect, but there may not be enough space for pegs in this case
- You can use specialized double/triple/quadruple butt joints that are designed specifically for this purpose, but these joints are more complicated

## structure patterns

### posts on mudsills

A very common pattern for a timber framed structure is to lay out mudsills on the perimeter of the footprint with posts on top. See `kumiki_designs/examples/structures/oscarshed.py` for a structure built witth this pattern.

Posts in the middle of mudsills are joined with mortise and tenon joints without pegs, the tenon size must be longer in the length direction of the mudsill and typically 1/3rd the width of the mudsill in the other dimension.

For posts on top of a corner joint, you have a few options:

- rather than place posts directly on the corner, move them inwards a little bit so there is more space to cut joiner (this is what we did in oscarshed)
- use a 3 way corner joint (currently none exist)


### posts on ground with floor beams into posts

A less common and more complex pattern is to have posts directly touching the ground as if the house is on stilts. See `kumiki_designs/examples/structures/tinyhouse120.py` for an example of this pattern

Floor beams connecting into corner posts can be joined with mortise and tenon joints, offsetting the tennons on each beam by a bit so that they do not intersect each other (this is what we did in tinyhouse120)

For beams connecting into non-corner posts, you have a few options:

- let the beam be continuous and split the post in two connecting to the floating floor beam with mortise and tenon joints such that there is a tiny stub post below the beam to support it from below
- use something like the `cut_splined_opposing_double_butt_joint_on_face_aligned_timbers` (complex) (this is what we did in tinyhouse120)

### girts between vertical members

`kumiki_designs/examples/structures/tinyhouse120.py` uses this pattern

### top plates on posts

`kumiki_designs/examples/structures/tinyhouse120.py` and `kumiki_designs/examples/structures/oscarshed.py` use this pattern

### studs go between horizontal members

TODO 
`kumiki_designs/examples/structures/tinyhouse120.py` and `kumiki_designs/examples/structures/oscarshed.py` use this pattern

### braces go between vertical and horizontal members

TODO

# Creating supporting "Models"

Sometimes it may be helpful to have supporting / reference structures in your models, usually of another building. These models DO NOT need to be detailed technical models, they just need to "look about right". For buliding-like supporting structures, follow the procedure

Simple walls:

Buildings are modeled by massive vertical timbers filling its rectangular footprint. 

Fancy Walls:

Bulidings are made using continuous wall panels (like SIPs). Determine the wall width, and then model the house by making massive vertical walls around the bulidings footprint (assuming it matches its exterior walls). You can optionall joint walls with board_butt_joint (TODO amke this joint)

Roof:
Then a roof is modeled with boards slanted boards, and the previous vertical timbers are connected to the roof using plain butt joints. 

Windows:

You can model windows by using free_difference_joint to cut recesses or holes the wall  (todo make this joint, just free house joint except the housed timber isn't included in the final joint (or alternatively, include it but cut it away entirely))
