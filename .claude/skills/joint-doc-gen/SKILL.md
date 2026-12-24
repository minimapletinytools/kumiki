---
name: joint-doc-gen
description: generate joint docs for the website, update patterns, and update docstrings
metadata:
  internal: true
---
<!-- 🧑🧑🧑🧑🤖🤖 -->

Joint documentation is provided in 3 places

1. joint API docstrings (main source of truth)
2. joint patterns
3. the joints page on the website

Please first review `.github/instructions/authoring.instructions.md` which has guidance on authoring 1. and 2.

1. is largely hand writen and agent revised
2. is largely agent written and human reviewed
3. in its current state is almost entirely agent generated with a set of human annotations per joint to drive the generation.



# Generating joint pages for the website

The website contains 1 page with a grid of each joint and variant (`website/src/views/Joints.astro`). The grid shows a picture of the complete joint in an exploded view. Clicking into each joint shows the following:

- the complete joint unexploded
- the complete joint exploded
- a split diagram showing each member in the joint with labels on its features matching the joint function arguments
- a description of the joint
- the joint signature
- a link to the joint API doc for that joint
- a link to the source code in github

Today the page is only a grid of the joint diagrams; the clicked-into view, the renders and the tags below still need to be built.

In a later pass, we will also generate individual guide pages highlighting each joint and explaining a little bit about what it is, where it is used, and its variants. Those per-joint guide descriptions are intended for SEO rather than human reading, so optimize them for search discovery (common English and Japanese carpentry names, structural roles, and related woodworking terms) rather than prose polish.

Not every single joint function and variant needs to be documented. Better a few quality ones than many bad ones.

Under each joint's name the grid shows the Japanese name of a Japanese joint, as "romaji (kanji)" (the first `ja` name in its fact sheet), and the joint's tags otherwise.

Joints on this page are loosely tagged by the following so that they can be easily filtered by the user.

1. arrangement type (butt, cross, etc)
2. basic, main, variant: basic for basic_ joints, main for the main variant of a joint, variant for variants of a main joint. If in doubt, prefer main over variant.
3. joint name sans variant

## joint diagrams

The joint diagrams are a key resource to help the user understand how to author each joint to their needs. The process for making one is as follows:

- make a list of joints and pick one to work on
- read the joint's fact sheet, the file in `joints/` at the top of the repository that lists the joint's id under `pages` ([what a sheet holds](../../../joints/README.md)), and the docstring of the function that draws it
- review the joint API, its patterns, and how it's actually used in a frame.
- take a screenshot of the joint patterns and analyze it
- using the standard pattern constructors, render the joint and add measurements to it: take argument values from the joint's basic pattern (`patterns/basic_joints_patterns.py`) and timbers from `create_canonical_example_*_timbers` (`kumiki/example_shavings.py`), so every joint uses the same timber sizes
- generate screenshots of the joint with measurements using standard angles
- the diagram helpers live in `tools/`: `render_joint_docs.py` has the shared presets, panels and dimension drawing, and `joint_doc_patterns.py` draws the rest of the catalog (`CATALOG`). Extend them, and don't be afraid to rewrite them. Run with `python -m tools.render_joint_docs`; the SVGs go to `docs/assets/joint-drawings/`.
- while working on one joint, draw only it: `python -m tools.render_joint_docs --only <id>` for its diagram and `python -m tools.render_joint_catalog --only <id>` for its assembled and exploded renders and its record in `website/src/data/joints.json`. Without `--only` both redraw every joint, which changes files you didn't mean to touch.
- before committing, run `python -m tools.check_joint_docs`. It lists every joint that is half added: an entry without its record, renders, diagram, or its name and description in `en.json` and `ja.json`, and a record whose signature or links no longer match the code. `tests/test_joint_doc_check.py` runs the same check.

### standard joint diagram angles guidance

- **Presets.** Every view uses one of the presets defined at the top of `tools/render_joint_docs.py` (`FRONT_LEFT`, `BACK_RIGHT`, `PLAN`, `SIDE`, `TENON_END`) and `tools/joint_doc_patterns.py` (`FRONT_RIGHT`, `BELOW`, `END`). Add a preset there rather than a one-off direction.
- **One frame of reference per joint.** Pick the assembled view first: `FRONT_LEFT` by default, `PLAN` for joints in one plane (miters, corner laps), `SIDE` for long splices. Draw each member as it sits in the assembly, from the same side, turned only as far as needed to show its cut. Don't flip a member's view just because another preset shows more of it.
- **Members look like they fit.** Show a mating part turned the way it goes into its partner: a tenon facing its mortise, a mating lap rolled to meet the first lap. A reader should see the parts slide together.
- **Show the shape.** Use an orthographic preset when the profile is the point: `PLAN` for a dovetail socket, turned so the flare shows; `END` for tail layouts and scarf profiles. Use an isometric preset when depth matters. When a profile shows at its true size from only one direction (a dovetail on one face, a gooseneck along a diagonal), look straight at it from there and measure it in that view.
- **Measure visible edges.** Turn the view so each dimensioned edge is in sight, and put the dimension on the cut surface where that edge is: not on a hidden edge, not at the tip when the shoulder is meant, and not reached by long witness lines. If no turn shows the edge, add a view, e.g. the whole timber to reach its far end.
- **Add views; don't crowd them.** One view per idea: the assembled joint, then one per member with arguments to show. Simple joints (butt, butt splice, miter) get only the assembled view and no measurements. No empty panels on a sheet.
- **Check with a screenshot.** Render, look, and fix flips and hidden anchors before moving on.

### measurement rules

- Measure anything that has a 1-1 correspondence with a function argument.
- Some arguments won't; in that case put a formula in the label instead (e.g. `overlap × cut_ratio`).
- Better missing a parameter than an incorrectly labeled one.
- Labels are just the argument name; don't say what kind of measurement it is.
- Use X-ray rendering for hidden cuts (mortises, sockets), not for the rest.
- The witness lines reaching to measurement anchors must look distinct from the timber's lines.
- Centerlines run across the whole timber, not just past the feature they locate.
- When a measurement starts from a point in space with no corner there (an arc center), mark the point with a dot.
- Offset a dimension away from the cut, onto clear stock or off the timber, so it doesn't cross another dimension.
- A face or end label is an arrow and its name only: no outline of the end's cross-section.
- In an X-ray view the timber's cuts show through in the cut color, and what sits inside it (a wedge, the other timber) is drawn solid.
- A view square on to one face draws the stock in a deeper tone, so the timber stands off the paper.

### joints page renders guidance

For the assembled and taken-apart views, `tools/render_joint_catalog.py`:

- **Corners are seen square on to the elbow.** A corner of two timbers is looked at along the line that halves the angle between them, from the same height as every other joint, so both timbers run off the picture evenly. It is seen from outside the elbow by default (`corner="outside"`), and from inside it (`corner="inside"`) when the joinery shows there, as the key of the mitered and keyed lap does. The script works the direction out from the timbers; don't give a corner its own `toward`.
- **Which piece stays in the taken-apart view.** One piece stays where it is in both views and the others come off it:
  - corner: the piece on the left stays; the piece on the right pulls back or lifts off.
  - splice: the piece on the left stays; the piece on the right pulls back or lifts off.
  - butt: the receiving timber stays; the timber that ends at the joint pulls back or lifts off.
  - cross: the lower timber stays; the one across it lifts off.
  - board joints: the board that holds the groove, socket or frame stays; the other comes out of it.
  - a joint with a spline: the spline stays, and the timbers and pegs come off it.
  - wedges, keys and pegs come out the way they are driven in, clear of both timbers.

  The script does this for corners, splices and butts (`staying`); for the rest, check the picture.
- Every joint gets a taken-apart view. When disassembly moves nothing (butts, miters), pull the timber that ends at the joint a little way off along its length (`separate=True`), so it's clear there's no joinery inside.
- Nothing a joint adds (a wedge, a peg) may be hidden behind a timber. Turn the camera or flip a timber until it shows.
- In a taken-apart view, no two members that moved apart may cover each other's joinery on screen. The script checks this and widens the gap until they're clear; it prints any joint it can't clear. Check the taken-apart contact sheet after regenerating anyway.
- Splines stay where they're assembled; the timbers and pegs come off them (`accessories_stay=True`).
- Accessories (splines, wedges, pegs, keys) are one warm wood color on every face, with no cut color, in both the renders and the diagrams.

## joint pictures for search

People find Kumiki by searching for pictures of joints, so each joint's pictures are published for search engines as well as readers. The site build does this from the same SVGs; there is nothing to render by hand.

- **JPEGs at fixed addresses.** Each render and diagram is also built as `/joints/img/<id>-assembled.jpg`, `<id>-exploded.jpg` and `<id>-diagram.jpg` (`website/src/joint-images.ts`, `website/src/pages/joints/img/[name].jpg.ts`). The joint's page shows these, not the SVGs. Keep the addresses stable: a joint's `id` in `website/src/data/joints.json` is part of them, so don't rename an id that is already published.
- **Alt text.** Every joint picture has alt text naming the joint in the page's language with its name in the other language beside it, built from `joints.drawingTitles` and the `joints.detail.*Alt` strings in `website/src/i18n/`. A new joint needs its name in both `en.json` and `ja.json`; use the name a woodworker would search for, and the Japanese name of a Japanese joint.
- **Link preview.** A joint's page uses its own exploded picture (assembled if it has none) as its preview image.
- **Sitemap and structured data.** `/sitemap-joints.xml` lists every joint page in each language with its pictures, and each page describes its pictures as `ImageObject`s. Both come from `joints.json`.

After adding or changing a joint, run `python -m tools.check_joint_docs`, then `npm run build` in `website/` and check its page in `dist/joints/<id>/`: the three pictures, their alt text, and its entry in `dist/sitemap-joints.xml`.

## gathering feedback

after generating a round of joints, create a local html page preview that allows ME to leave comments on each joint so we can make updates to it. Each joint shows its diagram, its function signature beside it, a keep / modify / delete choice and a notes box. Links on the page open in the browser. The comment blob can get copied to clipboard, and can also be exported as a JSON file you read back. The comments should get saved to cache in case I can't do it all at once. When reviewing comments, try your best to extract the general requirements and write each where you will find it when regenerating joint pages in the future: what is true of the joint in its fact sheet, a rule for every joint in this file, and how a picture is drawn in the drawing script, in the docstring of the function that draws it.

When I say to lock a joint's measurements in, put 🦇 on the `Measurements:` line of its sheet's Status. 🦇 means the measurements are good enough: they don't need more work to be passable. Leave a 🦇 joint's measurements as they are unless I ask for a change.

`python -m tools.joint_feedback_page --open` writes that page to `build/joint-feedback/index.html` and opens it: every joint's pictures in one sheet at the top, for a look across the whole set, then each joint. `--only <id>...` shows just the joints from this round. Read an exported file back with `python -m tools.joint_feedback_page --read <file>`, which lists the joints to modify and delete with their notes.
