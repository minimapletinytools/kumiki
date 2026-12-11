"""
Kumiki - Stub tenons on the lap of a splice joint
"""

from dataclasses import dataclass, replace
from typing import List, Tuple

from kumiki.rule import *
from kumiki.csg.cutcsg import (
    CutCSGLabel,
    FeatureGroup,
    FeatureOverride,
    FeatureProperties,
    PrismFace,
    RectangularPrism,
    measured_against,
    prism_face_key,
)


#: A stub tenon face is named and measurable, in the same group the mortise and tenon gives its tenon faces.
_STUB_TENON_FACE = FeatureProperties(group=FeatureGroup.TENON)


@dataclass(frozen=True)
class SpliceLapStubTenonParameters:
    """
    Stub tenons left standing in the lap of a splice joint, each slotting through the mating timber's lap.

    The lap fixes each stub's length and depth; these parameters place the stubs across it. Each joint
    says which axis its positions run along.

    Attributes:
        position_and_widths: (position, width) per stub. position is the stub's center, measured from
            timber1's centerline.
    """
    position_and_widths: List[Tuple[Numeric, Numeric]]

    def __post_init__(self):
        if not self.position_and_widths:
            raise ValueError("position_and_widths must have at least one stub tenon")
        for _, width in self.position_and_widths:
            if width <= 0:
                raise ValueError(f"stub tenon widths must be positive, got {width}")
        spans = sorted((p - w / scalar(2), p + w / scalar(2)) for p, w in self.position_and_widths)
        for (_, end), (start, _) in zip(spans, spans[1:]):
            if start < end:
                raise ValueError("stub tenons must not overlap")

    @staticmethod
    def single_stub_tenon(width: Numeric) -> "SpliceLapStubTenonParameters":
        """One stub tenon of `width` on the centerline."""
        return SpliceLapStubTenonParameters([(scalar(0), width)])

    @staticmethod
    def multi_stub_tenon(width: Numeric, count: int, spacing: Numeric) -> "SpliceLapStubTenonParameters":
        """`count` stub tenons of `width`, `spacing` apart center to center, centered on the centerline."""
        if count < 1:
            raise ValueError(f"count must be at least 1, got {count}")
        return SpliceLapStubTenonParameters(
            [((scalar(i) - scalar(count - 1) / scalar(2)) * spacing, width) for i in range(count)]
        )

    def check_fits(self, lateral_size: Numeric) -> None:
        """Raise if a stub runs past the timber's sides, `lateral_size` across."""
        for position, width in self.position_and_widths:
            if abs(position) + width / scalar(2) > lateral_size / scalar(2):
                raise ValueError(
                    f"the stub tenon at {position} of width {width} runs past the timber's side"
                )


def splice_lap_stub_tenon_prisms(
    stub_tenons: SpliceLapStubTenonParameters,
    centerline_point: V3,
    into_stub_timber: V3,
    into_lap: V3,
    lateral: V3,
    lap_length: Numeric,
    lap_depth: Numeric,
) -> Tuple[List[RectangularPrism], List[RectangularPrism]]:
    """
    Return the stub prisms in global space: (plain, named). The plain ones cut the mating timber's slots;
    the named copies name the faces of the stubs left standing.

    Args:
        centerline_point: On the lap's outer face, halfway along the lap, on timber1's centerline.
        into_stub_timber: Unit direction along the timbers, into the timber the stubs stand on.
        into_lap: Unit direction from the outer face into the lap, across its depth.
        lateral: Unit direction stub positions are measured along.
    """
    orientation = Orientation.from_z_and_y(into_lap, into_stub_timber)
    single = len(stub_tenons.position_and_widths) == 1
    plain: List[RectangularPrism] = []
    named: List[RectangularPrism] = []
    for i, (position, width) in enumerate(stub_tenons.position_and_widths):
        suffix = "" if single else f"_{i}"
        prism = RectangularPrism(
            transform=Transform(position=centerline_point + lateral * position, orientation=orientation),
            start_distance=scalar(0),
            end_distance=lap_depth,
            size=create_v2(width, lap_length),
            label=CutCSGLabel(f"stub_tenon{suffix}"),
        )
        plain.append(prism)
        # The stub's cheeks and the face it turns to its timber's end are its own; its other faces lie in
        # its timber's body or surface, where a name is one nothing can pick.
        named.append(replace(prism, feature_overrides=[
            FeatureOverride(prism_face_key(PrismFace.RIGHT), f"stub_tenon{suffix}_right",
                            measured_against(_STUB_TENON_FACE, f"stub_tenon{suffix}_left")),
            FeatureOverride(prism_face_key(PrismFace.LEFT), f"stub_tenon{suffix}_left",
                            measured_against(_STUB_TENON_FACE, f"stub_tenon{suffix}_right")),
            FeatureOverride(prism_face_key(PrismFace.BACK), f"stub_tenon{suffix}_back", _STUB_TENON_FACE),
        ]))
    return plain, named
