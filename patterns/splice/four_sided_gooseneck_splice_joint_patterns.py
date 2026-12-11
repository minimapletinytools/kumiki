# Last checked on kumiki 0.9.16
"""
Four-sided gooseneck splice joint patterns (Shiho Kama Tsugi / 四方鎌継ぎ)
"""

__title__ = {"en": "Four-sided gooseneck splice", "ja": "四方鎌継ぎ"}

from typing import Optional

from kumiki import *

pattern_folders(KUMIKI_PATTERN_FOLDERS)

TIMBER_SIZE = inches(4)
TIMBER_LENGTH = inches(30)

GOOSENECK = kiwari(
    gooseneck_length=kiwari.length(inches(8), minimum=inches(2)),
    gooseneck_small_width=kiwari.length(inches(1), minimum=inches(1, 4)),
    gooseneck_large_width=kiwari.length(inches(2), minimum=inches(1, 2)),
    gooseneck_head_length=kiwari.length(inches(3), minimum=inches(1, 2)),
    stub_depth=kiwari.length(inches(0), minimum=inches(0)),
    stub_width=kiwari.length(inches(0), minimum=inches(0)),
)


@pattern('splice/four_sided_gooseneck_splice_joint', name={"en": "Four-sided gooseneck splice", "ja": "四方鎌継ぎ"}, kiwari=GOOSENECK)
def create_four_sided_gooseneck_splice_example(k: Optional[Kiwari] = None, *, position: Optional[V3] = None) -> Frame:
    """Create a four-sided gooseneck splice (Shiho Kama Tsugi) between two 4"x4" posts; set the stub sizes to add stubs."""
    k = GOOSENECK.resolve(k)
    if position is None:
        position = create_v3(scalar(0), scalar(0), scalar(0))

    gooseneck_length = k.length("gooseneck_length")
    timber1 = create_timber(
        length=TIMBER_LENGTH,
        size=create_v2(TIMBER_SIZE, TIMBER_SIZE),
        bottom_position=position,
        length_direction=create_v3(scalar(0), scalar(0), scalar(1)),
        width_direction=create_v3(scalar(1), scalar(0), scalar(0)),
        ticket="gooseneck_timber1",
    )
    timber2 = create_timber(
        length=TIMBER_LENGTH,
        size=create_v2(TIMBER_SIZE, TIMBER_SIZE),
        bottom_position=position + create_v3(scalar(0), scalar(0), TIMBER_LENGTH - gooseneck_length),
        length_direction=create_v3(scalar(0), scalar(0), scalar(1)),
        width_direction=create_v3(scalar(1), scalar(0), scalar(0)),
        ticket="gooseneck_timber2",
    )

    joint = cut_practice_four_sided_gooseneck_with_stubs_splice_joint_on_coaxial_matched_timbers(
        arrangement=SpliceJointTimberArrangement(
            timber1=timber1,
            timber2=timber2,
            timber1_end=TimberEnd.TOP,
            timber2_end=TimberEnd.BOTTOM,
        ),
        gooseneck_length=gooseneck_length,
        timber1_shoulder_position_from_timber1_end=gooseneck_length,
        gooseneck_small_width=k.length("gooseneck_small_width"),
        gooseneck_large_width=k.length("gooseneck_large_width"),
        gooseneck_head_length=k.length("gooseneck_head_length"),
        stub_depth=k.length("stub_depth"),
        stub_width=k.length("stub_width"),
    )

    return Frame.from_joints([joint], name="Four-Sided Gooseneck Splice Joint")
