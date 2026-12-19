"""
Kumiki - Plus-shaped stub mortise and tenon splice joint (Mechigai Tsugi) construction function
"""

from typing import Optional, Tuple, Union

from kumiki.timber import *
from kumiki.construction import *
from kumiki.rule import *
from ..shavings.relief import warn_if_arrangement_timbers_imperfect
from .four_sided_gooseneck_splice_joint import _FACE_SIGNS
from kumiki.csg.print_clearance import with_print_clearance, with_print_clearance_on_contacts


def cut_plus_shaped_stub_mortise_and_tenon_splice_joint_on_coaxial_matched_timbers(
    arrangement: SpliceJointTimberArrangement,
    depth: Numeric,
    stub_width: Union[Numeric, Tuple[Numeric, Numeric]],
    plus_front_offset: Numeric = scalar(0),
    plus_top_offset: Numeric = scalar(0),
    timber1_shoulder_position_from_timber1_end: Optional[Numeric] = None,
) -> Joint:
    """
    Cut a plus-shaped stub mortise and tenon splice (目違い継ぎ / Mechigai Tsugi): timber1 ends in a
    stub tenon shaped like a +, and timber2 in the four corner blocks that fit around it.

    The + is two stubs that cross, each running the whole way across the timber so it shows on two
    opposite faces. Front is `arrangement.front_face_on_timber1` (FRONT if None) and top is
    `arrangement.top_face_on_timber1` (front.rotate_right() if None).

    [![Plus-shaped stub tenon splice, both cut ends](../../../assets/joint-drawings/mechigai-tsugi.svg)](../../../assets/joint-drawings/mechigai-tsugi.svg)

    Args:
        arrangement: Splice arrangement; the timbers must be coaxial and matched. Timber1 carries
            the tenon. front_face_on_timber1 and top_face_on_timber1, when set, must be adjacent.
        depth: Length of the tenon along the timbers, from the shoulder to its tip.
        stub_width: Width of both stubs, or a (front, top) pair: the width of the stub that shows
            on the front face and the one opposite, then of the stub that shows on the top face
            and the one opposite.
        plus_front_offset: Distance of the middle of the + from timber1's centerline, + toward the front face.
        plus_top_offset: Distance of the middle of the + from timber1's centerline, + toward the top face.
        timber1_shoulder_position_from_timber1_end: Distance from timber1's end inward to the
            shoulder; at least depth. None for depth, which puts the tenon's tip at timber1's end.

    Returns:
        Joint with both cut timbers.
    """
    arrangement_check(arrangement.check_coaxial_and_matched(), arrangement)
    warn_if_arrangement_timbers_imperfect(arrangement)
    timber1 = arrangement.timber1
    timber2 = arrangement.timber2
    front_face = arrangement.front_face_on_timber1 or TimberLongFace.FRONT
    top_face = arrangement.top_face_on_timber1 or front_face.rotate_right()
    fx, fy = _FACE_SIGNS[front_face.to.face()]
    tx, ty = _FACE_SIGNS[top_face.to.face()]
    arrangement_check(
        None if fx * tx + fy * ty == 0 else "front_face_on_timber1 and top_face_on_timber1 must be adjacent faces",
        arrangement,
    )
    front_side_stub_width, top_side_stub_width = stub_width if isinstance(stub_width, tuple) else (stub_width, stub_width)
    S = depth if timber1_shoulder_position_from_timber1_end is None else timber1_shoulder_position_from_timber1_end
    # The timber's size toward the front face, and toward the top face.
    front_size = timber1.get_size_in_face_normal_axis(front_face.to.face())
    top_size = timber1.get_size_in_face_normal_axis(top_face.to.face())

    arrangement_check(None if depth > 0 else "depth must be positive")
    arrangement_check(None if front_side_stub_width > 0 and top_side_stub_width > 0 else "the stub widths must be positive")
    arrangement_check(None if Abs(plus_top_offset) + front_side_stub_width / 2 < top_size / 2
                      else "the stub that shows on the front face must lie inside the front face, off its edges")
    arrangement_check(None if Abs(plus_front_offset) + top_side_stub_width / 2 < front_size / 2
                      else "the stub that shows on the top face must lie inside the top face, off its edges")
    arrangement_check(None if S >= depth else
                      "timber1_shoulder_position_from_timber1_end must be at least depth, or the tenon runs past timber1's end")

    # u: distance along timber1 toward its joint end, 0 at that end.
    if arrangement.timber1_end == TimberEnd.TOP:
        u_sign, z_end = scalar(1), timber1.length
    else:
        u_sign, z_end = scalar(-1), scalar(0)
    z_shoulder = z_end - u_sign * S
    z_tip = z_shoulder + u_sign * depth

    # Timber1-local: +x RIGHT, +y FRONT.
    u_local = create_v3(scalar(0), scalar(0), u_sign)

    def stub(along, across, along_size, across_size, across_offset, label: str) -> CutCSG:
        """Return the stub `along_size` long on the axis `along` and `across_size` wide on the axis `across`, its middle `across_offset` along `across`. Each axis is a face's (x, y) signs."""
        return RectangularPrism(
            size=create_v2(abs(along[0]) * along_size + abs(across[0]) * across_size,
                           abs(along[1]) * along_size + abs(across[1]) * across_size),
            transform=Transform(
                position=create_v3(across[0] * across_offset, across[1] * across_offset, scalar(0)),
                orientation=Orientation.identity(),
            ),
            start_distance=min(z_shoulder, z_tip),
            end_distance=max(z_shoulder, z_tip),
            label=CutCSGLabel(label),
        )

    stubs = [
        stub((fx, fy), (tx, ty), front_size, front_side_stub_width, plus_top_offset, "front_side_stub"),
        stub((tx, ty), (fx, fy), top_size, top_side_stub_width, plus_front_offset, "top_side_stub"),
    ]

    past_shoulder = HalfSpace(normal=u_local, offset=u_sign * z_shoulder)
    timber1_negative_local = Difference(past_shoulder, stubs, label=CutCSGLabel("plus_tenon_waste"))
    # Print clearance: timber2's mortise is the hole.
    timber2_negative_in_timber1_local = SolidUnion(
        [HalfSpace(normal=-u_local, offset=-u_sign * z_shoulder)] + [with_print_clearance(s) for s in stubs],
        label=CutCSGLabel("plus_mortise"),
    )
    timber2_negative_local = adopt_csg(timber1.transform, timber2.transform, timber2_negative_in_timber1_local)

    u_dir = timber1.get_face_direction_global(arrangement.timber1_end)
    timber1_end_global = timber1.get_bottom_position_global() + timber1.get_length_direction_global() * z_end
    timber2_end_distance_from_bottom = safe_dot_product(
        timber1_end_global - u_dir * S - timber2.get_bottom_position_global(), timber2.get_length_direction_global(),
    )

    timber1_cut = Cutting(
        timber=timber1,
        maybe_top_end_cut_distance_from_bottom=z_tip if arrangement.timber1_end == TimberEnd.TOP else None,
        maybe_bottom_end_cut_distance_from_bottom=z_tip if arrangement.timber1_end == TimberEnd.BOTTOM else None,
        negative_csg=timber1_negative_local,
        label=CutCSGLabel("plus_stub_tenon_cut"),
        assembly_freedom=AssemblyFreedom.translation(-u_dir, freed_after=depth),
    )
    timber2_cut = Cutting(
        timber=timber2,
        maybe_top_end_cut_distance_from_bottom=timber2_end_distance_from_bottom if arrangement.timber2_end == TimberEnd.TOP else None,
        maybe_bottom_end_cut_distance_from_bottom=timber2_end_distance_from_bottom if arrangement.timber2_end == TimberEnd.BOTTOM else None,
        negative_csg=timber2_negative_local,
        label=CutCSGLabel("plus_stub_mortise_cut"),
        assembly_freedom=AssemblyFreedom.translation(u_dir, freed_after=depth),
    )

    return with_print_clearance_on_contacts(Joint(
        cuttings={timber1.ticket.path: timber1_cut, timber2.ticket.path: timber2_cut},
        ticket=JointTicket(joint_type="plus_shaped_stub_mortise_and_tenon_splice"),
        jointAccessories={},
    ))


# Aliases for Japanese joint functions
cut_目違い継ぎ_on_coaxial_matched_timbers = cut_plus_shaped_stub_mortise_and_tenon_splice_joint_on_coaxial_matched_timbers
cut_mechigai_tsugi_on_coaxial_matched_timbers = cut_plus_shaped_stub_mortise_and_tenon_splice_joint_on_coaxial_matched_timbers
