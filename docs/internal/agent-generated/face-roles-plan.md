<!-- 🤖🤖🤖🤖🤖🤖 -->
# Plan: one role per face

A proposal, not yet agreed. It covers how joint faces are tagged today, why the tags overlap, and a way
to replace them with one classification. The feature system itself is described in `../featuresystem.md`.

## What a face carries today

A face on a cut timber can be described in six places:

| Tag | Where | Values | Who reads it |
| :--- | :--- | :--- | :--- |
| Node label | `CutCSGLabel` on the owning CSG node | free text, about 250 uses (`shoulder`, `scarf_waste`, `mortise_hole`) | feature paths, picking |
| Feature name | `FeatureOverride` | free text (`tenon_left`, `mortise_bottom`), else `side.1`, `cap.0` | feature paths, print clearance by name |
| `group` | `FeatureProperties` | `SHOULDER_PLANE`, `PERFECT`, `ROUGH`, `TENON`, `CROSSING`, `END_CUT`, `NONE` | which faces derive edges, pick order |
| `purpose` | `FeatureProperties` | `SHOULDER`, `ROUGH_RELIEF`, `ROUGH_FACE`, `NOT_SPECIFIED` | which features drawings solve for |
| `datum` | `FeatureProperties` | `PREFERRED`, `NEUTRAL`, `AVOID` | auto dimensioning |
| `print_clearance` | `FeatureProperties` | bool | print export |

## The problems

- **One idea, several fields.** A shoulder is a node label, a group, a purpose and a preferred datum. A
  tenon is a label, a set of names, a group and an avoided datum. Rough stock is a group, a purpose and a
  name prefix. Each consumer got its own field, and a joint has to set them all to agree.
- **They don't agree.** `purpose=SHOULDER` is set in one place, `group=SHOULDER_PLANE` in about a dozen.
- **`group` is not a classification.** It says which faces may form a derived edge. Mortise walls are
  `NONE`, the same as any unnamed face.
- **Coverage is thin.** 12 joint files set feature names or groups. Most splices set none: every scarf
  face is `side.N` or `cap.N` under one labelled union, and those names repeat between the union's
  prisms.
- **Print clearance is the exception.** About 30 joint files set it, mostly through
  `with_print_clearance_on_contacts`, which finds the bearing faces from geometry. It is the only tag
  that covers nearly every joint.

## Proposal

Give each face one `role` that says what it is, and work the behaviours out from it.

```python
class FaceRole(Enum):
    STOCK = ...        # the perfect timber within's own face
    ROUGH_STOCK = ...  # a rough face that is not on the perfect timber within
    SHOULDER = ...
    TENON = ...
    MORTISE = ...
    LAP = ...          # cross laps, corner laps, splice laps
    SCARF = ...
    HOUSING = ...
    END_CUT = ...
    RELIEF = ...
    PEG_HOLE = ...
    OTHER = ...        # a joint face nobody has classified
```

- **Derived from the role, with overrides:** the edge-pairing group, the datum preference and whether
  drawings solve for the feature. A joint sets one of these only where it differs from its role's
  default.
- **Set on a node, inherited by its faces:** a labelled node can give a role to every face under it, so
  a splice is classified with one line (`role=SCARF` on `scarf_waste`), not one override per face.
- **Kept as separate fields:** `print_clearance`, `nature` and `xray_from_faces`. They don't follow from
  what a face is.
- **Removed:** `purpose`. Its three real values are roles.
- **Unchanged:** node labels and feature names. They stay as free-text addresses for feature paths; they
  stop carrying meaning anything depends on.

## Steps

1. **Add `role` beside the existing fields.** Default it from what is there: `SHOULDER_PLANE` → shoulder,
   `TENON` → tenon, `END_CUT` → end cut, `CROSSING` → lap, `ROUGH_RELIEF` → relief, `PERFECT` → stock,
   `ROUGH` → rough stock, anything else under a cutting → other. Nothing reads it yet except rendering.
2. **Classify the joints.** Set roles on the labelled nodes of each joint, starting with the shared
   helpers in `shavings/` (they cover the butt and tenon families), then mortises, then the splices. A
   test lists every joint face still `OTHER`, so coverage is a number that goes down.
3. **Move the readers over.** `purpose` first (two readers), then `datum`, each a lookup on the role.
4. **Move `group` over last.** The pairing table decides which derived edges exist, so drawings, picking
   and the solver must come out the same before and after. Compare the derived features of every basic
   pattern across the change.
5. **Delete `purpose`,** and `group` and `datum` wherever no joint overrides them.

Steps 1 and 2 change no behaviour and can ship on their own.

## First reader: joint rendering modes

The viewer gets a joint rendering mode, starting with two values:

- `plain`: every face the timber's colour, as now.
- `shade_joint_faces`: every face that is not on the timber's stock in a second colour.

`shade_joint_faces` needs no roles. A mesh triangle is a joint face when its centroid is not on the
boundary of the uncut body (`feature_paths.timber_body_csg`). That is exact for round and rough timbers
too, and takes about a point test per triangle. Checked on the basic mortise and tenon and the blind
scarf: the shaded area equals the summed area of the shoulder, tenon, mortise and scarf faces.

Once step 1 lands, further modes colour by role: one colour per role, or bearing faces
(`print_clearance`) against the rest.

- **kumiki:** a function returning the joint-face mask for a cut timber's mesh, kept in `Analysis`.
- **runner:** the mask goes in each timber's mesh payload, left out on a kumiki without the function.
- **viewer:** a `jointRenderMode` display option and its control. The mesh's colour attribute, which
  today holds only the reference-face tint, is built from both the mode and that tint.
- **docs renders:** `tools/joint_style.py` uses the same mask in place of its bounding-box guess, which
  miscolours a cut face that lies on the box.
