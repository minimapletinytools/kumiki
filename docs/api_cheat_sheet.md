<!-- 🧑🧑🧑🤖🤖🤖 -->
# API cheat sheet

The signatures of what a frame most often uses, and one complete small frame. The usage instructions
and concepts say when to use each and why; this is what to type. For anything not here, look the name
up (Kigumi's agent: `kumiki_api`, or `kumiki_source` to read and search kumiki's files) rather than guessing.

All of these come from `from kumiki import *`. Lengths are metres unless made with a unit.

## Units and vectors

```python
mm(numerator, denominator=1)      # mm(90); mm(1, 2) is half a millimetre
inches(numerator, denominator=1)  # inches(7, 2) is 3.5"
feet(numerator, denominator=1)
degrees(numerator, denominator=1) # degrees(45, 2) is 22.5 degrees, in radians
radians(numerator, denominator=1)
create_v2(x, y)                   # a size (width, height), or a point on the footprint
create_v3(x, y, z)                # a point in the world; Z is up
```

## Creating Timbers

make a footprint first and add timbers to it:

```python
Footprint(corners=(create_v2(...), ...))   # the corners, in order around it
create_vertical_timber_on_footprint_corner(footprint, corner_index, length, location_type, size, ticket=None) -> Timber
create_vertical_timber_on_footprint_side(footprint, side_index, distance_along_side, length, location_type, size, ticket=None) -> Timber
create_horizontal_timber_on_footprint(footprint, corner_index, location_type, size, length=None, ticket=None) -> Timber
# location_type: FootprintLocation.INSIDE (the usual), OUTSIDE or CENTER
```

join timbers together:

```python
join_face_aligned_on_face_aligned_timbers(timber1, timber2, location_on_timber1, stickout, size, lateral_offset_from_timber1=0,
                                          feature_to_mark_on_joining_timber=None, orientation_face_on_timber1=None, ticket=None) -> Timber
join_timbers(timber1, timber2, location_on_timber1, location_on_timber2=None, lateral_offset=0, stickout=Stickout(...),
             size=None, orientation_width_vector=None, ticket=None) -> Timber
# stickout: Stickout.nostickout() to end at the two timbers' centerlines
```

creating timbers with no relations

```python
create_axis_aligned_timber(bottom_position, length, size, length_direction, width_direction=None, ticket=None) -> Timber
create_timber(length: Numeric, size: V2, bottom_position: V3,
                          length_direction: Direction3D, width_direction: Direction3D,
                          ticket: Optional[Union[TimberTicket, str]] = None) -> 'Timber'
```

- `bottom_position` is the center of the timber's bottom end, not a corner: a timber lying flat at Z = 0 is half below the ground.
- `size` is `(width, height)`: the width runs along `width_direction`, the height along the third axis.
- `length_direction` and `width_direction` are `TimberFace`s naming world directions: `TOP` is +Z, `RIGHT` +X, `FRONT` +Y.
- `ticket` is the timber's name (a string), or a `TimberTicket(path, material=None, reference_features=(), tags=())`.
  `material="white_oak"` says what it is made of; an `AccessoryTicket` takes one too. `frame.with_material_database(MaterialDatabase().with_material("my_wood", WoodInfo(color=MaterialColor("8a6a48"))))` adds or changes a material.

For imported stock, use `create_stl_timber(reference, stl_path, *, units='mm', placement=None)`.
Omit placement for an editable placeholder; see [STL timbers](stl_timbers.md).

## Joints

A `FauxTimber` lets an end-based cutter work across a perfect rectangular board or timber.
Choose two perpendicular faces of the stock. For a tenon on its right edge, use
`edge = FauxTimber(board, top=TimberFace.RIGHT, front=TimberFace.FRONT)` as the butt timber
with `TimberEnd.TOP`, then call `edge.restore_joint(joint)` before assembling the frame.
The shoulder spans the edge, and the blank must already reach the tenon tip.
[See the off-center board-edge tenon example](../patterns/mixed/mortise_and_tenon_joints_patterns.py).

For a blind wedged tenon, pass `wedge_parameters` to the rectangular mortise-and-tenon cutter.
This example cuts a 2 mm kerf 30 mm back from the tip and flares the two X walls from the shoulder through the full 50 mm mortise.

```python
joint = cut_mortise_and_tenon_joint_on_face_aligned_timbers(
    arrangement, tenon_width_relative_to_joint=mm(40), tenon_height_relative_to_joint=mm(25),
    tenon_length=mm(40), mortise_depth=mm(50),
    wedge_parameters=WedgeParameters(
        wedge_orientation=WedgeOrientation.SPREAD_X, wedge_position=mm(4),
        wedge_length=mm(30), tenon_kerf_size=mm(2), mortise_side_angle=degrees(5),
    ),
)
```

The wedge has a 5° included angle by default. A zero-width kerf leaves center and depth references.
With `bore_mortise_perpendicular_to_face=True`, the flare follows the face-normal bore. The kerf depth is measured along the tenon at the wedge centerline, from its trimmed end.
The kerf stops at the shorter of the wedge and tenon lengths. Any excess wedge length projects beyond the tenon tip.
[See the adjustable blind wedged tenon](../patterns/mixed/mortise_and_tenon_joints_patterns.py).

### Arrangements

Most joint functions take an arrangement naming the timbers in the joint and the "orientation" of the joint.

```python
ButtJointTimberArrangement(butt_timber, receiving_timber, butt_timber_end,
                           front_face_on_butt_timber=None, top_face_on_butt_timber=None)
DoubleButtJointTimberArrangement(butt_timber_1, butt_timber_2, receiving_timber,
                                 butt_timber_1_end, butt_timber_2_end, front_face_on_butt_timber_1=None)
CornerJointTimberArrangement(timber1, timber2, timber1_end, timber2_end, front_face_on_timber1=None)
TriCornerArrangement(timber1, timber2, timber3, timber1_end, timber2_end, timber3_end)
CrossJointTimberArrangement(timber1, timber2, front_face_on_timber1=None)
SpliceJointTimberArrangement(timber1, timber2, timber1_end, timber2_end, front_face_on_timber1=None, top_face_on_timber1=None)
# ends: TimberEnd.BOTTOM/TOP
# faces: TimberLongFace.LEFT/RIGHT/FRONT/BACK
```

### Common Joints

A list of joints to use dependening on the application. Always use for the `cut_basic_*` variants first (they size the cut from the timbers); call the underlying `cut_*` function when you need more control over its parameters.

Example usage of joints can be found in the `patterns` folder in source, you can search for them using `kumiki_source(search="pattern")` tool.


| Basic joint signature | When to use |
|---|---|
| `cut_basic_practice_simplified_rice_dumping_joint(arrangement: TriCornerArrangement) -> Joint` | Stock-sized practice version of the rice dumpling joint. For explicit dimensions, use `cut_practice_simplified_rice_dumping_joint` (alias `cut_简化粽角榫`). Join the tenoned rail (2) to the receiving rail (3), then insert the post. Its two tenon length arguments can hide the tenons: [the three forms](assets/rice-dumpling-joint-forms.png). [Joint preview](assets/zongjiao-joint.png) |
| `cut_basic_practice_embracing_shoulder_joint_on_face_aligned_timbers(arrangement: TriCornerArrangement) -> Joint` | Chinese table corner under a separate top (抱肩榫): timber 1 is the leg, timbers 2 and 3 are aprons thinner than it and flush outside. The aprons drop onto the leg's hanging keys; the leg keeps a long and a short tenon for the top frame. For explicit dimensions, or no keys or tenons, use `cut_practice_embracing_shoulder_joint_on_face_aligned_timbers`. [Joint preview](assets/embracing-shoulder-joint.png) |
| `cut_basic_practice_mitered_shoulder_mortise_and_tenon_joint_on_face_aligned_timbers(arrangement: ButtJointTimberArrangement) -> Joint` | Mortise and tenon with a mitered shoulder on the show face (格肩榫), for flush square stock. `front_face_on_butt_timber` names the show face. [Joint preview](assets/mitered-shoulder-joint.png) |
| `cut_basic_practice_double_mitered_shoulder_mortise_and_tenon_joint_on_face_aligned_timbers(arrangement: DoubleButtJointTimberArrangement, tenon_meeting: TenonMeeting=TenonMeeting.MITERED) -> Joint` | Two rails at right angles into one leg, each flush with the leg on its outside face, e.g. stretchers at a table corner. [Joint preview](assets/double-mitered-shoulder-joint.png) |
| `cut_basic_plain_miter_joint(arrangement: CornerJointTimberArrangement) -> Joint` |Mitered frame corners. |
| `cut_basic_plain_miter_joint_on_face_aligned_timbers(arrangement: CornerJointTimberArrangement) -> Joint` | |
| `cut_basic_tongue_and_fork_corner_joint_on_plane_aligned_timbers(arrangement: CornerJointTimberArrangement, tongue_thickness: Optional[Numeric]=None, tongue_position: Numeric=scalar(0)) -> Joint` | |
| `cut_basic_tongue_and_fork_butt_joint_on_plane_aligned_timbers(arrangement: ButtJointTimberArrangement, tongue_thickness: Optional[Numeric]=None, tongue_position: Numeric=scalar(0), shoulder_inset: Numeric=scalar(0)) -> Joint` | |
| `cut_basic_plain_butt_joint(arrangement: ButtJointTimberArrangement) -> Joint` |Plain contact between members. |
| `cut_basic_plain_butt_joint_on_face_aligned_timbers(arrangement: ButtJointTimberArrangement) -> Joint` | |
| `cut_basic_plain_butt_splice_joint_on_aligned_timbers(arrangement: SpliceJointTimberArrangement) -> Joint` | |
| `cut_basic_splined_opposing_double_butt_joint_on_face_aligned_timbers(arrangement: DoubleButtJointTimberArrangement, slot_facing_end_on_receiving_timber: TimberEnd) -> Joint` | |
| `cut_basic_plain_splice_lap_joint_on_aligned_timbers(arrangement: SpliceJointTimberArrangement) -> Joint` |Lengthening a timber. |
| `cut_basic_rebated_oblique_and_dadoed_scarf_joint_on_parallel_and_face_aligned_timbers(arrangement: SpliceJointTimberArrangement) -> Joint` | |
| `cut_basic_practice_four_face_oblique_scarf_joint_on_coaxial_matched_timbers(arrangement: SpliceJointTimberArrangement) -> Joint` | |
| `cut_basic_practice_double_faced_halved_rebated_and_oblique_scarf_joint_on_coaxial_matched_timbers(arrangement: SpliceJointTimberArrangement) -> Joint` | |
| `cut_basic_practice_four_sided_gooseneck_with_dadoes_splice_joint_on_coaxial_matched_timbers(arrangement: SpliceJointTimberArrangement) -> Joint` | |
| `cut_basic_practice_four_sided_dovetail_splice_joint_on_coaxial_matched_timbers(arrangement: SpliceJointTimberArrangement) -> Joint` | |
| `cut_basic_practice_diagonal_gooseneck_with_dadoes_splice_joint_on_coaxial_matched_timbers(arrangement: SpliceJointTimberArrangement) -> Joint` | |
| `cut_basic_practice_blind_dadoed_and_rebated_scarf_joint_on_parallel_and_face_aligned_timbers(arrangement: SpliceJointTimberArrangement) -> Joint` | |
| `cut_basic_practice_blind_dadoed_and_rebated_scarf_joint_on_coaxial_matched_square_timbers(arrangement: SpliceJointTimberArrangement) -> Joint` | |
| `cut_basic_practice_L_shaped_dadoed_and_rebated_scarf_joint_on_coaxial_matched_timbers(arrangement: SpliceJointTimberArrangement) -> Joint` | |
| `cut_basic_practice_stub_tenoned_scarf_joint_on_aligned_timbers(arrangement: SpliceJointTimberArrangement) -> Joint` | |
| `cut_basic_wedged_half_dovetail_mortise_and_tenon_joint_on_face_aligned_timbers(tenon_timber: TimberLike, mortise_timber: TimberLike, tenon_end: TimberEnd) -> Joint` | |
| `cut_basic_half_lapped_stub_tenoned_dovetail_joint_on_face_aligned_timbers(arrangement: SpliceJointTimberArrangement) -> Joint` | |
| `cut_basic_half_lapped_dovetail_joint_on_face_aligned_timbers(arrangement: SpliceJointTimberArrangement) -> Joint` | no stub tenon |
| `cut_basic_lapped_gooseneck_joint_on_aligned_timbers(gooseneck_timber: TimberLike, receiving_timber: TimberLike, receiving_timber_end: TimberEnd, gooseneck_timber_face: TimberLongFace) -> Joint` | |
| `cut_basic_dropin_dovetail_butt_joint_on_face_aligned_timbers(arrangement: ButtJointTimberArrangement, *, receiving_timber_shoulder_inset: Numeric=scalar(0)) -> Joint` | |
| `cut_basic_dropin_housed_butt_joint_on_face_aligned_timbers(housed_timber: TimberLike, receiving_timber: TimberLike, housed_timber_end: TimberEnd, housed_timber_face: TimberLongFace, receiving_timber_shoulder_inset: Numeric=scalar(0)) -> Joint` | |
| `cut_basic_mitered_and_keyed_lap_joint_on_plane_aligned_timbers(arrangement: CornerJointTimberArrangement) -> Joint` | |
| `cut_basic_practice_tusked_mortise_and_tenon_joint_on_plane_aligned_timbers(arrangement: ButtJointTimberArrangement) -> Joint` | |
| `cut_basic_plain_corner_lap_joint_on_plane_aligned_timbers(arrangement: CornerJointTimberArrangement) -> Joint` |Lapped sill or plate corners. |
| `cut_basic_plain_cross_lap_joint(arrangement: CrossJointTimberArrangement) -> Joint` | |
| `cut_basic_plain_cross_lap_house_joint(arrangement: CrossJointTimberArrangement) -> Joint` | |
| `cut_basic_multi_cross_lap_joint_on_plane_aligned_timbers(timbers: List[TimberLike], starting_face_on_first_timber: TimberFace) -> Joint` | |
| `cut_basic_mortise_and_tenon_joint(arrangement: ButtJointTimberArrangement, *, use_peg: bool=False) -> Joint` |A beam into a post, or a rail into a leg. |
| `cut_basic_round_mortise_and_tenon_joint(arrangement: ButtJointTimberArrangement) -> Joint` | |
| `cut_basic_tongue_and_groove_joint(tongue_board: Board, groove_board: Board) -> Joint` |Joining board edges. |
| `cut_basic_practice_sliding_dovetail_joint_on_orthogonal_boards(arrangement: ButtJointBoardArrangement) -> Joint` | |
| `cut_basic_dovetail_corner_joint(arrangement: CornerJointTimberArrangement, *, half_blind: bool=False) -> Joint` |Box and drawer corners. |
| `cut_basic_practice_roundover_decoration(timber: BlockLike, edges: List[TimberEdge]) -> Joint` | |
| `cut_basic_practice_rounded_end_decoration(timber: BlockLike, rounded_face: TimberFace, rounded_end: TimberFace) -> Joint` | |
| `cut_basic_practice_rafter_tail_scallop_corner_end_decoration(timber: BlockLike, short_edge: TimberShortEdge) -> Joint` | |
| `cut_basic_practice_mortise_and_tenon_corner_joint_on_plane_aligned_timbers(arrangement: CornerJointTimberArrangement, *, use_peg: bool=False) -> Joint` | |

Basic rectangular and round tenons stop short of the receiving timber’s far side, reserving a quarter of the available insertion depth. The existing face-aligned rectangular basic uses the same recipe. Use the full cutters for through tenons or explicit dimensions. Tusked and wedged-half-dovetail basics retain their through-tenon recipes.

The face-aligned basic cross-lap, housing and mortise-and-tenon names are deprecated; use the general basics above. Custom-shape cutters and the already-sized free housing and grooved-panel cutters do not need separate basic wrappers.

This is not the complete list of joints. Search patterns to find joints not listed here. (TODO create a complete list of all joints)

| Finger joint example | Parameters |
|---|---|
| [Basic box corner](../patterns/basic_joints_patterns.py) | `cut_basic_finger_corner_joint(arrangement)` sizes equal fingers from the average board thickness. |
| [Basic finger splice](../patterns/basic_joints_patterns.py) | `cut_basic_finger_splice_joint(arrangement, *, splice_point=None)` uses an overlap twice the fitted finger width. |
| [Box corner](../patterns/corner/finger_corner_joint_patterns.py) | `cut_uniform_finger_corner_joint(arrangement, finger_count=None, *, finger_width=None)` (alias `cut_box_corner_joint`). Depth follows the mating piece. |
| [Finger splice](../patterns/splice/finger_splice_joint_patterns.py) | `cut_uniform_finger_splice_joint_on_coaxial_matched_timbers(arrangement, finger_length, finger_count=None, *, finger_width=None, taper_angle=atan(1/8), splice_point=None)`. The point locates the middle of the overlap in world space. Use a zero angle for straight fingers. |

For the explicitly sized cutters, pass either `finger_count` or `finger_width`. Omitting both gives five equal fingers across the two members. Fixed widths start at the arrangement’s front face, where timber 1 keeps the first finger. Any remainder forms the last finger at the opposite face. For a tapered splice, the specified width is measured halfway along the overlap.

Kanawa-tsugi (`cut_rebated_oblique_and_dadoed_scarf_joint_on_parallel_and_face_aligned_timbers`) and the lapped gooseneck take `stub_tenons=SpliceLapStubTenonParameters.single_stub_tenon(width)` or `.multi_stub_tenon(width, count, spacing)`. The stubs stand in the lap, which fixes their length and depth; positions are measured from timber 1's centerline. None means no stubs. Kanawa-tsugi's `stub_tenon_width` is deprecated.

## Creating the frame

Your kumiki project is not done until there is a `@frame` decorated function that returns a Frame. Always use Frame.from_joints and pass in the list of joint objects returned by the joint functions above. If Only use `additional_unjointed_timbers` if there are timbers that have no joints.

```
def from_joints(cls, joints: List[Joint],
                    additional_unjointed_timbers: Optional[List[PerfectTimberWithin]] = None,
                    name: Optional[str] = None,
                    kiwari: Optional['Kiwari'] = None) -> 'Frame': 
```

```python
@frame
def my_frame(k: Optional[Kiwari] = None) -> Frame:
    ...
    return Frame.from_joints(joints, additional_unjointed_timbers=None, name="my frame", kiwari=k)
```

## Cut list

The rough stock to buy or mill, pieces of the same size together. Lengths include tenons, with nothing added for trimming.

```python
cut_list = create_rough_cut_list(frame)
print(format_cut_list(cut_list, '"'))   # a text table; "mm" if no unit is given
cut_list.items[0].quantity              # also thickness, width, length, material, names
```

## Print clearance

For a part to be 3D printed, mark the faces that need room to fit their mate; exports move them back.

```python
joint = with_print_clearance(joint, on=post)                                   # every face its cuts make in the post
joint = with_print_clearance(joint, MortiseAndTenonFeatures.MORTISE_LEFT, on=post)  # just one face
waste = with_print_clearance(waste)                                            # every face of a CSG
export_cut_timber_stl(cut, "post.stl", clearance=mm(0.2))                      # also export_frame_stl / _3mf
export_frame_stl(frame, "out", scale=0.1, clearance=mm(0.2))                   # a 1:10 model; the clearance is not scaled
```

The joint functions mark their own house side (mortise, socket, fork, groove, housing; a spline's or tusk's
mortise too), so a frame exported with a clearance fits without marking anything. Tenons, pegs, keys and
wedges stay as drawn. A joint that can't mark itself yet (the mitered and keyed lap, the multi cross lap) sets
`Cutting.print_clearance_unsupported` (`without_print_clearance(cutting, reason)`), and exporting it with
a clearance warns. Clearance takes material away: a cut-out shape grows, a solid one shrinks. A face blended into the body (shared with a
shape it joins) stays put. Kigumi's export options have a print clearance field (STL and 3MF) and a scale.

## Drawings

Draw by hand: a `Drawing` of the timbers, with `Measure`s between their features in each view.

```python
from kumiki.drawings.drawing import Drawing, shop_drawing_viewports
from kumiki.drawings.measure import Measure, Beside, DimensionSide
...
post = frame.cut_timber_of(post_timber)
shop = Drawing(name="post", timbers=[post.timber], viewports=shop_drawing_viewports(),
               measurements={"Front": [Measure(post.face(TimberFace.BOTTOM), joint.feature(MortiseAndTenonFeatures.SHOULDER),
                                               placement=Beside(DimensionSide.BELOW, lane=1))]})
frame = replace(frame, drawings=[shop])
```

Measurements for the 3D view go on the frame itself. The measurement kind and plane is worked out from the two features if it is not provided.

```python
frame = frame.with_measurements([Measure(post.face(TimberFace.BOTTOM), post.face(TimberFace.TOP), label="post {value}")])
```

A `Note` is a measurement that is only text, at a feature or a point, and goes in the same lists as a `Measure`. On a drawing it lies on the sheet and its sizes are the sheet's; in the 3D view it lies in `plane` (the floor by default) and its sizes are the world's:

```python
Drawing(name="post", timbers=[post.timber], measurements={"Front": [Note("NORTH POST", anchor=post.face(TimberFace.BOTTOM), font_size=mm(5))]})
frame = frame.with_measurements([Note("slab by others", anchor=(0, 0, 0), font_size=inches(4), box_size=(feet(3), feet(1)))])
```

`with_auto_drawings`, `with_drawings`, `plan_drawing` and `piece_drawing` (kumiki/drawings/auto_drawings.py) generate drawings; they are deprecated.

Slow drawing work can go in a finishing routine (`frame.with_finishing`, `Finishing.add_drawing`). Use the `kumiki_source` tool to see the following files:

- `kumiki/drawings/drawing.py`: `Drawing`, `Viewport` (named by its label or `id`), `View`, `shop_drawing_viewports()`, `elevation_viewports()`
- `kumiki/drawings/measure.py`: `Measure`, and its placements `Auto`, `Beside`, `Offset`
- `Joint.feature`, `CutTimber.feature` / `face` / `edge` / `corner` (kumiki/timber.py), and the names in `kumiki/joints/workshop/feature_names.py`, name the features to measure between; the `describe` tool lists them for a timber
- `kumiki/finishing.py`: `Finishing`
- drawn by hand, no generation: `patterns/structures/my_cute_frame.py` (small), `patterns/structures/12x16_shed.py` (a whole frame, views from its joints), `hidden_structures/cat_corner_cot.py` (a whole frame, with helpers); and "Drawing by hand" in `agent_usage_instructions.md`
- `unknown_features(frame, drawing)` (kumiki/drawings/auto_drawings.py): what a one-piece drawing's dimensions leave unknown, from the feature solver


## Examples

Use these files as source references for the concepts you need. Each starts with its
purpose, a short concept list, and implementation details. Public examples live in
`patterns/structures/`; open a file in Kigumi or find it with `kumiki_source`.

| Example | Good reference for | Kiwari controls |
|---|---|---|
| [Starter frame](../patterns/structures/my_cute_frame.py) | Simple four-member frame; face-aligned and axis-oriented construction; pegged tenons | None; source dimensions |
| [Simple sawhorse](../patterns/structures/horsey_example.py) | Small furniture; orthogonal feet, posts, stretcher, and top beam | None; source dimensions |
| [Wedged twin-tenon bench](../patterns/structures/wedged_tenon_bench.py) | Arched slab feet with two through-tenons per foot and two flush wedges per tenon | None |
| [Double-sawhorse workbench](../patterns/structures/doublesawhorseworkbench.py) | Furniture; through/stopped tenons; cross-lapped stretcher and tool tray | None; source dimensions |
| [Coffee table](../patterns/structures/coffee_table.py) | Furniture; several joints meeting shared legs; tusked stretchers and decorative cuts | None; source dimensions |
| [Japanese joinery coffee table](../patterns/structures/japanese_coffee_table.py) | Furniture; ten kinds of Japanese joint on shared timbers: spliced legs and plates, keyed miters, nuki ends, cross laps, keyed sliding dovetails, tongue and groove; [the prompts it was written from](../patterns/structures/japanese_coffee_table.md) | None; source dimensions |
| [Dovetailed sawhorse](../patterns/structures/dovetailed_sawhorse.py) | Non-square construction; splayed legs; tapered dovetails; router templates | Sizing and angles: height, timber dimensions, leg spacing and splay; separate template-tool controls |
| [Wood character](../patterns/structures/ki_kanji.py) | Small sculpture; diagonal members; splined and pegged joints; curved profiles | None; source dimensions |
| [Cross-lapped post](../patterns/structures/multi_cross_lap_post.py) | Three boards at 60-degree plan intervals; round stock; multi-member joinery | None; source dimensions and count |
| [Oscar's shed](../patterns/structures/oscarshed.py) | Small standard timber-frame building; **single-pitch rafters** housed in unequal-height plates | None; source dimensions and counts |
| [12x16 timber frame shed](../patterns/structures/12x16_shed.py) | Medium standard frame, after Jack Sobon's 12x16 shed; floor joists; angled braces; two doorways; **paired rafters joined at the peak** with collars; shop drawings by hand | Structural counts: joists, rafter pairs, intermediate posts; sizing: footprint |
| [120-square-foot tiny house](../patterns/structures/tinyhouse120.py) | Medium standard frame; king posts and ridge beam; **ridge-supported rafters** with eave extensions | None; source dimensions and counts |
| [Multiple frames: pavilion yard](../patterns/structures/multiple_frames.py) | Multiple frames in one file; roofed timber pavilion; simple building models as context | Shared model spacing/height; independent pavilion member sizes, roof rise and rafter count |

Development fixtures live together in `hidden_structures/`, outside the published
pattern catalog. They are useful for specific mechanisms rather than as starting designs:

| Development example | Concepts |
|---|---|
| [Assembly preview](../hidden_structures/assembly_preview_demo.py) | An assembly plan: stages, a rigid unit, peg removal |
| [Cabriole table and STL placement](../hidden_structures/cabriole_table.py) | Four imported cabriole legs; a placeholder for interactive STL alignment |
| [Drawing fixture](../hidden_structures/my_cute_frame_drawing_test.py) | Rough stock, reference features, matching pieces, generated drawings |
| [Cat corner cot](../hidden_structures/cat_corner_cot.py) | Multiple frames; non-rectangular supporting context; stepped members and sloping roof |
| [N-legged stool](../hidden_structures/development/n_legged_stool.py) | Radial furniture; splayed round legs; Kiwari leg count, dimensions and angles |
| [Simultaneous assembly](../hidden_structures/development/simple_simultaneous_assembly.py) | Reciprocal polygon; Kiwari member count, cross-section and radius |
| [Six-piece Luban lock](../hidden_structures/actually_kumiki/luban_lock_1.py) | Diamond cross-sections and cyclic housings |
| [Three-piece Luban lock](../hidden_structures/actually_kumiki/luban_lock_2.py) | Custom cuts; rotation followed by translation during disassembly |
| [Gordian knot](../hidden_structures/actually_kumiki/gordian_knot.py) | Cell-based CSG cutouts and interlocking pieces |

The hidden collection also contains relief-algorithm patterns in
`hidden_structures/development/relief_example_patterns.py`.
