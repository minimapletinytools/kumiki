"""Cut mortise and tenon joints whose shoulder is mitered on the show face, for one rail or two into a leg."""

from enum import Enum
from typing import Optional

from kumiki.assembly import AssemblyFreedom
from kumiki.construction import (
    ButtJointTimberArrangement, DoubleButtJointTimberArrangement, arrangement_check,
)
from kumiki.csg.cutcsg import CutCSG, CutCSGLabel, Difference, HalfSpace, Intersection, SolidUnion
from kumiki.csg.print_clearance import with_print_clearance
from kumiki.measuring import locate_face
from kumiki.rule import (
    Comparison, Direction3D, Numeric, V2, are_vectors_parallel, are_vectors_perpendicular, cross_product,
    safe_compare, safe_dot_product, safe_equality_test, safe_normalize_vector,
)
from kumiki.ticket import JointTicket
from kumiki.timber import Cutting, Joint, PerfectTimberWithin, TimberEnd
from ..shavings.corner_frame import CornerFrame


class TenonMeeting(Enum):
    """How two tenons entering one leg at right angles avoid each other.

    MITERED: equal tenons, their tips mitered against each other.
    LONG_AND_SHORT: the first rail's tenon runs on; the second stops at its cheek.
    """

    MITERED = "mitered"
    LONG_AND_SHORT = "long_and_short"


def _rail_frame(rail: PerfectTimberWithin, rail_end: TimberEnd, upright: PerfectTimberWithin,
                front_global: Direction3D) -> CornerFrame:
    """Return the rail's frame: x along the rail away from the upright and 0 on the upright's face,
    y across the rail along the upright from one edge, z into the rail from its front face."""
    x = -rail.get_face_direction_global(rail_end)
    z = -safe_normalize_vector(front_global)
    y = safe_normalize_vector(cross_product(z, x))
    assert are_vectors_perpendicular(x, upright.get_length_direction_global()), (
        "The rail must be perpendicular to the timber it enters"
    )
    assert are_vectors_parallel(y, upright.get_length_direction_global()), (
        "The rail's front face must be parallel to both timbers"
    )
    shoulder = locate_face(upright, upright.get_closest_oriented_long_face_from_global_direction(x))
    assert are_vectors_parallel(shoulder.normal, x), "Timbers must be face-aligned"
    upright_front = locate_face(upright, upright.get_closest_oriented_long_face_from_global_direction(-z))
    rail_front = locate_face(rail, rail.get_closest_oriented_long_face_from_global_direction(-z))
    assert safe_equality_test(safe_dot_product(upright_front.point - rail_front.point, z), 0), (
        "The rail's front face must be flush with the other timber's"
    )
    start = rail.get_bottom_position_global()
    on_shoulder = start + x * safe_dot_product(shoulder.point - start, x)
    origin = on_shoulder - y * (rail.get_size_in_direction_3d(y) / 2) - z * (rail.get_size_in_direction_3d(z) / 2)
    return CornerFrame(origin, x, y, z)


def _cut_rail(frame: CornerFrame, rail: PerfectTimberWithin, rail_end: TimberEnd, upright: PerfectTimberWithin,
              tenon_size: V2, tenon_length: Numeric, miter_shoulder_thickness: Numeric,
              miter_shoulder_length: Optional[Numeric], tenon_distance_from_front_face: Optional[Numeric],
              tenon_clip: Optional[HalfSpace]) -> tuple[Cutting, CutCSG]:
    """Return the rail's cutting and the global waste its tenon and mitered shoulder leave in the upright."""
    width, thickness = rail.get_size_in_direction_3d(frame.y), rail.get_size_in_direction_3d(frame.z)
    upright_width = upright.get_size_in_direction_3d(frame.x)
    tenon_width, tenon_thickness = tenon_size
    flap_length = width / 2 if miter_shoulder_length is None else miter_shoulder_length
    tenon_z = (thickness - tenon_thickness) / 2 if tenon_distance_from_front_face is None \
        else tenon_distance_from_front_face
    assert tenon_width > 0 and tenon_thickness > 0 and tenon_length > 0, "The tenon needs positive dimensions"
    assert safe_compare(tenon_width, width, Comparison.LE), "The tenon must fit across the rail"
    assert safe_compare(tenon_length, upright_width, Comparison.LE), "The tenon must not pass through the other timber"
    assert 0 < miter_shoulder_thickness and safe_compare(miter_shoulder_thickness, tenon_z, Comparison.LE), (
        "The mitered shoulder must lie in front of the tenon"
    )
    assert safe_compare(tenon_z + tenon_thickness, thickness, Comparison.LE), "The tenon must fit within the rail"
    assert 0 < flap_length and safe_compare(flap_length, min(width / 2, upright_width), Comparison.LE), (
        "The mitered shoulder must end at or before its point, inside the other timber"
    )

    tenon: CutCSG = frame.box(-tenon_length, 0, (width - tenon_width) / 2, (width + tenon_width) / 2,
                              tenon_z, tenon_z + tenon_thickness, "tenon")
    if tenon_clip is not None:
        tenon = Intersection(tenon, tenon_clip, label=CutCSGLabel("mitered_tenon"))
    flap = Intersection(Intersection(frame.box(-flap_length, 0, 0, width, 0, miter_shoulder_thickness, "shoulder"),
                                     frame.half_space((1, 1, 0))),
                        frame.half_space((1, -1, 0), (0, width, 0)), label=CutCSGLabel("mitered_shoulder"))
    reach = max(tenon_length, flap_length)
    rail_waste = Difference(frame.box(-reach, 0, 0, width, 0, thickness, "shoulder_waste"), [tenon, flap])
    cutting = frame.cutting(rail, rail_waste, "tenon", AssemblyFreedom.translation(frame.x, reach),
                            end=rail_end, end_cut_at_global=frame.point(-reach, 0, 0))
    return cutting, with_print_clearance(SolidUnion([tenon, flap], label=CutCSGLabel("mortise")))


def cut_practice_mitered_shoulder_mortise_and_tenon_joint_on_face_aligned_timbers(
    arrangement: ButtJointTimberArrangement,
    tenon_size: V2,
    tenon_length: Numeric,
    miter_shoulder_thickness: Numeric,
    miter_shoulder_length: Optional[Numeric] = None,
    tenon_distance_from_front_face: Optional[Numeric] = None,
) -> Joint:
    """Tenon a rail into another timber with a mitered shoulder on its front face (格肩榫 / Gejian sun).

    `arrangement.front_face_on_butt_timber` is the show face, flush with the receiving timber's.
    On it a skin `miter_shoulder_thickness` thick runs past the shoulder as a triangle with 45-degree
    sides, let into the receiving timber. `miter_shoulder_length` cuts the triangle off short of its
    point (小格肩); by default it comes to a point (大格肩).

    `tenon_size` is X across the rail, Y through its thickness. The tenon is centered unless
    `tenon_distance_from_front_face` is set; when that equals `miter_shoulder_thickness` the skin
    is backed by the tenon (实肩), otherwise wood of the receiving timber stands between them (虚肩).
    """
    arrangement_check(arrangement.check_face_aligned_and_orthogonal(), arrangement)
    assert arrangement.front_face_on_butt_timber is not None, "front_face_on_butt_timber names the mitered face"
    rail, upright, end = arrangement.butt_timber, arrangement.receiving_timber, arrangement.butt_timber_end
    frame = _rail_frame(rail, end, upright, rail.get_face_direction_global(arrangement.front_face_on_butt_timber))
    rail_cutting, upright_waste = _cut_rail(frame, rail, end, upright, tenon_size, tenon_length, miter_shoulder_thickness,
                                            miter_shoulder_length, tenon_distance_from_front_face, None)
    return Joint(cuttings={
        "receiving_timber": frame.cutting(upright, upright_waste, "mortise"),
        "butt_timber": rail_cutting,
    }, ticket=JointTicket(joint_type="practice_mitered_shoulder_mortise_and_tenon"))


def cut_practice_double_mitered_shoulder_mortise_and_tenon_joint_on_face_aligned_timbers(
    arrangement: DoubleButtJointTimberArrangement,
    tenon_size: V2,
    miter_shoulder_thickness: Numeric,
    tenon_meeting: TenonMeeting = TenonMeeting.MITERED,
    long_tenon_length: Optional[Numeric] = None,
    miter_shoulder_length: Optional[Numeric] = None,
    tenon_distance_from_front_face: Optional[Numeric] = None,
) -> Joint:
    """Tenon two rails at right angles into one leg, each with a mitered shoulder on its outside face.

    Each rail's outside face, the one turned away from the other rail, must be flush with the leg's.
    The rails are cut as by `cut_practice_mitered_shoulder_mortise_and_tenon_joint_on_face_aligned_timbers`,
    and their tenons meet inside the leg as `tenon_meeting` says. `long_tenon_length` is butt timber 1's
    tenon for LONG_AND_SHORT (default: through the leg).
    """
    arrangement_check(arrangement.check_face_aligned_and_orthogonal_butts(), arrangement)
    leg = arrangement.receiving_timber
    rails = [(arrangement.butt_timber_1, arrangement.butt_timber_1_end),
             (arrangement.butt_timber_2, arrangement.butt_timber_2_end)]
    away = [-rail.get_face_direction_global(end) for rail, end in rails]
    frames = [_rail_frame(rail, end, leg, -away[1 - i]) for i, (rail, end) in enumerate(rails)]
    leg_widths = [leg.get_size_in_direction_3d(frame.x) for frame in frames]
    thickness = tenon_size[1]
    tenon_z = [(rail.get_size_in_direction_3d(frame.z) - thickness) / 2 if tenon_distance_from_front_face is None
               else tenon_distance_from_front_face for (rail, _), frame in zip(rails, frames)]
    # Distance from each rail's shoulder to the far cheek of the other rail's tenon.
    to_far_cheek = [leg_widths[i] - tenon_z[1 - i] for i in range(2)]

    clips: list[Optional[HalfSpace]] = [None, None]
    if tenon_meeting == TenonMeeting.MITERED:
        lengths = to_far_cheek
        crossing_global = frames[0].point(-leg_widths[0] + tenon_z[1] + thickness / 2, 0, tenon_z[0] + thickness / 2)
        for i in range(2):
            normal = safe_normalize_vector(away[i] - away[1 - i])
            clips[i] = HalfSpace(normal=normal, offset=safe_dot_product(crossing_global, normal))
    else:
        lengths = [leg_widths[0] if long_tenon_length is None else long_tenon_length, to_far_cheek[1] - thickness]
        assert safe_compare(lengths[1], 0, Comparison.GT), "The short tenon has no room before the long one"

    cut = [_cut_rail(frames[i], rails[i][0], rails[i][1], leg, tenon_size, lengths[i], miter_shoulder_thickness,
                     miter_shoulder_length, tenon_distance_from_front_face, clips[i]) for i in range(2)]
    return Joint(cuttings={
        "receiving_timber": frames[0].cutting(leg, SolidUnion([cut[0][1], cut[1][1]]), "mortises"),
        "butt_timber_1": cut[0][0],
        "butt_timber_2": cut[1][0],
    }, ticket=JointTicket(joint_type="practice_double_mitered_shoulder_mortise_and_tenon"))


# Aliases for Chinese joint functions
cut_practice_格肩榫_on_face_aligned_timbers = cut_practice_mitered_shoulder_mortise_and_tenon_joint_on_face_aligned_timbers
cut_practice_gejian_sun_on_face_aligned_timbers = cut_practice_mitered_shoulder_mortise_and_tenon_joint_on_face_aligned_timbers
