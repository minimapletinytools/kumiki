"""Cut a mortise and tenon joint whose shoulder is mitered on the show face."""

from typing import Optional

from kumiki.assembly import AssemblyFreedom
from kumiki.construction import ButtJointTimberArrangement, arrangement_check
from kumiki.csg.cutcsg import CutCSG, CutCSGLabel, Difference, Intersection, SolidUnion
from kumiki.csg.print_clearance import with_print_clearance
from kumiki.measuring import locate_face
from kumiki.rule import (
    Comparison, Direction3D, Numeric, V2, are_vectors_parallel, are_vectors_perpendicular, cross_product,
    safe_compare, safe_dot_product, safe_equality_test, safe_normalize_vector,
)
from kumiki.ticket import JointTicket
from kumiki.timber import Cutting, Joint, PerfectTimberWithin, TimberEnd
from ..shavings.corner_frame import CornerFrame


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


def _locate_tenon_center(frame: CornerFrame, rail: PerfectTimberWithin,
                         tenon_position: Optional[V2]) -> tuple[Numeric, Numeric]:
    """Return the frame's y and z of the tenon's center."""
    y, z = rail.get_size_in_direction_3d(frame.y) / 2, rail.get_size_in_direction_3d(frame.z) / 2
    if tenon_position is None:
        return y, z
    offset = rail.get_width_direction_global() * tenon_position[0] + rail.get_height_direction_global() * tenon_position[1]
    return y + safe_dot_product(offset, frame.y), z + safe_dot_product(offset, frame.z)


def _cut_rail(frame: CornerFrame, rail: PerfectTimberWithin, rail_end: TimberEnd, upright: PerfectTimberWithin,
              tenon_width: Numeric, tenon_height: Numeric, tenon_length: Numeric, miter_shoulder_thickness: Numeric,
              shorten_mitered_shoulder_by: Numeric, tenon_position: Optional[V2]) -> tuple[Cutting, CutCSG]:
    """Return the rail's cutting and the global waste its tenon and mitered shoulder leave in the upright."""
    width, thickness = rail.get_size_in_direction_3d(frame.y), rail.get_size_in_direction_3d(frame.z)
    upright_width = upright.get_size_in_direction_3d(frame.x)
    flap_length = width / 2 - shorten_mitered_shoulder_by
    tenon_center_y, tenon_center_z = _locate_tenon_center(frame, rail, tenon_position)
    tenon_y, tenon_z = tenon_center_y - tenon_width / 2, tenon_center_z - tenon_height / 2
    assert tenon_width > 0 and tenon_height > 0 and tenon_length > 0, "The tenon needs positive dimensions"
    assert safe_compare(tenon_y, 0, Comparison.GE) and safe_compare(tenon_y + tenon_width, width, Comparison.LE), (
        "The tenon must fit across the rail"
    )
    assert safe_compare(tenon_length, upright_width, Comparison.LE), "The tenon must not pass through the other timber"
    assert 0 < miter_shoulder_thickness and safe_compare(miter_shoulder_thickness, tenon_z, Comparison.LE), (
        "The mitered shoulder must lie in front of the tenon"
    )
    assert safe_compare(tenon_z + tenon_height, thickness, Comparison.LE), "The tenon must fit within the rail"
    assert shorten_mitered_shoulder_by >= 0 and safe_compare(flap_length, 0, Comparison.GT), (
        "shorten_mitered_shoulder_by must be at least 0 and less than half the rail's width"
    )
    assert safe_compare(flap_length, upright_width, Comparison.LE), "The mitered shoulder must end inside the other timber"

    tenon: CutCSG = frame.box(-tenon_length, 0, tenon_y, tenon_y + tenon_width,
                              tenon_z, tenon_z + tenon_height, "tenon")
    flap = Intersection(Intersection(frame.box(-flap_length, 0, 0, width, 0, miter_shoulder_thickness, "shoulder"),
                                     frame.half_space((1, 1, 0))),
                        frame.half_space((1, -1, 0), (0, width, 0)), label=CutCSGLabel("mitered_shoulder"))
    reach = max(tenon_length, flap_length)
    rail_waste = Difference(frame.box(-reach, 0, 0, width, 0, thickness, "shoulder_waste"), [tenon, flap])
    cutting = frame.cutting(rail, rail_waste, "tenon", AssemblyFreedom.translation(frame.x, reach),
                            end=rail_end, end_cut_at_global=frame.point(-reach, 0, 0))
    return cutting, with_print_clearance(SolidUnion([tenon, flap], label=CutCSGLabel("mortise")))


def cut_practice_mortise_and_tenon_joint_with_mitered_shoulder_on_front_face_on_face_aligned_timbers(
    arrangement: ButtJointTimberArrangement,
    tenon_width_relative_to_arrangement: Numeric,
    tenon_height_relative_to_arrangement: Numeric,
    tenon_length: Numeric,
    miter_shoulder_thickness: Numeric,
    shorten_mitered_shoulder_by: Numeric = 0,
    tenon_position: Optional[V2] = None,
) -> Joint:
    """Tenon a rail into another timber with a mitered shoulder on its front face (格肩榫 / Gejian sun).

    On the show face, a skin of the rail runs past the shoulder as a triangle with 45-degree sides, let
    into the receiving timber. The tip of the miter is always on the centerline of the rail's perfect
    timber within, wherever the tenon is.

    Args:
        arrangement: Face-aligned timbers. front_face_on_butt_timber is required: it names the show face,
            which must be flush with the receiving timber's.
        tenon_width_relative_to_arrangement: Tenon size across the rail, along the receiving timber's length.
        tenon_height_relative_to_arrangement: Tenon size through the rail, square to the show face.
        tenon_length: From the shoulder, on the receiving timber's face, to the tenon's tip.
        miter_shoulder_thickness: Thickness of the skin, from the show face. If the tenon starts at this
            depth it backs the skin (实肩); if it is deeper, the receiving timber fills the gap (虚肩).
        shorten_mitered_shoulder_by: The length to cut off the tip of the miter (小格肩). If 0, the
            miter is pointed (大格肩).
        tenon_position: Offset of the tenon's center from the rail's centerline, along the rail's local X
            and Y. If None, the tenon is centered. To measure from the faces instead, use
            `absolute_tenon_position_from_relative_to_front_and_top_face_of_arrangement`.

    Returns:
        Joint with both cut timbers.
    """
    arrangement_check(arrangement.check_face_aligned_and_orthogonal(), arrangement)
    assert arrangement.front_face_on_butt_timber is not None, "front_face_on_butt_timber names the mitered face"
    rail, upright, end = arrangement.butt_timber, arrangement.receiving_timber, arrangement.butt_timber_end
    frame = _rail_frame(rail, end, upright, rail.get_face_direction_global(arrangement.front_face_on_butt_timber))
    rail_cutting, upright_waste = _cut_rail(
        frame, rail, end, upright, tenon_width_relative_to_arrangement, tenon_height_relative_to_arrangement,
        tenon_length, miter_shoulder_thickness, shorten_mitered_shoulder_by, tenon_position)
    return Joint(cuttings={
        "receiving_timber": frame.cutting(upright, upright_waste, "mortise"),
        "butt_timber": rail_cutting,
    }, ticket=JointTicket(joint_type="practice_mortise_and_tenon_with_mitered_shoulder_on_front_face"))


# Aliases for Chinese joint functions
cut_practice_格肩榫_on_face_aligned_timbers = cut_practice_mortise_and_tenon_joint_with_mitered_shoulder_on_front_face_on_face_aligned_timbers
cut_practice_gejian_sun_on_face_aligned_timbers = cut_practice_mortise_and_tenon_joint_with_mitered_shoulder_on_front_face_on_face_aligned_timbers
