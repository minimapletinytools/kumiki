# Last checked on kumiki 0.9.11
"""
Example usage of basic joint construction functions
Uses canonical timber configurations from construction.py
"""

__title__ = {"en": "Basic joints", "ja": "基本の継手・仕口"}

from dataclasses import replace
from typing import Optional
from kumiki import Frame, Joint, Kiwari, create_v3, pattern
from kumiki.construction import ButtJointTimberArrangement, CornerJointTimberArrangement, CrossJointTimberArrangement
from kumiki.kiwari import kiwari
from kumiki.rule import mm, feet, Orientation, inches, Transform, scalar, create_v2, degrees, Matrix, sqrt, atan
from kumiki.timber import (
    Board, TimberEdge, TimberShortEdge, Timber, TimberEnd, TimberFace, TimberLongFace, Peg, Wedge,
    PegShape, create_timber,
    create_v3, V2, CutTimber, Frame
)
from kumiki.ticket import BoardTicket, TimberTicket, Ticket
from kumiki.joints.workshop.basic_joints import (
    cut_basic_mortise_and_tenon_joint,
    cut_basic_round_mortise_and_tenon_joint,
    cut_basic_dovetail_corner_joint,
    cut_basic_practice_hammerhead_corner_joint,
    cut_basic_practice_gooseneck_corner_joint,
    cut_basic_finger_corner_joint,
    cut_basic_finger_splice_joint,
    cut_basic_practice_mortise_and_tenon_corner_joint_on_plane_aligned_timbers,
    cut_basic_practice_roundover_decoration,
    cut_basic_practice_rounded_end_decoration,
    cut_basic_practice_rafter_tail_scallop_corner_end_decoration,
    cut_basic_tongue_and_groove_joint,
    cut_basic_practice_sliding_dovetail_joint_on_orthogonal_boards,
    cut_basic_plain_miter_joint,
    cut_basic_practice_simplified_rice_dumping_joint,
    cut_basic_plain_miter_joint_on_face_aligned_timbers,
    cut_basic_tongue_and_fork_corner_joint_on_plane_aligned_timbers,
    cut_basic_plain_butt_joint_on_face_aligned_timbers,
    cut_basic_plain_butt_splice_joint_on_aligned_timbers,
    cut_basic_practice_dovetail_keyed_butt_splice_joint_on_parallel_and_face_aligned_timbers,
    cut_basic_practice_hammerhead_keyed_butt_splice_joint_on_parallel_and_face_aligned_timbers,
    cut_basic_plain_cross_lap_joint,
    cut_basic_plain_cross_lap_house_joint,
    cut_basic_cross_lap_joint,
    cut_basic_simple_cog_cross_lap_joint,
    cut_basic_practice_cross_lap_joint_with_X_shaped_notch_on_face_aligned_timbers,
    cut_basic_splined_opposing_double_butt_joint_on_face_aligned_timbers,
    cut_basic_splined_opposing_double_butt_joint_on_face_aligned_timbers_with_stubby_tenons,
    cut_basic_plain_splice_lap_joint_on_aligned_timbers,
    cut_basic_mortise_and_tenon_joint,
    cut_basic_lapped_gooseneck_joint_on_aligned_timbers,
    cut_basic_half_lapped_stub_tenoned_dovetail_joint_on_face_aligned_timbers,
    cut_basic_half_lapped_dovetail_joint_on_face_aligned_timbers,
    cut_basic_dropin_dovetail_butt_joint_on_face_aligned_timbers,
    cut_basic_practice_blind_housed_dovetail_joint_on_plane_aligned_timbers,
    cut_basic_dropin_housed_butt_joint_on_face_aligned_timbers,
    cut_basic_mitered_and_keyed_lap_joint_on_plane_aligned_timbers,
    cut_basic_wedged_half_dovetail_mortise_and_tenon_joint_on_face_aligned_timbers,
    cut_basic_rebated_oblique_and_dadoed_scarf_joint_on_parallel_and_face_aligned_timbers,
    cut_basic_practice_four_face_oblique_scarf_joint_on_coaxial_matched_timbers,
    cut_basic_practice_double_faced_halved_rebated_and_oblique_scarf_joint_on_coaxial_matched_timbers,
    cut_basic_practice_four_sided_gooseneck_with_dadoes_splice_joint_on_coaxial_matched_timbers,
    cut_basic_practice_four_sided_dovetail_splice_joint_on_coaxial_matched_timbers,
    cut_basic_plus_shaped_stub_mortise_and_tenon_splice_joint_on_coaxial_matched_timbers,
    cut_basic_practice_x_shaped_dadoed_scarf_joint_on_coaxial_matched_timbers,
    cut_basic_practice_diagonal_gooseneck_with_dadoes_splice_joint_on_coaxial_matched_timbers,
    cut_basic_practice_blind_dadoed_and_rebated_scarf_joint_on_parallel_and_face_aligned_timbers,
    cut_basic_practice_blind_dadoed_and_rebated_scarf_joint_on_coaxial_matched_square_timbers,
    cut_basic_practice_L_shaped_dadoed_and_rebated_scarf_joint_on_coaxial_matched_timbers,
    cut_basic_practice_L_shaped_dadoed_and_rebated_scarf_joint_on_coaxial_matched_square_timbers,
    cut_basic_practice_stub_tenoned_scarf_joint_on_aligned_timbers,
    cut_basic_practice_tusked_mortise_and_tenon_joint_on_plane_aligned_timbers,
    cut_basic_practice_nuki_joint_on_plane_aligned_timbers,
    cut_basic_nuki_end_joint_on_face_aligned_timbers,
)
from kumiki.example_shavings import (
    create_canonical_example_brace_joint_timbers,
    ROUND_STOCK,
    RoundTimberConfig,
    create_canonical_example_corner_joint_timbers,
    create_canonical_example_tri_corner_timbers,
    create_canonical_example_right_angle_corner_joint_timbers,
    create_canonical_example_butt_joint_timbers,
    create_canonical_example_splice_joint_timbers,
    create_canonical_example_cross_joint_timbers,
    create_canonical_example_opposing_double_butt_joint_timbers,
    _CANONICAL_EXAMPLE_TIMBER_LENGTH,
    _CANONICAL_EXAMPLE_TIMBER_SIZE,
)


# These two ask the round-stock question plus one of their own, so they
# declare it rather than sharing ROUND_STOCK -- same key name either way.
MORTISE_AND_TENON_OPTIONS = kiwari(
    round_timbers=kiwari.flag(False, about="Cut the joint on round stock instead of square"),
    pegged=kiwari.flag(False, about="Drive a peg through the tenon"),
)

WEDGED_DOVETAIL_OPTIONS = kiwari(
    round_timbers=kiwari.flag(False, about="Cut the joint on round stock instead of square"),
)


def _maybe_round_timber_config(use_round_timbers: bool):
    if not use_round_timbers:
        return None
    return RoundTimberConfig(
        diameter=max(_CANONICAL_EXAMPLE_TIMBER_SIZE[0], _CANONICAL_EXAMPLE_TIMBER_SIZE[1]) * sqrt(2)
    )


@pattern("basic_joints/practice_simplified_rice_dumping_joint", name={"en": "Simplified rice dumpling joint (practice)", "ja": "粽角榫（簡易練習版）"})
def example_basic_practice_simplified_rice_dumping_joint() -> Joint:
    return cut_basic_practice_simplified_rice_dumping_joint(create_canonical_example_tri_corner_timbers())


@pattern("basic_joints/miter_joint/angled", name={"en": "Angled miter", "ja": "斜めの留め"}, tags=["main"])
def example_basic_miter_joint(position=None) -> Joint:
    """
    Create a basic miter joint using canonical corner joint timbers at a 120-degree angle.
    """
    if position is None:
        position = create_v3(0, 0, 0)

    arrangement = create_canonical_example_corner_joint_timbers(
        corner_angle=degrees(120),
        position=position,
    )
    joint = cut_basic_plain_miter_joint(arrangement)

    return joint


@pattern("basic_joints/miter_joint/face_aligned", name={"en": "Face-aligned miter", "ja": "面を揃えた留め"})
def example_basic_miter_joint_face_aligned(position=None) -> Joint:
    """
    Create a basic miter joint on face-aligned timbers using canonical corner joint timbers.
    """
    if position is None:
        position = create_v3(0, 0, 0)

    arrangement = create_canonical_example_right_angle_corner_joint_timbers(position)
    joint = cut_basic_plain_miter_joint_on_face_aligned_timbers(arrangement)

    return joint


@pattern("basic_joints/tongue_and_fork_corner_joint", name={"en": "Tongue and fork corner joint", "ja": "隅の組手"})
def example_basic_tongue_and_fork_joint(position=None) -> Joint:
    """
    Create a basic tongue-and-fork corner joint using canonical corner joint timbers.
    """
    if position is None:
        position = create_v3(0, 0, 0)

    arrangement = create_canonical_example_right_angle_corner_joint_timbers(position)
    joint = cut_basic_tongue_and_fork_corner_joint_on_plane_aligned_timbers(arrangement)

    return joint


@pattern("basic_joints/plain_butt_joint/face_aligned", name={"en": "Face-aligned butt joint", "ja": "面を揃えた突き付け"}, kiwari=ROUND_STOCK)
def example_basic_butt_joint(k: Optional[Kiwari]=None, *, position=None) -> Joint:
    """
    Create a basic butt joint using canonical butt joint timbers.
    """
    use_round_timbers = ROUND_STOCK.resolve(k).flag("round_timbers")
    if position is None:
        position = create_v3(0, 0, 0)

    arrangement = create_canonical_example_butt_joint_timbers(
        position, timber_config=_maybe_round_timber_config(use_round_timbers)
    )
    joint = cut_basic_plain_butt_joint_on_face_aligned_timbers(arrangement)

    return joint


FINGER_STOCK = kiwari(
    width=kiwari.length(mm(84), minimum=mm(1)),
    thickness=kiwari.length(mm(18), minimum=mm(1)),
)


@pattern("basic_joints/finger_corner_joint", name={"en": "Box corner", "ja": "あられ組み"}, kiwari=FINGER_STOCK)
def basic_finger_corner(k: Optional[Kiwari] = None) -> Joint:
    """Cut a box corner sized from the boards."""
    k = FINGER_STOCK.resolve(k)
    arrangement = create_canonical_example_right_angle_corner_joint_timbers(
        timber_size=create_v2(k.length("width"), k.length("thickness")), timber_length=mm(115))
    return cut_basic_finger_corner_joint(arrangement)


@pattern("basic_joints/finger_splice_joint", name={"en": "Finger splice", "ja": "フィンガージョイント"}, kiwari=FINGER_STOCK)
def basic_finger_splice(k: Optional[Kiwari] = None) -> Joint:
    """Splice two boards with an overlap sized from the fingers."""
    k = FINGER_STOCK.resolve(k)
    arrangement = create_canonical_example_splice_joint_timbers(
        timber_size=create_v2(k.length("thickness"), k.length("width")), timber_length=mm(100))
    return cut_basic_finger_splice_joint(replace(arrangement, front_face_on_timber1=TimberLongFace.FRONT))


@pattern("basic_joints/butt_splice_joint", name={"en": "Butt splice", "ja": "突き付け継ぎ"})
def example_basic_butt_splice_joint(position=None) -> Joint:
    """
    Create a basic butt splice joint using canonical splice joint timbers.
    """
    if position is None:
        position = create_v3(0, 0, 0)

    arrangement = create_canonical_example_splice_joint_timbers(position)
    joint = cut_basic_plain_butt_splice_joint_on_aligned_timbers(arrangement)

    return joint


@pattern("basic_joints/dovetail_keyed_butt_splice_joint", name={"en": "Dovetail keyed butt splice", "ja": "千切り継ぎ"})
def example_basic_dovetail_keyed_butt_splice_joint(position=None) -> Joint:
    """
    Create a basic dovetail keyed butt splice (千切り継ぎ / Chigiri Tsugi) using canonical splice
    joint timbers.
    """
    return cut_basic_practice_dovetail_keyed_butt_splice_joint_on_parallel_and_face_aligned_timbers(
        create_canonical_example_splice_joint_timbers(position)
    )


@pattern("basic_joints/hammerhead_keyed_butt_splice_joint", name={"en": "Hammerhead keyed butt splice", "ja": "ハンマーヘッド形の千切り継ぎ"})
def example_basic_hammerhead_keyed_butt_splice_joint(position=None) -> Joint:
    """
    Create a basic hammerhead keyed butt splice using canonical splice joint timbers.
    """
    return cut_basic_practice_hammerhead_keyed_butt_splice_joint_on_parallel_and_face_aligned_timbers(
        create_canonical_example_splice_joint_timbers(position)
    )


@pattern("basic_joints/cross_lap_joint", name={"en": "Cross lap joint", "ja": "相欠き（十字）"})
def example_basic_cross_lap_joint(position=None) -> Joint:
    """
    Create a basic cross lap joint using canonical cross joint timbers.
    """
    if position is None:
        position = create_v3(0, 0, 0)

    arrangement = create_canonical_example_cross_joint_timbers(position=position)
    joint = cut_basic_plain_cross_lap_joint(arrangement)

    return joint


@pattern("basic_joints/cross_lap_joint_with_mouths", name={"en": "Cross lap joint with narrowed mouths", "ja": "相欠き（十字・胴付き）"})
def example_basic_cross_lap_joint_with_mouths() -> Joint:
    arrangement = create_canonical_example_cross_joint_timbers(lateral_offset=inches(2))
    return cut_basic_cross_lap_joint(arrangement)


@pattern("basic_joints/simple_cog_cross_lap_joint", name={"en": "Cog joint", "ja": "渡り腮（コグ）"})
def example_basic_simple_cog_cross_lap_joint() -> Joint:
    arrangement = create_canonical_example_cross_joint_timbers(lateral_offset=inches(2))
    return cut_basic_simple_cog_cross_lap_joint(arrangement)


@pattern("basic_joints/cross_lap_joint_with_X_shaped_notch", name={"en": "Cross-lap joint with mitered notch", "ja": "たすき掛渡腮"})
def example_basic_cross_lap_joint_with_X_shaped_notch() -> Joint:
    """Create a cross lap with an X-shaped notch (たすき掛渡腮 / Tasuki Gake Watari Ago), the timbers overlapping by a sixth of their height."""
    arrangement = create_canonical_example_cross_joint_timbers(lateral_offset=inches(4) * scalar(5, 6))
    return cut_basic_practice_cross_lap_joint_with_X_shaped_notch_on_face_aligned_timbers(arrangement)


@pattern("basic_joints/house_joint", name={"en": "Housed joint", "ja": "大入れ"})
def example_basic_house_joint(position=None) -> Joint:
    """
    Create a basic house joint using canonical cross joint timbers.
    """
    if position is None:
        position = create_v3(0, 0, 0)

    # TODO offset
    arrangement = create_canonical_example_cross_joint_timbers(position=position, lateral_offset=inches(2))
    joint = cut_basic_plain_cross_lap_house_joint(arrangement)

    return joint


@pattern("basic_joints/splined_opposing_double_butt_joint/plain", name={"en": "Plain", "ja": "基本"})
def example_basic_splined_opposing_double_butt_joint(position=None) -> Joint:
    """
    Create a basic splined opposing double butt joint using canonical timbers.
    """
    if position is None:
        position = create_v3(0, 0, 0)

    arrangement = create_canonical_example_opposing_double_butt_joint_timbers(position)
    joint = cut_basic_splined_opposing_double_butt_joint_on_face_aligned_timbers(
        arrangement=arrangement,
        slot_facing_end_on_receiving_timber=TimberEnd.TOP,
    )

    return joint


@pattern("basic_joints/splined_opposing_double_butt_joint/with_stubby_tenons", name={"en": "With stub tenons", "ja": "短枘付き"})
def example_basic_splined_opposing_double_butt_joint_with_stubby_tenons(position=None) -> Joint:
    """
    Create a basic splined opposing double butt joint with three stubby tenons on each butt timber.
    """
    if position is None:
        position = create_v3(0, 0, 0)

    arrangement = create_canonical_example_opposing_double_butt_joint_timbers(position)
    return cut_basic_splined_opposing_double_butt_joint_on_face_aligned_timbers_with_stubby_tenons(
        arrangement=arrangement,
        slot_facing_end_on_receiving_timber=TimberEnd.TOP,
    )


@pattern("basic_joints/splice_lap_joint", name={"en": "Splice half-lap", "ja": "相欠き継ぎ"})
def example_basic_splice_lap_joint(position=None) -> Joint:
    """
    Create a basic splice lap joint using canonical splice joint timbers.
    """
    if position is None:
        position = create_v3(0, 0, 0)

    from kumiki.construction import SpliceJointTimberArrangement
    arrangement = create_canonical_example_splice_joint_timbers(position)
    joint = cut_basic_plain_splice_lap_joint_on_aligned_timbers(
        SpliceJointTimberArrangement(
            timber1=arrangement.timber1,
            timber2=arrangement.timber2,
            timber1_end=arrangement.timber1_end,
            timber2_end=arrangement.timber2_end,
            front_face_on_timber1=TimberLongFace.FRONT,
        )
    )
    return joint


@pattern("basic_joints/mortise_and_tenon/face_aligned", name={"en": "Face-aligned mortise and tenon", "ja": "面を揃えた枘差し"}, tags=["main"], kiwari=MORTISE_AND_TENON_OPTIONS)
def example_basic_mortise_and_tenon_joint(k: Optional[Kiwari]=None, *, position=None) -> Joint:
    """
    Create a basic mortise and tenon joint using canonical butt joint timbers.
    """
    k = MORTISE_AND_TENON_OPTIONS.resolve(k)
    use_round_timber = k.flag("round_timbers")
    use_peg = k.flag("pegged")
    if position is None:
        position = create_v3(0, 0, 0)

    arrangement = create_canonical_example_butt_joint_timbers(
        position, timber_config=_maybe_round_timber_config(use_round_timber)
    )
    joint = cut_basic_mortise_and_tenon_joint(arrangement, use_peg=use_peg)

    return joint


@pattern("basic_joints/wedged_half_dovetail_mortise_and_tenon", name={"en": "Wedged half-dovetail mortise and tenon", "ja": "楔付き片蟻の枘差し"}, tags=["main"], kiwari=WEDGED_DOVETAIL_OPTIONS)
def example_basic_wedged_half_dovetail_mortise_and_tenon_joint(k: Optional[Kiwari]=None, *, position=None) -> Joint:
    """
    Create a basic wedged half-dovetail mortise and tenon joint using canonical butt joint timbers.
    """
    k = WEDGED_DOVETAIL_OPTIONS.resolve(k)
    use_round_timbers = k.flag("round_timbers")
    if position is None:
        position = create_v3(0, 0, 0)

    arrangement = create_canonical_example_butt_joint_timbers(
        position, timber_config=_maybe_round_timber_config(use_round_timbers)
    )
    joint = cut_basic_wedged_half_dovetail_mortise_and_tenon_joint_on_face_aligned_timbers(
        tenon_timber=arrangement.butt_timber,
        mortise_timber=arrangement.receiving_timber,
        tenon_end=arrangement.butt_timber_end,
    )

    return joint


@pattern("basic_joints/lapped_gooseneck_joint", name={"en": "Lapped gooseneck splice", "ja": "腰掛鎌継ぎ"})
def example_basic_lapped_gooseneck_joint(position=None) -> Joint:
    """
    Create a basic lapped gooseneck joint.
    Uses canonical splice joint timbers (parallel timbers meeting at position).

    No round-timber toggle: cut_basic_lapped_gooseneck_joint_on_aligned_timbers
    requires a rectangular Timber (it derives gooseneck proportions from the
    timber's size), so it asserts against RoundTimber.
    """
    arrangement = create_canonical_example_splice_joint_timbers(position)
    joint = cut_basic_lapped_gooseneck_joint_on_aligned_timbers(
        gooseneck_timber=arrangement.timber2,
        receiving_timber=arrangement.timber1,
        receiving_timber_end=arrangement.timber1_end,
        gooseneck_timber_face=TimberLongFace.RIGHT,
    )
    return joint


@pattern("basic_joints/lapped_dovetail_joint", name={"en": "Lapped dovetail splice", "ja": "腰掛目違い蟻継ぎ"})
def example_basic_lapped_dovetail_joint(position=None) -> Joint:
    """A lapped dovetail splice on canonical splice timbers, with every size derived from the timbers."""
    arrangement = create_canonical_example_splice_joint_timbers(position)
    return cut_basic_half_lapped_stub_tenoned_dovetail_joint_on_face_aligned_timbers(
        replace(arrangement, front_face_on_timber1=TimberLongFace.RIGHT))


@pattern("basic_joints/lapped_dovetail_joint_without_stub_tenon", name={"en": "Lapped dovetail splice without stub tenon", "ja": "腰掛蟻継ぎ"})
def example_basic_lapped_dovetail_joint_without_stub_tenon(position=None) -> Joint:
    """A lapped dovetail splice with a plain lap, with every size derived from the timbers."""
    arrangement = create_canonical_example_splice_joint_timbers(position)
    return cut_basic_half_lapped_dovetail_joint_on_face_aligned_timbers(
        replace(arrangement, front_face_on_timber1=TimberLongFace.RIGHT))


@pattern("basic_joints/blind_housed_dovetail_joint", name={"en": "Blind housed dovetail joint", "ja": "寄せ蟻枘仕口"})
def example_basic_blind_housed_dovetail_joint(position=None) -> Joint:
    """Create a basic blind housed dovetail (寄せ蟻枘仕口 / Yose Ari Hozo Shiguchi) on the canonical butt joint timbers."""
    return cut_basic_practice_blind_housed_dovetail_joint_on_plane_aligned_timbers(
        create_canonical_example_butt_joint_timbers(position))


@pattern("basic_joints/dropin_dovetail_butt_joint", name={"en": "Drop-in dovetail butt joint", "ja": "蟻落し"})
def example_basic_dropin_dovetail_butt_joint(position=None) -> Joint:
    """
    Create a basic housed dovetail butt joint.
    Uses canonical butt joint timbers (receiving along X, butt/dovetail along Y).
    """
    arrangement = create_canonical_example_butt_joint_timbers(position)
    # Face perpendicular to receiving timber length (X): use RIGHT (normal +Z) on butt timber
    dovetail_timber_face = TimberLongFace.RIGHT
    receiving_timber_shoulder_inset = inches(1)  # 1 inch inset

    joint = cut_basic_dropin_dovetail_butt_joint_on_face_aligned_timbers(
        replace(arrangement, front_face_on_butt_timber=dovetail_timber_face),
        receiving_timber_shoulder_inset=receiving_timber_shoulder_inset,
    )
    return joint


@pattern("basic_joints/dropin_housed_butt_joint", name={"en": "Drop-in housed butt joint", "ja": "大入れ仕口"})
def example_basic_dropin_housed_butt_joint(position=None) -> Joint:
    """
    Create a basic housed drop-in butt joint.
    Uses canonical butt joint timbers (receiving along X, butt/housed along Y).
    """
    arrangement = create_canonical_example_butt_joint_timbers(position)
    # Face perpendicular to receiving timber length (X): use RIGHT (normal +Z) on butt timber
    housed_timber_face = TimberLongFace.RIGHT
    receiving_timber_shoulder_inset = inches(1)  # 1 inch inset

    joint = cut_basic_dropin_housed_butt_joint_on_face_aligned_timbers(
        housed_timber=arrangement.butt_timber,
        receiving_timber=arrangement.receiving_timber,
        housed_timber_end=arrangement.butt_timber_end,
        housed_timber_face=housed_timber_face,
        receiving_timber_shoulder_inset=receiving_timber_shoulder_inset,
    )
    return joint


@pattern("basic_joints/mitered_and_keyed_lap_joint", name={"en": "Mitered and keyed corner lap", "ja": "箱相欠き車知栓仕口"})
def example_basic_mitered_and_keyed_lap_joint(position=None) -> Joint:
    """
    Create a basic mitered and keyed lap joint using canonical corner joint timbers.
    """
    if position is None:
        position = create_v3(0, 0, 0)

    arrangement = create_canonical_example_right_angle_corner_joint_timbers(position)
    joint = cut_basic_mitered_and_keyed_lap_joint_on_plane_aligned_timbers(
        arrangement=arrangement
    )
    
    return joint


@pattern("basic_joints/half_blind_tenoned_dadoed_rabbeted_scarf_joint", name={"en": "Half-blind tenoned dadoed rabbeted scarf", "ja": "金輪継ぎ"})
def example_basic_half_blind_tenoned_dadoed_rabbeted_scarf_joint(position=None) -> Joint:
    """
    Create a basic half-blind tenoned, dadoed, rabbeted scarf joint (金輪継ぎ / Kanawa Tsugi)
    using canonical splice joint timbers.
    """
    if position is None:
        position = create_v3(0, 0, 0)

    from kumiki.construction import SpliceJointTimberArrangement
    arrangement = create_canonical_example_splice_joint_timbers(position)
    joint = cut_basic_rebated_oblique_and_dadoed_scarf_joint_on_parallel_and_face_aligned_timbers(
        SpliceJointTimberArrangement(
            timber1=arrangement.timber1,
            timber2=arrangement.timber2,
            timber1_end=arrangement.timber1_end,
            timber2_end=arrangement.timber2_end,
            front_face_on_timber1=TimberLongFace.FRONT,
        )
    )
    return joint


@pattern("basic_joints/four_face_oblique_scarf_joint", name={"en": "Four-face oblique scarf", "ja": "四方いすか継ぎ"})
def example_basic_four_face_oblique_scarf_joint(position=None) -> Joint:
    """
    Create a basic four-face oblique scarf (四方いすか継ぎ / Shiho Isuka Tsugi) using canonical
    splice joint timbers.
    """
    return cut_basic_practice_four_face_oblique_scarf_joint_on_coaxial_matched_timbers(
        create_canonical_example_splice_joint_timbers(position)
    )


@pattern("basic_joints/double_faced_halved_oblique_scarf_joint", name={"en": "Double-faced halved oblique scarf", "ja": "いすか継ぎ"})
def example_basic_double_faced_halved_oblique_scarf_joint(position=None) -> Joint:
    """
    Create a basic double-faced halved, rebated and oblique scarf (いすか継ぎ / Isuka Tsugi) using
    canonical splice joint timbers.
    """
    return cut_basic_practice_double_faced_halved_rebated_and_oblique_scarf_joint_on_coaxial_matched_timbers(
        create_canonical_example_splice_joint_timbers(position)
    )


@pattern("basic_joints/four_sided_gooseneck_splice_joint", name={"en": "Four-sided gooseneck splice", "ja": "四方鎌継ぎ"})
def example_basic_four_sided_gooseneck_splice_joint(position=None) -> Joint:
    """
    Create a basic four-sided gooseneck splice (四方鎌継ぎ / Shiho Kama Tsugi) using canonical
    splice joint timbers.
    """
    return cut_basic_practice_four_sided_gooseneck_with_dadoes_splice_joint_on_coaxial_matched_timbers(
        create_canonical_example_splice_joint_timbers(position)
    )


@pattern("basic_joints/four_sided_dovetail_splice_joint", name={"en": "Four-sided dovetail splice", "ja": "四方蟻継ぎ"})
def example_basic_four_sided_dovetail_splice_joint(position=None) -> Joint:
    """
    Create a basic four-sided dovetail splice (四方蟻継ぎ / Shiho Ari Tsugi) using canonical
    splice joint timbers.
    """
    return cut_basic_practice_four_sided_dovetail_splice_joint_on_coaxial_matched_timbers(
        create_canonical_example_splice_joint_timbers(position)
    )


@pattern("basic_joints/plus_shaped_stub_mortise_and_tenon_splice_joint", name={"en": "Plus-shaped stub tenon splice", "ja": "目違い継ぎ"})
def example_basic_plus_shaped_stub_mortise_and_tenon_splice_joint(position=None) -> Joint:
    """
    Create a basic plus-shaped stub mortise and tenon splice (目違い継ぎ / Mechigai Tsugi) using
    canonical splice joint timbers.
    """
    return cut_basic_plus_shaped_stub_mortise_and_tenon_splice_joint_on_coaxial_matched_timbers(
        create_canonical_example_splice_joint_timbers(position)
    )


@pattern("basic_joints/x_shaped_dadoed_scarf_joint", name={"en": "X-shaped dadoed scarf", "ja": "貝の口継ぎ"})
def example_basic_x_shaped_dadoed_scarf_joint(position=None) -> Joint:
    """
    Create a basic X-shaped dadoed scarf (貝の口継ぎ / Kai No Kuchi Tsugi) using canonical splice
    joint timbers.
    """
    return cut_basic_practice_x_shaped_dadoed_scarf_joint_on_coaxial_matched_timbers(
        create_canonical_example_splice_joint_timbers(position)
    )


@pattern("basic_joints/diagonal_gooseneck_splice_joint", name={"en": "Diagonal gooseneck splice", "ja": "隅二方鎌継ぎ"})
def example_basic_diagonal_gooseneck_splice_joint(position=None) -> Joint:
    """
    Create a basic diagonal gooseneck splice (隅二方鎌継ぎ / Sumi Niho Kama Tsugi) using canonical
    splice joint timbers.
    """
    return cut_basic_practice_diagonal_gooseneck_with_dadoes_splice_joint_on_coaxial_matched_timbers(
        create_canonical_example_splice_joint_timbers(position)
    )


@pattern("basic_joints/blind_dadoed_and_rebated_scarf_joint", name={"en": "Blind dadoed and rebated scarf", "ja": "隠し金輪継ぎ"})
def example_basic_blind_dadoed_and_rebated_scarf_joint(position=None) -> Joint:
    """
    Create a basic blind dadoed and rebated scarf (隠し金輪継ぎ / Kakushi Kanawa Tsugi) on 3.5"x5.5"
    splice timbers, its scarf showing on the 5.5" front face and the 3.5" upward face.
    """
    return cut_basic_practice_blind_dadoed_and_rebated_scarf_joint_on_parallel_and_face_aligned_timbers(replace(
        create_canonical_example_splice_joint_timbers(position, timber_size=create_v2(inches(11, 2), inches(7, 2))),
        front_face_on_timber1=TimberLongFace.FRONT,
        top_face_on_timber1=TimberLongFace.RIGHT,
    ))


@pattern("basic_joints/hako_kakushi_tsugi", name={"en": "Blind dadoed and rebated scarf on square timbers", "ja": "箱隠し継ぎ"})
def example_basic_hako_kakushi_tsugi(position=None) -> Joint:
    """
    Create a basic hako kakushi tsugi (箱隠し継ぎ) on 4"x4" splice timbers: the blind dadoed and rebated
    scarf, which this function allows only on coaxial, square timbers.
    """
    return cut_basic_practice_blind_dadoed_and_rebated_scarf_joint_on_coaxial_matched_square_timbers(replace(
        create_canonical_example_splice_joint_timbers(position, timber_size=create_v2(inches(4), inches(4))),
        front_face_on_timber1=TimberLongFace.FRONT,
        top_face_on_timber1=TimberLongFace.RIGHT,
    ))


@pattern("basic_joints/L_shaped_dadoed_and_rebated_scarf_joint/square_timbers", name={"en": "L-shaped dadoed and rebated scarf", "ja": "箱栓継ぎ"})
def example_basic_L_shaped_dadoed_and_rebated_scarf_joint(position=None) -> Joint:
    """
    Create a basic L-shaped dadoed and rebated scarf (箱栓継ぎ / Hakosen Tsugi) on 4"x4" splice
    timbers, its scarfs showing on the front face and the upward face.
    """
    return cut_basic_practice_L_shaped_dadoed_and_rebated_scarf_joint_on_coaxial_matched_square_timbers(replace(
        create_canonical_example_splice_joint_timbers(position, timber_size=create_v2(inches(4), inches(4))),
        front_face_on_timber1=TimberLongFace.FRONT,
        top_face_on_timber1=TimberLongFace.RIGHT,
    ))


@pattern("basic_joints/L_shaped_dadoed_and_rebated_scarf_joint/oblong_timbers",
         name={"en": "L-shaped dadoed and rebated scarf on oblong timbers", "ja": "箱栓継ぎ（長方形断面）"})
def example_basic_L_shaped_dadoed_and_rebated_scarf_joint_on_oblong_timbers(position=None) -> Joint:
    """
    Create a basic L-shaped dadoed and rebated scarf on 3.5"x5.5" splice timbers, its scarfs showing
    on the 5.5" front face and the 3.5" upward face.
    """
    return cut_basic_practice_L_shaped_dadoed_and_rebated_scarf_joint_on_coaxial_matched_timbers(replace(
        create_canonical_example_splice_joint_timbers(position, timber_size=create_v2(inches(11, 2), inches(7, 2))),
        front_face_on_timber1=TimberLongFace.FRONT,
        top_face_on_timber1=TimberLongFace.RIGHT,
    ))


@pattern("basic_joints/stub_tenoned_scarf_joint", name={"en": "Stub tenoned scarf", "ja": "台持ち継ぎ"})
def example_basic_stub_tenoned_scarf_joint(position=None) -> Joint:
    """
    Create a basic stub tenoned scarf (台持ち継ぎ / Daimochi Tsugi) on 4"x5" splice timbers on edge,
    its scarf showing on the 5" front face and timber2 dropping on from above.
    """
    return cut_basic_practice_stub_tenoned_scarf_joint_on_aligned_timbers(replace(
        create_canonical_example_splice_joint_timbers(position, timber_size=create_v2(inches(5), inches(4))),
        front_face_on_timber1=TimberLongFace.FRONT,
        top_face_on_timber1=TimberLongFace.RIGHT,
    ))


@pattern("basic_joints/tusked_mortise_and_tenon", name={"en": "Tusked through mortise and tenon", "ja": "割り楔の通し枘"})
def example_basic_tusked_mortise_and_tenon_joint(position=None) -> Joint:
    """
    Create a basic tusked through mortise-and-tenon joint using canonical butt joint timbers.
    All sizing (tenon dimensions, stickout, and tusk shape) is derived automatically from the
    arrangement.
    """
    if position is None:
        position = create_v3(0, 0, 0)

    arrangement = create_canonical_example_butt_joint_timbers(position)
    joint = cut_basic_practice_tusked_mortise_and_tenon_joint_on_plane_aligned_timbers(
        arrangement=arrangement
    )
    return joint


def _nuki_post() -> Timber:
    return create_timber(length=inches(30), size=create_v2(inches(5), inches(5)),
        bottom_position=create_v3(0, 0, 0),
        length_direction=create_v3(0, 0, 1), width_direction=create_v3(1, 0, 0), ticket="post")


@pattern("basic_joints/nuki_joint", name={"en": "Nuki joint", "ja": "貫"})
def example_basic_nuki_joint() -> Joint:
    """A 1.5"x4" nuki through a 5"x5" post, with every size derived from the two timbers."""
    nuki = create_timber(length=inches(24), size=create_v2(inches(3, 2), inches(4)),
        bottom_position=create_v3(-inches(6), 0, inches(15)),
        length_direction=create_v3(1, 0, 0), width_direction=create_v3(0, 1, 0), ticket="nuki")
    return cut_basic_practice_nuki_joint_on_plane_aligned_timbers(
        CrossJointTimberArrangement(timber1=_nuki_post(), timber2=nuki))


@pattern("basic_joints/nuki_end_joint", name={"en": "Nuki end joint", "ja": "下げ鎌"})
def example_basic_nuki_end_joint() -> Joint:
    """A 1.5"x4" nuki ending in a 5"x5" post, with every size derived from the two timbers."""
    nuki = create_timber(length=inches(20), size=create_v2(inches(3, 2), inches(4)),
        bottom_position=create_v3(inches(5, 2), 0, inches(15)),
        length_direction=create_v3(1, 0, 0), width_direction=create_v3(0, 1, 0), ticket="nuki")
    return cut_basic_nuki_end_joint_on_face_aligned_timbers(
        ButtJointTimberArrangement(butt_timber=nuki, receiving_timber=_nuki_post(), butt_timber_end=TimberEnd.BOTTOM))


from kumiki.joints.workshop.basic_joints import (
    cut_basic_plain_butt_joint,
    cut_basic_tongue_and_fork_butt_joint_on_plane_aligned_timbers,
    cut_basic_plain_corner_lap_joint_on_plane_aligned_timbers,
    cut_basic_multi_cross_lap_joint_on_plane_aligned_timbers,
)
from kumiki import KUMIKI_PATTERN_FOLDERS, pattern_folders

pattern_folders(KUMIKI_PATTERN_FOLDERS)


@pattern("basic_joints/plain_butt_joint/angled", name={"en": "Angled butt joint", "ja": "斜めの突き付け"})
def basic_plain_butt_angled() -> Joint:
    """Cut a plain butt joint on a brace arrangement."""
    from kumiki.example_shavings import create_canonical_example_brace_joint_timbers
    from kumiki.construction import ButtJointTimberArrangement
    brace = create_canonical_example_brace_joint_timbers()
    return cut_basic_plain_butt_joint(ButtJointTimberArrangement(
        brace.brace_timber, brace.timber1, TimberEnd.BOTTOM))


@pattern("basic_joints/tongue_and_fork_butt_joint", name={"en": "Tongue and fork butt joint", "ja": "T字の組手"})
def basic_tongue_and_fork_butt() -> Joint:
    """Cut a tongue-and-fork butt joint with default proportions."""
    return cut_basic_tongue_and_fork_butt_joint_on_plane_aligned_timbers(
        create_canonical_example_butt_joint_timbers())


@pattern("basic_joints/plain_corner_lap_joint", name={"en": "Corner lap joint", "ja": "隅の相欠き"})
def basic_corner_lap() -> Joint:
    """Cut a half-depth corner lap."""
    return cut_basic_plain_corner_lap_joint_on_plane_aligned_timbers(
        create_canonical_example_corner_joint_timbers(corner_angle=degrees(120)))


@pattern("basic_joints/multi_cross_lap_joint", name={"en": "Multiple cross lap joint", "ja": "多段の相欠き（十字）"})
def basic_multi_cross_lap() -> Joint:
    """Cut uniformly spaced laps in a two-member chain."""
    arrangement = create_canonical_example_cross_joint_timbers()
    return cut_basic_multi_cross_lap_joint_on_plane_aligned_timbers(
        [arrangement.timber1, arrangement.timber2], TimberFace.RIGHT)


DOVETAIL_LAYOUT = kiwari(
    span=kiwari.length(inches(8), minimum=inches(2), maximum=inches(24),
                      about="Layout width; tail count and sizes are derived automatically"),
)


def _dovetail_arrangement(k: Optional[Kiwari]) -> CornerJointTimberArrangement:
    k = DOVETAIL_LAYOUT.resolve(k)
    arrangement = create_canonical_example_right_angle_corner_joint_timbers()
    face = arrangement.front_face_on_timber1
    assert face is not None
    direction = arrangement.timber1.get_face_direction_global(face)
    timbers = []
    for timber in (arrangement.timber1, arrangement.timber2):
        own_face = timber.get_closest_oriented_long_face_from_global_direction(direction)
        index = timber.get_size_index_in_long_face_normal_axis(own_face)
        sizes = [timber.size[0], timber.size[1]]
        sizes[index] = k.length("span")
        timbers.append(replace(timber, size=create_v2(*sizes)))
    return replace(arrangement, timber1=timbers[0], timber2=timbers[1])


def _angled_butt() -> ButtJointTimberArrangement:
    brace = create_canonical_example_brace_joint_timbers()
    return ButtJointTimberArrangement(brace.brace_timber, brace.timber1, TimberEnd.BOTTOM)


@pattern("basic_joints/mortise_and_tenon/angled", name={"en": "Angled mortise and tenon", "ja": "斜めの枘差し"})
def rectangular_tenon() -> Joint:
    return cut_basic_mortise_and_tenon_joint(_angled_butt())


@pattern("basic_joints/round_mortise_and_tenon/angled", name={"en": "Angled round mortise and tenon", "ja": "斜めの丸枘差し"})
def round_tenon() -> Joint:
    return cut_basic_round_mortise_and_tenon_joint(_angled_butt())


@pattern("basic_joints/round_mortise_and_tenon/face_aligned", name={"en": "Face-aligned round mortise and tenon", "ja": "面を揃えた丸枘差し"})
def example_basic_round_mortise_and_tenon_joint() -> Joint:
    return cut_basic_round_mortise_and_tenon_joint(create_canonical_example_butt_joint_timbers())


@pattern("basic_joints/dovetail_corner_joint/through", name={"en": "Through dovetail", "ja": "通し蟻組み"}, kiwari=DOVETAIL_LAYOUT)
def dovetail_corner(k: Optional[Kiwari] = None) -> Joint:
    return cut_basic_dovetail_corner_joint(_dovetail_arrangement(k))


@pattern("basic_joints/hammerhead_corner_joint", name={"en": "Hammerhead corner", "ja": "木口蟻"})
def hammerhead_corner() -> Joint:
    return cut_basic_practice_hammerhead_corner_joint(create_canonical_example_right_angle_corner_joint_timbers())


@pattern("basic_joints/gooseneck_corner_joint", name={"en": "Gooseneck corner", "ja": "鎌枘組み"})
def gooseneck_corner() -> Joint:
    return cut_basic_practice_gooseneck_corner_joint(create_canonical_example_right_angle_corner_joint_timbers())


@pattern("basic_joints/mortise_and_tenon_corner_joint", name={"en": "Mortise and tenon corner joint", "ja": "隅の枘差し"})
def corner_tenon() -> Joint:
    return cut_basic_practice_mortise_and_tenon_corner_joint_on_plane_aligned_timbers(
        create_canonical_example_corner_joint_timbers(corner_angle=degrees(120)))


def _decorative_timber() -> Timber:
    return Timber(length=feet(4), size=create_v2(inches(4), inches(6)),
                  transform=Transform.identity(), ticket=TimberTicket(path="timber"))


@pattern("basic_joints/decorative_roundover", name={"en": "Roundover", "ja": "角の丸面"})
def roundover() -> Joint:
    return cut_basic_practice_roundover_decoration(
        _decorative_timber(), list(TimberEdge))


@pattern("basic_joints/decorative_rounded_end", name={"en": "Rounded end", "ja": "丸く納めた木口"})
def rounded_end() -> Joint:
    return cut_basic_practice_rounded_end_decoration(
        _decorative_timber(), TimberFace.RIGHT, TimberFace.TOP)


@pattern("basic_joints/decorative_rafter_tail_scallop", name={"en": "Rafter tail scallop", "ja": "垂木鼻の繰り形"})
def rafter_tail() -> Joint:
    return cut_basic_practice_rafter_tail_scallop_corner_end_decoration(
        _decorative_timber(), TimberShortEdge.TOP_BACK)


@pattern("basic_joints/tongue_and_groove", name={"en": "Tongue and groove", "ja": "本実"})
def tongue_and_groove() -> Joint:
    board_size = create_v2(inches(7), inches(3, 4))
    tongue = Board(length=feet(4), size=board_size, transform=Transform.identity(),
                   ticket=BoardTicket(path="tongue"))
    groove = Board(length=feet(4), size=board_size,
                   transform=Transform(position=create_v3(inches(6), 0, 0),
                                       orientation=Orientation.identity()),
                   ticket=BoardTicket(path="groove"))
    return cut_basic_tongue_and_groove_joint(tongue, groove)


@pattern("basic_joints/sliding_dovetail/side_to_face", name={"en": "Side to face", "ja": "側面から平面へ"})
def sliding_dovetail() -> Joint:
    from kumiki.example_shavings import create_canonical_example_board_butt_joint_boards_side_to_face
    return cut_basic_practice_sliding_dovetail_joint_on_orthogonal_boards(
        create_canonical_example_board_butt_joint_boards_side_to_face())


@pattern("basic_joints/dovetail_corner_joint/half_blind", name={"en": "Half-blind dovetail", "ja": "包み蟻組み"}, kiwari=DOVETAIL_LAYOUT)
def half_blind_dovetail_corner(k: Optional[Kiwari] = None) -> Joint:
    return cut_basic_dovetail_corner_joint(_dovetail_arrangement(k), half_blind=True)
