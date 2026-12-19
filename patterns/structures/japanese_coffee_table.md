<!-- 🧑🧑🤖🤖🤖🤖 -->
# Japanese joinery coffee table: the prompts

[`japanese_coffee_table.py`](japanese_coffee_table.py) was written by an agent from the prompts below. Each prompt is
as it was typed, followed by a short account of what the agent did with it.

## 1

> lets create a new example sturcture for everyone. Please as a companion to this, create a doc that track seach of my prompts and follows upw ith a brief summary of what you did, so the rpompts can be used an example.

Nothing was built. The prompt did not say what the structure was, so the agent asked two questions: what to build, and
where this log should live. The answers were "I'll prompt you about it next" and "beside the frame file".

## 2

> lets make a japanese joinery coffee table example frame. start by cretaing a footprint with 4 legs on the insied of ecah corner. there is a short side (l/r) and a long side (front/back). Each posts has 4 sided stubbed gooseneck splice joint on it. the top of the legs are joined on the long side by a "plate" held on by pegged mortise and tenon joints. the plate extends past the legs by maybe 3 inches, then the 2 plates are joined to each other by keyed miter joint former a rectangular frame. the longer "plate" is split in 2 and spliced by a kanawa tsugi joint. There arelso 2 "girts" that are on the short side of the legs held on by end nuki joint, make suer it does'nt intersect the splice joints on the legs. on top of the rectangular frame, place 3 "rafters" that are held in place by a cross lap joint with narrowed mouths, they should nto fully cross over, so like they only overlap by 1/2. the 3 "Rafters" are between and within the posts, with the middle one siting right over the kanawa tsugi joint, there sholud be just enough space that their joinery does not intersect. then attach 2 table tops with rounded ends using stopped sliding dovetail joints. they slide in from the outside onto the rafters so you don't seet he dovetail opening on the outer edge. finally use a tongue nda groove borad joint to attach the 2 table top pieces.

The agent wrote the whole table in one pass: 21 timbers, 33 joints and 4 decorative cuts.

| Asked for | What was built |
|---|---|
| Footprint, 4 legs inside the corners | A 40 x 20 inch footprint, long side along X. Legs 2 1/2 inches square and 12 1/2 tall |
| Stubbed four-sided gooseneck on each leg | Each leg split with `split_timber` and spliced with a shiho kama tsugi with dadoes, 5 1/2 to 10 1/2 inches up |
| Plates on the legs, pegged mortise and tenon | `cut_basic_mortise_and_tenon_joint(..., use_peg=True)`, leg into plate |
| Plates extend 3 inches, keyed miters, a rectangular frame | Two long plates and two short ones, mitered and keyed laps at the four corners |
| Long plate split and spliced with kanawa tsugi | Both long plates, split in the middle, scarf showing on the outside |
| Girts on the short sides, end nuki, clear of the leg splices | One girt each side, 3 inches up, below the splices; nuki ends wedged from above |
| 3 rafters, cross lap with narrowed mouths, overlap by 1/2 | Rafters let half their height into the plates and standing half above |
| Rafters within the posts, the middle one over the kanawa | End rafters 1/2 inch inside the legs; the middle one on the splice's centre |
| 2 tops with rounded ends, stopped sliding dovetails from outside | Two boards, each slid on from its own side, housings stopped 2 1/2 inches from the outer edge |
| Tongue and groove between the tops | Tongue on the front board |

Readings the agent chose where the prompt could be taken more than one way:

- **"the 2 plates are joined to each other ... a rectangular frame."** Two long plates cannot make a rectangle, so it
  added two short plates across the ends and mitered all four corners.
- **"they only overlap by 1/2."** Taken as height: a rafter overlaps the plate by half its own height. It could also
  mean the rafter ends stop halfway across the plates.
- **"just enough space that their joinery does not intersect."** Taken as the end rafters and the legs. For the middle
  rafter the lap is 1/2 inch deep and the kanawa's key sits 1/2 inch below it.

One thing did not work as first written. A stopped dovetail given a length cuts the rest of the rafter down, so the two
boards' dovetails removed each other. Each is now stopped only at its outer end and runs on, so both boards share one
key along the rafter. The boards still slide on from outside and the housings still stop short of the outer edge.

Checked: the frame builds with no warnings, every timber is one solid, and no two timbers intersect. It was looked at
in headless renders only, not in the Kigumi viewer.

## 3

> can yo ucheckout in main worktre

No change to the table. The agent had been working in a separate git worktree; it checked the branch out in the
main one so the frame could be opened there.

## 4

> ok a few thing,s make the table top a bit bigger/widre than the base. lessen the overlap betwene the rafters and the plates. extend the rafters by 1 inch beyond the plate.

Three sizes changed, and nothing else:

| Asked for | Before | After |
|---|---|---|
| Top bigger and wider than the base | 2 inches past the plates at the ends, 1 1/2 at the sides | 4 at the ends, 3 at the sides: 54 x 26 inches |
| Less overlap between rafters and plates | A rafter let half its height (1 inch) into the plates | A quarter (1/2 inch), so each lap is 1/4 inch deep |
| Rafters 1 inch beyond the plate | Rafter ends flush with the plates' outer faces | 1 inch past them, front and back |

The smaller overlap raises the top by 1/2 inch, to 17 inches. The dovetails still stop 1 inch from the rafter ends,
which now puts the end of each housing 3 inches in from the top's outer edge.

Checked as before: it builds with no warnings and no two timbers intersect.

## 5

> make the tabletop a litle bigger staill,and then can you do 3 fingers on the keyed miter joints. then remov ethe 2 kanawa tsugis, instead relpace them with 2 hakosen tsugi joints, the front and top faces should face outwards and downards so that the keyed faces are not visible. the joints should eb between thearfters so that no rafter is sitting on top of a splice joint.

| Asked for | What changed |
|---|---|
| Top a little bigger still | 5 inches past the plates at the ends and 4 at the sides: 56 x 28 inches |
| 3 fingers on the keyed miters | The corners use `cut_mitered_and_keyed_lap_joint_on_plane_aligned_timbers(..., num_laps=3)` in place of the basic variant, which cuts two |
| Hakosen tsugi in place of the kanawa tsugi | `cut_basic_practice_hakosen_tsugi_on_coaxial_matched_square_timbers` on both long plates |
| Splices between the rafters | The front plate is split midway between the left and middle rafters, the back plate midway between the middle and right ones. Each splice is 6 1/4 inches long in a 14 3/4 inch gap |

One instruction was not followed to the letter. The prompt says the front and top faces should face outwards and
downwards "so that the keyed faces are not visible". In this joint the keys enter through the front and top faces, so
facing the front face outwards would put a key on the outside of the table. The agent went by the stated purpose: the
front face looks into the table and the top face looks down. The outside and the upper face of each plate show one
square line.

The two splices are staggered, one towards each end, so the two plates are not weakened at the same place. The prompt
did not ask for that.

Checked as before: it builds with no warnings and no two timbers intersect.

## 6

> the peg on the post to plate joints should be like 15mm

The four leg pegs are 15 mm square, up from about 3.5 mm. The basic mortise and tenon sizes its own peg (a sixth of
the tenon's thinnest dimension), so the joint is now written out with
`cut_mortise_and_tenon_joint_on_face_aligned_timbers` and the same tenon the basic variant cut: 3/4 of the leg along
the plate, 1/3 across, 3/4 of the way up through the plate. Each peg sits at the middle of the tenon's length and
enters through the outside face of its plate.

A first attempt sized the tenon in the leg's own axes, which is deprecated and turned the tenon a quarter turn on two
of the legs, since the legs at different corners face different ways. Sizing it relative to the joint fixed that.

Checked as before: it builds with no warnings and no two timbers intersect.

## 7

> lest try something funny, put a brace between the front right leg and front plalte ,and back left leg and back plate. the brace should be at 60 degrees (more vertical than horizontal) and held in with a mortise and tenon joint the plate should be 4mm thinner than the legs and also make the legs 4mm thinner than the top plate so there is a cliff wher ethey meet.

| Asked for | What was built |
|---|---|
| A brace from the front right leg to the front plate, and from the back left leg to the back plate | Two braces placed with `join_timbers`, each leaning in towards the middle of the table |
| 60 degrees, more vertical than horizontal | 60 degrees from horizontal |
| Mortise and tenon | A 3/4 inch tenon at each end, `cut_mortise_and_tenon_joint_on_plane_aligned_timbers` |
| Legs 4 mm thinner than the plate | Legs are 2 1/2 inches less 4 mm, square. The plates are centred on them, so the step is 2 mm on each side |
| "the plate should be 4mm thinner than the legs" | Read as the brace: it is 4 mm thinner than the leg, again 2 mm each side. The plate cannot be both thinner and thicker than the legs |

Two things were moved to make room on the leg, which the prompt did not ask for. A brace this steep covers 2 1/2
inches of the leg's height, and the girt and the splice left only 1 1/2 between them:

- the girts are 1/2 inch lower, centred 2 1/2 inches up;
- the leg splices are 1 inch higher, now from about 6 3/4 to 11 1/2 inches.

The basic mortise and tenon was tried first. On a brace it sizes the tenon along the brace's own direction, which ran
it deep into the leg and into the girt's tenon. The intersection check caught it, and the tenon is now a set 3/4 inch.

Checked as before: it builds with no warnings and no two of the 23 timbers intersect.

## 8

> back to the joinery bench, please get ird of the 60 degree braces we added, and then for the sliding dovetails on the tabletop, repalec withem with keyed ones (we just merged this new joint) the keys should be slightly offset into the center so that the keys push the table top boards into each other holder them in place (offset by 1 mm)

| Asked for | What was built |
|---|---|
| Remove the 60 degree braces | Both braces and their tenons are gone: 21 timbers. The legs stay 4 mm narrower than the plates |
| Keyed sliding dovetails on the top | `cut_practice_sliding_dovetail_joint_with_locking_keys`, one key for each board on each rafter: six keys, 1/2 by 1/4 inch and as long as the rafter is wide, 4 inches in from the rafter's end |
| Keys offset 1 mm toward the centre, pressing the boards together | Each key's housing in the board is 1 mm further out than its slot in the rafter, so driving the key in pushes the board inward |

The joint had no way to offset a key between its two timbers, so `SlidingDovetailKeyParameters` gained
`housing_draw_offset`, which moves the housing in the receiving timber and leaves the slot in the butt timber.

A key goes in from below: its housing in the board runs on beside the rafter by the key's own length, the key goes up
into that, then slides across the dovetail. The key is drawn in the rafter's slot, so in the model it overlaps the
board by the 1 mm it would press on.

The girts and leg splices were not moved back to where they were before the braces.

Checked as before: it builds with no warnings and no two of the 21 timbers intersect.
