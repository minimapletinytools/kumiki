"""Kigumi's logo, 木 as a small charred-timber frame (patterns/structures/ki_kanji.py): writes the icons.

    .venv/bin/python kigumi/scripts/make-logo.py            # the icons, from logo-source.png
    .venv/bin/python kigumi/scripts/make-logo.py --render   # render logo-source.png again first

  extension-icon.png    VS Code's extension icon (256 px)
  app-icon.png          the standalone app's icon (1024 px, inset as macOS draws app icons)
  hosts/pyodide/page/favicon.png   the browser version's favicon (64 px)
  hosts/pyodide/page/logo.png      the browser version's welcome page logo (256 px)
  ../website/public/favicon.png, apple-touch-icon.png   the website's icons (64 and 180 px)

--render needs kigumi's and the website's node_modules (electron and three).
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

KIGUMI = Path(__file__).resolve().parents[1]
REPO = KIGUMI.parent
WEBSITE = REPO / 'website' / 'public'
SOURCE = KIGUMI / 'logo-source.png'  # the frame alone, on a clear background

CORNER = 0.22  # the rounded square's corner radius, as a share of its side
FRAME = 0.72  # the frame's larger dimension, as a share of the square's side
BACKGROUND = ((247, 241, 229), (232, 222, 204))  # cream, top to bottom
# The frame's shadow falls down and to the left, away from the render's light.
SHADOW = (70, 45, 20)
SHADOW_OPACITY = 0.4
SHADOW_OFFSET = (-1 / 90, 1 / 55)
SHADOW_BLUR = 1 / 70


def render_source():
    """Render the frame to logo-source.png."""
    sys.path.insert(0, str(REPO / 'patterns' / 'structures'))
    import ki_kanji
    from kumiki import export_frame_stl

    with tempfile.TemporaryDirectory() as stl:
        export_frame_stl(ki_kanji.ki_kanji(), stl, local=False, scale=1000)
        environment = {name: value for name, value in os.environ.items() if name != 'ELECTRON_RUN_AS_NODE'}
        subprocess.run([str(KIGUMI / 'node_modules/.bin/electron'), str(KIGUMI / 'scripts/logo/render.cjs'),
                        stl, str(REPO / 'website/node_modules/three'), str(SOURCE)], check=True, env=environment)


def square(side):
    """The logo as a `side` px square: the frame and its shadow on the background."""
    art = Image.open(SOURCE).convert('RGBA')
    art = art.crop(art.getbbox())
    scale = side * FRAME / max(art.size)
    art = art.resize((round(art.width * scale), round(art.height * scale)), Image.LANCZOS)
    top, bottom = BACKGROUND
    image = Image.new('RGB', (side, side))
    draw = ImageDraw.Draw(image)
    for y in range(side):
        draw.line([(0, y), (side, y)], fill=tuple(round(a + (b - a) * y / side) for a, b in zip(top, bottom)))
    at = ((side - art.width) // 2, (side - art.height) // 2)
    shadow = Image.new('L', (side, side), 0)
    shadow.paste(art.getchannel('A').point(lambda v: v * SHADOW_OPACITY),
                 (at[0] + round(side * SHADOW_OFFSET[0]), at[1] + round(side * SHADOW_OFFSET[1])))
    image.paste(Image.new('RGB', (side, side), SHADOW), (0, 0), shadow.filter(ImageFilter.GaussianBlur(side * SHADOW_BLUR)))
    image.paste(art, at, art)
    return image


def render(size, inset=0.0):
    """The logo as a `size` square PNG; `inset` leaves that share of each side clear (macOS app icons)."""
    scale_up = 4  # drawn large, then shrunk: smooth edges
    margin = round(size * inset)
    side = size - 2 * margin
    large = side * scale_up
    mask = Image.new('L', (large, large), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, large - 1, large - 1], radius=round(CORNER * large), fill=255)
    image = Image.new('RGBA', (size, size), (0, 0, 0, 0))
    image.paste(square(large).resize((side, side), Image.LANCZOS), (margin, margin), mask.resize((side, side), Image.LANCZOS))
    return image


def main():
    if '--render' in sys.argv:
        render_source()
    render(256).save(KIGUMI / 'extension-icon.png', optimize=True)
    # macOS draws an app icon's rounded square at 824 of 1024 px.
    render(1024, inset=100 / 1024).save(KIGUMI / 'app-icon.png', optimize=True)
    render(64).save(KIGUMI / 'hosts/pyodide/page/favicon.png', optimize=True)
    render(256).save(KIGUMI / 'hosts/pyodide/page/logo.png', optimize=True)
    render(64).save(WEBSITE / 'favicon.png', optimize=True)
    render(180).save(WEBSITE / 'apple-touch-icon.png', optimize=True)
    print('Wrote extension-icon.png, app-icon.png, hosts/pyodide/page/favicon.png and logo.png, '
          'and the website\'s favicon.png and apple-touch-icon.png')


if __name__ == '__main__':
    main()
