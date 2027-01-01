# Last checked on kumiki 0.9.23
"""
X-shaped dadoed scarf joint patterns (Kai No Kuchi Tsugi / 貝の口継ぎ)
"""

__title__ = {"en": "X-shaped dadoed scarf", "ja": "貝の口継ぎ"}

from typing import Optional

from kumiki import *

pattern_folders(KUMIKI_PATTERN_FOLDERS)

TIMBER_LENGTH = inches(30)
# The perfect timber within the round post, and the oblong post.
ROUND_POST_SIZE = create_v2(inches(4), inches(4))
OBLONG_POST_SIZE = create_v2(inches(4), inches(6))

X_SCARF = kiwari(
    length=kiwari.length(inches(10), minimum=inches(1)),
    dado_width=kiwari.length(inches(1, 2), minimum=inches(1, 8), maximum=inches(1)),
    dado_depth=kiwari.length(inches(1, 2), minimum=inches(1, 8)),
    round_timbers=kiwari.flag(True, about="Cut the joint on round posts instead of 4\"x6\" ones"),
    cut_x_to_timber_edges=kiwari.flag(False, about="Run the X to the long edges of the 4\"x6\" posts instead of at 45 degrees"),
)


@pattern('splice/x_shaped_dadoed_scarf_joint', name={"en": "X-shaped dadoed scarf", "ja": "貝の口継ぎ"}, kiwari=X_SCARF)
def create_x_shaped_dadoed_scarf_example(k: Optional[Kiwari] = None, *, position: Optional[V3] = None) -> Frame:
    """Create an X-shaped dadoed scarf (Kai No Kuchi Tsugi) between two posts standing end to end."""
    k = X_SCARF.resolve(k)
    if position is None:
        position = create_v3(scalar(0), scalar(0), scalar(0))

    def post(bottom_position: V3, ticket: str):
        timber = create_timber(
            length=TIMBER_LENGTH,
            size=ROUND_POST_SIZE if k.flag("round_timbers") else OBLONG_POST_SIZE,
            bottom_position=bottom_position,
            length_direction=create_v3(scalar(0), scalar(0), scalar(1)),
            width_direction=create_v3(scalar(1), scalar(0), scalar(0)),
            ticket=ticket,
        )
        # A round post as wide as its perfect timber within's diagonal.
        return RoundTimber.from_perfect_timber_within(timber) if k.flag("round_timbers") else timber

    joint = cut_practice_x_shaped_dadoed_scarf_joint_on_coaxial_matched_timbers(
        arrangement=SpliceJointTimberArrangement(
            timber1=post(position, "lower_post_timber1"),
            timber2=post(position + create_v3(scalar(0), scalar(0), TIMBER_LENGTH), "upper_post_timber2"),
            timber1_end=TimberEnd.TOP,
            timber2_end=TimberEnd.BOTTOM,
            front_face_on_timber1=TimberLongFace.FRONT,
        ),
        length=k.length("length"),
        dado_width=k.length("dado_width"),
        dado_depth=k.length("dado_depth"),
        cut_x_to_timber_edges=k.flag("cut_x_to_timber_edges"),
    )

    return Frame.from_joints([joint], name="X-Shaped Dadoed Scarf Joint")
