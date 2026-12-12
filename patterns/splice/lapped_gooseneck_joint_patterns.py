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
    gooseneck_length=kiwari.length(inches(6)),
    gooseneck_small_width=kiwari.length(inches(1)),
    gooseneck_large_width=kiwari.length(inches(3)),
    gooseneck_head_length=kiwari.length(inches(2)),
    lap_length=kiwari.length(inches(3)),
    gooseneck_depth=kiwari.length(inches(2)),
    stub_tenon_count=kiwari.count(0, minimum=0, about="Stub tenons in the lap (koshikake mechigai kama tsugi); 0 for none"),
    stub_tenon_width=kiwari.length(inches(1), minimum=inches(1, 4)),
    stub_tenon_spacing=kiwari.length(inches(3, 2), minimum=inches(1, 4), about="Center to center, when there is more than one"),
)


def stub_tenons(k: Kiwari) -> Optional[SpliceLapStubTenonParameters]:
    """Return the stub tenons the kiwari asks for, or None for none."""
    count = k.count("stub_tenon_count")
    if count == 0:
        return None
    return SpliceLapStubTenonParameters.multi_stub_tenon(k.length("stub_tenon_width"), count, k.length("stub_tenon_spacing"))


UNEVEN_STUBS = kiwari(
    narrow_stub_position=kiwari.length(-inches(5, 4), about="From the centerline"),
    narrow_stub_width=kiwari.length(inches(1, 2), minimum=inches(1, 4)),
    wide_stub_position=kiwari.length(inches(1, 2), about="From the centerline"),
    wide_stub_width=kiwari.length(inches(1), minimum=inches(1, 4)),
)


@pattern('splice/lapped_gooseneck_splice_joint', name={"en": "Lapped gooseneck splice", "ja": "腰掛鎌継ぎ"}, kiwari=OPTIONS)
def create_simple_gooseneck_example(k: Optional[Kiwari] = None, *, position: Optional[V3]=None) -> Frame:
    """
    Create a gooseneck splice joint example using canonical 4"x5"x4' timbers.
    """
    k = OPTIONS.resolve(k)
    return gooseneck_frame(k, stub_tenons(k), position)


@pattern('splice/lapped_gooseneck_splice_joint_with_uneven_stub_tenons',
         name={"en": "Lapped gooseneck splice, uneven stub tenons", "ja": "腰掛目違い鎌継ぎ"}, kiwari=UNEVEN_STUBS)
def create_gooseneck_with_uneven_stub_tenons_example(k: Optional[Kiwari] = None, *, position: Optional[V3] = None) -> Frame:
    """Create the gooseneck with a narrow and a wide stub tenon, both off center."""
    k = UNEVEN_STUBS.resolve(k)
    stubs = SpliceLapStubTenonParameters([(k.length("narrow_stub_position"), k.length("narrow_stub_width")),
                                          (k.length("wide_stub_position"), k.length("wide_stub_width"))])
    return gooseneck_frame(OPTIONS.resolve(None), stubs, position)


def gooseneck_frame(k: Kiwari, stubs: Optional[SpliceLapStubTenonParameters], position: Optional[V3]) -> Frame:
    """Cut the gooseneck with `k`'s proportions and the given stub tenons."""
    arrangement = create_canonical_example_splice_joint_timbers(position=position)

    gooseneck_timber = replace(arrangement.timber1, ticket=TimberTicket("gooseneck_timber"))
    receiving_timber = replace(arrangement.timber2, ticket=TimberTicket("receiving_timber"))
    arrangement = replace(
        arrangement,
        timber1=gooseneck_timber,
        timber2=receiving_timber,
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
        stub_tenons=stubs,
    )

    frame = Frame.from_joints(
        [joint],
        name="Lapped Gooseneck Splice Joint"
    )

    return frame
