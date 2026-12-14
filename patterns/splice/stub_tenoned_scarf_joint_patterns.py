# Last checked on kumiki 0.9.17
"""
Stub tenoned scarf joint patterns (Daimochi Tsugi / 台持ち継ぎ)
"""

__title__ = {"en": "Stub tenoned scarf", "ja": "台持ち継ぎ"}

from typing import Optional
from dataclasses import replace

from kumiki import *
from kumiki.example_shavings import create_canonical_example_splice_joint_timbers

pattern_folders(KUMIKI_PATTERN_FOLDERS)

SCARF = kiwari(
    length=kiwari.length(inches(25, 2), minimum=inches(4)),
    shoulder_height=kiwari.length(inches(1), minimum=inches(1, 4)),
    step_length=kiwari.length(inches(5, 8), minimum=inches(1, 8)),
    step_angle=kiwari.angle(degrees(45), minimum=degrees(10), maximum=degrees(80)),
    stub_tenon_width=kiwari.length(inches(1), minimum=inches(1, 4)),
    stub_tenon_depth=kiwari.length(inches(1), minimum=inches(1, 4)),
    pin_size=kiwari.length(inches(1), minimum=inches(1, 4)),
    pin_length=kiwari.length(inches(5, 3), minimum=inches(1, 2)),
)


@pattern('splice/stub_tenoned_scarf_joint', name={"en": "Stub tenoned scarf", "ja": "台持ち継ぎ"}, kiwari=SCARF)
def create_stub_tenoned_scarf_example(k: Optional[Kiwari] = None, *, position: Optional[V3] = None) -> Frame:
    """
    Create a stub tenoned scarf joint (Daimochi Tsugi) between two 4"x5" timbers on edge, its scarf
    showing on the 5" front face and timber2 dropping on from above.
    """
    k = SCARF.resolve(k)
    arrangement = replace(
        create_canonical_example_splice_joint_timbers(position, timber_size=create_v2(inches(5), inches(4))),
        front_face_on_timber1=TimberLongFace.FRONT,
        top_face_on_timber1=TimberLongFace.RIGHT,
    )
    joint = cut_practice_stub_tenoned_scarf_joint_on_aligned_timbers(
        arrangement,
        scarf_length=k.length("length"),
        shoulder_height=k.length("shoulder_height"),
        step_length=k.length("step_length"),
        stub_tenons=SpliceLapStubTenonParameters.single_stub_tenon(k.length("stub_tenon_width")),
        stub_tenon_depth=k.length("stub_tenon_depth"),
        step_angle=k.angle("step_angle"),
        pin_size=k.length("pin_size"),
        pin_length=k.length("pin_length"),
    )
    return Frame.from_joints([joint], name="Stub Tenoned Scarf Joint")
