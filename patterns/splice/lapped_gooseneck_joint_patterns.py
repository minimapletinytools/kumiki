# Last checked on kumiki 0.9.16
"""
Lapped Gooseneck Joint Patterns (腰掛鎌継ぎ / Koshikake Kama Tsugi)
"""

__title__ = {"en": "Lapped gooseneck splice", "ja": "腰掛鎌継ぎ"}

from typing import Optional
from dataclasses import replace

from kumiki import *
from kumiki.example_shavings import create_canonical_example_splice_joint_timbers

pattern_folders(KUMIKI_PATTERN_FOLDERS)


OPTIONS = kiwari(
    gooseneck_length=kiwari.length(inches(5)),
    gooseneck_small_width=kiwari.length(inches(5, 4)),
    gooseneck_large_width=kiwari.length(inches(5, 2)),
    gooseneck_head_length=kiwari.length(inches(15, 4)),
    lap_length=kiwari.length(inches(5, 2)),
    gooseneck_depth=kiwari.length(inches(5, 2)),
)


def _lapped_gooseneck_splice(k: Kiwari, position: Optional[V3], with_stub_tenon: bool) -> Frame:
    """Build the splice on canonical 4"x4"x16" timbers; the stub tenon is as wide as the neck."""
    arrangement = create_canonical_example_splice_joint_timbers(position=position)
    arrangement = replace(
        arrangement,
        timber1=replace(arrangement.timber1, ticket=TimberTicket("gooseneck_timber")),
        timber2=replace(arrangement.timber2, ticket=TimberTicket("receiving_timber")),
        front_face_on_timber1=TimberLongFace.RIGHT,
    )

    joint = cut_lapped_gooseneck_joint_on_aligned_timbers(
        arrangement=arrangement,
        gooseneck_length=k.length("gooseneck_length"),
        gooseneck_small_width=k.length("gooseneck_small_width"),
        gooseneck_large_width=k.length("gooseneck_large_width"),
        gooseneck_head_length=k.length("gooseneck_head_length"),
        lap_length=k.length("lap_length"),
        gooseneck_depth=k.length("gooseneck_depth"),
        stub_tenons=SpliceLapStubTenonParameters.single_stub_tenon(k.length("gooseneck_small_width")) if with_stub_tenon else None,
    )

    return Frame.from_joints([joint], name="Lapped Gooseneck Splice Joint")


@pattern('splice/lapped_gooseneck_splice_joint/without_stub_tenon',
         name={"en": "Lapped gooseneck splice", "ja": "腰掛鎌継ぎ"}, kiwari=OPTIONS)
def create_simple_gooseneck_example(k: Optional[Kiwari] = None, *, position: Optional[V3] = None) -> Frame:
    """Create a lapped gooseneck splice (Koshikake Kama Tsugi)."""
    return _lapped_gooseneck_splice(OPTIONS.resolve(k), position, with_stub_tenon=False)


@pattern('splice/lapped_gooseneck_splice_joint/with_stub_tenon',
         name={"en": "Lapped gooseneck splice with stub tenon", "ja": "腰掛目違い鎌継ぎ"}, kiwari=OPTIONS)
def create_gooseneck_with_stub_tenon_example(k: Optional[Kiwari] = None, *, position: Optional[V3] = None) -> Frame:
    """Create a lapped gooseneck splice with one stub tenon in the lap (Koshikake Mechigai Kama Tsugi)."""
    return _lapped_gooseneck_splice(OPTIONS.resolve(k), position, with_stub_tenon=True)
