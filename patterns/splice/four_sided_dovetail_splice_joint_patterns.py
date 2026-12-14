# Last checked on kumiki 0.9.17
"""
Four-sided dovetail splice joint patterns (Shiho Ari Tsugi / 四方蟻継ぎ)
"""

__title__ = {"en": "Four-sided dovetail splice", "ja": "四方蟻継ぎ"}

from typing import Optional

from kumiki import *

pattern_folders(KUMIKI_PATTERN_FOLDERS)

TIMBER_SIZE = inches(4)
TIMBER_LENGTH = inches(30)

DOVETAIL = kiwari(
    dovetail_small_width=kiwari.length(inches(1), minimum=inches(1, 4)),
    dovetail_angle=kiwari.angle(atan(scalar(1, 6)), minimum=degrees(1), maximum=degrees(30)),
    dovetail_length=kiwari.length(inches(4), minimum=inches(1)),
)


@pattern('splice/four_sided_dovetail_splice_joint', name={"en": "Four-sided dovetail splice", "ja": "四方蟻継ぎ"}, kiwari=DOVETAIL)
def create_four_sided_dovetail_splice_example(k: Optional[Kiwari] = None, *, position: Optional[V3] = None) -> Frame:
    """Create a four-sided dovetail splice (Shiho Ari Tsugi) between two 4"x4" posts standing end to end."""
    k = DOVETAIL.resolve(k)
    if position is None:
        position = create_v3(scalar(0), scalar(0), scalar(0))

    dovetail_length = k.length("dovetail_length")
    timber1 = create_timber(
        length=TIMBER_LENGTH,
        size=create_v2(TIMBER_SIZE, TIMBER_SIZE),
        bottom_position=position,
        length_direction=create_v3(scalar(0), scalar(0), scalar(1)),
        width_direction=create_v3(scalar(1), scalar(0), scalar(0)),
        ticket="dovetail_timber1",
    )
    timber2 = create_timber(
        length=TIMBER_LENGTH,
        size=create_v2(TIMBER_SIZE, TIMBER_SIZE),
        bottom_position=position + create_v3(scalar(0), scalar(0), TIMBER_LENGTH - dovetail_length),
        length_direction=create_v3(scalar(0), scalar(0), scalar(1)),
        width_direction=create_v3(scalar(1), scalar(0), scalar(0)),
        ticket="dovetail_timber2",
    )

    joint = cut_practice_four_sided_dovetail_splice_joint_on_coaxial_matched_timbers(
        arrangement=SpliceJointTimberArrangement(
            timber1=timber1,
            timber2=timber2,
            timber1_end=TimberEnd.TOP,
            timber2_end=TimberEnd.BOTTOM,
        ),
        dovetail_small_width=k.length("dovetail_small_width"),
        dovetail_angle=k.angle("dovetail_angle"),
        dovetail_length=dovetail_length,
        timber1_shoulder_position_from_timber1_end=dovetail_length,
    )

    return Frame.from_joints([joint], name="Four-Sided Dovetail Splice Joint")
