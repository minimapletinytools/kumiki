# Last checked on kumiki 0.9.23
"""A post tenoned through two timbers that cross on top of it."""

__title__ = {"en": "Stacked mortise and tenon joints", "ja": "二重枘"}

from typing import Optional
from kumiki import *
from kumiki.example_shavings import create_canonical_example_cross_cap_joint_timbers

pattern_folders(KUMIKI_PATTERN_FOLDERS)

STACK = dict(
    housing_depth=kiwari.length(inches(2), minimum=inches(0.5), maximum=inches(4)),
    bottom_tenon_width=kiwari.length(inches(3), minimum=inches(2), maximum=inches(4)),
    bottom_tenon_height=kiwari.length(inches(2), minimum=inches(1.5), maximum=inches(2.5)),
    top_tenon_width=kiwari.length(inches(1.5), minimum=inches(1), maximum=inches(1.5)),
    top_tenon_height=kiwari.length(inches(2), minimum=inches(1), maximum=inches(2)),
    bottom_tenon_position=kiwari.point2(create_v2(0, 0)),
    top_tenon_position_relative_to_bottom=kiwari.point2(create_v2(0, 0)),
)
HOUSE_LAP = kiwari(**STACK)
COG_LAP = kiwari(mouth_width=kiwari.length(inches(3.5), minimum=inches(3), maximum=inches(5)), **STACK)


def _tenons(k: Kiwari) -> dict:
    return dict(
        bottom_tenon_width_relative_to_timber1_in_joint=k.length("bottom_tenon_width"),
        bottom_tenon_height_relative_to_timber1_in_joint=k.length("bottom_tenon_height"),
        top_tenon_width_relative_to_timber2_in_joint=k.length("top_tenon_width"),
        top_tenon_height_relative_to_timber2_in_joint=k.length("top_tenon_height"),
        bottom_tenon_position=k.v2("bottom_tenon_position"),
        top_tenon_position_relative_to_bottom_tenon_position=k.v2("top_tenon_position_relative_to_bottom"),
    )


@pattern("mixed/stacked_mortise_and_tenon/house_lap", name={"en": "With a house lap", "ja": "大入れ"}, kiwari=HOUSE_LAP)
def stacked_mortise_and_tenon_with_house_lap(k: Optional[Kiwari] = None) -> Joint:
    """A 6x6 post through a 6x6 beam, which houses a 4x6 beam crossing over it."""
    k = HOUSE_LAP.resolve(k)
    return cut_practice_stacked_mortise_and_tenon_joint_with_house_lap_on_plane_aligned_timbers(
        create_canonical_example_cross_cap_joint_timbers(k.length("housing_depth")), **_tenons(k))


@pattern("mixed/stacked_mortise_and_tenon/cog_lap", name={"en": "With a cog lap", "ja": "渡腮二重枘仕口"}, kiwari=COG_LAP)
def stacked_mortise_and_tenon_with_cog_lap(k: Optional[Kiwari] = None) -> Joint:
    """A 6x6 post through a 6x6 beam, cogged into a 4x6 beam crossing over it."""
    k = COG_LAP.resolve(k)
    return cut_practice_stacked_mortise_and_tenon_joint_with_cog_lap_on_face_aligned_timbers(
        create_canonical_example_cross_cap_joint_timbers(k.length("housing_depth")),
        top_timber_mouth_width=k.length("mouth_width"), **_tenons(k))
