<!-- 🤖🤖🤖🤖🤖🤖 -->
# Joint diagram notes

What each joint's diagram needs, taken from review. Read before regenerating a joint, and add to
it after each review round. The general rules are in the skill's angles and measurement sections.

From the first review (2026-11-22, PR #256). All of these notes were applied in that PR; keep them
true when regenerating.

## Assembled view only, no measurements

- **Face-aligned butt joint** (`cut_plain_butt_joint_on_face_aligned_timbers`)
- **Angled butt joint** (`cut_plain_butt_joint`)
- **Butt splice** (`cut_plain_butt_splice_joint_on_aligned_timbers`)
- **Angled miter** (`cut_plain_miter_joint`): no end cut view.
- **Right-angle miter** (`cut_plain_miter_joint_on_face_aligned_timbers`): no end cut view.

## Per joint

- **Stopped mortise and tenon** (`cut_mortise_and_tenon_joint`): don't show `mortise_depth - tenon_length` or the tenon type in the tip clearance view. No peg.
- **Kanawa-tsugi scarf** (`cut_rebated_oblique_and_dadoed_scarf_joint_on_aligned_timbers`): a third view of timber 1 alone, showing its other end, so `joint_center_relative_to_timber1_end` can be labelled.
- **Rice dumpling joint** (`cut_practice_simplified_rice_dumping_joint`): turn the rail tenon 90° about its length so it's clear what `timber_2_tenon_distance_from_outer_face` measures to. Label both post tenons `tenon_size`.
- **Box corner** (`cut_uniform_finger_corner_joint`): label one finger `finger_width/finger_count` with "(provide one or the other)" underneath.
- **Tapered finger splice** (`cut_uniform_finger_splice_joint`): the same finger label, placed on the finger's center rather than reached by witness lines.
- **Splice lap** (`cut_plain_splice_lap_joint_on_aligned_timbers`): turn the mating lap 90° so it looks like it fits the first. Measure `lap_depth` at the shoulder, not the tip.
- **Splined opposing double butt** (`cut_splined_opposing_double_butt_joint_on_face_aligned_timbers`): put the slot depth on the cut surface, where its edge shows.
- **Drop-in housed butt** (`cut_dropin_housed_butt_joint_on_face_aligned_timbers`): measure `receiving_timber_shoulder_inset` from the bottom, where the edge shows and ends at the shoulder cut.
- **Tusked through tenon** (`cut_practice_tusked_mortise_and_tenon_joint_on_plane_aligned_timbers`): measure the tusk's small width right where it is, without witness lines.
- **Round tenon** (`cut_round_mortise_and_tenon_joint`): a square butt joint, not an angled one. Turn the first view so the tenon looks like it fits its mortise.
- **Through dovetail corner** (`cut_dovetail_corner_joint`): no dimensions on the through socket.
- **Half-blind dovetail corner** (`cut_dovetail_corner_joint`): no distances dimension; the depth goes on the end surface.
- **Sliding dovetail** (`cut_practice_sliding_dovetail_joint_on_orthogonal_boards`): the housing dimension goes on the board's surface.
- **Free sliding dovetail** and **Free tapered dovetail** (`cut_free_dovetail_joint`): turn the socket's plan view so the dovetail shape shows. No forward or backward length dimensions.
- **Board in a grooved frame** (`cut_practice_board_in_grooved_rectangular_frame_joint_on_face_aligned_timbers`): board thickness on the surface.

- **Nuki joint** (`cut_practice_nuki_joint_on_plane_aligned_timbers`) and **Nuki end joint** (`cut_nuki_end_joint_on_face_aligned_timbers`): not reviewed yet (added 2026-12-04). Drawn from the side, since the profile is the point; the wedges are measured in a side view of the post in X-ray with the nuki and wedges in place. Their basic patterns use a 5 in post and a 1.5 × 4 in nuki rather than the canonical timbers, which are the same width and would leave the mortise no cheeks. On the joints page the nuki's taken-apart view still has one wedge over the nuki.
- **Four-face oblique scarf** (`cut_practice_four_face_oblique_scarf_joint_on_coaxial_matched_timbers`): not reviewed yet (added 2026-12-10). Both cut ends from `FRONT_LEFT`, `scarf_length` along timber 1's nearer prong edge, and a full-width side view of timber 1 measuring `joint_center_relative_to_timber1_end` from the joint's center to the nominal end. The example insets the valleys a timber depth past the scarf so the two lengths differ. The canonical splice timbers set `front_face_on_timber1=RIGHT`, so the drawing finds the prongs from the cut, not from the default faces.
- **Double-faced halved oblique scarf** (`cut_practice_double_faced_halved_rebated_and_oblique_scarf_joint_on_coaxial_matched_timbers`): not reviewed yet (added 2026-12-10). Both cut ends from `FRONT_LEFT`, `scarf_length` along timber 1's nearer tip edge.
- **Four-sided gooseneck splice** (`cut_practice_four_sided_gooseneck_with_dadoes_splice_joint_on_coaxial_matched_timbers`): not reviewed yet (added 2026-12-10). Both cut ends from `FRONT_LEFT`, the gooseneck's length and head length on timber 1's upper face (the widths show scaled there on the 4x5 canonical timbers, so they are not drawn). Drawn with dadoes; `dado_depth` is measured along a long edge, `dado_width` is not drawn.
- **Four-sided dovetail splice** (`cut_practice_four_sided_dovetail_splice_joint_on_coaxial_matched_timbers`): not reviewed yet (added 2026-12-13). Drawn like the four-sided gooseneck: both cut ends from `FRONT_LEFT`, `dovetail_length` on timber 1's upper face. The width and angle show scaled there on the 4x5 canonical timbers, so they are not drawn.
- **Blind housed dovetail** (`cut_practice_blind_housed_dovetail_joint_on_plane_aligned_timbers`): not reviewed yet (added 2026-12-18). The butt timber from `(1, 1, 1)`, so its tenon faces the reader, and the receiving timber from `(-1, -1, 1)`, so its housing does. The dovetail's four sizes are measured on the tenon, with the labels set clear of it.
- **Plus-shaped stub tenon splice** (`cut_plus_shaped_stub_mortise_and_tenon_splice_joint_on_coaxial_matched_timbers`): not reviewed yet (added 2026-12-18). Timber 1 from `BACK_RIGHT`, so its plus-shaped end faces the reader, and timber 2 from `FRONT_LEFT`, so its mortise does. `depth` and the two stub widths are measured on timber 1, each where its stub meets a face, with the labels set clear of the tenon.
- **Lapped dovetail splice** (`cut_half_lapped_stub_tenoned_dovetail_joint_on_face_aligned_timbers`): not reviewed yet (added 2026-12-13). Drawn like the lapped gooseneck: the tongue in `PLAN` with `dovetail_small_width`, `dovetail_length` and `dovetail_angle` (from the square line at the lap to the flank), and the socket from `BACK_RIGHT` with `dovetail_depth`. `lap_length` and `stub_tenons` are not drawn.
- **Diagonal gooseneck splice** (`cut_practice_diagonal_gooseneck_with_dadoes_splice_joint_on_coaxial_matched_timbers`): not reviewed yet (added 2026-12-12). Both cut ends from `FRONT_LEFT`, the gooseneck's length and head length along the long edge it wraps (the widths lie square to the slide, inside the timber, so they are not drawn). Drawn with dadoes; `dado_depth` is measured along a long edge, `dado_width` is not drawn.
- **L-shaped dadoed and rebated scarf** (`cut_practice_L_shaped_dadoed_and_rebated_scarf_joint_on_coaxial_matched_timbers`): not reviewed yet (added 2026-12-15). Drawn like the blind dadoed and rebated scarf on 4"x4" timbers: front face square on with the scarf's measures, top face square on with its own joint centerline distance, timber 1 from behind and below, timber 2's housing. The two long parameter names are captions on two lines.
- **Blind dadoed and rebated scarf** (`cut_practice_blind_dadoed_and_rebated_scarf_joint_on_aligned_timbers`): not reviewed yet (added 2026-12-12). Front face square on for the scarf profile, top face square on for the middle cut, timber 1 from behind and below to show the scarf, timber 2 from the front to show the housing. Drawn on 3.5"x5.5" timbers, front face 5.5" and top face 3.5", not the canonical size: the joint is for non-square stock.
- **Cross lap with narrowed mouths** (`cut_cross_lap_joint`): every view and the page renders look from `OFF_DIAGONAL` (or its mirror from below), not along the 45° diagonals, where the hidden-line pass lets an inner edge show through. Each mouth's width is measured on the cut face, between the corners where the other mouth's wall meets it.
- **Cog** (`cut_simple_cog_cross_lap_joint`): the second timber is drawn from below with `timber_1_mouth_width` across its cut-back neck.

## Kept as drawn

Tongue-and-fork corner, Drop-in dovetail, Lapped gooseneck splice, Cross lap, Cross-lap housing,
Corner lap, Splined joint with stub tenons, Wedged half-dovetail, Tongue-and-fork butt, Corner
mortise and tenon, Tongue and groove, Rounded end, Rafter tail scallop.

## Not drawn

Multiple cross lap, Mitered and keyed lap, Roundover, Free housing, Carved end profile, Straight
angled end cut.

## Joints page renders

From the joints page review (2026-12-03, PR #274), for `tools/render_joint_catalog.py`:

- Every joint gets a taken-apart view. When disassembly moves nothing (butts, miters), pull the timber that ends at the joint a little way off along its length (`separate=True`), so it's clear there's no joinery inside.
- Nothing a joint adds (a wedge, a peg) may be hidden behind a timber. Turn the camera or flip a timber until it shows. **Wedged half-dovetail** reverses the mortise timber; **Angled butt** is viewed from the back right.
- **Tongue-and-fork corner**: the corner sits in the middle of both views, with the pieces moving off evenly around it (`centered=True`).

From the second joints page review (2026-12-04, PR #274):

- In a taken-apart view, no two members that moved apart may cover each other's joinery on screen. `render_joint_catalog.py` checks this and widens the gap until they're clear; it prints any joint it can't clear. Check the taken-apart contact sheet after regenerating anyway.
- **Kanawa-tsugi**: the pieces slide apart sideways, so they also lift apart vertically (`lift=1`).
- Splines stay where they're assembled; the timbers and pegs come off them (`accessories_stay=True`).
- Accessories (splines, wedges, pegs, keys) are a warmer wood than timbers, in both the renders and the diagrams.
- Centerlines run across the whole timber, not just past the feature they locate.
- When a measurement starts from a point in space with no corner there (an arc center), mark the point with a dot.
- **Round tenon**: both views look from the tenon side, so the shoulder shows.
- **Sliding dovetail**: mark `dovetail_angle` on the tongue's end, from the line of the small width to the flank.
