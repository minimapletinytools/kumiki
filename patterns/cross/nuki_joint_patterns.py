# Last checked on kumiki 0.9.12
"""A nuki (rail) wedged into a through mortise in a post."""

__title__ = {"en": "Nuki joint", "ja": "貫"}

from typing import Optional
from kumiki import *

pattern_folders(KUMIKI_PATTERN_FOLDERS)

NUKI = kiwari(
    wedge_style=kiwari.choice(NukiWedgeStyle, NukiWedgeStyle.DOUBLE_OVERLAP),
    wedge_small_width=kiwari.length(inches(3, 8), minimum=inches(1, 8), maximum=inches(1)),
    wedge_angle=kiwari.angle(degrees(5), minimum=degrees(1), maximum=degrees(15)),
    wedge_front_stickout=kiwari.length(inches(1, 2), minimum=0, maximum=inches(2)),
    wedge_back_stickout=kiwari.length(inches(1), minimum=0, maximum=inches(3)),
    notch_depth=kiwari.length(inches(3, 8), minimum=0, maximum=inches(3, 8)),
    notch_width=kiwari.length(inches(3), minimum=inches(1), maximum=inches(5)),
    crossing_angle=kiwari.angle(degrees(90), minimum=degrees(60), maximum=degrees(120)),
)


@pattern("cross/nuki_joint", name={"en": "Nuki joint", "ja": "貫"}, kiwari=NUKI)
def nuki_joint(k: Optional[Kiwari] = None) -> Joint:
    k = NUKI.resolve(k)
    post_length = inches(30)
    nuki_length = inches(30)
    post = create_timber(length=post_length, size=create_v2(inches(5), inches(5)),
        bottom_position=create_v3(0, 0, 0),
        length_direction=create_v3(0, 0, 1), width_direction=create_v3(1, 0, 0), ticket="post")
    crossing_angle = k.angle("crossing_angle")
    nuki_direction = create_v3(sin(crossing_angle), 0, cos(crossing_angle))
    nuki = create_timber(length=nuki_length, size=create_v2(inches(3, 2), inches(4)),
        bottom_position=create_v3(0, 0, post_length / 2) - nuki_direction * (nuki_length / 2),
        length_direction=nuki_direction, width_direction=create_v3(0, 1, 0), ticket="nuki")
    return cut_practice_nuki_joint_on_plane_aligned_timbers(
        CrossJointTimberArrangement(timber1=post, timber2=nuki),
        NukiWedgeParameters(
            wedge_small_width=k.length("wedge_small_width"),
            wedge_angle=k.angle("wedge_angle"),
            wedge_style=k.choice("wedge_style", NukiWedgeStyle),
            wedge_front_stickout=k.length("wedge_front_stickout"),
            wedge_back_stickout=k.length("wedge_back_stickout"),
        ),
        notch_depth=k.length("notch_depth"),
        notch_width=k.length("notch_width"),
    )
