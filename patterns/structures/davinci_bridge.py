# 🤖🤖🤖🤖🤖🤖
# Last checked on kumiki 0.9.22
"""Purpose
-------
Build Leonardo da Vinci's self-supporting bridge (Codex Atlanticus, about 1500): short straight
beams woven over and under each other into an arch, held by their own weight.

Concepts demonstrated — overview
--------------------------------
Small structure; reciprocal (woven) frame; round stock; saddle notches; non-orthogonal cross laps;
structural Kiwari.

Concepts demonstrated — details
-------------------------------
Crossbars run across the bridge at points spaced evenly along a circular arc. Each group of long
beams spans two bays: it rests on the crossbar at each of its ends and passes under the crossbar
between them, which it carries. So every crossbar carries the ends of two beam groups and rests on
the middle of a third. Groups take three lateral tracks in turn, so no two groups that meet or
cross share a track. The three tracks repeat across the width, `beams_per_side` times on each side
of the middle: with the default of 3 the deck is about 4.1 m wide, and with 1 it is the narrow
bridge of a single pair per group.

Members are round logs by default, or square timbers. Where two logs bear on each other each is
notched by a saddle: the plane halfway between their centerlines splits the wood both would fill,
and each loses the part on the other's side, so each cradles the other's round surface. Square timbers are notched by cross laps, also split
halfway between the centerlines; the faces of a crossbar and a beam end are not parallel, so those notches are angled.

Recipe notes
------------
The rise of the arch, the number of bays and the beam size fix how far a beam sits above or below
each crossbar, and so the depth of the notches: the plan raises an error naming the bays that work
when the notches would be deeper than a third of the beam or would not touch. Every member has the
same section: a log of diameter `beam_size`, or a square of that side, so the notch depth is the
same for both shapes. Taken apart, members leave in the reverse of building from the west end. A
crossbar held between a beam below and a beam end above slides out endwise: in a real bridge the
beam end above is lifted by the depth of its notch, so those joints are persuaded.
"""

__title__ = {"en": "Leonardo da Vinci's self-supporting bridge", "ja": "レオナルド・ダ・ヴィンチの自立橋"}

from dataclasses import replace
from enum import Enum
from typing import Optional

from kumiki import *


class TimberShape(Enum):
    """The section every member of the bridge is cut from."""
    ROUND = "round"
    SQUARE = "square"


DAVINCI_BRIDGE = kiwari(
    span=kiwari.length(m(6), about="Between the centers of the two end crossbars"),
    rise=kiwari.ratio((3, 10), parts=("rise", "span"), about="Height of the arch over its span"),
    bays=kiwari.count(6, minimum=3, maximum=16, about="Spaces between crossbars"),
    beam_size=kiwari.length(mm(150), about="Diameter of every round member, or side of every square one"),
    timber_shape=kiwari.choice(TimberShape, TimberShape.ROUND,
                               about="Round logs notched by saddles, or square timbers notched by cross laps"),
    beams_per_side=kiwari.count(3, minimum=1, maximum=8,
                                about="Beams in each group on each side of the middle; the width follows"),
)

#: Lateral tracks, from the middle out: (track + 1/2) * this * beam size. Beam groups take them in turn.
TRACK_PITCH = scalar(3, 2)
#: How far each member runs past the centerline of the outermost member it crosses, in beam sizes.
OVERHANG = scalar(1)


def _offset_from_crossbar(radius: Numeric, bay_angle: Numeric) -> Numeric:
    """Return how far a beam's centerline sits above or below a crossbar's, along the arc's radius.

    A beam over the crossbars at both its ends and under the one between touches all three when
    this is radius * tan(bay_angle / 2)^2.
    """
    return radius * tan(bay_angle / 2) ** 2


# TODO replace with cut_cross_lap_joint once it shapes the notch to a round timber. It notches round
# timbers now, but cuts the other timber's square bounding prism, not its round surface.
def _cut_saddle_notch_custom_joint(first: RoundTimber, second: RoundTimber) -> Joint:
    """Notch two crossing logs into each other where they bear.

    The plane halfway between their centerlines, square to the line where they pass closest, splits
    the wood both would fill: each loses the part on the other's side, the other's round surface
    there, so each cradles the other.
    Raises AssertionError if the logs are parallel or do not touch.
    """
    d1, d2 = first.get_length_direction_global(), second.get_length_direction_global()
    p1, p2 = first.get_bottom_position_global(), second.get_bottom_position_global()
    b = safe_dot_product(d1, d2)
    assert abs(abs(b) - 1) > scalar(1, 1000000), "The logs must not be parallel"
    d, e = safe_dot_product(d1, p1 - p2), safe_dot_product(d2, p1 - p2)
    closest_on_first = p1 + d1 * ((b * e - d) / (1 - b * b))
    closest_on_second = p2 + d2 * ((e - b * d) / (1 - b * b))
    between = closest_on_second - closest_on_first
    distance = safe_norm(between)
    overlap = first.diameter / 2 + second.diameter / 2 - distance
    assert overlap > 0, "The logs do not touch"
    normal = between / distance
    middle = (closest_on_first + closest_on_second) / 2

    def waste(timber: RoundTimber, other: RoundTimber, toward_other: Numeric) -> Cutting:
        to_local = timber.orientation.matrix.T
        origin = timber.get_bottom_position_global()
        # The other log's cylinder on the other's side of the plane: take away this log's own side.
        own_side = -toward_other * normal
        return Cutting(timber=timber, label=CutCSGLabel("saddle_notch"), negative_csg=Difference(
            base=Cylinder(
                axis_direction=safe_transform_vector(to_local, other.get_length_direction_global()),
                radius=other.diameter / 2,
                position=safe_transform_vector(to_local, other.get_bottom_position_global() - origin)),
            subtract=[HalfSpace(normal=safe_transform_vector(to_local, own_side),
                                offset=safe_dot_product(own_side, middle - origin),
                                label=CutCSGLabel("saddle_depth_plane"))],
            label=CutCSGLabel("saddle_waste")))

    first_cut = replace(waste(first, second, 1),
                        assembly_freedom=AssemblyFreedom.translation(-normal, freed_after=overlap))
    second_cut = replace(waste(second, first, -1),
                         assembly_freedom=AssemblyFreedom.translation(normal, freed_after=overlap))
    return Joint(cuttings={"timberA": first_cut, "timberB": second_cut},
                 ticket=JointTicket(joint_type="saddle_notch"), jointAccessories={})


@frame
def davinci_bridge(k: Optional[Kiwari] = None) -> Frame:
    """Build the bridge spanning along X, centered on the origin, its end crossbars on the ground."""
    k = DAVINCI_BRIDGE.resolve(k)
    span = k.length("span")
    rise = span * k.ratio("rise")
    bays = k.count("bays")
    size = k.length("beam_size")
    shape = k.choice("timber_shape", TimberShape)
    per_side = k.count("beams_per_side")

    radius = (span * span / 4 + rise * rise) / (2 * rise)
    half_angle = atan2(span / 2, radius - rise)
    bay_angle = 2 * half_angle / bays
    offset = _offset_from_crossbar(radius, bay_angle)
    notch_depth = (size - offset) / 2
    if not (0 < notch_depth <= size / 3):
        fits = [n for n in range(3, 41)
                if 0 < size - _offset_from_crossbar(radius, 2 * half_angle / n) <= size * scalar(2, 3)]
        raise ValueError(
            f"{bays} bays put the beams {float(offset) * 1000:.0f} mm off the crossbars, for "
            f"{float(size) * 1000:.0f} mm members: the notches would be {float(notch_depth) * 1000:.0f} mm deep. "
            f"Use {fits[0]} to {fits[-1]} bays for this span, rise and beam size." if fits else
            "No number of bays fits this span, rise and beam size.")

    # The arc's center is below the middle of the span; the end crossbars sit with their centers
    # half a member above the ground.
    center = create_v3(0, 0, size / 2 + rise - radius)
    across = create_v3(0, 1, 0)

    def radial(angle: Numeric) -> V3:
        """Return the unit direction from the arc's center to the point `angle` east of its top."""
        return create_v3(sin(angle), 0, cos(angle))

    node_angles = [-half_angle + bay_angle * i for i in range(bays + 1)]
    track_offsets = [(t + scalar(1, 2)) * TRACK_PITCH * size for t in range(3 * per_side)]
    crossbar_length = 2 * (track_offsets[-1] + OVERHANG * size)

    def member(length: Numeric, bottom_position: V3, length_direction: V3, width_direction: V3,
               ticket: TimberTicket) -> Timber:
        timber = create_timber(length=length, size=create_v2(size, size), bottom_position=bottom_position,
                               length_direction=length_direction, width_direction=width_direction, ticket=ticket)
        return RoundTimber.from_perfect_timber_within(timber, diameter=size) if shape == TimberShape.ROUND else timber

    def notch(crossbar: Timber, beam: Timber) -> Joint:
        if shape == TimberShape.ROUND:
            return _cut_saddle_notch_custom_joint(crossbar, beam)
        return cut_cross_lap_joint(CrossJointTimberArrangement(crossbar, beam), relief=None)

    crossbars = []
    for i, angle in enumerate(node_angles):
        crossbars.append(member(
            length=crossbar_length,
            bottom_position=center + radial(angle) * radius - across * (crossbar_length / 2),
            length_direction=across, width_direction=radial(angle),
            ticket=TimberTicket(f"crossbar {i}", tags=("crossbar",))))

    joints = []
    beam_groups = []
    for j in range(bays - 1):
        start = center + radial(node_angles[j]) * (radius + offset)
        end = center + radial(node_angles[j + 2]) * (radius + offset)
        along = safe_normalize_vector(end - start)
        length = safe_norm(end - start) + 2 * OVERHANG * size
        group = []
        for side, sign in (("S", -1), ("N", 1)):
            for n in range(per_side):
                beam = member(
                    length=length,
                    bottom_position=start - along * (OVERHANG * size)
                    + across * (sign * track_offsets[3 * n + j % 3]),
                    length_direction=along, width_direction=across,
                    ticket=TimberTicket(f"beam {j} {side}{n + 1}", tags=("beam",)))
                group.append(beam)
                for crossbar in crossbars[j:j + 3]:
                    joints.append(notch(crossbar, beam))
        beam_groups.append(group)

    built = Frame.from_joints(joints, name="da Vinci bridge", kiwari=k)

    def held(crossbar: Timber, beams: list) -> list:
        return [joint for beam in beams for joint in built.joints_between(crossbar, beam)]

    # Building from the west: crossbar 0, beams 0, crossbar 1, beams 1, ... crossbar n - 1, then
    # crossbar n under the last beams' ends. Taking apart goes the other way.
    stages = []
    for i in range(bays, 0, -1):
        if i < bays - 1:
            stages.append(AssemblyStage(f"beams {i}", members=beam_groups[i], min_travel=size * 5))
        crossbar = crossbars[i]
        if i >= 2:
            above = beam_groups[i - 2]
            below = beam_groups[i - 1] if i - 1 < len(beam_groups) else []
            stages.append(AssemblyStage(f"crossbar {i}", members=AssemblyUnit(
                crossbar, moves=[AssemblyMotion.slide_along(across, crossbar_length)],
                override=AssemblyOverride.PERSUADE, joints=held(crossbar, above + below))))
        else:
            stages.append(AssemblyStage(f"crossbar {i}", members=crossbar, min_travel=size * 5))
    stages.append(AssemblyStage("beams 0", members=beam_groups[0], min_travel=size * 5))
    return built.with_assembly_beta(stages)
