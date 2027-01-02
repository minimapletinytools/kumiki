"""
Tests for the Japanese name aliases of joint functions
"""

import pytest
import kumiki

ALIASES = {
    "cut_lapped_gooseneck_joint_on_aligned_timbers": ("腰掛鎌継ぎ", "koshikake_kama_tsugi"),
    "cut_half_lapped_stub_tenoned_dovetail_joint_on_face_aligned_timbers": ("腰掛目違い蟻継ぎ", "こしかけめちがいありつぎ", "koshikake_mechigai_ari_tsugi"),
    "cut_dropin_dovetail_butt_joint_on_face_aligned_timbers": ("蟻落し", "ari_otoshi"),
    "cut_dropin_housed_butt_joint_on_face_aligned_timbers": ("大入れ仕口", "oire_shiguchi"),
    "cut_nuki_end_joint_on_face_aligned_timbers": ("下げ鎌", "sage_kama", "落とし鎌", "otoshi_kama"),
    "cut_practice_blind_housed_dovetail_joint_on_plane_aligned_timbers": ("寄せ蟻枘仕口", "yose_ari_hozo_shiguchi"),
    "cut_practice_cross_lap_joint_with_X_shaped_notch_on_face_aligned_timbers": ("たすき掛渡腮", "tasuki_gake_watari_ago"),
    "cut_mitered_and_keyed_lap_joint_on_plane_aligned_timbers": ("箱相欠き車知栓仕口", "hako_aikaki_shachi_sen_shiguchi"),
    "cut_rebated_oblique_and_dadoed_scarf_joint_on_parallel_and_face_aligned_timbers": ("金輪継ぎ", "かなわつぎ", "kanawa_tsugi"),
    "cut_practice_double_faced_halved_rebated_and_oblique_scarf_joint_on_coaxial_matched_timbers": ("いすか継ぎ", "isuka_tsugi"),
    "cut_practice_four_face_oblique_scarf_joint_on_coaxial_matched_timbers": ("四方いすか継ぎ", "shiho_isuka_tsugi"),
    "cut_practice_four_sided_dovetail_splice_joint_on_coaxial_matched_timbers": ("四方蟻継ぎ", "shiho_ari_tsugi"),
    "cut_plus_shaped_stub_mortise_and_tenon_splice_joint_on_coaxial_matched_timbers": ("目違い継ぎ", "mechigai_tsugi"),
    "cut_practice_four_sided_gooseneck_with_dadoes_splice_joint_on_coaxial_matched_timbers": ("四方鎌継ぎ", "shiho_kama_tsugi"),
    "cut_practice_diagonal_gooseneck_with_dadoes_splice_joint_on_coaxial_matched_timbers": ("隅二方鎌継ぎ", "sumi_niho_kama_tsugi"),
    "cut_practice_blind_dadoed_and_rebated_scarf_joint_on_parallel_and_face_aligned_timbers": ("隠し金輪継ぎ", "kakushi_kanawa_tsugi"),
    "cut_practice_blind_dadoed_and_rebated_scarf_joint_on_coaxial_matched_square_timbers": ("箱隠し継ぎ", "hako_kakushi_tsugi"),
    "cut_practice_L_shaped_dadoed_and_rebated_scarf_joint_on_coaxial_matched_square_timbers": ("箱栓継ぎ", "hakosen_tsugi"),
    "cut_practice_stub_tenoned_scarf_joint_on_aligned_timbers": ("台持ち継ぎ", "daimochi_tsugi"),
    "cut_practice_x_shaped_dadoed_scarf_joint_on_coaxial_matched_timbers": ("貝の口継ぎ", "kai_no_kuchi_tsugi"),
}

# Names from before the convention, each kept as a deprecated wrapper of its replacement.
DEPRECATED = {
    "cut_basic_half_blind_tenoned_dadoed_rabbeted_scarf_joint_on_aligned_timbers": "cut_basic_rebated_oblique_and_dadoed_scarf_joint_on_parallel_and_face_aligned_timbers",
    "cut_kanawa_tsugi_joint_on_aligned_timbers": "cut_kanawa_tsugi_on_parallel_and_face_aligned_timbers",
    "cut_金輪継ぎ_joint_on_aligned_timbers": "cut_金輪継ぎ_on_parallel_and_face_aligned_timbers",
    "cut_かなわつぎ_joint_on_aligned_timbers": "cut_かなわつぎ_on_parallel_and_face_aligned_timbers",
    "cut_basic_kanawa_tsugi_joint_on_aligned_timbers": "cut_basic_kanawa_tsugi_on_parallel_and_face_aligned_timbers",
    "cut_koshikake_kama_tsugi_joint_on_aligned_timbers": "cut_koshikake_kama_tsugi_on_aligned_timbers",
    "cut_腰掛鎌継ぎ_joint_on_aligned_timbers": "cut_腰掛鎌継ぎ_on_aligned_timbers",
    "cut_kanawa_tsugi": "cut_kanawa_tsugi_on_parallel_and_face_aligned_timbers",
    "cut_金輪継ぎ": "cut_金輪継ぎ_on_parallel_and_face_aligned_timbers",
    "cut_かなわつぎ": "cut_かなわつぎ_on_parallel_and_face_aligned_timbers",
    "cut_basic_kanawa_tsugi": "cut_basic_kanawa_tsugi_on_parallel_and_face_aligned_timbers",
    "cut_basic_金輪継ぎ": "cut_basic_金輪継ぎ_on_parallel_and_face_aligned_timbers",
    "cut_basic_かなわつぎ": "cut_basic_かなわつぎ_on_parallel_and_face_aligned_timbers",
    "cut_shiho_isuka_tsugi": "cut_practice_shiho_isuka_tsugi_on_coaxial_matched_timbers",
    "cut_四方いすか継ぎ": "cut_practice_四方いすか継ぎ_on_coaxial_matched_timbers",
    "cut_basic_shiho_isuka_tsugi": "cut_basic_practice_shiho_isuka_tsugi_on_coaxial_matched_timbers",
    "cut_basic_四方いすか継ぎ": "cut_basic_practice_四方いすか継ぎ_on_coaxial_matched_timbers",
    "cut_ari_shiguchi": "cut_ari_otoshi_joint_on_face_aligned_timbers",
    "cut_蟻仕口": "cut_蟻落し_joint_on_face_aligned_timbers",
    "cut_箱相欠き車知栓仕口": "cut_箱相欠き車知栓仕口_joint_on_plane_aligned_timbers",
    "cut_hako_aikaki_shachi_sen_shikuchi": "cut_hako_aikaki_shachi_sen_shiguchi_joint_on_plane_aligned_timbers",
}


@pytest.mark.parametrize("function", sorted(ALIASES))
def test_joint_and_its_basic_version_answer_to_the_japanese_name(function):
    basic = "cut_basic_" + function[4:]
    practice = "practice_" if function.startswith("cut_practice_") else ""
    postfix = function[function.index("_on_"):]
    for name in ALIASES[function]:
        joint = "" if name.endswith(("tsugi", "継ぎ", "つぎ")) else "_joint"
        alias = practice + name + joint + postfix
        assert getattr(kumiki, "cut_" + alias) is getattr(kumiki, function)
        assert getattr(kumiki, "cut_basic_" + alias) is getattr(kumiki, basic)


def test_nuki_end_joint_answers_to_its_english_name():
    name = "half_dovetailed_wedged_mortise_and_tenon_joint_on_face_aligned_timbers"
    assert getattr(kumiki, "cut_" + name) is kumiki.cut_nuki_end_joint_on_face_aligned_timbers
    assert getattr(kumiki, "cut_basic_" + name) is kumiki.cut_basic_nuki_end_joint_on_face_aligned_timbers


def test_single_dovetail_keyed_butt_splice_answers_to_its_japanese_names():
    postfix = "_on_parallel_and_face_aligned_timbers"
    for name in ("千切り継ぎ", "chigiri_tsugi"):
        assert getattr(kumiki, f"cut_practice_{name}{postfix}") is getattr(
            kumiki, f"cut_practice_single_dovetail_keyed_butt_splice_joint{postfix}")
        assert getattr(kumiki, f"cut_basic_practice_{name}{postfix}") is getattr(
            kumiki, f"cut_basic_practice_dovetail_keyed_butt_splice_joint{postfix}")


def test_diagonal_keyed_splice_answers_to_its_japanese_names():
    joint = kumiki.cut_practice_blind_stub_tenoned_diagonal_keyed_splice_joint_on_aligned_timbers
    for name in ("対角の鍵付き継ぎ", "taikaku_no_kagitsuki_tsugi"):
        assert getattr(kumiki, f"cut_practice_{name}_on_aligned_timbers") is joint


@pytest.mark.parametrize("old", sorted(DEPRECATED))
def test_old_name_is_deprecated_for_the_current_one(old):
    new = DEPRECATED[old]
    assert getattr(kumiki, old).__deprecated__ == f"use {new} instead"
    assert getattr(kumiki, old).__wrapped__ is getattr(kumiki, new)


def test_no_japanese_alias_goes_without_its_arrangement():
    names = [name for function in ALIASES for name in ALIASES[function]]
    short = {prefix + name for name in names for prefix in ("cut_", "cut_basic_")}
    assert {name for name in short if hasattr(kumiki, name)} <= set(DEPRECATED)
