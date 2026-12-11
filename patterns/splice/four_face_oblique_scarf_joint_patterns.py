# Last checked on kumiki 0.9.14
"""
Four-face oblique scarf joint patterns (Shiho Isuka Tsugi / 四方いすか継ぎ)
"""

__title__ = {"en": "Four-face oblique scarf", "ja": "四方いすか継ぎ"}

from typing import Optional

from kumiki import *

pattern_folders(KUMIKI_PATTERN_FOLDERS)

TIMBER_SIZE = inches(4)
TIMBER_LENGTH = inches(30)

SCARF = kiwari(
    scarf_length=kiwari.length(inches(12), minimum=inches(1)),
)


@pattern('splice/four_face_oblique_scarf_joint', name={"en": "Four-face oblique scarf", "ja": "四方いすか継ぎ"}, kiwari=SCARF)
def create_four_face_oblique_scarf_example(k: Optional[Kiwari] = None, *, position: Optional[V3] = None) -> Frame:
    """Create a four-face oblique scarf (Shiho Isuka Tsugi) between two 4"x4" timbers."""
    k = SCARF.resolve(k)
    if position is None:
        position = create_v3(scalar(0), scalar(0), scalar(0))

    scarf_length = k.length("scarf_length")
    timber1 = create_timber(
        length=TIMBER_LENGTH,
        size=create_v2(TIMBER_SIZE, TIMBER_SIZE),
        bottom_position=position + create_v3(-TIMBER_LENGTH + scarf_length / scalar(2), scalar(0), scalar(0)),
        length_direction=create_v3(scalar(1), scalar(0), scalar(0)),
        width_direction=create_v3(scalar(0), scalar(1), scalar(0)),
        ticket="scarf_timber1",
    )
    timber2 = create_timber(
        length=TIMBER_LENGTH,
        size=create_v2(TIMBER_SIZE, TIMBER_SIZE),
        bottom_position=position + create_v3(-scarf_length / scalar(2), scalar(0), scalar(0)),
        length_direction=create_v3(scalar(1), scalar(0), scalar(0)),
        width_direction=create_v3(scalar(0), scalar(1), scalar(0)),
        ticket="scarf_timber2",
    )

    joint = cut_practice_four_face_oblique_scarf_joint_on_coaxial_matched_timbers(
        arrangement=SpliceJointTimberArrangement(
            timber1=timber1,
            timber2=timber2,
            timber1_end=TimberEnd.TOP,
            timber2_end=TimberEnd.BOTTOM,
        ),
        scarf_length=scarf_length,
        timber1_valley_position_from_timber1_end=scarf_length,
    )

    return Frame.from_joints([joint], name="Four-Face Oblique Scarf Joint")
