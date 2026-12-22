# Last checked on kumiki 0.9.16
"""
Blind dadoed and rebated scarf joint patterns (Kakushi Kanawa Tsugi / 隠し金輪継ぎ)
"""

__title__ = {"en": "Blind dadoed and rebated scarf", "ja": "隠し金輪継ぎ"}

from typing import Optional

from kumiki import *

pattern_folders(KUMIKI_PATTERN_FOLDERS)

TIMBER_WIDTH = inches(7, 2)
TIMBER_HEIGHT = inches(11, 2)
TIMBER_LENGTH = inches(48)

SCARF = kiwari(
    length=kiwari.length(inches(22), minimum=inches(4), about="Shoulder to shoulder"),
    shoulder_depth=kiwari.length(inches(1), minimum=inches(1, 4)),
    dado_depth=kiwari.length(inches(1), minimum=inches(1, 4)),
    middle_cut_offset=kiwari.length(inches(0), about="From the centerline, positive away from the front face"),
)


@pattern('splice/blind_dadoed_and_rebated_scarf_joint', name={"en": "Blind dadoed and rebated scarf", "ja": "隠し金輪継ぎ"}, kiwari=SCARF)
def create_blind_dadoed_and_rebated_scarf_example(k: Optional[Kiwari] = None, *, position: Optional[V3] = None) -> Frame:
    """
    Create a blind dadoed and rebated scarf joint (Kakushi Kanawa Tsugi) between two 3.5"x5.5"x4' beams,
    its scarf showing on the 5.5" front face and the 3.5" top face.
    """
    k = SCARF.resolve(k)
    if position is None:
        position = create_v3(scalar(0), scalar(0), scalar(0))

    overlap = k.length("length") / scalar(2) + k.length("dado_depth")
    timber1 = create_timber(
        length=TIMBER_LENGTH,
        size=create_v2(TIMBER_WIDTH, TIMBER_HEIGHT),
        bottom_position=position + create_v3(-TIMBER_LENGTH + overlap, scalar(0), scalar(0)),
        length_direction=create_v3(scalar(1), scalar(0), scalar(0)),
        width_direction=create_v3(scalar(0), scalar(1), scalar(0)),
        ticket="scarf_timber1",
    )
    timber2 = create_timber(
        length=TIMBER_LENGTH,
        size=create_v2(TIMBER_WIDTH, TIMBER_HEIGHT),
        bottom_position=position + create_v3(-overlap, scalar(0), scalar(0)),
        length_direction=create_v3(scalar(1), scalar(0), scalar(0)),
        width_direction=create_v3(scalar(0), scalar(1), scalar(0)),
        ticket="scarf_timber2",
    )

    joint = cut_practice_blind_dadoed_and_rebated_scarf_joint_on_parallel_and_face_aligned_timbers(
        arrangement=SpliceJointTimberArrangement(
            timber1=timber1,
            timber2=timber2,
            timber1_end=TimberEnd.TOP,
            timber2_end=TimberEnd.BOTTOM,
            front_face_on_timber1=TimberLongFace.LEFT,
            top_face_on_timber1=TimberLongFace.FRONT,
        ),
        rebated_shoulder_depth=k.length("shoulder_depth"),
        scarf_length=k.length("length"),
        dado_depth=k.length("dado_depth"),
        joint_center_relative_to_timber1_end=overlap,
        top_side_middle_cut_lateral_offset=k.length("middle_cut_offset"),
    )

    return Frame.from_joints([joint], name="Blind Dadoed and Rebated Scarf Joint")
