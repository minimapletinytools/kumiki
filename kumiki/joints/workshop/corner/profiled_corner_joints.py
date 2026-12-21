"""
Kumiki - Profiled corner joints: a profile on timber1's end slides into its socket in timber2.

Dovetail, hammerhead and gooseneck corner joints.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Callable, List, Optional, Sequence, Tuple, TypeVar

from kumiki.construction import CornerJointTimberArrangement
from kumiki.csg.cutcsg import (
    HALF_SPACE_PLANE,
    ConvexPolygonExtrusion,
    CutCSG,
    CutCSGLabel,
    Difference,
    FeatureGroup,
    FeatureOverride,
    FeatureProperties,
    HalfSpace,
    Intersection,
    SolidUnion,
    adopt_csg,
    measured_against,
    shoulder_override,
    side_key,
)
from kumiki.measuring import (
    get_center_point_on_face_global,
    mark_distance_from_end_along_centerline,
)
from kumiki.rule import (
    Abs,
    Comparison,
    Max,
    Min,
    Numeric,
    Orientation,
    Transform,
    V2,
    are_vectors_parallel,
    create_v2,
    create_v3,
    pi,
    safe_compare,
    safe_dot_product,
    safe_equality_test,
    safe_zero_test,
    scalar,
    tan,
)
from kumiki.construction import arrangement_check
from kumiki.timber import (
    AssemblyFreedom,
    Cutting,
    Joint,
    JointTicket,
    TimberEnd,
)
from ..shavings.shavings import (
    chop_timber_end_with_half_plane,
    draw_gooseneck_polygon,
    scribe_face_plane_onto_centerline,
)
from ..shavings.relief import warn_if_arrangement_timbers_imperfect
from kumiki.csg.print_clearance import with_print_clearance, with_print_clearance_on_contacts


@dataclass(frozen=True)
class SingleDovetailSizeParameter:
    """
        ______
    ____\\   /_______ }depth
          ^ small_width

    angle: flare of the dovetail walls, 0 is perpendicular (a straight finger)
    small_width: width at the shoulder, where the dovetail is narrowest
    depth: how far the dovetail reaches into timber2. None goes all the way
        through; less than that makes a half blind dovetail. Full blind
        dovetails are done with another joint.
    length: how far the dovetail runs along timber2 from timber2's end face. None runs the whole
        way through timber1; less leaves it hidden from the inside of the corner.
    """
    angle: Numeric
    small_width: Numeric
    depth: Optional[Numeric] = None
    length: Optional[Numeric] = None


#: A dovetail face is named and measurable, and meets the shoulder plane where
#: the dovetail leaves the timber -- that line is the tail's base arris, which is
#: nowhere else, so it has to be derived from the pair.
_DOVETAIL_FACE = FeatureProperties(group=FeatureGroup.TENON)

#: A tail's sides run profile point n to point n+1, so side 1 and side 3 are its
#: flared cheeks and side 2 is the wide leading face it is locked in by. Side 0 is
#: the base, buried in the timber the tail grows out of, and both caps lie in the
#: planes of that timber's own faces -- naming either would derive the same line
#: as the body's own edge with the shoulder plane (see _drop_duplicate_derived).
def _dovetail_face_overrides(face: FeatureProperties = _DOVETAIL_FACE):
    """Return the dovetail's face overrides; each cheek's angle is measured from the wide face."""
    return (
        FeatureOverride(side_key(1), "dovetail_right", measured_against(face, "dovetail_front")),
        FeatureOverride(side_key(2), "dovetail_front", measured_against(face, "dovetail_right", "dovetail_left")),
        FeatureOverride(side_key(3), "dovetail_left", measured_against(face, "dovetail_front")),
    )


_DOVETAIL_FACE_OVERRIDES = _dovetail_face_overrides()

#: At an angle the cheeks are seen edge-on in no view of timber1, so they are measured by the
#: lines they leave on its faces: CROSSING, like the free dovetail's, forms those edges.
_BEVELLED_DOVETAIL_FACE_OVERRIDES = _dovetail_face_overrides(FeatureProperties(group=FeatureGroup.CROSSING))


@dataclass(frozen=True)
class SingleHammerheadSizeParameter:
    """
             v hammer_large_width
          ________
         |        |
          \\      /     }hammer_head_length
    ______|    |_______ }hammer_total_length
            ^ hammer_small_width

    hammer_large_width: width of the head
    hammer_small_width: width of the neck, from the shoulder to the head
    hammer_head_length: length of the head, including the 45 degree taper from the neck out to
        `hammer_large_width`
    hammer_total_length: how far the hammerhead reaches into timber2, neck and head together.
        Less than timber2's thickness makes it half blind.
    hammer_depth: how far the hammerhead is cut along timber2 from timber2's end face. None runs
        the whole way through timber1; less leaves it hidden from the inside of the corner.
    """
    hammer_large_width: Numeric
    hammer_small_width: Numeric
    hammer_head_length: Numeric
    hammer_total_length: Numeric
    hammer_depth: Optional[Numeric] = None


@dataclass(frozen=True)
class SingleGooseneckSizeParameter:
    """
             v gooseneck_large_width
            ____
           /    \\          }gooseneck_head_length
          /_    _\\
    ________|  |________   }gooseneck_length
             ^ gooseneck_small_width

    gooseneck_length: how far the gooseneck reaches into timber2, neck and head together. Less
        than timber2's thickness makes it half blind.
    gooseneck_small_width: width of the neck, and of the head's tip
    gooseneck_large_width: width of the head where it steps out from the neck
    gooseneck_head_length: length of the head, back from the tip
    gooseneck_depth: how far the gooseneck is cut along timber2 from timber2's end face. None runs
        the whole way through timber1; less leaves it hidden from the inside of the corner.
    """
    gooseneck_length: Numeric
    gooseneck_small_width: Numeric
    gooseneck_large_width: Numeric
    gooseneck_head_length: Numeric
    gooseneck_depth: Optional[Numeric] = None


@dataclass(frozen=True)
class _Profile:
    """A profile on the shoulder, centered on x = 0, with y into timber2.

    pieces: the convex polygons that make it up.
    overrides: each piece's face overrides, given whether the corner is square.
    half_width: half its greatest width.
    length: how far it runs along timber2 from timber2's end face; None for all the way through timber1.
    """
    pieces: List[List[V2]]
    overrides: Callable[[bool], List[Sequence[FeatureOverride]]]
    half_width: Numeric
    depth: Numeric
    length: Optional[Numeric] = None
    # What the size struct calls `length`, for errors.
    length_name: str = "length"


def _depth(name: str, index: int, depth: Optional[Numeric], socket_timber_thickness: Numeric,
           field_name: str = "depth") -> Numeric:
    """Return `depth`, or timber2's thickness for None, asserting it fits timber2. `field_name` names it in errors."""
    depth = socket_timber_thickness if depth is None else depth
    assert safe_compare(depth, 0, Comparison.GT), (
        f"{name} {index} {field_name} must be greater than 0, got {depth}"
    )
    assert safe_compare(socket_timber_thickness - depth, 0, Comparison.GE), (
        f"{name} {index} {field_name} ({depth}) must be <= the timber2 thickness it cuts into ({socket_timber_thickness})"
    )
    return depth


def _dovetail_profile(index: int, dovetail: SingleDovetailSizeParameter, socket_timber_thickness: Numeric) -> _Profile:
    """Return dovetail `index`'s profile, narrow at the shoulder and flaring into timber2."""
    depth = _depth("dovetail", index, dovetail.depth, socket_timber_thickness)
    assert safe_compare(dovetail.small_width, 0, Comparison.GT), (
        f"dovetail {index} small_width must be greater than 0, got {dovetail.small_width}"
    )
    assert safe_compare(dovetail.angle, 0, Comparison.GE), (
        f"dovetail {index} angle must be non-negative, got {dovetail.angle}"
    )
    assert safe_compare(dovetail.angle - pi / scalar(2), 0, Comparison.LT), (
        f"dovetail {index} angle must be less than 90 degrees, got {dovetail.angle}"
    )
    half_small_width = dovetail.small_width / scalar(2)
    half_large_width = half_small_width + depth * tan(dovetail.angle)
    return _Profile(
        pieces=[[
            create_v2(-half_small_width, scalar(0)),
            create_v2(half_small_width, scalar(0)),
            create_v2(half_large_width, depth),
            create_v2(-half_large_width, depth),
        ]],
        overrides=lambda square: [_DOVETAIL_FACE_OVERRIDES if square else _BEVELLED_DOVETAIL_FACE_OVERRIDES],
        half_width=half_large_width, depth=depth, length=dovetail.length)


def _necked_overrides(name: str, pieces: List[List[V2]], head_sides: Sequence[Tuple[int, str]],
                      square: bool) -> List[Sequence[FeatureOverride]]:
    """Return the face overrides of a neck and head, or of a head alone when `pieces` is only that.

    head_sides: (side index, name after `<name>_`) of the head's named sides; "right" and "left"
        are measured against each other.
    """
    face = _DOVETAIL_FACE if square else FeatureProperties(group=FeatureGroup.CROSSING)
    partner = {"right": "left", "left": "right"}

    def named(sides: Sequence[Tuple[int, str]], prefix: str) -> List[FeatureOverride]:
        return [FeatureOverride(
            side_key(side), f"{prefix}_{side_name}",
            measured_against(face, f"{prefix}_{partner[side_name]}") if side_name in partner else face)
            for side, side_name in sides]

    head = named(head_sides, name)
    return [head] if len(pieces) == 1 else [named([(0, "right"), (2, "left")], f"{name}_neck"), head]


def _hammerhead_profile(index: int, hammerhead: SingleHammerheadSizeParameter, socket_timber_thickness: Numeric) -> _Profile:
    """Return hammerhead `index`'s profile: a neck, then a head that tapers out at 45 degrees."""
    depth = _depth("hammerhead", index, hammerhead.hammer_total_length, socket_timber_thickness,
                   "hammer_total_length")
    half_small_width = hammerhead.hammer_small_width / scalar(2)
    half_large_width = hammerhead.hammer_large_width / scalar(2)
    taper_length = half_large_width - half_small_width
    neck_length = depth - hammerhead.hammer_head_length
    assert safe_compare(hammerhead.hammer_small_width, 0, Comparison.GT), (
        f"hammerhead {index} hammer_small_width must be greater than 0, got {hammerhead.hammer_small_width}"
    )
    assert safe_compare(taper_length, 0, Comparison.GT), (
        f"hammerhead {index} hammer_large_width ({hammerhead.hammer_large_width}) must be greater than "
        f"hammer_small_width ({hammerhead.hammer_small_width})"
    )
    assert safe_compare(hammerhead.hammer_head_length, taper_length, Comparison.GT), (
        f"hammerhead {index} hammer_head_length ({hammerhead.hammer_head_length}) must be greater than its "
        f"45 degree taper, (hammer_large_width - hammer_small_width) / 2 = {taper_length}"
    )
    assert safe_compare(neck_length, 0, Comparison.GE), (
        f"hammerhead {index} hammer_head_length ({hammerhead.hammer_head_length}) must be <= hammer_total_length ({depth})"
    )
    pieces = [[
        create_v2(-half_small_width, neck_length),
        create_v2(half_small_width, neck_length),
        create_v2(half_large_width, neck_length + taper_length),
        create_v2(half_large_width, depth),
        create_v2(-half_large_width, depth),
        create_v2(-half_large_width, neck_length + taper_length),
    ]]
    if not safe_zero_test(neck_length):
        pieces.insert(0, [
            create_v2(half_small_width, scalar(0)),
            create_v2(half_small_width, neck_length),
            create_v2(-half_small_width, neck_length),
            create_v2(-half_small_width, scalar(0)),
        ])
    head_sides = [(1, "right_taper"), (2, "right"), (3, "front"), (4, "left"), (5, "left_taper")]
    return _Profile(pieces=pieces, overrides=lambda square: _necked_overrides("hammerhead", pieces, head_sides, square),
                    half_width=half_large_width, depth=depth, length=hammerhead.hammer_depth, length_name="hammer_depth")


def _gooseneck_profile(index: int, gooseneck: SingleGooseneckSizeParameter, socket_timber_thickness: Numeric) -> _Profile:
    """Return gooseneck `index`'s profile: a neck, then a head that steps out and narrows to its tip."""
    depth = _depth("gooseneck", index, gooseneck.gooseneck_length, socket_timber_thickness, "gooseneck_length")
    assert safe_compare(gooseneck.gooseneck_small_width, 0, Comparison.GT), (
        f"gooseneck {index} gooseneck_small_width must be greater than 0, got {gooseneck.gooseneck_small_width}"
    )
    assert safe_compare(gooseneck.gooseneck_large_width, gooseneck.gooseneck_small_width, Comparison.GT), (
        f"gooseneck {index} gooseneck_large_width ({gooseneck.gooseneck_large_width}) must be greater than "
        f"gooseneck_small_width ({gooseneck.gooseneck_small_width})"
    )
    assert safe_compare(gooseneck.gooseneck_head_length, 0, Comparison.GT), (
        f"gooseneck {index} gooseneck_head_length must be greater than 0, got {gooseneck.gooseneck_head_length}"
    )
    assert safe_compare(depth - gooseneck.gooseneck_head_length, 0, Comparison.GE), (
        f"gooseneck {index} gooseneck_head_length ({gooseneck.gooseneck_head_length}) must be <= gooseneck_length ({depth})"
    )
    pieces = draw_gooseneck_polygon(depth, gooseneck.gooseneck_small_width, gooseneck.gooseneck_large_width,
                                    gooseneck.gooseneck_head_length)
    if safe_zero_test(depth - gooseneck.gooseneck_head_length):
        pieces = pieces[1:]
    head_sides = [(1, "right"), (2, "front"), (3, "left")]
    return _Profile(pieces=pieces, overrides=lambda square: _necked_overrides("gooseneck", pieces, head_sides, square),
                    half_width=gooseneck.gooseneck_large_width / scalar(2), depth=depth, length=gooseneck.gooseneck_depth, length_name="gooseneck_depth")


def _with_front_face_on_timber1(arrangement: CornerJointTimberArrangement) -> CornerJointTimberArrangement:
    """Return `arrangement` with `front_face_on_timber1` set, to the face along the corner plane's normal if unset."""
    if arrangement.front_face_on_timber1 is not None:
        return arrangement
    return replace(arrangement, front_face_on_timber1=arrangement.timber1.get_closest_oriented_long_face_from_global_direction(
        arrangement.compute_normalized_timber_cross_product()))


def _distance_of_single(arrangement: CornerJointTimberArrangement, lateral_offset: Numeric) -> List[Numeric]:
    """Return `distances` for one profile `lateral_offset` from the center toward `front_face_on_timber1`."""
    face = arrangement.front_face_on_timber1
    assert face is not None
    return [arrangement.timber1.get_size_in_face_normal_axis(face) / scalar(2) - lateral_offset]


# dovetail measurement starts from front_face_on_timber1
# distances are measured from the CENTERs of the dovetails, starting from front_face_on_timber1 and then from the center of one dovetail to the next
# dovetails positives are cut into timber1, negatives are cut into timber2
def cut_dovetail_corner_joint(arrangement: CornerJointTimberArrangement, distances: List[Numeric], dovetails: List[SingleDovetailSizeParameter]) -> Joint:
    """
    Creates a dovetail corner joint: a row of interlocking dovetails across a corner.

    timber1 keeps the dovetails and timber2 receives the matching sockets, so the two
    interlock through the corner the way a drawer front interlocks with a drawer side.
    Each dovetail starts at the shoulder -- the near face of timber2 -- and widens as it
    reaches `depth` into timber2, which locks timber1 against being drawn away from the
    corner. A dovetail whose depth is timber2's full thickness is a through dovetail and
    shows on timber2's outside face; a shallower one is half blind. Dovetails span
    timber1's whole thickness through the corner, so the joint assembles by sliding
    timber1 along timber2's length axis and nothing else.

    The corner may be at any angle in the plane the timbers share. The dovetail walls run
    along timber2's length, square to its end, so at an angle the shoulder and the tails
    are sawn at a bevel across timber1.

    Dovetails are laid out across timber1's outside face along the axis normal to
    `front_face_on_timber1`, measured into the timber from that face. `depth`, `angle`
    and `small_width` are taken square to timber2's length, from its near face.

    Both timbers are end cut to the far face of the other, so the corner reads flush on
    both outside faces.

    [![Through dovetail corner](../../../assets/joint-drawings/through-dovetails.svg)](../../../assets/joint-drawings/through-dovetails.svg)
    [![Half-blind dovetail corner](../../../assets/joint-drawings/half-blind-dovetails.svg)](../../../assets/joint-drawings/half-blind-dovetails.svg)

    Args:
        arrangement: Corner arrangement. timber1 carries the dovetails and timber2 the
            sockets; the timbers must be plane aligned, not parallel, and flush across
            the `front_face_on_timber1` axis. `front_face_on_timber1` must be set -- the
            dovetail layout is measured from it.
        distances: Distance to the center of each dovetail, the first measured from
            `front_face_on_timber1` and each one after from the previous center.
        dovetails: Size of each dovetail, one entry per entry in `distances`.

    Returns:
        Joint object containing the two CutTimbers.

    Raises:
        KumikiArrangementError: If the timbers are not plane aligned, or
            `front_face_on_timber1` does not point along the corner plane normal.
        AssertionError: If the timbers are parallel, or the dovetail parameters do not
            fit the timbers, overlap each other, or run past either face of the layout axis.
    """
    return _cut_profiled_corner_joint(arrangement, distances, dovetails, "dovetail", _dovetail_profile)


def cut_single_dovetail_corner_joint(arrangement: CornerJointTimberArrangement, dovetail: SingleDovetailSizeParameter,
                                     lateral_offset: Numeric = scalar(0)) -> Joint:
    """
    Creates a dovetail corner joint with one dovetail. See `cut_dovetail_corner_joint`.

    Args:
        arrangement: Corner arrangement. `front_face_on_timber1` defaults to timber1's face along
            the normal of the plane the timbers share.
        dovetail: Size of the dovetail.
        lateral_offset: Distance of the dovetail's center from timber1's centerline, + toward
            `front_face_on_timber1`.
    """
    arrangement = _with_front_face_on_timber1(arrangement)
    return cut_dovetail_corner_joint(arrangement, _distance_of_single(arrangement, lateral_offset), [dovetail])


def cut_practice_hammerhead_corner_joint(arrangement: CornerJointTimberArrangement, distances: List[Numeric],
                                         hammerheads: List[SingleHammerheadSizeParameter]) -> Joint:
    """
    Creates a hammerhead corner joint (木口蟻 / Kiguchi Ari): hammerhead tenons across a corner.

    The dovetail corner joint with a hammerhead for each dovetail: a straight neck from the
    shoulder, then a head that tapers out at 45 degrees to `hammer_large_width`. The head locks
    timber1 against being drawn away from the corner. Sometimes used at the corners of mudsills.

    Layout, depth, end cuts and assembly are as `cut_dovetail_corner_joint`.

    [![Hammerhead corner](../../../assets/joint-drawings/kiguchi-ari.svg)](../../../assets/joint-drawings/kiguchi-ari.svg)

    Args:
        arrangement: Corner arrangement, as for `cut_dovetail_corner_joint`. timber1 carries the
            hammerheads and timber2 the sockets.
        distances: Distance to the center of each hammerhead, the first measured from
            `front_face_on_timber1` and each one after from the previous center.
        hammerheads: Size of each hammerhead, one entry per entry in `distances`.

    Raises:
        KumikiArrangementError: If the timbers are not plane aligned, or
            `front_face_on_timber1` does not point along the corner plane normal.
        AssertionError: If the timbers are parallel, or the hammerhead parameters do not
            fit the timbers, overlap each other, or run past either face of the layout axis.
    """
    return _cut_profiled_corner_joint(arrangement, distances, hammerheads, "hammerhead", _hammerhead_profile)


def cut_practice_single_hammerhead_corner_joint(arrangement: CornerJointTimberArrangement,
                                                hammerhead: SingleHammerheadSizeParameter,
                                                lateral_offset: Numeric = scalar(0)) -> Joint:
    """
    Creates a hammerhead corner joint (木口蟻 / Kiguchi Ari) with one hammerhead. See `cut_practice_hammerhead_corner_joint`.

    Args:
        arrangement: Corner arrangement. `front_face_on_timber1` defaults to timber1's face along
            the normal of the plane the timbers share.
        hammerhead: Size of the hammerhead.
        lateral_offset: Distance of the hammerhead's center from timber1's centerline, + toward
            `front_face_on_timber1`.
    """
    arrangement = _with_front_face_on_timber1(arrangement)
    return cut_practice_hammerhead_corner_joint(arrangement, _distance_of_single(arrangement, lateral_offset), [hammerhead])


def cut_practice_gooseneck_corner_joint(arrangement: CornerJointTimberArrangement, distances: List[Numeric],
                                        goosenecks: List[SingleGooseneckSizeParameter]) -> Joint:
    """
    Creates a gooseneck corner joint (鎌枘組み / Kama Hozo Kumi): gooseneck tenons across a corner.

    The dovetail corner joint with a gooseneck for each dovetail: a straight neck from the
    shoulder, then a head that steps out to `gooseneck_large_width` and narrows to its tip. The
    head's step locks timber1 against being drawn away from the corner.

    Layout, depth, end cuts and assembly are as `cut_dovetail_corner_joint`.

    [![Gooseneck corner](../../../assets/joint-drawings/kama-hozo-kumi.svg)](../../../assets/joint-drawings/kama-hozo-kumi.svg)

    Args:
        arrangement: Corner arrangement, as for `cut_dovetail_corner_joint`. timber1 carries the
            goosenecks and timber2 the sockets.
        distances: Distance to the center of each gooseneck, the first measured from
            `front_face_on_timber1` and each one after from the previous center.
        goosenecks: Size of each gooseneck, one entry per entry in `distances`.

    Raises:
        KumikiArrangementError: If the timbers are not plane aligned, or
            `front_face_on_timber1` does not point along the corner plane normal.
        AssertionError: If the timbers are parallel, or the gooseneck parameters do not
            fit the timbers, overlap each other, or run past either face of the layout axis.
    """
    return _cut_profiled_corner_joint(arrangement, distances, goosenecks, "gooseneck", _gooseneck_profile)


def cut_practice_single_gooseneck_corner_joint(arrangement: CornerJointTimberArrangement,
                                               gooseneck: SingleGooseneckSizeParameter,
                                               lateral_offset: Numeric = scalar(0)) -> Joint:
    """
    Creates a gooseneck corner joint (鎌枘組み / Kama Hozo Kumi) with one gooseneck. See `cut_practice_gooseneck_corner_joint`.

    Args:
        arrangement: Corner arrangement. `front_face_on_timber1` defaults to timber1's face along
            the normal of the plane the timbers share.
        gooseneck: Size of the gooseneck.
        lateral_offset: Distance of the gooseneck's center from timber1's centerline, + toward
            `front_face_on_timber1`.
    """
    arrangement = _with_front_face_on_timber1(arrangement)
    return cut_practice_gooseneck_corner_joint(arrangement, _distance_of_single(arrangement, lateral_offset), [gooseneck])


_Size = TypeVar("_Size")


def _cut_profiled_corner_joint(arrangement: CornerJointTimberArrangement, distances: List[Numeric], sizes: List[_Size],
                               name: str, profile_of: Callable[[int, _Size, Numeric], _Profile]) -> Joint:
    """Cut a corner joint of profiles named `name` on timber1 and their sockets in timber2.

    profile_of: returns the profile of (index, size, timber2's thickness where the profiles enter).
    """
    arrangement_check(arrangement.check_plane_aligned(), arrangement)
    assert not are_vectors_parallel(
        arrangement.timber1.get_length_direction_global(), arrangement.timber2.get_length_direction_global()
    ), f"timber1 and timber2 cannot be parallel for a {name} corner joint"

    warn_if_arrangement_timbers_imperfect(arrangement)

    front_face_on_dovetail_timber = arrangement.front_face_on_timber1
    assert front_face_on_dovetail_timber is not None, (
        f"arrangement.front_face_on_timber1 must be set, the {name} layout is measured from it"
    )
    assert len(sizes) > 0, f"at least one {name} is required"
    assert len(distances) == len(sizes), (
        f"distances and {name}s must be the same length, got {len(distances)} and {len(sizes)}"
    )

    dovetail_timber = arrangement.timber1
    socket_timber = arrangement.timber2
    dovetail_timber_end = arrangement.timber1_end
    socket_timber_end = arrangement.timber2_end

    dovetail_end_direction_global = dovetail_timber.get_face_direction_global(dovetail_timber_end)
    socket_end_direction_global = socket_timber.get_face_direction_global(socket_timber_end)

    # The face on timber2 the dovetails enter through bounds how deep they can go.
    socket_entry_face = socket_timber.get_closest_oriented_long_face_from_global_direction(-dovetail_end_direction_global)
    socket_timber_thickness = socket_timber.get_size_in_face_normal_axis(socket_entry_face)

    profiles = [profile_of(index, size, socket_timber_thickness) for index, size in enumerate(sizes)]

    # -------------------------------------------------------------------------
    # Marking space: on the shoulder, x across the layout, y into timber2 square to
    # its length, z along timber2's length toward its end (the way the joint slides)
    # -------------------------------------------------------------------------
    dovetail_timber_inside_face = dovetail_timber.get_closest_oriented_long_face_from_global_direction(-socket_end_direction_global)
    dovetail_timber_outside_face = dovetail_timber_inside_face.to.face().get_opposite_face().to.long_face()
    dovetail_timber_thickness = dovetail_timber.get_size_in_face_normal_axis(dovetail_timber_outside_face)
    outside_direction_global = dovetail_timber.get_face_direction_global(dovetail_timber_outside_face)
    into_socket_direction_global = -socket_timber.get_face_direction_global(socket_entry_face)
    slide_direction_global = socket_timber.get_length_direction_global() * (
        scalar(1) if socket_timber_end == TimberEnd.TOP else scalar(-1))
    # Square corners keep the exact tails, shoulder and end cuts they always had.
    square_corner = safe_zero_test(safe_dot_product(
        dovetail_timber.get_length_direction_global(), socket_timber.get_length_direction_global()))

    front_face_direction_global = dovetail_timber.get_face_direction_global(front_face_on_dovetail_timber)
    layout_dimension = dovetail_timber.get_size_in_face_normal_axis(front_face_on_dovetail_timber)
    half_layout_dimension = layout_dimension / scalar(2)

    socket_timber_front_face = socket_timber.get_closest_oriented_long_face_from_global_direction(front_face_direction_global)
    assert safe_equality_test(
        socket_timber.get_size_in_face_normal_axis(socket_timber_front_face), layout_dimension
    ) and safe_equality_test(
        safe_dot_product(get_center_point_on_face_global(socket_timber_front_face, socket_timber), front_face_direction_global),
        safe_dot_product(get_center_point_on_face_global(front_face_on_dovetail_timber, dovetail_timber), front_face_direction_global),
    ), f"timber1 and timber2 must be flush across the front_face_on_timber1 axis for a {name} corner joint"

    # The shoulder is timber2's near face: where the dovetails leave timber1's body.
    socket_entry_plane = scribe_face_plane_onto_centerline(
        face=socket_entry_face.to.face(),
        face_timber=socket_timber,
    )
    shoulder_mark = mark_distance_from_end_along_centerline(socket_entry_plane, dovetail_timber, dovetail_timber_end)
    shoulder_distance_from_end = shoulder_mark.distance
    assert safe_compare(shoulder_distance_from_end, 0, Comparison.GT), (
        f"timber1 must reach past timber2's near face for a {name} corner joint"
    )
    # On timber1's centerline, so profile x = 0 is the middle of the layout.
    marking_origin_global = shoulder_mark.locate().position
    marking_transform = Transform(position=marking_origin_global, orientation=Orientation.from_z_and_y(
        z_direction=slide_direction_global, y_direction=into_socket_direction_global))
    layout_direction_global = marking_transform.orientation.matrix[:, 0]
    front_face_sits_at_negative_profile_x = safe_compare(
        safe_dot_product(front_face_direction_global, layout_direction_global), 0, Comparison.LT
    )

    def profile_x_of(distance_from_front_face: Numeric) -> Numeric:
        """Profile x of a distance measured into timber1 from front_face_on_timber1."""
        if front_face_sits_at_negative_profile_x:
            return -half_layout_dimension + distance_from_front_face
        return half_layout_dimension - distance_from_front_face

    # timber1 lies between its inside and outside faces. Square to the slide, that is the
    # extrusion's length; at an angle the faces are bevelled to it, so the tails run on
    # and are cut off by them.
    half_thickness = dovetail_timber_thickness / scalar(2)
    tail_ends = (-half_thickness, half_thickness) if square_corner else (None, None)

    def between_timber1_faces(csg: CutCSG, label: CutCSGLabel) -> CutCSG:
        """`csg` cut back to timber1's inside and outside faces, at an angle; as is when square."""
        if square_corner:
            return csg
        faces = [HalfSpace(normal=-sign * outside_direction_global, offset=safe_dot_product(
                     -sign * outside_direction_global, marking_origin_global + outside_direction_global * sign * half_thickness),
                     label=CutCSGLabel(f"{name}_bevel"))
                 for sign in (scalar(1), scalar(-1))]
        return Intersection(Intersection(csg, faces[0]), faces[1], label=label)

    # -------------------------------------------------------------------------
    # The profiles' pieces, placed along the layout
    # -------------------------------------------------------------------------
    placed_pieces: List[List[List[V2]]] = []
    distance_from_front_face = scalar(0)
    previous_edge = scalar(0)
    for index, (profile, distance) in enumerate(zip(profiles, distances)):
        distance_from_front_face = distance_from_front_face + distance
        assert safe_compare(distance_from_front_face - profile.half_width - previous_edge, 0, Comparison.GE), (
            f"{name} 0 crosses front_face_on_timber1"
            if index == 0
            else f"{name} {index} overlaps {name} {index - 1}"
        )
        previous_edge = distance_from_front_face + profile.half_width
        assert safe_compare(layout_dimension - previous_edge, 0, Comparison.GE), (
            f"{name} {index} runs past the face opposite front_face_on_timber1"
        )

        center_x = profile_x_of(distance_from_front_face)
        placed_pieces.append([[create_v2(center_x + point[0], point[1]) for point in piece]
                              for piece in profile.pieces])

    # How far timber1's faces are apart along the slide: the longest a profile can be.
    through_length = dovetail_timber_thickness / Abs(safe_dot_product(outside_direction_global, slide_direction_global))
    for index, profile in enumerate(profiles):
        assert profile.length is None or (
            safe_compare(profile.length, 0, Comparison.GT)
            and safe_compare(through_length - profile.length, 0, Comparison.GE)
        ), f"{name} {index} {profile.length_name} ({profile.length}) must be greater than 0 and <= the way through timber1 ({through_length})"

    def extrusion(piece: List[V2], overrides: Sequence[FeatureOverride], length: Optional[Numeric]) -> CutCSG:
        """Return `piece` extruded along the slide, back `length` from timber2's end face."""
        if length is None or safe_equality_test(length, through_length):
            return ConvexPolygonExtrusion(points=piece, transform=marking_transform, start_distance=tail_ends[0],
                                          end_distance=tail_ends[1], feature_overrides=overrides,
                                          label=CutCSGLabel.NoLabel())
        if square_corner:
            return ConvexPolygonExtrusion(points=piece, transform=marking_transform,
                                          start_distance=half_thickness - length, end_distance=half_thickness,
                                          feature_overrides=overrides, label=CutCSGLabel.NoLabel())
        # At an angle the profile stops at a plane parallel to timber2's bevelled end face.
        back_plane_point_global = marking_origin_global + outside_direction_global * half_thickness \
            - slide_direction_global * length
        return Intersection(
            ConvexPolygonExtrusion(points=piece, transform=marking_transform, feature_overrides=overrides,
                                   label=CutCSGLabel.NoLabel()),
            HalfSpace(normal=outside_direction_global,
                      offset=safe_dot_product(outside_direction_global, back_plane_point_global),
                      label=CutCSGLabel(f"{name}_length_plane")))

    # A profile's faces belong to the timber that keeps it, so they are named on the
    # dovetail timber's copies. The sockets are cut with plain ones: the walls they
    # leave are the receiving timber's own surfaces, not the profile's.
    dovetails_csg = adopt_csg(None, dovetail_timber.transform, between_timber1_faces(SolidUnion(
        [extrusion(piece, overrides, profile.length)
         for profile, pieces in zip(profiles, placed_pieces)
         for piece, overrides in zip(pieces, profile.overrides(square_corner))],
        label=CutCSGLabel(f"{name}s"),
    ), CutCSGLabel(f"bevelled_{name}s")))
    sockets_csg = adopt_csg(None, socket_timber.transform, between_timber1_faces(SolidUnion(
        [extrusion(piece, (), profile.length)
         for profile, pieces in zip(profiles, placed_pieces) for piece in pieces],
        label=CutCSGLabel(f"{name}_sockets"),
    ), CutCSGLabel(f"bevelled_{name}_sockets")))

    # Everything past the shoulder comes away from timber1 except the dovetails. A half
    # space rather than a prism, so material outside the perfect timber within goes too.
    if square_corner:
        shoulder_half_space = chop_timber_end_with_half_plane(
            timber=dovetail_timber,
            end=dovetail_timber_end,
            distance_from_end_to_cut=shoulder_distance_from_end,
            label=CutCSGLabel("shoulder"),
            is_shoulder=True,
        )
    else:
        shoulder_half_space = adopt_csg(None, dovetail_timber.transform, HalfSpace(
            normal=into_socket_direction_global,
            offset=safe_dot_product(into_socket_direction_global, marking_origin_global),
            label=CutCSGLabel("shoulder"),
            feature_overrides=[shoulder_override(HALF_SPACE_PLANE, name="shoulder", group=FeatureGroup.SHOULDER_PLANE)],
        ))
    dovetail_timber_negative_csg: CutCSG = Difference(
        shoulder_half_space, [dovetails_csg], label=CutCSGLabel(f"{name}_waste"),
    )
    socket_timber_negative_csg: CutCSG = sockets_csg

    # -------------------------------------------------------------------------
    # End cuts: each timber is cut to the far face of the other
    # note that techincally timber1 could have a shorter maybe end cut if all the tenons are half blind but we don't bother with that. please preserve this comment
    # -------------------------------------------------------------------------
    socket_timber_far_face = socket_entry_face.to.face().get_opposite_face()
    dovetail_timber_end_cut_distance_from_bottom = _end_cut_distance_from_bottom(
        dovetail_timber, dovetail_timber_end,
        get_center_point_on_face_global(socket_timber_far_face, socket_timber),
        socket_timber.get_face_direction_global(socket_timber_far_face),
    )
    socket_timber_end_cut_distance_from_bottom = _end_cut_distance_from_bottom(
        socket_timber, socket_timber_end,
        get_center_point_on_face_global(dovetail_timber_outside_face, dovetail_timber), outside_direction_global,
    )
    if not square_corner:
        # The square end cuts reach the bevel's far corner; these take the rest.
        dovetail_timber_negative_csg = SolidUnion([dovetail_timber_negative_csg, _bevelled_end_cut(
            dovetail_timber, get_center_point_on_face_global(socket_timber_far_face, socket_timber),
            socket_timber.get_face_direction_global(socket_timber_far_face))], label=CutCSGLabel(f"{name}_cut"))
        socket_timber_negative_csg = SolidUnion([socket_timber_negative_csg, _bevelled_end_cut(
            socket_timber, get_center_point_on_face_global(dovetail_timber_outside_face, dovetail_timber),
            outside_direction_global)], label=CutCSGLabel(f"{name}_socket_cut"))

    # The dovetails only leave their sockets out through timber2's end face, sliding
    # along it for the length of timber1's faces there.
    freed_after = scalar(0)
    for profile in profiles:
        freed_after = Max(freed_after, through_length if profile.length is None else profile.length)

    dovetail_timber_cutting = Cutting(
        timber=dovetail_timber,
        maybe_top_end_cut_distance_from_bottom=dovetail_timber_end_cut_distance_from_bottom if dovetail_timber_end == TimberEnd.TOP else None,
        maybe_bottom_end_cut_distance_from_bottom=dovetail_timber_end_cut_distance_from_bottom if dovetail_timber_end == TimberEnd.BOTTOM else None,
        negative_csg=dovetail_timber_negative_csg,
        label=CutCSGLabel(f"{name}_cut"),
        assembly_freedom=AssemblyFreedom.translation(slide_direction_global, freed_after=freed_after),
    )

    socket_timber_cutting = Cutting(
        timber=socket_timber,
        maybe_top_end_cut_distance_from_bottom=socket_timber_end_cut_distance_from_bottom if socket_timber_end == TimberEnd.TOP else None,
        maybe_bottom_end_cut_distance_from_bottom=socket_timber_end_cut_distance_from_bottom if socket_timber_end == TimberEnd.BOTTOM else None,
        negative_csg=socket_timber_negative_csg,
        label=CutCSGLabel(f"{name}_socket_cut"),
        assembly_freedom=AssemblyFreedom.translation(-slide_direction_global, freed_after=freed_after),
    )

    return with_print_clearance_on_contacts(Joint(
        cuttings={
            f"{name}_timber": dovetail_timber_cutting,
            "socket_timber": with_print_clearance(socket_timber_cutting),
        },
        ticket=JointTicket(joint_type=f"{name}_corner"),
        jointAccessories={},
    ))


def _end_cut_distance_from_bottom(timber, end: TimberEnd, point_global, normal_global) -> Numeric:
    """Return where to end cut `timber` (from its bottom) so it reaches the plane through `point_global`
    with `normal_global` at every arris: the plane's farthest crossing of the timber's four long arrises."""
    length_direction = timber.get_length_direction_global()
    along = safe_dot_product(normal_global, length_direction)
    crossings = []
    for x in (-timber.size[0] / scalar(2), timber.size[0] / scalar(2)):
        for y in (-timber.size[1] / scalar(2), timber.size[1] / scalar(2)):
            arris_bottom = timber.transform.local_to_global(create_v3(x, y, scalar(0)))
            crossings.append(safe_dot_product(normal_global, point_global - arris_bottom) / along)
    return Max(*crossings) if end == TimberEnd.TOP else Min(*crossings)


def _bevelled_end_cut(timber, point_global, normal_global) -> CutCSG:
    """Return what lies past the plane through `point_global` (`normal_global` pointing away from the
    timber's body), in `timber`'s local space: an end cut at a bevel."""
    return adopt_csg(None, timber.transform, HalfSpace(
        normal=normal_global, offset=safe_dot_product(normal_global, point_global), label=CutCSGLabel("bevelled_end_cut"),
        feature_overrides=[FeatureOverride(HALF_SPACE_PLANE, properties=FeatureProperties(group=FeatureGroup.END_CUT))]))


# Aliases for Japanese joint functions
cut_practice_木口蟻_joint = cut_practice_hammerhead_corner_joint
cut_practice_kiguchi_ari_joint = cut_practice_hammerhead_corner_joint
cut_practice_single_木口蟻_joint = cut_practice_single_hammerhead_corner_joint
cut_practice_single_kiguchi_ari_joint = cut_practice_single_hammerhead_corner_joint
cut_practice_鎌枘組み_joint = cut_practice_gooseneck_corner_joint
cut_practice_kama_hozo_kumi_joint = cut_practice_gooseneck_corner_joint
cut_practice_single_鎌枘組み_joint = cut_practice_single_gooseneck_corner_joint
cut_practice_single_kama_hozo_kumi_joint = cut_practice_single_gooseneck_corner_joint
