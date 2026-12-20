"""The diagonal gooseneck splice sliding apart cornerwise, turning once around, and going back together."""

from patterns import basic_joints_patterns as basic
from tools.shorts.shot import Segment, Shot

SHOT = Shot(
    name="sumi_niho_kama_tsugi",
    build=basic.example_basic_diagonal_gooseneck_splice_joint,
    # The lap is long: a short gap leaves the two looking joined.
    gap=2.0,
    description="Sumi niho kama tsugi (隅二方鎌継ぎ): a splice with one gooseneck running through the timber from long edge to long edge, so the timbers slide together cornerwise.",
    segments=[
        Segment(0.5, caption="Sumi niho kama tsugi 隅二方鎌継ぎ"),
        Segment(2, assembly=1, ease="linear"),
        Segment(5, azimuth=360),
        Segment(2, assembly=0, ease="linear"),
        Segment(1),
    ],
)
