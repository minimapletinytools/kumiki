"""Cut an embracing-shoulder corner: two aprons mitered onto a leg's shoulders and hung on its keys."""

from dataclasses import dataclass
from typing import Optional

from kumiki.assembly import AssemblyFreedom
from kumiki.construction import TriCornerArrangement
from kumiki.csg.cutcsg import CutCSG, CutCSGLabel, Difference, Intersection, SolidUnion
from kumiki.csg.print_clearance import with_print_clearance
from kumiki.rule import Comparison, Numeric, V2, degrees, safe_compare, tan
from kumiki.ticket import JointTicket
from kumiki.timber import Joint
from ..shavings.corner_frame import CornerFrame
from ..shavings.relief import warn_if_arrangement_timbers_imperfect


@dataclass(frozen=True)
class HangingKeyParameters:
    """A dovetail key (挂销) standing on the leg face behind each apron.

    `width` is measured where the key meets the leg; the key widens by `dovetail_angle`
    on each side over `depth`, its reach into the apron.
    """

    width: Numeric
    depth: Numeric
    dovetail_angle: Numeric = degrees(10)


def cut_practice_embracing_shoulder_joint_on_face_aligned_timbers(
    arrangement: TriCornerArrangement,
    tongue_distance_from_outer_face: Numeric,
    tongue_thickness: Numeric,
    key: Optional[HangingKeyParameters] = None,
    leg_tenon_size: Optional[V2] = None,
    leg_tenon_distance_from_outer_faces: Optional[Numeric] = None,
    leg_long_tenon_length: Numeric = 0,
    leg_short_tenon_length: Numeric = 0,
) -> Joint:
    """Miter two aprons onto the shoulders of a leg (抱肩榫 / Baojian sun).

    Timber 1 is the leg; timbers 2 and 3 are the aprons, thinner than the leg and flush with its
    two outside faces. Each apron end is mitered at 45 degrees down from the outside corner and
    laps the leg above the miter. Behind the miter, a triangular tongue of the apron enters the leg's
    shoulder.

    Args:
        arrangement: timber1 is the leg, and timber2 and timber3 are the aprons.
        tongue_distance_from_outer_face: The distance from each apron's outside face to the near side of its
            tongue.
        tongue_thickness: The thickness of each tongue.
        key: The dovetail key on the leg that each apron drops onto. If None, there are no keys, and each
            apron can also slide off along its own length.
        leg_tenon_size: The (width, thickness) of two tenons on the leg's end for a top frame, with the width
            along the face each tenon lies against. If None, the leg has no tenons.
        leg_tenon_distance_from_outer_faces: The distance from the leg's outside faces to the near side of
            each tenon. If None, the thickness of the thicker apron.
        leg_long_tenon_length: The length of the tenon beside timber3's apron.
        leg_short_tenon_length: The length of the tenon beside timber2's apron.

    Returns:
        Joint with all three cut timbers.
    """
    corner_global = arrangement.locate_outside_corner_global()
    warn_if_arrangement_timbers_imperfect(arrangement)
    leg, apron_a, apron_b = arrangement.timber1, arrangement.timber2, arrangement.timber3
    # Frame coordinates increase away from the outside corner along apron A, apron B and the leg.
    z, x, y = [-timber.get_face_direction_global(end) for timber, end in arrangement.members]
    frame = CornerFrame(corner_global, x, y, z)
    leg_x, leg_y = leg.get_size_in_direction_3d(x), leg.get_size_in_direction_3d(y)
    a_thickness, a_height = apron_a.get_size_in_direction_3d(y), apron_a.get_size_in_direction_3d(z)
    b_thickness, b_height = apron_b.get_size_in_direction_3d(x), apron_b.get_size_in_direction_3d(z)

    skin, tongue = tongue_distance_from_outer_face, tongue_thickness
    key_depth = 0 if key is None else key.depth
    assert safe_compare(a_thickness, leg_y, Comparison.LT) and safe_compare(b_thickness, leg_x, Comparison.LT), (
        "Each apron must be thinner than the leg"
    )
    assert skin > 0 and tongue >= 0, "The tongue needs a positive distance from the outside face"
    assert safe_compare(skin + tongue + key_depth, min(a_thickness, b_thickness), Comparison.LE), (
        "The tongue and the key must fit within the apron's thickness"
    )
    assert safe_compare(b_thickness, min(a_height, leg_x), Comparison.LT) and safe_compare(
        a_thickness, min(b_height, leg_y), Comparison.LT), "Each apron's miter must reach past the other apron"

    # Above its 45-degree line an apron laps the leg; below it the leg's shoulder stays.
    a_zone = frame.box(0, leg_x, 0, a_thickness, 0, a_height, "apron_a_zone")
    b_zone = frame.box(0, b_thickness, 0, leg_y, 0, b_height, "apron_b_zone")
    a_lap = Intersection(a_zone, frame.half_space((1, 0, -1)), label=CutCSGLabel("apron_a_lap"))
    b_lap = Intersection(b_zone, frame.half_space((0, 1, -1)), label=CutCSGLabel("apron_b_lap"))
    a_shoulder = Intersection(a_zone, frame.half_space((-1, 0, 1)), label=CutCSGLabel("shoulder"))
    b_shoulder = Intersection(b_zone, frame.half_space((0, -1, 1)), label=CutCSGLabel("shoulder"))
    # Each tongue's layer runs the apron's whole height: below the miter it is the tongue, above it part of the lap.
    a_tongue = frame.box(b_thickness, leg_x, skin, skin + tongue, 0, a_height, "apron_a_tongue")
    b_tongue = frame.box(skin, skin + tongue, a_thickness, leg_y, 0, b_height, "apron_b_tongue")
    # The aprons meet each other on the diagonal of the square where their thicknesses cross.
    a_side = frame.half_space((a_thickness, -b_thickness, 0))
    b_side = frame.half_space((-a_thickness, b_thickness, 0))

    a_keys: list[CutCSG] = []
    b_keys: list[CutCSG] = []
    if key is not None:
        assert key.width > 0 and key.depth > 0, "The key needs a positive width and depth"
        flare = key.depth * tan(key.dovetail_angle)
        half_root, half_tip = key.width / 2, key.width / 2 + flare
        a_center, b_center = (b_thickness + leg_x) / 2, (a_thickness + leg_y) / 2
        assert safe_compare(half_tip, min(leg_x - b_thickness, leg_y - a_thickness) / 2, Comparison.LE), (
            "The key must fit on the leg face behind the apron"
        )
        a_keys = [Intersection(Intersection(
            frame.box(a_center - half_tip, a_center + half_tip, a_thickness - key.depth, a_thickness, 0, a_height, "key"),
            frame.half_space((key.depth, -flare, 0), (a_center - half_root, a_thickness, 0))),
            frame.half_space((-key.depth, -flare, 0), (a_center + half_root, a_thickness, 0)),
            label=CutCSGLabel("apron_a_key"))]
        b_keys = [Intersection(Intersection(
            frame.box(b_thickness - key.depth, b_thickness, b_center - half_tip, b_center + half_tip, 0, b_height, "key"),
            frame.half_space((-flare, key.depth, 0), (b_thickness, b_center - half_root, 0))),
            frame.half_space((-flare, -key.depth, 0), (b_thickness, b_center + half_root, 0)),
            label=CutCSGLabel("apron_b_key"))]

    leg_end_global = corner_global
    leg_waste: CutCSG = Difference(
        SolidUnion([a_lap, b_lap] + ([with_print_clearance(a_tongue), with_print_clearance(b_tongue)] if tongue > 0 else [])),
        a_keys + b_keys)
    if leg_tenon_size is not None:
        width, thickness = leg_tenon_size
        inset = max(a_thickness, b_thickness) if leg_tenon_distance_from_outer_faces is None \
            else leg_tenon_distance_from_outer_faces
        long_length, short_length = leg_long_tenon_length, leg_short_tenon_length
        assert width > 0 and thickness > 0, "Tenon size must have positive X and Y dimensions"
        assert long_length > 0 and 0 < short_length <= long_length, "The long tenon must be the longer of the two"
        assert safe_compare(inset, max(a_thickness, b_thickness), Comparison.GE), (
            "The leg tenons must stand clear of the aprons"
        )
        assert safe_compare(inset + thickness, min(leg_x - width, leg_y - width), Comparison.LE), (
            "The leg tenons must not cross each other"
        )
        tenons = [frame.box(leg_x - width, leg_x, inset, inset + thickness, -long_length, 0, "long_tenon"),
                  frame.box(inset, inset + thickness, leg_y - width, leg_y, -short_length, 0, "short_tenon")]
        leg_waste = SolidUnion([leg_waste, Difference(
            frame.box(0, leg_x, 0, leg_y, -long_length, 0, "tenon_shoulder"), tenons)])
        leg_end_global = frame.point(0, 0, -long_length)

    def apron_waste(shoulder: CutCSG, own_tongue: CutCSG, other_lap: CutCSG, other_side: CutCSG,
                    keys: list[CutCSG]) -> CutCSG:
        under_miter = Difference(shoulder, [own_tongue]) if tongue > 0 else shoulder
        return SolidUnion([under_miter, Intersection(other_lap, other_side, label=CutCSGLabel("apron_miter"))]
                          + [with_print_clearance(k) for k in keys])

    def freedom(axis, height: Numeric) -> AssemblyFreedom:
        lift = AssemblyFreedom.translation(-z, height)
        return lift if key is not None else AssemblyFreedom.combine(lift, AssemblyFreedom.translation(axis, max(leg_x, leg_y)))

    return Joint(cuttings={
        "timber1": frame.cutting(leg, leg_waste, "leg_shoulders", None,
                                 end=arrangement.timber1_end, end_cut_at_global=leg_end_global),
        "timber2": frame.cutting(apron_a, apron_waste(a_shoulder, a_tongue, b_lap, b_side, a_keys), "apron",
                                 freedom(x, a_height), end=arrangement.timber2_end, end_cut_at_global=corner_global),
        "timber3": frame.cutting(apron_b, apron_waste(b_shoulder, b_tongue, a_lap, with_print_clearance(a_side), b_keys),
                                 "apron", freedom(y, b_height), end=arrangement.timber3_end,
                                 end_cut_at_global=corner_global),
    }, ticket=JointTicket(joint_type="practice_embracing_shoulder"))


# Aliases for Chinese joint functions
cut_practice_抱肩榫_on_face_aligned_timbers = cut_practice_embracing_shoulder_joint_on_face_aligned_timbers
cut_practice_baojian_sun_on_face_aligned_timbers = cut_practice_embracing_shoulder_joint_on_face_aligned_timbers
