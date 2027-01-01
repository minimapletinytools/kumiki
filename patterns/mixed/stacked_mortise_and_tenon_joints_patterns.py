# Last checked on kumiki 0.9.23
"""A post tenoned through two timbers that cross on top of it."""

__title__ = {"en": "Stacked mortise and tenon joints", "ja": "重ね枘"}

from typing import Optional
from kumiki import *

pattern_folders(KUMIKI_PATTERN_FOLDERS)

HOUSE_LAP = kiwari(
    housing_depth=kiwari.length(inches(2), minimum=inches(0.5), maximum=inches(4)),
    bottom_tenon_width=kiwari.length(inches(3), minimum=inches(2), maximum=inches(4)),
    bottom_tenon_height=kiwari.length(inches(2), minimum=inches(1.5), maximum=inches(3)),
    top_tenon_width=kiwari.length(inches(2), minimum=inches(1), maximum=inches(2)),
    top_tenon_height=kiwari.length(inches(1.5), minimum=inches(1), maximum=inches(1.5)),
)


@pattern("mixed/stacked_mortise_and_tenon/house_lap", name={"en": "With a house lap", "ja": "大入れ"}, kiwari=HOUSE_LAP)
def stacked_mortise_and_tenon_with_house_lap(k: Optional[Kiwari] = None) -> Joint:
    """A 6x6 post through a 6x6 beam, which houses a 4x6 beam crossing over it."""
    k = HOUSE_LAP.resolve(k)
    up = create_v3(0, 0, 1)
    length = inches(30)
    post = create_timber(
        length=length, size=create_v2(inches(6), inches(6)),
        bottom_position=create_v3(0, 0, -length),
        length_direction=up, width_direction=create_v3(1, 0, 0), ticket="post")
    bottom = create_timber(
        length=length, size=create_v2(inches(6), inches(6)),
        bottom_position=create_v3(-length / 2, 0, inches(3)),
        length_direction=create_v3(1, 0, 0), width_direction=up, ticket="bottom_beam")
    top = create_timber(
        length=length, size=create_v2(inches(6), inches(4)),
        bottom_position=create_v3(0, -length / 2, inches(9) - k.length("housing_depth")),
        length_direction=create_v3(0, 1, 0), width_direction=up, ticket="top_beam")
    return cut_practice_stacked_mortise_and_tenon_joint_with_house_lap_on_plane_aligned_timbers(
        CrossCapJointTimberArrangement(
            post_timber=post, post_timber_end=TimberEnd.TOP, cross_timber_1=bottom, cross_timber_2=top),
        bottom_tenon_width_relative_to_joint=k.length("bottom_tenon_width"),
        bottom_tenon_height_relative_to_joint=k.length("bottom_tenon_height"),
        top_tenon_width_relative_to_joint=k.length("top_tenon_width"),
        top_tenon_height_relative_to_joint=k.length("top_tenon_height"))
