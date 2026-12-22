---
applyTo: "kumiki/**,tests/**"
---
<!-- 🧑🧑🧑🧑🧑🤖 -->

# Kumiki Library Authoring Rules

## Development Lifecycle

### worktrees and PRs

- The developer will usually be running several agents at once and making changes by hand so be mindful not to commit other changes.
- For smaller things, by default, make changes directly on the main worktree/branch.
- For larger things, by default, make changes directly on the main worktree in a branch so it's easier to test.
- If there is another agent working, then consider making changes on a worktree, but collaborating with the agent in the main worktree is also reasonable.
- If the developer asks for something else always do that instead.
- When opening PRs, always include screenshots demonstrating the relevant changes when possible, especially for joint changes.

### releases
- changes for the next release are tracked in CHANGELOG.md, after each change also update the changelog
- any potential breaking changes should be logged in more detail, otherwise they can be shorter
- updates to examples and patterns can be lumped into one line, for example "updated several patterns"
- prefer patches over minor version bumps when possible, discuss with the prompter if uncertain

## documentation
- docs are marked with 🧑🤖 emojis indicating how much they are human vs agent authored.
- make as many changes as you like to agent authored docs
- be VERY CAREFUL about making changes to human authored portions of docs. You can make changes if the human authored portion is actively incorrect. Always go through a PR if you're modifying these docs. If in doubt, ask your prompter.

## Running Tests

For Python library changes in `kumiki/**` or `tests/**`, always run:
```bash
source .venv/bin/activate
python3 -m pytest tests/ -v
```

Then always run type checking:
```bash
uv run ty check
```

For Kigumi changes in `kigumi/**`, always run the fast baseline tests:
```bash
cd kigumi && npx jest && npm run test:ext:initial
```

If your Kigumi change touches a specific feature area, also run relevant complex tests (targeted when possible):
```bash
cd kigumi && npm run test:ext:complex:grep -- "<feature or test name>"
```

Run the full complex suite before merging broader Kigumi changes:
```bash
cd kigumi && npm run test:ext:complex
```

## Debugging

Write simple kumiki frames to test the changes you are making. You can run the examples you author directly with python and use various methods to inspect the results. Kumiki code always contains "patterns" which are simplified examples of specific features or concepts so oftentimes you can just run the pattern as your test case. Pritn debugging is always an option as well, don't hesistate to do that!

You can use `kumiki.kigumi_at_home` to take screenshots of the frame as well:

```python
from kumiki.kigumi_at_home import render_frame_to_png

render_frame_to_png(frame, "/tmp/my_frame.png")
```

By default this renders the whole frame from a 3/4 isometric angle, auto-framed to fit. Useful options:

- `camera_angle=CameraAngle.TOP` (also FRONT/BACK/LEFT/RIGHT/BOTTOM/ISO_*) for a fixed view
- `focus_timbers=[some_cut_timber, ...]` to zoom the camera onto specific timbers only (pass either `CutTimber` objects or their `.timber.ticket.kumiki_id`); use `unfocused_style=UnfocusedStyle.GHOSTED` to keep the rest faintly visible for context instead of hiding it
- `render_mode=RenderMode.BOUNDING_BOX` for a fast approximate render instead of the fully-cut geometry
- `geometry_style=GeometryStyle.NONE, show_edges=True` for a wireframe-only (hidden-line) render

After taking a screenshot, always make sure to show it to the user in the agent chat window so they know what you are doing


## Key Files

- `kumiki/timber.py` — Core immutable types: `Timber`, `TimberFace`, `TimberLongFace`, `TimberEnd`, etc. All timber-related geometric operations (axes, size, position). All timber-related core APIs and types live here.
- `kumiki/construction.py` — Core construction logic and timber joinery helpers: joining timbers, computing join positions, projecting axes, relationships between multiple members. Canonical location for geometry construction logic beyond simple data definition.
- `kumiki/footprint.py` — `Footprint`, key utility class for positioning timbers and cuts.
- `kumiki/joints/*_joints.py` — Joints are split into separate files by group.
- `kumiki/rule.py` — Math types, units, and math-related utilities. All math code must use these types and helpers.
- `kumiki/measuring.py` — Measure/mark pattern for locating features on timbers and marking things relative to features.
- `kumiki/kiwari.py` — `Kiwari`, the numbers a frame or pattern may be adjusted by in Kigumi: what they are, what they default to, and what they are allowed to be. Declared inside the builder and handed back on the `Frame`, or declared on a `Pattern`.
- `kumiki/csg/` — The CSG system: `cutcsg.py`, `pathcsg.py`, cropping (`edges_on_csg.py`, `cross_sections.py`), meshing (`triangles.py`), carriers (`carriers.py`), feature handles (`feature_paths.py`), where a feature is on its cut timber (`feature_extent.py`), and the feature solver (`feature_solving.py`, `solve_recipe.py`, `dof_solver.py`, `required_features.py`, `assumptions.py`). Imports nothing from `kumiki/drawings/`.
- `kumiki/drawings/` — Drawings: `drawing.py`, `layout.py`, `measure.py`, measuring helpers (`feature_span.py`, `visibility.py`), auto-dimensioning, and `measure_solving.py`, which turns a drawing's measurements into the solver's.
- `kumiki/csg/cutcsg.py` — `CutCSG`: the solid a timber and its cuts make, as primitives and boolean operations, plus the feature system on their boundaries — what can be named, selected and measured to.
- `kumiki/geometry.py` — The unbounded primitives `Point`, `Line` and `Plane`, and their bounded counterparts. Below `cutcsg.py` in the import chain so both the CSG and measuring layers can share them; depends on nothing but `rule.py`.
- `kumiki/identity.py` — How things are named and how much a name can be trusted. Keeps authored names apart from positions, which move whenever something is inserted above them.
- `kumiki/drawings/drawing.py` — The layout of a sheet (`Drawing`, `Viewport`, `Subdivision`).
- `kumiki/drawings/measure.py` — What a pair of features can be measured as, where a dimension attaches, and what it comes to.
- `kumiki/assembly.py` — Assembly constraints and the disassembly solver: which way each member can escape each joint, and in what order the frame comes apart.
- `kumiki/ticket.py` — `Ticket` and friends: immutable labels carrying hierarchy and metadata for timbers, joints and accessories. The `/` in a path becomes a folder in the layer view.
- `kumiki/librarian.py` — Discovery and loading of frame examples and pattern books. Reached through the librarian CLI rather than directly.
- `kumiki/csg/triangles.py` — Triangle meshing and raycasting for `CutCSG`, and the one place exact model values become floats for trimesh.
- `kumiki/blueprint.py` — Export to STL (trimesh) and STEP (exact B-rep via OCP).

## Understanding Kumiki

Please see docs/concepts.md to understand the core concepts and architecture of Kumiki.

## General Coding Philosophy

- Simplicity over performance — straightforward code, minimal indirections through abstract classes
- Clarity over conciseness — the API can be verbose so that what's happening is explicit from the surface
- All data is frozen (immutable); the API should feel like a functional API
  - Python is an implementation detail; this would ideally have been written in a functional language
- NO GLOBALS
- pass caches down the callstack if you have to or work out better designs to avoid global caches

## General Coding Conventions

- Use math types in `rule.py`
- ALWAYS run tests after making changes
- ALWAYS run type checker after making changes
- For Kigumi, ALWAYS run the fast baseline suite first, then add targeted complex tests when the touched feature requires it


## Coding practices for Authoring Geometry

We have our own inhouse CSG representation. Follow these best practices.

1. keep code simple and avoid adding features we don't yet need
2. We MUST support coincident features. Develop comprehensive solutions to address the issue this raises.
3. AVOID pixel pushing (adding small offsets) to address Z fighting and other issues, always solve such problems at the underlying level
5. AVOID ad-hoc fixes to issues in general. Always look for comprehensive solutions


## Coding Conventions for Authoring Joints

Joints involve creating CSG cuts on one or more timbers. A typical joint implementation:

1. Validate input parameters
2. Locate key features (e.g. where the shoulder is for a mortise and tenon cut)
3. Pick a timber to start working on
4. Optionally, create a sensible `marking_space : MarkingSpace` on that timber — a transform from which further calculations can be made from. May be in local or global coordinates (if local, postfix with `_<timber_name>_local`)
    - e.g. for a tenon cut, `marking_space` could be where the tenon centerline intersects the tenon shoulder pointing in the tenon direction
    - for marking spaces inside the timber pointing in the length/−length direction, the `+x` axis should line up with the timber's `+x` axis
    - for marking spaces on the surface of the timber, `+y` should point into the timber
5. Calculate parameters to generate CSG cuts, either from global features, or locally relative to `marking_space`
    - it is often useful to convert back and forth from global and local coordinates. Make sure local coordinates are always clearly marked with the `<timber_name>_local` postfix to avoid confusion
    - there are many helper methods to do this, please see other joints for examples
6. Repeat steps 3–5 until all cuts are done
7. Add relief cuts--in most casees, the standard relief pattern for the arrangement will be sufficient (see relief pattern below)
8. If the joint is at the end of any one of the timbers, set `maybe_top/bottom_end_cut_distance_from_bottom` for that timber to allow the proper rough end cuts to be generated
9. Return a joint object containing the cuts 


### Joint Organization Requirements 

- most joint should have a `basic` variant (see `basic_joints.py`) and 
- each joint variant should have one pattern
- sometimes a joint can have multiple patterns for a single variant if the parameters although for significant differences
- each joint should be documented on the website. See /joint-doc-gen skill


### Joint Style Guide

Function naming rules:
- all joint functions are prefixed with `cut_*`
- joints that produce additional timbers are prefixed `make_*`
- new joints should be prefixed with `*_practice_*` to indicate their signatures may still change

Joint alias rules:
- joints that originate from non-english languages get a prefix in that language
- for japanese joints, support both romaji and kanji/hiragana variants
- if "joint" is part of the naem in the original language, do not postfix with `_joint`, otherwise add it

Postfix to indicate assumptions on the arrangement.
- _on_face_aligned_timbers
- _on_plane_aligned_timbers
- etc..

Argument rules:
- the retun type of all cut_ functions should be `Joint`
- the first argument should always be an `arrangement: Arrangement` object containing all the timbers and parameters for the joint.
- the last argument should alwasy be the relief configuration object IF relief is supported

Variable naming rules:
- ALWAYS postfix markings in global space with `_global`
- Postfix markings in local space with `_{timber_name}_local`, e.g. `some_feature_timberA_local`
- Omit the {timber_name} postfix only if there is exactly ONE timber in the current scope

Use nested functions to create local variable scopes where helpful (especially to keep naming simple).

#### Japanese name aliases

A joint with an established Japanese name gets aliases for it, so it can be called by that name.

- Only alias a name found in a source (a carpentry text, a dictionary such as JAANUS). Don't make one up or translate the English name.
- Put two aliases at the bottom of the joint's file, under `# Aliases for Japanese joint functions`: one in Japanese script and one romanized.
- The alias swaps the Japanese name in for the descriptive part of the function name, and keeps the rest: `practice_` and the arrangement postfix. E.g. `cut_金輪継ぎ_on_parallel_and_face_aligned_timbers` and `cut_kanawa_tsugi_on_parallel_and_face_aligned_timbers`.
- Add `_joint` after a name that doesn't end in `継ぎ` / `tsugi`: `cut_ari_otoshi_joint_on_face_aligned_timbers`, but `cut_kanawa_tsugi_on_parallel_and_face_aligned_timbers`. Don't add `tsugi` to such a name: `継ぎ` means a splice, and a joint where timbers meet at an angle is a `仕口` (shiguchi).
- No short alias (`cut_kanawa_tsugi`): variants of a joint differ by their postfix, so a name without one can only mean one of them.
- Japanese script: as carpenters usually write it, with okurigana (`継ぎ`, not `継`); kana where the name is usually written in kana (`いすか継ぎ`).
- Romanized: Hepburn in snake_case, one word per part of the name, no macrons or doubled long vowels (`shiho`, not `shihou`); `継ぎ` is `tsugi` and `仕口` is `shiguchi`.
- The basic variant gets the same pair with `cut_basic_` in front.
- Export the aliases from the folder's `__init__.py` beside the function.
- Give the name once in the docstring's first line as `(金輪継ぎ / Kanawa Tsugi)`, and use the same Japanese for the `ja` name of the joint's patterns.

#### Basic Joint

Most joints in kumiki has a "basic" variant which "default" away as many of the parameters based on the size of the input timbers. See existing basic joints as an example.

Not every variant needs a "basic" variant. For example, there are many timber alignment variants of cut_mortise_and_tenon_joint but only one basic variant that works for all alignments

### The Joint/Timber Feature tree (TODO rewrite this section so it's not vibe coded and less wordy...)

CutTimbers contain Joints which contain Cuttings which contain a feature tree
These all get assembled into CSG feature tree that can be navigated in the kigumi viewer.

A feature tree has several tiers of labels

1. the timber itself
2. the joint
3. a CSG in the joint
4. a feature on the CSG primitive

the timber is held in a CutTimebr object which contains all Cuttings from joints. Each cutting produces a SolidUnion CSG object labeled by the name of the joint.
CSGs within the jiont are labeled by the joint cutting function.

Give structurally descriptive labels for everything based on the rules below. Not all CSG nodes need to be labeled.

What the viewer shows for a node is its **kind** and its **label** together --
`prism · tenon`, `union · mortise_and_tenon` -- and above it, the joint that made the
cut. So:

- **Do not put the kind in the label.** The label for a `RectangularPrism` is `tenon`,
  not `tenon_prism`. The kind is already displayed beside it.
- **Do not put the joint name in the label.** A joint's identity comes from its
  `JointTicket` and is shown separately. Name the cut mechanically instead:
  `butt_cross_cut`, `miter_cut`, `lap_cut` -- not `plain_butt`.
- **snake_case**, matching the rest of the library.

A `Difference` that represents material coming away is named `<thing>_waste` --
`tenon_waste` is the shoulder half-space minus the tenon, i.e. everything removed
around the tenon. A half-space that bounds a cut by depth is `<thing>_depth_plane`.

**Never nest a label inside itself.** Two nodes with the same label on one path
produce `lap_cut/lap_cut`, which reads as two levels and navigates ambiguously. If a
shavings helper already names the geometry, the cutting around it needs a different
name (`splice_lap_cut` around the helper's `lap_cut`). When a node accumulates more
removed material -- relief, peg holes, clearance -- extend the existing union rather
than wrapping it in a second one with the same label.

`top_end_cut` and `bottom_end_cut` are **reserved**. They are generated by a Cutting's
own `maybe_top/bottom_end_cut_distance_from_bottom`, and using them elsewhere makes an
ordinary plane read as an end cut. A cutting may describe the same plane twice, once as
its `negative_csg` and once as end-cut metadata; both are kept, and a search finds the
first, so the cut the joint authored is the one that answers for the plane.

Helpers in `shavings/` that build geometry take a `label: CutCSGLabel` parameter with a
default naming the kind of cut they make (`lap_cut`, `profile_cut`,
`timber_end_prism_cut`), so callers need not pass one but can say what the cut is for in
their own terms. When several pieces make one cut, name the union and leave the pieces
unnamed rather than repeating the name on each.

Labels are navigable paths, so try not to mess with them too much as they may break things in the future, however breaking labels is still allowed in a patch version bump.

### Joint Feature Tagging Requirements

joint features can be tagged and this is important for passing metadata about each feature

- each CSG feature should be given a sensible name explaining it's purpose or name in the tree, see other joints as examples.
- half plane cuts forming joint shoulder (i.e. the part of the joint that sits flush against the timber it butts up against) are special and must be tagged as a shoulder
- TODO other tags

#### 3d printing clearance

3D printing clearance (`kumiki/csg/print_clearance.py`): mark faces with `with_print_clearance`; on export they move back by the clearance so printed parts fit.
- Every face where two members touch gets clearance on exactly one side, so the gap is never doubled. Seats (shoulders, mortise floors) are not special.
- The hole side takes it: the mortise, housing, socket or notch grows; the tenon, tongue or dovetail stays as drawn.
- Where the hole side's face is the timber's own surface (uncut, or an end cut), the other member's cut face takes it instead. Wrap the joint in `with_print_clearance_on_contacts` to do this; it also unmarks faces that touch nothing.
- Accessory holes (pegs, wedges, keys) take clearance; the accessories stay as drawn.
- Where neither side is a hole (a miter, a lap's split face), pick one timber, usually timber A/1.
- A joint that can't follow these rules sets `print_clearance_unsupported` on its cutting so export warns and leaves it as drawn.

### orientation conventions

Joints parameters are almost always provided in local space of the timbers the joint is being cut on. Often times there will be some ambiguity to which orientation the parameters are taken from. The comments on the parameters should always be extremely explicit about this. In general, go by the following conventions:

- V2 position measurements in the timber's cross sectional planes are taken relative to its centerline with +x towards the RIGHT face normal axis and +y towards the FRONT face normal axis. Notably, we use this convention regardless of which end of the timber we are working on.
- Lateral measurements (perpendicular to the timber's length axis) are also taken relative to the centerline with the + direction in either the RIGHT or FRONT face normal axis.
- In general, if there is any ambiguity, we try to match to the timber's local coordinate system.
- Measurments taken from timber faces have the + sign pointing into the timber which is the opposite direction of its face normal axis.

### Joint parameter conventions

- Symmetric splices, where both timbers take the same cut turned end for end (lap, scarf, kanawa, isuka): locate the joint by its center with `joint_center_relative_to_timber1_end`, a signed distance from timber1's original end, + going into timber1, default 0. The center is the middle of the joint along the timbers, so neither timber is favored and the joint stays put when its length changes.
- Asymmetric splices, where one timber carries the feature and the other the socket (gooseneck): locate the joint by timber1's shoulder with `timber1_shoulder_position_from_timber1_end`, same sign and datum.
- A splice's length is measured along the timbers from shoulder to shoulder, or from shoulder to tip when one timber carries the feature. It never runs to the end of a dado or stub tenon.
- Use front/top_face_on_timberX in the arrangement to determine which face parameters are relative to. Depths are taken along that face's normal axis, and widths across it. 
- Lateral offsets are 0 at the centerline.
- Prefer positioning and sizing relative to joint orientation, and even splitting up pairs of sizes to do this e.g. `tenon_width_relative_to_joint` and `tenon_height_relative_to_joint`
- But if necessary, `V2` sizes and positions are (x, y) along the timber's (RIGHT, FRONT) axes, regardless of which end is being cut. Lateral offsets are 0 at the centerline.
- Insets and depths are positive going into the timber. Typically default 0.
- Use a fraction in [0, 1] when one amount of material is shared between two timbers (`cut_ratio`). Spell out what 0 and 1 mean.
- Optional sizes default to `None` and are worked out from the timber.
- face aligned and plane aligned joints may afford more measurements relative to faces, whereas generic versions may need to rely on measuring from the centerline e.g. `mortise_shoulder_distance_from_centerline_or_centerplane`

### Assertions

In general, any assumption or constraint on the input parameters should be asserted with an informative error message. 
The arrangement classes have several built in checks to help with this. 

### the relief pattern

A relief cut is a cutout in a timber in a joint to create clearance.

Relief cuts are needed such that timbers that extend beyond their perfect timber within (imperfect timbers) can be joined together consistently without collision. They are also used when insetting a timber into the face of another timber. Almost all joints will need relief cuts.

The `relief.py` file contains sets of relief utility methods including a set of scribe-based relief utilities that should work for almost all joints.

Joints should only add relief cuts if necessary (i.e. input timber is imperfect or there is an inset) to avoid CSG bloat.

Note: when a relief cut is made specifically on the receiving timber of a butt joint arrangement, it may be referred to as a "shoulder notch" instead — see `chop_shoulder_notch_on_timber_face`, `chop_shoulder_notch_aligned_with_timber`, and `does_shoulder_plane_need_notching` in `relief.py`.

### the build-a-butt-joint-pattern

Butt joints typically compose of 

- some "tenon" like insertion on the butt timber that inserts into some "mortise" like hole in the receiving timber.
- some shoulder pattern between the butt and receiving timber.
- accessories to complete the joint

These can sometimes be interchanged. The `build-a-butt.py` file deconstructs these operations so they can be composed to build a variety of butt joints. Butt joints should make use of build-a-butt whenever possible.

### pegging

Pegs (AKA draw bores, komisen) are often used in mortise-and-tenon-like joints to tighten the joint. Pegs may be positioned generically for most butt joints based on where the tenon centerline meets joint shoulder using the `compute_peg_positions` function in `build_a_butt.py`.

### Testing Joints

Each joint must have at least one "general" test that:

1. Creates the joint with normal parameters
2. Validates the joint object (right number of cuts, right accessory types, etc.)
3. Picks key points on key features and tests that those points are/are not contained in cut timbers or on their boundary
    - Often done by picking a line through the joint and testing points along it
4. Where appropriate, inspects the returned CSG objects to verify specific cuts (e.g. a `HalfSpace` matching the shoulder)

Additional tests (not required but encouraged):

1. Loop over multiple normal configurations (different timber orientations) — always generalize check functions
2. Test specific parameter effects
3. Test that invalid configurations raise errors
4. Test degenerate / edge cases (e.g. tenon length of 0)

Do not write too many tests that aren't actually testing geometry. We want quality over quantity. Look for tests marked with `# 🐪` for examples of good tests. In particular, look at the ones in `test_plain_joints.py`

Tests marked with a `# 🐪` have been hand verified to be relevant, never mark tests as `# 🐪` unless the user gives the ok. Never delete tests marked with `# 🐪` and be more cautious when modifying them. In contrast, tests not marked with a `# 🐪` can be deleted and rewritten.


### dealing with Z-fighting issues

For the most part the trimesh library should properly deal with overlapping faces and Z fighting type issues but sometimes it fails. In these case DO NOT add small offsets in attempt to resolve the issue. Work together with the developer to find a better way to resolve it. 

CSGs should never make small accomodations for floating epsilon type errors. We may look into more systematic ways to do this in the future.  

## Authoring Patterns and Example Frames

Patterns are simple examples demonstrating joints or other deconstruted concepts in Kumiki. They are intended to be used as a reference source.

a pattern is a function marked with `@pattern`, directly above it. It takes
nothing, or `(k: Kiwari)` if it declares a kiwari of things the user may
adjust, and returns a `Joint`, `Frame` or `CutCSG`:

```python
@pattern("butt_joints/plain_butt_joint",
          kiwari=kiwari(angle=kiwari.angle(degrees(90), minimum=degrees(30))))
def plain_butt_joint(k: Optional[Kiwari] = None) -> Frame:
    ...
```

- pattern should always use canonical arrangement in example_shavings.py when possible. 
- each joint should have at least one pattern
- if a joint has multiple variants, they should all be in a subfolder named after the joint sans-variant
- if a joint has multiple patterns, they should all be in a subfolder named after the joint sans-variant

Patterns should include measurement labels when they match with the joint function arguments. Formulas in the labels are also ok! So a label might be "tenon_width" or it might be something like "arrangement.timber1.size[0]/2 + offset"

### Joint pattern organization

Patterns serve as source references for agents and visual references for people.
Match category folders to `kumiki/joints/workshop/` (`butt`, `corner`, `mixed`,
`splice`, `cross`, `board`, `free`, and `decorative`). Keep basic-wrapper examples
under `basic_joints`, with an example for every basic joint. Give a joint with
multiple variants its own folder. Folders contain variants only: no pattern may
also be the parent path of another pattern.

Use Kiwari for size, position, notching, and peg shape. Use separate variants for
timber angles, alignment requirements, and distinct joint configurations such as
through versus stopped mortises or through versus half-blind dovetails. Ask the
user when a configuration is difficult to express clearly with Kiwari.

When an API has a face- or plane-aligned specialization, show the general method
on angled timbers. Otherwise use axis-oriented, face-aligned arrangements where
the joint permits them. Prefer canonical arrangements from `example_shavings.py`.
Keep builders short enough to read as examples. Development-only patterns may be
removed when they add no useful reference configuration.

Kumiki also ships with a few example Frames that demonstrate how to put everything together. In general, follow agent_usage_instructions.md for authoring patterns and example frames.

### Authoring whole-frame examples

Keep public examples in `patterns/structures/` and development fixtures in
`hidden_structures/`. Use `hidden_structures/development/` for experiments that
are not curated reference designs. Do not create a second hidden collection
inside `patterns/`.

Keep the version-check comment first. Follow it with a module docstring containing:

- **Purpose**: what the example builds and what a reader should use it to learn.
- **Concepts demonstrated — overview**: a short, plain-language list, such as
  simple example, furniture, sawhorse, small/medium structure, standard timber
  frame, non-square construction, axis-oriented and face-aligned construction,
  angled braces, or multiple frames.
- **Concepts demonstrated — details**: identify the actual construction methods
  and useful APIs. Distinguish single-pitch rafters, rafters joined to each other
  at the peak, and rafters supported by a ridge beam. State whether Kiwari controls
  sizing, angles, structural counts/layout, or tool settings; if dimensions are
  source constants, say so. Describe only concepts the file actually demonstrates.

Preserve useful authored recipe notes after this preamble. Keep inline comments
focused on non-obvious construction steps, reference spaces, and dimensions.
Do not duplicate the code in comments or replace authored prose for style alone.

Mark every public or hidden frame entry explicitly with `@frame` and use
`(k: Optional[Kiwari] = None) -> Frame`. A file may contain several visible frames:
give each a useful name and place them intentionally in world space. Resolve
shared parameters from the same Kiwari declaration and return the resolved values
on the corresponding Frame; give independent designs separate declarations.

Add or update the Examples tables in `docs/api_cheat_sheet.md` when an example is
added, moved, promoted, or changes what it demonstrates. Verify discovery and build
all entries affected by the change without deprecation or ignored-argument warnings;
render altered geometry and inspect it. For API-only cleanup, compare member placement,
sizes, and cut geometry before and after the change.
Regenerate the packaged pattern index through `tools/build_pattern_index.py` when
moving files into or out of the public catalog.

### How patterns and frames get discovered

The librarian (`kumiki/librarian.py`) scans source files to find patterns and frame examples without importing them. In short: functions marked `@pattern("group/name")` are a file's patterns, and functions marked `@frame` are its frames (a module-level `example` or `build_frame` still works, with a deprecation warning). See the module docstring in `kumiki/librarian.py` for the exact detection rules and how the pattern-index cache works.
