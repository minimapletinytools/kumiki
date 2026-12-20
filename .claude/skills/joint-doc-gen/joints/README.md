<!-- 🤖🤖🤖🤖🤖🤖 -->
# Joint fact sheets

One sheet per joint on the website's joints page, named by the joint's `id` in
`tools/render_joint_catalog.py`: `<id>.md`. Read a joint's sheet before drawing, rendering or
animating it, and update it when a review changes what is true of the joint.

A sheet says what is true of the joint whatever draws it. How a picture is drawn today is in the
scripts: each drawing function's docstring in `tools/render_joint_docs.py` and
`tools/joint_doc_patterns.py` says what its views show and measure, and each `Entry` in
`tools/render_joint_catalog.py` sets the page renders' camera and how the joint comes apart.
Rules for every joint are in [SKILL.md](../SKILL.md).

## Headings

Each sheet has these headings, in this order. Add a heading when a new kind of output needs one.

- **Use**: where the joint is used and what it resists, then `Also called:` with the other names
  people search for. Its name and one-line description in each language are in
  `website/src/i18n/`, and its arguments are in its docstring; don't repeat them.
- **Example**: the timbers and argument values to show it with, and why when they are not the
  canonical timbers with the basic pattern's values.
- **View**: the angle the joint looks best from and what must be in sight.
- **Assembly**: how it goes together, in order, for a taken-apart view or an animation.
- **Status**: what has been reviewed, and when. `Measurements: 🦇` means the diagram's measurements are
  locked in: good enough to pass without more work. Leave them as they are unless asked to change them.

`python -m tools.check_joint_docs` lists a joint with no sheet and a sheet with no joint.

## Not drawn

Joints with patterns but no diagram or page yet: Multiple cross lap, Roundover, Free housing,
Carved end profile, Straight angled end cut.
