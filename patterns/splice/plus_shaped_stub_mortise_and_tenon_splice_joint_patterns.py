# Last checked on kumiki 0.9.17
"""
Plus-shaped stub mortise and tenon splice joint patterns (Mechigai Tsugi / 目違い継ぎ)
"""

__title__ = {"en": "Plus-shaped stub tenon splice", "ja": "目違い継ぎ"}

from typing import Optional

from kumiki import *

pattern_folders(KUMIKI_PATTERN_FOLDERS)

TIMBER_SIZE = inches(4)
TIMBER_LENGTH = inches(30)

PLUS = kiwari(
    depth=kiwari.length(inches(2), minimum=inches(1, 4)),
    front_side_stub_width=kiwari.length(inches(4, 3), minimum=inches(1, 4), maximum=inches(3)),
    top_side_stub_width=kiwari.length(inches(4, 3), minimum=inches(1, 4), maximum=inches(3)),
    plus_front_offset=kiwari.length(inches(0), minimum=-inches(1, 4), maximum=inches(1, 4)),
    plus_top_offset=kiwari.length(inches(0), minimum=-inches(1, 4), maximum=inches(1, 4)),
)


@pattern('splice/plus_shaped_stub_mortise_and_tenon_splice_joint', name={"en": "Plus-shaped stub tenon splice", "ja": "目違い継ぎ"}, kiwari=PLUS)
def create_plus_shaped_stub_mortise_and_tenon_splice_example(k: Optional[Kiwari] = None, *, position: Optional[V3] = None) -> Frame:
    """Create a plus-shaped stub tenon splice (Mechigai Tsugi) between two 4"x4" posts standing end to end."""
    k = PLUS.resolve(k)
    if position is None:
        position = create_v3(scalar(0), scalar(0), scalar(0))

    depth = k.length("depth")
    timber1 = create_timber(
        length=TIMBER_LENGTH,
        size=create_v2(TIMBER_SIZE, TIMBER_SIZE),
        bottom_position=position,
        length_direction=create_v3(scalar(0), scalar(0), scalar(1)),
        width_direction=create_v3(scalar(1), scalar(0), scalar(0)),
        ticket="tenon_timber1",
    )
    timber2 = create_timber(
        length=TIMBER_LENGTH,
        size=create_v2(TIMBER_SIZE, TIMBER_SIZE),
        bottom_position=position + create_v3(scalar(0), scalar(0), TIMBER_LENGTH - depth),
        length_direction=create_v3(scalar(0), scalar(0), scalar(1)),
        width_direction=create_v3(scalar(1), scalar(0), scalar(0)),
        ticket="mortise_timber2",
    )

    joint = cut_plus_shaped_stub_mortise_and_tenon_splice_joint_on_coaxial_matched_timbers(
        arrangement=SpliceJointTimberArrangement(
            timber1=timber1,
            timber2=timber2,
            timber1_end=TimberEnd.TOP,
            timber2_end=TimberEnd.BOTTOM,
        ),
        depth=depth,
        front_side_stub_width=k.length("front_side_stub_width"),
        top_side_stub_width=k.length("top_side_stub_width"),
        plus_front_offset=k.length("plus_front_offset"),
        plus_top_offset=k.length("plus_top_offset"),
    )

    return Frame.from_joints([joint], name="Plus-Shaped Stub Tenon Splice Joint")
