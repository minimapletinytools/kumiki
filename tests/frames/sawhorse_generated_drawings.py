# Last checked on kumiki 0.9.12
"""Purpose
-------
Keep the deprecated drawing generator under test on a non-square frame.

Concepts demonstrated — overview
-------------------------------
Development fixture; generated drawings; extra views.

Concepts demonstrated — details
------------------------------
Loads kumiki-designs' dovetailed sawhorse and adds generated drawings to it (with_auto_drawings): a plan,
a shop drawing for the beam, and one for the four legs with a view straight down on a leg's level
top. The sawhorse's kiwari passes through, so the drawings follow a change to it. The sawhorse
drawing tests load this frame.
"""

import importlib.util as importlib_util
import warnings
from pathlib import Path as FilePath
from typing import Dict, Optional

from kumiki import *
from kumiki.drawings.auto_drawings import with_auto_drawings
from kumiki.drawings.measure import ViewAxes
from kumiki_designs import EXAMPLES as DESIGNS


def _load_sawhorse():
    path = DESIGNS / "woodworking" / "dovetailed_sawhorse.py"
    spec = importlib_util.spec_from_file_location("dovetailed_sawhorse_for_drawing_test", path)
    assert spec is not None and spec.loader is not None
    module = importlib_util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.dovetailed_sawhorse


def _leg_top_view(cut: CutTimber) -> Dict[str, ViewAxes]:
    """A leg's view straight down on its level top, the beam across."""
    if not cut.timber.ticket.path.startswith("leg"):
        return {}
    return {"Leg top": ViewAxes(look=create_v3(0, 0, -1), right=create_v3(1, 0, 0), up=create_v3(0, 1, 0))}


@frame
def sawhorse_generated_drawings(k: Optional[Kiwari] = None) -> Frame:
    """The dovetailed sawhorse with generated drawings."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", DeprecationWarning)  # this fixture tests the deprecated generator
        return with_auto_drawings(_load_sawhorse()(k), fixed_path="beam", extra_views=_leg_top_view)
