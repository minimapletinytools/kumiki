<!-- 🤖🤖🤖🤖🤖🤖 -->
# Plan: structural analysis with simple elements and declared joints

A fast structural model for any kumiki frame. Each timber is a stick whose section changes along its
length, and wall or roof sheathing is a sheet that resists racking. Each joint declares in code how it
carries load. The model gives the bent shape, the stress in each timber, the force in each joint, and an
estimate of the load at which something fails. It should be quick enough to re-solve on every click in
Kigumi.

Names in the code samples are sketches.

## Goal

- Click a timber in Kigumi to add a load: a point force, a load spread along it, or a person standing
  on it. The frame's own weight is always included.
- The frame bends, with the movement exaggerated so it shows. Timbers and joints are coloured by how
  close they are to failing, and each support shows its reaction.
- Name what fails first, how it fails (bending, splitting at a notch, a peg shearing) and at roughly
  what load.
- If the frame can move with nothing resisting it (a rectangle with pinned corners and no brace racks
  over), say so and show the way it moves.
- Results are estimates for a designer, not a check against a building code. The UI must say so.

## Scope

The model covers static loads on a finished frame. It leaves out:

- **Gaps and fit.** A direction with a gap has no resistance. There is no slack, preload or green-timber
  setting.
- **Contact finding.** Where a joint bears comes from the joint's declaration, not from searching the
  geometry for touching faces.
- **Assembly.** `assembly_freedom` and `Joint.assembly` say how a joint comes apart. The model doesn't
  read them.
- **Solid finite elements.** Timbers aren't meshed yet. See [Later: meshes](#later-meshes).
- **Boards bending in two directions**, such as a plywood floor or a wide tabletop.
- **The foundation.** It is rigid. The model gives the force on each anchor, but doesn't check the
  anchor's hold in concrete or stone, or the soil.
- **How a split grows.** The model finds the load at which a split starts, and stops there.
- **Friction, creep, moisture and large movements.**

## Elements

Each timber or board is modelled by one kind of element. There are two to start with, and more can be
added without changing the joints.

| Element | For | Resists |
|---|---|---|
| [Stick](#timbers-as-sticks) | timbers; boards that are long, narrow and span lengthwise | bending, shear, twist, push and pull |
| [Sheet](#sheets) | wall and roof sheathing | racking in its own plane |

Every kind of element does three jobs:

1. **Attach** to a joint part: given a point or an area on the timber's surface, give that place's
   movement in terms of the element's own unknowns.
2. **Supply its stiffness** in those unknowns, and its weight.
3. **Report** its stresses and failure checks once the movements are known.

**Joints don't know which element they are attached to.** They declare areas on a timber's surface,
never points on a centreline. A stick attaches an area with rigid arms to its centreline, and a sheet
attaches it to the panel.

**Which element is used:**

- A timber is a stick.
- A `Board` counts only as weight, shared between the timbers it is joined to, unless the frame says
  otherwise: `Frame(..., elements={shelf: Stick(), wall_panel: Sheet()})`.
- Boards counted only as weight are listed with the results. Leaving out sheathing makes a frame look
  less stiff than it is.

## Timbers as sticks

### Stations along the length

A timber is split at stations along its length. Between two stations the section is constant, and the
stick there is one beam element with six degrees of freedom at each end.

- **Where stations go:** each timber end, each place a cut starts or stops changing the section, each
  point where a joint or support attaches, and each load. Long plain lengths get extra stations so the
  bent shape draws smoothly.
- **Section properties** come from slicing the cut timber's CSG at each segment's midpoint with
  `plane_cross_section` (`kumiki/csg/cross_sections.py`). Slice between cuts, never on a cut's own
  face: there the function returns the material on both sides of the plane together. From the polygons:
  - area and centroid (`area` and `cross_section_centroid` exist);
  - second moments of area about the centroid, with the product of inertia (to write);
  - the section's corners, where bending stress is checked (to write);
  - a torsion constant, approximate for irregular sections (to write).
- **Shapes it can't slice** return None. Use the uncut section there and flag the timber in the results.
- **A moved centroid.** Where a cut takes wood from one side, the segment sits on the moved centroid,
  joined to its neighbours by rigid links. A timber notched on one side then bends under a straight push.
- **A skewed section.** With a corner cut away, a timber pushed straight down also moves sideways. The
  product of inertia captures this. Stress is checked at each corner of the section, since the worst one
  may not be on the top or bottom face.
- **Twist from an off-centre section** is approximate: loads are taken through the centroid, not the
  shear centre. Flag strongly one-sided sections that carry shear.
- **Short, stubby segments.** A stick is least accurate where a reduced length is no longer than the
  timber is deep. Flag these as rough.
- **Two separate pieces.** Where a cut leaves two long pieces side by side, such as a fork or a long
  slot, each piece is its own stick, joined where the timber is whole again.

Segments are Timoshenko beams, which include shear deformation. Timber-frame members are often short
and deep enough for it to matter.

### Stiffness

A stick needs two stiffnesses: along the grain, `E`, and in shear, `G`. Stiffness across the grain
matters where timbers press on each other, so it belongs to the [joints](#stiffness-1).

Wood right beside a notch carries little stress. Extend each reduced section slightly past both ends of
the notch, by a length set in phase 2 from published deflection tests.

### Failure checks

A stick knows the stress along the grain and in shear. It doesn't know the stress pulling the wood
apart across the grain, which is what splits a timber at a notch. That needs its own check, using the
stick's forces at the notch. Each check gives a utilisation: demand over strength, failing at 1.

| Check | Where | Uses |
|---|---|---|
| Bending with axial force | every corner of every station | rupture and crushing strength, second moments of area |
| Shear | every station | shear strength, section shape |
| Splitting at a notch | each notch the load pulls open | shear force, remaining depth, distance to the support |
| Splitting under a hanging load | each joint pulling a timber across its grain | the pull, and its height in the timber |
| Tearing out behind a peg | each pegged connection | distance from peg to end, thickness, shear strength |

**Splitting at a notch.** Start with Eurocode 5's rule for a notch at a support, for solid timber:

```
1.5 V / (b h_ef)  <=  k_v f_v

k_v = min(1,  5 (1 + 1.1 i^1.5 / sqrt(h))
              / ( sqrt(h) ( sqrt(a (1 - a)) + 0.8 (x / h) sqrt(1/a - a^2) ) ) )
```

`V` is the shear force, `b` the width, `h` the full depth and `h_ef` the depth left, in mm; `a` is
`h_ef / h`; `x` is the distance from the support's force to the notch corner; `i` is the slope of a
tapered notch (0 for a square one). It needs only the shear strength `f_v`. `k_v` falls as `h` grows,
so a deep timber splits at a lower stress than a shallow one.

- It applies on the side the load pulls open. A notch being pressed closed gets the ordinary shear
  check on the depth left.
- The rule is for end notches. For a notch away from a support, a fracture-mechanics rule using both
  the shear and the bending moment at the corner is needed. Choosing it is an open question.
- The rules are fitted to plain rectangular notches. Other shapes use the nearest rectangle and are
  flagged as rougher estimates.

**Splitting under a hanging load.** A joist tenoned low in a beam pulls the wood below it away from the
wood above. Eurocode 5's rule for connections loaded across the grain is the starting point. It was
fitted to softwood with metal fasteners, so check it against mortised beams.

**Finding notches.** A notch is a step in the section between neighbouring segments. The slices give
its depth and side, and the sign of the forces there says whether it opens.

### Material

`WoodInfo` (`kumiki/materials.py`) already has density, elastic modulus, modulus of rupture and crushing
strength along the grain. All four are known for 67 of the 71 built-in woods. To add:

| Property | Default when unknown | Used for |
|---|---|---|
| Shear modulus | about `E / 16` | shear deformation, twist |
| Stiffness across the grain | a fraction of `E` | bearing in joints |
| Shear strength along the grain | a fraction of rupture strength | shear, notches, tearing out |
| Tension strength across the grain | a fraction of rupture strength | splitting |
| Crushing strength across the grain | a fraction of crushing strength | bearing in joints |

- A timber with no material, or one with no data, uses a generic softwood and is flagged.
- Published strengths are usually averages from small, clear, dry samples. Real timbers have knots and
  are weaker, so scale them down by one named factor that the results show.
- The grain runs along the timber's length.
- **Plywood** is strong both ways, so it needs its own entries: shear stiffness and strength in the plane
  of the sheet.

## Sheets

Sheathing stops a frame racking. Most of its give is in the nails around its edges, not in the panel.

- **The panel** has four unknowns: two movements in its plane, a turn in its plane, and one shear that
  leans it into a parallelogram.
- **The nailing** is declared by the joint, as a `Fastened` with a size, a line and a spacing. Each nail
  is a spring across its own shank, between the panel and the timber.
- **Out of its plane** a sheet adds no stiffness, and follows the timbers it is nailed to. Its weight and
  any load on it go to those timbers.
- **Openings.** Declare the pieces around a door or window as separate sheets.
- **Checks:** the most loaded nail, and the panel's shear stress. Buckling of a thin panel isn't checked.

## Joints

### Declared on the joint

`Joint` gets an optional `structure`, beside `assembly` and using the same member keys: those of its
cuttings and accessories. The function that cuts the joint fills it in. For a pegged mortise and tenon:

```python
Joint(
    cuttings=..., jointAccessories=...,
    structure=JointStructure((
        Bearing(tenon_key, F.SHOULDER, against=mortise_key),
        Bearing(tenon_key, F.TENON_LEFT, against=mortise_key),
        Bearing(tenon_key, F.TENON_RIGHT, against=mortise_key),
        Bearing(tenon_key, F.TENON_FRONT, against=mortise_key),
        Bearing(tenon_key, F.TENON_BACK, against=mortise_key),
        Pegged("peg_0", through=(tenon_key, mortise_key)),
    )),
)
```

The feature says **where**: its position, direction and area. The declaration says **what it does** and
which member it acts on. It isn't kept in `FeatureProperties`, because resistance belongs to a pair of
members and a peg is a separate accessory.

| Part | Carries |
|---|---|
| `Bearing(member, feature, against)` | a push into the face; nothing when pulled away |
| `Pegged(accessory, through)` | force across the peg, both ways; nothing along it |
| `Fastened(accessory, through)` | force across a bolt, bracket or nail, and pull along it; `along` and `spacing` repeat it in a line |
| `Spring(at, axes, stiffness, strength)` | whatever it is given, for joints the others don't describe |
| `Pinned(at)` | all three movements, no rotation |
| `Rigid(at)` | everything |

- **Undeclared directions have no resistance.** An unpegged tenon carries a push and slides out under a
  pull.
- **A joint held by friction or a tight fit** needs a `Spring` from its author, or it comes out loose.
- **Part of a face.** A `Bearing` uses the part of the feature on the finished surface
  (`face_cross_section`). The author can give a smaller area when only some of it bears.
- **A timber's own end or face** can be given in place of a feature, for a face the joint doesn't cut.
- **No `structure`:** the joint is treated as pinned and flagged.
- **Three or more members:** each part names its own pair, so one declaration covers the whole joint.

### Stiffness

By default a part's stiffness is estimated, and the joint can override it.

- **Bearing:** area times the wood's stiffness in the pressing direction, over an effective depth. The
  two members act in series, so the one pressed across its grain usually decides.
- **Peg:** from its diameter, its wood, and the wood around it.
- **Fastener:** from its diameter and metal, the wood around it, and the area of its washer or plate.

### Strength

- **Bearing:** area times crushing strength in the pressing direction.
- **Peg:** the lowest of the peg breaking, the wood crushing around it, and the wood tearing out behind it.
- **Fastener:** the lowest of the metal yielding, the wood crushing around it, and the washer crushing
  into the wood.
- **Nail:** the lowest of the nail bending, and the wood or panel crushing around it.
- **Tenon:** a tenon is part of its timber's stick, so the timber's checks cover it.

A joint's utilisation is that of its worst part.

### Two levels of detail

Both levels come from the same declaration.

- **Detailed.** Each `Bearing` becomes a few push-only point springs spread over the face, attached to the
  element on each side. A shoulder can then bear on one edge, and a joint pressed together resists
  bending better than one pulled apart.
- **Simple.** The parts are combined into one spring at the joint's centre, with a stiffness each way for
  each of its three movements and three rotations. It doesn't capture how a push changes the bending
  resistance.

A joint that declares only a `Spring`, `Pinned` or `Rigid` is the same in both. The detailed level adds
no unknowns, since the springs attach to the same nodes. It costs more passes of the solver. If it is fast
enough it is the default, with the simple level used while a load is being dragged.

## Foundation

`GROUND` is a member that never moves. Any joint can name it in its `structure`, and a timber is anchored
by whatever connects it to `GROUND`.

### Anchor joints

An anchor joint has one timber, the hardware as an accessory, and the hole or notch the hardware needs:

```python
def cut_foundation_anchor_bolt_joint(timber, location, bolt) -> Joint:
    return Joint(
        cuttings={timber_key: bolt_hole},
        jointAccessories={"bolt": anchor_bolt},
        structure=JointStructure((
            Fastened("bolt", through=(timber_key, GROUND)),
        )),
    )
```

- **Where:** `location` is a timber's end, or a face with a distance along the timber and across it. It
  places the hole, the hardware, and the point where the force enters the timber.
- **How:** each kind of anchor is its own function, since each carries load differently.

| Anchor | Down | Uplift | Sideways | Tipping |
|---|---|---|---|---|
| Resting on a stone | yes | no | no; a `Spring` can stand in for friction | a little, from the width of the base |
| Stone with a pin or stub tenon | yes | no | yes | a little, from the width of the base |
| Bolt through a sill | from the sill's own bearing | yes | yes | a little |
| Post base bracket | yes | yes | yes | little |
| Post set in the ground | yes | some | yes | yes |

**Bearing is separate from bolts.** A sill rests along its whole length and is bolted every few feet. It
gets one `Bearing(sill, TimberFace.BOTTOM, against=GROUND)`, and each bolt adds uplift and sideways
resistance at its own place. A sill on piers gets a bearing at each pier, with the pier's area.

### Supports without hardware

For a frame with no foundation detail, or to try something in Kigumi, supports are listed on the frame:

```python
Frame(..., supports=(
    Support(post, TimberEnd.BOTTOM, Hold.PINNED),
    Support(sill, TimberFace.BOTTOM, Hold.RESTS),
    Support(joint.feature("shoulder"), Hold.FIXED),
))
```

A support names a timber's end, a timber's face, or any named feature. The solver turns it into a
connection to `GROUND`, the same as an anchor joint's.

| Hold | Meaning |
|---|---|
| `FIXED` | no movement or rotation |
| `PINNED` | no movement, free to rotate |
| `RESTS` | pushes back, but can lift off; sideways movement is held |

- **Not timber tags.** A tag covers the whole timber and can't pick out an end or a face.
- **Default.** With no anchor or support anywhere in the frame, the timber ends and faces lying on the
  ground inside `Frame.footprints` get `RESTS`. With no footprint, use the frame's lowest ends and faces.
  Show which were picked. One anchor or support turns the default off for the whole frame.
- **In Kigumi,** click an end or face to hold it for this session, and copy the line of code to keep it.

### Changes to the library

- **`Joint` with no cuts.** A post resting on a stone cuts nothing, but `Joint` requires a cut that
  removes something. Allow none when the joint has a `structure`.
- **`Joint.is_decorative`** is true for any joint with one timber. It must be false when the joint has a
  `structure`.
- **`make_compound_joint`** merges cuttings and accessories, renaming keys that clash. It must merge the
  `structure` too, with the new keys.
- **Metal.** The built-in steel and brass have only a density. Add stiffness and yield strength.
- **Hardware shapes** can start as `CSGAccessory`.

## Loads

- Self weight, from each segment's volume and density.
- Point loads and loads spread along a timber, placed by clicking or in code.
- Named cases (dead load, snow, people, wind from one side) and combinations. Faces that only push make
  the model nonlinear, so solve each combination by itself. Results of separate cases can't be added.

## The solve

1. **Reduce each timber** to the nodes where joints, supports and loads attach. A frame of 200 timbers
   with 10 stations each has about 12,000 unknowns; reducing first leaves far fewer, and the inner
   stations are recovered afterwards. Self weight and spread loads are reduced the same way.
2. **Check for free movement.** Treat every face as holding both ways and look for movements nothing
   resists. If there are any, report "this frame racks", show the movement and stop.
3. **Solve and update.** Solve, turn off the faces being pulled apart, turn on those pressed together,
   and repeat until nothing changes. Cap the passes and report a frame that doesn't settle.
4. **A frame that loses its hold** during step 3, such as an unpegged tenon being pulled out, is
   reported with the joint that let go. Turning off several faces in one pass can make a sound joint look
   loose, so a face that is off keeps a tiny stiffness, and a joint is reported only if the settled
   answer still leans on it.
5. **Failure load.** Self weight stays constant while the applied load is scaled up until the first
   check reaches 1. The set of pressed faces can change on the way, so this takes several solves.
   Report the load, the place and the check.

Use `scipy.sparse` where it is installed. It is an optional dependency today, in the `render` extra.
After the reduction, dense numpy may be enough for most frames; measure before adding a dependency.

## Results

| For | Values | Shown as |
|---|---|---|
| Frame | what fails first, how, and at what load; or how it racks | a line of text, and the place highlighted |
| Each node | movement and rotation | the bent frame, exaggerated |
| Each timber, along its length | axial force, shears, moments, torque | a diagram on request |
| Each station | utilisation, and which check governs | colour along the timber |
| Each sheet | shear stress, and force in the most loaded nail | colour over the sheet |
| Each notch | splitting utilisation | a mark at the corner |
| Each joint | force in each declared part, its utilisation | colour, with the parts on request |
| Each support | reaction, or lifted off | an arrow |

Flags for missing material data, undeclared joints, unsliceable timbers, boards counted only as weight,
and rough sections or notch shapes are listed with the results.

## Where it lives

- **`kumiki/structure.py`**: `JointStructure` and its parts, `GROUND`, `Support`, `Hold`, `Stick`,
  `Sheet`, and the loads. Joints and frames use these, so it doesn't depend on the solver.
- **`kumiki/analysis/`**: `sections.py` (stations and section properties), `elements.py` (what every
  element provides), `sticks.py` (beam segments and the reduction), `sheets.py`, `joints.py` (declared
  parts to springs), `checks.py` (failure checks), `solve.py`, and `results.py`.

```python
model = analysis.build(frame)                      # sections and joints, held by the model
result = model.solve([SelfWeight(), PointLoad(beam, at=0.5, force=(0, 0, -1000))])
result.timber(beam).utilisation                    # along its length, with the governing check
result.joint(joint).parts
result.mechanism                                   # None, or how the frame moves freely
model.failure_load([PointLoad(...)])               # load factor, place and check
```

The model holds what it has worked out, with no module-level cache. In Kigumi, the runner builds it once
per frame change and solves on each edit to the loads or supports.

## Phases

1. **Plain sticks and supports.** The element interface, uncut sections, and joints pinned or rigid.
   Tests: a cantilever's tip moves `PL³/3EI`; a simply supported beam and a portal frame match textbook
   results; a pinned rectangle racks and a brace stops it.
2. **Cut sections and timber failure checks.** Needs no joints. Tests: a beam notched at midspan
   deflects as a hand calculation says; a post notched on one side bends under a straight push by the
   hand-calculated amount; a beam with a corner removed moves sideways as its product of inertia
   predicts; an end-notched beam's failure load is compared with published tests.
3. **Declared joints.** `JointStructure` on a pegged mortise and tenon, a lap and a dovetail, at both
   levels of detail. Tests: an unpegged tenon carries a push and no pull; a pegged one carries a pull up
   to its peg's strength; a pegged frame's racking stiffness is compared with a published test.
4. **Foundation anchors.** A bolt through a sill, and a post on a stone with a pin. Tests: a side load
   that would tip the frame lifts a post off its stone and puts the sill's bolts in tension; the
   reactions add up to the loads.
5. **Sheets.** The panel, nailing in a line, and plywood data. Tests: a pinned rectangle that racks
   stands up when sheathed; its stiffness is compared with a published shear wall test.
6. **Kigumi analysis mode.** Click to load and support, colours, the bent shape, the racking view.
7. **The rest of the joint library**, one family at a time. Undeclared joints stay pinned and flagged.

## Later: meshes

A solid mesh can be added as another element, in the same solve as sticks and sheets. It attaches a joint
part to the points on its surface inside the declared area.

- **Start with one joint.** Solve the frame with sticks, then mesh one joint's timbers and apply the
  forces the sticks gave. The frame stays fast, and the mesh shows how stress flows around a mortise.
- **Needs:** a library to fill a cut timber with solid elements, and stiffness along all three grain
  directions, which is nine numbers for each wood. It runs on request, not on every click.
- **Splitting still needs its own rule.** At a sharp notch corner the stress keeps rising as the mesh gets
  finer, so it can't be compared with the wood's strength.
- **Joints still carry load only where they declare it.**

A plate element, for floors and tabletops bending in two directions, would be added the same way.

## Open questions

- **Notches away from a support:** which rule to use for splitting.
- **Default fractions** for strengths and stiffness across the grain, and the factor for real timbers.
- **Effective depth for bearing stiffness.** Racking tests of pegged frames should settle it.
- **Counting softness twice.** The stick already loses the wood a mortise removes, and the bearing springs
  add local softness there too. Phase 3's comparison should show whether this matters.
- **Which published tests** to compare with in phases 2, 3 and 5.
- **Stiffness of a nail** through sheathing: which published rule to use.
- **Python or JavaScript for the solve** in Kigumi, decided by measuring in phase 6.
