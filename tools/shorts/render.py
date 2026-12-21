"""Render shots to MP4 and stills to PNG, under build/shorts/."""

import multiprocessing
import os
import shutil
import subprocess
from pathlib import Path
from xml.etree import ElementTree as ET

from tools.joint_style import STYLES

from .shot import Shot, Still
from .svg_backend import Stage, Subject, grid

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "build/shorts"


def _checkout_with(path):
    """Return the checkout that has `path`: this one, or the main checkout when this is a worktree of it."""
    shared = subprocess.run(["git", "rev-parse", "--git-common-dir"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    for checkout in (ROOT, (ROOT / shared).resolve().parent):
        if (checkout / path).exists():
            return checkout
    raise SystemExit(f"{path} is missing: run npm install in {Path(path).parts[0]}/")


def _sharp_home():
    """Return the folder whose node_modules has sharp."""
    return _checkout_with("website/node_modules/sharp") / "website"


def rasterize(svgs):
    """Write a PNG beside each SVG file and return the PNGs' paths."""
    svgs = [str(path) for path in svgs]
    for start in range(0, len(svgs), 200):
        subprocess.run(["node", str(Path(__file__).with_name("rasterize.cjs")), str(_sharp_home()), *svgs[start:start + 200]], check=True)
    return [Path(path).with_suffix(".png") for path in svgs]


def _write(svg, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    ET.ElementTree(svg).write(path, encoding="unicode")
    return path


def _stage(shot: Shot, states, style, size):
    return Stage(shot.build, states, toward=shot.toward, frame_on=shot.frame_on, gap=shot.gap,
                 size=size or shot.size, style=style or shot.style, assembly_ease=shot.assembly_ease,
                 assembly_pause=shot.assembly_pause, lift=shot.lift)


def _staged(shot: Shot):
    """Return the shot with its named assembly stages placed, by the frame its starting params build."""
    return shot.with_stages(Subject(shot.build(**shot.start.params), shot.gap).stages())


_STAGE: Stage


def _start(shot, style, size):
    """Set up a drawing process's stage."""
    global _STAGE
    _STAGE = _stage(shot, shot.keys(), style, size)


def _draw(job):
    """Draw one (state, path) on this process's stage and return the path."""
    state, path = job
    return _write(_STAGE.draw(state), path)


def render_shot(shot: Shot, *, style=None, size=None):
    """Render the shot and return its MP4's path. Its description goes in a .txt beside it."""
    shot = _staged(shot)
    states = shot.states()
    frames = OUT / shot.name / "frames"
    shutil.rmtree(frames, ignore_errors=True)
    jobs, shown = [], []
    for index, state in enumerate(states):
        # A frame that repeats the one before is drawn once and held.
        if index == 0 or state != states[index - 1]:
            jobs.append((state, frames / f"{index:05d}.svg"))
        shown.append(jobs[-1][1].with_suffix(".png"))
    # Each process keeps one built subject, so a run of frames with the same params shares it.
    with multiprocessing.get_context("spawn").Pool(min(os.cpu_count() or 1, len(jobs)), _start, (shot, style, size)) as pool:
        for done, _ in enumerate(pool.imap(_draw, jobs, chunksize=4), 1):
            if done % 60 == 0:
                print(f"  {shot.name}: drew {done} of {len(jobs)} frames", flush=True)
    rasterize(path for _, path in jobs)
    return encode(shot, shown, OUT / f"{shot.name}.mp4")


def encode(shot: Shot, shown, out, overlays=()):
    """Write the MP4 `out` of the PNGs `shown`, one per frame in order, and the shot's description beside it.

    `overlays` are (PNG, start, end) laid over the picture between those seconds.
    """
    listing = out.with_suffix(".frames.txt")
    listing.write_text("".join(f"file '{path}'\nduration {1 / shot.fps:.6f}\n" for path in shown) + f"file '{shown[-1]}'\n")
    inputs, chain, last = [], [f"[0:v]fps={shot.fps}[v0]"], "v0"
    for index, (picture, start, end) in enumerate(overlays, 1):
        inputs += ["-i", str(picture)]
        chain.append(f"[{last}][{index}:v]overlay=enable='between(t,{start:.4f},{end:.4f})'[v{index}]")
        last = f"v{index}"
    chain.append(f"[{last}]format=yuv420p[out]")
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(listing), *inputs,
                    "-filter_complex", ";".join(chain), "-map", "[out]", "-c:v", "libx264", "-crf", "18",
                    "-movflags", "+faststart", str(out)], check=True)
    listing.unlink()
    _describe(shot)
    return out


def _describe(piece):
    """Write the piece's title and description beside it, for whoever adds the text."""
    words = [text for text in (getattr(piece, "title", ""), piece.description) if text]
    if words:
        (OUT / f"{piece.name}.txt").write_text("\n\n".join(words) + "\n")


def _sheet(name, pictures, columns, panel_size, style, title=""):
    svg = _write(grid(pictures, columns, panel_size, STYLES[style], title), OUT / f"{name}.svg")
    return rasterize([svg])[0]


def render_preview(shot: Shot, *, style=None):
    """Render the shot's key states side by side, and return the PNG's path."""
    shot = _staged(shot)
    keys = shot.keys()
    size = (shot.size[0] // 3, shot.size[1] // 3)
    stage = _stage(shot, keys, style, size)
    pictures = [(f"{time:g}s", stage.draw(state)) for time, state in zip(shot.key_times(), keys)]
    return _sheet(f"{shot.name}-preview", pictures, len(pictures), size, style or shot.style)


def render_styles(shot: Shot):
    """Render the shot's most taken-apart key state in every style, and return the PNG's path."""
    shot = _staged(shot)
    keys = shot.keys()
    state = max(keys, key=lambda key: key.assembly)
    size = (shot.size[0] // 2, shot.size[1] // 2)
    pictures = [(name, _stage(shot, keys, name, size).draw(state)) for name in STYLES]
    return _sheet(f"{shot.name}-styles", pictures, len(pictures), size, "indigo")


def render_still(still: Still, *, style=None):
    """Render the still and return its PNG's path."""
    style = style or still.style
    pictures = []
    for panel in still.panels:
        stage = Stage(lambda build=panel.build: build(), [panel.state], toward=panel.toward, frame_on=panel.frame_on,
                      gap=still.gap, size=still.panel_size, style=style)
        pictures.append((panel.title, stage.draw(panel.state)))
    _describe(still)
    return _sheet(still.name, pictures, still.columns, still.panel_size, style, still.title)
