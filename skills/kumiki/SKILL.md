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

It needs Python 3.10 or newer. If pip finds no versions of kumiki, `python3` is older than that; try `python3.12`, or `uv venv`.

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
| `docs/api_cheat_sheet.md` | First, every time: signatures, and what each joint function is for |
| `docs/concepts.md` | Before your first design: timber faces and ends, footprints, arrangements |
| `docs/agent_usage_instructions.md` | Its sections "Cutting Joints" and "mortise and tenon joint patterns" for which joint goes where and how to size it, and "Headlessly using Kumiki" for pictures. Skip what it says about Kigumi projects and MCP tools if you have neither |
| `patterns/structures/` | Whole designs to learn from. Start with `my_cute_frame.py`; `japanese_coffee_table.py` shows a top made of `Board`s |

Look a function up there, or with `help()`, rather than guessing its name or arguments.

## Work in this order

1. **Settle the size and use.** Ask only for what changes the design. Otherwise choose sensible sizes and say what you chose.
2. **Place the timbers**, and name each one with `ticket=`. Keep the main sizes as variables at the top.
3. **Run it, render it and look at the picture** before cutting any joint, with `Frame.from_joints([], additional_unjointed_timbers=[post, beam])`. Show it to the user.
4. **Cut the joints.** Start with the `cut_basic_*` functions, which work out the proportions.
5. **Run, render and look again**, from more than one side. Fix every warning, and check that no timbers run through each other.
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

export_frame_stl(frame, "out", combined=True, scale=1000)  # in millimetres
```

Then look at it:

```python
from kumiki.kigumi_at_home import CameraAngle, render_frame_to_png

render_frame_to_png(frame, "frame.png")
render_frame_to_png(frame, "front.png", camera_angle=CameraAngle.FRONT)
render_frame_to_png(frame, "joint.png", focus_timbers=[frame.cut_timbers[1]])
```

These pictures draw hidden edges through the wood, so you can see tenons inside their mortises. That is not a fault.

## Easy to get wrong

- Lengths are in metres. Always write them with a unit: `inches(3, 2)` is 1 1/2", `feet(8)`, `mm(90)`.
- A timber's `BOTTOM` and `TOP` are its two ends along the grain, whichever way it lies.
- **STL and OBJ files are in metres** unless you pass `scale=1000`. Slicers read them as millimetres. 3MF and STEP are already in millimetres.
- Run timbers between others with `join_timbers` or `attach_face_aligned_timber`. They end at the other timber's centerline, which is fine: the joint sets the shoulder and the tenon.
- The pegs from `use_peg=True` are thin, about 1/4" in a 4x4. When the peg size matters, use `cut_mortise_and_tenon_joint_on_plane_aligned_timbers` with `peg_parameters=SimplePegParameters(...)`.
- A 2x4 from a lumber yard is 1 1/2" by 3 1/2". Ask, or say, whether sizes are nominal or actual.
- Exports write one file per part, each at its own origin. `combined=True` adds the assembled model.

## Handing over

- **3D files:** `export_frame_stl`, `export_frame_obj`, `export_frame_3mf` or `export_frame_step`, as `(frame, "folder", combined=True)`, with `scale=1000` for STL and OBJ.
- **Cut list:** `print(format_cut_list(create_cut_list(frame), '"'))`, in kumiki newer than 0.9.21. Before that, group `frame.cut_timbers` by `timber.get_rough_size()` and by the length of each one's mesh, `get_triangle_mesh_global()`, along `timber.get_length_direction_global()`, so tenons are counted.
- **Looking around it in 3D:** suggest Kigumi, kumiki's free viewer, at https://kumiki.build. It opens the same script.
- **Safety:** kumiki models shape and fit, not strength. For anything that carries people or a roof, tell the user to have the structure checked by someone qualified.
