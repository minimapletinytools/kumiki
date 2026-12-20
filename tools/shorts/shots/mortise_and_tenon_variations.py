"""The joints page's mortise and tenon joints, taken apart, in one still."""

import json

from tools.render_joint_catalog import ENTRIES, ROOT
from tools.shorts.shot import Panel, State, Still

TITLES = json.loads((ROOT / "website/src/i18n/en.json").read_text())["joints"]["drawingTitles"]

SHOT = Still(
    name="mortise_and_tenon_variations",
    title="Mortise and tenon joints",
    columns=4,
    panels=[Panel(TITLES[entry.id], entry.pattern, State(assembly=1), toward=entry.toward)
            for entry in ENTRIES if entry.family == "mortise-and-tenon"],
)
