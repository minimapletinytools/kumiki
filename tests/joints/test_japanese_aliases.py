"""
Tests for the Japanese name aliases of joint functions
"""

import pytest
import kumiki

ALIASES = {
    "cut_lapped_gooseneck_joint_on_aligned_timbers": ("腰掛鎌継ぎ", "koshikake_kama_tsugi"),
    "cut_dropin_dovetail_butt_joint_on_face_aligned_timbers": ("蟻落し", "ari_otoshi"),
    "cut_dropin_housed_butt_joint_on_face_aligned_timbers": ("大入れ仕口", "oire_shiguchi"),
    "cut_nuki_end_joint_on_face_aligned_timbers": ("下げ鎌", "sage_kama"),
    "cut_mitered_and_keyed_lap_joint_on_plane_aligned_timbers": ("箱相欠き車知栓仕口", "hako_aikaki_shachi_sen_shiguchi"),
    "cut_rebated_oblique_and_dadoed_scarf_joint_on_aligned_timbers": ("金輪継ぎ", "kanawa_tsugi"),
    "cut_practice_double_faced_halved_rebated_and_oblique_scarf_joint_on_coaxial_matched_timbers": ("いすか継ぎ", "isuka_tsugi"),
    "cut_practice_four_face_oblique_scarf_joint_on_coaxial_matched_timbers": ("四方いすか継ぎ", "shiho_isuka_tsugi"),
    "cut_practice_four_sided_gooseneck_with_stubs_splice_joint_on_coaxial_matched_timbers": ("四方鎌継ぎ", "shiho_kama_tsugi"),
}
BASIC = {"cut_rebated_oblique_and_dadoed_scarf_joint_on_aligned_timbers":
         "cut_basic_half_blind_tenoned_dadoed_rabbeted_scarf_joint_on_aligned_timbers"}


@pytest.mark.parametrize("function", sorted(ALIASES))
def test_joint_and_its_basic_version_answer_to_both_names(function):
    basic = BASIC.get(function, "cut_basic_" + function[4:])
    practice = "practice_" if function.startswith("cut_practice_") else ""
    postfix = function[function.index("_on_"):]
    for name in ALIASES[function]:
        joint = "" if name.endswith(("tsugi", "継ぎ")) else "_joint"
        for alias in (name, practice + name + joint + postfix):
            assert getattr(kumiki, "cut_" + alias) is getattr(kumiki, function)
            assert getattr(kumiki, "cut_basic_" + alias) is getattr(kumiki, basic)


@pytest.mark.parametrize("old", [
    "cut_kanawa_tsugi_joint_on_aligned_timbers",
    "cut_金輪継ぎ_joint_on_aligned_timbers",
    "cut_かなわつぎ_joint_on_aligned_timbers",
    "cut_basic_kanawa_tsugi_joint_on_aligned_timbers",
    "cut_koshikake_kama_tsugi_joint_on_aligned_timbers",
    "cut_腰掛鎌継ぎ_joint_on_aligned_timbers",
])
def test_tsugi_joint_alias_is_deprecated_for_the_one_without_joint(old):
    assert_deprecated_for(old, old.replace("_joint_on_", "_on_"))


@pytest.mark.parametrize("old, new", [
    ("cut_ari_shiguchi", "cut_ari_otoshi"),
    ("cut_蟻仕口", "cut_蟻落し"),
    ("cut_hako_aikaki_shachi_sen_shikuchi", "cut_hako_aikaki_shachi_sen_shiguchi"),
])
def test_superseded_name_is_deprecated_for_the_current_one(old, new):
    assert_deprecated_for(old, new)


def assert_deprecated_for(old, new):
    assert getattr(kumiki, old).__deprecated__ == f"use {new} instead"
    assert getattr(kumiki, old).__wrapped__ is getattr(kumiki, new)
