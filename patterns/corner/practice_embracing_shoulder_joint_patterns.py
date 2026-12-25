# Last checked on kumiki 0.9.22
"""Hang two aprons on the mitered shoulders of a leg."""

__title__ = {"en": "Embracing shoulder joint (practice)", "ja": "抱肩榫（練習版）"}

from typing import Optional

from kumiki import (
    KUMIKI_PATTERN_FOLDERS, HangingKeyParameters, Joint, Kiwari, create_v2,
    cut_practice_embracing_shoulder_joint_on_face_aligned_timbers, inches, kiwari, pattern, pattern_folders,
)
from kumiki.example_shavings import create_canonical_example_leg_and_apron_tri_corner_timbers

pattern_folders(KUMIKI_PATTERN_FOLDERS)

LAYOUT = kiwari(
    tongue_distance_from_outer_face=kiwari.length(inches(0.25), minimum=inches(0.125), maximum=inches(0.375)),
    tongue_thickness=kiwari.length(inches(0.375), minimum=inches(0.125), maximum=inches(0.5)),
    key_width=kiwari.length(inches(0.5), minimum=inches(0.25), maximum=inches(1)),
    key_depth=kiwari.length(inches(0.375), minimum=inches(0.125), maximum=inches(0.375)),
    leg_tenon_width=kiwari.length(inches(0.75), minimum=inches(0.5), maximum=inches(1)),
    leg_tenon_thickness=kiwari.length(inches(0.375), minimum=inches(0.25), maximum=inches(0.5)),
    leg_long_tenon_length=kiwari.length(inches(1.5), minimum=inches(0.75), maximum=inches(2)),
    leg_short_tenon_length=kiwari.length(inches(0.75), minimum=inches(0.25), maximum=inches(0.75)),
)


@pattern("corner/practice_embracing_shoulder_joint", name={"en": "Embracing shoulder joint (practice)", "ja": "抱肩榫（練習版）"}, kiwari=LAYOUT)
def practice_embracing_shoulder_joint(k: Optional[Kiwari] = None) -> Joint:
    k = LAYOUT.resolve(k)
    return cut_practice_embracing_shoulder_joint_on_face_aligned_timbers(
        create_canonical_example_leg_and_apron_tri_corner_timbers(),
        tongue_distance_from_outer_face=k.length("tongue_distance_from_outer_face"),
        tongue_thickness=k.length("tongue_thickness"),
        key=HangingKeyParameters(width=k.length("key_width"), depth=k.length("key_depth")),
        leg_tenon_size=create_v2(k.length("leg_tenon_width"), k.length("leg_tenon_thickness")),
        leg_long_tenon_length=k.length("leg_long_tenon_length"),
        leg_short_tenon_length=k.length("leg_short_tenon_length"),
    )
