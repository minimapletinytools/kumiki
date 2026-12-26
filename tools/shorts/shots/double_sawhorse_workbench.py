"""The double sawhorse workbench taken apart from the top, turning once around, and put back together."""

from kumiki_designs.examples.woodworking.doublesawhorseworkbench import build_double_sawhorse_workbench
from tools.shorts.shot import Segment, Shot, State, after

SHOT = Shot(
    title="Double sawhorse workbench",
    name="double_sawhorse_workbench",
    build=build_double_sawhorse_workbench,
    frame_on="everything",
    gap=0.3,
    start=State(zoom=1.3),
    description="A double sawhorse workbench, taken apart and put back together.",
    segments=[
        Segment(0.5),
        Segment(1.72, assembly=after("top beams"), ease="linear"),
        Segment(2.3, assembly=after("legs"), ease="linear"),
        Segment(1.72, assembly=after("posts"), ease="linear"),
        Segment(5, azimuth=360),
        Segment(1.72, assembly=after("legs"), ease="linear"),
        Segment(2.3, assembly=after("top beams"), ease="linear"),
        Segment(1.72, assembly=0, ease="linear"),
        Segment(1),
    ],
)
