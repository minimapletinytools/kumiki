---
name: shorts
description: make promotional shorts and stills of joints and frames (tools/shorts)
metadata:
  internal: true
---
<!-- 🤖🤖🤖🤖🤖🤖 -->

Shorts and stills are written as shot scripts in `tools/shorts/shots/`, one module each, and rendered
to `build/shorts/` (ignored by git, under `build/` in `.gitignore`). The model is in `tools/shorts/shot.py`.

## Writing a shot

A `Shot` has a `build` function (returns a Frame or a Joint) and a list of `Segment`s. Each segment
lasts some seconds and says what is reached by its end; anything it leaves out stays as it was.
One segment can change several at once, e.g. turn the camera while a parameter grows.

A value can keep its own time with a `Tween`: `delay` seconds into the segment, taking `seconds`,
and running on over later segments if that is longer. The shot lasts until the last one ends.

```python
segments=[
    Segment(2, assembly=1, azimuth=Tween(360, delay=1, seconds=6)),  # the turn starts mid-disassembly
    Segment(3),
    Segment(2, assembly=0),                                          # and ends as it goes back together
]
```

| Segment value | Meaning |
|---|---|
| `assembly` | 0 assembled, 1 taken apart, through the frame's assembly steps; or `after("stage name")`, where that stage is done |
| `azimuth`, `elevation` | degrees the camera has turned and risen from the shot's `toward` |
| `zoom` | 1 fits everything the shot ever shows; 2 is twice as close |
| `params` | keyword arguments of `build`; give their starting values in `Shot.start` |
| `opacity` | by glob of a timber's ticket path, 0 hidden to 1 |
| `caption` | text on the picture from this segment on; `""` removes it |

- Each assembly step snaps to its place and then waits (`Shot.assembly_ease`, "snap", and
  `assembly_pause`, the part of a step's time spent waiting), so give an assembly segment
  `ease="linear"`. To time a stage by itself, give it its own segment ending `after` it, as
  `shots/double_sawhorse_workbench.py` does; going back together, the stage before.
- The shots put no text on the picture: it is added afterwards. A shot's `title` and `description`
  go in `<name>.txt` beside the video for that. A `caption` still draws text at the top if wanted.
- The subject sits a little above the middle (`Shot.lift`): what shows a short covers the bottom
  of it.
- `Shot.theme` is the app's theme for the shot (`--theme` overrides it) and `Shot.colors` gives each
  timber its own colour there, `"#rrggbb"` in the frame's order of timbers. The SVG renderer uses neither.
- A frame with its own assembly plan (`with_assembly_beta`) is taken apart by it; any other by a
  proposed plan.
- A whole-number param steps through whole numbers. Edges jump when a count changes: that is
  expected.
- `frame_on="joint"` frames where the members meet and lets the timbers run off the picture;
  `"everything"` keeps every member in view.
- `Shot.description` is the text to post with the short. Take it from what the user wrote about the
  joint; keep their wording.
- A `Still` is a grid of `Panel`s, each its own `build` and `State`.

The shots there now are examples to start from: `shots/kanawa_tsugi.py` (take apart, turn, put
back), `shots/keyed_miter_growing.py` (a parameter sweep with a turn) and
`shots/mortise_and_tenon_variations.py` (a still).

## Rendering

```sh
python -m tools.shorts <name> --preview   # the key states side by side: look at this first
python -m tools.shorts <name> --styles    # one state in every style
python -m tools.shorts <name>             # the MP4 (or a still's PNG) and its description .txt
python -m tools.shorts <name> --style sumi --size 1080x1080
python -m tools.shorts <name> --fps 30      # a draft in half the time (shots are 60 fps)
```

`--app` draws the shot with the Kigumi app in place of the SVG renderer, to `<name>-app.mp4`:
shaded, in perspective, in one of the app's themes (`--theme workshop`, `forest`, `dusk`, `slate`),
and fast enough for whole structures. The app opens on screen while it renders: leave its window
alone. It needs `npm install` in `kigumi/`. The same shot scripts work in both; `--style` is
the SVG renderer's only. In the app `opacity` also takes `"accessories"`, for every peg and wedge.

Look at the preview before rendering, and at a few frames of the MP4 after
(`ffmpeg -i x.mp4 -vf "select='not(mod(n,60))',scale=360:-1,tile=8x1" -frames:v 1 tile.png`).
Rasterizing needs `npm install` in `website/` (for sharp) and encoding needs ffmpeg.

## Styles

The styles are `STYLES` in `tools/joint_style.py`, each a `JointStyle`. Add one there. `indigo` is
the joints page's, so changing it changes the website's pictures.

## Limits

- The SVG renderer is orthographic, and slow on big frames (the 117-member tiny house takes about
  half a minute a frame): use `--app` for those.
- No measurements or labels on the picture yet.
