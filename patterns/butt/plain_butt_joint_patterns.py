# Last checked on kumiki 0.9.0
"""
Plain Butt Joint Patterns
"""

__title__ = {"en": "Plain butt joints", "ja": "突き付け"}

from typing import Union, List, Optional
from dataclasses import replace

from kumiki import *
from kumiki.example_shavings import (
    ROUND_STOCK,
    RoundTimberConfig,
    create_canonical_example_butt_joint_timbers,
    _CANONICAL_EXAMPLE_TIMBER_HEIGHT,
    _CANONICAL_EXAMPLE_TIMBER_LENGTH,
    _CANONICAL_EXAMPLE_TIMBER_SIZE,
    _CANONICAL_EXAMPLE_TIMBER_WIDTH,
)

pattern_folders(KUMIKI_PATTERN_FOLDERS)

TIMBER_WIDTH = _CANONICAL_EXAMPLE_TIMBER_WIDTH
TIMBER_HEIGHT = _CANONICAL_EXAMPLE_TIMBER_HEIGHT
TIMBER_LENGTH = _CANONICAL_EXAMPLE_TIMBER_LENGTH
TIMBER_SIZE_2D = create_v2(TIMBER_WIDTH, TIMBER_HEIGHT)


def _maybe_round_timber_config(use_round_timbers: bool):
    if not use_round_timbers:
        return None
    return RoundTimberConfig(
        diameter=max(_CANONICAL_EXAMPLE_TIMBER_SIZE[0], _CANONICAL_EXAMPLE_TIMBER_SIZE[1]) * sqrt(2)
    )


def _maybe_round_timber(timber, use_round_timbers: bool):
    if not use_round_timbers:
        return timber
    return RoundTimber(
        length=timber.length,
        size=timber.size,
        transform=timber.transform,
        ticket=timber.ticket,
        diameter=max(timber.size[0], timber.size[1]) * sqrt(2),
    )


def make_butt_joint_example(position: V3, use_round_timbers=False) -> Joint:
    """
    Create a butt joint where one timber butts into another.
    The butt timber is cut square; the receiving timber is uncut.
    Uses canonical butt joint arrangement.

    Args:
        position: Center position of the joint (V3)

    Returns:
        List of CutTimber objects representing the joint
    """
    arrangement = create_canonical_example_butt_joint_timbers(
        position=position,
        timber_config=_maybe_round_timber_config(use_round_timbers),
    )

    receiving_timber = replace(arrangement.receiving_timber, ticket=TimberTicket("ButtJoint_Receiving"))
    butt_timber = replace(arrangement.butt_timber, ticket=TimberTicket("ButtJoint_Butt"))

    butt_arrangement = ButtJointTimberArrangement(
        receiving_timber=receiving_timber,
        butt_timber=butt_timber,
        butt_timber_end=arrangement.butt_timber_end
    )
    joint = cut_plain_butt_joint_on_face_aligned_timbers(butt_arrangement)

    return joint


def make_butt_joint_3d_angles_example(position: V3, use_round_timbers=False) -> Joint:
    """
    Butt joint with the butt timber approaching at an oblique 3D angle, meeting
    the receiving timber at mid-height.

    Receiving timber: vertical post along Z.
    Butt timber: direction (-2, 1, 1)/sqrt(6) — has significant X, Y, and Z components.
    The TOP end is positioned to meet the receiving post's right (+X) face at mid-height.
    """
    sqrt6 = sqrt(6)
    sqrt5 = sqrt(5)

    receiving = _maybe_round_timber(create_timber(
        length=TIMBER_LENGTH,
        size=TIMBER_SIZE_2D,
        bottom_position=position,
        length_direction=Matrix([scalar(0), scalar(0), scalar(1)]),
        width_direction=Matrix([scalar(1), scalar(0), scalar(0)]),
        ticket=TimberTicket("ButtWeird_Receiving"),
    ), use_round_timbers)

    dirB = Matrix([scalar(-2), scalar(1), scalar(1)]) / sqrt6
    widthB = Matrix([scalar(1), scalar(2), scalar(0)]) / sqrt5

    right_face_mid = position + Matrix([TIMBER_WIDTH / 2, scalar(0), TIMBER_LENGTH / 2])
    butt_bottom = right_face_mid - TIMBER_LENGTH * dirB

    butt = _maybe_round_timber(create_timber(
        length=TIMBER_LENGTH,
        size=TIMBER_SIZE_2D,
        bottom_position=butt_bottom,
        length_direction=dirB,
        width_direction=widthB,
        ticket=TimberTicket("ButtWeird_Butt"),
    ), use_round_timbers)

    joint = cut_plain_butt_joint(ButtJointTimberArrangement(
        receiving_timber=receiving,
        butt_timber=butt,
        butt_timber_end=TimberEnd.TOP,
    ))
    return joint


@pattern('butt/plain_butt_joint/plain_butt_joint', name={"en": "Plain butt joint", "ja": "突き付け"}, kiwari=ROUND_STOCK)
def plain_butt_joint_pattern(k: Optional[Kiwari] = None) -> Frame:
    on_round = ROUND_STOCK.resolve(k).flag("round_timbers")
    return Frame.from_joints([make_butt_joint_example(create_v3(0, 0, 0), use_round_timbers=on_round)], name="Plain Butt Joint")


@pattern('butt/plain_butt_joint/plain_butt_joint_3d', name={"en": "Plain butt joint in 3D", "ja": "立体的な突き付け"}, kiwari=ROUND_STOCK)
def plain_butt_joint_3d_pattern(k: Optional[Kiwari] = None) -> Frame:
    on_round = ROUND_STOCK.resolve(k).flag("round_timbers")
    return Frame.from_joints([make_butt_joint_3d_angles_example(create_v3(0, 0, 0), use_round_timbers=on_round)], name="Plain Butt Joint (3D)")
