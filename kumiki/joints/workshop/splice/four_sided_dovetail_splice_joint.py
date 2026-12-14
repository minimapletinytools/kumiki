"""
Kumiki - Four-sided dovetail splice joint (Shiho Ari Tsugi) construction function
"""

from kumiki.timber import *
from kumiki.construction import *
from kumiki.rule import *
from .four_sided_gooseneck_splice_joint import cut_four_sided_profile_splice


def cut_practice_four_sided_dovetail_splice_joint_on_coaxial_matched_timbers(
    arrangement: SpliceJointTimberArrangement,
    dovetail_small_width: Numeric,
    dovetail_angle: Numeric,
    dovetail_length: Numeric,
    timber1_shoulder_position_from_timber1_end: Numeric,
) -> Joint:
    """
    Cut a four-sided dovetail splice (四方蟻継ぎ / Shiho Ari Tsugi): a dovetail shows on every face,
    and the timbers slide together across the diagonal of the cross-section.

    Timber1 carries two dovetail bars past its shoulder, as the four-sided gooseneck carries its
    gooseneck bars. One runs straight from the middle of `arrangement.front_face_on_timber1` (FRONT
    if None) to the middle of `arrangement.top_face_on_timber1` (front.rotate_right() if None), the
    other from the middle of the face opposite the front to the middle of the face opposite the top.

    [![Four-sided dovetail splice, both cut ends](../../../assets/joint-drawings/shiho-ari-tsugi.svg)](../../../assets/joint-drawings/shiho-ari-tsugi.svg)

    The widths are as seen on the front face and the face opposite it. On timbers that are not
    square the other two faces show them scaled by front depth / top depth.

    Args:
        arrangement: Splice arrangement; the timbers must be coaxial and matched. Timber1 carries
            the dovetails. front_face_on_timber1 and top_face_on_timber1, when set, must be adjacent.
        dovetail_small_width: Width of each dovetail at the shoulder, its narrow end.
        dovetail_angle: Angle of each side of a dovetail from the timbers' length, in radians.
        dovetail_length: Distance along the timbers from the shoulder to the dovetails' tips.
        timber1_shoulder_position_from_timber1_end: Distance from timber1's end inward to the
            shoulder; at least dovetail_length.

    Returns:
        Joint with both cut timbers.
    """
    arrangement_check(arrangement.check_coaxial_and_matched(), arrangement)
    L = dovetail_length
    S = timber1_shoulder_position_from_timber1_end
    top_face = arrangement.top_face_on_timber1 or (arrangement.front_face_on_timber1 or TimberLongFace.FRONT).rotate_right()
    face_width = arrangement.timber1.get_size_in_face_normal_axis(top_face.to.face())

    arrangement_check(None if dovetail_small_width > 0 else "dovetail_small_width must be positive")
    arrangement_check(None if L > 0 else "dovetail_length must be positive")
    arrangement_check(None if 0 < dovetail_angle < degrees(90) else "dovetail_angle must be above 0 and below 90 degrees")
    dovetail_large_width = dovetail_small_width + scalar(2) * L * tan(dovetail_angle)
    arrangement_check(None if dovetail_large_width < face_width
                      else "the dovetails' wide end must be narrower than the front face")
    arrangement_check(None if S >= L else
                      "timber1_shoulder_position_from_timber1_end must be at least dovetail_length, or the dovetails run past timber1's end")

    half_small, half_large = dovetail_small_width / scalar(2), dovetail_large_width / scalar(2)
    profile = [[create_v2(half_small, 0), create_v2(half_large, L), create_v2(-half_large, L), create_v2(-half_small, 0)]]
    return cut_four_sided_profile_splice(arrangement, "dovetail", profile, L, S)


# Aliases for Japanese joint functions
cut_practice_四方蟻継ぎ_on_coaxial_matched_timbers = cut_practice_four_sided_dovetail_splice_joint_on_coaxial_matched_timbers
cut_practice_shiho_ari_tsugi_on_coaxial_matched_timbers = cut_practice_four_sided_dovetail_splice_joint_on_coaxial_matched_timbers
