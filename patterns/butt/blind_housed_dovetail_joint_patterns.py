# Last checked on kumiki 0.9.17
"""
Blind Housed Dovetail Joint Patterns (寄せ蟻枘仕口 / Yose Ari Hozo Shiguchi)
"""

__title__ = {"en": "Blind housed dovetail joint", "ja": "寄せ蟻枘仕口"}

from typing import Optional

from kumiki import *

pattern_folders(KUMIKI_PATTERN_FOLDERS)

TIMBER_SIZE = inches(4)

OPTIONS = kiwari(
    dovetail_small_width=kiwari.length(inches(1), minimum=inches(1, 4), maximum=inches(2)),
    dovetail_angle=kiwari.angle(atan(scalar(1, 4)), minimum=degrees(0), maximum=degrees(30)),
    dovetail_length=kiwari.length(inches(3, 2), minimum=inches(1, 2), maximum=inches(7, 4)),
    dovetail_depth=kiwari.length(inches(3, 2), minimum=inches(1, 4), maximum=inches(3)),
    dovetail_lateral_offset=kiwari.length(inches(0), minimum=-inches(1, 4), maximum=inches(1, 4)),
    dovetail_offset_from_top_face=kiwari.length(inches(1, 2), minimum=inches(0), maximum=inches(1)),
    dovetail_housing_extra_length=kiwari.length(inches(0), minimum=inches(0), maximum=inches(1)),
    dovetail_taper_angle=kiwari.angle(degrees(0), minimum=degrees(0), maximum=degrees(5)),
)


@pattern('butt/blind_housed_dovetail_joint', name={"en": "Blind housed dovetail joint", "ja": "寄せ蟻枘仕口"}, kiwari=OPTIONS)
def create_blind_housed_dovetail_joint_example(k: Optional[Kiwari] = None, *, position: Optional[V3] = None) -> Frame:
    """
    Create a blind housed dovetail (寄せ蟻枘仕口 / Yose Ari Hozo Shiguchi): a 4"x4" post standing on a 4"x4" beam.
    """
    k = OPTIONS.resolve(k)
    position = create_v3(0, 0, 0) if position is None else position
    size = create_v2(TIMBER_SIZE, TIMBER_SIZE)
    beam = create_timber(
        length=inches(30), size=size, bottom_position=position + create_v3(-inches(15), 0, TIMBER_SIZE / 2),
        length_direction=create_v3(1, 0, 0), width_direction=create_v3(0, 1, 0), ticket="beam")
    post = create_timber(
        length=inches(24), size=size, bottom_position=position + create_v3(0, 0, TIMBER_SIZE),
        length_direction=create_v3(0, 0, 1), width_direction=create_v3(1, 0, 0), ticket="post")
    joint = cut_practice_blind_housed_dovetail_joint_on_plane_aligned_timbers(
        ButtJointTimberArrangement(
            butt_timber=post, receiving_timber=beam, butt_timber_end=TimberEnd.BOTTOM,
            front_face_on_butt_timber=TimberLongFace.FRONT, top_face_on_butt_timber=TimberLongFace.RIGHT),
        dovetail_small_width=k.length("dovetail_small_width"),
        dovetail_angle=k.angle("dovetail_angle"),
        dovetail_length=k.length("dovetail_length"),
        dovetail_depth=k.length("dovetail_depth"),
        dovetail_lateral_offset=k.length("dovetail_lateral_offset"),
        dovetail_offset_from_top_face=k.length("dovetail_offset_from_top_face"),
        dovetail_housing_extra_length=k.length("dovetail_housing_extra_length"),
        dovetail_taper_angle=k.angle("dovetail_taper_angle"),
    )
    return Frame.from_joints([joint], name="Blind housed dovetail joint")

