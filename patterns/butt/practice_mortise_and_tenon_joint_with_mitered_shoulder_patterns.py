# Last checked on kumiki 0.9.22
"""Tenon one rail, or two at right angles, into a timber with a mitered shoulder on the show face."""

__title__ = {"en": "Mortise and tenon with a mitered shoulder (practice)", "ja": "格肩榫（練習版）"}

from typing import Optional

from kumiki import (
    KUMIKI_PATTERN_FOLDERS, Joint, Kiwari, TenonMeeting,
    cut_practice_double_butt_mortise_and_tenon_joint_with_mitered_shoulders_on_outside_faces_on_face_aligned_timbers,
    cut_practice_mortise_and_tenon_joint_with_mitered_shoulder_on_front_face_on_face_aligned_timbers, inches, kiwari, pattern,
    pattern_folders,
)
from kumiki.example_shavings import (
    create_canonical_example_butt_joint_timbers, create_canonical_example_orthogonal_double_butt_joint_timbers,
)

pattern_folders(KUMIKI_PATTERN_FOLDERS)

_FOLDER = "butt/practice_mortise_and_tenon_joint_with_mitered_shoulder/"

ONE_RAIL = kiwari(
    tenon_width=kiwari.length(inches(3), minimum=inches(1), maximum=inches(5)),
    tenon_height=kiwari.length(inches(1), minimum=inches(0.5), maximum=inches(1.5)),
    tenon_length=kiwari.length(inches(3), minimum=inches(1), maximum=inches(5)),
    miter_shoulder_thickness=kiwari.length(inches(0.75), minimum=inches(0.25), maximum=inches(1.25)),
)
TWO_RAILS = kiwari(
    tenon_width=kiwari.length(inches(1.5), minimum=inches(0.75), maximum=inches(2.5)),
    tenon_height=kiwari.length(inches(0.5), minimum=inches(0.25), maximum=inches(0.5)),
    miter_shoulder_thickness=kiwari.length(inches(0.375), minimum=inches(0.125), maximum=inches(0.5)),
)


def _one_rail(k: Optional[Kiwari], shorten_mitered_shoulder_by=0) -> Joint:
    k = ONE_RAIL.resolve(k)
    return cut_practice_mortise_and_tenon_joint_with_mitered_shoulder_on_front_face_on_face_aligned_timbers(
        create_canonical_example_butt_joint_timbers(timber_length=inches(24)),
        tenon_width_relative_to_arrangement=k.length("tenon_width"),
        tenon_height_relative_to_arrangement=k.length("tenon_height"),
        tenon_length=k.length("tenon_length"),
        miter_shoulder_thickness=k.length("miter_shoulder_thickness"),
        shorten_mitered_shoulder_by=shorten_mitered_shoulder_by,
    )


def _two_rails(k: Optional[Kiwari], tenon_meeting: TenonMeeting) -> Joint:
    k = TWO_RAILS.resolve(k)
    return cut_practice_double_butt_mortise_and_tenon_joint_with_mitered_shoulders_on_outside_faces_on_face_aligned_timbers(
        create_canonical_example_orthogonal_double_butt_joint_timbers(),
        tenon_width_relative_to_arrangement=k.length("tenon_width"),
        tenon_height_relative_to_arrangement=k.length("tenon_height"),
        miter_shoulder_thickness=k.length("miter_shoulder_thickness"),
        tenon_meeting=tenon_meeting,
    )


@pattern(_FOLDER + "pointed", name={"en": "Pointed mitered shoulder", "ja": "大格肩"}, kiwari=ONE_RAIL)
def pointed_mitered_shoulder(k: Optional[Kiwari] = None) -> Joint:
    return _one_rail(k)


@pattern(_FOLDER + "cut_short", name={"en": "Mitered shoulder cut short", "ja": "小格肩"}, kiwari=ONE_RAIL)
def mitered_shoulder_cut_short(k: Optional[Kiwari] = None) -> Joint:
    return _one_rail(k, shorten_mitered_shoulder_by=inches(1.5))


@pattern(_FOLDER + "two_rails_mitered_tenons", name={"en": "Two rails, mitered tenons", "ja": "二方差し（枘を留めに）"}, kiwari=TWO_RAILS)
def two_rails_mitered_tenons(k: Optional[Kiwari] = None) -> Joint:
    return _two_rails(k, TenonMeeting.MITERED)


@pattern(_FOLDER + "two_rails_long_and_short_tenons", name={"en": "Two rails, long and short tenons", "ja": "二方差し（長短の枘）"}, kiwari=TWO_RAILS)
def two_rails_long_and_short_tenons(k: Optional[Kiwari] = None) -> Joint:
    return _two_rails(k, TenonMeeting.LONG_AND_SHORT)
