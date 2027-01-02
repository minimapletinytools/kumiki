# Last checked on kumiki 0.9.26
"""Dovetail and hammerhead keyed butt splices."""

__title__ = {"en": "Keyed butt splices", "ja": "千切り継ぎ"}

from typing import Optional
from kumiki import *
from kumiki.example_shavings import create_canonical_example_splice_joint_timbers

pattern_folders(KUMIKI_PATTERN_FOLDERS)

DOVETAIL_KEY = kiwari(
    angle=kiwari.angle(degrees(15), minimum=degrees(0), maximum=degrees(30)),
    small_width=kiwari.length(inches(1), minimum=inches(1, 4)),
    total_length=kiwari.length(inches(5), minimum=inches(1)),
    depth=kiwari.length(inches(1), minimum=inches(1, 4), maximum=inches(4)),
    lateral_offset=kiwari.length(inches(0)),
)
HAMMERHEAD_KEY = kiwari(
    hammer_large_width=kiwari.length(inches(2), minimum=inches(1, 2)),
    hammer_small_width=kiwari.length(inches(1), minimum=inches(1, 4)),
    hammer_head_length=kiwari.length(inches(5, 4), minimum=inches(1, 4)),
    hammer_total_length=kiwari.length(inches(5), minimum=inches(1)),
    hammer_depth=kiwari.length(inches(1), minimum=inches(1, 4), maximum=inches(4)),
    lateral_offset=kiwari.length(inches(0)),
)
PAIR = kiwari(first_distance=kiwari.length(inches(5, 4)), spacing=kiwari.length(inches(5, 2)))


@pattern("splice/dovetail_keyed_butt_splice_joint/single", name={"en": "Dovetail keyed butt splice", "ja": "千切り継ぎ"},
         kiwari=DOVETAIL_KEY)
def dovetail_key(k: Optional[Kiwari] = None) -> Joint:
    k = DOVETAIL_KEY.resolve(k)
    return cut_practice_single_dovetail_keyed_butt_splice_joint_on_parallel_and_face_aligned_timbers(
        create_canonical_example_splice_joint_timbers(),
        DovetailSpliceKeySizeParameter(
            angle=k.angle("angle"), small_width=k.length("small_width"), total_length=k.length("total_length"),
            depth=k.length("depth")),
        lateral_offset=k.length("lateral_offset"))


@pattern("splice/dovetail_keyed_butt_splice_joint/pair", name={"en": "Two dovetail keys", "ja": "二枚の千切り継ぎ"}, kiwari=PAIR)
def dovetail_key_pair(k: Optional[Kiwari] = None) -> Joint:
    k = PAIR.resolve(k)
    return cut_practice_dovetail_keyed_butt_splice_joint_on_parallel_and_face_aligned_timbers(
        create_canonical_example_splice_joint_timbers(),
        distances=[k.length("first_distance"), k.length("spacing")],
        dovetail_keys=[DovetailSpliceKeySizeParameter(
            angle=degrees(15), small_width=inches(1, 2), total_length=inches(4), depth=inches(1))] * 2)


@pattern("splice/hammerhead_keyed_butt_splice_joint/single",
         name={"en": "Hammerhead keyed butt splice", "ja": "ハンマーヘッド形の千切り継ぎ"}, kiwari=HAMMERHEAD_KEY)
def hammerhead_key(k: Optional[Kiwari] = None) -> Joint:
    k = HAMMERHEAD_KEY.resolve(k)
    return cut_practice_single_hammerhead_keyed_butt_splice_joint_on_parallel_and_face_aligned_timbers(
        create_canonical_example_splice_joint_timbers(),
        HammerheadSpliceKeySizeParameter(
            hammer_large_width=k.length("hammer_large_width"), hammer_small_width=k.length("hammer_small_width"),
            hammer_head_length=k.length("hammer_head_length"),
            hammer_total_length=k.length("hammer_total_length"), hammer_depth=k.length("hammer_depth")),
        lateral_offset=k.length("lateral_offset"))


@pattern("splice/hammerhead_keyed_butt_splice_joint/pair",
         name={"en": "Two hammerhead keys", "ja": "二枚のハンマーヘッド形の千切り継ぎ"}, kiwari=PAIR)
def hammerhead_key_pair(k: Optional[Kiwari] = None) -> Joint:
    k = PAIR.resolve(k)
    return cut_practice_hammerhead_keyed_butt_splice_joint_on_parallel_and_face_aligned_timbers(
        create_canonical_example_splice_joint_timbers(),
        distances=[k.length("first_distance"), k.length("spacing")],
        hammerhead_keys=[HammerheadSpliceKeySizeParameter(
            hammer_large_width=inches(3, 2), hammer_small_width=inches(3, 4), hammer_head_length=inches(1),
            hammer_total_length=inches(5), hammer_depth=inches(1))] * 2)
