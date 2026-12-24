# Last checked on kumiki 0.9.0
"""
Drop-in Housed Butt Joint Patterns (大入れ仕口 / Oire Shiguchi)
"""

__title__ = {"en": "Drop-in housed butt joint", "ja": "大入れ仕口"}

from typing import Optional
from dataclasses import replace

from kumiki import *
from kumiki.example_shavings import create_canonical_example_butt_joint_timbers

pattern_folders(KUMIKI_PATTERN_FOLDERS)


OPTIONS = kiwari(
    receiving_timber_shoulder_inset=kiwari.length(inches(scalar(1, 2))),
    housing_length=kiwari.length(inches(4)),
    housing_width=kiwari.length(inches(3)),
    housing_lateral_offset=kiwari.length(scalar(0)),
    housing_depth=kiwari.length(inches(scalar(5, 2))),
)


@pattern('butt/cut_dropin_housed_butt_joint_on_face_aligned_timbers', name={"en": "Drop-in housed butt joint", "ja": "大入れ仕口"}, kiwari=OPTIONS)
def create_dropin_housed_butt_joint_example(k: Optional[Kiwari] = None, *, position: Optional[V3]=None) -> Frame:
    """
    Create a drop-in housed butt joint using canonical 4"x4"x16" timbers.
    """
    k = OPTIONS.resolve(k)
    arrangement = create_canonical_example_butt_joint_timbers(position=position)
    housed_timber = replace(arrangement.butt_timber, ticket=TimberTicket("housed_timber"))
    arrangement = replace(
        arrangement,
        butt_timber=housed_timber,
        front_face_on_butt_timber=TimberLongFace.RIGHT,
    )

    joint = cut_dropin_housed_butt_joint_on_face_aligned_timbers(
        arrangement=arrangement,
        receiving_timber_shoulder_inset=k.length("receiving_timber_shoulder_inset"),
        housing_length=k.length("housing_length"),
        housing_width=k.length("housing_width"),
        housing_lateral_offset=k.length("housing_lateral_offset"),
        housing_depth=k.length("housing_depth")
    )

    frame = Frame.from_joints(
        [joint],
        name="Drop-in Housed Butt Joint Example (大入れ仕口 / Oire Shiguchi)"
    )

    return frame
