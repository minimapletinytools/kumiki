"""Render the shots and stills in tools/shorts/shots/.

python -m tools.shorts <name>...            each one's MP4 or PNG, in build/shorts/
python -m tools.shorts <name> --preview     a shot's key states side by side, to check before rendering
python -m tools.shorts <name> --styles      one state of a shot in every style
python -m tools.shorts <name> --fps 30      fewer frames a second, for a quicker draft
"""

import argparse
import importlib
import pkgutil
from dataclasses import replace

from tools.joint_style import STYLES

from . import shots
from .render import render_preview, render_shot, render_still, render_styles
from .shot import Still


def main():
    names = sorted(module.name for module in pkgutil.iter_modules(shots.__path__))
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("names", nargs="+", choices=names, metavar="name", help=", ".join(names))
    parser.add_argument("--preview", action="store_true")
    parser.add_argument("--styles", action="store_true")
    parser.add_argument("--style", choices=sorted(STYLES))
    parser.add_argument("--size", metavar="WxH", help="a shot's size in pixels, e.g. 1080x1080")
    parser.add_argument("--fps", type=int, help="a shot's frames a second, e.g. 30 for a quicker draft")
    options = parser.parse_args()
    size = tuple(int(side) for side in options.size.split("x")) if options.size else None
    for name in options.names:
        piece = importlib.import_module(f"{shots.__name__}.{name}").SHOT
        if options.fps and not isinstance(piece, Still):
            piece = replace(piece, fps=options.fps)
        if isinstance(piece, Still):
            print(render_still(piece, style=options.style))
        elif options.preview:
            print(render_preview(piece, style=options.style))
        elif options.styles:
            print(render_styles(piece))
        else:
            print(render_shot(piece, style=options.style, size=size))


if __name__ == "__main__":
    main()
