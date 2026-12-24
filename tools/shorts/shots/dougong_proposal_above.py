"""The stepped prototype dou gong sets of the dou gong proposal, seen from above."""

from hidden_structures.development.dougong_prototype import dougong_one_step, dougong_two_step
from tools.shorts.shot import Panel, Still

TOWARD = (0.8, 1, 0.6)

SHOT = Still(
    name="dougong_proposal_above",
    title="Dou gong prototypes from above",
    columns=2,
    panels=[
        Panel("One step: 四鋪作", dougong_one_step, toward=TOWARD, frame_on="everything"),
        Panel("Two steps: 五鋪作, 重栱計心", dougong_two_step, toward=TOWARD, frame_on="everything"),
    ],
)
