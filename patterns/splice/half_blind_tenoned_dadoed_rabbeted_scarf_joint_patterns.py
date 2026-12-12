# Last checked on kumiki 0.9.16
"""
Rebated Oblique and Dadoed Scarf Joint Patterns (Kanawa Tsugi / 金輪継ぎ)
"""

__title__ = {"en": "Half-blind tenoned dadoed rabbeted scarf", "ja": "金輪継ぎ"}

from typing import Optional

from kumiki import *

pattern_folders(KUMIKI_PATTERN_FOLDERS)

TIMBER_WIDTH = inches(4)
TIMBER_HEIGHT = inches(5)
TIMBER_LENGTH = inches(48)
TIMBER_SIZE_2D = create_v2(TIMBER_WIDTH, TIMBER_HEIGHT)


SCARF = kiwari(
    length=kiwari.length(inches(10), minimum=inches(4)),
    shoulder_depth=kiwari.length(inches(1), minimum=inches(1, 4)),
    dado_depth=kiwari.length(inches(1), minimum=inches(1, 4)),
    dado_height=kiwari.length(inches(3, 2), minimum=inches(1, 4)),
    tenon_width=kiwari.length(inches(3, 2), minimum=inches(1, 4)),
    tenon_count=kiwari.count(1, minimum=0, about="Stub tenons in each dado; 0 for none"),
    tenon_spacing=kiwari.length(inches(2), minimum=inches(1, 4), about="Center to center, when there is more than one"),
)


def stub_tenons(k: Kiwari) -> Optional[SpliceLapStubTenonParameters]:
    """Return the stub tenons the kiwari asks for, or None for none."""
    count = k.count("tenon_count")
    if count == 0:
        return None
    return SpliceLapStubTenonParameters.multi_stub_tenon(k.length("tenon_width"), count, k.length("tenon_spacing"))


UNEVEN_STUBS = kiwari(
    narrow_tenon_position=kiwari.length(-inches(5, 4), about="From the centerline"),
    narrow_tenon_width=kiwari.length(inches(1, 2), minimum=inches(1, 4)),
    wide_tenon_position=kiwari.length(inches(1, 2), about="From the centerline"),
    wide_tenon_width=kiwari.length(inches(1), minimum=inches(1, 4)),
)


@pattern('splice/rebated_oblique_and_dadoed_scarf_joint', name={"en": "Half-blind tenoned dadoed rabbeted scarf", "ja": "金輪継ぎ"}, kiwari=SCARF)
def create_rebated_oblique_and_dadoed_scarf_example(k: Optional[Kiwari] = None, *, position: Optional[V3] = None) -> Frame:
    """
    Create a rebated oblique and dadoed scarf joint (Kanawa Tsugi
    style) example using two 4"x5"x4' timbers.
    """
    k = SCARF.resolve(k)
    return scarf_frame(k, stub_tenons(k), position)


@pattern('splice/rebated_oblique_and_dadoed_scarf_joint_with_uneven_stub_tenons',
         name={"en": "Half-blind tenoned dadoed rabbeted scarf, uneven stub tenons", "ja": "金輪継ぎ（不揃いの目違い）"},
         kiwari=UNEVEN_STUBS)
def create_rebated_oblique_and_dadoed_scarf_with_uneven_stub_tenons_example(k: Optional[Kiwari] = None, *,
                                                                             position: Optional[V3] = None) -> Frame:
    """Create the Kanawa Tsugi with a narrow and a wide stub tenon in each dado, both off center."""
    k = UNEVEN_STUBS.resolve(k)
    stubs = SpliceLapStubTenonParameters([(k.length("narrow_tenon_position"), k.length("narrow_tenon_width")),
                                          (k.length("wide_tenon_position"), k.length("wide_tenon_width"))])
    return scarf_frame(SCARF.resolve(None), stubs, position)


def scarf_frame(k: Kiwari, stubs: Optional[SpliceLapStubTenonParameters], position: Optional[V3]) -> Frame:
    """Cut the scarf with `k`'s proportions and the given stub tenons."""
    if position is None:
        position = create_v3(scalar(0), scalar(0), scalar(0))

    overlap = inches(8)

    timber1 = create_timber(
        length=TIMBER_LENGTH,
        size=TIMBER_SIZE_2D,
        bottom_position=position + create_v3(-TIMBER_LENGTH + overlap, scalar(0), scalar(0)),
        length_direction=create_v3(scalar(1), scalar(0), scalar(0)),
        width_direction=create_v3(scalar(0), scalar(0), scalar(1)),
        ticket="scarf_timber1",
    )
    timber2 = create_timber(
        length=TIMBER_LENGTH,
        size=TIMBER_SIZE_2D,
        bottom_position=position + create_v3(-overlap, scalar(0), scalar(0)),
        length_direction=create_v3(scalar(1), scalar(0), scalar(0)),
        width_direction=create_v3(scalar(0), scalar(0), scalar(1)),
        ticket="scarf_timber2",
    )

    arrangement = SpliceJointTimberArrangement(
        timber1=timber1,
        timber2=timber2,
        timber1_end=TimberEnd.TOP,
        timber2_end=TimberEnd.BOTTOM,
        front_face_on_timber1=TimberLongFace.RIGHT,
    )

    joint = cut_rebated_oblique_and_dadoed_scarf_joint_on_aligned_timbers(
        arrangement=arrangement,
        rebated_shoulder_depth=k.length("shoulder_depth"),
        scarf_length=k.length("length"),
        dado_depth=k.length("dado_depth"),
        dado_height=k.length("dado_height"),
        stub_tenons=stubs,
        joint_center_relative_to_timber1_end=overlap,
    )

    return Frame.from_joints(
        [joint],
        name="Rebated Oblique and Dadoed Scarf Joint",
    )
