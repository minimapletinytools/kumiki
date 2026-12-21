"""
Kumiki - Nuki joint construction functions: a rail wedged into a through mortise in a post.
"""

from dataclasses import dataclass, replace
from enum import Enum
from typing import Optional

from kumiki.timber import *
from kumiki.construction import *
from kumiki.rule import *
from kumiki.csg.cutcsg import adopt_csg
from kumiki.csg.print_clearance import with_print_clearance


class NukiWedgeStyle(Enum):
    """How the gap over the nuki is wedged. A wedge is a kusabi (楔).

    DOUBLE_OVERLAP: two opposing wedges, one driven from each side of the post, each running the
    whole way through it and lying on the other.
    DOUBLE_NO_OVERLAP: two wedges, one driven a short way in from each side of the post, both
    lying on the nuki.
    SINGLE_FROM_NUKI_BOTTOM_SIDE / SINGLE_FROM_NUKI_TOP_SIDE: one wedge, driven from the side of
    the post facing that end of the nuki. The mortise's far wall slopes to match it.
    """
    DOUBLE_OVERLAP = "double_overlap"
    DOUBLE_NO_OVERLAP = "double_no_overlap"
    SINGLE_FROM_NUKI_BOTTOM_SIDE = "single_from_nuki_bottom_side"
    SINGLE_FROM_NUKI_TOP_SIDE = "single_from_nuki_top_side"


@dataclass(frozen=True)
class NukiWedgeParameters:
    """Size the wedges (kusabi) of a nuki joint.

         back stickout                front stickout
              |<->|                       |<->|
              |‾‾‾‾‾‾‾‾‾‾‾‾‾‾-------------_____
              |_______________________________|  <- wedge_small_width, measured where the
                  |          post         |         wedge leaves the post

    DOUBLE_NO_OVERLAP reads the sizes differently. Each wedge stops inside the post:

          back stickout   front stickout
              |<--->|<--->|
              |‾‾‾‾‾-----_____                     _____-----‾‾‾‾‾|
              |_______________|                   |_______________|
                    |^             post                 |
                     wedge_small_width, measured where the wedge enters the post

    Attributes:
        wedge_small_width: Thickness of a wedge at the face of the post its thin end leaves from.
            DOUBLE_NO_OVERLAP: its thickness where it enters the post, which is also the height of
            the gap over the nuki.
        wedge_angle: Taper of a wedge, in radians.
        wedge_front_stickout: How far the thin end sticks out of the post.
            DOUBLE_NO_OVERLAP: how far the thin end reaches into the post, past where it enters.
        wedge_back_stickout: How far the thick end sticks out of the post.
            DOUBLE_NO_OVERLAP: the same, which is all of the wedge that shows.
    """
    wedge_small_width: Numeric
    wedge_angle: Numeric = degrees(10)
    wedge_style: NukiWedgeStyle = NukiWedgeStyle.DOUBLE_OVERLAP
    wedge_front_stickout: Numeric = scalar(0)
    wedge_back_stickout: Numeric = scalar(0)


def cut_practice_nuki_joint_on_plane_aligned_timbers(
    arrangement: CrossJointTimberArrangement,
    wedge_parameters: NukiWedgeParameters,
    notch_depth: Numeric = scalar(0),
    notch_width: Optional[Numeric] = None,
) -> Joint:
    """
    Cut a nuki joint: a rail (the nuki) through a mortise in a post, held down by wedges (kusabi)
    driven in above it.

    timber1 is the post and timber2 is the nuki. The nuki's "bottom" here is its side facing the
    post's BOTTOM end, and the wedges go on the opposite side.

             |_______|
      _______________________   <- wedge gap
                ___
      _________|   |_________   <- notch_depth
             |       |
                 ^ notch_width

    [![Nuki joint](../../../assets/joint-drawings/nuki.svg)](../../../assets/joint-drawings/nuki.svg)

    The gap is wedge_small_width + L * tan(wedge_angle) for a single wedge,
    2 * wedge_small_width + L * tan(wedge_angle) for DOUBLE_OVERLAP and wedge_small_width for
    DOUBLE_NO_OVERLAP, where L is the length of the mortise along the nuki. The mortise runs
    through the post's rough stock.

    Args:
        arrangement: timber1 is the post, timber2 the nuki. Must be plane-aligned, with the nuki
            perfect, centered on the post and no wider than it.
        wedge_parameters: Size and style of the wedges.
        notch_depth: Depth of the notch in the nuki's bottom that seats over a ridge left in the
            floor of the mortise. 0 for no notch.
        notch_width: Width of the notch, measured across the post. Defaults to the post's width,
            so the whole floor of the mortise sits in the notch.

    Returns:
        Joint with the post's mortise, the nuki's notch, and a "wedge" accessory. DOUBLE_OVERLAP
        has "wedge_on_nuki" and "wedge_on_post" instead, and DOUBLE_NO_OVERLAP
        "wedge_from_nuki_bottom_side" and "wedge_from_nuki_top_side".

    Raises:
        KumikiArrangementError: If the arrangement does not meet the requirements above.
        AssertionError: If the notch or wedges do not fit, or the nuki cannot pass over the ridge:
            notch_depth must be no more than the whole gap for DOUBLE_OVERLAP, or than
            wedge_small_width for the other styles.
    """
    post = arrangement.timber1
    nuki = arrangement.timber2

    arrangement_check(arrangement.check_plane_aligned(), arrangement)
    if not nuki.is_perfect_timber():
        raise arrangement_error("timber2 (the nuki) must be perfect", arrangement)

    post_direction_global = post.get_length_direction_global()
    nuki_direction_global = nuki.get_length_direction_global()
    cos_crossing = safe_dot_product(post_direction_global, nuki_direction_global)
    if safe_equality_test(Abs(cos_crossing), 1):
        raise arrangement_error("the post and the nuki must not be parallel", arrangement)

    # Joint frame: x along the nuki, y up the post (perpendicular to the nuki), z across the nuki.
    up_global = safe_normalize_vector(post_direction_global - nuki_direction_global * cos_crossing)
    across_global = cross_product(nuki_direction_global, up_global)
    sin_crossing = safe_dot_product(post_direction_global, up_global)
    cot_crossing = cos_crossing / sin_crossing

    post_to_nuki_global = nuki.get_bottom_position_global() - post.get_bottom_position_global()
    if not safe_equality_test(safe_dot_product(post_to_nuki_global, across_global), 0):
        raise arrangement_error("the nuki must pass through the center of the post", arrangement)

    # Where the two centerlines cross.
    post_side_global = cross_product(across_global, post_direction_global)
    nuki_distance_to_crossing = (
        -safe_dot_product(post_to_nuki_global, post_side_global)
        / safe_dot_product(nuki_direction_global, post_side_global)
    )
    crossing_global = nuki.get_bottom_position_global() + nuki_direction_global * nuki_distance_to_crossing
    post_distance_to_crossing = safe_dot_product(
        crossing_global - post.get_bottom_position_global(), post_direction_global)
    if not (0 < nuki_distance_to_crossing < nuki.length and 0 < post_distance_to_crossing < post.length):
        raise arrangement_error("the nuki must cross the post within both their lengths", arrangement)

    nuki_half_height = nuki.get_size_in_direction_3d(up_global) / 2
    nuki_half_width = nuki.get_size_in_direction_3d(across_global) / 2
    post_width = post.get_size_in_direction_3d(post_side_global)
    if safe_compare(nuki_half_width * 2, post.get_size_in_direction_3d(across_global), Comparison.GT):
        raise arrangement_error("the nuki must not be wider than the post", arrangement)

    if notch_width is None:
        notch_width = post_width
    assert 0 <= notch_depth < nuki_half_height * 2, (
        f"notch_depth ({notch_depth}) must be less than the nuki's height ({nuki_half_height * 2})"
    )
    assert safe_compare(notch_width, 0, Comparison.GT) and safe_compare(notch_width, post_width, Comparison.LE), (
        f"notch_width ({notch_width}) must be positive and no more than the post's width ({post_width})"
    )

    small_width = wedge_parameters.wedge_small_width
    front_stickout = wedge_parameters.wedge_front_stickout
    back_stickout = wedge_parameters.wedge_back_stickout
    is_double = wedge_parameters.wedge_style == NukiWedgeStyle.DOUBLE_OVERLAP
    is_no_overlap = wedge_parameters.wedge_style == NukiWedgeStyle.DOUBLE_NO_OVERLAP
    assert small_width >= 0, f"wedge_small_width ({small_width}) must not be negative"
    assert 0 <= wedge_parameters.wedge_angle < pi / 2, "wedge_angle must be in [0, 90) degrees"
    taper = tan(wedge_parameters.wedge_angle)

    # The mortise's length along the nuki, and where it is centered at the nuki's top face.
    mortise_length = post_width / sin_crossing
    mortise_center_x = nuki_half_height * cot_crossing
    # How far a wedge runs inside the post, from where it enters to its tip.
    wedge_reach = front_stickout if is_no_overlap else mortise_length + front_stickout
    wedge_tip_thickness = small_width - front_stickout * taper
    wedge_back_thickness = small_width + (wedge_reach - front_stickout + back_stickout) * taper
    wedge_length = wedge_reach + back_stickout
    assert safe_compare(wedge_tip_thickness, 0, Comparison.GE), (
        "wedge_front_stickout is too long: the wedge tapers to nothing before its tip"
    )
    assert wedge_length > 0, "the wedge stickouts leave no wedge"
    if is_no_overlap:
        assert front_stickout >= 0 and back_stickout >= 0, (
            "the wedge stickouts must not be negative for DOUBLE_NO_OVERLAP"
        )
        assert safe_compare(front_stickout * 2, mortise_length, Comparison.LE), (
            f"wedge_front_stickout ({front_stickout}) must be no more than half the mortise's length "
            f"({mortise_length}) for the wedges not to overlap"
        )

    if is_no_overlap:
        widest_gap = small_width
    else:
        widest_gap = (2 * small_width if is_double else small_width) + mortise_length * taper
    narrowest_gap = widest_gap if is_double else small_width
    assert widest_gap > 0, "the wedges have no thickness: set wedge_small_width or wedge_angle"
    gap_rule = "2 * wedge_small_width + L * tan(wedge_angle)" if is_double else "wedge_small_width"
    assert safe_compare(narrowest_gap, notch_depth, Comparison.GE), (
        f"the wedge gap, {gap_rule} ({narrowest_gap}), must be at least notch_depth ({notch_depth}) "
        "for the nuki to pass over the ridge in the mortise"
    )

    joint_transform = Transform(
        position=crossing_global,
        orientation=Orientation.from_x_and_y(nuki_direction_global, up_global),
    )

    def point_global(x: Numeric, y: Numeric) -> V3:
        return crossing_global + nuki_direction_global * x + up_global * y

    def wedge_profile(drive_sign: int, flat_y: Numeric, taper_sign: int) -> list[V2]:
        """Return a wedge's profile in the joint frame, counter-clockwise.

        drive_sign: +1 if it is driven toward the nuki's top end, -1 toward its bottom end.
        flat_y: height of its untapered face. taper_sign: +1 if it thickens upward from there.
        """
        if is_no_overlap:
            # It enters at the mortise's top edge, where it is as thick as the gap.
            entry_x = (nuki_half_height + small_width) * cot_crossing - drive_sign * mortise_length / 2
            tip_x = entry_x + drive_sign * front_stickout
            back_x = entry_x - drive_sign * back_stickout
        else:
            tip_x = mortise_center_x + drive_sign * (mortise_length / 2 + front_stickout)
            back_x = mortise_center_x - drive_sign * (mortise_length / 2 + back_stickout)
        points = [create_v2(back_x, flat_y), create_v2(tip_x, flat_y)]
        if safe_compare(wedge_tip_thickness, 0, Comparison.GT):
            points.append(create_v2(tip_x, flat_y + taper_sign * wedge_tip_thickness))
        points.append(create_v2(back_x, flat_y + taper_sign * wedge_back_thickness))
        return points if drive_sign * taper_sign > 0 else points[::-1]

    def wedge_accessory(drive_sign: int, flat_y: Numeric, taper_sign: int) -> CSGAccessory:
        return CSGAccessory(
            transform=joint_transform,
            positive_csg=ConvexPolygonExtrusion(
                points=wedge_profile(drive_sign, flat_y, taper_sign),
                start_distance=-nuki_half_width,
                end_distance=nuki_half_width,
            ),
            assembly_freedom=AssemblyFreedom.translation(
                -drive_sign * nuki_direction_global, freed_after=wedge_length),
            assembly_ordering=Ordering(0, -1),
        )

    def through_prism(clearance_over_nuki: Numeric, label: str) -> RectangularPrism:
        """Return the nuki's section, taller by `clearance_over_nuki`, running the nuki's whole line."""
        return RectangularPrism(
            size=create_v2(nuki_half_height * 2 + clearance_over_nuki, nuki_half_width * 2),
            transform=Transform(
                position=point_global(0, clearance_over_nuki / 2),
                orientation=Orientation.from_x_and_y(up_global, across_global),
            ),
            start_distance=None,
            end_distance=None,
            label=CutCSGLabel(label),
        )

    def half_space_through(normal_global: V3, point_on_plane_global: V3, label: Optional[str] = None) -> HalfSpace:
        normal = safe_normalize_vector(normal_global)
        half_space = HalfSpace(normal=normal, offset=safe_dot_product(normal, point_on_plane_global))
        return replace(half_space, label=CutCSGLabel(label)) if label else half_space

    accessories: dict[str, Accessory] = {}
    nuki_top = nuki_half_height
    if is_double:
        mortise_global: CutCSG = through_prism(widest_gap, "through_mortise")
        accessories["wedge_on_nuki"] = wedge_accessory(1, nuki_top, 1)
        accessories["wedge_on_post"] = wedge_accessory(-1, nuki_top + widest_gap, -1)
    elif is_no_overlap:
        mortise_global = through_prism(small_width, "through_mortise")
        accessories["wedge_from_nuki_bottom_side"] = wedge_accessory(1, nuki_top, 1)
        accessories["wedge_from_nuki_top_side"] = wedge_accessory(-1, nuki_top, 1)
    else:
        drive_sign = 1 if wedge_parameters.wedge_style == NukiWedgeStyle.SINGLE_FROM_NUKI_BOTTOM_SIDE else -1
        far_x = mortise_center_x + drive_sign * mortise_length / 2
        # Everything over the nuki and under the wedge's sloped face, within the nuki's width.
        wedge_slot = Difference(
            base=half_space_through(
                -up_global - drive_sign * taper * nuki_direction_global,
                point_global(far_x, nuki_top + small_width),
                "wedge_slope_plane",
            ),
            subtract=[
                half_space_through(-up_global, point_global(0, nuki_top)),
                half_space_through(across_global, crossing_global + across_global * nuki_half_width),
                half_space_through(-across_global, crossing_global - across_global * nuki_half_width),
            ],
            label=CutCSGLabel("wedge_slot"),
        )
        mortise_global = SolidUnion(
            children=[through_prism(small_width, "nuki_passage"), wedge_slot],
            label=CutCSGLabel("through_mortise"),
        )
        accessories["wedge"] = wedge_accessory(drive_sign, nuki_top, 1)

    nuki_negative_csg = None
    if safe_compare(notch_depth, 0, Comparison.GT):
        # The ridge left in the mortise floor, and the notch over it: sides parallel to the post.
        notch_half_length = notch_width / (2 * sin_crossing)
        floor_y = -nuki_half_height
        seat_y = floor_y + notch_depth
        seat_profile = [
            create_v2(floor_y * cot_crossing - notch_half_length, floor_y),
            create_v2(floor_y * cot_crossing + notch_half_length, floor_y),
            create_v2(seat_y * cot_crossing + notch_half_length, seat_y),
            create_v2(seat_y * cot_crossing - notch_half_length, seat_y),
        ]

        def seat(label: str) -> ConvexPolygonExtrusion:
            return ConvexPolygonExtrusion(
                points=seat_profile,
                transform=joint_transform,
                start_distance=-nuki_half_width,
                end_distance=nuki_half_width,
                label=CutCSGLabel(label),
            )

        mortise_global = Difference(
            base=mortise_global,
            subtract=[seat("seat_ridge")],
            label=CutCSGLabel("mortise_waste"),
        )
        nuki_negative_csg = adopt_csg(None, nuki.transform, seat("seat_notch"))

    # The nuki lifts off the ridge along the post, then slides out either way along its own length. The
    # shorter way out is listed first.

    def slide_out(sign: int) -> Tuple[Direction3D, Numeric]:
        return (nuki_direction_global * sign,
                mortise_length / 2 + (nuki_distance_to_crossing if sign > 0 else nuki.length - nuki_distance_to_crossing))

    near_end = 1 if nuki_distance_to_crossing * 2 <= nuki.length else -1
    slides: list = [[slide_out(near_end), slide_out(-near_end)]]
    if safe_compare(notch_depth, 0, Comparison.GT):
        slides.insert(0, (post_direction_global, notch_depth / sin_crossing))

    post_cut = Cutting(
        timber=post,
        negative_csg=adopt_csg(None, post.transform, mortise_global),
        label=CutCSGLabel("mortise_cut"),
    )
    nuki_cut = Cutting(
        timber=nuki,
        negative_csg=nuki_negative_csg,
        label=CutCSGLabel("notch_cut"),
    )

    return Joint(
        cuttings={
            post.ticket.path: with_print_clearance(post_cut),
            nuki.ticket.path: nuki_cut,
        },
        ticket=JointTicket(joint_type="nuki"),
        jointAccessories=accessories,
        assembly=assembly_in_slides(post.ticket.path, post, nuki.ticket.path, slides, accessories),
    )
