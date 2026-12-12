# Last checked on kumiki 0.9.16
"""
Diagonal gooseneck splice joint patterns (Sumi Niho Kama Tsugi / 隅二方鎌継ぎ)
"""

__title__ = {"en": "Diagonal gooseneck splice", "ja": "隅二方鎌継ぎ"}

from typing import Optional

from kumiki import *

pattern_folders(KUMIKI_PATTERN_FOLDERS)

TIMBER_SIZE = inches(4)
TIMBER_LENGTH = inches(30)

GOOSENECK = dict(
    gooseneck_length=kiwari.length(inches(8), minimum=inches(2)),
    gooseneck_small_width=kiwari.length(inches(3, 2), minimum=inches(1, 4)),
    gooseneck_large_width=kiwari.length(inches(3), minimum=inches(1, 2)),
    gooseneck_head_length=kiwari.length(inches(3), minimum=inches(1, 2)),
)
WITHOUT_DADOES = kiwari(**GOOSENECK)
WITH_DADOES = kiwari(
    **GOOSENECK,
    dado_depth=kiwari.length(inches(1), minimum=inches(1, 8)),
    dado_width=kiwari.length(inches(3, 4), minimum=inches(1, 8)),
)


def _diagonal_gooseneck_splice(k: Kiwari, position: Optional[V3], with_dadoes: bool) -> Frame:
    """Build the splice between two 4"x4" posts standing end to end."""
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

    joint = cut_practice_diagonal_gooseneck_with_dadoes_splice_joint_on_coaxial_matched_timbers(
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
        dado_depth=k.length("dado_depth") if with_dadoes else scalar(0),
        dado_width=k.length("dado_width") if with_dadoes else scalar(0),
    )

    return Frame.from_joints([joint], name="Diagonal Gooseneck Splice Joint")


@pattern('splice/diagonal_gooseneck_splice_joint/without_dadoes',
         name={"en": "Diagonal gooseneck splice", "ja": "隅二方鎌継ぎ"}, kiwari=WITHOUT_DADOES)
def create_diagonal_gooseneck_splice_example(k: Optional[Kiwari] = None, *, position: Optional[V3] = None) -> Frame:
    """Create a diagonal gooseneck splice (Sumi Niho Kama Tsugi) with a flat shoulder."""
    return _diagonal_gooseneck_splice(WITHOUT_DADOES.resolve(k), position, with_dadoes=False)


@pattern('splice/diagonal_gooseneck_splice_joint/with_dadoes',
         name={"en": "Diagonal gooseneck splice with dadoes", "ja": "隅二方鎌継ぎ（目違い付き）"}, kiwari=WITH_DADOES)
def create_diagonal_gooseneck_splice_with_dadoes_example(k: Optional[Kiwari] = None, *, position: Optional[V3] = None) -> Frame:
    """Create a diagonal gooseneck splice (Sumi Niho Kama Tsugi) with a dado at each long edge the gooseneck doesn't reach."""
    return _diagonal_gooseneck_splice(WITH_DADOES.resolve(k), position, with_dadoes=True)
