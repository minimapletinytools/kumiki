# Last checked on kumiki 0.9.14
"""
Double-faced halved, rebated and oblique scarf joint patterns (Isuka Tsugi / いすか継ぎ)
"""

__title__ = {"en": "Double-faced halved oblique scarf", "ja": "いすか継ぎ"}

from typing import Optional

from kumiki import *

pattern_folders(KUMIKI_PATTERN_FOLDERS)

BOARD_THICKNESS = inches(2)
BOARD_WIDTH = inches(6)
TIMBER_LENGTH = inches(30)

SCARF = kiwari(
    scarf_length=kiwari.length(inches(12), minimum=inches(1)),
)


@pattern('splice/double_faced_halved_oblique_scarf_joint', name={"en": "Double-faced halved oblique scarf", "ja": "いすか継ぎ"}, kiwari=SCARF)
def create_double_faced_halved_oblique_scarf_example(k: Optional[Kiwari] = None, *, position: Optional[V3] = None) -> Frame:
    """Create a double-faced halved, rebated and oblique scarf (Isuka Tsugi) between two 2"x6" boards lying flat."""
    k = SCARF.resolve(k)
    if position is None:
        position = create_v3(scalar(0), scalar(0), scalar(0))

    scarf_length = k.length("scarf_length")
    timber1 = create_timber(
        length=TIMBER_LENGTH,
        size=create_v2(BOARD_WIDTH, BOARD_THICKNESS),
        bottom_position=position + create_v3(-TIMBER_LENGTH + scarf_length / scalar(2), scalar(0), scalar(0)),
        length_direction=create_v3(scalar(1), scalar(0), scalar(0)),
        width_direction=create_v3(scalar(0), scalar(1), scalar(0)),
        ticket="scarf_timber1",
    )
    timber2 = create_timber(
        length=TIMBER_LENGTH,
        size=create_v2(BOARD_WIDTH, BOARD_THICKNESS),
        bottom_position=position + create_v3(-scarf_length / scalar(2), scalar(0), scalar(0)),
        length_direction=create_v3(scalar(1), scalar(0), scalar(0)),
        width_direction=create_v3(scalar(0), scalar(1), scalar(0)),
        ticket="scarf_timber2",
    )

    joint = cut_practice_double_faced_halved_rebated_and_oblique_scarf_joint_on_coaxial_matched_timbers(
        arrangement=SpliceJointTimberArrangement(
            timber1=timber1,
            timber2=timber2,
            timber1_end=TimberEnd.TOP,
            timber2_end=TimberEnd.BOTTOM,
            # The diagonals show on the broad face on top; the upper half's tip is at the +Y edge.
            front_face_on_timber1=TimberLongFace.FRONT,
            top_face_on_timber1=TimberLongFace.RIGHT,
        ),
        scarf_length=scarf_length,
        timber1_valley_position_from_timber1_end=scarf_length,
    )

    return Frame.from_joints([joint], name="Double-Faced Halved Oblique Scarf Joint")
