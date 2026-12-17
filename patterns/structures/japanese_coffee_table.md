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
