# Last checked on kumiki 0.9.0
"""
Mitered and Keyed Lap Joint Patterns (箱相欠き車知栓仕口 / Hako Aikaki Shachi Sen Shiguchi)
"""

__title__ = {"en": "Mitered and keyed lap joints", "ja": "箱相欠き車知栓仕口"}

from typing import Optional
from dataclasses import replace

from kumiki import *
from kumiki.example_shavings import (
    create_canonical_example_corner_joint_timbers,
    create_canonical_example_right_angle_corner_joint_timbers,
)

pattern_folders(KUMIKI_PATTERN_FOLDERS)


@pattern('corner/mitered_and_keyed_lap_joint/cut_mitered_and_keyed_lap_joint_90', name={"en": "At 90°", "ja": "90°"})
def create_mitered_and_keyed_lap_joint_example(position: Optional[V3]=None) -> Frame:
    """
    Create a mitered and keyed lap joint (箱相欠き車知栓仕口 / Hako Aikaki Shachi Sen Shiguchi)
    using canonical 4"x4"x16" timbers at 90 degrees.
    """
    arrangement = create_canonical_example_right_angle_corner_joint_timbers(position=position)
    
    timberA = replace(arrangement.timber1, ticket=TimberTicket("timber_A"))
    timberB = replace(arrangement.timber2, ticket=TimberTicket("timber_B"))
    arrangement = replace(
        arrangement,
        timber1=timberA,
        timber2=timberB,
        front_face_on_timber1=TimberLongFace.RIGHT,
    )
    
    joint = cut_mitered_and_keyed_lap_joint_on_plane_aligned_timbers(
        arrangement=arrangement,
        num_laps=3,
    )
    
    frame = Frame.from_joints(
        [joint],
        name="Mitered and Keyed Lap Joint (箱相欠き車知栓仕口 / Hako Aikaki Shachi Sen Shiguchi)"
    )
    
    return frame


@pattern('corner/mitered_and_keyed_lap_joint/cut_mitered_and_keyed_lap_joint_130', name={"en": "At 130°", "ja": "130°"})
def create_mitered_and_keyed_lap_joint_130deg_example(position: Optional[V3]=None) -> Frame:
    """
    Create a mitered and keyed lap joint at 130 degrees using canonical 4"x4"x16" timbers.
    """
    angle_130_rad = degrees(scalar(130))
    arrangement = create_canonical_example_corner_joint_timbers(corner_angle=angle_130_rad, position=position)
    
    timberA = replace(arrangement.timber1, ticket=TimberTicket("timber_A"))
    timberB = replace(arrangement.timber2, ticket=TimberTicket("timber_B"))
    arrangement = replace(
        arrangement,
        timber1=timberA,
        timber2=timberB,
        front_face_on_timber1=TimberLongFace.RIGHT,
    )
    
    joint = cut_mitered_and_keyed_lap_joint_on_plane_aligned_timbers(
        arrangement=arrangement,
        num_laps=3,
    )
    
    frame = Frame.from_joints(
        [joint],
        name="Mitered and Keyed Lap Joint - 130° (箱相欠き車知栓仕口 / Hako Aikaki Shachi Sen Shiguchi)"
    )
    
    return frame



@pattern('corner/mitered_and_keyed_lap_joint/cut_mitered_and_keyed_lap_joint_five_fingers', name={"en": "Five fingers", "ja": "五枚組"})
def create_mitered_and_keyed_lap_joint_five_fingers_example(position: Optional[V3]=None) -> Frame:
    """
    Create a mitered and keyed lap joint with five 1" fingers on 7"x7" timbers at 90 degrees.
    """
    arrangement = create_canonical_example_right_angle_corner_joint_timbers(
        position=position, timber_size=create_v2(inches(7), inches(7)))
    arrangement = replace(
        arrangement,
        timber1=replace(arrangement.timber1, ticket=TimberTicket("timber_A")),
        timber2=replace(arrangement.timber2, ticket=TimberTicket("timber_B")),
        front_face_on_timber1=TimberLongFace.RIGHT,
    )

    joint = cut_mitered_and_keyed_lap_joint_on_plane_aligned_timbers(
        arrangement=arrangement,
        num_laps=5,
        lap_thickness=inches(1),
        distance_between_lap_and_outside=inches(scalar(3, 2)),
    )

    return Frame.from_joints(
        [joint],
        name="Mitered and Keyed Lap Joint - Five Fingers (箱相欠き車知栓仕口 / Hako Aikaki Shachi Sen Shiguchi)"
    )
