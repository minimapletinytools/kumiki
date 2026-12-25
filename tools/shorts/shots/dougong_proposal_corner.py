"""The corner crossing of the dou gong proposal: together, and each piece by itself."""

from hidden_structures.development.dougong_prototype import dougong_corner_crossing
from tools.shorts.shot import Panel, State, Still

TOWARD = (1, 0.35, 0.55)


def _only(name):
    return State(opacity={"corner/*": 0, f"corner/{name}": 1})


SHOT = Still(
    name="dougong_proposal_corner",
    title="Corner crossing: 轉角鋪作, first tier",
    columns=3,
    panels=[
        Panel("Together", dougong_corner_crossing, toward=TOWARD, frame_on="everything"),
        Panel("Without the diagonal arm", dougong_corner_crossing,
              State(opacity={"corner/jiao_huagong": 0}), toward=TOWARD, frame_on="everything"),
        Panel("Cap block", dougong_corner_crossing, _only("jiao_ludou"), toward=TOWARD, frame_on="everything"),
        Panel("Arm along X: keeps the bottom 5", dougong_corner_crossing, _only("lie_gong_x"), toward=TOWARD, frame_on="everything"),
        Panel("Arm along Y: keeps the middle 5", dougong_corner_crossing, _only("lie_gong_y"), toward=TOWARD, frame_on="everything"),
        Panel("Diagonal arm: notched 10 from below", dougong_corner_crossing, _only("jiao_huagong"),
              toward=(1, 0.35, -0.45), frame_on="everything"),
    ],
)
