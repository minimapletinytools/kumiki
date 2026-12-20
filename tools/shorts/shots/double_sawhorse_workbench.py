"""The double sawhorse workbench taken apart from the top, turning once around, and put back together."""

from patterns.structures.doublesawhorseworkbench import build_double_sawhorse_workbench
from tools.shorts.shot import Segment, Shot, State

SHOT = Shot(
    name="double_sawhorse_workbench",
    build=build_double_sawhorse_workbench,
    frame_on="everything",
    gap=0.3,
    start=State(zoom=1.3),
    description="A double sawhorse workbench, taken apart and put back together.",
    segments=[
        Segment(0.5, caption="Double sawhorse workbench"),
        Segment(5, assembly=1, ease="linear"),
        Segment(5, azimuth=360),
        Segment(5, assembly=0, ease="linear"),
        Segment(1),
    ],
)
