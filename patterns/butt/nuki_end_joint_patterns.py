# Last checked on kumiki 0.9.12
"""The end of a nuki (rail) wedged into a post as a half dovetail."""

__title__ = {"en": "Nuki end joint", "ja": "下げ鎌"}

from typing import Optional
from kumiki import *
from kumiki.joints.workshop.shavings.build_a_butt import DovetailTenonWedgeAccessoryParameters

pattern_folders(KUMIKI_PATTERN_FOLDERS)

NUKI_END = kiwari(
    tenon_depth=kiwari.length(inches(7, 2), minimum=inches(2), maximum=inches(5)),
    dovetail_depth=kiwari.length(inches(3, 4), minimum=inches(1, 4), maximum=inches(3, 2)),
    wedge_angle=kiwari.angle(degrees(8), minimum=degrees(1), maximum=degrees(15)),
    wedge_back_extra_length=kiwari.length(inches(1), minimum=0, maximum=inches(3)),
    mortise_shoulder_inset=kiwari.length(0, minimum=0, maximum=inches(1)),
)


@pattern("butt/nuki_end_joint", name={"en": "Nuki end joint", "ja": "下げ鎌"}, kiwari=NUKI_END)
def nuki_end_joint(k: Optional[Kiwari] = None) -> Joint:
    k = NUKI_END.resolve(k)
    post = create_timber(length=inches(30), size=create_v2(inches(5), inches(5)),
        bottom_position=create_v3(0, 0, 0),
        length_direction=create_v3(0, 0, 1), width_direction=create_v3(1, 0, 0), ticket="post")
    nuki = create_timber(length=inches(20), size=create_v2(inches(3, 2), inches(4)),
        bottom_position=create_v3(inches(5, 2), 0, inches(15)),
        length_direction=create_v3(1, 0, 0), width_direction=create_v3(0, 1, 0), ticket="nuki")
    return cut_nuki_end_joint_on_face_aligned_timbers(
        ButtJointTimberArrangement(butt_timber=nuki, receiving_timber=post, butt_timber_end=TimberEnd.BOTTOM,
                                   top_face_on_butt_timber=TimberLongFace.FRONT),
        tenon_depth=k.length("tenon_depth"),
        dovetail_depth=k.length("dovetail_depth"),
        wedge_accessory_parameters=DovetailTenonWedgeAccessoryParameters(
            wedge_angle=k.angle("wedge_angle"),
            wedge_back_extra_length=k.length("wedge_back_extra_length"),
        ),
        mortise_shoulder_inset=k.length("mortise_shoulder_inset"),
    )
