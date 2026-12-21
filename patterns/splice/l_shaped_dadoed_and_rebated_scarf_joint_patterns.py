# Last checked on kumiki 0.9.17
"""
L-shaped dadoed and rebated scarf joint patterns (Hakosen Tsugi / 箱栓継ぎ)
"""

__title__ = {"en": "L-shaped dadoed and rebated scarf", "ja": "箱栓継ぎ"}

from typing import Optional

from kumiki import *

pattern_folders(KUMIKI_PATTERN_FOLDERS)

TIMBER_SIZE = inches(4)
TIMBER_LENGTH = inches(48)

SCARF = kiwari(
    length=kiwari.length(inches(10), minimum=inches(4), about="Shoulder to shoulder"),
    shoulder_depth=kiwari.length(inches(5, 8), minimum=inches(1, 4)),
    dado_depth=kiwari.length(inches(1, 2), minimum=inches(1, 4)),
    front_wall=kiwari.length(inches(4, 3), minimum=inches(3, 4), about="Thickness of the L below the tongue"),
    top_wall=kiwari.length(inches(4, 3), minimum=inches(3, 4), about="Thickness of the L behind the tongue"),
)


@pattern('splice/L_shaped_dadoed_and_rebated_scarf_joint', name={"en": "L-shaped dadoed and rebated scarf", "ja": "箱栓継ぎ"}, kiwari=SCARF)
def create_L_shaped_dadoed_and_rebated_scarf_example(k: Optional[Kiwari] = None, *, position: Optional[V3] = None) -> Frame:
    """
    Create an L-shaped dadoed and rebated scarf joint (Hakosen Tsugi) between two 4"x4"x4' beams,
    its scarfs showing on the front face and the top face.
    """
    k = SCARF.resolve(k)
    if position is None:
        position = create_v3(scalar(0), scalar(0), scalar(0))

    overlap = k.length("length") / scalar(2) + k.length("dado_depth")
    timber1 = create_timber(
        length=TIMBER_LENGTH,
        size=create_v2(TIMBER_SIZE, TIMBER_SIZE),
        bottom_position=position + create_v3(-TIMBER_LENGTH + overlap, scalar(0), scalar(0)),
        length_direction=create_v3(scalar(1), scalar(0), scalar(0)),
        width_direction=create_v3(scalar(0), scalar(1), scalar(0)),
        ticket="scarf_timber1",
    )
    timber2 = create_timber(
        length=TIMBER_LENGTH,
        size=create_v2(TIMBER_SIZE, TIMBER_SIZE),
        bottom_position=position + create_v3(-overlap, scalar(0), scalar(0)),
        length_direction=create_v3(scalar(1), scalar(0), scalar(0)),
        width_direction=create_v3(scalar(0), scalar(1), scalar(0)),
        ticket="scarf_timber2",
    )

    joint = cut_practice_hakosen_tsugi_on_coaxial_matched_square_timbers(
        arrangement=SpliceJointTimberArrangement(
            timber1=timber1,
            timber2=timber2,
            timber1_end=TimberEnd.TOP,
            timber2_end=TimberEnd.BOTTOM,
            front_face_on_timber1=TimberLongFace.LEFT,
            top_face_on_timber1=TimberLongFace.FRONT,
        ),
        scarf_length=k.length("length"),
        rebated_shoulder_depth=k.length("shoulder_depth"),
        front_face_joint_centerline_lateral_distance_from_outer_face=k.length("front_wall"),
        top_face_joint_centerline_lateral_distance_from_outer_face=k.length("top_wall"),
        dado_depth=k.length("dado_depth"),
        joint_center_relative_to_timber1_end=overlap,
    )

    return Frame.from_joints([joint], name="L-Shaped Dadoed and Rebated Scarf Joint")
