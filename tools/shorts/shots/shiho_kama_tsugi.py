"""The four-sided gooseneck splice sliding apart cornerwise, turning once around, and going back together."""

from patterns import basic_joints_patterns as basic
from tools.shorts.shot import Segment, Shot

SHOT = Shot(
    name="shiho_kama_tsugi",
    build=basic.example_basic_four_sided_gooseneck_splice_joint,
    description="Shiho kama tsugi (四方鎌継ぎ): a splice that shows a gooseneck on all four faces. Two gooseneck bars run across the diagonal of the section, so the timbers slide together cornerwise.",
    segments=[
        Segment(0.5, caption="Shiho kama tsugi 四方鎌継ぎ"),
        Segment(2, assembly=1, ease="linear"),
        Segment(5, azimuth=360),
        Segment(2, assembly=0, ease="linear"),
        Segment(1),
    ],
)
