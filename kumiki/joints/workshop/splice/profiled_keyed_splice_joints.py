"""
Kumiki - Profiled keyed splice joints: two timbers butted end to end, held by loose keys let into one face.

Dovetail and hammerhead keys.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Dict, List, Optional, TypeVar

from kumiki.construction import SpliceJointTimberArrangement, arrangement_check
from kumiki.csg.cutcsg import (
    ConvexPolygonExtrusion,
    CutCSG,
    CutCSGLabel,
    HalfSpace,
    SolidUnion,
    adopt_csg,
)
from kumiki.csg.print_clearance import with_print_clearance, with_print_clearance_on_contacts
from kumiki.measuring import (
    get_center_point_on_face_global,
    locate_bottom_center_position,
    locate_top_center_position,
)
from kumiki.rule import (
    Comparison,
    Min,
    Numeric,
    Orientation,
    Transform,
    V2,
    create_v2,
    create_v3,
    safe_compare,
    safe_dot_product,
    safe_equality_test,
    safe_zero_test,
    scalar,
)
from kumiki.assembly import Ordering
from kumiki.timber import (
    Accessory,
    AssemblyFreedom,
    CSGAccessory,
    Cutting,
    Joint,
    JointTicket,
    TimberEnd,
    TimberFace,
    TimberLongFace,
)
from ..corner.profiled_corner_joints import (
    SingleDovetailSizeParameter,
    SingleHammerheadSizeParameter,
    _dovetail_profile,
    _hammerhead_profile,
    _Profile,
)
from ..shavings.relief import warn_if_arrangement_timbers_imperfect


@dataclass(frozen=True)
class SingleDovetailKeySizeParameter:
    """
    A dovetail key: two dovetails back to back, narrowest on the splice plane.

          timber1 | timber2
        ________  |  ________
        \\       \\_|_/       /
        /________/ \\________\\      small_width at the splice plane
        |-length-|-|-length-|

    angle: flare of each dovetail's walls from the timbers' length axis, 0 is a straight key
    small_width: width on the splice plane, across the timbers' length
    length: how far the key runs into each timber from the splice plane, along the timbers' length
    depth: how deep the key is let in from `front_face_on_timber1`, along that face's normal.
        None goes all the way through timber1.
    """
    angle: Numeric
    small_width: Numeric
    length: Numeric
    depth: Optional[Numeric] = None


@dataclass(frozen=True)
class SingleHammerheadKeySizeParameter:
    """
    A hammerhead key: two hammerheads neck to neck, meeting on the splice plane.

    hammer_large_width: width of each head, across the timbers' length
    hammer_small_width: width of the neck, across the timbers' length
    hammer_head_length: length of each head along the timbers' length, including the 45 degree
        taper from the neck out to `hammer_large_width`
    hammer_total_length: how far the key runs into each timber from the splice plane, along the
        timbers' length: half the neck and one head
    hammer_depth: how deep the key is let in from `front_face_on_timber1`, along that face's
        normal. None goes all the way through timber1.
    """
    hammer_large_width: Numeric
    hammer_small_width: Numeric
    hammer_head_length: Numeric
    hammer_total_length: Numeric
    hammer_depth: Optional[Numeric] = None


def _check_length(name: str, index: int, field_name: str, length: Numeric, longest: Numeric) -> None:
    """Assert key `index`'s `length` into each timber is positive and no more than `longest`."""
    assert safe_compare(length, 0, Comparison.GT), (
        f"{name} key {index} {field_name} must be greater than 0, got {length}"
    )
    assert safe_compare(longest - length, 0, Comparison.GE), (
        f"{name} key {index} {field_name} ({length}) must be <= the length of timber past the splice ({longest})"
    )


def _dovetail_key_profile(index: int, key: SingleDovetailKeySizeParameter, longest: Numeric) -> _Profile:
    """Return the half of dovetail key `index` in timber2; `_Profile.length` is the key's depth."""
    _check_length("dovetail", index, "length", key.length, longest)
    return _dovetail_profile(index, SingleDovetailSizeParameter(
        angle=key.angle, small_width=key.small_width, depth=key.length, length=key.depth), longest)


def _hammerhead_key_profile(index: int, key: SingleHammerheadKeySizeParameter, longest: Numeric) -> _Profile:
    """Return the half of hammerhead key `index` in timber2; `_Profile.length` is the key's depth."""
    _check_length("hammerhead", index, "hammer_total_length", key.hammer_total_length, longest)
    return _hammerhead_profile(index, SingleHammerheadSizeParameter(
        hammer_large_width=key.hammer_large_width, hammer_small_width=key.hammer_small_width,
        hammer_head_length=key.hammer_head_length, hammer_total_length=key.hammer_total_length,
        hammer_depth=key.hammer_depth), longest)


def _side_face_on_timber1(arrangement: SpliceJointTimberArrangement) -> TimberLongFace:
    """Return the face the key layout is measured from: `top_face_on_timber1`, or the RIGHT or FRONT
    face beside the front face."""
    if arrangement.top_face_on_timber1 is not None:
        return arrangement.top_face_on_timber1
    front_face = arrangement.front_face_on_timber1 or TimberLongFace.FRONT
    if front_face.to.face() in (TimberFace.FRONT, TimberFace.BACK):
        return TimberLongFace.RIGHT
    return TimberLongFace.FRONT


def _distance_of_single(arrangement: SpliceJointTimberArrangement, lateral_offset: Numeric) -> List[Numeric]:
    """Return `distances` for one key `lateral_offset` from timber1's centerline toward the side face."""
    side_face = _side_face_on_timber1(arrangement)
    return [arrangement.timber1.get_size_in_face_normal_axis(side_face) / scalar(2) - lateral_offset]


def cut_practice_dovetail_keyed_butt_splice_joint_on_parallel_and_face_aligned_timbers(
    arrangement: SpliceJointTimberArrangement,
    distances: List[Numeric],
    dovetail_keys: List[SingleDovetailKeySizeParameter],
    joint_center_relative_to_timber1_end: Numeric = scalar(0),
) -> Joint:
    """
    Creates a butt splice held by dovetail keys (千切り継ぎ / Chigiri Tsugi): loose double dovetails let into one face across the splice.

    Both timbers are cut square at the splice plane. Each key is two dovetails back to back,
    narrowest on the splice plane and flaring into each timber, which locks the timbers against
    being drawn apart. The keys drop into their sockets through `front_face_on_timber1`.

    Keys are laid out across `front_face_on_timber1`, along the normal axis of the side face:
    `top_face_on_timber1` when set, otherwise timber1's RIGHT or FRONT face, whichever is beside
    the front face.

    Args:
        arrangement: Splice arrangement. The timbers must be parallel and face aligned, with
            timber2 flush with `front_face_on_timber1` (FRONT if None). `top_face_on_timber1`,
            when set, must be beside the front face.
        distances: Distance to the center of each key along the side face's normal axis, the
            first measured from the side face and each one after from the previous center.
        dovetail_keys: Size of each key, one entry per entry in `distances`.
        joint_center_relative_to_timber1_end: Distance from timber1's end to the splice plane
            along timber1's length, + going into timber1.

    Returns:
        Joint with both cut timbers and the keys, named `key0`, `key1`, ...

    Raises:
        KumikiArrangementError: If the timbers are not parallel and face aligned, their ends do
            not face each other, or their front faces are not flush.
        AssertionError: If the key parameters do not fit the timbers, overlap each other, or
            run past either side of the layout axis.
    """
    return _cut_profiled_keyed_butt_splice_joint(
        arrangement, distances, dovetail_keys, "dovetail", _dovetail_key_profile, "depth",
        joint_center_relative_to_timber1_end)


def cut_practice_single_dovetail_keyed_butt_splice_joint_on_parallel_and_face_aligned_timbers(
    arrangement: SpliceJointTimberArrangement,
    dovetail_key: SingleDovetailKeySizeParameter,
    lateral_offset: Numeric = scalar(0),
    joint_center_relative_to_timber1_end: Numeric = scalar(0),
) -> Joint:
    """
    Creates a butt splice held by one dovetail key.
    See `cut_practice_dovetail_keyed_butt_splice_joint_on_parallel_and_face_aligned_timbers`.

    Args:
        arrangement: Splice arrangement, as for the joint with several keys.
        dovetail_key: Size of the key.
        lateral_offset: Distance of the key's center from timber1's centerline along the side
            face's normal axis, + toward the side face.
        joint_center_relative_to_timber1_end: Distance from timber1's end to the splice plane
            along timber1's length, + going into timber1.
    """
    return cut_practice_dovetail_keyed_butt_splice_joint_on_parallel_and_face_aligned_timbers(
        arrangement, _distance_of_single(arrangement, lateral_offset), [dovetail_key],
        joint_center_relative_to_timber1_end)


def cut_practice_hammerhead_keyed_butt_splice_joint_on_parallel_and_face_aligned_timbers(
    arrangement: SpliceJointTimberArrangement,
    distances: List[Numeric],
    hammerhead_keys: List[SingleHammerheadKeySizeParameter],
    joint_center_relative_to_timber1_end: Numeric = scalar(0),
) -> Joint:
    """
    Creates a butt splice held by hammerhead keys: loose double hammerheads let into one face across the splice.

    The dovetail keyed butt splice with a hammerhead for each dovetail: a straight neck across
    the splice plane with a head in each timber that tapers out at 45 degrees to
    `hammer_large_width`.

    Layout, depth and assembly are as
    `cut_practice_dovetail_keyed_butt_splice_joint_on_parallel_and_face_aligned_timbers`.

    Args:
        arrangement: Splice arrangement, as for the dovetail keyed butt splice.
        distances: Distance to the center of each key along the side face's normal axis, the
            first measured from the side face and each one after from the previous center.
        hammerhead_keys: Size of each key, one entry per entry in `distances`.
        joint_center_relative_to_timber1_end: Distance from timber1's end to the splice plane
            along timber1's length, + going into timber1.

    Returns:
        Joint with both cut timbers and the keys, named `key0`, `key1`, ...

    Raises:
        KumikiArrangementError: If the timbers are not parallel and face aligned, their ends do
            not face each other, or their front faces are not flush.
        AssertionError: If the key parameters do not fit the timbers, overlap each other, or
            run past either side of the layout axis.
    """
    return _cut_profiled_keyed_butt_splice_joint(
        arrangement, distances, hammerhead_keys, "hammerhead", _hammerhead_key_profile, "hammer_depth",
        joint_center_relative_to_timber1_end)


def cut_practice_single_hammerhead_keyed_butt_splice_joint_on_parallel_and_face_aligned_timbers(
    arrangement: SpliceJointTimberArrangement,
    hammerhead_key: SingleHammerheadKeySizeParameter,
    lateral_offset: Numeric = scalar(0),
    joint_center_relative_to_timber1_end: Numeric = scalar(0),
) -> Joint:
    """
    Creates a butt splice held by one hammerhead key.
    See `cut_practice_hammerhead_keyed_butt_splice_joint_on_parallel_and_face_aligned_timbers`.

    Args:
        arrangement: Splice arrangement, as for the joint with several keys.
        hammerhead_key: Size of the key.
        lateral_offset: Distance of the key's center from timber1's centerline along the side
            face's normal axis, + toward the side face.
        joint_center_relative_to_timber1_end: Distance from timber1's end to the splice plane
            along timber1's length, + going into timber1.
    """
    return cut_practice_hammerhead_keyed_butt_splice_joint_on_parallel_and_face_aligned_timbers(
        arrangement, _distance_of_single(arrangement, lateral_offset), [hammerhead_key],
        joint_center_relative_to_timber1_end)


_Size = TypeVar("_Size")


def _cut_profiled_keyed_butt_splice_joint(
    arrangement: SpliceJointTimberArrangement, distances: List[Numeric], sizes: List[_Size], name: str,
    profile_of: Callable[[int, _Size, Numeric], _Profile], depth_name: str,
    joint_center_relative_to_timber1_end: Numeric,
) -> Joint:
    """Cut a butt splice with keys named `name` across it, let into the front face.

    profile_of: returns the half in timber2 of key (index, size, the longest it can be).
    depth_name: what the size struct calls the key's depth, for errors.
    """
    arrangement_check(arrangement.check_face_aligned_and_parallel_axis(), arrangement)
    warn_if_arrangement_timbers_imperfect(arrangement)
    assert len(sizes) > 0, f"at least one {name} key is required"
    assert len(distances) == len(sizes), (
        f"distances and {name}_keys must be the same length, got {len(distances)} and {len(sizes)}"
    )

    timber1 = arrangement.timber1
    timber2 = arrangement.timber2
    front_face = arrangement.front_face_on_timber1 or TimberLongFace.FRONT
    side_face = _side_face_on_timber1(arrangement)
    front_direction_global = timber1.get_face_direction_global(front_face)
    side_direction_global = timber1.get_face_direction_global(side_face)
    end_direction_global = timber1.get_face_direction_global(arrangement.timber1_end)
    arrangement_check(
        None if safe_zero_test(safe_dot_product(front_direction_global, side_direction_global))
        else "front_face_on_timber1 and top_face_on_timber1 must be adjacent faces", arrangement)
    arrangement_check(
        None if safe_equality_test(safe_dot_product(
            end_direction_global, timber2.get_face_direction_global(arrangement.timber2_end)), -1)
        else "timber1_end and timber2_end must face each other", arrangement)

    timber2_front_face = timber2.get_closest_oriented_long_face_from_global_direction(front_direction_global)
    arrangement_check(
        None if safe_zero_test(safe_dot_product(
            get_center_point_on_face_global(timber2_front_face, timber2)
            - get_center_point_on_face_global(front_face, timber1), front_direction_global))
        else "timber2 must be flush with front_face_on_timber1", arrangement)

    # -------------------------------------------------------------------------
    # The splice plane, and how much of each timber is left past it
    # -------------------------------------------------------------------------
    timber1_end_global = (locate_top_center_position(timber1) if arrangement.timber1_end == TimberEnd.TOP
                          else locate_bottom_center_position(timber1)).position
    splice_point_global = timber1_end_global - end_direction_global * joint_center_relative_to_timber1_end
    timber1_cut_distance_from_bottom = safe_dot_product(
        splice_point_global - timber1.get_bottom_position_global(), timber1.get_length_direction_global())
    timber2_cut_distance_from_bottom = safe_dot_product(
        splice_point_global - timber2.get_bottom_position_global(), timber2.get_length_direction_global())
    timber1_length_left = (timber1_cut_distance_from_bottom if arrangement.timber1_end == TimberEnd.TOP
                           else timber1.length - timber1_cut_distance_from_bottom)
    timber2_length_left = (timber2_cut_distance_from_bottom if arrangement.timber2_end == TimberEnd.TOP
                           else timber2.length - timber2_cut_distance_from_bottom)
    longest = Min(timber1_length_left, timber2_length_left)
    assert safe_compare(longest, 0, Comparison.GT), "the splice plane must cross both timbers"

    profiles = [profile_of(index, size, longest) for index, size in enumerate(sizes)]

    # -------------------------------------------------------------------------
    # Marking space: on the front face at the splice plane, x across the layout,
    # y along the timbers into timber2, z into the timbers
    # -------------------------------------------------------------------------
    thickness = timber1.get_size_in_face_normal_axis(front_face)
    timber2_thickness = timber2.get_size_in_face_normal_axis(timber2_front_face)
    marking_transform = Transform(
        position=splice_point_global + front_direction_global * thickness / scalar(2),
        orientation=Orientation.from_z_and_y(z_direction=-front_direction_global, y_direction=end_direction_global))
    layout_direction_global = marking_transform.orientation.matrix[:, 0]
    side_face_sits_at_negative_x = safe_compare(
        safe_dot_product(side_direction_global, layout_direction_global), 0, Comparison.LT)
    layout_dimension = timber1.get_size_in_face_normal_axis(side_face)
    half_layout_dimension = layout_dimension / scalar(2)
    timber2_center_x = safe_dot_product(
        timber2.get_bottom_position_global() - marking_transform.position, layout_direction_global)
    timber2_half_width = timber2.get_size_in_direction_3d(layout_direction_global) / scalar(2)

    def extrusion(piece: List[V2], depth: Numeric, transform: Transform) -> CutCSG:
        return ConvexPolygonExtrusion(points=piece, transform=transform, start_distance=scalar(0),
                                      end_distance=depth, label=CutCSGLabel.NoLabel())

    timber1_sockets: List[CutCSG] = []
    timber2_sockets: List[CutCSG] = []
    keys: Dict[str, Accessory] = {}
    distance_from_side_face = scalar(0)
    previous_edge = scalar(0)
    for index, (profile, distance) in enumerate(zip(profiles, distances)):
        distance_from_side_face = distance_from_side_face + distance
        assert safe_compare(distance_from_side_face - profile.half_width - previous_edge, 0, Comparison.GE), (
            f"{name} key 0 crosses the side face the layout is measured from"
            if index == 0
            else f"{name} key {index} overlaps {name} key {index - 1}"
        )
        previous_edge = distance_from_side_face + profile.half_width
        assert safe_compare(layout_dimension - previous_edge, 0, Comparison.GE), (
            f"{name} key {index} runs past the face opposite the side face the layout is measured from"
        )
        center_x = (-half_layout_dimension + distance_from_side_face if side_face_sits_at_negative_x
                    else half_layout_dimension - distance_from_side_face)
        assert safe_compare(timber2_half_width - profile.half_width - abs(center_x - timber2_center_x), 0, Comparison.GE), (
            f"{name} key {index} runs past a face of timber2"
        )

        depth = thickness if profile.length is None else profile.length
        assert safe_compare(depth, 0, Comparison.GT), (
            f"{name} key {index} {depth_name} must be greater than 0, got {depth}"
        )
        assert safe_compare(Min(thickness, timber2_thickness) - depth, 0, Comparison.GE), (
            f"{name} key {index} {depth_name} ({depth}) must be <= the thickness of both timbers "
            f"({thickness} and {timber2_thickness})"
        )

        timber2_pieces = [[create_v2(center_x + point[0], point[1]) for point in piece] for piece in profile.pieces]
        timber1_pieces = [[create_v2(point[0], -point[1]) for point in reversed(piece)] for piece in timber2_pieces]
        timber1_sockets.extend(extrusion(piece, depth, marking_transform) for piece in timber1_pieces)
        timber2_sockets.extend(extrusion(piece, depth, marking_transform) for piece in timber2_pieces)
        keys[f"key{index}"] = CSGAccessory(
            transform=marking_transform,
            positive_csg=SolidUnion(
                [extrusion(piece, depth, Transform.identity()) for piece in timber1_pieces + timber2_pieces],
                label=CutCSGLabel(f"{name}_key")),
            assembly_freedom=AssemblyFreedom.translation(front_direction_global, freed_after=depth),
            assembly_ordering=Ordering(0, -1),
        )

    def sockets(timber, pieces: List[CutCSG]) -> CutCSG:
        return with_print_clearance(adopt_csg(None, timber.transform, SolidUnion(pieces, label=CutCSGLabel("key_sockets"))))

    # timber1's end takes the butt's print clearance: an end cut can't, so it is cut again where it is.
    up = arrangement.timber1_end == TimberEnd.TOP
    timber1_end_cut = with_print_clearance(HalfSpace(
        normal=create_v3(0, 0, 1 if up else -1),
        offset=timber1_cut_distance_from_bottom if up else -timber1_cut_distance_from_bottom,
        label=CutCSGLabel("splice_cross_cut")))

    timber1_cutting = Cutting(
        timber=timber1,
        maybe_top_end_cut_distance_from_bottom=timber1_cut_distance_from_bottom if up else None,
        maybe_bottom_end_cut_distance_from_bottom=None if up else timber1_cut_distance_from_bottom,
        negative_csg=SolidUnion([timber1_end_cut, sockets(timber1, timber1_sockets)], label=CutCSGLabel("keyed_splice")),
        label=CutCSGLabel("keyed_splice_cut"),
        assembly_freedom=AssemblyFreedom.translation(-end_direction_global, freed_after=scalar(0)),
        assembly_ordering=Ordering(0, 0),
    )
    timber2_cutting = Cutting(
        timber=timber2,
        maybe_top_end_cut_distance_from_bottom=timber2_cut_distance_from_bottom if arrangement.timber2_end == TimberEnd.TOP else None,
        maybe_bottom_end_cut_distance_from_bottom=timber2_cut_distance_from_bottom if arrangement.timber2_end == TimberEnd.BOTTOM else None,
        negative_csg=sockets(timber2, timber2_sockets),
        label=CutCSGLabel("keyed_splice_cut"),
        assembly_freedom=AssemblyFreedom.translation(end_direction_global, freed_after=scalar(0)),
        assembly_ordering=Ordering(0, 0),
    )

    return with_print_clearance_on_contacts(Joint(
        cuttings={"timber1": timber1_cutting, "timber2": timber2_cutting},
        ticket=JointTicket(joint_type=f"{name}_keyed_butt_splice"),
        jointAccessories=keys,
    ))


# Aliases for Japanese joint functions
cut_practice_千切り継ぎ_on_parallel_and_face_aligned_timbers = cut_practice_dovetail_keyed_butt_splice_joint_on_parallel_and_face_aligned_timbers
cut_practice_chigiri_tsugi_on_parallel_and_face_aligned_timbers = cut_practice_dovetail_keyed_butt_splice_joint_on_parallel_and_face_aligned_timbers
cut_practice_single_千切り継ぎ_on_parallel_and_face_aligned_timbers = cut_practice_single_dovetail_keyed_butt_splice_joint_on_parallel_and_face_aligned_timbers
cut_practice_single_chigiri_tsugi_on_parallel_and_face_aligned_timbers = cut_practice_single_dovetail_keyed_butt_splice_joint_on_parallel_and_face_aligned_timbers
