# Last checked on kumiki 0.9.16
"""
Lapped Dovetail Joint Patterns (腰掛目違い蟻継ぎ / Koshikake Mechigai Ari Tsugi)
"""

__title__ = {"en": "Lapped dovetail splice", "ja": "腰掛蟻継ぎ"}

from typing import Optional
from dataclasses import replace

from kumiki import *
from kumiki.example_shavings import create_canonical_example_splice_joint_timbers

pattern_folders(KUMIKI_PATTERN_FOLDERS)


OPTIONS = kiwari(
    dovetail_small_width=kiwari.length(inches(5, 4)),
    dovetail_angle=kiwari.angle(degrees(14)),
    dovetail_length=kiwari.length(inches(5, 2)),
    lap_length=kiwari.length(inches(5, 2)),
    dovetail_depth=kiwari.length(inches(5, 2)),
)


def _lapped_dovetail_splice(k: Kiwari, position: Optional[V3], with_stub_tenon: bool) -> Frame:
    """Build the splice on canonical 4"x4"x16" timbers; the stub tenon is as wide as the dovetail's narrow end."""
    arrangement = create_canonical_example_splice_joint_timbers(position=position)
    arrangement = replace(
        arrangement,
        timber1=replace(arrangement.timber1, ticket=TimberTicket("dovetail_timber")),
        timber2=replace(arrangement.timber2, ticket=TimberTicket("receiving_timber")),
        front_face_on_timber1=TimberLongFace.RIGHT,
    )

    joint = cut_half_lapped_stub_tenoned_dovetail_joint_on_face_aligned_timbers(
        arrangement=arrangement,
        dovetail_small_width=k.length("dovetail_small_width"),
        dovetail_angle=k.angle("dovetail_angle"),
        dovetail_length=k.length("dovetail_length"),
        lap_length=k.length("lap_length"),
        dovetail_depth=k.length("dovetail_depth"),
        stub_tenons=SpliceLapStubTenonParameters.single_stub_tenon(k.length("dovetail_small_width")) if with_stub_tenon else None,
    )

    return Frame.from_joints([joint], name="Lapped Dovetail Splice Joint")


@pattern('splice/lapped_dovetail_splice_joint/without_stub_tenon',
         name={"en": "Lapped dovetail splice", "ja": "腰掛蟻継ぎ"}, kiwari=OPTIONS)
def create_lapped_dovetail_example(k: Optional[Kiwari] = None, *, position: Optional[V3] = None) -> Frame:
    """Create a lapped dovetail splice (Koshikake Ari Tsugi)."""
    return _lapped_dovetail_splice(OPTIONS.resolve(k), position, with_stub_tenon=False)


@pattern('splice/lapped_dovetail_splice_joint/with_stub_tenon',
         name={"en": "Lapped dovetail splice with stub tenon", "ja": "腰掛目違い蟻継ぎ"}, kiwari=OPTIONS)
def create_lapped_dovetail_with_stub_tenon_example(k: Optional[Kiwari] = None, *, position: Optional[V3] = None) -> Frame:
    """Create a lapped dovetail splice with one stub tenon in the lap (Koshikake Mechigai Ari Tsugi)."""
    return _lapped_dovetail_splice(OPTIONS.resolve(k), position, with_stub_tenon=True)
