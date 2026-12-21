"""Render a shot with the Kigumi app: the app draws each frame and this encodes them."""

import json
import math
import os
import subprocess
import tempfile
from pathlib import Path

from xml.etree import ElementTree as ET

from tools.joint_style import STYLES

from .render import OUT, ROOT, _checkout_with, _stage, _staged, _write, encode, rasterize
from .shot import Shot
from .svg_backend import CAPTION_TOP, FILL, caption, view_axes

FRAME_FILE = '''"""The frame the Kigumi app shows for the shot {name}. Written by tools/shorts."""
import json
import sys
from pathlib import Path
from typing import Optional

sys.path.insert(0, {root!r})

from kumiki import Frame, Kiwari
from kumiki.frame_decorators import frame
from tools.shorts.shots.{name} import SHOT


@frame
def shot(k: Optional[Kiwari] = None) -> Frame:
    built = SHOT.build(**json.loads(Path({params!r}).read_text()))
    made = built if isinstance(built, Frame) else Frame.from_joints([built])
    return made if made.assembly is not None else made.with_assembly_beta()
'''


def _captions(shot, states, size, work):
    """Return each caption as (PNG, start, end): the text on a clear picture, and the seconds it shows for."""
    width, height = size
    runs = []
    for index, state in enumerate(states):
        if runs and runs[-1][0] == state.caption:
            runs[-1][2] = index + 1
        else:
            runs.append([state.caption, index, index + 1])
    shown = []
    for number, (text, first, after) in enumerate(run for run in runs if run[0]):
        svg = ET.Element("svg", {"xmlns": "http://www.w3.org/2000/svg", "viewBox": f"0 0 {width} {height}",
                                 "width": str(width), "height": str(height)})
        caption(svg, text, width, height * CAPTION_TOP, STYLES[shot.style])
        shown.append((_write(svg, work / f"caption-{number}.svg"), first / shot.fps, after / shot.fps - 1e-4))
    pictures = rasterize(path for path, _, _ in shown)
    return [(picture, start, end) for picture, (_, start, end) in zip(pictures, shown)]


def render_shot_in_app(shot: Shot, *, theme=None, size=None):
    """Render the shot in the Kigumi app and return its MP4's path, <name>-app.mp4."""
    shot = _staged(shot)
    size = size or shot.size
    states = shot.states()
    if any(state.opacity for state in states):
        print(f"  {shot.name}: the app backend does not fade members yet; opacity is left out")
    stage = _stage(shot, shot.keys(), None, size)
    work = OUT / shot.name / "app"
    frames = work / "frames"
    for old in frames.glob("*.png") if frames.is_dir() else ():
        old.unlink()
    frames.mkdir(parents=True, exist_ok=True)
    params_path, frame_path = work / "params.json", work / "shot_frame.py"
    params_path.write_text(json.dumps(dict(shot.start.params)))
    frame_path.write_text(FRAME_FILE.format(name=shot.name, root=str(ROOT), params=str(params_path)))

    jobs, shown = [], []
    for index, state in enumerate(states):
        # A frame that repeats the one before is drawn once and held.
        if index == 0 or state != states[index - 1]:
            toward, _, up = view_axes(shot.toward, state.azimuth, state.elevation)
            jobs.append(dict(file=f"{index:05d}.png", assembly=state.assembly, zoom=state.zoom, params=dict(state.params),
                             up=[float(value) for value in up],
                             theta=math.atan2(toward[1], toward[0]), phi=math.acos(toward[2])))
        shown.append(frames / jobs[-1]["file"])
    job = dict(framePath=str(frame_path), paramsPath=str(params_path), outDir=str(frames), size=list(size),
               theme=theme or shot.theme, colors=list(shot.colors),
               gap=stage.subject(shot.start.params).gap, ease=shot.assembly_ease, pause=shot.assembly_pause, lift=shot.lift,
               fill=FILL,
               center=[float(value) for value in stage.center], radius=stage.radius, frames=jobs)
    (work / "job.json").write_text(json.dumps(job))

    kigumi = _checkout_with("kigumi/node_modules/electron") / "kigumi"
    electron = subprocess.run(["node", "-p", "require('electron')"], cwd=kigumi, capture_output=True, text=True, check=True).stdout.strip()
    env = {**os.environ, "KIGUMI_ENABLE_TEST_COMMANDS": "1", "KIGUMI_TEST_SCRIPT": str(Path(__file__).with_name("app_driver.js")),
           "KIGUMI_SHOT_JOB": str(work / "job.json"), "KIGUMI_USER_DATA": tempfile.mkdtemp(prefix="kigumi-shorts-")}
    # Set by some tools that embed Electron; it would start Electron as plain Node.
    env.pop("ELECTRON_RUN_AS_NODE", None)
    subprocess.run([electron, str(ROOT / "kigumi/hosts/electron/main.js"), str(ROOT)], cwd=ROOT / "kigumi", env=env, check=True)
    return encode(shot, shown, OUT / f"{shot.name}-app.mp4", _captions(shot, states, size, work))
