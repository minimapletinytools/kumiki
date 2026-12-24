# Last checked on kumiki 0.9.0
"""
Wedged Half-Dovetail Joint Patterns
"""

__title__ = {"en": "Wedged half-dovetail mortise and tenon", "ja": "楔付き片蟻の枘差し"}

from typing import Optional
from dataclasses import replace

from kumiki import *
from kumiki.joints.workshop.shavings.build_a_butt import (
    DovetailTenonWedgeAccessoryParameters,
)
from kumiki.example_shavings import (
    ROUND_STOCK,
    RoundTimberConfig,
    create_canonical_example_butt_joint_timbers,
    _CANONICAL_EXAMPLE_TIMBER_SIZE,
)

pattern_folders(KUMIKI_PATTERN_FOLDERS)


def _maybe_round_timber_config(use_round_timbers: bool):
    if not use_round_timbers:
        return None
    return RoundTimberConfig(
        diameter=max(_CANONICAL_EXAMPLE_TIMBER_SIZE[1], _CANONICAL_EXAMPLE_TIMBER_SIZE[0]) * sqrt(2)
    )


OPTIONS = kiwari(
    round_timbers=kiwari.flag(False),
    tenon_depth=kiwari.length(inches(4)),
    dovetail_depth=kiwari.length(inches(1, 2)),
    mortise_shoulder_inset=kiwari.length(inches(1, 2)),
    receiving_timber_mortise_extra_depth=kiwari.length(inches(1, 2)),
    wedge_angle=kiwari.angle(degrees(8)),
)


@pattern('butt/wedged_half_dovetail_mortise_and_tenon', name={"en": "Wedged half-dovetail mortise and tenon", "ja": "楔付き片蟻の枘差し"}, kiwari=OPTIONS)
def example_wedged_half_dovetail_mortise_and_tenon(k: Optional[Kiwari]=None, *, position=None) -> Joint:
    """
    Wedged half-dovetail mortise and tenon joint on the canonical 4"x4"x16"
    butt joint timbers. The dovetail's flat (top) side sits on the FRONT face
    of the butt timber, which aligns with the receiving timber's length axis.
    A wedge accessory is included to lock the tenon.
    """
    k = OPTIONS.resolve(k)
    use_round_timbers = k.flag("round_timbers")
    if position is None:
        position = create_v3(0, 0, 0)

    arrangement = replace(
        create_canonical_example_butt_joint_timbers(
            position,
            timber_config=_maybe_round_timber_config(use_round_timbers),
        ),
        top_face_on_butt_timber=TimberLongFace.FRONT,
    )
    return cut_wedged_half_dovetail_mortise_and_tenon_joint_on_face_aligned_timbers(
        arrangement=arrangement,
        tenon_size=Matrix([inches(2), inches(4)]),
        tenon_depth=k.length("tenon_depth"),
        dovetail_depth=k.length("dovetail_depth"),
        mortise_shoulder_inset=k.length("mortise_shoulder_inset"),
        receiving_timber_mortise_extra_depth=k.length("receiving_timber_mortise_extra_depth"),
        wedge_accessory_parameters=DovetailTenonWedgeAccessoryParameters(
            wedge_angle=k.angle("wedge_angle"),
            wedge_tip_stickout=inches(1),
            wedge_back_extra_length=inches(1),
        ),
    )
