# Last checked on kumiki 0.9.0
"""Splice lap proportions and shoulder placement."""

__title__ = {"en": "Splice half-lap", "ja": "相欠き継ぎ"}

from typing import Optional
from kumiki import *
from kumiki.example_shavings import create_canonical_example_splice_joint_timbers

pattern_folders(KUMIKI_PATTERN_FOLDERS)

LAP = kiwari(
    length=kiwari.length(inches(12), minimum=inches(1)),
    joint_center=kiwari.length(inches(0)),
    depth=kiwari.length(inches(2), minimum=inches(1, 4)),
)


@pattern("splice/plain_splice_lap_joint", name={"en": "Splice half-lap", "ja": "相欠き継ぎ"}, kiwari=LAP)
def plain_splice_lap_joint_pattern(k: Optional[Kiwari] = None) -> Joint:
    k = LAP.resolve(k)
    return cut_plain_splice_lap_joint_on_aligned_timbers(
        create_canonical_example_splice_joint_timbers(),
        lap_length=k.length("length"),
        joint_center_relative_to_timber1_end=k.length("joint_center"),
        lap_depth=k.length("depth"))
