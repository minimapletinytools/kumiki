<!-- 🤖🤖🤖🤖🤖🤖 -->
# Joint fact sheets

The one place for what is known about each joint. One sheet per joint, named for its function
without `cut_`, `basic_`, `practice_` and the `_on_...` ending: `cut_plain_butt_joint` has
`plain-butt-joint.md`. Variants cut by one function, or by functions that differ only in those
parts, share a sheet. A joint that isn't in kumiki yet is named for its original name, and its
`Notes: kumiki` says so. [INDEX.md](INDEX.md) is the
table of every joint, written from the sheets by `python -m tools.joint_sheets`.

Other places take what they share from here: the website's joints page, the per-joint guide pages,
social media posts, and a docstring's line on where a joint is used. A place may say something of
its own instead. Not kept here, each having its own home:

- a function's signature and arguments: its docstring (`methods` says which functions);
- a joint's display name and one-line description on the website: `website/src/i18n/`;
- its arrangement, family and kind: its `Entry` in `tools/render_joint_catalog.py`;
- how a picture is drawn: the drawing functions' docstrings in `tools/render_joint_docs.py` and
  `tools/joint_doc_patterns.py`, and the `Entry`. Rules for every joint are in the joint-doc-gen
  skill, `.claude/skills/joint-doc-gen/SKILL.md`.

Read a joint's sheet before drawing, rendering, animating or writing about it, and update it when a
review changes what is true of the joint. Nothing here is published as it stands: this folder is
not in the docs site or the package.

## Title

The sheet's `#` heading is the joint's original name: its name in the language it comes from,
romanized (`Kanawa tsugi`, not `Mortised rabbeted oblique scarf`). Every other name goes in `names`.

## Front matter

```yaml
---
methods:                     # the kumiki functions that cut this joint
  - cut_rebated_oblique_and_dadoed_scarf_joint_on_parallel_and_face_aligned_timbers
  - cut_kanawa_tsugi_on_parallel_and_face_aligned_timbers
pages: [kanawa-tsugi]        # its pages on the website's joints page
names:                       # other names, by language code, most used first
  ja: [{romanized: Kanawa tsugi, native: 金輪継ぎ}]
  en: [Kanawa-tsugi scarf, mortised rabbeted oblique scarf]
tags: [japanese]
common_usages: [beam splice, post foot repair]
resists:
  tension: strong            # none, some or strong; empty when not rated yet
  compression: strong
  twist: strong
  shear: both                # none, one or both: how many axes of the cross-section it holds on
  bending: both
visual_traits: [minimal exposed end grain]
related: [blind-dadoed-and-rebated-scarf-joint]   # sheets of variants and related joints
---
```

- **methods**: the joint's functions in `kumiki/joints`, by name: the main one, which names the
  sheet, first, then its
  aliases, then its `basic` function and that one's aliases. Empty when the joint isn't in kumiki.
  What a function takes is in its docstring, not here.
- **pages**: the ids of the joint's pages on the website (`id` in `tools/render_joint_catalog.py`),
  one for each variant shown there. Empty when it has no page.
- **names**: any language, any number of names. A name in Latin script is plain text; a name in
  another script is `{romanized, native}`, `native` left out when it isn't known. The joints page
  shows the first `ja` name of a joint tagged `japanese`.
- **tags**: from `TAGS` in `tools/joint_sheets.py`: japanese, western, chinese, furniture, timber
  framing. Add a tag there to use it. The arrangement (butt, splice, corner, cross) is not a tag:
  it is in the joint's `Entry` and shown in the table.
- **common_usages**: short phrases, free text.
- **resists**: how well the joint itself, without fasteners, holds against each load. Shear and
  bending say only how many axes of the cross-section it holds on, not which. The detail, such as
  which axis or what it depends on, goes under `Notes: structural characteristics`.
- **visual_traits**: from `VISUAL_TRAITS` in `tools/joint_sheets.py`.
- **related**: sheet names, without `.md`. Joints of one family are already grouped in the table; list the ones
  worth pointing a reader to.

`python -m tools.check_joint_docs` lists a page no sheet covers, a sheet not named for its first
method, a field or value that isn't allowed, and a table that is out of date. It notes a sheet
whose joint has no page.

## Headings

A sheet is in two parts: what is true of the joint, then, at the bottom, what is only for drawing
it on the website.

### About the joint

- **Use**: where the joint is used, in prose.

Then any of these, when there is something to say:

- **Story: \<style\>**: the joint told one way, as the source for social media posts. One heading
  per style; the table lists the styles a joint has.
  - `Story: history`: where it comes from and who used it.
  - `Story: how it works`: what each cut does and why it holds.
  - `Story: hook`: the one surprising thing, in a line or two.
- **Notes: \<topic\>**: anything else worth keeping.
  - `Notes: structural characteristics`: what it resists and how well, in more detail than
    `resists`, and how it must be turned to do so.
  - `Notes: cutting`: how it is laid out and cut by hand.
  - `Notes: sources`: books, pages and people the sheet's facts come from.
  - `Notes: kumiki`: how the library models it and what it leaves out, or that it isn't in kumiki yet.
- **🤖🌐 From the web**: descriptions of the joint an agent wrote from searching the web, each with
  the address it came from. Nothing here has been checked by a person: confirm it before moving it
  to another heading or field, and don't publish from it.

### Joint diagrams

The last headings of a sheet, one `## Joint diagrams: <page id>` for each of its `pages`, hold what
is only for that page's diagram and renders on the website. A `---` line above the first of them
marks where they start. Under each, in this order:

- **Example**: the timbers and argument values to show it with, and why when they are not the
  canonical timbers with the basic pattern's values.
- **View**: the angle the joint looks best from and what must be in sight.
- **Assembly**: how it goes together, in order, for a taken-apart view or an animation.
- **Status**: what has been reviewed, and when. `Measurements: 🦇` means the diagram's measurements are
  locked in: good enough to pass without more work. Leave them as they are unless asked to change them.

Add a heading here when a new kind of output needs one.

## Not drawn

Joints with patterns but no diagram or page yet: Multiple cross lap, Free housing.
