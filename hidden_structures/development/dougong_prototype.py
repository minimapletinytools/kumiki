# Last checked on kumiki 0.9.20
"""Purpose
-------
Prototype Chinese dou gong (斗栱, bracket sets) out of joints kumiki already has, to see what
the proposed dou gong joints and `make_*` functions need to do. See
docs/internal/agent-generated/dougong_proposal.md.

Concepts demonstrated — overview
--------------------------------
Development example; small structure; axis-oriented and face-aligned construction; multiple frames.

Concepts demonstrated — details
-------------------------------
Sizes are source constants in fen (份), the Song module of the Yingzao Fashi (營造法式): an arm is
15 x 10 fen, a tier rises 21 fen and a step projects 30 fen. Every arm (栱) and tie beam (方) is a
timber and every block (斗) is a short timber standing on end. Joints are found from which pieces
overlap: a block is housed around what sits in its mouth (`cut_free_house_joint`), and an arm
along the wall crossing one across it is a cross lap with a narrowed mouth (`cut_cross_lap_joint`).
Arm ends are cut to the faceted juansha (卷殺) profile with
`cut_practice_path_extrusion_corner_end_decoration`. Blocks only rest on the arms below them.

Recipe notes
------------
X runs along the wall, +Y is out from the wall and Z is up, with the cap block's base at Z=0.
All arms are single-section (單材), so the projecting arms have a 6 fen gap between tiers.
"""

from dataclasses import dataclass
from fractions import Fraction
from typing import List, Optional, Tuple

from kumiki import *

FEN = mm(16)

ARM_HEIGHT = 15
ARM_THICKNESS = 10
TIER_RISE = 21
STEP = 30
CAP_BLOCK_SEAT = 12
SMALL_BLOCK_SEAT = 6
WALL_ARM_NOTCH_DEPTH = 10
WALL_ARM_NOTCH_WIDTH = 8


def _fen(value) -> Numeric:
    fraction = Fraction(value)
    return FEN * scalar(fraction.numerator, fraction.denominator)


@dataclass(frozen=True)
class _Piece:
    """A timber and the box it fills, in fen: (x0, x1, y0, y1, z0, z1)."""
    timber: Timber
    box: Tuple[Fraction, ...]
    kind: str  # "along" the wall, "across" it, or "block"


def _overlap(a: _Piece, b: _Piece) -> bool:
    return all(min(a.box[2 * i + 1], b.box[2 * i + 1]) > max(a.box[2 * i], b.box[2 * i]) for i in range(3))


def _seat(tier: int) -> int:
    """Return the height in fen of the underside of the arms of `tier`, counted from 1."""
    return CAP_BLOCK_SEAT + TIER_RISE * (tier - 1)


def _along(name: str, x0, x1, y, tier: int) -> _Piece:
    half = Fraction(ARM_THICKNESS, 2)
    z = _seat(tier)
    timber = create_timber(
        ticket=name, length=_fen(x1 - x0), size=create_v2(_fen(ARM_THICKNESS), _fen(ARM_HEIGHT)),
        bottom_position=create_v3(_fen(x0), _fen(y), _fen(z + Fraction(ARM_HEIGHT, 2))),
        length_direction=create_v3(1, 0, 0), width_direction=create_v3(0, 1, 0))
    return _Piece(timber, tuple(Fraction(v) for v in (x0, x1, y - half, y + half, z, z + ARM_HEIGHT)), "along")


def _across(name: str, x, y0, y1, tier: int) -> _Piece:
    half = Fraction(ARM_THICKNESS, 2)
    z = _seat(tier)
    timber = create_timber(
        ticket=name, length=_fen(y1 - y0), size=create_v2(_fen(ARM_THICKNESS), _fen(ARM_HEIGHT)),
        bottom_position=create_v3(_fen(x), _fen(y0), _fen(z + Fraction(ARM_HEIGHT, 2))),
        length_direction=create_v3(0, 1, 0), width_direction=create_v3(-1, 0, 0))
    return _Piece(timber, tuple(Fraction(v) for v in (x - half, x + half, y0, y1, z, z + ARM_HEIGHT)), "across")


def _block(name: str, x, y, z, size_x, size_y, height) -> _Piece:
    timber = create_timber(
        ticket=name, length=_fen(height), size=create_v2(_fen(size_x), _fen(size_y)),
        bottom_position=create_v3(_fen(x), _fen(y), _fen(z)),
        length_direction=create_v3(0, 0, 1), width_direction=create_v3(1, 0, 0))
    hx, hy = Fraction(size_x, 2), Fraction(size_y, 2)
    return _Piece(timber, tuple(Fraction(v) for v in (x - hx, x + hx, y - hy, y + hy, z, z + height)), "block")


def _juansha_path(facets: int, facet_length) -> List[PathSegment]:
    """Return the arm-end profile from the end face, 9 fen up, to the underside.

    The lower 9 fen of the end face and `facets` lengths of the underside are each divided in
    `facets`; the profile is what the chords joining them leave.
    """
    length = Fraction(facet_length)

    def chord(k: int) -> Tuple[Fraction, Fraction]:
        return (facets + 1 - k) * length, Fraction(9 * k, facets)

    points = [(Fraction(0), Fraction(9))]
    for k in range(facets, 1, -1):
        (a1, b1), (a2, b2) = chord(k), chord(k - 1)
        x = (1 - b1 / b2) / (1 / a2 - b1 / (b2 * a1))
        points.append((x, b1 * (1 - x / a1)))
    points.append((facets * length, Fraction(0)))
    corners = [create_v2(_fen(x), _fen(y)) for x, y in points]
    return [StraightSegment(p, q) for p, q in zip(corners, corners[1:])]


def _foot_bevel(piece: _Piece, foot_height: int, inset: int) -> Joint:
    """Return a cut bevelling the four sides of a block's foot in by `inset` at its base."""
    timber = piece.timber
    waste = []
    for axis, half in ((0, timber.size[0] / scalar(2)), (1, timber.size[1] / scalar(2))):
        for sign in (1, -1):
            normal = [0, 0, -inset]
            normal[axis] = sign * foot_height
            normal_local = safe_normalize_vector(create_v3(*normal))
            point_local = [0, 0, _fen(foot_height)]
            point_local[axis] = half * sign
            waste.append(HalfSpace(normal=normal_local,
                                   offset=safe_dot_product(create_v3(*point_local), normal_local)))
    return Joint(
        cuttings={timber.ticket.path: Cutting(timber=timber, negative_csg=SolidUnion(children=waste),
                                              label=CutCSGLabel("foot_bevel"))},
        ticket=JointTicket(joint_type="dou_foot_decoration"))


@dataclass(frozen=True)
class _Arm:
    piece: _Piece
    juansha: Optional[Tuple[int, Fraction]]  # facets and facet length, None for a square end


def _set_pieces(name: str, center_x, steps: int, tie_beam_half_length: Optional[int]
                ) -> Tuple[List[_Arm], List[_Piece], List[Tuple[int, int]]]:
    """Return the arms and blocks of one all-arm set, and the (line, tier) of each tie beam it wants.

    Line `j` is the row along the wall at `STEP * j` out from it. With a `tie_beam_half_length`
    the set gets its own tie beams; without, the caller makes them.
    """
    cx = Fraction(center_x)
    arms: List[_Arm] = []
    tie_beams: List[Tuple[int, int]] = []
    top_tier = steps + 2

    def along_arm(label: str, line: int, tier: int, length: int, facets: int, facet_length) -> None:
        piece = _along(f"{name}/{label}", cx - Fraction(length, 2), cx + Fraction(length, 2), STEP * line, tier)
        arms.append(_Arm(piece, (facets, Fraction(facet_length))))

    def line_arms(line: int, first_tier: int, outermost: bool) -> None:
        suffix = "" if line == 0 else f"_{'out' if line > 0 else 'in'}{abs(line)}"
        if outermost:
            along_arm("linggong" + suffix, line, first_tier, 72, 5, 4)
            beams_from = first_tier + 1
        else:
            along_arm(("nidaogong" if line == 0 else "guazigong") + suffix, line, first_tier, 62, 4,
                      Fraction(7, 2) if line == 0 else 4)
            beams_from = first_tier + 1
            if first_tier + 1 < top_tier:
                along_arm("mangong" + suffix, line, first_tier + 1, 92, 4, 3)
                beams_from = first_tier + 2
        tie_beams.extend((line, tier) for tier in range(beams_from, top_tier + 1))

    line_arms(0, 1, outermost=False)
    for k in range(1, steps + 1):
        for line in (k, -k):
            line_arms(line, k + 1, outermost=(k == steps))

    for tier in range(1, steps + 1):
        reach = STEP * tier + 6
        arms.append(_Arm(_across(f"{name}/huagong_{tier}", cx, -reach, reach, tier), (4, Fraction(4))))
    nose = STEP * steps + 25
    arms.append(_Arm(_across(f"{name}/shuatou", cx, -nose, nose, steps + 1), None))
    if steps > 0:
        reach = STEP * steps + 5
        arms.append(_Arm(_across(f"{name}/chenfangtou", cx, -reach, reach, top_tier), None))

    if tie_beam_half_length is not None:
        for line, tier in tie_beams:
            piece = _along(f"{name}/fang_{line}_{tier}", cx - tie_beam_half_length, cx + tie_beam_half_length,
                           STEP * line, tier)
            arms.append(_Arm(piece, None))

    def covers(piece: _Piece, x, y, tier: int) -> bool:
        return (piece.box[4] == _seat(tier) and piece.box[0] <= x <= piece.box[1]
                and piece.box[2] <= y <= piece.box[3])

    wanted = set(tie_beams)
    blocks = [_block(f"{name}/ludou", cx, 0, 0, 32, 32, 20)]
    for line in range(-steps, steps + 1):
        y = STEP * line
        for tier in range(1, top_tier):
            below = [arm.piece for arm in arms if covers(arm.piece, cx, y, tier)]
            above = [arm.piece for arm in arms if covers(arm.piece, cx, y, tier + 1)]
            carries_along = (line, tier + 1) in wanted or any(piece.kind == "along" for piece in above)
            if below and carries_along:
                carries_across = any(piece.kind == "across" for piece in above)
                blocks.append(_block(f"{name}/dou_{line}_{tier}", cx, y, _seat(tier) + ARM_HEIGHT,
                                     18 if carries_across else 16, 16, 10))
    for arm in list(arms):
        piece = arm.piece
        if piece.kind != "along" or arm.juansha is None:
            continue
        for end, x in (("a", piece.box[0] + 8), ("b", piece.box[1] - 8)):
            blocks.append(_block(f"{piece.timber.ticket.path}_sandou_{end}", x, (piece.box[2] + piece.box[3]) / 2,
                                 piece.box[5], 14, 16, 10))
    return arms, blocks, tie_beams


def _join(arms: List[_Arm], blocks: List[_Piece], others: List[Timber], name: str) -> Frame:
    joints: List[Joint] = []
    for arm in arms:
        if arm.juansha is None:
            continue
        for corner in (TimberShortEdge.BOTTOM_BACK, TimberShortEdge.TOP_BACK):
            joints.append(cut_practice_path_extrusion_corner_end_decoration(
                arm.piece.timber, corner, _juansha_path(*arm.juansha)))

    pieces = [arm.piece for arm in arms]
    for wall_arm in pieces:
        for cross_arm in pieces:
            if wall_arm.kind == "along" and cross_arm.kind == "across" and _overlap(wall_arm, cross_arm):
                joints.append(cut_cross_lap_joint(
                    CrossJointTimberArrangement(timber1=wall_arm.timber, timber2=cross_arm.timber,
                                                front_face_on_timber1=TimberLongFace.FRONT),
                    cut_ratio=scalar(WALL_ARM_NOTCH_DEPTH, ARM_HEIGHT),
                    timber_1_mouth_width=_fen(WALL_ARM_NOTCH_WIDTH)))

    for block in blocks:
        cap = block.box[5] - block.box[4] == 20
        joints.append(_foot_bevel(block, 8 if cap else 4, 4 if cap else 2))
        housed = [piece.timber for piece in pieces if _overlap(block, piece)]
        if housed:
            joints.append(cut_free_house_joint(block.timber, housed))
    return Frame.from_joints(joints, additional_unjointed_timbers=list(others), name=name)


def _single_set(name: str, steps: int) -> Frame:
    arms, blocks, _ = _set_pieces(name, 0, steps, tie_beam_half_length=75)
    column = RoundTimber(
        length=_fen(60), size=create_v2(_fen(42), _fen(42)), diameter=_fen(42),
        transform=Transform(position=create_v3(0, 0, _fen(-60)), orientation=Orientation.identity()),
        ticket=TimberTicket(f"{name}/column"))
    return _join(arms, blocks, [column], name)


@frame
def dougong_zero_step(k: Optional[Kiwari] = None) -> Frame:
    """把頭絞項造: an arm along the wall crossed by a nose piece, under one tie beam."""
    return _single_set("ba_tou_jiao_xiang", 0)


@frame
def dougong_one_step(k: Optional[Kiwari] = None) -> Frame:
    """四鋪作: one step out and one in, each carrying an arm and a tie beam."""
    return _single_set("si_puzuo", 1)


@frame
def dougong_two_step(k: Optional[Kiwari] = None) -> Frame:
    """五鋪作, 重栱計心: two steps, with two tiers of arms on the wall and on the first step."""
    return _single_set("wu_puzuo", 2)


@frame
def dougong_bay(k: Optional[Kiwari] = None) -> Frame:
    """One bay of a wall: a one-step set on each column and one between them, on shared tie beams."""
    spacing = 120
    arms: List[_Arm] = []
    blocks: List[_Piece] = []
    tie_beams: List[Tuple[int, int]] = []
    for index, label in enumerate(("column_set_a", "intercolumnar_set", "column_set_b")):
        set_arms, set_blocks, tie_beams = _set_pieces(label, spacing * index, 1, tie_beam_half_length=None)
        arms.extend(set_arms)
        blocks.extend(set_blocks)
    for line, tier in tie_beams:
        arms.append(_Arm(_along(f"fang_{line}_{tier}", -60, 2 * spacing + 60, STEP * line, tier), None))

    others: List[Timber] = []
    for index in (0, 2):
        others.append(RoundTimber(
            length=_fen(150), size=create_v2(_fen(42), _fen(42)), diameter=_fen(42),
            transform=Transform(position=create_v3(_fen(spacing * index), 0, _fen(-150)),
                                orientation=Orientation.identity()),
            ticket=TimberTicket(f"column_{index}")))
    # The lan'e (闌額) tie between the column heads carries the intercolumnar set.
    others.append(create_timber(
        ticket="lan_e", length=_fen(2 * spacing - 42), size=create_v2(_fen(20), _fen(30)),
        bottom_position=create_v3(_fen(21), 0, _fen(-15)),
        length_direction=create_v3(1, 0, 0), width_direction=create_v3(0, 1, 0)))
    return _join(arms, blocks, others, "dougong_bay")


@frame
def dougong_corner_crossing(k: Optional[Kiwari] = None) -> Frame:
    """The first tier of a corner set (轉角鋪作): two arms that turn the corner and the diagonal arm over them.

    The walls run toward -X and -Y from the corner column, so the diagonal arm points out along (1, 1).
    At the crossing the arm along X keeps its bottom 5 fen, the arm along Y the 5 above, and the
    diagonal arm what is above 10: the notch depths of the Yingzao Fashi, read with its drawings of
    the corner pieces (juan 30).
    """
    # Each is a nidaogong along its own wall and a huagong out past the other.
    arm_x = _Arm(_along("corner/lie_gong_x", -31, 36, 0, 1), None)
    arm_y = _Arm(_across("corner/lie_gong_y", 0, -31, 36, 1), None)
    reach = _fen(STEP) * sqrt(2) + _fen(6)
    out = safe_normalize_vector(create_v3(1, 1, 0))
    diagonal = create_timber(
        ticket="corner/jiao_huagong", length=reach * 2, size=create_v2(_fen(ARM_THICKNESS), _fen(ARM_HEIGHT)),
        bottom_position=-out * reach + create_v3(0, 0, _fen(_seat(1) + Fraction(ARM_HEIGHT, 2))),
        length_direction=out, width_direction=safe_normalize_vector(create_v3(1, -1, 0)))
    block = _block("corner/jiao_ludou", 0, 0, 0, 36, 36, 20)

    joints: List[Joint] = []
    for timber, bottom_end, top_end in (
            (arm_x.piece.timber, (4, Fraction(7, 2)), (4, Fraction(4))),
            (arm_y.piece.timber, (4, Fraction(7, 2)), (4, Fraction(4))),
            (diagonal, (4, Fraction(4)), (4, Fraction(4)))):
        joints.append(cut_practice_path_extrusion_corner_end_decoration(
            timber, TimberShortEdge.BOTTOM_BACK, _juansha_path(*bottom_end)))
        joints.append(cut_practice_path_extrusion_corner_end_decoration(
            timber, TimberShortEdge.TOP_BACK, _juansha_path(*top_end)))

    def lap(lower: Timber, upper: Timber, kept_below: int, mouth: Optional[int]) -> Joint:
        """Return a lap where `lower` keeps `kept_below` fen under `upper`."""
        return cut_cross_lap_joint(
            CrossJointTimberArrangement(timber1=lower, timber2=upper, front_face_on_timber1=TimberLongFace.FRONT),
            cut_ratio=scalar(ARM_HEIGHT - kept_below, ARM_HEIGHT),
            timber_1_mouth_width=None if mouth is None else _fen(mouth))

    joints.append(lap(arm_x.piece.timber, arm_y.piece.timber, 5, WALL_ARM_NOTCH_WIDTH))
    joints.append(lap(arm_x.piece.timber, diagonal, 10, None))
    joints.append(lap(arm_y.piece.timber, diagonal, 10, None))
    joints.append(_foot_bevel(block, 8, 4))
    joints.append(cut_free_house_joint(block.timber, [arm_x.piece.timber, arm_y.piece.timber, diagonal]))
    return Frame.from_joints(joints, name="dougong_corner_crossing")
