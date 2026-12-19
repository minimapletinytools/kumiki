# Last checked on kumiki 0.9.0
"""
Splined Opposing Double Butt Joint Patterns
"""

__title__ = {"en": "Splined opposing double butt joint", "ja": "雇い枘で向かい合う仕口"}

from typing import Optional
from kumiki import Frame, Joint, Kiwari, kiwari, create_v2, create_v3, pattern
from kumiki.rule import V3, inches, mm, scalar
from kumiki.timber import Frame, PegShape, TimberEnd
from kumiki.joints.workshop.butt import cut_splined_opposing_double_butt_joint_on_face_aligned_timbers
from kumiki.joints.workshop.butt.splined_opposing_double_butt_joint import StubbyMiniTenon
from kumiki.joints.workshop.shavings.build_a_butt import SimplePegParameters
from kumiki.example_shavings import create_canonical_example_opposing_double_butt_joint_timbers
from kumiki import KUMIKI_PATTERN_FOLDERS, pattern_folders

pattern_folders(KUMIKI_PATTERN_FOLDERS)


def make_splined_opposing_double_butt_joint_example(position: V3, k: Kiwari, with_stub_tenons: bool = False) -> Frame:
    """
    Create a splined opposing double butt joint example.

    Two butt timbers approach a receiving timber (post) from opposite directions.
    Returns a Frame containing all three cut timbers and the spline accessory.

    Args:
        position: Center position of the joint (V3)
        with_stub_tenons: Add three stub tenons to each butt timber, sized by `stub_tenon_length`.
    """
    arrangement = create_canonical_example_opposing_double_butt_joint_timbers(position=position)
    joint = cut_splined_opposing_double_butt_joint_on_face_aligned_timbers(
        arrangement=arrangement,
        slot_facing_end_on_receiving_timber=TimberEnd.TOP,
        slot_thickness=k.length("slot_thickness"),
        slot_depth=k.length("slot_depth"),
        spline_length=k.length("spline_length"),
        spline_extra_depth=inches(1, 2),
        slot_symmetric_extra_length=inches(1, 4),
        shoulder_symmetric_inset=k.length("shoulder_symmetric_inset"),
        slot_lateral_offset=inches(0),
        peg_parameters=SimplePegParameters(
            shape=k.choice("peg_shape"),
            peg_positions=[(mm(30), scalar(0))],
            size=k.length("peg_size"),
        ),
        timber1_stubby_mini_tenons=_stub_tenons(arrangement.butt_timber_1, k) if with_stub_tenons else None,
    )
    return Frame.from_joints([joint], name="Splined Opposing Double Butt Joint")


def _stub_tenons(butt_timber, k: Kiwari) -> list[StubbyMiniTenon]:
    """Return one stub tenon below the spline and one on each side of it, on the canonical butt timber."""
    # The canonical butt timber's X runs across the spline and its +Y face is the slot's open face.
    width, depth = butt_timber.size[0], butt_timber.size[1]
    thickness, slot_depth, length = k.length("slot_thickness"), k.length("slot_depth"), k.length("stub_tenon_length")
    below = depth - slot_depth
    gap = (width - thickness) / 2
    side = thickness / 2 + gap / 2
    return [
        StubbyMiniTenon(position=create_v2(0, -depth / 2 + below / 2), size=create_v2(thickness, below / 2), length=length),
        *(StubbyMiniTenon(position=create_v2(x, depth / 2 - slot_depth / 2), size=create_v2(gap / 2, slot_depth / 2), length=length)
          for x in (side, -side)),
    ]


SPLINE = kiwari(
    slot_thickness=kiwari.length(inches(1)),
    slot_depth=kiwari.length(inches(2)),
    spline_length=kiwari.length(inches(12)),
    shoulder_symmetric_inset=kiwari.length(inches(1)),
    peg_shape=kiwari.choice(PegShape, PegShape.SQUARE),
    peg_size=kiwari.length(mm(15)),
)


@pattern('butt/splined_opposing_double_butt_joint', name={"en": "Splined opposing double butt joint", "ja": "雇い枘で向かい合う仕口"}, tags=["main"], kiwari=SPLINE)
def splined_opposing_double_butt_joint_pattern(k: Optional[Kiwari] = None) -> Frame:
    return make_splined_opposing_double_butt_joint_example(create_v3(0, 0, 0), SPLINE.resolve(k))


SPLINE_WITH_STUB_TENONS = kiwari(
    **dict(SPLINE.declarations),
    stub_tenon_length=kiwari.length(inches(1, 2), minimum=inches(1, 8), maximum=inches(1)),
)


@pattern('butt/splined_opposing_double_butt_joint_with_stub_tenons',
         name={"en": "Splined opposing double butt joint with stub tenons", "ja": "雇い枘で向かい合う仕口（短枘付き）"},
         kiwari=SPLINE_WITH_STUB_TENONS)
def splined_opposing_double_butt_joint_with_stub_tenons_pattern(k: Optional[Kiwari] = None) -> Frame:
    return make_splined_opposing_double_butt_joint_example(create_v3(0, 0, 0), SPLINE_WITH_STUB_TENONS.resolve(k), with_stub_tenons=True)
