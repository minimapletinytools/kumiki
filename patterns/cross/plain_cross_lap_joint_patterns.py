# Last checked on kumiki 0.9.0
"""
Plain Cross Lap Joint Patterns
"""

__title__ = {"en": "Cross lap joints", "ja": "相欠き（十字）"}

from typing import Optional

from kumiki import *
from kumiki.example_shavings import (
    _CANONICAL_EXAMPLE_TIMBER_HEIGHT,
    _CANONICAL_EXAMPLE_TIMBER_LENGTH,
    _CANONICAL_EXAMPLE_TIMBER_WIDTH,
    create_canonical_example_cross_joint_timbers,
)

pattern_folders(KUMIKI_PATTERN_FOLDERS)

TIMBER_WIDTH = _CANONICAL_EXAMPLE_TIMBER_WIDTH
TIMBER_HEIGHT = _CANONICAL_EXAMPLE_TIMBER_HEIGHT
TIMBER_LENGTH = _CANONICAL_EXAMPLE_TIMBER_LENGTH
TIMBER_SIZE_2D = create_v2(TIMBER_WIDTH, TIMBER_HEIGHT)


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


def make_house_joint_example(position: V3, use_round_timbers=False) -> Joint:
    """
    Create a housed joint (housing / dado joint).
    One timber (housing timber) gets a rectangular groove cut into it,
    and the other timber (housed timber) fits into that groove.

    The two timbers cross by half their height: the housed timber's top face sits
    at the housing timber's mid-height, so the housing cut is a 2.5" deep pocket
    over a 4" wide channel rather than the zero-depth touch they had when the two
    were stacked face to face.
    """
    half_length = TIMBER_LENGTH / 2
    offset = TIMBER_HEIGHT / 2

    housing_timber = _maybe_round_timber(create_timber(
        ticket="HouseJoint_Housing",
        length=TIMBER_LENGTH,
        size=TIMBER_SIZE_2D,
        bottom_position=position - Matrix([half_length, 0, 0]) + Matrix([0, 0, offset]),
        length_direction=Matrix([1, 0, 0]),
        width_direction=Matrix([0, 1, 0])
    ), use_round_timbers)

    housed_timber = _maybe_round_timber(create_timber(
        ticket="HouseJoint_Housed",
        length=TIMBER_LENGTH,
        size=TIMBER_SIZE_2D,
        # On the position's own plane, so the housing timber raised above it bites
        # half the housed timber's height -- see the docstring.
        bottom_position=position - Matrix([0, half_length, 0]),
        length_direction=Matrix([0, 1, 0]),
        width_direction=Matrix([-1, 0, 0])
    ), use_round_timbers)

    house_arrangement = CrossJointTimberArrangement(
        timber1=housing_timber,
        timber2=housed_timber
    )
    joint = cut_plain_cross_lap_house_joint(house_arrangement)

    return joint


def make_cross_lap_joint_example(position: V3, use_round_timbers=False) -> Joint:
    """
    Create a cross lap joint where two timbers cross each other.
    Each timber has a relief cut halfway through (cut_ratio=0.5) so they fit together flush.
    """
    half_length = TIMBER_LENGTH / 2
    half_height = TIMBER_HEIGHT / 2

    timberA = _maybe_round_timber(create_timber(
        ticket="CrossLap_TimberA",
        length=TIMBER_LENGTH,
        size=TIMBER_SIZE_2D,
        bottom_position=position - Matrix([half_length, 0, 0]),
        length_direction=Matrix([1, 0, 0]),
        width_direction=Matrix([0, 1, 0])
    ), use_round_timbers)

    timberB = _maybe_round_timber(create_timber(
        ticket="CrossLap_TimberB",
        length=TIMBER_LENGTH,
        size=TIMBER_SIZE_2D,
        bottom_position=position - Matrix([0, half_length, 0]) + Matrix([0, 0, half_height]),
        length_direction=Matrix([0, 1, 0]),
        width_direction=Matrix([-1, 0, 0])
    ), use_round_timbers)

    joint = cut_plain_cross_lap_joint(
        CrossJointTimberArrangement(
            timber1=timberA,
            timber2=timberB,
            front_face_on_timber1=TimberLongFace.FRONT,
        ),
        cut_ratio=scalar(1, 2),
    )

    return joint


@pattern('cross/cut_plain_cross_lap_house_joint', name={"en": "Cross lap housing", "ja": "渡り腮"}, tags=["main"])
def cut_plain_cross_lap_house_joint_pattern() -> Frame:
    return Frame.from_joints([make_house_joint_example(create_v3(0, 0, 0))], name='Plain Cross Lap House Joint')


@pattern('cross/cut_plain_cross_lap_joint', name={"en": "Cross lap joint", "ja": "相欠き（十字）"})
def cut_plain_cross_lap_joint_pattern() -> Frame:
    return Frame.from_joints([make_cross_lap_joint_example(create_v3(0, 0, 0))], name='Plain Cross Lap Joint')


MOUTHS = kiwari(
    cut_ratio=kiwari.number(scalar(1, 2), minimum=0, maximum=1),
    timber_1_mouth_width=kiwari.length(inches(3), minimum=inches(1), maximum=inches(5)),
    timber_2_mouth_width=kiwari.length(inches(3), minimum=inches(1), maximum=inches(5)),
)


@pattern('cross/cut_cross_lap_joint', name={"en": "Cross lap joint with narrowed mouths", "ja": "相欠き（十字・胴付き）"}, kiwari=MOUTHS)
def cut_cross_lap_joint_pattern(k: Optional[Kiwari] = None) -> Joint:
    """Both mouths narrower than the timbers they receive, with the corners divided along diagonals."""
    k = MOUTHS.resolve(k)
    return cut_cross_lap_joint(
        create_canonical_example_cross_joint_timbers(lateral_offset=inches(2)),
        cut_ratio=k.number("cut_ratio"),
        timber_1_mouth_width=k.length("timber_1_mouth_width"),
        timber_2_mouth_width=k.length("timber_2_mouth_width"),
        relief=CrossLapJointDiagonalReliefConfig(),
    )


COG = kiwari(timber_1_mouth_width=kiwari.length(inches(3), minimum=inches(1), maximum=inches(5)))


@pattern('cross/cut_simple_cog_cross_lap_joint', name={"en": "Cog joint", "ja": "渡り腮（コグ）"}, kiwari=COG)
def cut_simple_cog_cross_lap_joint_pattern(k: Optional[Kiwari] = None) -> Joint:
    k = COG.resolve(k)
    return cut_simple_cog_cross_lap_joint(
        create_canonical_example_cross_joint_timbers(lateral_offset=inches(2)),
        timber_1_mouth_width=k.length("timber_1_mouth_width"),
    )


@pattern('cross/cut_practice_cross_lap_joint_with_X_shaped_notch', name={"en": "Cross-lap joint with mitered notch", "ja": "たすき掛渡腮"})
def cut_practice_cross_lap_joint_with_X_shaped_notch_pattern() -> Joint:
    """Timber2 lapped a sixth of its height over timber1, the crossing divided along its diagonals."""
    return cut_practice_cross_lap_joint_with_X_shaped_notch_on_face_aligned_timbers(
        create_canonical_example_cross_joint_timbers(lateral_offset=TIMBER_WIDTH * scalar(5, 6)))
