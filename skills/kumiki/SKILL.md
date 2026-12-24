---
name: kumiki
description: Design wooden structures and furniture as real 3D models, with real joints, by writing Python with the kumiki library. Use whenever someone wants to design, model, draw or plan something built from timber, lumber or boards, such as a shed, pergola, timber frame, cabin, barn, workbench, table, bench, bed, shelf or sawhorse, or asks about joinery such as mortise and tenon, dovetails, scarf joints, laps or Japanese joints. Also for cut lists, shop drawings, and STL, OBJ, 3MF or STEP files of woodwork, even if they don't name a tool or mention CAD.
license: GPL-3.0-only
compatibility: Needs Python 3.10 or newer, and internet access to install kumiki from PyPI.
---
<!-- 🤖🤖🤖🤖🤖🤖 -->

# Designing woodwork with kumiki

In kumiki the parts are timbers and boards, and the tools are joints. You place timbers, cut joints
between them, and get a `Frame`: a 3D model whose every tenon, mortise and peg is sized from the
timbers it joins. It is a plain Python library. No app is needed.

## Set up

If the folder has `.kigumi/`, it is already a kumiki project: use its `.venv` and follow its `AGENTS.md`
instead of this section. Otherwise make an environment:

```bash
python3 -m venv .venv && .venv/bin/pip install -U "kumiki[render-matplotlib]"
```

`render-matplotlib` is what draws PNG pictures. For STEP files, also install `cadquery-ocp`.

## Read the docs that came with it

The package holds its own docs and examples, which always match the installed version. Find them with:

```bash
.venv/bin/python -c "import kumiki, os; print(os.path.dirname(kumiki.__file__))"
```

| In that folder | Read it |
|---|---|
| `docs/api_cheat_sheet.md` | First, every time: signatures, and a complete small frame |
| `docs/concepts.md` | Before your first design: timber faces and ends, footprints, arrangements |
| `docs/agent_usage_instructions.md` | For which joint to use where, sizing, drawings and assembly. Skip what it says about Kigumi projects and MCP tools if you have neither |
| `patterns/structures/` | Whole designs to learn from: sheds, tables, a sawhorse |

Look a function up there, or with `help()`, rather than guessing its name or arguments.

## Work in this order

1. **Settle the size and use.** Ask only for what changes the design. Otherwise choose sensible sizes and say what you chose.
2. **Place the timbers**, and name each one with `ticket=`. Keep the main sizes as variables at the top.
3. **Run it, render it and look at the picture** before cutting any joint. Show it to the user.
4. **Cut the joints.** Start with the `cut_basic_*` functions, which work out the proportions.
5. **Run, render and look again**, from more than one side. Fix every warning.
6. **Hand over** the script, a picture and the files asked for.

```python
from kumiki import *

POST = create_v2(inches(4), inches(4))
HEIGHT = feet(3)

post = create_axis_aligned_timber(
    bottom_position=create_v3(0, 0, 0), length=HEIGHT, size=POST,
    length_direction=TimberFace.TOP, ticket="post")
beam = create_axis_aligned_timber(
    bottom_position=create_v3(0, 0, HEIGHT - inches(8)), length=feet(4), size=POST,
    length_direction=TimberFace.RIGHT, ticket="beam")

joint = cut_basic_mortise_and_tenon_joint(
    ButtJointTimberArrangement(butt_timber=beam, receiving_timber=post, butt_timber_end=TimberEnd.BOTTOM),
    use_peg=True)
frame = Frame.from_joints([joint], name="post_and_beam")

export_frame_stl(frame, "out", combined=True)
```

Then look at it:

```python
from kumiki.kigumi_at_home import render_frame_to_png

render_frame_to_png(frame, "frame.png")
```

## Easy to get wrong

- Lengths are in metres. Always write them with a unit: `inches(3, 2)` is 1 1/2", `feet(8)`, `mm(90)`.
- A timber's `BOTTOM` and `TOP` are its two ends along the grain, whichever way it lies.
- Timbers that meet should be placed to meet, using `join_timbers` or `attach_face_aligned_timber`. The joint adds the tenon's length for you.
- A 2x4 from a lumber yard is 1 1/2" by 3 1/2". Ask, or say, whether sizes are nominal or actual.
- Exports write one file per part, each at its own origin. `combined=True` adds the assembled model.

## Handing over

- **3D files:** `export_frame_stl`, `export_frame_obj`, `export_frame_3mf` or `export_frame_step`, as `(frame, "folder", combined=True)`.
- **Cut list:** `print(format_cut_list(create_cut_list(frame), '"'))`, in kumiki newer than 0.9.21.
- **Looking around it in 3D:** suggest Kigumi, kumiki's free viewer, at https://kumiki.build. It opens the same script.
- **Safety:** kumiki models shape and fit, not strength. For anything that carries people or a roof, tell the user to have the structure checked by someone qualified.
