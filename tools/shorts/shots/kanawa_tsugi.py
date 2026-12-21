"""The kanawa tsugi coming apart, turning once around, and going back together."""

from tools.render_joint_docs import offset_scarf_example
from tools.shorts.shot import Segment, Shot

ABOUT = ("The kanawa tsugi joint is a super strong general purpose splice joint often found on longer horizontal "
         "members in Japanese carpentry. It resists loads in all directions but is strongest when placed so that "
         "the scarf cut is horizontal.")

SHOT = Shot(
    title="Kanawa tsugi 金輪継ぎ",
    name="kanawa_tsugi",
    build=offset_scarf_example,
    description=ABOUT,
    segments=[
        Segment(0.5),
        Segment(2.3, assembly=1, ease="linear"),
        Segment(5, azimuth=360),
        Segment(2.3, assembly=0, ease="linear"),
        Segment(1.5),
    ],
)
