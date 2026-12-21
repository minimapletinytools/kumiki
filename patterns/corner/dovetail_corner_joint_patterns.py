# Last checked on kumiki 0.9.0
"""Through, half-blind and angled dovetail corners."""

__title__ = {"en": "Dovetail corner joints", "ja": "隅の蟻組み"}

from typing import Optional
from kumiki import *
from kumiki.example_shavings import (
    create_canonical_example_corner_joint_timbers,
    create_canonical_example_right_angle_corner_joint_timbers,
)

pattern_folders(KUMIKI_PATTERN_FOLDERS)

DOVETAIL = kiwari(
    small_width=kiwari.length(inches(1, 2), minimum=inches(1, 8)),
    angle=kiwari.angle(atan(scalar(1, 8))),
    first_distance=kiwari.length(inches(1)),
    spacing=kiwari.length(inches(2)),
)
HALF_BLIND = kiwari(**dict(DOVETAIL.declarations), depth=kiwari.length(inches(5, 2)))
SINGLE = kiwari(
    small_width=kiwari.length(inches(1), minimum=inches(1, 8)),
    angle=kiwari.angle(atan(scalar(1, 8))),
    lateral_offset=kiwari.length(inches(0)),
)
ANGLED = kiwari(**dict(DOVETAIL.declarations),
                corner_angle=kiwari.angle(degrees(120), minimum=degrees(45), maximum=degrees(150)))


def _dovetail(k: Kiwari, depth: Optional[Numeric], arrangement: Optional[CornerJointTimberArrangement] = None) -> Joint:
    return cut_dovetail_corner_joint(
        arrangement or create_canonical_example_right_angle_corner_joint_timbers(),
        distances=[k.length("first_distance"), k.length("spacing")],
        dovetails=[SingleDovetailSizeParameter(
            angle=k.angle("angle"), small_width=k.length("small_width"), depth=depth)
            for _ in range(2)])


@pattern("corner/dovetail_corner_joint/through", name={"en": "Through dovetail", "ja": "通し蟻組み"}, kiwari=DOVETAIL)
def through(k: Optional[Kiwari] = None) -> Joint:
    return _dovetail(DOVETAIL.resolve(k), None)


@pattern("corner/dovetail_corner_joint/half_blind", name={"en": "Half-blind dovetail", "ja": "包み蟻組み"}, kiwari=HALF_BLIND)
def half_blind(k: Optional[Kiwari] = None) -> Joint:
    k = HALF_BLIND.resolve(k)
    return _dovetail(k, k.length("depth"))


@pattern("corner/dovetail_corner_joint/single", name={"en": "Single dovetail", "ja": "一枚の蟻組み"}, kiwari=SINGLE)
def single(k: Optional[Kiwari] = None) -> Joint:
    k = SINGLE.resolve(k)
    return cut_single_dovetail_corner_joint(
        create_canonical_example_right_angle_corner_joint_timbers(),
        SingleDovetailSizeParameter(angle=k.angle("angle"), small_width=k.length("small_width")),
        lateral_offset=k.length("lateral_offset"))


@pattern("corner/dovetail_corner_joint/angled", name={"en": "Angled dovetail", "ja": "角度付き蟻組み"}, kiwari=ANGLED)
def angled(k: Optional[Kiwari] = None) -> Joint:
    """A through dovetail where the timbers meet at an angle other than 90 degrees."""
    k = ANGLED.resolve(k)
    return _dovetail(k, None, create_canonical_example_corner_joint_timbers(corner_angle=k.angle("corner_angle")))
