# Last checked on kumiki 0.9.20
"""Hammerhead and gooseneck corners."""

__title__ = {"en": "Hammerhead and gooseneck corner joints", "ja": "木口蟻と鎌枘組み"}

from typing import Optional
from kumiki import *
from kumiki.example_shavings import create_canonical_example_right_angle_corner_joint_timbers

pattern_folders(KUMIKI_PATTERN_FOLDERS)

HAMMERHEAD = kiwari(
    hammer_large_width=kiwari.length(inches(2), minimum=inches(1, 2)),
    hammer_small_width=kiwari.length(inches(1), minimum=inches(1, 4)),
    hammer_head_length=kiwari.length(inches(3, 2), minimum=inches(1, 4)),
    hammer_total_length=kiwari.length(inches(5, 2), minimum=inches(1, 2)),
    lateral_offset=kiwari.length(inches(0)),
)
GOOSENECK = kiwari(
    gooseneck_length=kiwari.length(inches(5, 2), minimum=inches(1, 2)),
    gooseneck_small_width=kiwari.length(inches(1), minimum=inches(1, 4)),
    gooseneck_large_width=kiwari.length(inches(2), minimum=inches(1, 2)),
    gooseneck_head_length=kiwari.length(inches(5, 4), minimum=inches(1, 4)),
    lateral_offset=kiwari.length(inches(0)),
)
SHORT = kiwari(hammer_depth=kiwari.length(inches(3), minimum=inches(1, 2)))
PAIR = kiwari(first_distance=kiwari.length(inches(1)), spacing=kiwari.length(inches(2)))


@pattern("corner/hammerhead_corner_joint/single", name={"en": "Hammerhead corner", "ja": "木口蟻"}, kiwari=HAMMERHEAD)
def hammerhead(k: Optional[Kiwari] = None) -> Joint:
    k = HAMMERHEAD.resolve(k)
    return cut_practice_single_hammerhead_corner_joint(
        create_canonical_example_right_angle_corner_joint_timbers(),
        SingleHammerheadSizeParameter(
            hammer_large_width=k.length("hammer_large_width"), hammer_small_width=k.length("hammer_small_width"),
            hammer_head_length=k.length("hammer_head_length"),
            hammer_total_length=k.length("hammer_total_length")),
        lateral_offset=k.length("lateral_offset"))


@pattern("corner/hammerhead_corner_joint/short", name={"en": "Short hammerhead", "ja": "短い木口蟻"}, kiwari=SHORT)
def hammerhead_short(k: Optional[Kiwari] = None) -> Joint:
    """A hammerhead that stops short of the inside of the corner."""
    k = SHORT.resolve(k)
    return cut_practice_single_hammerhead_corner_joint(
        create_canonical_example_right_angle_corner_joint_timbers(),
        SingleHammerheadSizeParameter(
            hammer_large_width=inches(2), hammer_small_width=inches(1), hammer_head_length=inches(3, 2),
            hammer_total_length=inches(5, 2), hammer_depth=k.length("hammer_depth")))


@pattern("corner/hammerhead_corner_joint/pair", name={"en": "Two hammerheads", "ja": "二枚の木口蟻"}, kiwari=PAIR)
def hammerhead_pair(k: Optional[Kiwari] = None) -> Joint:
    k = PAIR.resolve(k)
    return cut_practice_hammerhead_corner_joint(
        create_canonical_example_right_angle_corner_joint_timbers(),
        distances=[k.length("first_distance"), k.length("spacing")],
        hammerheads=[SingleHammerheadSizeParameter(
            hammer_large_width=inches(5, 4), hammer_small_width=inches(1, 2), hammer_head_length=inches(1),
            hammer_total_length=inches(5, 2))] * 2)


@pattern("corner/gooseneck_corner_joint/single", name={"en": "Gooseneck corner", "ja": "鎌枘組み"}, kiwari=GOOSENECK)
def gooseneck(k: Optional[Kiwari] = None) -> Joint:
    k = GOOSENECK.resolve(k)
    return cut_practice_single_gooseneck_corner_joint(
        create_canonical_example_right_angle_corner_joint_timbers(),
        SingleGooseneckSizeParameter(
            gooseneck_length=k.length("gooseneck_length"),
            gooseneck_small_width=k.length("gooseneck_small_width"),
            gooseneck_large_width=k.length("gooseneck_large_width"),
            gooseneck_head_length=k.length("gooseneck_head_length")),
        lateral_offset=k.length("lateral_offset"))


@pattern("corner/gooseneck_corner_joint/pair", name={"en": "Two goosenecks", "ja": "二枚の鎌枘組み"}, kiwari=PAIR)
def gooseneck_pair(k: Optional[Kiwari] = None) -> Joint:
    k = PAIR.resolve(k)
    return cut_practice_gooseneck_corner_joint(
        create_canonical_example_right_angle_corner_joint_timbers(),
        distances=[k.length("first_distance"), k.length("spacing")],
        goosenecks=[SingleGooseneckSizeParameter(
            gooseneck_length=inches(5, 2), gooseneck_small_width=inches(1, 2), gooseneck_large_width=inches(5, 4),
            gooseneck_head_length=inches(1))] * 2)
