# Last checked on kumiki 0.9.14
"""
Diagonal keyed splice joint with blind stub tenons
"""

__title__ = {"en": "Diagonal keyed splice", "ja": "対角の鍵付き継ぎ"}

from typing import Optional

from kumiki import *

pattern_folders(KUMIKI_PATTERN_FOLDERS)

TIMBER_SIZE = inches(4)
TIMBER_LENGTH = inches(36)

SPLICE = kiwari(
    lap_length=kiwari.length(inches(12), minimum=inches(4)),
    key_length=kiwari.length(inches(1), minimum=inches(1, 4)),
    key_thickness=kiwari.length(inches(1, 2), minimum=inches(1, 8)),
    key_stickout=kiwari.length(inches(0), minimum=inches(0)),
    tenon_width=kiwari.length(inches(1, 2), minimum=inches(1, 8)),
    tenon_depth=kiwari.length(inches(1), minimum=inches(1, 8)),
    tenon_inset=kiwari.length(inches(1, 2), minimum=inches(0)),
)


@pattern('splice/diagonal_keyed_splice_joint', name={"en": "Diagonal keyed splice", "ja": "対角の鍵付き継ぎ"}, kiwari=SPLICE)
def create_diagonal_keyed_splice_example(k: Optional[Kiwari] = None, *, position: Optional[V3] = None) -> Frame:
    """Create a diagonal keyed splice with blind stub tenons between two 4"x4" timbers."""
    k = SPLICE.resolve(k)
    if position is None:
        position = create_v3(scalar(0), scalar(0), scalar(0))

    overlap = k.length("lap_length") + inches(4)
    timber1 = create_timber(
        length=TIMBER_LENGTH,
        size=create_v2(TIMBER_SIZE, TIMBER_SIZE),
        bottom_position=position + create_v3(-TIMBER_LENGTH + overlap / scalar(2), scalar(0), scalar(0)),
        length_direction=create_v3(scalar(1), scalar(0), scalar(0)),
        width_direction=create_v3(scalar(0), scalar(1), scalar(0)),
        ticket="splice_timber1",
    )
    timber2 = create_timber(
        length=TIMBER_LENGTH,
        size=create_v2(TIMBER_SIZE, TIMBER_SIZE),
        bottom_position=position + create_v3(-overlap / scalar(2), scalar(0), scalar(0)),
        length_direction=create_v3(scalar(1), scalar(0), scalar(0)),
        width_direction=create_v3(scalar(0), scalar(1), scalar(0)),
        ticket="splice_timber2",
    )

    joint = cut_practice_blind_stub_tenoned_diagonal_keyed_splice_joint_on_aligned_timbers(
        arrangement=SpliceJointTimberArrangement(
            timber1=timber1,
            timber2=timber2,
            timber1_end=TimberEnd.TOP,
            timber2_end=TimberEnd.BOTTOM,
            front_face_on_timber1=TimberLongFace.FRONT,
            top_face_on_timber1=TimberLongFace.LEFT,
        ),
        lap_length=k.length("lap_length"),
        key_size=create_v2(k.length("key_length"), k.length("key_thickness")),
        stub_tenon_width=k.length("tenon_width"),
        stub_tenon_depth=k.length("tenon_depth"),
        stub_tenon_distance_from_timber_1_faces=k.length("tenon_inset"),
        key_symmetric_stickout=k.length("key_stickout"),
        # Timber1's tenon tip at its end.
        joint_center_relative_to_timber1_end=k.length("lap_length") / 2 + k.length("tenon_depth"),
    )

    return Frame.from_joints([joint], name="Diagonal Keyed Splice Joint")
