<!-- 🤖🤖🤖🤖🤖🤖 -->
# Plan: structural analysis with stick timbers and spring joints

A proposal, not yet agreed. It describes a fast structural model for any kumiki frame. Each timber is
a stick whose properties change along its length, and each joint is a spring with its own properties
in each direction. It is meant to be quick enough to re-solve on every click in Kigumi.

Solid finite-element analysis (meshing each timber and solving contact between faces) is not part of
this plan. A prototype of that took minutes for a single joint, so it can't drive an interactive view
of a whole frame. It could later supply better joint numbers (see [Where joint numbers come
from](#where-joint-numbers-come-from)), but nothing here depends on it.

## Goal

- Click a timber in Kigumi to add a load: a point force, a load spread along it, or a person standing
  on it. The frame's own weight is always included.
- The frame bends, with the movement exaggerated so it shows. Timbers are coloured by stress, joints by
  how close they are to their capacity, and each support shows its reaction.
- If the frame can move with nothing resisting it (a rectangle with pinned corners and no brace racks
  over), say so and show the way it moves. That alone is useful to a designer.
- Results are qualitative, like the videos. This is not a check against building codes (NDS, Eurocode
  5) and the UI must say so.

## The model

A 3D frame model. Nodes have six degrees of freedom: three translations and three rotations. Two kinds
of element join them:

- **Stick segments** carry a timber between two nodes on its centreline.
- **Joint springs** connect a node on one timber to a node on another.

A frame of a few hundred timbers gives a few thousand unknowns. One linear solve of that size takes
milliseconds with a sparse solver.

## Timbers as sticks

### Stations along the length

A timber is split at stations along its length. Between two stations the section is treated as
constant, and the stick there is one beam element.

- **Where stations go:** at each timber end, at every place a cut starts or stops changing the section
  (a mortise, a housing, a lap, a notch, a tenon's shoulder), at each joint's connection point, and at
  each applied load. Long plain lengths get extra stations every so often, so the bent shape draws
  smoothly.
- **Section properties at a station** come from the cut timber's CSG, sliced across the length with
  `plane_cross_section` in `kumiki/csg/cross_sections.py`. From the polygon regions it returns:
  - area `A` (`area` already exists);
  - the centroid (`cross_section_centroid` already exists), which moves off the centreline where a cut
    takes wood from one side only;
  - second moments of area `Iy` and `Iz` about the centroid, and the section moduli for bending stress;
  - a torsion constant `J`. For a rectangle this has a standard formula. For an irregular section an
    approximation is enough to start.
- A section cut right through, such as at a through mortise, has a hole in it. The polygon regions
  already describe holes, so the properties come out right.
- Each segment uses the properties at its midpoint. Where the centroid moves off the centreline, the
  segment is placed on the moved centroid, joined to its neighbours by short rigid links. That
  eccentricity is what makes a timber notched on one side bend under a straight push.

### Material

`WoodInfo` in `kumiki/materials.py` already holds what the model needs, for the woods that have data:

| Field | Units | Used for |
|---|---|---|
| `elastic_modulus` | GPa, along the grain | bending and axial stiffness, `E` |
| `density` | kg/m³ | self weight, segment volume × density × g |
| `modulus_of_rupture` | MPa | bending strength, for the stress colour |
| `crushing_strength` | MPa, along the grain | compression strength |

What the model needs and kumiki doesn't hold yet:

- **Shear modulus `G`.** Use the usual ratio for softwoods and hardwoods, about `E / 16`, unless a wood
  sets its own.
- **Strength across the grain and in shear.** This is where joints usually fail: wood crushing under
  a peg, a tenon's cheek splitting. Add these fields to `WoodInfo`, with defaults as fractions of the
  along-grain values.
- **A fallback** for a timber whose material has no data: a generic softwood, flagged in the results.

The grain runs along the timber's length, which is how kumiki already treats every timber.

### Beam theory

Timber frames use short, deep members. Shear deformation is not negligible there, so the segments use
Timoshenko beams, which include shear deformation, rather than Euler–Bernoulli beams, which ignore it.
The cost is the same.

## Joints as springs

### Where a joint connects

A joint spring joins one node on each timber, both at the joint's connection point: the centroid of
the faces where the two timbers touch. Those faces can be found from the geometry, as
`with_print_clearance_on_contacts` (`kumiki/csg/print_clearance.py`) already does for every joint
that sets print clearance.

A joint between three or more timbers, such as a post where two beams meet, becomes one spring per
pair that touches.

### The joint's axes

Each spring works in the joint's own axes, not the world's. Take the first axis along the member that
enters the joint (the tenon's length, say), the second along the other member's length, and the third
across both. The spring has six components in those axes: pull and push, two sideways shears, twist
and two bends.

### Per axis

Each of the six components has a load–movement curve, piecewise linear:

```
force
  ^            ______________  capacity (strength)
  |           /
  |          /  stiffness
  |         /
  |--------+------------------> movement
     slack
```

| Value | What it is | Default source |
|---|---|---|
| Stiffness, `k+` and `k-` | force per unit of movement once the faces bear, each way | joint table, scaled by size |
| Slack, `g+` and `g-` | movement before the faces bear, each way | a fit setting (below) |
| Strength, `F+` and `F-` | force at which the joint stops resisting more | joint table, scaled by size |
| Preload | a force already in the joint before any load | wedged, draw-bored and tusked joints |

- **One way and the other differ.** A tenon bears when pushed and slides out when pulled. A dovetail
  locks one way and is free the other. A pegged tenon resists pulling only through its peg.
- **Free directions come from kumiki.** Each `Cutting` and accessory already declares its
  `assembly_freedom`: the ways a member leaves the joint. The direction a member slides out has no
  stiffness in that direction. This is information kumiki already has, and it is right for every joint
  that declares it.
- **Pegs, wedges and keys** are part of the joint's numbers, not separate sticks. A peg adds stiffness
  and strength in the direction it locks, limited by its shear and by the wood crushing around it.
- **One type for all of it.** These per-axis values are a `Restraint`, the same type an anchor uses
  ([Supports: anchor joints](#supports-anchor-joints)):

  ```python
  @dataclass(frozen=True)
  class AxisRestraint:
      stiffness: Tuple[Optional[float], Optional[float]]  # N/m or N·m/rad, (+, -); None rigid, 0 free
      strength: Tuple[Optional[float], Optional[float]]   # N or N·m, (+, -); None unlimited
      slack: Tuple[float, float] = (0, 0)                 # m or rad, (+, -)
      preload: float = 0                                  # N or N·m

  @dataclass(frozen=True)
  class Restraint:
      orientation: Orientation   # the axes, in world space
      along: Tuple[AxisRestraint, AxisRestraint, AxisRestraint]    # translations on x, y, z
      about: Tuple[AxisRestraint, AxisRestraint, AxisRestraint]    # rotations about x, y, z
  ```

  The analysis works a joint's `Restraint` out from the table or the geometry. A design can also set
  one on a joint to override that, for example to say a joint is pinned.
- **Fit setting:** tight, normal, loose, or green timber, applied to the whole frame with overrides per
  joint. It sets the slack: zero for tight, a cutting tolerance like 0.5 mm for normal, more for loose,
  and more again for green timber that will shrink. Wedged, draw-bored and tusked joints have no slack
  and get a preload instead. Slack is the main reason real frames rack, and a loose joint carries
  nothing until it closes, which shifts load onto the tighter joints.

Combined loads fail sooner than any one alone: a tenon pulled and bent at once gives way before it
would under either. For the colour, use a simple interaction rule: the sum of each component's load
over its strength, compared to 1.

### Where joint numbers come from

In order of effort:

1. **A table per joint type** (`joint_type` on the joint's ticket), with stiffness and strength per
   axis for a reference size. Scale to the actual size by the contact areas and the section of the
   member entering the joint. Start with hand-set values for the common joints (mortise and tenon,
   pegged tenon, dovetail, lap, splices), checked against published test results.
2. **An estimate from the geometry.** Find the contact faces. A face resists movement into it, with a
   stiffness of its area times the wood's stiffness for being pressed in, which differs along and
   across the grain. A peg's numbers come from its diameter and the wood around it. This covers any
   joint, including ones nobody has put in the table.
3. **Offline solid FEM**, run once per joint type, could later replace either with measured numbers.
   That is a separate project.

Each joint's numbers are worked out once and cached, keyed by the joint's geometry. Clicking to move a
load re-solves the frame, but it doesn't recompute the joints.

## The solve

- **Supports** are the frame's anchor joints
  ([Supports: anchor joints](#supports-anchor-joints)), each a `Restraint` to fixed ground. A frame
  with no anchors gets a warning, not a guess. In Kigumi the user can add a temporary anchor by
  clicking, to try a support before putting it in the design.
- **Loads:**
  - self weight, from each segment's volume and the wood's density;
  - point loads and loads spread along a timber, placed by clicking;
  - named load cases (dead load, snow on the rafters, people on the floor, wind from one side) and
    combinations of them.
- **Linear part:** assemble the global stiffness matrix, sparse, and solve. Use `scipy.sparse` when it
  is installed. It is an optional dependency today (the `render` extra), so either add it to the
  analysis extra or fall back to dense numpy for small frames.
- **Nonlinear part:** one-way springs and slack make the joints piecewise linear. Solve, find each
  spring's state from its movement (slack not closed, bearing, at capacity), update the stiffness and
  solve again. This settles in a few iterations for most frames. Cap the iterations, and report a frame
  that doesn't settle.
- **Movements stay small.** No large-displacement effects. A frame that would need them has already
  failed.
- **A frame that moves freely** makes the stiffness matrix singular. Find the null space, report it as
  "this frame racks", and show how it moves. Don't let the solver return nonsense.

## Supports: anchor joints

Nothing in kumiki says where or how a frame is held down today. `Footprint` is a 2D outline for laying
timbers out; it doesn't say which timbers touch the foundation or how they're fixed. Supports should be
part of the design, so they can be seen, drawn and put in the cut list, and the analysis can read
them.

### The mechanism

An anchor is an accessory. A joint that holds one is an anchor joint: a joint with one timber, whose
other side is the foundation.

```python
class AnchorKind(Enum):
    BEARING = "bearing"          # sits on a stone or pad (石場建て)
    DOWEL = "dowel"              # a dowel into the stone (太枘)
    ANCHOR_BOLT = "anchor_bolt"  # a bolt through a sill into concrete
    HOLD_DOWN = "hold_down"      # a bracket or strap, bolted or screwed to the timber
    FIXED_BASE = "fixed_base"    # a steel post base that holds the post upright
    EMBEDDED = "embedded"        # a post set in the ground

class FoundationKind(Enum):
    STONE = "stone"
    CONCRETE = "concrete"
    SOIL = "soil"

@dataclass(frozen=True)
class Anchor:
    kind: AnchorKind
    at: V3                                   # world point where load passes to the foundation
    into: Direction3D                        # from the timber into the foundation, usually down
    foundation: FoundationKind
    restraint: Optional[Restraint] = None    # None: the kind's defaults, from its sizes

class FoundationAnchor(Accessory):
    """Draw the anchor's hardware (bolt, washer and nut, dowel, bracket, stone) and hold its Anchor."""
    anchor: Anchor

def cut_foundation_anchor_joint(timber, location, kind, foundation=FoundationKind.CONCRETE,
                                **sizes) -> Joint:
    """Return a joint of `timber` alone: the cut for the anchor (none for BEARING) and a FoundationAnchor."""
```

`location` names where on the timber: a point, and the face that bears on the foundation (a post's
bottom end, a sill's underside). `sizes` are the kind's own: bolt diameter and washer size, dowel
diameter and length, bracket plate size.

The anchor lives on an accessory rather than a bare field on `Joint` because it is a physical thing.
The bolt or dowel needs geometry to draw, a line in the hardware list and a step in the assembly. A
sill held by three bolts is one joint with three `FoundationAnchor` accessories, each with its own `at`.

### How each kind restrains

Each kind gives a default `Restraint`, worked out from its sizes and the foundation. A design can pass
its own `restraint` to override it.

| Kind | Cut in the timber | Resists | Doesn't resist |
|---|---|---|---|
| `BEARING` | nothing | push into the foundation; sliding up to friction (from the foundation kind) | uplift; sliding past friction |
| `DOWEL` | a hole for the dowel | push, sliding | uplift |
| `ANCHOR_BOLT` | a bolt hole, a recess for the washer and nut | push, sliding, uplift (washer bearing on the wood) | much bending |
| `HOLD_DOWN` | bolt or screw holes | uplift, sliding | bending |
| `FIXED_BASE` | a slot for the plate, or nothing | everything, bending included | — |
| `EMBEDDED` | nothing | everything, softer, set by the soil | — |

In the solve, an anchor is a joint spring with its far end fixed. The same one-way and slack rules
apply: a post on a stone lifts off under uplift, and a bolt in an oversized hole slides before it bears.

### What changes in kumiki

- **`Joint.is_decorative()`** is `len(cuttings) == 1`, which would class every anchor joint as
  decoration. It becomes false when the joint holds a `FoundationAnchor`.
- **`Joint.__post_init__`** asserts that some cutting removes wood. A `BEARING` or `EMBEDDED` anchor
  removes nothing, so a joint holding a `FoundationAnchor` is exempt.
- **`Frame.anchors()`** lists every anchor in the frame, for the analysis and for drawings.
- **Assembly:** the foundation stays put. Each anchor's `assembly_freedom` says how the timber leaves
  it. A post on a stone lifts straight off. A bolted sill lifts off only after the nut, which is its
  own accessory step.
- **Drawings and the cut list** show the anchors and list their hardware.

## Results

| For | Values | Shown as |
|---|---|---|
| Each node | movement and rotation | the bent frame, exaggerated |
| Each stick, along its length | axial force, two shears, two bending moments, torque | a diagram on request |
| Each station | stress: axial over area plus bending over section modulus, both ways | colour along the timber, compared to the wood's strength |
| Each joint | force in its six components, state of each (slack, bearing, at capacity) | colour by the interaction rule |
| Each support | reaction | an arrow |

Colour by stress along each timber, not one colour per timber. A beam notched for a housing is weakest
at the notch, and that's what should show.

## Where it lives

- **`Restraint`, `Anchor` and `FoundationAnchor`** go in the library (`kumiki/timber.py` or a new
  module beside it), not in the analysis package, since designs set them. `cut_foundation_anchor_joint`
  goes with the other joint functions, under `kumiki/joints/`.
- **`kumiki/analysis/`**, a new package in Python:
  - `sections.py` builds stations and section properties from a timber's CSG;
  - `sticks.py` builds beam segments;
  - `joints.py` builds joint springs from a `Joint`, with the table and the geometric estimate;
  - `anchors.py` turns each `Anchor` into a spring to fixed ground;
  - `solve.py` assembles the system and runs the nonlinear solve;
  - `results.py` holds what the solve returns.
- **API sketch:**

  ```python
  model = analysis.build(frame, fit=Fit.NORMAL)          # sections and joints, cached
  result = model.solve([SelfWeight(), PointLoad(timber_path, at=0.5, force=(0, 0, -1000))])
  result.movement(timber_path, at=0.5)
  result.stress_along(timber_path)                       # [(position, stress, utilisation)]
  result.joint(joint_path).utilisation
  result.mechanism                                       # None, or how the frame moves freely
  ```

- **Kigumi** gets an analysis mode. The runner builds the model once per frame change, then calls
  `solve` on each load edit and sends the results to the viewer for colouring. If round trips to Python
  are too slow for dragging a load, port `solve.py` (a few hundred lines) to JavaScript and keep the
  model building in Python.

## Phases

0. **Anchor joints.** `Anchor`, `FoundationAnchor` and `cut_foundation_anchor_joint` with `BEARING`
   and `ANCHOR_BOLT` first, the `is_decorative` and no-cut changes, and the anchors drawn. Useful
   without any analysis, and the analysis needs them for its supports.
1. **Plain sticks, rigid or pinned joints.** Constant sections, every joint fully fixed or fully
   pinned, supported by the anchors. Tests against textbook results: a cantilever's tip deflection `PL³/3EI`, a simply supported
   beam with a central load, a portal frame. A pinned rectangle must come out as a mechanism, and a
   brace must make it rigid.
2. **Sections from the CSG.** Stations at cut changes and properties from `plane_cross_section`. Test:
   a beam notched halfway through at midspan deflects more, by the amount hand calculation gives, and
   the stress peaks at the notch.
3. **Joint springs from the table, free directions from `assembly_freedom`.** One-way springs and the
   iteration. Test: an unpegged tenon carries a push and no pull. A pegged one carries a pull up to the
   peg's strength.
4. **Slack and preload, with the fit setting.** Test: a loose frame racks further under the same side
   load, and the load moves to the tighter joints.
5. **Kigumi analysis mode.** Click to load, colours, the exaggerated bent shape, the mechanism view.
6. **Joint numbers from the geometry**, so joints not in the table still get sensible values.

Each phase is useful by itself. Phase 0 puts the foundation in the design, phase 1 already answers "does this frame rack", and phase 2 already
shows where a notch weakens a beam.

## Open questions

- **Joint numbers to start from.** Which published tests to trust for the first table, and how
  conservative to be. The load at which the wood first reaches its limit understates what real joints
  carry, because they crush and keep holding.
- **How much of the joint to include in the sticks.** The stick sections already lose the wood a
  mortise removes. Whether the joint spring should then exclude that same local softness, so it isn't
  counted twice, needs one or two worked examples to settle.
- **Friction.** Faces pressed together resist sliding. Leaving it out is conservative and keeps the
  solve simple. A joint that only holds by friction would then show as free.
- **Moisture and long-term creep.** Out of scope at first. The green-timber fit setting covers the
  biggest effect, shrinkage opening the joints.
- **Anchors on old designs.** Existing patterns have no anchors. Either add them pattern by pattern, or
  offer a helper that puts `BEARING` anchors under every timber end at the lowest level, as a starting
  point the designer then corrects.
- **Python or JavaScript for the solve** in Kigumi, decided by measuring phase 5.
