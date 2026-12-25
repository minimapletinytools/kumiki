# Last checked on kumiki 0.9.22
"""Purpose
-------
Build Leonardo da Vinci's self-supporting bridge (Codex Atlanticus, about 1500): short straight
beams woven over and under each other into an arch, held by their own weight.

Concepts demonstrated — overview
--------------------------------
Small structure; reciprocal (woven) frame; non-orthogonal cross laps; structural Kiwari.

Concepts demonstrated — details
-------------------------------
Crossbars run across the bridge at points spaced evenly along a circular arc. Each pair of long
beams spans two bays: it rests on the crossbar at each of its ends and passes under the crossbar
between them, which it carries. So every crossbar carries the ends of two beam pairs and rests on
the middle of a third. Beam pairs take three lateral tracks in turn, so no two pairs that meet or
cross share a track. Where two members bear on each other both are notched by a cross lap, split
at the plane halfway between their centerlines; the faces of a crossbar and a beam end are not
parallel, so the notches are angled.

Recipe notes
------------
The rise of the arch, the number of bays and the beam size fix how far a beam sits above or below
each crossbar, and so the depth of the notches: the plan raises an error naming the bays that work
when the notches would be deeper than a third of the beam or would not touch. Every member has the
same square section. Taken apart, members leave in the reverse of building from the west end. A
crossbar held between a beam below and a beam end above slides out endwise: in a real bridge the
beam end above is lifted by the depth of its notch, so those joints are persuaded.
"""

__title__ = {"en": "Leonardo da Vinci's self-supporting bridge", "ja": "レオナルド・ダ・ヴィンチの自立橋"}

from typing import Optional

from kumiki import *


DAVINCI_BRIDGE = kiwari(
    span=kiwari.length(m(6), about="Between the centers of the two end crossbars"),
    rise=kiwari.ratio((3, 10), parts=("rise", "span"), about="Height of the arch over its span"),
    bays=kiwari.count(6, minimum=3, maximum=16, about="Spaces between crossbars"),
    beam_size=kiwari.length(mm(150), about="Side of every member's square section"),
)

#: Lateral tracks the beam pairs take in turn, from the middle out: (track + 1/2) * this * beam size.
TRACK_PITCH = scalar(3, 2)
#: How far each member runs past the centerline of the outermost member it crosses, in beam sizes.
OVERHANG = scalar(1)


def _offset_from_crossbar(radius: Numeric, bay_angle: Numeric) -> Numeric:
    """Return how far a beam's centerline sits above or below a crossbar's, along the arc's radius.

    A beam over the crossbars at both its ends and under the one between touches all three when
    this is radius * tan(bay_angle / 2)^2.
    """
    return radius * tan(bay_angle / 2) ** 2


@frame
def davinci_bridge(k: Optional[Kiwari] = None) -> Frame:
    """Build the bridge spanning along X, centered on the origin, its end crossbars on the ground."""
    k = DAVINCI_BRIDGE.resolve(k)
    span = k.length("span")
    rise = span * k.ratio("rise")
    bays = k.count("bays")
    size = k.length("beam_size")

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
    track_offsets = [(t + scalar(1, 2)) * TRACK_PITCH * size for t in range(3)]
    crossbar_length = 2 * (track_offsets[-1] + OVERHANG * size)

    crossbars = []
    for i, angle in enumerate(node_angles):
        crossbars.append(create_timber(
            length=crossbar_length, size=create_v2(size, size),
            bottom_position=center + radial(angle) * radius - across * (crossbar_length / 2),
            length_direction=across, width_direction=radial(angle),
            ticket=TimberTicket(f"crossbar {i}", tags=("crossbar",))))

    joints = []
    beam_pairs = []
    for j in range(bays - 1):
        start = center + radial(node_angles[j]) * (radius + offset)
        end = center + radial(node_angles[j + 2]) * (radius + offset)
        along = safe_normalize_vector(end - start)
        length = safe_norm(end - start) + 2 * OVERHANG * size
        pair = []
        for side, sign in (("S", -1), ("N", 1)):
            beam = create_timber(
                length=length, size=create_v2(size, size),
                bottom_position=start - along * (OVERHANG * size) + across * (sign * track_offsets[j % 3]),
                length_direction=along, width_direction=across,
                ticket=TimberTicket(f"beam {j} {side}", tags=("beam",)))
            pair.append(beam)
            for crossbar in crossbars[j:j + 3]:
                joints.append(cut_cross_lap_joint(CrossJointTimberArrangement(crossbar, beam), relief=None))
        beam_pairs.append(pair)

    built = Frame.from_joints(joints, name="da Vinci bridge", kiwari=k)

    def held(crossbar: Timber, beams: list) -> list:
        return [joint for beam in beams for joint in built.joints_between(crossbar, beam)]

    # Building from the west: crossbar 0, beams 0, crossbar 1, beams 1, ... crossbar n - 1, then
    # crossbar n under the last beams' ends. Taking apart goes the other way.
    stages = []
    for i in range(bays, 0, -1):
        if i < bays - 1:
            stages.append(AssemblyStage(f"beams {i}", members=beam_pairs[i], min_travel=size * 5))
        crossbar = crossbars[i]
        if i >= 2:
            above = beam_pairs[i - 2]
            below = beam_pairs[i - 1] if i - 1 < len(beam_pairs) else []
            stages.append(AssemblyStage(f"crossbar {i}", members=AssemblyUnit(
                crossbar, moves=[AssemblyMotion.slide_along(across, crossbar_length)],
                override=AssemblyOverride.PERSUADE, joints=held(crossbar, above + below))))
        else:
            stages.append(AssemblyStage(f"crossbar {i}", members=crossbar, min_travel=size * 5))
    stages.append(AssemblyStage("beams 0", members=beam_pairs[0], min_travel=size * 5))
    return built.with_assembly_beta(stages)
