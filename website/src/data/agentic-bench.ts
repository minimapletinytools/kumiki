// The home page's agentic workflow: a bench built in three prompts. The code is in
// website/agentic-bench/bench_step{1,2,3}.py; each `diff` is an excerpt of what the agent changed
// from the step before (the first, of what it wrote), with `…` where lines are left out.
export type DiffLine = { kind: '+' | '-' | ' '; text: string };

export type AgenticStep = { image: string; file: string; diff: DiffLine[] };

const lines = (text: string): DiffLine[] =>
  text.trim().split('\n').map((line) => ({ kind: line[0] as DiffLine['kind'], text: line.slice(2) }));

export const agenticBench: AgenticStep[] = [
  {
    image: 'agentic_bench_step1.webp',
    file: 'bench_step1.py',
    diff: lines(`
+ board_2x10 = create_v2(inches(9.25), inches(1.5))
+ seat_length = feet(6)
+ leg_height = feet(1)
+ leg_inset = feet(1)  # from each end of the seat to the leg
  …
+     for name, x in (("Leg West", -leg_x), ("Leg East", leg_x)):
+         leg = create_axis_aligned_timber(length=leg_height, size=board_2x10, …)
+         joints.append(cut_mortise_and_tenon_joint_on_face_aligned_timbers(
+             ButtJointTimberArrangement(leg, seat, TimberEnd.TOP),
+             tenon_width_relative_to_joint=inches(3, 4),
+             tenon_height_relative_to_joint=inches(6),
+             tenon_length=board_2x10[1],
+             mortise_depth=None,
+         ))
`),
  },
  {
    image: 'agentic_bench_step2.webp',
    file: 'bench_step2.py',
    diff: lines(`
+ tenon_offset = inches(2.5)  # each tenon's center from the leg's center
+ wedges = WedgeParameters(paired_edge_inset=inches(1, 4), wedge_angle=degrees(6), …)
  …
-         joints.append(cut_mortise_and_tenon_joint_on_face_aligned_timbers(
-             ButtJointTimberArrangement(leg, seat, TimberEnd.TOP),
-             tenon_height_relative_to_joint=inches(6),
+         tenons = [
+             cut_mortise_and_tenon_joint_on_face_aligned_timbers(
+                 arrangement,
+                 tenon_position=create_v2(offset, 0),
+                 tenon_height_relative_to_joint=inches(2),
+                 wedge_parameters=wedges,
+                 …
+             )
+             for offset in (-tenon_offset, tenon_offset)
+         ]
+         joints.append(merge_mortise_and_tenon_joints(tenons, relief=None))
`),
  },
  {
    image: 'agentic_bench_step3.webp',
    file: 'bench_step3.py',
    diff: lines(`
-     joints = []
+     joints = [
+         cut_practice_rounded_end_decoration(seat, rounded_face=TimberFace.FRONT, rounded_end=end,
+                                             radius=end_radius, distance_from_end=end_radius)
+         for end in (TimberFace.TOP, TimberFace.BOTTOM)
+     ]
  …
+     stretcher = create_axis_aligned_timber(length=stretcher_length, size=board_2x4, …)
+     for leg, end in ((legs[0], TimberEnd.BOTTOM), (legs[1], TimberEnd.TOP)):
+         joints.append(cut_practice_tusked_mortise_and_tenon_joint_on_plane_aligned_timbers(
+             ButtJointTimberArrangement(stretcher, leg, end, …),
+             tenon_length_past_opposite_shoulder=stretcher_stickout,
+             tusk_parameters=TuskParameters(…, entry_face=TuskEntryFace.Top),
+         ))
`),
  },
];
