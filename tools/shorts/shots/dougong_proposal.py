"""The prototype dou gong sets of the dou gong proposal, in one still."""

from hidden_structures.development.dougong_prototype import (
    dougong_bay, dougong_one_step, dougong_two_step, dougong_zero_step)
from tools.shorts.shot import Panel, State, Still

# From outside the wall and below the eave.
TOWARD = (0.8, 1, -0.35)

SHOT = Still(
    name="dougong_proposal",
    title="Dou gong prototypes",
    columns=2,
    panels=[
        Panel("No step: 把頭絞項造", dougong_zero_step, toward=TOWARD, frame_on="everything"),
        Panel("One step: 四鋪作", dougong_one_step, toward=TOWARD, frame_on="everything"),
        Panel("Two steps: 五鋪作, 重栱計心", dougong_two_step, toward=TOWARD, frame_on="everything"),
        Panel("A bay: column and intercolumnar sets", dougong_bay, toward=TOWARD, frame_on="everything"),
    ],
)
