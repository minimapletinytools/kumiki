<!-- 🧑🤖🤖🤖🤖🤖 -->
# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).
kumiki and kigumi share a single changelog and always share the same major.minor version;
each entry is split into `kumiki` / `kigumi` subsections where relevant.

## [Unreleased]

### kumiki

#### Added
- Pattern `structural/gable_fascia/suitsuki_ogami`: gable fascia boards meeting at the peak with a mitred tongue and
  groove, held by a keyed sliding dovetail batten across their back.
- `cut_practice_x_shaped_dadoed_scarf_joint_on_coaxial_matched_timbers` (貝の口継ぎ / Kai No Kuchi Tsugi): an X through the
  centerline splits the cross-section into four quadrants and each timber keeps two opposite ones as tongues, with a
  ridge on each tongue's tip in a dado in the other's shoulder. The cuts run out to the rough section, so it works on
  round timbers. Also `cut_basic_practice_x_shaped_dadoed_scarf_joint_on_coaxial_matched_timbers`, the Japanese name
  aliases, and a pattern.

#### Fixed
- Drawings of round timbers and other curved surfaces drew an arc wherever a cut's flat face met the curve, even where
  that face lay under material the cut left standing, so a line ran across smooth surface. An arc, or a cut's straight
  line along a barrel, is now drawn only where the surface creases.

## [kigumi 0.9.28] - 2027-01-01

### kigumi

#### Changed
- What Kigumi tells an agent over MCP describes its docs and tools, rather than giving orders, as Claude's connector
  directory asks. Only the desktop app, which has the tool for it, mentions listening for prompts.

## [kigumi 0.9.27] - 2027-01-01

### kigumi

#### Added
- In the browser, agents can connect at one address, `https://mcp.kumiki.build/mcp`, by signing in to Kigumi. Set up an
  agent once and it reaches whichever tab you used last. The agent panel copies the setup, lists connected agents and can
  disconnect them. Each tab's own address is still there, for agents that can't sign in.

## [kigumi 0.9.26] - 2027-01-01

### kigumi

#### Added
- MCP tools have titles, which agents can show in place of their names.

#### Fixed
- In the browser, a tab left open across a release opened blank views. It now checks for a newer release when it is
  used, and offers the reload at once.
- In the browser, an agent's MCP setup stopped working after 24 hours with the tab still open. It now works for as long as the
  tab stays connected, up to 30 days. An hour with no tab connected still ends it.
- In the browser, changing a setting in one tab now changes it in the others. Turning MCP on or off in one tab does the same in
  every tab.

## [kumiki 0.9.23 / kigumi 0.9.25] - 2026-12-26

### kumiki

#### Added
- `cut_practice_tusked_mortise_and_tenon_joint_on_butt_aligned_timbers`: the tusked through tenon for timbers that are not plane-aligned, such as a
  level stretcher through a leaning leg. The timbers must be butt aligned: the tenon runs square to the face it enters. The plane-aligned version
  now calls it.
- The rice dumpling joint takes `timber_1_tenon_length` and `timber_2_tenon_length`,
  for the table form with a hidden long tenon and the form with no tenon showing.
- `cut_practice_round_tusked_mortise_and_tenon_joint`: a round through tenon locked by a tusk. The tenon timber may be
  turned any way about its axis, so it need not be plane-aligned with the timber it goes through, but it must run square
  to that timber's face. A negative `mortise_shoulder_inset` leaves tenon to pass through other timbers first. A pattern
  shows it: `mixed/tusked_mortise_and_tenon/round`.
- `cut_practice_convex_polygon_center_extrusion_decoration`: cuts a convex polygon, drawn on any face, straight into a timber,
  through it or to a `depth`. The polygon's origin is the timber's center seen on that face (the middle of the face),
  not a corner. A pattern shows it: `decorative/convex_polygon_extrusion`.
- `cut_practice_plain_board_joint_on_touching_timbers`: joins the two boards of a `PanelBoardArrangement` where they
  touch, such as boards edge-joined into a panel, with glue alone. The boards come apart along the normal of the shared
  face. A pattern shows it: `board/plain_board`.
- `PanelBoardArrangement.check_touching`: each board touches the next (they share a surface but do not overlap). Also
  `are_timbers_touching` and `find_touching_faces`.
- `join_tenons_on_shared_shoulder`, with `ShoulderTenon`, `rectangular_shoulder_tenon_profile` and
  `dovetail_shoulder_tenon_profile` (build-a-butt helpers): cut several straight tenons standing on one shoulder, and
  their mortises, as one joint. Each tenon is a convex profile on the shoulder, so a dovetail and a rectangular tenon
  can share it. Through or blind.

#### Changed
- **Breaking:** `cut_uniform_finger_corner_joint` and `cut_uniform_finger_splice_joint_on_coaxial_matched_timbers` need
  either `finger_count` or `finger_width`. For the five fingers that leaving both out used to cut, pass `finger_count=5`.
- **Breaking:** the sliding dovetail joints measure `dovetail_angle` from perpendicular, as the other dovetails do: 0 is
  perpendicular. For the same dovetail, pass 90 degrees minus the old angle, so `degrees(10)` for `degrees(80)`. Angles
  over 45 degrees give a warning.
- `use_peg=True` on the basic mortise and tenon joints makes a peg a third as wide as the tenon face it enters, up to
  1.25", one peg width from the shoulder. A 4x4's peg goes from 0.22" to 1". It warns when the peg ends up too close to
  the end of the tenon. For another size, pass `peg_parameters` to `cut_mortise_and_tenon_joint`.
- `cut_practice_circular_arc_cutout_decoration` is renamed `cut_practice_circular_arc_side_cut_decoration`. The old
  name still works and is deprecated.
- The example designs (the sheds, tables, sawhorses, torii, puzzles and cat cot) moved to the `kumiki-designs` package:
  `pip install kumiki-designs`, then `kumiki_designs/examples/`. kumiki keeps the starter frame, the simple sawhorse,
  the Japanese coffee table and the wood character.

#### Fixed
- `cut_mortise_and_tenon_joint`: `set_mortise_shoulder_parallel_to_face=True` picks the mortise timber's long face toward
  the tenon timber. It picked a face beside it, so a tenon entering square raised an error.
- `cut_cross_lap_joint` splits a lap between faces that are not parallel at the crossing. It split it at the middles of
  the faces, which is the wrong depth when the crossing is near a timber's end.
- A mortise bored square to the face (`bore_mortise_perpendicular_to_face=True`) lets the timbers part away from the
  face. They were let move toward each other instead, so some frames could not be taken apart.

### kigumi

#### Added
- The example designs come from the `kumiki-designs` package, installed beside kumiki when a project is set up. They
  show in the Explorer as a `kumiki-designs` group, under their folders. With no project open they are listed too.
- The agent reads the designs with `kumiki_source`, under `designs/`.
- In local development, the Explorer lists the designs of a `kumiki-designs` checkout beside the workspace.

#### Fixed
- The agent panel keeps the newest lines in view when it gets shorter, as when the window shrinks or a phone's
  keyboard opens.

## [kumiki 0.9.22 / kigumi 0.9.24] - 2026-12-24

### kumiki

#### Added
- Oscar's shed comes apart: roof, walls, floor, then mudsills. Boards in a grooved frame now say how they come apart.
- Cut lists: `create_rough_cut_list(frame)` returns the rough stock a frame needs, and `format_cut_list` writes it as a table.
- An agent skill for designing with kumiki: `npx skills add minimapletinytools/kumiki`.

#### Changed
- **License:** kumiki is now under the GNU General Public License, version 3, rather than MPL-2.0. Releases up to and
  including 0.9.21 stay under MPL-2.0.
- Every pull request now needs a signed [Contributor License Agreement](CLA.md), not only those that change kigumi.
- Picking a feature is faster: a drawing's click takes about a third less time.

#### Fixed
- The diagonal keyed splice comes apart in the right order: the key leaves, the timbers slide by the stub tenon depth,
  then they part across their length, either of two ways.
- Meshes no longer keep a paper-thin flap where two cuts meet, as on the kanawa scarf, the diagonal keyed splice and
  the notched two-sided mortise and tenon.

### kigumi

#### Added
- A viewer option to invert up/down when rotating the camera.

#### Changed
- **License:** kigumi is now under the GNU General Public License, version 3, rather than the Elastic License 2.0.
  Releases up to and including 0.9.23 stay under the license they were published with.
- Signing in and out is in **Agent Settings and MCP**, and works with the built-in agent off. Turning the agent off
  hides only its chat and its settings, the OpenRouter key among them.

#### Fixed
- Browser version: an agent's MCP setup keeps working after the page reloads, until the session's 24 hours are up
  or the page has been closed for an hour.
  Connecting is also retried when the network or the relay is briefly unavailable.
- Deleting a project's starter `my_cute_frame.py` no longer empties the frame list for good.
- An agent that asks for kumiki's source just after a project opens gets it, rather than an error about a missing file.
- A frame built before its view had started listening could leave the view empty: what Kigumi sends a view is now held
  until the view says it is ready.

## [kigumi 0.9.23] - 2026-12-22

### kigumi

#### Changed
- Runs with kumiki 0.9.15 and newer again, so opening a project no longer upgrades its kumiki to 0.9.21. On an older
  kumiki, materials are not colored and the agent's `measure` tool does not measure in the 3D view.

## [kumiki 0.9.21 / kigumi 0.9.22] - 2026-12-22

### kumiki

#### Added
- Materials: `material="white_oak"` on a timber's or accessory's ticket is looked up in the frame's `MaterialDatabase`
  (`frame.with_material_database`, `frame.get_material_info_for`, `frame.get_timbers_of_material`). A database holds
  `MaterialInfo` by `MaterialName`, `WoodInfo` for woods, and falls back to built-in materials: common woods, steel and
  brass.
- `cut_practice_board_in_rebate_joint_on_face_aligned_timbers`: a panel of boards dropped into a rebate, an L-shaped
  cut open above, in the timbers around and under it. `PanelBoardArrangement.top_face_on_first_board` says which broad
  face of the boards is the top. Pattern `board/board_in_rebate`. Oscar's shed has a floor of 2x6 boards set this way, one set in each bay between its joists.
- `NukiWedgeStyle.DOUBLE_NO_OVERLAP` for the nuki joint: a short wedge (kusabi) driven in from each side of the post, both
  lying on the nuki. The gap over the nuki is `wedge_small_width`, `wedge_front_stickout` is how far a wedge reaches into
  the post and `wedge_back_stickout` how much of it shows.
- Hammerhead and gooseneck corner joints, the dovetail corner joint with a different profile:
  `cut_practice_hammerhead_corner_joint` (木口蟻 / kiguchi ari) with `SingleHammerheadSizeParameter`, and
  `cut_practice_gooseneck_corner_joint` (鎌枘組み / kama hozo kumi) with `SingleGooseneckSizeParameter`. Each has a
  `cut_practice_single_*` variant taking one size and a `lateral_offset` from the center, a `cut_basic_practice_*`
  variant, and Japanese name aliases.
- `length` on `SingleDovetailSizeParameter`, and `hammer_depth` and `gooseneck_depth` on the new size structs: how far that
  shape is cut along timber2 from timber2's end face. None, the default, runs the whole way through timber1.
- `cut_single_dovetail_corner_joint`: one dovetail, placed by a `lateral_offset` from the center.
- The dovetail corner joint's module is now `kumiki.joints.workshop.corner.profiled_corner_joints`; imports from
  `kumiki` and `kumiki.joints.workshop.corner` are unchanged.
- Pattern `structures/torii`: a torii gate.
- `cut_free_dovetail_joint` says how it comes apart, so a frame's assembly can slide it: either way along a straight
  dovetail, toward the wide end of a tapered one.
- `cut_practice_対角の鍵付き継ぎ_on_aligned_timbers` and `cut_practice_taikaku_no_kagitsuki_tsugi_on_aligned_timbers`: Japanese name aliases of
  `cut_practice_blind_stub_tenoned_diagonal_keyed_splice_joint_on_aligned_timbers`.
- `Frame.with_measurements([Measure(...), ...])`: measurements for the 3D view, written in the frame's code and held in
  `Frame.measurements`. A measurement with no kind is a distance where its two features admit one, else an angle; one with no
  plane takes the plane they leave least open.
- `Note(text, anchor, offset, font_size, box_size, plane)`: a measurement that is only text, at a feature or a point. It goes
  where a `Measure` does: in a drawing's `measurements` by viewport, set flat on the sheet in the sheet's sizes, or in
  `Frame.with_measurements([...])`, laid in the 3D view in its `plane` (the floor, `FLOOR_PLANE`, if it names none) in the
  world's sizes. Text wraps at the box's width and stops at its height. `Measure`, `Note` and `FeatureLabel` are all
  `Measurement`s.

#### Changed
- The Japanese joinery coffee table is made of three woods, so the two timbers at every joint but the one between its
  top boards differ in color, and its middle rafter is lapped onto the plates with X-shaped notches (tasuki gake watari ago).
- `TimberTicket.material`, which nothing read, is a `MaterialName`; text given for it is made one.
- **Breaking:** `NukiWedgeStyle.DOUBLE` is now `NukiWedgeStyle.DOUBLE_OVERLAP`. It is still the default.
- The kanawa tsugi is now `cut_rebated_oblique_and_dadoed_scarf_joint_on_parallel_and_face_aligned_timbers`, and its
  aliases and basic version end the same way (`cut_kanawa_tsugi_on_parallel_and_face_aligned_timbers`,
  `cut_basic_kanawa_tsugi_on_parallel_and_face_aligned_timbers`). The `_on_aligned_timbers` names still work and are
  deprecated. Its module is `rebated_oblique_and_dadoed_scarf_joint`.
- **Breaking:** the kakushi kanawa tsugi is now
  `cut_practice_blind_dadoed_and_rebated_scarf_joint_on_parallel_and_face_aligned_timbers`, with its aliases and basic
  version renamed the same way, and its `middle_cut_lateral_offset` argument (also on the square-timber version) is
  `top_side_middle_cut_lateral_offset`.
- **Breaking:** `scarf_length` of the kanawa tsugi, kakushi kanawa tsugi and hakosen tsugi
  (`cut_rebated_oblique_and_dadoed_scarf_joint_on_parallel_and_face_aligned_timbers`,
  `cut_practice_blind_dadoed_and_rebated_scarf_joint_on_parallel_and_face_aligned_timbers`,
  `cut_practice_L_shaped_dadoed_and_rebated_scarf_joint_on_coaxial_matched_timbers` and their aliases) is measured shoulder
  to shoulder, like the other scarfs, not between the tips of the dadoes. To keep a joint as it was, pass
  `scarf_length - 2 * dado_depth`. The basic versions cut the same shapes as before.
- Every joint pattern is a frame with a proposed assembly (`with_assembly_beta()`), so Kigumi can take it apart. The plain
  butt, tongue and fork, plain miter, cross lap and butt splice patterns keep their joints for it.
- Mitered and keyed lap: the two timbers part straight off the miter face, each moving the same.
- A file of patterns shown together as a grid has a proposed assembly too, and each pattern in it comes apart as it does
  alone: timbers that share no joint no longer set each other's travel, nor take a share of each other's motion.

#### Fixed
- The edges of a wedged mortise can be picked: a flared mortise's, and those where a half dovetail mortise and its wedge
  slot meet each other and the timber's faces. A flared mortise is cut as one `ConvexPolygonExtrusion`, so a blind one's
  corners can be picked too. A half dovetail mortise and its wedge slot are one shape where both run.
- A pick no longer takes an edge or corner off the wood: past the end of an edge, or in the air a cut removed.
- Kanawa tsugi (`cut_rebated_oblique_and_dadoed_scarf_joint_on_parallel_and_face_aligned_timbers`) slides along the scarf until it has gone
  `dado_depth` along the timbers, then leaves sideways, either way, or off the scarf.
- A slide that must go an exact distance stays exact for both timbers when a lone joint's two timbers share it. One of the
  two was stretched by the viewer's spacing before.

### kigumi

#### Added
- Timbers and accessories are shown in the color of their material: a wood tints the theme's timber color, any other
  material shows its own. Themes that give each timber its own color ignore it.
- The 3D view shows a frame's own measurements (`Frame.with_measurements`) beside those made by hand, marked as the code's.
- Agent tool `measure`: measures between two features (a timber's face, a feature `describe` lists, or a selected feature)
  and draws the dimension in the 3D view or a drawing's view, returning the value. It is not saved. Measuring a pair again
  replaces it, which gives a dimension from the code another label or placement; `remove` takes one away.
- Notes (`Note`) are drawn in a drawing's views and, lying in their planes, in the 3D view. They are drawn over the frame, not
  hidden behind it, and cannot be made or moved by hand.

#### Changed
- Needs kumiki 0.9.21 or newer, and upgrades an older one when a project is opened.
- Agent panel: one session per project. The new conversation button and the list of past conversations are gone. A reset button
  in the header deletes the session, after a warning that this permanently destroys the agent's context.

## [kumiki 0.9.20 / kigumi 0.9.21] - 2026-12-19

### kumiki

#### Added
- `cut_practice_cross_lap_joint_with_X_shaped_notch_on_face_aligned_timbers` (たすき掛渡腮 / Tasuki Gake Watari Ago): a cross lap whose
  crossing is divided along its diagonals, each timber keeping the two quarters toward its own ends. With its basic version, Japanese
  name aliases and patterns.

#### Fixed
- Web: a timber whose cutter is not convex and overlaps it (the coffee table's right-hand plate halves) got no geometry, with
  "cannot import name 'Mesh' from 'manifold3d'". The overlap check went through `trimesh.boolean`, which the web build
  cannot run.

### kigumi

#### Added
- Kigumi options (the explorer) ends with "More options...", which opens the options of the frame in view. With no frame
  open it reads "Open a frame for more options".

## [kumiki 0.9.19 / kigumi 0.9.20] - 2026-12-19

### kumiki

#### Added
- Assembly plans: a frame is taken apart by stages written in its code, `frame.with_assembly_beta([AssemblyStage(...), ...])`, in
  disassembly order. A stage names the timbers that leave (`members`, each on its own; an `AssemblyUnit` among them, a set as one rigid whole),
  by reference: the timbers themselves, or lists of them. `Frame.timbers_matching`, `timbers_tagged`, `joints_matching`,
  `joints_of` and `joints_between` look them up by ticket path, tag or the timbers they join. Each stage's motions are solved from the joints at every
  build; a stage that cannot be done is reported with the joints that hold it. `moves=[AssemblyMotion...]` gives slides and turns by
  hand, for the stage or for one `AssemblyUnit`; `override` says how far they are checked (`AssemblyOverride.GUIDE`, all joints;
  `PERSUADE`, all but the ones given in `joints`; `UNCHECKED`, none). `min_travel` gives room (on a stage, or on one `AssemblyUnit`), and every member of a stage
  travels the same distance.
- `try_frame_stage(frame, stage)` solves one stage after the frame's own plan without adding it, and
  `kumiki.assembly.propose_stages` works out a plan, or the rest of one.
- `Joint.assembly`: how a joint comes apart, for one that takes more than one move. `StatedAssembly` writes it as named states
  with the steps out of each (`StatedStep`), in the local frame of a reference member; `AssemblyMotion` is a slide, a turn or a
  screw. `joint.with_assembly_beta(...)` sets it on a joint a cut function returned. Joints that author `assembly_freedom` need no
  change.
- `assembly_in_slides`: a joint's assembly as several slides of one timber in turn, after its accessories leave.
- The Japanese joinery coffee table comes apart in stages: the top with its rafters, the stretchers, the legs, then each set
  into its timbers.
- Oscar's shed (`patterns/structures/oscarshed.py`) has drawings: the whole frame, each wall, the floor, the roof and each
  distinct piece.

#### Changed
- The disassembly solver is replaced, and a frame is only taken apart if it asks: `frame.with_assembly_beta()` with no stages
  gets a proposed plan, and a frame it was never called on has none. In a proposed plan, round after round, every timber that
  can leave does, and timbers that can only leave together are moved at once, straight out from their middle where that works.
  It solves slides and turns about a fixed axis, and moves a timber that stays (a key piece) when that lets another leave. The
  tiny house (`patterns/structures/tinyhouse120.py`) has a plan as an example.
- Assembly: timbers in a stage take turns. A timber can slide part way, stop where one of its joints' steps ends, let
  another timber leave, and go on. A joint part way along a slide allows only that slide. When nothing can leave outright
  the solver searches for the fewest such moves that free something.
- Assembly: moves written by hand (`moves=[...]`) need not take the unit out. They are made and the rest is solved from
  there. A written slide shorter than a joint asks is a stop part way, where it was a problem. The problem "the moves
  written for it do not free it" is gone; one that goes past where a step ends reads "must go no further than".
- Joints that take two moves to come apart say so, in place of one diagonal move that passed through the other timber:
  - Blind housed dovetail (yose ari): slides back into the entry mortise, then lifts out.
  - Nuki joint: lifts off the ridge, then slides out either way.
  - Rebated oblique and dadoed scarf (kanawa), blind dadoed and rebated scarf (kakushi kanawa) and L-shaped dadoed and rebated
    scarf (hakosen): the keys come out, the timbers slide along the scarf until the tongues clear the dadoes, then part
    sideways. Their keys now leave on their own; they used to stay with the first timber.
  These joints' cuttings no longer carry an `assembly_freedom`; `joint.assembly` has the moves.
- Wedged half dovetail mortise and tenon, and the nuki end joint: the tenon leaves along its own sloped side (it rises
  `dovetail_depth` over `tenon_depth`), where it used to leave at the wedge's angle.
- `cut_basic_practice_L_shaped_dadoed_and_rebated_scarf_joint_on_coaxial_matched_timbers`: the dadoes are an eighth of the
  narrower face deep (it was the wider face's). On oblong timbers they were deeper than the keys are wide, so the joint could
  not close up to come apart.

#### Fixed
- Assembly: a joint that cuts one timber only (a decorative cut) no longer warns that it says nothing of how it comes apart.

#### Removed
- `Joint.with_order`: the order members leave in is the frame's assembly plan. `Ordering.order` is unused; `suborder` still puts
  locking accessories first within a joint.
- From `kumiki.assembly`: `JointMemberSpec`, `AssemblyFailure` and `AxisAlignedBoundingBox`. `AssemblyMember`,
  `AssemblyJoint` and `solve_assembly` take the new model's arguments.

### kigumi

#### Added
- The assembly timeline names the stage under the slider, and lists a plan's problems with its warnings.

#### Fixed
- A frame whose joints all state their own assembly (`joint.assembly`) got no disassembly timeline.
- The assembly timeline's warning mark showed nothing on hover. It now shows its warnings, and a click prints them to the
  log.
- A frame that asks for a proposed assembly plan no longer gets a warning mark for having one.

## [kumiki 0.9.18 / kigumi 0.9.19] - 2026-12-18

### kumiki

#### Added
- Example frame `patterns/structures/japanese_coffee_table.py`: a coffee table held together by nine kinds of Japanese joint,
  with the prompts it was written from beside it in `japanese_coffee_table.md`.
- `SlidingDovetailKeyParameters.housing_draw_offset`: moves a locking key's housing in the receiving timber toward
  `front_face_on_butt_timber`, leaving its slot in the butt timber, so the key draws the joint tight like a drawbored peg.
- `cut_practice_blind_dadoed_and_rebated_scarf_joint_on_coaxial_matched_square_timbers` (箱隠し継ぎ / Hako Kakushi
  Tsugi): the blind dadoed and rebated scarf joint for timbers that share a centerline and a square cross-section, which it
  checks. Also `cut_basic_practice_...` and the aliases `cut_practice_hako_kakushi_tsugi_on_coaxial_matched_square_timbers` and
  `cut_practice_箱隠し継ぎ_on_coaxial_matched_square_timbers`.
- `cut_practice_L_shaped_dadoed_and_rebated_scarf_joint_on_coaxial_matched_timbers`: a blind dadoed and rebated scarf with the
  scarf, rebated shoulders and key on two faces instead of one, sized by `scarf_length`, `rebated_shoulder_depth`, `dado_depth` and
  the thickness of the L on each face. Also `..._on_coaxial_matched_square_timbers` (箱栓継ぎ / Hakosen Tsugi) with the aliases
  `cut_practice_hakosen_tsugi_on_coaxial_matched_square_timbers` and `cut_practice_箱栓継ぎ_on_coaxial_matched_square_timbers`,
  `cut_basic_practice_...` for both, and the pattern `splice/L_shaped_dadoed_and_rebated_scarf_joint`.
- `SpliceJointTimberArrangement.check_square`.
- `cut_practice_four_sided_dovetail_splice_joint_on_coaxial_matched_timbers` (四方蟻継ぎ / Shiho Ari Tsugi): the four-sided gooseneck
  with a plain dovetail for each bar, sized by `dovetail_small_width`, `dovetail_angle` and `dovetail_length`, and no dadoes. Also
  `cut_basic_practice_...`, the aliases `cut_practice_shiho_ari_tsugi_on_coaxial_matched_timbers` and
  `cut_practice_四方蟻継ぎ_on_coaxial_matched_timbers`, and the pattern `splice/four_sided_dovetail_splice_joint`.
- `cut_practice_stub_tenoned_scarf_joint_on_aligned_timbers` (台持ち継ぎ / Daimochi Tsugi): a scarf dropped on from above, with a
  hooked step at its middle (`step_length`, `step_angle`), a stub tenon at each tip entering the other timber's shoulder, and two
  square pins through the scarf. Also `cut_basic_practice_...`, the aliases `cut_practice_daimochi_tsugi_on_aligned_timbers` and
  `cut_practice_台持ち継ぎ_on_aligned_timbers`, and the pattern `splice/stub_tenoned_scarf_joint`.
- `cut_nuki_end_joint_on_face_aligned_timbers` also answers to `cut_otoshi_kama_joint_on_face_aligned_timbers`,
  `cut_落とし鎌_joint_on_face_aligned_timbers` and `cut_half_dovetailed_wedged_mortise_and_tenon_joint_on_face_aligned_timbers`,
  each with a `cut_basic_` form.
- `cut_practice_well_floor_joint` (우물마루 / Umulmaru): floor boards spanning two side timbers, a tongue on each board end held in a
  groove in each timber, so the boards slide in along the timbers. The first board, the makjang (막장), is left uncut and drops
  in from above where the timbers are cut open for it (막덮장 / makdeopjang). `make_practice_simple_well_floor` makes the boards too:
  they fill the space between a front and a back timber, flush with the top of the first side timber. Also the aliases
  `cut_practice_umulmaru_joint` and `make_practice_simple_umulmaru_floor`, and the pattern `board/well_floor`.
- Pattern `basic_joints/round_mortise_and_tenon/face_aligned`: a round tenon on a square butt joint.
- `cut_practice_mortise_and_tenon_corner_joint_on_plane_aligned_timbers` takes `bore_mortise_perpendicular_to_face`, which
  cuts the mortise square to the mortise timber's face at a corner that is not square.

#### Changed
- Dovetailed sawhorse router templates: the socket template's four outer corners are cut off, until it measures the same corner
  to corner as side to side at its widest (`trim_outer_corners`, on by default), and the tail template's clamp slot is 2.5 in
  long, up from 1 in.
- `cut_basic_practice_blind_dadoed_and_rebated_scarf_joint_on_aligned_timbers`: the scarf is twice the front face's width
  long (it was twice the top face's), and the dadoes are an eighth of it deep, down from a seventh.

#### Fixed
- `cut_practice_mortise_and_tenon_corner_joint_on_plane_aligned_timbers`: at a corner that is not square the mortise timber ran
  far past the corner, or was cut short of it. It now ends flush with the tenon timber's outer face, as at a square corner. The
  tenon timber's nominal end is its tenon's tip.

### kigumi

#### Added
- Options › geometry: an "edge line darkness" slider takes the theme's edge lines toward solid black, in colour and in opacity.
  At 0 they are as the theme draws them.

#### Changed
- Frame rows in the tree show the lock and eye icons.
- The edge modes "overlay" and "no overlay" are named "xray" and "no xray".
- Opening a shared frame covers the window with a card saying so (app and web) until its tab is there, in place of only
  the status bar's spinner. The card can be hidden.

## [kumiki 0.9.17 / kigumi 0.9.18] - 2026-12-13

### kumiki

#### Added
- `kumiki.viewer.joint_faces.joint_face_triangles`: which triangles of a cut timber's mesh are not on its uncut surface.
- Japanese name aliases that keep `practice_` and the arrangement postfix, with `_joint` after a name that doesn't end in tsugi:
  `cut_koshikake_kama_tsugi_on_aligned_timbers`, `cut_kanawa_tsugi_on_aligned_timbers`, `cut_ari_otoshi_joint_on_face_aligned_timbers`,
  `cut_oire_shiguchi_joint_on_face_aligned_timbers`, `cut_sage_kama_joint_on_face_aligned_timbers`,
  `cut_hako_aikaki_shachi_sen_shiguchi_joint_on_plane_aligned_timbers`, `cut_practice_shiho_isuka_tsugi_on_coaxial_matched_timbers`.
  Each also in Japanese script and with a `cut_basic_` form.
- Deprecated the Japanese aliases that don't follow that form; each names its replacement: the `_tsugi_joint_` ones
  (`cut_kanawa_tsugi_joint_on_aligned_timbers`, `cut_koshikake_kama_tsugi_joint_on_aligned_timbers`), the ones without a postfix
  (`cut_kanawa_tsugi`, `cut_shiho_isuka_tsugi`, `cut_箱相欠き車知栓仕口`), `cut_ari_shiguchi` / `cut_蟻仕口`, and the
  `cut_hako_aikaki_shachi_sen_shikuchi` spelling.
- `cut_practice_blind_dadoed_and_rebated_scarf_joint_on_aligned_timbers` (隠し金輪継ぎ / Kakushi Kanawa Tsugi): a kanawa tsugi
  whose scarf turns a corner, so it shows on the front and top faces and the other two show one square line. Timber1 is the
  tongue and timber2 houses it; the peg hole is blind. Also `cut_basic_practice_...`, and the aliases
  `cut_practice_kakushi_kanawa_tsugi_on_aligned_timbers` and `cut_practice_隠し金輪継ぎ_on_aligned_timbers`.
- `cut_practice_diagonal_gooseneck_with_dadoes_splice_joint_on_coaxial_matched_timbers` (隅二方鎌継ぎ / Sumi Niho Kama Tsugi):
  one gooseneck running through the timber from long edge to long edge, sliding together along that diagonal, with optional dadoes
  at the other two long edges. Also `cut_basic_practice_...`, and the aliases `cut_practice_sumi_niho_kama_tsugi_on_coaxial_matched_timbers`
  and `cut_practice_隅二方鎌継ぎ_on_coaxial_matched_timbers`.
- `cut_practice_four_sided_gooseneck_with_dadoes_splice_joint_on_coaxial_matched_timbers` (四方鎌継ぎ / Shiho Kama Tsugi):
  a gooseneck on every face, sliding together across the section's diagonal, with optional dadoes at the long edges. Also `cut_basic_practice_...`,
  and the aliases `cut_practice_shiho_kama_tsugi_on_coaxial_matched_timbers` and `cut_practice_四方鎌継ぎ_on_coaxial_matched_timbers`.
- `extrude_profile_obliquely` in the shavings: convex polygons drawn on one plane and swept along a direction not square to it.
- `cut_practice_double_faced_halved_rebated_and_oblique_scarf_joint_on_coaxial_matched_timbers` (いすか継ぎ / Isuka Tsugi):
  a scarf halved through its thickness with each half cut on the opposite diagonal. Also `cut_basic_practice_...`,
  and the aliases `cut_practice_isuka_tsugi_on_coaxial_matched_timbers` and `cut_practice_いすか継ぎ_on_coaxial_matched_timbers`.
- Lapped gooseneck splice patterns: `without_stub_tenon` and `with_stub_tenon` (one stub tenon as wide as the neck).
- `FeatureLabel`: text naming one feature, such as a timber face or end, placed automatically
  (`drawings.label_placement.place_label`). `nominal_face_feature` anchors one on a timber's nominal face or end.
- `cut_half_lapped_stub_tenoned_dovetail_joint_on_face_aligned_timbers` (腰掛目違い蟻継ぎ / Koshikake Mechigai Ari Tsugi): the lapped gooseneck
  with a plain dovetail for its tongue, sized by `dovetail_small_width`, `dovetail_angle` and `dovetail_length`. Also `cut_basic_...`,
  `cut_basic_half_lapped_dovetail_joint_on_face_aligned_timbers` (no stub tenon), the aliases
  `cut_koshikake_mechigai_ari_tsugi_on_face_aligned_timbers`, `cut_腰掛目違い蟻継ぎ_on_face_aligned_timbers` and
  `cut_こしかけめちがいありつぎ_on_face_aligned_timbers`, and the patterns `splice/lapped_dovetail_splice_joint/...`.

#### Deprecated
- `cut_half_blind_tenoned_dadoed_rabbeted_scarf_joint_on_aligned_timbers` and `cut_basic_half_blind_tenoned_dadoed_rabbeted_scarf_joint_on_aligned_timbers`: the old names of the kanawa tsugi. Use
  `cut_rebated_oblique_and_dadoed_scarf_joint_on_aligned_timbers` and `cut_basic_rebated_oblique_and_dadoed_scarf_joint_on_aligned_timbers`.

#### Changed
- Renamed `cut_uniform_finger_splice_joint` to `cut_uniform_finger_splice_joint_on_coaxial_matched_timbers`; the old name is deprecated.
- `cut_practice_blind_dadoed_and_rebated_scarf_joint_on_aligned_timbers`: new `rebated_shoulder_width` (the peg hole's width
  along the scarf; unset, `rebated_shoulder_depth`, a square hole) and `top_dado_width` (the tip tongues' thickness as seen on
  the top face; unset, the front dado width). With a hole that is not square, the peg is a `CSGAccessory`, not a `Peg`.
- `cut_basic_practice_blind_dadoed_and_rebated_scarf_joint_on_aligned_timbers`: new proportions. With WF the width of the front
  face and WT that of the top face: scarf 2 WT long (was 4 WF), peg hole WF/6 wide and WF/7 deep (was WF/5 square), dadoes
  WF/7 deep (was WF/5).
- Symmetric splices are located by their center, as the kanawa tsugi is: `joint_center_relative_to_timber1_end`, the distance from
  timber1's end inward to the middle of the joint, default 0.
  - `cut_practice_four_face_oblique_scarf_joint_on_coaxial_matched_timbers` and
    `cut_practice_double_faced_halved_rebated_and_oblique_scarf_joint_on_coaxial_matched_timbers`: replaces
    `timber1_valley_position_from_timber1_end` (the center is that less half of `scarf_length`). Their basic versions now center the
    scarf on timber1's end.
  - `cut_practice_blind_stub_tenoned_diagonal_keyed_splice_joint_on_aligned_timbers`: replaces
    `timber1_shoulder_position_from_timber1_end` (the center is that less half of `lap_length`). The default moves from timber1's
    tenon tip at its end to the lap centered on its end.
  - `cut_plain_splice_lap_joint_on_aligned_timbers`: new keyword `joint_center_relative_to_timber1_end`;
    `top_lap_shoulder_position_from_top_lap_shoulder_timber_end` is deprecated and now optional.
  - `cut_plain_butt_splice_joint_on_aligned_timbers`, `cut_uniform_finger_splice_joint` and `cut_basic_finger_splice_joint`:
    new keyword `joint_center_relative_to_timber1_end`; `splice_point` is deprecated. With neither, the joint is still at the
    midpoint between the two timber ends.
- `cut_basic_lapped_gooseneck_joint_on_aligned_timbers`: shorter neck and longer head (length = width,
  head_length = 3/4×width), and a lap of 1/2×width.

#### Fixed
- A cut timber is meshed in its own frame and then moved to its place: a timber turned off the world axes no longer gets
  zero-area triangles where cuts share a plane (the lapped gooseneck on a post turned 30 degrees had 29).
- A cutter that is not convex no longer leaves slivers where it lies in a face of the timber, when the two round to
  different planes (the lapped gooseneck's waste around its neck, meshed in world coordinates).

### kigumi

#### Added
- The explorer's filter is a fuzzy search: every word must be found, in any order; a row is also found by its file, its pattern path, its tags and its names in other languages; by the first letters of its words ("kkt" for kakushi kanawa tsugi); and with one typo in a word of four letters or more.
- Options › geometry › joints: "shade joint faces" draws every face a joint cut in a second colour, apart from the timber's own faces.
- The agent, and agents over MCP, can export a view's frame or one timber of it with an `export` tool: STL, 3MF, OBJ or STEP,
  with print clearance and scale. On the desktop it returns the files written; in the browser they download.
- In the browser, an export downloads under its frame's name (`my_frame.stl`, `my_frame-post.stl`), several files as one .zip,
  and says "Downloaded …". STEP isn't offered there, where it can't be written.
- Skills: one in `docs/skills/kumiki-<name>/` ships with kumiki's docs, and Kigumi can carry its own (`kigumi-*`). Kigumi copies them into a
  project's `.claude/skills/` and `.agents/skills/`, touching only the folders it manages; `kumiki_source` lists them, and each is served
  as an MCP prompt.
- `kumiki_source` reads the docs Kigumi carries when no project is open.

#### Changed
- Phone layout: the timber, joint and drawing lists are more compact (shorter rows, smaller text), and the way back up a list is a
  labeled Back button at the header's right.
- The prompt-here box has a close button (×) at its top right.
- Agent panel: a request shows a pill for what it was sent with (the selection of a prompt-here request, or its images); a
  click on the pill shows it. Images stay viewable in a conversation opened again.
- Phone layout: the open agent sheet has a handle at its top: dragged, the sheet is made taller or shorter (dragged to the
  bottom, it folds); tapped, it goes as tall as it can, or back.

#### Fixed
- Phone layout: the agent sheet opened again is where it was left, with the jump-to-latest button if that is not the end.
- A measurement just made is drawn straight away, not only once the runner has answered.
- A sliding dimension set off in a lane keeps its anchors on its features while it is dragged.

## [kumiki 0.9.16] - 2026-12-10

### kumiki

#### Changed
- Renamed `cut_practice_diagonal_keyed_splice_joint_with_blind_stub_tenons` to
  `cut_practice_blind_stub_tenoned_diagonal_keyed_splice_joint_on_aligned_timbers`, and
  `cut_four_face_oblique_scarf_joint_on_coaxial_matched_timbers` to
  `cut_practice_four_face_oblique_scarf_joint_on_coaxial_matched_timbers` (its basic version to `cut_basic_practice_...`).
  The old names are gone.

## [kumiki 0.9.15 / kigumi 0.9.17] - 2026-12-10

### kumiki

#### Added
- `cut_practice_diagonal_keyed_splice_joint_with_blind_stub_tenons`: a half-lap splice split along the diagonal, locked
  by a key through the lap and blind L-shaped stub tenons.
- `cut_four_face_oblique_scarf_joint_on_coaxial_matched_timbers` (四方いすか継ぎ / Shiho Isuka Tsugi): both timbers take
  the same cut, oblique on all four faces, and their prongs scissor together. `cut_basic_...` sizes it from the timbers.
- `SpliceJointTimberArrangement.top_face_on_timber1`, and `check_coaxial_and_matched()`.
- `Analysis`: what has been worked out about a frame's timbers and CSG, held by whoever is doing the work and passed
  to the functions that take an `analysis`. A finishing routine gets one as `finishing.analysis`. Taking one, all
  optional: `CutTimber.feature`, `.face`, `.edge` and `.corner`, `Joint.feature`, `Frame.cut_timber_of`,
  `.resolved_timber_path_of`, `.cut_timber_at` and `.with_drawings`, `with_placed_dimensions`, `plan_drawing`,
  `piece_drawing`, and the drawing, visibility and picking functions under them.
- `CutTimber.get_triangle_mesh_global(analysis)`: the cut timber as a mesh in world coordinates.

#### Changed
- Nothing worked out about a frame is kept in module-level tables or on its objects any more: it is kept in an
  `Analysis` or not at all. A function given none works out what it needs each call, so drawing code that makes many
  calls should pass one. The 12x16 shed's drawings finish in 2.3 s in Kigumi, from 4.0 s.
- A missing feature's "did you mean" list is worked out only when the error is read.
- A drawing view is fitted to each timber's mesh, not to lines sampled through it: a brace's or a miter's long point is
  no longer left a few millimetres outside, and the mesh is one the drawing already makes. The 12x16 shed's drawings
  finish in 1.95 s in Kigumi, from 2.3 s.
- Meshing a cut timber is about a fifth quicker: readying cutters whose faces coincide works out each one's face planes
  once, and skips cutters that coincide with nothing. The meshes are the same.
- Placing a drawing's dimensions marks where the work is on the sheet from one side of each mesh, not both; the
  12x16 shed's drawings finish in 1.75 s in Kigumi, from 1.95 s.

#### Fixed
- A band edge through an arc's pole crosses it at the pole, not a float hair inside: a path extrusion's mesh no longer
  has a sliver in its wall, which manifold3d 4 refuses (the profiled corner end failed to mesh).

### kigumi

#### Added
- In the browser, Python runs in workers of its own: a frame busy in a long finishing routine no longer holds up opening another frame or switching project. A spare worker starts when the first is busy.
- A ? button in the title bar opens About, in the app and the browser: the website's About text, links to GitHub, Discord and
  GitHub Discussions, then the version and licences. The app's About Kigumi menu item opens the same window.
- The browser version has the Kigumi logo in its top left corner.
- Kigumi in the browser loads each release from its own folder, so the browser cache never mixes two
  releases' files, and an open page shows the Update button when a newer one is deployed (reloading into it).
- An example frame's tab has Duplicate to Workspace at the right of the tabs, in the app and the browser.
- The popup after sharing a frame has Copy Link beside Open Link.
- The prompt-here box has a copy prompt button: what you typed and what is selected, as a prompt for an agent outside Kigumi.
- Duplicating an example or pattern with no project open copies it into the default project, setting that up the
  first time (the app and the browser).
- While a frame's finishing routines (its drawings) run, "finishing design..." shows at the viewer's bottom right.
- The viewer options' save button is greyed out until an option changes, and says "options saved" beside it once
  clicked. A reset button beside it puts every option back to its default (save to keep it).

#### Changed
- Needs kumiki 0.9.15 or newer, and upgrades an older one, for the arc mesh fix.
- The runner keeps one kumiki `Analysis` per loaded frame and passes it to every kumiki call, so the view's meshes,
  the drawings and picking share what has been worked out. With a kumiki older than this, it passes none.
- About says Kigumi is under the Elastic License 2.0; the app's said MPL-2.0.
- The app and the browser no longer list Go to Kumiki Website in the explorer; About links to it. VS Code keeps it.

#### Fixed
- In the browser, the Kumiki version row says it comes with Kigumi, rather than that a newer one couldn't be checked for.
- A tool's extra accessories shown while the frame's meshes were still loading into the view were removed again once
  they had loaded.
- Closing a frame, or switching project, waits at most half a second for its runner to shut down, then ends it: one busy in a long finishing routine no longer holds the app up.

## [kumiki 0.9.14] - 2026-12-06

### kumiki

#### Added
- `with_print_clearance_on_contacts(joint)`: where a joint's cut face touches another of its timbers' uncut faces, or
  an accessory, the cut face takes the print clearance, since the other side can't; a marked face that touches nothing
  (a flush end) is unmarked. The cross laps, laps, tongue and fork, finger, dovetail, gooseneck and the rebated scarf
  use it.
- The mitered and keyed lap and the multi cross lap mark their faces for print clearance, and no longer warn on export.
  The keyed lap's key slots take it too.
- The plain butt joints and the plain butt splice take print clearance on the butting end.
- `Frame.with_drawings(drawings)`: the frame with drawings added, checking only those against its timbers.
- Any kiwari parameter takes `hidden=True`, which keeps it off the kiwari pane; the frame still reads it.
- Dovetailed sawhorse router templates: `clamp_clearance` is hidden. New defaults: `top_depth` 7 mm,
  `supports` 1, `clamp_depth` 9 mm, runouts 40 mm wide and 20 mm narrow, bushing offsets 1/4" (beam) and
  7/16" (leg).

#### Changed
- The shed example is now "12x16 timber frame shed", based on Jack Sobon's iconic 12x16 shed: its top plates end at
  the gable walls, its rafter pairs are evenly spaced, and the East wall has a second doorway.
  Its file is now `patterns/structures/12x16_shed.py` (builder `shed_12x16`), and the corner posts' tenons into the
  plates are narrower and set in from the plates' ends, which no longer overhang them.
- **Breaking:** a `CutTimber` and a `Frame` can't be changed once made. A `CutTimber` refuses assignment to its
  attributes, and `cuts`, `joints`, and a frame's `cut_timbers`, `accessories`, `footprints`, `drawings`, `tools` and
  `source_joints` are tuples whatever sequence was passed in. Reading, indexing and iterating are as before; `.append`,
  `== [...]` and `+ [...]` on them are not. Make a new one instead (`dataclasses.replace(frame, ...)`).
- A frame's finishing work no longer checks every earlier drawing again for each one added; the shed's 31 drawings
  finish in 3.9 s in Kigumi, from 5.8 s.
- The dovetailed sawhorse's beam router template guides all four sides by default, with its opening's corners
  chamfered (`chamfer_exiting_corners`). `sides` picks 2 sided instead: open between the left and right rails down
  to the bottom of the cut, so the bit can run past the ends without cutting it.

#### Fixed
- Print clearance moved a marked extrusion's bottom cap inward instead of out, leaving faces such as one wall of a through
  mortise without clearance.
- An angled mortise and tenon's print clearance marked the box bounding its shoulder housing, so the mortise timber's
  outside faces were marked too.

## [kumiki 0.9.13 / kigumi 0.9.16] - 2026-12-04

### kumiki

#### Deprecated
- Generated drawings: `with_auto_drawings`, `with_drawings`, `plan_drawing` and `piece_drawing`. Draw by hand (`Drawing`, `Measure`).

#### Changed
- The dovetailed sawhorse example no longer generates drawings.
- `kumiki/joints/workshop/cross/plain_cross_lap_joint.py` is now `cross_lap_joint.py`.
- `cut_plain_cross_lap_joint` is `cut_cross_lap_joint` with scribe relief; its joints' type is now `cross_lap`.
- The timber frame shed example makes its drawings in a finishing routine, so Kigumi shows the frame without waiting for them.
- Placing a drawing's dimensions is faster: each timber's extent and mesh are worked out once for all the drawings it is in, and the
  sheet cells a timber covers are marked all at once. The shed's drawings now take about 3 seconds to dimension, down from about 9.

#### Added
- `cut_practice_nuki_joint_on_plane_aligned_timbers`: a rail through a mortise in a post, wedged from above with one wedge or an
  opposing pair (`NukiWedgeParameters`, `NukiWedgeStyle`), and optionally notched over a ridge in the mortise floor.
- `cut_nuki_end_joint_on_face_aligned_timbers`: a rail ending in a post as a wedged half dovetail the rail's full width.
- Basic versions of both, `cut_basic_practice_nuki_joint_on_plane_aligned_timbers` and
  `cut_basic_nuki_end_joint_on_face_aligned_timbers`, with patterns, joint drawings and entries on the website's joints page.
- `cut_cross_lap_joint`: a cross lap whose mouths (`timber_1_mouth_width`, `timber_2_mouth_width`) may be narrower than
  the timbers they receive, with `CrossLapJointDiagonalReliefConfig` relief: the wood around where the mouths cross
  is divided between the timbers along diagonals to the corners where their side faces meet, perfect or rough
  (`CrossLapDiagonalMarking`). `cut_simple_cog_cross_lap_joint`: a cog, lapped only into timber1. Both have patterns, basic wrappers
  (`cut_basic_cross_lap_joint`, `cut_basic_simple_cog_cross_lap_joint`: mouths 4/5 of the timber they receive),
  and a diagram on the website's joints page.
- The timber frame shed example has shop drawings, dimensioned by hand: an overview and one sheet per distinct piece.
- `cut_practice_circular_arc_cutout_decoration`: an arch cut into a long face partway along a timber, with a pattern.
- The sawhorse example has arches under its feet and its top beam's ends cut at 75 degrees.
- Print clearance: `with_print_clearance` marks a CSG's faces, some faces by name, or a joint's cuts (`on=` a timber);
  `export_cut_timber_stl`, `export_frame_stl` and `export_frame_3mf` take `clearance=` and move the marked faces back by
  it, leaving faces blended into the body.
- The joint functions mark their house side for print clearance: mortises, sockets, forks, grooves and housings
  take it, tenons, pegs, keys and wedges don't. A symmetric joint (laps, miters, finger joints) takes it on one
  timber. `with_print_clearance` also takes a `Cutting`, marking its whole cut.
- `Cutting.print_clearance_unsupported`: a joint that can't mark itself for print clearance yet says so, and
  exporting it with a clearance warns: the mitered and keyed lap and the multi cross lap, for now.
  `without_print_clearance(cutting, reason)` takes a cut's marks off and tags it.
- Print clearance moves a loft's faces, and an extrusion with a repeated corner no longer fails to export.
- `check_timbers_intersect()` on the butt, corner, splice and cross arrangements: whether the two timbers
  overlap at all, a timber that ends in the joint taken as extended past its ends.
- Every export function takes `scale=`, a ratio, for scale models; the print clearance is not scaled.

### kigumi

#### Added
- A print clearance field in the export options, for STL and 3MF exports and a member's STL.
- A "scale output by" field in the export options, for every format.
- Options can explain themselves in a tooltip on hover.
- Make a Copy on a shared frame with no project open copies it into the default project, setting that up the
  first time (the standalone app and the browser).
- Copy to Another Project… on a frame copies it, with its measurements and parameter values, into a recent
  project, renamed on a clash, and says what it uses from its project that wasn't copied (the standalone app).

#### Changed
- Drawing views dash their dotted lines on screen: thinner, sparser, and even at any zoom or slant.
- Needs kumiki 0.9.13, and upgrades an older 0.9 on open.

#### Fixed
- The VS Code extension failed to activate: a file it needs was left out of the package.
- A sliding dimension set off from its features stays set off while it is dragged.

## [kumiki 0.9.12 / kigumi 0.9.15] - 2026-12-01

### kumiki

#### Changed
- Finding an outline's seams is faster.

#### Deprecated
- `cut_basic_mortise_and_tenon_joint_on_face_aligned_timbers`: use `cut_basic_mortise_and_tenon_joint`.
  - Migration: `cut_basic_mortise_and_tenon_joint_on_face_aligned_timbers(tenon, mortise, end, use_peg=...)` becomes `cut_basic_mortise_and_tenon_joint(ButtJointTimberArrangement(tenon, mortise, end), use_peg=...)`.
- `cut_basic_wedged_half_dovetail_mortise_and_tenon_joint_on_face_aligned_timbers`.

### kigumi

#### Added
- Stylized themes (paper, wood, toy, chrome and others) with their own backdrops, lighting and timber textures. The timber grain checkbox becomes a choice of texture.
- Prompt here: a button beside the selection that asks the agent about it. In the desktop app the prompt can go to an agent connected over MCP instead.
- A frame that fails to load says why it may have (last edited by an agent, written for an older kumiki, or broken) and offers to ask the agent to fix it.
- Agent: `open_project` can open a default project, made the first time, for when none is open. A broken shared frame can be fixed in a copy.
- Share links open in the browser version, which offers to open them in the desktop app.
- Phone: lists of timbers, joints and drawings from the frame's menu.

#### Changed
- Frames load faster: a drawing's lines are worked out when a drawing shows the timber.
- The options and kiwari panels are plain lines rather than pills and cards.
- Every button shows being hovered and pressed.
- The Workshop theme's timbers have a faint diagram of their grain.

#### Fixed
- Save could not be pressed after deleting the last 3D measurement.

## [kumiki 0.9.11 / kigumi 0.9.14] - 2026-11-27

### kumiki

#### Added
- Drawing layouts as data the viewer edits (`kumiki.drawings.layout`).
- An angle's `Offset` is the radius of its arc.

#### Fixed
- Joints with swept cuts (mortise and tenon, dovetails, laps and more) failed to mesh with "No module named 'scipy'" in an environment without scipy, since 0.9.9.

### kigumi

#### Added
- Edit a drawing's layout on the sheet: select, move, resize, split, dock, float and delete views, with undo and redo, from a button in the sheet's top right.
- Drag an angle's arc nearer to or further from its corner, down to a least radius.
- Lock or hide a whole frame from its header in the tree.

#### Changed
- A measurement made in the viewer, or given to a view, is marked as not matching a view that looks at the back of its plane.
- Reference faces are tinted light blue and outlined in a deeper shade, so one seen edge-on still shows.
- An angle's flip is saved on the measurement itself, not its placement. A flip saved by an earlier kigumi is ignored; flip the angle again.
- Needs kumiki 0.9.11 or newer.

## [kumiki 0.9.10 / kigumi 0.9.13] - 2026-11-26

### kumiki

#### Added
- Drawings by hand in code: `View.of_face(timber, face)` / `View.world(...)` with a scale and centre, dimensions placed with `Auto`, `Offset` or `Beside(side, lane)`, and `with_drawings(frame, edit)` to change the generated drawings in code.
- Find features by name: `joint.feature(name, index=)`, and `CutTimber.feature`, `.face`, `.edge` and `.corner`.
- `unknown_features(frame, drawing)`: what a hand-dimensioned drawing leaves unknown.
- Drawing viewports are named by `id` or label instead of position; positions are still read.
- A square peg hole names its centre planes, as a round one names its axis.
- Hand-made drawings for the starter frame and the cat corner cot; measured reference drawings for the workshop joint catalog. New pattern: wedged twin-tenon bench.

#### Fixed
- Picking in a drawing takes what is nearest the pointer, and a click beside a drawn line takes that line, from either side.
- The solver handles a midplane whose two planes face the same way.

### kigumi

#### Added
- The Linux app: a `.deb` (x64 and arm64) and an AppImage (x64 and arm64), which updates itself and takes sign-in links.
- Drawing reference lines show where measured, always, or not at all.
- An agent tool that lists a timber's features for drawings.

#### Changed
- X-ray shows by default in drawings.
- Lines on a drawing sheet keep a steady width as it zooms, thickening only between 0.6 and 2 times their set width.
- Needs kumiki 0.9.10 or newer.

## [kumiki 0.9.9 / kigumi 0.9.12] - 2026-11-21

### kumiki

#### Added
- Finger joints: `cut_uniform_finger_corner_joint` / `cut_uniform_finger_splice_joint` for box corners and end splices, sized by finger count or width, and `cut_basic_finger_corner_joint` / `cut_basic_finger_splice_joint` sized from the board section.
- `cut_dovetail_corner_joint` supports corners at any angle, not only square ones.
- `FauxTimber`: cut joints on rectangular stock that has been reoriented.
- Wedged mortise and tenons: a sized kerf with flared mortise walls, paired wedges (`paired_edge_inset`), how far a wedge stands proud (`wedge_extra_length`), and wedges that spread along the receiving timber's grain by default. New pattern: through wedged tenon.
- SVG export of measured drawing sheets, keeping cylinders and arcs as true curves.
- Generated drawings place their dimensions clear of the work and of each other.
- A feature can prefer several measurement partners. Every dovetail's flanks are measured from its wide face.
- Oscar's shed has 1x6 board walls on its sides and back.

#### Changed
- `measured_against(properties, *partners, datum=...)` takes any number of partners, and `datum` is keyword-only. `FeatureMarkingSpec.mark_relative_to` is a tuple.
  - Migration: `measured_against(props, "shoulder", Datum.AVOID)` becomes `measured_against(props, "shoulder", datum=Datum.AVOID)`.

#### Fixed
- Cuts whose faces coincide with the timber's, or each other's, at an angle no longer leave thin slivers or flaps in the mesh (for example the angled dovetail corner).
- A timber left open past its end cut is meshed only as far as the cut needs, not 100 m.
- Restored timber end cuts are checked against the finished solid.

### kigumi

#### Added
- Optional wood grain on timbers.
- Export a measured drawing sheet as SVG; the viewer's drawing settings apply to the export.
- Agent: a drawings tool lists a frame's drawings and opens one.

#### Changed
- Themes: Workshop (the new default, in the headless renderer's colours), Forest Mist, Dusk and Slate Night. Cream, Sky, Warm White, Linen, Bloom, Tide and Sunbeam are gone; a saved choice of one falls back to Workshop. Dropdowns and buttons in the options panel follow the theme.
- The options panel is reorganized, and timbers' reference edges and adjacent faces can be highlighted.
- Agent: `describe_panel` lists the panels; `list_panels` is gone.
- Needs kumiki 0.9.9 or later.

#### Fixed
- Picking a face two cuts share near one cut's edge; a tilted drawing view springs back after a trackpad scroll or gizmo drag.

## [kumiki 0.9.8 / kigumi 0.9.11] - 2026-11-19

### kumiki

#### Added
- Names in several languages for the sidebar: `@pattern(..., name={"en": ..., "ja": ...})`, `pattern_folders(...)` for pattern folders (kumiki's own in `KUMIKI_PATTERN_FOLDERS`), and a file's `__title__`. Every shipped pattern, folder and example has English and Japanese names.
- `cut_basic_practice_simplified_rice_dumping_joint(arrangement)`: the practice rice dumpling (zongjiao) corner, a three-way miter locked by a post, sized from the stock.

### kigumi

#### Added
- The browser version on a phone: one frame fills the screen, with its kiwari, options and drawings in a menu at the top left, the project's frames, examples and patterns behind ☰ at the top right, and the agent in a sheet along the bottom. Examples and patterns open read-only with a Back button to the frame you were on. `?layout=desktop` or `?layout=phone` picks a layout.
- Touchscreens: one finger orbits, two fingers pan and pinch to zoom, a tap selects and a long press opens the timber's menu.
- Trackpads: a pinch zooms smoothly. A view option makes a two-finger scroll orbit (shift pans) instead of zooming.
- A view option hides the mouse controls hint.
- On a phone, New frame at the end of the frames list opens the agent with a prompt to finish: "Please make a new design: ".
- Sending a prompt while signed out keeps what you typed and offers GitHub and Google sign-in, or connecting your own agent over MCP.

#### Changed
- The sidebar shows patterns, pattern folders, pattern books and example frames by their names, in Kigumi's language.
- The mouse controls hint is a little larger.
- In a drawing, a Back to 3D button sits over its top-left corner, and the one in the selection panel stands out.
- A drawing's panel is headed "📏 measurements", its viewports and members lists start closed, and clicking a viewport in it selects that view.
- Clicking a pattern book's folder in the sidebar opens or closes it; it no longer opens every pattern in it.
- The agent's longest step is 32k by default, with 64k and no limit offered; 8k is gone.
- Only the installed app takes kigumi:// links, so a run from source no longer catches share and sign-in links.

#### Fixed
- Closing a frame's view while a pattern from it is open no longer stops the pattern's view.
- A frame first fits the view across its width too, so it isn't cut off on a tall window.
- A drawing's centerlines and perfect faces are dashed lines that look the same at any zoom, instead of bars across the line when the sheet is zoomed.
- A viewer in a hidden tab no longer redraws into a 0×0 canvas, which flooded the app's output with GL_INVALID_FRAMEBUFFER_OPERATION errors.
- Shipped patterns that share a last path segment within one book (such as the three `face_aligned` patterns in basic joints) each get their own row.
- A view whose frame file is deleted keeps its last build instead of failing to build it.
- Closing a view while it opens no longer logs an error.

## [kumiki 0.9.7 / kigumi 0.9.10] - 2026-11-17

### kumiki

#### Changed

- Warnings point at the line in your frame that caused them, and name the timber, instead of a line inside kumiki.

### kigumi

#### Added

- Agents (built-in and over MCP) can list shared frames and read their code (`shared_frames`), open a share link (`open_shared`), and copy a shared frame into the project (`copy_shared_to_project`). `list_panels` marks read-only files.
- A shared frame's code says at the top that it is read only, with a Make a Copy button. Shared frames in the explorer have View Source.

#### Changed

- The Log tab gives warnings and errors their level instead of guessing it from the text.
- A build writes one line to the log, with its timings, instead of about twenty-five.

#### Removed

- The browser version's settings no longer offer the drawings beta, which was already on for everyone.

## [kigumi 0.9.9] - 2026-11-17

### kigumi

#### Changed

- Sharing a frame shows its link in a pop-up, with a button to open it, instead of a message that was easy to miss.

#### Fixed

- The agent's `kumiki_source` search works when given a single file, rather than failing with ENOTDIR.
- The agent looks for kumiki's docs with `kumiki_source` instead of in the project's `.kigumi/docs` folder, which doesn't exist.

## [kigumi 0.9.8] - 2026-11-16

### kigumi

#### Added

- Signing in to the agent says that it means agreeing to the Terms of Service and the Privacy Policy, with links; sharing a frame says the same of the terms.
- The agent's welcome, and the message for an exported drawing, say that Kigumi doesn't check a design is structurally sound: have it checked before building.

## [kigumi 0.9.7] - 2026-11-16

### kigumi

#### Added

- Share a frame publicly: right-click it in the explorer, Share Publicly…, and its link is copied (kumiki.build/p/#…). The link holds a copy that never changes, with the kumiki version it was built with. No account is needed. A frame that imports other files in its project can't be shared yet; one with mesh timbers, measurements or saved parameter values is shared without them, and the dialog says so in red.
- Opening a share link (in the browser, the app, or pasted into Shared > Add from Link…) shows the frame read-only and lists it under Shared; Copy to Project makes a copy you can change.
- With no project open, the explorer shows kumiki's examples and patterns and your shared frames, and says a project is needed to edit frames.
- The browser version has an info button in its status bar: what it is, and a way to kumiki.build.
- A second "try me" example prompt in the agent panel: a stool with splayed, dovetailed legs and a tusked-tenon stretcher.

#### Changed

- Drawings are no longer a beta: drawing mode is always on, and its setting and switches are gone.
- The agent panel's welcome starts with where to turn on the MCP, and has no title.

#### Fixed

- No empty tab strip above the welcome page when no tabs are open.

## [0.9.6] - 2026-11-14

### kumiki

#### Added

- STL timbers: `create_stl_timber(reference, stl_path, *, units='mm', placement=None)` imports a watertight STL as stock, taking its joinery coordinates, size and ticket from a reference timber, and takes ordinary CSG cuts. A cabriole table example shows one. See `docs/stl_timbers.md`.

### kigumi

#### Added

- An STL placement editor: select an STL timber (one without a placement shows amber, marked "needs stl placement") and click **Edit STL placement** to move, rotate and scale its mesh in the reference timber, then **Update configuration** writes the placement into the source.
- Right-clicking a timber in the 3D view gives one menu: focus the camera on it, the features under the pointer (Tab cycles them), then export it as STL or STEP.
- The selection panel says what type a selected timber is (round, polygon, mesh).
- View Source and Duplicate open a pattern's file at that pattern.

#### Changed

- A new logo, used by the app, the extension and the website.
- The agent panel: clearer MCP setup, with one button that copies the setup prompt for every agent; tool calls described in words; a set-apart, resizable prompt box with the permission mode and plan/edit choices beneath it; a button back down to the newest message; and a welcome that points to the MCP, to signing in, and to one example prompt to try.
- The assembly preview has one beta option, in place of separate preview and timeline toggles.

#### Fixed

- The agent panel never scrolls sideways, and dragging the panel divider can no longer get stuck.

## [0.9.5] - 2026-11-13

### kumiki

#### Added

- Stubby mini tenons for `cut_splined_opposing_double_butt_joint_on_face_aligned_timbers`: `timber1_stubby_mini_tenons` takes `StubbyMiniTenon`s (position and size as a mortise and tenon's, a length, and an optional extra mortise depth), each left standing past the shoulder in a mortise in the receiving timber; butt timber 2's default to timber 1's, lined up across the receiving timber. `cut_basic_splined_opposing_double_butt_joint_on_face_aligned_timbers_with_stubby_tenons` adds three: one in line with the spline on its far side from the slot's opening, and one on each side of it, each as long as it is wide; `basic_stubby_mini_tenons` returns them.
- Basic joint recipes sized from the timbers: `cut_basic_mortise_and_tenon_joint`, `cut_basic_round_mortise_and_tenon_joint`, `cut_basic_plain_cross_lap_joint`, `cut_basic_plain_cross_lap_house_joint`, `cut_basic_multi_cross_lap_joint_on_plane_aligned_timbers`, `cut_basic_plain_corner_lap_joint_on_plane_aligned_timbers`, `cut_basic_dovetail_corner_joint` and `cut_basic_tongue_and_groove_joint`, and practice ones: a mortise and tenon corner, a sliding dovetail on orthogonal boards, and rounded-end, roundover and rafter-tail scallop decorations. All the basic joint examples are in one pattern file.
- Each joint's examples are one pattern, its variants chosen with kiwari parameters, and the pattern catalog is reorganised to match.
- The example frames are curated, with the construction concepts they show documented, and a multi-frame pavilion joins them.
- `degrees()` and `radians()` take a numerator and a denominator, like `inches()`: `degrees(45, 2)` is 22.5 degrees. A fraction string works too, `degrees("45/2")`.

#### Changed

- `cut_basic_plain_cross_lap_joint_on_face_aligned_timbers` is now `cut_basic_plain_cross_lap_joint`, and `cut_basic_plain_house_joint_on_face_aligned_timbers` is `cut_basic_plain_cross_lap_house_joint`. The old names still work, and warn that they are deprecated.
- The dovetailed sawhorse's router templates trace the dovetail's wide face, and the leg template sits on it, away from the leg. Its export writes one beam template and one leg template for each mirrored pair of legs, A and B, in place of a socket and tail for every leg. Its parameters: `offset` is now `beam_bushing_offset` (default 0) and `leg_bushing_offset` (default 3/16"), and `top`, `bottom` and `width` are `top_depth`, `bottom_depth` and `base_support_width`.
- The dovetailed sawhorse's `leg_y_splay_angle` defaults to atan of the leg's thickness over the beam's height, in place of 12 degrees.

#### Fixed

- Angled corner laps are trimmed flush with the opposing faces.
- A box cut by planes meshes with every cutting plane kept, so basic joints mesh watertight, in one piece, with no folded sheets where cuts meet.
- A mortise and tenon joint with `bore_mortise_perpendicular_to_face` at an angle other than 45 degrees cut its mortise the wrong length: too short for the tenon when the brace leans close to the post, too long when it stands steep. A tenon running along the mortise face, rather than into it, is now refused instead of divided by zero.

### kigumi

#### Added

- A scale ruler at the bottom right of the 3D view and of drawings, off until the view's options turn it on ("scale ruler"). It shows the longest round length that fits, in the view's units (mm or m, inches or feet, or 分, 寸 and 尺), at the scale the view shows at its orbit centre.
- Keyboard shortcuts you can change, in the standalone app and the browser version: a Keyboard Shortcuts tab (Kigumi > Keyboard Shortcuts…, or the settings gear in the browser) lists every command with its keys, to change, remove or reset, and warns when two share a key. They're kept in the `app.keybindings` setting. The app's menus follow them; in the browser the shell runs them, from any panel. The viewer's own keys (measure, undo, redo, frame the selection) are among them.
- Open Current File in Viewer, on ⌘O (Ctrl+O): the file in the focused editor, in a view. In the File menu, and on the welcome page. Open in Viewer…, which asks for the file, moves to ⇧⌘O (Ctrl+Shift+O).
- Example frames in the explorer have Duplicate To Workspace, as library patterns do: it copies the frame into the project's top folder, beside its own frames, and opens it.
- A `kumiki_source` tool for the agent and for agents over MCP: it lists, reads and searches the kumiki library the project uses (in its .venv) and kumiki's example frames, read-only and a page at a time. `kumiki_api` now says when it cut a long source short, and where to read on.
- The website and Kigumi in the browser (kumiki.build/try) count visits with Cloudflare Web Analytics, which uses no cookies. The privacy policy says so.
- The website is in Japanese too, at kumiki.build/ja/, with an English / 日本語 switch in the header. A first visit from a Japanese browser goes to the Japanese pages; the switch is remembered. The docs, privacy policy and terms stay English.
- A Language setting in the standalone app (Kigumi > Language) and the browser version (the settings gear): Default, English or 日本語. Default, the default, follows the system's language, as the app already did; the browser version now follows the browser's, where it was always English. A new language shows after a restart (app) or a reload (browser), which Kigumi offers, and the browser version opens the same project again.

#### Changed

- The agent panel's suggestions ask it to make mudsills on a footprint, resize the posts, and generate drawings.
- The agent's to-do list has a × to hide it until the agent next changes it, and a list with everything done goes when you send a new message.
- Each message to the built-in agent names the open project and the file in focus, and says when you have switched file or project since your last message.
- Fewer agent tools, each doing something the others don't: `kumiki_docs` is folded into `kumiki_source`, which lists the docs first; `new_file` is gone, as `write_file` makes new files; `open_in_viewer` and `refresh_view` are gone, as `check_frame` opens and builds a frame and says whether it built; `get_camera` and `set_camera` are one `camera` tool; and `get_workspace_folder` is left out where `list_projects` names the open project. `kumiki_api` points to `kumiki_source` for a whole module's source.
- The standalone app's menus are Kigumi, File and Help. On macOS the Kigumi menu is also the app menu, so it no longer appears twice. View is folded into Kigumi, and the Edit menu is gone; the edit keys still work in text boxes. Help links the website, the docs, Discord and GitHub Discussions. About Kigumi, on every platform, gives its version, what it runs on and its licence, with the same links. Toggle Developer Tools is gone.
- In the browser version, deleting a project shows a clear warning: the project exists only in this browser and can't be recovered. The project's name must be typed in before Delete is enabled, and the warning offers to export a .zip first.
- The projects page (browser version) and Recent projects (app) scroll when the list is long, rather than running off the top of the window.
- The browser version's welcome page shows the logo, and points to the agent and to the projects below. The agent panel there says what the web agent is for, and when the promo tokens run out it says so and points to the MCP and the standalone app.
- The website's icon is the Kigumi logo.

## [0.9.4] - 2026-11-11

### kumiki

#### Changed

- The dovetailed sawhorse pattern has router jig parts.

### kigumi

#### Added

- **Delete File…** in the explorer's right-click menu, on files in All Files (the standalone app and the browser version) and on the project's frames: asked first, and views open on the file close.
- The MCP server tells agents to read kumiki's usage instructions and API cheat sheet before writing frames, and gives them a `kumiki_docs` tool to read them, for agents that can't see the project's `.kigumi/docs/` (Claude desktop or claude.ai through the browser version).
- Codex and Antigravity (`agy`) in the MCP server's copy-setup buttons: a `~/.codex/config.toml` block, and an `agy mcp add` command.
- MCP in the browser version, for signed-in users: the tab connects out to Kigumi's relay, and agents get the tab's tools at an HTTPS URL, including the project's text files (`list_files`, `search_files`, `read_file`, `write_file`, `edit_file`, `new_file`, `delete_file`, `rename_file`). Sessions last 24 hours and need the tab open.
- A `get_selection_history` tool for agents: the user's last 20 selections in the views, newest first, optionally for one file only.
- The built-in agent's conversations are kept in the browser version too, across reloads, and can be reopened from history. A retention setting (7, 30 or 90 days, or just the last 50), the space they use, and a button to clear them, in the agent panel's settings.

#### Changed

- The browser version shows a loading card while Python and kumiki load: a progress bar through the start-up steps (with each package as it loads), the steps ticked off, and a parade of logs and beavers. The projects page appears once Kigumi is ready.
- The sidebar notices a frame or pattern written into an existing file, such as one just made with New File, and one taken out or deleted. Each save only re-reads that file; the scan, which runs Python, happens only when its `@frame` / `@pattern` count changes, and skips the shipped patterns.
- The MCP server's settings and the built-in agent's settings are in one collapsible row at the top of the agent panel, **MCP and agent settings**, in place of the explorer's and viewer options' MCP controls and the panel's settings button. The agent panel always opens; with the built-in agent off it shows only that row.
- The built-in agent asks for medium reasoning effort, and no longer reminds itself to write a first version after a few looks (it fired on questions too).
- The agent's default output limit per step is now 16k tokens, since reasoning counts toward it.
- The agent's `describe_frame` takes a frame file and answers in YAML: each timber's ends, the world direction each of its faces looks, its box as cut, what it touches and its joints.
- The Kigumi logo's 木 is walnut brown on cream, rather than pale timber on mint green, so it stands out down to the browser tab's favicon. The browser version's loading bar uses the same brown.
- When the agent spends a whole step thinking and hits its output limit without writing anything, it's told to act and retried (twice at most), instead of the turn ending.

## [0.9.3] - 2026-11-08

### kumiki

#### Fixed

- A `Cutting` given a plain string as its `label` (rather than a `CutCSGLabel`) no longer breaks the layers tree: `label_name` warns and names the node `<bad label: ...>`.

### kigumi

#### Added

- **New Frame…**, the last row of the explorer's frames list: name a frame and Kigumi writes `<name>.py` at the top of the project with one post to start from, then lists and opens it.
- **New File…** in the right-click menu of the explorer's All Files tree (the standalone app and the browser version): a file in that folder, or under a subfolder named with it, opened once made.
- Hosts can ask for a line of text (`host.askText`): the app's quick pick takes typed text, and VS Code uses its input box.

#### Changed

- The browser version's agent panel opens with a warning: the standalone app with your own agent gives much better results, the panel is for trying Kumiki out, and its $1 of sign-in credit can't be topped up. Its download link goes to kumiki.build/install.

#### Fixed

- A view whose layers tree fails to build logs it as an error, with the traceback and the line in your file, so the agent's `read_view_log` sees it.
- The browser version's meshes match the standalone app's: flat faces at an angle (the dovetailed sawhorse's legs) no longer show stray triangle creases. Manifold's WebAssembly build rounded vertices to float32; they now go in and come out exact.

## [0.9.2] - 2026-11-08

### kumiki

#### Added

- Example frame `ki_kanji`: the kanji 木 in timber, with a splined double butt joint and angled pegged mortise and tenons.

#### Fixed

- A mortise and tenon at an angle with an offset `tenon_position` now starts its tenon, shoulder, mortise and pegs on the mortise face; they used to sit off it, and with `bore_mortise_perpendicular_to_face` the tenon was cropped short. Angled joints with an offset tenon (such as `learn_to_timber_frame_shed`'s knee braces) change shape.

### kigumi

#### Added

- The standalone app updates itself on the Mac and Windows: an available update offers **Install and Restart**, downloads in the background and restarts into the new version (or goes in when Kigumi next quits). Releases carry the update files it reads (`latest-mac.yml`, `latest.yml`, the Mac's .zips). Versions before this one still offer the download.

#### Changed

- The browser version's agent panel is on by default (Kigumi options turns it off).
- With no project open, Project status offers **Open Project…** and up to five recent projects (the standalone app's folders, the browser's projects; VS Code's opens a folder) instead of Initialize Project.
- A new logo, 木 as a small timber frame, for the standalone app, the VS Code extension and the browser version's tab (`kigumi/scripts/make-logo.py` makes the icons from a render of it).

## [0.9.1] - 2026-11-08

### kumiki

#### Removed

- The example frames `cat_corner_cot`, `assembly_preview_demo`, `multiple_frames`, `my_cute_frame_drawing_test` and the `actually_kumiki` puzzles no longer ship with kumiki (they stay in the repo, in `hidden_structures/`), and the `half_blind_tenoned_dadoed_rabbeted_scarf_joint` example frame is gone; the joint and its pattern book stay.

#### Added

- A tool can take parameters: `Tool(name, description, run, kiwari=kiwari(...))`, and `run` is given the resolved values. A tool without a kiwari is run with nothing, as before.
- `dovetailed_sawhorse`: `router_template`, a jig for routing a face's outline (two-sided, or guiding along only one pair of sides), and a tool that exports each leg socket's template to STL.

#### Fixed

- Meshing sizes half spaces and open-ended prisms to the timber they cut, rather than 1 km and 100 m boxes, and subtracts cuts one at a time: manifold had overcut two dovetailed sawhorse legs whenever the box sizes changed.

### kigumi

#### Added

- Kigumi in a browser, at [kumiki.build/try](https://kumiki.build/try/), with nothing on a server (`kigumi/hosts/pyodide`): the app's shell, explorer, viewers and code editor in the page, and Kigumi's core and kumiki in a Web Worker with Python in Pyodide. Projects live in the browser (IndexedDB), with a projects page that makes, opens, exports (.zip) and deletes them and says they are not saved to disk or the cloud. Build it with `npm run build` there; it is a static site.
- The browser version has the agent panel (off until turned on under Kigumi options), with an OpenRouter key or signed in: signing in opens a tab that comes back to the site's `auth.html`. Its panel says how the agent can be run there. MCP stays in the standalone app.
- The agent's chat area says to sign in (or, where Kigumi accounts aren't set up, to add an OpenRouter key) until the agent can send requests, and its settings take an OpenRouter key, which is never shown again.
- With the MCP server on, Kigumi options shows its address to copy, the setup to copy for each agent, and how many agents are connected.
- Project status ends with **Close Project** in the standalone app (not in VS Code, which has its own): its tabs close, asking about unsaved edits, and no project is open.
- The explorer's top is two titled sections: **Project status** (open) and **Kigumi options** (closed until opened), with switches for auto refresh, the agent panel, the MCP server and the beta features. The frames, examples and patterns tree stays below, always open.
- An **Agent panel** switch, off by default, in every view's options and in the standalone app's Kigumi menu (Enable Agent Panel); turned on, the agent opens.
- The standalone app's start page: New Project… (pick or make a folder, starting in Documents; Kigumi opens it and sets it up) and Open Project…, with Recent projects; with a project open, Browse Patterns and Browse Examples, which open the explorer on those trees. File has New Project…, Open Project…, Open Recent and Close Project. Open Frame File is gone: open frames from the explorer.
- Agent tools to manage projects in the standalone app: `list_projects`, `new_project`, `open_project` and `close_project`.
- Switching projects in the standalone app happens in place: the old project's tabs close (asking about unsaved edits) and the explorer starts over on the new one, with no restart. The agent's conversation carries on.
- The standalone app remembers the project folders it has opened: File > Open Recent, and a Recent list on the welcome page when no folder is open.
- The view's Parameters tab is now Kiwari: the frame's parameters, then its tools, each with what it does, its own parameters, a Run button, and what it gave shown under it.
- The tree view has a save button beside the 3D measurements (greyed out with nothing to save), and an eyeball for show/hide.

#### Fixed

- The explorer lists kumiki's own patterns and every one of its examples again: discovery looked for the old `patterns = [...]` and `build_frame`, not `@pattern` and `@frame`. Each example is listed once.
- With the newest kumiki unknown (offline), Project status says which kumiki is installed, rather than offering an update to "vunknown".

#### Changed

- The standalone app's built-in agent is off by default; `"agent.enabled": true` in settings turns it on.

## [0.9.0] - 2026-11-06

### kumiki

#### Added

- Generated drawings: `with_auto_drawings(frame)` makes a plan and one dimensioned shop drawing per distinct piece, and `match_timbers` finds the same piece among a frame's timbers, turned or mirrored.
- Drawings: a viewport can have its own camera; drawings show the perfect timber within and centerplanes, dotted; slanted and compound-angle faces get dimensioned.
- Joints declare preferred measurement pairs and datums (tongue and fork, cross lap, scarf stub tenon).
- `kiwari.ratio`: two numbers read as one, such as a slope's rise and run.
- `FrameWarning` for a joint whose timbers don't meet, even extended past their ends.

#### Fixed

- `Sticker` can be built again.
- Feature extents no longer keep every built tree in memory.
- `@frame` accepts `k: Kiwari | None`.

#### Changed

- A frame can leave slow work for after it is shown: `frame.with_finishing(routine)`, where `routine(finishing)` adds drawings with `finishing.add_drawing(...)` and reports `finishing.progress(...)`. `frame.finish()` runs it straight away. **Breaking:** `with_auto_drawings` generates its drawings this way, so `frame.drawings` doesn't include them until `finish()`.
- A frame can offer tools: `Frame(..., tools=[Tool(name, description, run)])`, where `run()` returns text. **Experimental:** the viewer doesn't list tools yet, and `Tool` may change in a 0.9 patch release.
- **Breaking:** the feature solver moved from `kumiki.drawings` to `kumiki.csg`: `feature_solving`, `solve_recipe`, `dof_solver`, `required_features` and `assumptions`. `kumiki.drawings` keeps what is drawn, and `kumiki.drawings.measure_solving` turns a drawing's `Measure` into what the solver takes.
  - Migration: `from kumiki.drawings.feature_solving import ...` becomes `from kumiki.csg.feature_solving import ...`, and likewise for the other four.
  - `measure_row`, `remaining_dofs` and `solve_report` take `SolveDistance` / `SolveAngle` instead of `Measure`, and no `view`: `measure_row(measure, carriers, view)` becomes `measure_row(solve_measurement(measure, cut_timbers, view), carriers)`.
- **Breaking:** the solver measures a face where it is on the cut timber, cuts subtracted, as the viewer does, and `approximately_crop_plane_to_area_on_csg` (with `geometry.PlaneFrame` and `frame_for_plane`) is removed. For a plane cropped to a solid use `kumiki.csg.cross_sections.plane_cross_section`.
- **Breaking:** one solve's working is a `Solve` (`kumiki.csg.feature_solving`: carriers, each feature's DOF rows) or a `DrawingSolve` (`kumiki.drawings.measure_solving`: also each feature's span, and `row(measure, view)`). `sheet_candidates(anchors, carriers, views, cut_timbers)` becomes `sheet_candidates(anchors, views, solve)`, and `auto_dimension(..., carriers, policy)` becomes `auto_dimension(..., solve, policy)`, with `solve = DrawingSolve(cut_timbers)`.
- **Breaking:** `FeatureExtent` moved to `kumiki.csg.feature_extent`, with the line helpers `Interval`, `declared_line_span`, `intersected_intervals`, `line_intervals` and `line_pieces` (from `kumiki.drawings.feature_span`).
- Measuring, picking and the drawing cameras move out of kigumi's runner into kumiki, where they can be imported and tested without it: `kumiki.drawings.kigumi_measuring_helpers` (the plane a measurement is taken on, what a pair admits, where it attaches and what it comes to, and a pick's verdict; `place_pair` places a pair for a written measurement and a pick's preview alike), `kumiki.drawings.kigumi_drawing_view_helpers` (camera frames, view extents and the preview orientation strategies), and in `kumiki.viewer.picking` a pick's three steps -- `navigate`, `find_candidates`, `choose` -> `Pick`.
- **Breaking:** `kumiki.csg.cropcsg` is `kumiki.csg.edges_on_csg`; import from there. It gains `crop_line_to_crease_segments_on_csg` and `is_crease_at`: an edge is only where the surface creases along it, not a line through a flat face.
- One rule for what a feature is on a sheet: `kumiki.drawings.sheet_shape.sheet_shape` (a point; a line, or a point end-on; a plane, a line edge-on or else an area), with one tolerance, `SQUARE_TO_VIEW`. Picking, projection for measuring, spans, auto-dimensioning and visibility all ask it. **Breaking:** `feature_span.projects_to_a_point` and `drawing.ALIGNMENT_EPSILON` are removed; ask `sheet_shape` instead. A line counts as end-on, and a face as edge-on, within 1e-6 (the sine of the angle off square); projection for measuring allowed about 2.6 degrees end-on before.
- `required_features` reads whether a face is on the finished surface from the tree's `FeatureExtents`, so the cut is shared with visibility and the solver (`on_finished_surface`; `face_test` still swaps it).
- A joint arrangement that fails a check says which timbers it is about: `ButtJointTimberArrangement (butt_timber 'peg', receiving_timber 'top rail'): front_face_on_butt_timber (RIGHT) is not parallel to the joint alignment plane; use FRONT or BACK`. **Breaking:** `require_check` is `arrangement_check`, in `kumiki.construction`, and takes the arrangement as its second argument; `arrangement_error(message, arrangement)` builds such an error.
- A joint missing a face it needs (`front_face_on_butt_timber`, `front_face_on_timber1`, `top_face_on_butt_timber`) raises `KumikiArrangementError` naming its timbers, not `AssertionError`.
- `attach_plane_aligned_timber` and `attach_timber` say which timber would have no length and why, as `KumikiArrangementError`, rather than asserting on their internal variable names.
- `cut_practice_tusked_mortise_and_tenon_joint_on_plane_aligned_timbers` sizes its tenon by `tenon_width_relative_to_joint` and `tenon_height_relative_to_joint`, like the plain mortise and tenon; `tenon_size` is optional and deprecated. **Breaking** for a positional call: `tenon_size` now comes after `tusk_parameters`. The basic tusked joint, the coffee table and the tusked joint patterns use the new pair, so none of them warns.
- The example frames `my_cute_frame`, `coffee_table` and `assembly_preview_demo` (and the starter frame kigumi writes into a new project) are marked `@frame` rather than named `build_frame`, which is deprecated.

### kigumi

#### Added

- The standalone app: an explorer with an All Files tree, Monaco editor tabs, Cmd/Ctrl+P to go to a file, one Log tab for the whole app, and Mac and Windows installers attached to `kigumi-v*` releases.
- A built-in agent in the standalone app: sign in to a Kigumi account or use an OpenRouter key; it edits frame files, checks they build and looks at the view. `agent.enabled: false` hides it.
- An MCP server in the standalone app, so other agents can use Kigumi's tools.
- Drawings: export as PNG; slide a dimension along its features; angles drawn from where the features reach.
- A units option: inches, mm or shaku, each to a chosen precision.
- The parameters panel has a section per kiwari when a file shows several frames.

#### Fixed

- A frame's generated drawings restart after a reload that failed, rather than staying half made.
- The standalone app keeps its settings when an editor saves settings.json by deleting and recreating it.

#### Changed

- kigumi can need a newer kumiki patch without a minor release: `kumikiMinimum` in its package.json (default `major.minor.0`) is the oldest kumiki it runs with, and it upgrades an older kumiki in the same major.minor when the project opens.
- The standalone app looks for a newer release at start and once a day, and shows an Update button in the title bar when there is one: download it, read the release notes, or skip that version. Kigumi > Check for Updates… looks now; `"app.checkForUpdates": false` turns it off.
- A frame's finishing work, such as its generated drawings, runs after the frame is shown, and the drawings list fills in as each drawing is made. `cat_corner_cot` builds in about 0.4 s, then takes about 6 s more for its 27 drawings.
- Whatever frame code prints goes to the log, from any thread. Before, output redirected for a background job could take the runner's replies with it.
- A frame's error in the log, and in the build report an agent reads, says first where in the frame file it happened: `In coat_rack.py, line 126: joints.append(mortise_and_tenon(peg, ...))`, ahead of the traceback.

## [0.8.0] - 2026-10-05

kumiki and kigumi move to 0.8 together: kigumi 0.8 needs kumiki 0.8's module layout, and refuses an older kumiki with a message to upgrade rather than skipping every timber's geometry with `No module named 'kumiki.csg'`.

### kumiki

#### Changed

- **Breaking -- module layout.** The CSG system moved into `kumiki.csg` and drawings into `kumiki.drawings`. `from kumiki import *` is unchanged.
  **Migrate:** `kumiki.cutcsg`, `kumiki.pathcsg`, `kumiki.cropcsg`, `kumiki.triangles` become `kumiki.csg.cutcsg`, `kumiki.csg.pathcsg`, `kumiki.csg.cropcsg`, `kumiki.csg.triangles`; `kumiki.drawing` and `kumiki.layout` become `kumiki.drawings.drawing` and `kumiki.drawings.layout`.
- **Breaking -- measurements anchor to features, not paths.** `Measure.anchor_a` / `anchor_b` are `FeatureHandle`s (a timber object and the feature on it); the wire form, `FeaturePath`, lives in `kumiki.csg.feature_paths`.
  **Migrate:** build anchors with `find_feature(cut_timber, csg_path, feature_name)` instead of writing a `FeaturePath`.
- **Breaking -- drawings hold timbers.** `Drawing.timbers` holds the frame's own timber objects rather than member keys or paths, and `Frame` checks that they and every measurement's anchors are its own.
  **Migrate:** pass `cut_timber.timber` (or the timber you created) instead of `"posts/fl#1"`.
- `CutTimber` builds its rough and perfect prisms and its whole CSG tree once, at construction.
- `Transform.local_to_global_direction` / `global_to_local_direction` rotate directions.

#### Added

- **Feature solver** (`kumiki.drawings`): which features of a timber need dimensioning (`required_features`, `planning_features`), turning measurements into rows over solving carriers (`measure_row`), and what they leave unsolved (`remaining_dofs`, `solve_report`, over any number of timbers). Default assumptions for square and sheet-aligned features (`kumiki.drawings.assumptions`).
- Timber centerplanes: `ptw.centerplane_left_right` and `ptw.centerplane_front_back` on the perfect timber within.
- Joints mark their shoulder planes (`FeaturePurpose.SHOULDER`).
- Features have a kind (face, edge, point, curved face), and `FeatureHandle` / `OwnedFeatureHit` are generic in it.
- Rotational degrees of freedom in the assembly solver (`luban_lock_2` comes apart).

### kigumi

#### Changed

- Requires kumiki 0.8.
- **License:** kigumi is now under the Elastic License 2.0 rather than MPL-2.0. Using, modifying and redistributing it stay free, including commercially; offering it to others as a hosted or managed service is not permitted. Releases up to and including 0.7.2 remain under MPL-2.0. kumiki is unchanged and stays MPL-2.0.

### Project

- Contributions to kigumi now need a signed [Contributor License Agreement](CLA.md); a bot asks on a new contributor's first pull request that changes `kigumi/`. Contributions to kumiki need no CLA.

## [kigumi 0.7.2] - 2026-09-29

### kigumi

#### Fixed

- The viewer failed to show any frame on older VS Code builds, with `this.sceneManager.bundles(...).forEach is not a function`. It called `forEach` on an iterator, which Chromium only supports from 122; kigumi supports VS Code 1.63 (Chromium 91). A unit test now refuses iterator helpers in the webview.

## [kigumi 0.7.1] - 2026-09-28

### kigumi

#### Fixed

- A new project's `my_cute_frame.py` failed with `NameError: name 'Rational' is not defined`. The copy kigumi writes had fallen behind `patterns/structures/my_cute_frame.py`; it now matches, and a unit test keeps it that way.
  **Migrate:** in a project already created, replace `Rational(0)` with `scalar(0)`.

## [kumiki 0.7.1] - 2026-09-27

### kumiki

#### Fixed

- kumiki 0.7.0 failed at import on Python 3.11 and later -- including the 3.13 venv kigumi creates -- with `mutable default <class 'kumiki.rule.Matrix'> for field look is not allowed`. `ViewAxes` now builds its default axes with a factory.

## [0.7.0] - 2026-09-27

Upgrade kumiki and kigumi together: the new kigumi runner imports parts of kumiki that 0.6.x does not have.

### kumiki

#### Added

- Kiwari (木割): a frame declares the numbers it is proportioned from, `k = kiwari(legs=kiwari.count(4, minimum=3), seat_height=kiwari.length(mm(450))).resolve(k)`, and returns them on `Frame.from_joints(..., kiwari=k)`. Declarations are typed (`length`, `angle`, `count`, `number`, `flag`, `text`, `choice`, `point2`, `point3`), may be `optional=True`, and an accessor asked for the wrong kind raises. A pattern declares its own on the `Pattern`.
- `rule.parse_length`, `parse_angle` and `format_length` read and write lengths as people type them -- `10in`, `1 1/4"`, `2'6"` -- with a closed grammar that never evaluates an expression.
- Drawing layout: a drawing holds a tree of `Viewport`s, divided by `Portion`s on a `Page`, and every drawing has viewports -- one that names none gets `shop_drawing_viewports` (one piece) or `elevation_viewports` (several). A viewport is identified by its position (`ViewportId`), with `SHOP_DRAWING_IDS` / `ELEVATION_IDS` naming the defaults. `kumiki.layout` resolves the tree to page rects.
- Measurement geometry moved into `drawing`: `ViewAxes` for a camera frame, `MeasureSpan`, `project_geometry_for_measuring`, `pair_separation`, `distance_anchors`, `angle_rays` / `angle_between`, and `measures_nothing`. A measurement has a plane, `FromViewport` (`FROM_VIEWPORT`) when it takes the viewport's.
- `DerivedPointFeature`: the point where an edge crosses a face, derived the way edges are. A prism names its eight corners (`SimpleRectangularPrismVertexFeature`), and a timber's come out as `ptw.top_right_front` and so on.
- `CSGFeatureType.CURVED_FACE` for a cylinder barrel or an arc-extruded side; `FACE` now means planar. A path extrusion's feature key says which it is (`FlatSide`, `CurvedSide`, `ExtrusionCap`).
- A feature can state where it ends -- an arris is a pair of corners, a derived edge runs as far as both its faces -- instead of being clipped against the solid. `cropcsg.crop_line_to_boundary_segments_on_csg` crops an edge to where the surface is.
- `cut_dovetail_corner_joint`: a through or half-blind box dovetail corner, sized with `SingleDovetailSizeParameter`.
- `cut_practice_straight_angled_end_cut_decoration`, with a pattern.
- Burr puzzle patterns: a 6-piece Luban lock, a 3-piece Luban lock (`luban_lock_2`) and Gordian's Knot (`gordian_knot`).
- Japanese names for the Kanawa Tsugi (金輪継ぎ) scarf.

- `TimberCenterplane` names the two planes that bisect a timber along its length, `RIGHT_LEFT` and `FRONT_BACK`, and `measuring.locate_center_plane` returns one as an `UnsignedPlane` -- unsigned because a bisector has no outward side. There is deliberately no TOP/BOTTOM one: it is not a long plane, and it moves with every end cut.
- `TimberLongFaceCenterline` names the line down the middle of each long face, and `measuring.locate_long_face_centerline` locates it. Geometrically it is where a center plane meets that face, and the pairing crosses over -- the RIGHT face's centerline lies in the FRONT_BACK plane.
- The vocabulary enums moved to `kumiki/timber_features.py`, which imports nothing of kumiki's but `rule`, so `ticket` can use them. `timber` re-exports the lot, so `from kumiki.timber import TimberLongFace` is unchanged.
- `TimberLongEdge.long_faces`, `TimberLongFaceCenterline.long_face` / `.center_plane`, `TimberCenterplane.long_faces`, and `TimberFeature.long_faces_it_rests_on()`, which answers which face agreements a feature depends on -- a face rests on itself, an arris on both of its faces, a centerline or center plane on neither.
- `SomeTimberFeature` (anything `.to` widens into a `TimberFeature`), `SomeTimberCenterline`, `LongEdgeOrCenterline`, and `LONG_TIMBER_FEATURES` -- the fifteen features that survive an end cut.

#### Changed

- **Breaking:** `TimberTicket.reference_faces` is `reference_features`, an ordered `tuple[TimberFeature, ...]` rather than face names, defaulting to `()`. Order is the priority: the first is the primary reference, the one a drawing marks in red. Entries may be a long face, an arris, a center plane or a centerline -- anything that survives an end cut -- so a timber with no perfect face can still say where it is measured from. `primary_reference_edge()` returns the highest-priority entry that is a line, and is deliberately literal: it will not derive the arris between two reference faces.
  **Migrate:** `reference_faces=("RIGHT",)` becomes `reference_features=(TimberFeature.RIGHT_FACE,)`.
- **Breaking:** a reference face the rough timber does not match now WARNS rather than raising, and the check reuses `is_face_perfect` instead of reimplementing the half-size comparison. A timber with no perfect face still has to be measured from somewhere, and the answer there is to render the internal PTW face to carry the measurements.
- **Breaking:** `TimberFeature.CENTERLINE` is 30, not 7, so the five centerlines form one run alongside the two center planes at 28-29. Value 7 is retired and left empty rather than reused -- a value is how the narrow enums address a member, so handing it to something else would turn anything still holding the old one into a different feature. Nothing persists a `TimberFeature` by value, so this is invisible outside the library.
- **Breaking:** the workshop joints are split into category subpackages -- `butt`, `corner`, `cross`, `splice`, `board`, `decorative`, `free`, `mixed` -- mostly one module per joint. `butt_joints.py`, `corner_joints.py`, `splice_joints.py`, `compound_joints.py`, `cross_joints.py`, `free_joints.py`, `multi_butt_joints.py` and `mortise_and_tenon_joints.py` are gone from `kumiki.joints.workshop`.
  **Migrate:** import from `kumiki.joints.workshop` (which still re-exports everything) rather than from a module inside it.
- **Breaking:** `dropin_dovetail_butt_joint` takes `dovetail_angle` instead of `dovetail_large_width`.
- The half-blind tenoned, dadoed and rabbeted scarf is `cut_rebated_oblique_and_dadoed_scarf_joint_on_aligned_timbers`, and its `stepped_shoulder_depth` / `stepped_shoulder_length` are `rebated_shoulder_depth` / `rebated_shoulder_length`. The old function name remains as an alias.
- **Breaking:** the render-parameter system is gone: `librarian.Param` and reading a frame function's signature for UI controls. A pattern lambda takes exactly one argument, its center.
  **Migrate:** declare adjustable values with a kiwari.
- **Breaking:** `CSGFeature.locate` is `locate_simple_unbounded`, saying that it returns the unbounded plane, line or point.
- **Breaking:** a primitive's authored features are split in two. `feature_overrides` holds `FeatureOverride(key, name, properties)`, which renames or re-properties a default but cannot move it; `extra_features` holds features no default names. Both are checked when the shape is built, and names must be unique.
  **Migrate:** an authored feature that shared a default's key becomes a `FeatureOverride`; build keys with `prism_face_key`, `prism_arris_key`, `prism_corner_key`, `side_key`.
- **Breaking:** `Drawing.timber_paths` holds `ResolvedTimberPath`s, one per timber, so a name matching two posts is two entries. A string or `TimberPath` is still accepted.
- **Breaking:** `Measure.plane` is never `None`; it defaults to `FROM_VIEWPORT`.
- **Breaking:** the measurement helpers take `Point | Line | Plane` rather than a mapping with a `"kind"` key.
- **Breaking:** legacy measurement kind names are no longer parsed, and a bare `angle` now means the 3D angle. An unreadable kind warns and is dropped rather than raising.
- **Breaking:** `geometry.LineOnPlane` is removed; nothing constructed one.
- **Breaking:** a `ConvexPolygonSimpleLoft` with twisted, non-planar sides is invalid. In exchange a lofted side locates to a plane, so a tapered cheek can be measured to.
- A derived feature is owned by the deepest node holding both of its parents, rather than wherever the query started, and both parents are required.

#### Fixed

- Two solids butted together, or two mortises meeting, no longer report the face they share as selectable surface.
- An arris lying on the surface it belongs to no longer extends the whole length of the post when its extent is asked for.
- A vertical distance with no up axis ran along X rather than Z.
- Roundover and miter cuts triangulate into sound meshes, and long-edge roundovers run cleanly through miter end cuts.
- A wedged half-dovetail is actually wedged, and two notch patterns that rendered the same joint are told apart.

### kigumi

#### Added

- Measurements from the viewer: pick two features in a drawing or the 3D view, see the dimension preview follow the pointer, change its kind, drag it where it should sit, and undo or delete it. Angles are drawn as arcs in their corner, perpendicular distances drop square onto a face, and a broken measurement is shown in red with the reason.
- A kiwari panel: a frame's declared parameters are editable in the viewer, optional ones get a switch, and a button saves the changed values to `myframe.parameters.json` beside the source.
- Step through the features under the pointer, or right-click to choose among them; corners and derived points can be selected.
- A standalone Kigumi desktop app (Electron), sharing a host-neutral core and webview sidebar with the VS Code extension. It can bundle uv, and the toolchain installs uv when neither uv nor Python is found.
- Accessories can be hidden and locked from the layers tree like any other member.

#### Changed

- Drawings take their layout from kumiki's viewport tree rather than hard-coded rects, and a measurement names its viewport by `ViewportId`.
- Measurement rules run in kumiki only; the viewer's copy is gone.
- Dimensions are stored in world units, not screen pixels.

#### Fixed

- The layers tree no longer scrolls under the reader, ctrl-Z reaches undo, and hovering no longer promises a click that will be refused.
- A measurement that describes nothing is reported rather than stopping the frame.

## [0.6.0] - 2026-09-07

### kumiki

#### Added

- Every CSG primitive now names its own boundary. `default_features()` returns the faces, arrises and corners a shape has whether or not anyone wrote them down, addressed by a `FeatureKey` -- a `FeatureCategory` (`CAP`, `SIDE`, `ARRIS`, `CORNER`) and an index -- and an authored feature at the same key replaces the default rather than joining it. `FeatureSource` says which layer a query wants: `DEFAULTS`, `OVERRIDES`, or `BOTH`. Storage moved to a shared `HasFeatures` mixin, replacing six identical copies of the same field and accessor.
- All defaults are in `FeatureGroup.NONE` and pair with nothing. Deriving an edge is the expensive, noisy thing the feature system does, so it is opted into rather than out of.
- `cropcsg.crop_line_to_segments_on_csg` crops a line against a whole CSG tree rather than against the convex solids around it. Cuts are honoured, so an edge a mortise crosses comes back as the two pieces either side of it rather than one run through the hole. A cylinder is solved outright rather than approximated by a circumscribing hexagon, which reported a grazing chord four times too long.
- `geometry` gained the bounded counterparts of its primitives -- `LineSegment` and `ConvexPlanarRegion` -- plus `PlaneFrame`, `frame_for_plane`, `unit_vector` and `perpendicular_axes`. `ConvexPlanarRegion` checks its outline really is convex, since `centroid()` and `extent_along()` are only meaningful for one.
- A timber's twelve arrises are named: `ptw.front_left` and the rest as before, and now `ptw.bottom_right` through `ptw.top_back` at the two ends, on both the PTW and rough prisms. Between faces and arrises a timber's body carries no anonymous defaults at all.
- `identity` gained `FeaturePath`, `SingleFeaturePath`, `DerivedFeaturePath` and `identity_order`, so a derived edge can be written down as its two parent faces and found again.
- `drawing` gained the measurement model: `MeasurementKind` composed from `MeasurementSpace`, `MeasurementOperation` and `MeasurementDirection`, plus `MeasurementFeature`, `MeasurementPlacement`, `MeasurementSource` and `does_override`, which says which of two measurements wins across three tiers of provenance.

#### Changed

- **Breaking:** `csgconvexhull` is now `cropcsg`. Convex hulls are how it describes a primitive, not what it does, and it now intersects lines exactly.
  **Migrate:** `from kumiki.cropcsg import ...`.
- **Breaking:** `bounding_half_spaces` is `solid_bounds` and returns a `SolidBounds` with three answers -- `HALF_SPACES` with the faces, `EMPTY`, or `UNKNOWN` -- rather than `Optional[List]`. Two answers for three situations meant "contains nothing" had to borrow one of the others, and the two crop functions then disagreed about what it meant.
  **Migrate:** branch on `bounds.kind` (or `bounds.is_empty` / `bounds.is_unknown`) and read `bounds.faces`. `faces` is `None` unless the answer is `HALF_SPACES`, so a caller that forgets raises instead of reading an empty list as "unbounded".
- **Breaking:** `region_in_plane` is `approximately_crop_plane_to_area_on_csg`, and `segment_on_line` is `crop_line_to_segments_on_csg`. The plane version still does not subtract, and its name now says so; the line version takes one tree rather than a list of solids and returns a LIST of segments, since a cut through the middle of an edge leaves a piece either side.
  **Migrate:** pass the tree instead of `[node, solid]`; take `max(segments, key=lambda s: s.length())` where you took the one segment.
- **Breaking:** `crop_line_to_csg` is removed. `crop_line_to_segments_on_csg` does the same job analytically, and handles the subtractions that were the sampler's only remaining advantage.
- **Breaking:** `CutCSG.get_all_features` is `find_all_features` and `find_feature` is `find_first_feature`. Both are queries at a point, and `get_` read like `get_declared_features`, which is the one that does NOT include derived edges.
- **Breaking:** `CSGFeature.test_point` is `test_point_unbounded`, and `CutCSG.collect_hits` is `collect_feature_hits`. The first is half a test that read as a whole one: it answers for a face's whole PLANE, and the bounding comes from `collect_feature_hits` and each enclosing node.
- **Breaking:** `FeatureProperties.group` defaults to `FeatureGroup.NONE` rather than `FeatureGroup.A`, so a feature pairs with nothing unless asked. The only pairing the library wants today is a shoulder plane against the timber's own prism, which now says `FeatureGroup.A` explicitly.
  **Migrate:** any feature that should form derived edges needs its group set on purpose.
- **Breaking:** `geometry.HalfPlane` is `LineOnPlane`. A half plane is a 2D region bounded by a line; this is a line plus an orientation, with no region.
- **Breaking:** `pathcsg.LineSegment` is `StraightSegment`, pairing with `ArcSegment` by what the segment does and leaving the name free for `geometry.LineSegment`, which is a different thing -- a bounded stretch of an infinite 3D line.
- **Breaking:** `FeatureRegion` and `FeatureSegment` are gone, promoted to `geometry.ConvexPlanarRegion` and `geometry.LineSegment`. Neither knew what a feature was.
- A prism's default `SIDE` and `ARRIS` indices follow `TimberFeature`'s order, so `arris.5` and `BOTTOM_FRONT_EDGE` pick out the same line. The caps are the one place they cannot agree: `CAP 0` has to mean the start end.

#### Fixed

- `is_point_on_boundary` answered True for points with no material within 5mm of them in any direction. A point on a subtract's surface was taken to be the wall of the hole it made, without checking the hole has a wall -- which a cut made flush with the base's own face does not, its "wall" being the open mouth of the cut.
- An edge could be drawn straight through a notch. A cut flush with the face an arris lies in is indistinguishable, along the line alone, from a cut that formed that arris; both readings are computed now and the solid is asked where they disagree.
- `solid_bounds` raised `TypeError` on any `PathExtrusion`, calling `seg.start()` where `start` is a property. Its bound had never once been computed.
- `DerivedEdgeFeature.derive` accepted a parent naming a face that is not there -- the top of a prism extended to infinity, which rough stock is -- and produced an edge that then located to nothing.
- The convexity check on a cropped region crashed on real joinery, where clipping routinely leaves two corners a rounding error apart.

### kigumi

#### Added

- Hover highlighting, in both 3D and drawing views: what a click would take, drawn in another colour, using the click's own code rather than a cheaper likeness of it.
- Measurement picking: selecting two features writes a measurement, with the second pick deciding the viewport and invalid picks refused rather than silently accepted.
- Pick tolerances scale with the view. An edge or a vertex is snapped to rather than clicked, so the slack is specified in pixels -- 6 for an edge, 10 for a vertex -- and converted to world units at the clicked point.

#### Changed

- **Breaking (wire):** a selected edge comes back as `highlightEdgeSegments`, a list, rather than `highlightEdge`. A cut through the middle of an edge leaves a piece either side, and one line across both draws through the hole.
- Drilling into a CSG node narrows the selection to that timber, and widening the selection again drops the focus. A CSG focus means exactly one selected timber.
- Save-settings moved to the panel header, and debug drawing is a button rather than a checkbox.

#### Fixed

- Selected edges were drawn past their real boundaries, and could not be selected at all on a zoomed-out view: the tolerances the viewer worked out were dropped by the session, which rebuilds the runner payload field by field.
- A selected timber vanished behind its neighbours as soon as a feature was selected on it -- at full opacity it drew in the opaque pass, and at 0.62 it moved into the transparent one where the neighbours had already written depth. A see-through member no longer writes depth.
- Hovering over an already-selected feature blended into it. The hover draws over the selection now rather than under it.

## [0.5.0] - 2026-08-30

### kumiki

#### Added

- Added a real feature model to the CSG primitives. A feature is now an object stored on the primitive it belongs to (`CSGFeature`, with `HalfSpaceFeature`, `SimpleRectangularPrismFeature`, `SimpleCylinderFeature`, `SimpleConvexPolygonExtrusionFeature`, `SimpleLoftFeature`, `DerivedEdgeFeature`, `ProgrammableCSGFeature`), rather than an opt-in name on two of them. Features say what type they are (`CSGFeatureType`), whether a point is on them, where they lie (`locate()` returns the unbounded plane/line/point in the owner's space, or `None` where no single one describes the surface -- a cylinder's barrel, a loft side, a curved extrusion side), and how far they run (`CSGFeatureExtent`). Read them with `get_declared_features()` / `get_all_features()` / `find_feature()`.
- Added `FeatureProperties` alongside each feature, carrying how it should be treated when drawings are generated: `FeatureGroup`, `FeaturePurpose`, and a `FeatureMarkingSpec` / `FeatureMarkingStatus`.
- Added derived edges: where two declared faces meet, the edge between them is now a feature in its own right rather than something a caller had to reconstruct.
- Added typed tags on timbers. `TimberTicket.tags` holds `TimberTag` values in three kinds -- `GenericTag` for user space, `SliceTag` for slice sections, and `MemberTag` for the structural role -- and a bare string still works, becoming a `GenericTag`. Tags are stripped, deduped and ordered when the ticket is built. `TimberTicket.with_tags()` and `with_member()` return a retagged copy, preserving the ticket's `kumiki_id`.
- Added `Member`, a closed enum of structural roles arranged as a tree: a corner post is a post, a summer beam is a beam, and a beam is horizontal. Ask with `Member.is_a()` / `MemberTag.is_a()`. A timber wears exactly one member role.
- Added `safe_zero_test_sq`, which takes a *linear* tolerance for a *squared* value and squares it internally, so `eps` means a distance in model units at every call site. Passing a squared value to `safe_zero_test` compared it against a linear tolerance -- at `eps=5e-4` that treats any length below 22mm as zero, which had already been the shape of two real bugs here.
- Added `CutTimber.joints`, so cut geometry can be attributed back to the joint that produced it.

#### Changed

- **Breaking:** `CutCSG.label` is now a `CutCSGLabel` rather than an `Optional[str]`, so what a label carries can grow without revisiting every node that builds one. An unnamed node holds `CutCSGLabel.NoLabel()` rather than `None`, so reads never need a `None` check first.
  **Migrate:** read the string as `csg.label.name`; construct with `CutCSGLabel("shoulder")`. `if csg.label:` still answers what you expect -- the class defines its truthiness by whether it has a name.
- **Breaking:** a `Cutting` that removes nothing now returns `None` from `get_negative_csg_local()` rather than an `EmptyCSG`, and a `Joint` whose cuttings between them remove nothing is rejected at construction -- it would cut no timber at all.
  **Migrate:** a joint built only to carry assembly annotations needs a real cut on at least one cutting (an end cut counts).
- **Breaking:** each cutting now always wraps what it removes in one `SolidUnion` of its own, named or not, so the CSG tree has the same shape whether or not anyone named the cut.
- **Breaking:** `EPSILON_FLOAT` is gone; `EPSILON_GENERIC` (`1e-8`) is the single fallback tolerance. The two sat a hundred times apart with no rule for which applied where.
  **Migrate:** replace `EPSILON_FLOAT` with `EPSILON_GENERIC`, or pass an explicit tolerance.
- **Breaking:** `JointTicket` no longer has a `tags` field. Nothing set it, and joints are getting their own tagging system rather than sharing the timber one.
- **Breaking:** `ShoulderReliefStyle` is now `InsetShoulderReliefStyle`, and `cut_mortise_and_tenon_joint`'s `shoulder_relief_style` is now `inset_shoulder_relief_style`. The parameter is no longer `Optional`: the old `None` ("skip this step") is now the `NoRelief` member.
  **Migrate:** rename both, and pass `InsetShoulderReliefStyle.NoRelief` where you passed `None`.
- The inset-shoulder relief now cuts the mortise timber only where the tenon's shank meets the mortise's PTW, leaving its rough fringe to `relief`. Previously the pocket ran on through the fringe.
- `InsetShoulderReliefStyle.PerfectOnly` now takes the tenon's own rough excess off the tenon across all four long faces, so a pocket sized to the perfect shank still seats. This generalizes what `cut_mortise_and_tenon_joint_on_plane_aligned_timbers` used to patch in afterwards for `NotchFrom.Face` on two faces only.
- `cut_mortise_and_tenon_joint` now warns when `relief` is a `ButtJointNotchReliefConfig` and `inset_shoulder_relief_style` is anything but `NoRelief` -- the 4-sided notch is itself the inset-shoulder relief, so the style was silently ignored.
- Identical half-space cuts are no longer deduplicated. A cutting can describe the same plane twice, once as its `negative_csg` and once as end-cut metadata; the dedup that reconciled them fired only when `negative_csg` was a bare `HalfSpace`, and when it did fire it silently discarded one of the two -- which is how a plain butt joint lost its `top_end_cut` name. Both copies are kept now: subtracting a plane twice removes the same material, and a search resolves to the cut the joint authored rather than the generated end cut trailing it.

#### Removed

- **Breaking:** `Cutting.make_end_cut`. It was a duplicate of `chop_timber_end_with_half_plane` in `shavings.py` -- same signature, same maths -- which now takes the label instead.
  **Migrate:** call `chop_timber_end_with_half_plane(...)`, passing a `label` where the cut should be named.
- **Breaking:** `chop_relief_for_butt_joint_arrangement` (`relief.py`). Its one production caller, the wedged half-dovetail mortise and tenon, is face-aligned and so plane-aligned, where the 2-sided notch applies.
  **Migrate:** use the 2-sided notch; its `notch_angle` is the old minimum-flare parameter renamed. At the default `mortise_shoulder_inset` of 0 the geometry is unchanged; with the shoulder inset the mortise loses about 0.14% more material.
- **Breaking:** `chop_rough_relief_on_long_faces_beyond_shoulder_plane` (`relief.py`). Its one caller is gone; `InsetShoulderReliefStyle.PerfectOnly` now covers this, on all four faces rather than a caller-picked two.

### kigumi

#### Added

- The CSG trees moved into the timber list, and selection was rewritten around them. While timbers are selected a click drills into the CSG of the nearest *selected* timber along the ray -- even one sitting behind an unselected neighbour -- so nothing in front can steal the click while you inspect; shift-click always changes which timbers are selected.
- Added a tags section at the top of the layers tree, closed until asked for. Each row is a kind-coloured pill, the tag name, and how many members wear it: clicking selects all of them, shift-clicking adds them. It reads in reverse too -- selecting timbers any other way lights up the tags they carry, fully when every member is selected and with a `*` when only some are.
- The expanded selection pane now lists the tags across the selection as pills.

#### Changed

- Tags now cross the wire as `{kind, name}` rather than bare strings, so the viewer can tell a slice from a member. An unknown kind is shown as generic rather than dropped.
- Member rows no longer carry tag pills -- they cost more horizontal room than they earned. Tags still match in the layers search box.
- The selection breadcrumb shows each node once, and says what a click actually landed on.

## [kigumi 0.4.11] - 2026-08-23

### kigumi

#### Fixed

- Fixed project initialization failing with `error: externally-managed-environment` on machines without `uv`. The uv bootstrap no longer installs into the system interpreter (`pip install --user`, falling back to `ensurepip`), which PEP 668 forbids on Homebrew and distro Pythons; it now creates a throwaway virtual environment at `.kigumi/uv-bootstrap/` (gitignored) and installs uv there. Initialization also now probes the usual uv install locations (`~/.local/bin`, `~/.cargo/bin`, Homebrew) before bootstrapping, since a GUI-launched editor does not always inherit the shell `PATH` that uv is installed onto.

## [0.4.10] - 2026-08-22

### kumiki

#### Added

- Added a general path/arc extrusion CSG system in `kumiki/pathcsg.py`: `FancyPath` (a closed loop of `LineSegment`/`ArcSegment` pieces; `Path` is kept as an alias) and `PathExtrusion`, which extrudes an arbitrary, not-necessarily-convex 2D path along Z, with mesh (`decompose_path_into_convex_pieces`) and OCP export support. Now re-exported from the top-level `kumiki` package (`import kumiki; kumiki.FancyPath(...)`), previously only reachable via `kumiki.pathcsg`.
- Added `TimberShortEdge` (the 8 end-corner short edges, e.g. `TOP_BACK`), with `TimberFeature.short_edge()` / `TimberEdge.short_edge()` / `TimberEdge.long_edge()` conversions and a new `locate_short_edge` measuring helper. `mark_distance_from_corner_along_edge_by_intersecting_plane` / `_by_finding_closest_point_on_line` now also accept a `TimberShortEdge`.
- Implemented `cut_practice_path_extrusion_corner_end_decoration(timber, cut_corner, cut_path)`: cuts an arbitrary line/arc profile out of a timber's end corner (generalizing the rafter-tail scallop's single circular arc to any path), extruded across the timber's full rough width and subtracted.

#### Changed

- **Breaking:** Scalar values (`scalar()`, `inches()`, `feet()`, `mm()`, `cm()`, `m()`, `shaku()`, `sun()`, `bu()`, `degrees()`, `radians()`, and any arithmetic derived from them) are now plain Python `float` instead of sympy `Rational`/`Expr`. This removes sympy's exact-rational arithmetic entirely -- along with the substantial per-operation overhead of sympy's expression-construction pipeline it required -- in favor of ordinary double-precision floats. `Matrix` is no longer `sympy.Matrix`: it's a new, lightweight numpy-backed class supporting the same construction/indexing/multiplication semantics (`*` is matrix-multiply, not elementwise), but it is now immutable (`some_matrix[i, j] = x` raises `TypeError`) and no longer has a `.copy()` method (unnecessary once immutable). `Rational` is no longer importable from `kumiki.rule`.
  **Migrate:** Replace `isinstance(x, Rational)` checks with `isinstance(x, float)`. Replace any in-place `Matrix`/vector mutation with constructing a new one (e.g. `create_v3(...)`, `Matrix([...])`). Any code comparing computed values for exact equality (`a == b`) should switch to `safe_equality_test`/`safe_zero_test`, since float arithmetic can differ from the mathematically exact result by machine epsilon where exact rational arithmetic previously could not.
- **Breaking:** `cut_practice_rafter_tail_scallop_decoration` is renamed to `cut_practice_rafter_tail_scallop_corner_end_decoration`, and its `end_side: TimberEnd` / `cut_side: TimberLongFace` parameters are replaced by a single `short_edge: TimberShortEdge` parameter.
  **Migrate:** rename the call, and combine the old two args into the corresponding `TimberShortEdge` (e.g. `end_side=TimberEnd.TOP, cut_side=TimberLongFace.BACK` becomes `short_edge=TimberShortEdge.TOP_BACK`); a plain `TimberEdge` is also accepted and auto-converted.

#### Fixed

- Fixed `cut_half_blind_tenoned_dadoed_rabbeted_scarf_joint_on_aligned_timbers` (Kanawa Tsugi joint): the center peg-hole geometry was wrong -- one side of the joint drew its vertical line to the hole's far corner while the other drew to the near corner, leaving a non-square hole. The vertical lines are now both tilted correctly to keep the hole square, and the Kusabi peg accessory is now tilted to match the scarf angle (previously left un-rotated, no longer matching the actual cut).
- Fixed `solve_assembly`'s simultaneous-step search (used for interlocked/radial disassembly sequences) to check cancellation throughout its heuristic seed search rather than only between top-level candidates, so a cancelled solve aborts immediately instead of running to completion first. Also capped the heuristic seeds tried per component -- the search's cost scaled with the number of scheduled coordinates and could dominate solve time on complex components.

### kigumi

#### Added

- Added three new viewer background themes ("Bloom", "Tide", "Sunbeam") using a new soft radial-gradient "blobs" background pattern, localized in English and Japanese.

#### Changed

- The viewer's default edge display mode changed from "overlay" to "no overlay".

#### Fixed

- Fixed the right-click face picker mislabeling faces on any CSG sub-feature built in its own local coordinate frame -- e.g. a tusked mortise-and-tenon's tenon tip at a BOTTOM-end joint reported "top" instead of "tenon_bot". The picker now prefers the feature's own declared name when one exists, and otherwise re-projects the matched face's normal into the timber's own six canonical directions instead of reusing the sub-feature's incidental local-frame label.

## [0.4.9] - 2026-08-15

### kumiki

#### Added

- Added `CutTimber.from_joints(timber, joints)`: builds a `CutTimber` by collecting every `Cutting` across a list of `Joint`s whose `.timber` is that exact timber (matched by identity, the same rule `Frame.from_joints` uses). Lets joint functions that need "this timber's actual body so far" (e.g. `cut_free_house_joint`'s `housed_timbers`) do so without hand-picking a `Joint.cuttings["timberA"/"timberB"]` key, which is easy to pair with the wrong timber.
- Added a rounded-end decorative cut: `cut_practice_rounded_end_decoration(timber, rounded_face, rounded_end, radius, distance_from_end, lateral_offset=0)`. Carves a single large-radius arc across the full width perpendicular to `rounded_face`/`rounded_end` -- a gentle bowed/bullnose end profile. `distance_from_end == radius` is tangent at the lateral center and recedes toward the corners (a continuous corner-to-corner bulge); less than `radius` leaves the center flat with only the corners filleted (a warning is raised in that case).
- Added `notch_from` (`NotchFrom.Shoulder | NotchFrom.Face`) to `ButtJointNotchReliefConfig`: `cut_mortise_and_tenon_joint_on_plane_aligned_timbers` / `_on_face_aligned_timbers` can now anchor the 2-sided notch relief to the mortise's entry face instead of the real (possibly inset) shoulder. Replaces the internal-only `DisableInsetShoulderNotchingReliefConfig` with a general `shoulder_relief_style` param (`None | Rough | PerfectOnly`) on `cut_mortise_and_tenon_joint`. Added `chop_rough_relief_on_long_faces_beyond_shoulder_plane` (`relief.py`) to trim the tenon's own rough-stock excess near the shoulder, which a tight `PerfectOnly` pocket no longer covers.
- Added a "coffee table" structure example (`patterns/structures/coffee_table.py`).
- `attach_plane_aligned_timber` / `attach_face_aligned_timber` now auto-flip `original_timber_long_face_that_attached_timber_points_to` to the opposite long face (with a warning) if the requested orientation would produce a non-positive attached-timber length, only raising the original assertion if both directions fail.

#### Changed

- **Breaking:** `export_cut_timber_stl` / `export_cut_timber_step` / `export_frame_stl` / `export_frame_obj` / `export_frame_3mf` (and the STEP frame export) gained a keyword-only `local: bool = True` parameter. Per-part files are now exported in each part's own local coordinates (bottom at the origin) by default, rather than always in global (assembled) coordinates; a `combined` merged file, when requested, is still always global.
  **Migrate:** pass `local=False` at call sites that relied on the old always-global behavior for individual part files.
- Removed the deprecated `normalize_vector` / `zero_test` (and `vector_magnitude` / `equality_test`) aliases from `rule.py`; all call sites across `kumiki/`, `patterns/`, and `tests/` now use `safe_normalize_vector` / `safe_zero_test` directly.
- Removed the broken `CSG_debug_patterns.py` example patterns.

#### Fixed

- Fixed `cut_free_house_joint`: the housed timber's body was built from its raw, un-extended box, so an end cut whose plane is skewed (e.g. a miter) -- where one corner of the cross-section reaches past the timber's own un-extended origin -- had that corner chopped off flat in the housing relief instead of leaving room for the full pointed tip. Now built from the same extended-then-cut body `CutTimber.render_timber_with_cuts_csg_local` already uses for rendering.

### kigumi

#### Added

- Added two new geometry render modes to the viewer's geometry dropdown: "perfect box (no joints)" and "rough box (no joints)" -- a plain rectangular box (no CSG joint cuts at all) sized to the timber's perfect or rough cross-section, cropped in length by the frame's aggregated end-cut trims. The existing "actual" mode is relabeled "rough (actual geometry)" for clarity against the new rough/perfect distinction.
- Added a right-click context menu on a timber (in 3D space or the timber list) with "export as stl" / "export as step", exporting just that one member.
- Added an orthographic/perspective camera projection toggle to the viewer.
- Added a folder watcher that automatically refreshes the Kigumi sidebar when new `.py` files are created in the workspace, gated by the `kigumi.sidebar.autoRefreshOnNewFile` setting (default on).

#### Fixed

- Fixed the right-click face picker reporting the wrong face name for the FRONT/BACK faces (a swapped-label bug in `_detect_face_label`).

## [0.4.8] - 2026-08-10

### kumiki

#### Added

- Added a corner (right-angle) mortise-and-tenon joint: `cut_practice_mortise_and_tenon_corner_joint_on_plane_aligned_timbers`. `tenon_distance_from_end` positions the tenon along the joint-plane axis from the mortise timber's end face (0 = flush/exposed, i.e. equivalent to a tongue-and-fork corner joint); `tenon_lateral_offset` offsets it perpendicular to the joint plane. Each timber's stock is automatically end-cut flush with the other's outer face at the corner.
- Added `ButtJointNotchReliefConfig` (an alternative to `ButtJointScribeReliefConfig`) for `cut_mortise_and_tenon_joint` / `cut_mortise_and_tenon_joint_on_plane_aligned_timbers` / `cut_mortise_and_tenon_joint_on_face_aligned_timbers`: relieves only the material near an inset shoulder via a lofted frustum notch (4-sided in the general case, a cheaper 2-sided flat/flared form when the arrangement is plane-aligned) instead of scribing each timber's whole imperfect body onto the other.
- Added `ConvexPolygonSimpleLoft` CSG primitive (`kumiki/cutcsg.py`): a straight-line loft between two arbitrary index-matched convex polygons, with mesh and OCP export support -- the basis for the new notch-relief geometry above.
- `cut_mortise_and_tenon_joint_on_plane_aligned_timbers` / `cut_mortise_and_tenon_joint_on_face_aligned_timbers` gained `tenon_width_relative_to_joint` / `tenon_height_relative_to_joint`, sizing the tenon relative to the shared joint plane (width = parallel to it, height = perpendicular) instead of the tenon timber's raw local X/Y axes. Provide these two together, or `tenon_size` (now optional), not both.
- `cut_tongue_and_fork_butt_joint_on_plane_aligned_timbers` / `cut_basic_tongue_and_fork_butt_joint_on_plane_aligned_timbers` gained `shoulder_inset`, and the tongue timber now gets a proper housing/shoulder cut when the shoulder is inset from its entry face (previously only the two cheek cuts were made, with no shoulder housing at all).

#### Changed

- **Breaking:** In `cut_tongue_and_fork_butt_joint_on_plane_aligned_timbers` / `cut_basic_tongue_and_fork_butt_joint_on_plane_aligned_timbers`, `arrangement.butt_timber` and `arrangement.receiving_timber` swapped roles: `butt_timber` is now the fork (was the tongue) and `receiving_timber` is now the tongue (was the fork), matching how every other butt joint in this library assigns roles. The fork timber's end cut and slot depth were also fixed to correctly extend to the furthest tip for angled (non-perpendicular) joints, rather than just the centerline intersection.
  **Migrate:** swap which timber you pass as `butt_timber` vs. `receiving_timber` at call sites.
- **Breaking:** `tenon_size` is now optional and moved after `tenon_length` in `cut_mortise_and_tenon_joint_on_plane_aligned_timbers` / `cut_mortise_and_tenon_joint_on_face_aligned_timbers`'s parameter order (to make room for the new relative-sizing pair above).
  **Migrate:** pass `tenon_size` by keyword, or reorder positional args.
- `mortise_and_tenon_joints.py` split out of `butt_joints.py` into its own module. All functions are still re-exported from the top-level `kumiki` package, so `import kumiki; kumiki.cut_mortise_and_tenon_joint(...)` is unaffected -- only direct submodule imports (`from kumiki.joints.workshop.butt_joints import cut_mortise_and_tenon_joint`) need updating to `kumiki.joints.workshop.mortise_and_tenon_joints`.
- Cleaned up example pattern paths under `butt_joints/mortise_and_tenon/`, dropping a redundantly repeated `mortise_and_tenon_` prefix from leaf names (e.g. `mortise_and_tenon/mortise_and_tenon_double_angled` -> `mortise_and_tenon/double_angled`); removed the superseded `example_basic_mortise_and_tenon` and `example_mortise_and_tenon_45_degree_relative_tenon_size` patterns.

#### Fixed

- Fixed `chop_butt_joint_shoulder_notch_relief_4sided`'s dihedral-angle bisector: it used `Abs()` on the signed face-to-shoulder angle (making any two opposite faces always report an identical relief angle, even under a compound-angle approach where they genuinely differ) and had the reach/depth relationship along the bisector inverted. Both are fixed together (signed angle, `reach = depth * tan(dihedral / 2)`), verified by checking the actual tenon geometry stays fully cleared at every depth.
- Fixed `chop_butt_joint_shoulder_notch_relief_on_plane_aligned_timbers_2sided` with the same signed-angle/reach-depth fix (computed per side instead of from one shared value), and:
  - quad-1's flared-axis extent now accounts for the oblique stretch where the tenon's perfect cross-section actually crosses the shoulder plane (previously used the un-stretched raw half-size, understating it for any raking approach).
  - the flat-axis boundary now reaches the FURTHER of both timbers' own rough edges (previously the receiving timber's perfect edge only), guaranteeing the relief is a full transverse cut across the receiving timber's entire width rather than a pocket that could stop partway across it.

#### Deprecated

- `chop_shoulder_notch_aligned_with_timber`, `chop_shoulder_notch_on_timber_face`, and `chop_relief_for_butt_joint_arrangement` (in `kumiki.joints.workshop.shavings.relief`) are marked for future removal, superseded by `chop_butt_joint_shoulder_notch_relief_4sided` / `chop_butt_joint_shoulder_notch_relief_on_plane_aligned_timbers_2sided`. No deprecation warning emitted yet -- these still work as before.

## [0.4.7] - 2026-08-04

### kumiki

#### Added

- Added a tusked (keyed) through mortise-and-tenon joint: `cut_practice_tusked_mortise_and_tenon_joint_on_plane_aligned_timbers` (plus a `cut_basic_practice_tusked_mortise_and_tenon_joint_on_plane_aligned_timbers` convenience wrapper and pattern examples). The tenon's length is derived from an "opposite shoulder" reference on the far side of the receiving timber (`MeasureOppositeShoulderFrom` selects whether that's measured against the timber's perfect or rough boundary, with an optional `opposite_mortise_shoulder_inset`), and a tapered crosswise key (`TuskParameters`, entering from `TuskEntryFace.Front` or `.Top`, flush against the opposite shoulder plane on one side like the dovetail wedge) locks the joint, with a matching clearance cut automatically added to the receiving timber when its rough stock would otherwise block the key's slide-in path.

#### Changed

- **Breaking:** `cut_wedged_half_dovetail_mortise_and_tenon_joint_on_face_aligned_timbers` no longer takes a separate `dovetail_top_side_on_butt_timber` parameter.
  **Migrate:** set `arrangement.top_face_on_butt_timber` instead.
- **Breaking:** renamed the "nominal size" (rough/as-sawn stock boundary) concept to "rough" throughout the timber sizing API -- "nominal" collided with the opposite meaning used in standard lumber terminology (a "2x4" is nominally 2"x4" but dressed/actual size is smaller). `Timber.nominal_half_sizes` / `Timber.from_perfect_timber_within(nominal_half_sizes=...)` are renamed to `rough_half_sizes`; `kumiki.timber_shavings.get_nominal_support_distance_from_centerline` / `get_nominal_support_distance` are renamed to `get_rough_support_distance_from_centerline` / `get_rough_support_distance`; `does_shoulder_plane_need_notching`'s `check_against_nominal_size` and `chop_relief_for_butt_joint_arrangement`'s `use_receiving_timber_nominal_size_for_butting_timber_relief_depth` are renamed to their `rough` equivalents; `kumiki.example_shavings.CanonicalSquareNominalHalfSizes` / `NominalTimberConfig` are renamed to `CanonicalSquareRoughHalfSizes` / `RoughTimberConfig`. None of these have compatibility shims.
  **Migrate:** rename call sites accordingly (`nominal` -> `rough`).
- `ButtJointTimberArrangement.check_plane_aligned()` now also requires `top_face_on_butt_timber` (when set) to not be parallel to the joint alignment plane; `check_face_aligned_and_orthogonal()` gained the same check. Previously neither method validated `top_face_on_butt_timber` at all, and only `check_plane_aligned()` validated `front_face_on_butt_timber`.
- **Breaking:** renamed two `DovetailTenonWedgeAccessoryParameters` fields for clarity: `wedge_tip_extra_length` -> `wedge_tip_stickout` (matching the `Stickout` terminology used elsewhere), and `wedge_base_extra_length` -> `wedge_back_extra_length`. No compatibility shim.
  **Migrate:** rename these two keyword arguments at any `DovetailTenonWedgeAccessoryParameters(...)` call site.

#### Deprecated

- `PerfectTimberWithin.get_nominal_half_sizes` / `get_nominal_size` / `get_nominal_size_in_face_normal_axis` / `get_half_nominal_size_in_face_normal_axis`, in favor of `get_rough_half_sizes` / `get_rough_size` / `get_rough_size_in_face_normal_axis` / `get_half_rough_size_in_face_normal_axis` (same rough/nominal rename as above). Unlike the renames above, these specific methods keep working -- they emit a `DeprecationWarning` and forward to the new names.

## [0.4.6] - 2026-07-31

### kigumi

#### Added

- Added localization support (English/Japanese, auto-detected from VS Code's display language) across the viewer webview, sidebar, and package.json contributions. No manual language override yet.
- Round accessories and timbers (pegs, dowels) now render two camera-facing silhouette lines tracing their true tangent outline, since `EdgesGeometry`'s fixed dihedral-angle threshold never picks up a cylinder's faceted barrel (only its flat end caps).
- Sidebar icons: pattern items now use the `library` codicon, folders that are also directly-openable patterns use `folder-library`, the top-level Frames root uses `home`, and the top-level Patterns root uses `book`.

#### Fixed

- Fixed clicking the top/bottom end faces of round timbers always reporting "cylindrical_surface" instead of "top"/"bottom" (the barrel's curved side still isn't split into left/right/front/back, which is correct/expected).
- Fixed reusing an existing viewer panel to open a different pattern (from the sidebar) leaving the previous pattern's parameter values applied — the panel now correctly resets to the new pattern's own parameter schema and defaults.

## [0.4.5] - 2026-07-26

### kumiki

#### Added

- Added a timber frame shed structure example (a full 61-timber shed frame).

#### Fixed

- Fixed assembly freedom for the tongue-and-fork corner joint.
- Fixed assembly freedom for the keyed miter joint.

### kigumi

#### Added

- Added a footprint render color picker (four swatches: slate, moss, orange, and transparent to disable footprint rendering entirely); orange is now the default, and fill opacity was bumped up ~10 points across all colors.

#### Fixed

- Fixed a thread-safety bug in the Python runner: the main request loop and the background assembly-solve thread both wrote to stdout unsynchronized, letting a large response and a background solve result interleave and corrupt the newline-delimited JSON protocol. Writes are now serialized through a lock.
- Fixed a race where the webview's eager `requestLayersTree` request on mount kicked off a redundant background assembly solve competing with the initial `get_geometry` call for CPU/GIL time, badly inflating load time for complex frames. Removed the eager request entirely -- layers/assembly data is now always pushed proactively by the extension once it's actually ready (on refresh completion, or immediately from cache on a panel reopen).
- Fixed the assembly-preview timeline appearing to do nothing (no "still solving" indicator, nothing when finished) on slow solves: the background solve request's immediate acknowledgment was mistakenly posted to the webview as if it were the final result, prematurely clearing the "solving" state well before the real solve completed.

## [0.4.4] - 2026-07-25

### kumiki

#### Added

- Added `cut_half_blind_tenoned_dadoed_rabbeted_scarf_joint_on_aligned_timbers` (Kanawa Tsugi style scarf joint): half-blind tenoned, dadoed, and rabbeted, with a Kusabi wedge peg accessory (plus a `cut_basic_` variant and a structure example).
- Added `set_mortise_shoulder_parallel_to_face` parameter to mortise-and-tenon joints.
- New assembly solver (moving-group closure + simultaneous escape) handles interlocked/simultaneous disassembly sequences the previous solver couldn't.
- `cut_lapped_gooseneck_joint_on_aligned_timbers` now authors an assembly freedom (lift-out along `front_face_on_timber1`); `cut_mortise_and_tenon_joint` with `bore_mortise_perpendicular_to_face=True` now authors an additional perpendicular assembly freedom.

#### Changed

- **Breaking:** removed `inset_notching_style` / `InsetShoulderNotchingStyle` from `cut_mortise_and_tenon_joint` — scribe notching is now the only behavior.
  **Migrate:** drop the `inset_notching_style` argument; scribe-style notching is applied automatically.
- Plain butt, plain butt splice, and plain miter joints now use `freed_after=0` for their assembly freedom instead of a nominal-travel hack (disassembly visualization already adds its own separation padding).

#### Fixed

- Fixed `create_horizontal_timber_on_footprint` placing mudsills straddling the footprint plane instead of sitting above it.
- Fixed a sign error in `chop_relief_for_butt_joint_arrangement` that could silently produce empty/degenerate geometry for butt joints anchored far from the global origin (e.g. wedged half-dovetail tie beams cut at both ends fell back to bounding-box placeholders, or crashed headless rendering).
- Fixed several other scribe-relief bugs.
- Fixed round mortise-and-tenon joints occasionally boring the mortise hole perpendicular to the tenon axis instead of parallel.
- Fixed odd-N stool disassembly (robust nullspace rank + exact LP backstop).

### kigumi

#### Added

- Integrated the new assembly solver into the viewer, solved in the background after the frame loads.
- Added `kigumi.viewer.assemblyPreview` VS Code setting (default off).
- Added a setting to show poop-tagged joints in the pattern book.

#### Fixed

- Fixed a duplicate-refresh bug in the viewer.
- Fixed an async event handling issue in the viewer/runner communication.

## [0.4.3] - 2026-07-18

### kumiki

#### Added

- Added `cut_dropin_housed_butt_joint_on_face_aligned_timbers` (plus a `cut_basic_` variant and pattern) for drop-in housed butt joints.
- Added `cut_wedged_half_dovetail_mortise_and_tenon_joint_on_face_aligned_timbers` (plus a `cut_basic_` variant).
- Extended scribe relief to all valid butt joints, including a new `DropinButtJointSweepScribeReliefConfig` for drop-in variants.
- Added `stickout_length` to simple peg parameters.
- Tenon placement is now validated: cut functions raise if the tenon would exceed the tenon timber's boundaries.

#### Changed

- **Breaking:** joint cut functions renamed with suffixes stating their arrangement restrictions (`_on_face_aligned_timbers`, `_on_plane_aligned_timbers`, `_on_aligned_timbers`), e.g. `cut_basic_plain_cross_lap_joint` → `cut_basic_plain_cross_lap_joint_on_face_aligned_timbers`, `cut_multi_cross_lap_joint` → `cut_multi_cross_lap_joint_on_plane_aligned_timbers`, `cut_basic_lapped_gooseneck_joint` → `cut_basic_lapped_gooseneck_joint_on_aligned_timbers`.
  **Migrate:** append the arrangement suffix matching the joint's restriction; the pattern index / agent usage instructions list the new names.
- **Breaking:** `join_plane_aligned_on_place_aligned_timbers` renamed to `join_plane_aligned_on_plane_aligned_timbers` (typo fix).
- **Breaking:** the wedge in `cut_wedged_half_dovetail_mortise_and_tenon_joint_on_face_aligned_timbers` is now required — `wedge_accessory_parameters` is a required parameter (it is physically required for the joint to assemble), and `cut_basic_wedged_half_dovetail_mortise_and_tenon_joint_on_face_aligned_timbers` defaults `use_wedge=True`.
- **Breaking:** `DovetailTenonWedgeAccessoryParameters.wedge_small_height` replaced by `wedge_extra_height`: the wedge's small height is now `dovetail_depth + wedge_extra_height`, since a minimum of `dovetail_depth` is required for the joint to physically assemble.
  **Migrate:** remove `wedge_small_height` and, if a larger wedge is desired, set `wedge_extra_height` to the amount above `dovetail_depth`.
- Relicensed under the Mozilla Public License 2.0.

#### Fixed

- Wedged half dovetail assembly freedoms: disassembly now follows the diagonal direction determined by the wedge angle instead of straight along the butt axis.
- Fixed a scribe relief cutting bug.
- `cut_plain_miter_joint_on_face_aligned_timbers` now actually asserts that the timbers are face-aligned.

### kigumi

#### Changed

- Relicensed under the Mozilla Public License 2.0.

## [0.4.2] - 2026-07-12

### kumiki

#### Added

- Supported full compound (multi-axis) tenon and mortise cropping in `cut_mortise_and_tenon_joint` when `bore_mortise_perpendicular_to_face=True` is enabled, sizing the mortise hole correctly along both the receiving timber's length and width axes.

#### Fixed

- Fixed a bug where a perpendicular tenon entry on a raked joint with `bore_mortise_perpendicular_to_face=True` caused a division-by-zero that inflated the mortise hole size, cutting a channel along the entire length of the receiving timber.

### kigumi

#### Added

- Added edge thickness options and edge-mode selector (with independent selected transparency) to the Kigumi viewer.

## [0.4.1] - 2026-07-08

### kumiki

#### Added

- Added a `multi_cross_lap_post` structure example that weaves three boards and houses them into a round post.
- Assembly ordering: `Joint.with_order()` assigns frame-level disassembly order to a joint's cuttings/accessories (cut functions author intra-joint sequencing and escape freedoms at cut time). `solve_frame_assembly` and the Kigumi viewer's new assembly timeline drive the resulting step-by-step disassembly sequence.

#### Changed

- **Breaking:** `cut_free_house_joint` now accepts `housed_timbers` as a list and builds one housing cut from all housed bodies.
- **Breaking:** `JointAccessory` renamed to `Accessory`.
  **Migrate:** replace `JointAccessory` references (imports, type hints, subclasses) with `Accessory`.
- **Breaking:** `Accessory.render_csg_local()` renamed to `get_csg_local()`.
  **Migrate:** rename the method in any custom `Accessory` subclass and at call sites.
- **Breaking:** `PerfectTimberWithin.get_perfect_timber_within_CSG_local()` renamed to `get_perfect_timber_within_csg_local()` (casing fix).
  **Migrate:** rename call sites.
- **Breaking:** `timber_from_directions()` renamed to `create_timber()` (now the sole `create_timber`, with `length` as the first positional parameter); the old `kumiki.construction.create_timber()` wrapper (which took `bottom_position` first) was removed.
  **Migrate:** rename `timber_from_directions(...)` calls to `create_timber(...)`; if you called the old `construction.create_timber(bottom_position, length, ...)` positionally, switch to keyword arguments or reorder to `create_timber(length, size, bottom_position, ...)`.
- **Breaking:** `kumiki.joints.workshop.shavings.notching` module renamed to `kumiki.joints.workshop.shavings.relief`; `ShoulderNotchCSGGeometry` renamed to `ShoulderReliefCSGGeometry`, `chop_notch_for_butt_joint_arrangement` renamed to `chop_relief_for_butt_joint_arrangement`.
  **Migrate:** update imports and call sites to the `relief` module and renamed symbols.
- **Breaking:** joint/arrangement validation (`require_check`) now raises `KumikiArrangementError` (a `ValueError` subclass) instead of `AssertionError`.
  **Migrate:** catch `KumikiArrangementError` (or `ValueError`) instead of `AssertionError` around joint/arrangement construction.
- Arrangement classes (`ButtJointTimberArrangement` and friends) no longer validate field types at construction; rely on static type checking instead of a runtime error for wrong-typed fields.

#### Fixed

- Implemented `cut_multi_cross_lap_joint` to build an ordered chain of cross-lap cuts with global boundary ratio placement.
- Implemented `make_compound_joint` to merge multiple joints while preserving all cuttings/accessories with unique keys.
- CSG boundary and containment checks (`HalfSpace`, `RectangularPrism`, `Cylinder`, `ConvexPolygonExtrusion`, and CSG-tree normal averaging) now consistently use tolerance-aware comparisons instead of exact equality, fixing false negatives near boundaries in float mode.
- `BoundingBox` gained an `is_empty` flag so an empty CSG result (`EmptyCSG`, a fully-consumed `Difference`, an all-empty `SolidUnion`) is no longer mistaken for a real zero-size box at the origin; the same bug was fixed in `SolidUnion`, `Intersection`, `Difference`, and the halfspace bounding-box-clip helper.
- Fixed an undefined-name bug (`Integer`) in `Timber.is_face_perfect`.
- `safe_normalize_vector`'s float-mode path now returns `Float` components directly instead of round-tripping through `Fraction.limit_denominator` to an approximate `Rational`, removing an unnecessary precision-lossy step.

#### Removed

- **Breaking:** `get_point_on_face_global` removed (was a deprecated alias); use `get_center_point_on_face_global` instead.
- Removed the unused internal `rendering_utils.py` module (FreeCAD/Fusion360-era, not part of the public API).

### kigumi

#### Added

- Assembly timeline: drive and step through a frame's solved disassembly sequence in the viewer.

#### Fixed

- Fixed `kigumi.updateKumiki` failing its version-compatibility check when a local dev install (`v.999`) was present, blocking updates.

## [0.4.0] - 2026-07-02

### kumiki

#### Added

- `attach_timber`, `attach_face_aligned_timber`, and `attach_plane_aligned_timber` for attaching
  a new timber to an existing one by direction, face, or angled plane.
- `attach_face_aligned_timber` / `attach_plane_aligned_timber` can now extend a timber directly to
  another target timber (instead of only a fixed numeric length), touching the target's centerline
  or the near/far boundary of its projected silhouette.
- `TimberEnd` (renamed from `TimberReferenceEnd`).

#### Changed

- **Breaking:** `attach_face_aligned_timber` / `attach_plane_aligned_timber` parameter
  `attached_timber_length` renamed to `attached_timber_length_or_target` (now accepts either a
  numeric length or a target timber).
  **Migrate:** rename the keyword argument at call sites; behavior is unchanged when passing a
  numeric value.
- **Breaking:** `attach_face_aligned_timber` / `attach_plane_aligned_timber` parameter
  `attached_timber_opposite_length` replaced by `attached_timber_stickout: Stickout`.
  **Migrate:** `attached_timber_opposite_length=x` becomes `attached_timber_stickout=Stickout(x)`.
- **Breaking:** `TimberReferenceEnd` renamed to `TimberEnd`.
  **Migrate:** replace all references to `TimberReferenceEnd` with `TimberEnd`.

#### Removed

- Removed the unused FreeCAD and Fusion360 renderer/export code.

### kigumi

#### Fixed

- Fixed install script.

#### Added

- Footprint rendering and footprint patterns.
