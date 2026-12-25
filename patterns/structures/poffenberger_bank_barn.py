# 🤖🤖🤖🤖🤖🤖
# Last checked on kumiki 0.9.22
"""Purpose
-------
Build the timber frame of the bank barn on the Joseph Poffenberger Farm, Sharpsburg, Maryland, from
the Historic American Buildings Survey's measured drawings (HABS MD-966-A, Library of Congress
item md1104).

Concepts demonstrated — overview
--------------------------------
Large timber-frame building; five bents; canted queen posts with struts, and purlin plates; scarfed
sills, plates and purlins; common rafters; an assembly plan in stages.

Concepts demonstrated — details
-------------------------------
The upper level of a Pennsylvania bank barn, as drawn on HABS sheets 1, 3, 7 and 8: five bents
across the barn, posts on sills, a long-wall girt in each bay, plates on the wall posts, and in each
bent a cross beam from wall to wall on the interior posts, a tie beam at the plates, two upper posts
between them, a canted queen post on the tie beam over each upper post, and a strut from the tie
beam near the wall to each queen post. The queen posts carry canted purlin plates, with braces from
the queen posts to the purlins; braces run from the corner and long-wall posts down to the sills;
common rafters lie over plates and purlins, pinned at the ridge. The gable and mow bents have five
posts; the middle bent over the threshing floor has two interior posts, set wide. Every joint is a
pegged mortise and tenon except: posts into sills and sills into sills, unpegged; sills scarfed with
a lapped gooseneck; plates and purlins scarfed with a keyed rebated oblique scarf (kanawa tsugi);
tie beams lapped over the plates; rafters housed into plates, tie beams and purlins and joined at
the ridge with a tongue and fork. No metal.

Recipe notes
------------
Sizes from sheet 8 (timber framing axonometric): sill 7 1/2" x 7 3/4", corner post 7 1/2" x
9 1/4", post 7 1/2" square, plate 7 3/4" x 10", tie beam 7 1/2" x 8 1/2", cross beam, queen post
and purlin 7 1/2" square, strut 4" square, wall brace 4" x 5 3/4", purlin brace 3 1/2" x 4", rafter
1 3/4" x 4 7/8".
Bent spacing 19'-6 1/8", 19'-11 7/8", 16'-9", 23'-4 5/8" and the post spacing across the gables
from sheet 3; top of plate 15'-1 1/8" above the upper floor and the rafter peak 13'-7 5/8" above
the plate from sheet 1. Read off the drawings by eye, not dimensioned: the cross beam (11'-8" to its
top) and girt (7'-9") heights, the tie beams level with the plates, the threshing-floor posts 14' in
from the walls, the purlins over the quarter lines, the struts' ends, the brace layouts and the
rafter spacing. The roof is one straight pitch and the queen posts and purlins are square to it; the
drawings show the roof steeper below the purlins than above. Left out: floor joists, siding, nailing
rails, doors, the granary and the masonry below. The upper floor is at the top of the sills.
"""

__title__ = {"en": "Poffenberger bank barn (HABS)", "ja": "ポッフェンバーガー農場のバンクバーン（HABS）"}

from typing import Optional

from kumiki import *

# Bent centerlines, west to east: the corner posts' half width, then the bays on HABS sheet 3.
BAYS = (inches(49, 8) + feet(19), inches(95, 8) + feet(19), inches(9) + feet(16), inches(37, 8) + feet(23))
END_OFFSET = inches(37, 8)
# Gable post spacing, south to north, on HABS sheet 3.
GABLE_SPACES = (feet(10) + inches(25, 8), feet(10) + inches(4), feet(10) + inches(7, 2), feet(10) + inches(31, 8))

SILL_SIZE = create_v2(inches(15, 2), inches(31, 4))          # (across, tall)
POST_SIZE = create_v2(inches(15, 2), inches(15, 2))
CORNER_POST_SIZE = create_v2(inches(37, 4), inches(15, 2))   # (along the long walls, across)
PLATE_SIZE = create_v2(inches(31, 4), inches(10))            # (across, tall)
TIE_BEAM_SIZE = create_v2(inches(15, 2), inches(17, 2))      # (thick, tall)
BEAM_SIZE = create_v2(inches(15, 2), inches(15, 2))          # cross beams, girts, queen posts, purlins
STRUT_SIZE = create_v2(inches(4), inches(4))
WALL_BRACE_SIZE = create_v2(inches(4), inches(23, 4))        # (thick, in the wall)
PURLIN_BRACE_SIZE = create_v2(inches(7, 2), inches(4))
RAFTER_SIZE = create_v2(inches(7, 4), inches(39, 8))          # (thick, deep)

PLATE_TOP_ABOVE_FLOOR = feet(15) + inches(9, 8)
RAFTER_PEAK_ABOVE_PLATE = feet(13) + inches(61, 8)
CROSS_BEAM_TOP = feet(11) + inches(8)
GIRT_TOP = feet(7) + inches(9)
THRESHING_POST_INSET = feet(14)
WALL_BRACE_LEG = feet(6)
# Purlin braces: down the queen post and along the purlin, from where the two meet.
PURLIN_BRACE_LEG = feet(4) + inches(3)
PURLIN_BRACE_RUN = feet(5)
# Struts: from the tie beam, STRUT_FOOT_INSET in from the wall's outer face, to the queen post.
STRUT_BELOW_PURLIN = inches(15)
STRUT_FOOT_INSET = feet(2) + inches(6)
# How deep the rafters sit into the plates' outer edges and the purlins' tops.
RAFTER_SEAT = inches(1)
EAVE = feet(1)
RAFTER_SPACING_MAX = inches(27)

PEG = inches(1)
BRACE_PEG = inches(3, 4)


def _along(a: V3, b: V3) -> V3:
    return safe_normalize_vector(b - a)


def _member(name: str, start: V3, end: V3, size: V2, width_direction: V3, tag: str) -> Timber:
    """Return a timber whose centerline runs from `start` to `end`; `size[0]` lies along `width_direction`."""
    return create_timber(length=safe_norm(end - start), size=size, bottom_position=start,
                         length_direction=_along(start, end), width_direction=width_direction,
                         ticket=TimberTicket(name, tags=(tag,)))


def _mortise_and_tenon(butt: Timber, receiving: Timber, end: TimberEnd, width: Numeric, thickness: Numeric,
                       length: Numeric, depth: Numeric, peg: Optional[Numeric] = None,
                       offset: Optional[V2] = None, angled: bool = False) -> Joint:
    """Return a mortise and tenon, the tenon `width` in the plane of the two timbers and `thickness` across it.

    `offset` moves the tenon off the butt timber's centerline, in its local X and Y. `peg` is the
    diameter of a peg through the joint, square to that plane. `angled` bores the mortise square to
    the receiving face, for a timber that meets it at a slant.
    """
    across = safe_normalize_vector(cross_product(butt.get_length_direction_global(), receiving.get_length_direction_global()))
    front = butt.get_closest_oriented_long_face_from_global_direction(across)
    pegs = None if peg is None else SimplePegParameters(
        shape=PegShape.ROUND, peg_positions=[(peg * scalar(7, 4), scalar(0))], size=peg, depth=None, stickout_length=scalar(0))
    return cut_mortise_and_tenon_joint_on_plane_aligned_timbers(
        ButtJointTimberArrangement(butt, receiving, end, front_face_on_butt_timber=front),
        tenon_length=length, tenon_width_relative_to_joint=width, tenon_height_relative_to_joint=thickness,
        mortise_depth=depth, tenon_position=offset, peg_parameters=pegs, bore_mortise_perpendicular_to_face=angled)


def _roof_pitch(half_span: Numeric) -> Numeric:
    """Return the roof's pitch in radians, so the rafters' tops meet RAFTER_PEAK_ABOVE_PLATE over the ridge.

    The rafters' undersides pass RAFTER_SEAT below the top of the plates at the walls' outer faces,
    `half_span` from the ridge.
    """
    rise = RAFTER_PEAK_ABOVE_PLATE + RAFTER_SEAT
    pitch = atan2(rise, half_span)
    for _ in range(30):
        pitch = atan2(rise - RAFTER_SIZE[1] / cos(pitch), half_span)
    return pitch


@frame
def poffenberger_bank_barn(k: Optional[Kiwari] = None) -> Frame:
    """Build the barn's upper-level frame, the long walls along X, its southwest corner at the origin."""
    up = create_v3(0, 0, 1)
    east = create_v3(1, 0, 0)
    north = create_v3(0, 1, 0)

    bent_x = [END_OFFSET]
    for bay in BAYS:
        bent_x.append(bent_x[-1] + bay)
    length = bent_x[-1] + END_OFFSET
    line_y = [POST_SIZE[1] / 2]
    for space in GABLE_SPACES:
        line_y.append(line_y[-1] + space)
    width = line_y[-1] + POST_SIZE[1] / 2
    walls = {"S": line_y[0], "N": line_y[-1]}
    outward = {"S": -1, "N": 1}

    floor = SILL_SIZE[1]
    plate_top = floor + PLATE_TOP_ABOVE_FLOOR
    plate_bottom = plate_top - PLATE_SIZE[1]
    tie_top = plate_top
    tie_bottom = tie_top - TIE_BEAM_SIZE[1]

    joints: list = []

    def point(x: Numeric, y: Numeric, z: Numeric) -> V3:
        return create_v3(x, y, z)

    # Sills: the long sills scarfed in bay 2, the end and bent sills tenoned into their sides.
    sill_z = SILL_SIZE[1] / 2
    long_sills = {}
    for side, y in walls.items():
        whole = _member(f"sill {side}", point(0, y, sill_z), point(length, y, sill_z), SILL_SIZE, north, "sill")
        west, east_piece = split_timber(whole, (bent_x[1] + bent_x[2]) / 2,
                                        TimberTicket(f"sill {side} west", tags=("sill",)),
                                        TimberTicket(f"sill {side} east", tags=("sill",)))
        joints.append(cut_basic_lapped_gooseneck_joint_on_aligned_timbers(
            east_piece, west, TimberEnd.TOP, east_piece.get_closest_oriented_long_face_from_global_direction(up)))
        long_sills[side] = (west, east_piece)

    def long_sill_at(side: str, x: Numeric) -> Timber:
        west, east_piece = long_sills[side]
        return west if x < (bent_x[1] + bent_x[2]) / 2 else east_piece

    cross_sills = []
    for b, x in enumerate(bent_x):
        name = {0: "end sill W", 4: "end sill E"}.get(b, f"bent sill {b + 1}")
        sill = _member(name, point(x, walls["S"], sill_z), point(x, walls["N"], sill_z),
                       create_v2(SILL_SIZE[0], SILL_SIZE[1]), east, "sill")
        cross_sills.append(sill)
        for side, end in (("S", TimberEnd.BOTTOM), ("N", TimberEnd.TOP)):
            joints.append(_mortise_and_tenon(sill, long_sill_at(side, x), end, inches(5, 2), inches(5),
                                             inches(3), inches(7, 2)))

    # Wall posts: corner posts and one per bent on each long wall; their tenons kept to the outer
    # half of the sill, clear of the cross sills' tenons.
    wall_posts = {side: [] for side in walls}
    for side, y in walls.items():
        for b, x in enumerate(bent_x):
            corner = b in (0, 4)
            post = create_axis_aligned_timber(
                bottom_position=point(x, y, floor), length=plate_bottom - floor,
                size=CORNER_POST_SIZE if corner else POST_SIZE,
                length_direction=TimberFace.TOP, width_direction=TimberFace.RIGHT,
                ticket=TimberTicket(f"post {side} {b + 1}", tags=("corner post" if corner else "post",)))
            wall_posts[side].append(post)
            joints.append(_mortise_and_tenon(post, long_sill_at(side, x), TimberEnd.BOTTOM, inches(6), inches(5, 2),
                                             inches(3), inches(7, 2), offset=create_v2(0, outward[side] * inches(5, 4))))

    # Plates, scarfed in bay 3, on the wall posts.
    plates = {}
    plate_faces = {}
    for side, y in walls.items():
        center_y = y - outward[side] * (POST_SIZE[1] - PLATE_SIZE[0]) / 2
        plate_faces[side] = center_y + outward[side] * PLATE_SIZE[0] / 2
        z = plate_bottom + PLATE_SIZE[1] / 2
        whole = _member(f"plate {side}", point(0, center_y, z), point(length, center_y, z), PLATE_SIZE, north, "plate")
        pieces = split_timber(whole, (bent_x[2] + bent_x[3]) / 2,
                              TimberTicket(f"plate {side} west", tags=("plate",)),
                              TimberTicket(f"plate {side} east", tags=("plate",)))
        joints.append(cut_basic_rebated_oblique_and_dadoed_scarf_joint_on_parallel_and_face_aligned_timbers(
            SpliceJointTimberArrangement(pieces[0], pieces[1], TimberEnd.TOP, TimberEnd.BOTTOM,
                                         front_face_on_timber1=pieces[0].get_closest_oriented_long_face_from_global_direction(north))))
        plates[side] = pieces
        for post in wall_posts[side]:
            x = post.get_bottom_position_global()[0]
            plate = pieces[0] if x < (bent_x[2] + bent_x[3]) / 2 else pieces[1]
            joints.append(_mortise_and_tenon(post, plate, TimberEnd.TOP, inches(6), inches(5, 2),
                                             inches(4), inches(9, 2), peg=PEG))

    # Long-wall girts, one in each bay.
    girts = {side: [] for side in walls}
    girt_z = floor + GIRT_TOP - BEAM_SIZE[1] / 2
    for side, y in walls.items():
        for b in range(4):
            girt = _member(f"girt {side} {b + 1}-{b + 2}", point(bent_x[b], y, girt_z), point(bent_x[b + 1], y, girt_z),
                           BEAM_SIZE, north, "girt")
            girts[side].append(girt)
            for post, end in ((wall_posts[side][b], TimberEnd.BOTTOM), (wall_posts[side][b + 1], TimberEnd.TOP)):
                joints.append(_mortise_and_tenon(girt, post, end, inches(6), inches(2), inches(13, 4), inches(7, 2), peg=PEG))

    # Down braces from the wall posts to the long sills, into each bay beside the post.
    wall_braces = {side: [] for side in walls}
    for side, y in walls.items():
        for b, x in enumerate(bent_x):
            for toward, sign in (("W", -1), ("E", 1)):
                if (b == 0 and sign < 0) or (b == 4 and sign > 0):
                    continue
                top = point(x, y, floor + WALL_BRACE_LEG)
                foot = point(x + sign * (WALL_BRACE_LEG + sill_z), y, sill_z)
                brace = _member(f"brace {side} {b + 1} {toward}", top, foot, WALL_BRACE_SIZE, north, "wall brace")
                wall_braces[side].append(brace)
                joints.append(_mortise_and_tenon(brace, wall_posts[side][b], TimberEnd.BOTTOM, inches(9, 2), inches(3, 2),
                                                 inches(3), inches(3), peg=BRACE_PEG, angled=True))
                joints.append(_mortise_and_tenon(brace, long_sill_at(side, foot[0]), TimberEnd.TOP, inches(9, 2),
                                                 inches(3, 2), inches(3), inches(3), peg=BRACE_PEG, angled=True))

    # The bents: a cross beam from wall to wall on the interior posts, and above it a tie beam lapped
    # over the plates.
    tie_beams = []
    cross_beams = []
    bent_frames = []
    gable_braces = []
    cross_top = floor + CROSS_BEAM_TOP
    cross_z = cross_top - BEAM_SIZE[1] / 2
    for b, x in enumerate(bent_x):
        if b == 2:
            interior_y = [THRESHING_POST_INSET, width - THRESHING_POST_INSET]
        else:
            interior_y = line_y[1:-1]
        tie = _member(f"tie beam {b + 1}", point(x, plate_faces["S"], tie_top - TIE_BEAM_SIZE[1] / 2),
                      point(x, plate_faces["N"], tie_top - TIE_BEAM_SIZE[1] / 2), TIE_BEAM_SIZE, east, "tie beam")
        tie_beams.append(tie)
        for side in walls:
            plate = plates[side][0] if x < (bent_x[2] + bent_x[3]) / 2 else plates[side][1]
            joints.append(cut_plain_cross_lap_joint(CrossJointTimberArrangement(
                plate, tie, front_face_on_timber1=plate.get_closest_oriented_long_face_from_global_direction(up))))

        cross = _member(f"cross beam {b + 1}", point(x, walls["S"], cross_z), point(x, walls["N"], cross_z),
                        BEAM_SIZE, east, "cross beam")
        cross_beams.append(cross)
        for side, end in (("S", TimberEnd.BOTTOM), ("N", TimberEnd.TOP)):
            joints.append(_mortise_and_tenon(cross, wall_posts[side][b], end, inches(6), inches(2), inches(13, 4), inches(7, 2), peg=PEG))

        interior = []
        for i, y in enumerate(interior_y):
            post = create_axis_aligned_timber(
                bottom_position=point(x, y, floor), length=cross_top - BEAM_SIZE[1] - floor, size=POST_SIZE,
                length_direction=TimberFace.TOP, width_direction=TimberFace.RIGHT,
                ticket=TimberTicket(f"post {b + 1}.{i + 1}", tags=("post",)))
            interior.append(post)
            joints.append(_mortise_and_tenon(post, cross_sills[b], TimberEnd.BOTTOM, inches(6), inches(5, 2), inches(3), inches(7, 2)))
            joints.append(_mortise_and_tenon(post, cross, TimberEnd.TOP, inches(6), inches(2), inches(3), inches(13, 4), peg=PEG))
        bent_frames.append([*interior, cross])

        # The gables: down braces from the corner posts to the end sills.
        if b in (0, 4):
            for side, y in walls.items():
                top = point(x, y, floor + WALL_BRACE_LEG)
                foot = point(x, y - outward[side] * (WALL_BRACE_LEG + sill_z), sill_z)
                brace = _member(f"gable brace {'W' if b == 0 else 'E'} {side}", top, foot, WALL_BRACE_SIZE, east, "wall brace")
                gable_braces.append(brace)
                joints.append(_mortise_and_tenon(brace, wall_posts[side][b], TimberEnd.BOTTOM, inches(9, 2), inches(3, 2),
                                                 inches(3), inches(3), peg=BRACE_PEG, angled=True))
                joints.append(_mortise_and_tenon(brace, cross_sills[b], TimberEnd.TOP, inches(9, 2), inches(3, 2),
                                                 inches(3), inches(3), peg=BRACE_PEG, angled=True))

    # The roof. Each side's rafter underside: a plane at `pitch`, RAFTER_SEAT below the plate's top
    # at the wall's outer face. `normal` points out of the roof, `downslope` down it toward the eave.
    pitch = _roof_pitch(width / 2)
    roof = {}
    for side in walls:
        s = outward[side]
        edge_y = scalar(0) if side == "S" else width
        normal = create_v3(0, s * sin(pitch), cos(pitch))
        downslope = create_v3(0, s * cos(pitch), -sin(pitch))
        eave_edge = point(0, edge_y, plate_top - RAFTER_SEAT)
        roof[side] = (normal, downslope, eave_edge)

    def on_roof(side: str, inward: Numeric) -> V3:
        """Return the point on `side`'s rafter underside `inward` from the wall's outer face, at x = 0."""
        normal, downslope, eave_edge = roof[side]
        return eave_edge - downslope * (inward / cos(pitch))

    # Purlin plates, canted square to the roof over the quarter lines, scarfed in bay 2.
    purlins = {}
    purlin_centers = {}
    for side in walls:
        normal, downslope, _ = roof[side]
        center = on_roof(side, line_y[1] if side == "S" else width - line_y[-2]) + normal * (RAFTER_SEAT - BEAM_SIZE[0] / 2)
        purlin_centers[side] = center
        whole = _member(f"purlin {side}", center, center + east * length, BEAM_SIZE, normal, "purlin")
        pieces = split_timber(whole, (bent_x[1] + bent_x[2]) / 2,
                              TimberTicket(f"purlin {side} west", tags=("purlin",)),
                              TimberTicket(f"purlin {side} east", tags=("purlin",)))
        joints.append(cut_basic_rebated_oblique_and_dadoed_scarf_joint_on_parallel_and_face_aligned_timbers(
            SpliceJointTimberArrangement(pieces[0], pieces[1], TimberEnd.TOP, TimberEnd.BOTTOM,
                                         front_face_on_timber1=pieces[0].get_closest_oriented_long_face_from_global_direction(-downslope))))
        purlins[side] = pieces

    def purlin_at(side: str, x: Numeric) -> Timber:
        return purlins[side][0] if x < (bent_x[1] + bent_x[2]) / 2 else purlins[side][1]

    # Queen posts, square to the roof, from each tie beam to the purlins, each over an upper post that
    # stands on the cross beam, with a strut from the tie beam and braces to the purlin.
    queen_frames = []
    upper_posts = []
    struts = []
    purlin_braces = []
    for b, x in enumerate(bent_x):
        tie = tie_beams[b]
        for side in walls:
            normal, downslope, _ = roof[side]
            top = purlin_centers[side] + east * x
            foot = top - normal * ((top[2] - tie_top) / normal[2])
            queen = _member(f"queen post {side} {b + 1}", foot, top, BEAM_SIZE, east, "queen post")
            joints.append(_mortise_and_tenon(queen, tie, TimberEnd.BOTTOM, inches(6), inches(2),
                                             inches(7, 2), inches(7, 2), peg=PEG, angled=True))
            joints.append(_mortise_and_tenon(queen, purlin_at(side, x), TimberEnd.TOP, inches(6), inches(2),
                                             inches(4), inches(9, 2), peg=PEG))

            upper = create_axis_aligned_timber(
                bottom_position=point(x, foot[1], cross_top), length=tie_bottom - cross_top, size=POST_SIZE,
                length_direction=TimberFace.TOP, width_direction=TimberFace.RIGHT,
                ticket=TimberTicket(f"upper post {side} {b + 1}", tags=("post",)))
            upper_posts.append(upper)
            bent_frames[b].append(upper)
            joints.append(_mortise_and_tenon(upper, cross_beams[b], TimberEnd.BOTTOM, inches(6), inches(2), inches(3), inches(13, 4), peg=PEG))
            joints.append(_mortise_and_tenon(upper, tie, TimberEnd.TOP, inches(6), inches(2), inches(3), inches(13, 4), peg=PEG))

            edge_y = scalar(0) if side == "S" else width
            strut = _member(f"strut {side} {b + 1}",
                            point(x, edge_y - outward[side] * STRUT_FOOT_INSET, tie_top - TIE_BEAM_SIZE[1] / 2),
                            top - normal * STRUT_BELOW_PURLIN, STRUT_SIZE, east, "strut")
            struts.append(strut)
            joints.append(_mortise_and_tenon(strut, tie, TimberEnd.BOTTOM, inches(3), inches(5, 4),
                                             inches(3), inches(3), peg=BRACE_PEG, angled=True))
            joints.append(_mortise_and_tenon(strut, queen, TimberEnd.TOP, inches(3), inches(5, 4),
                                             inches(3), inches(3), peg=BRACE_PEG, angled=True))
            queen_frames.append([queen, strut])

            for toward, sign in (("W", -1), ("E", 1)):
                if (b == 0 and sign < 0) or (b == 4 and sign > 0):
                    continue
                brace = _member(f"purlin brace {side} {b + 1} {toward}", top - normal * PURLIN_BRACE_LEG,
                                top + east * (sign * PURLIN_BRACE_RUN), PURLIN_BRACE_SIZE,
                                cross_product(normal, east), "purlin brace")
                purlin_braces.append(brace)
                joints.append(_mortise_and_tenon(brace, queen, TimberEnd.BOTTOM, inches(3), inches(5, 4),
                                                 inches(3), inches(3), peg=BRACE_PEG, angled=True))
                joints.append(_mortise_and_tenon(brace, purlin_at(side, top[0] + sign * PURLIN_BRACE_RUN), TimberEnd.TOP,
                                                 inches(3), inches(5, 4), inches(3), inches(3), peg=BRACE_PEG, angled=True))

    # Common rafters, the outer pairs flush with the gables, housed into the plates and purlins and
    # joined at the ridge.
    pairs = -int(-(length - RAFTER_SIZE[0]) // RAFTER_SPACING_MAX) + 1
    spacing = (length - RAFTER_SIZE[0]) / (pairs - 1)
    rafter_pairs = []
    for i in range(pairs):
        x = RAFTER_SIZE[0] / 2 + spacing * i
        pair = []
        for side in ("S", "N"):
            normal, downslope, _ = roof[side]
            tail = on_roof(side, -EAVE) + normal * (RAFTER_SIZE[1] / 2) + east * x
            run = (width / 2 + EAVE) / cos(pitch) + RAFTER_SIZE[1]
            rafter = _member(f"rafter {side} {i + 1:02d}", tail, tail - downslope * run, RAFTER_SIZE, east, "rafter")
            pair.append(rafter)
            for piece in (*plates[side], *purlins[side]):
                start = piece.get_bottom_position_global()[0]
                if start - feet(2) <= x <= start + piece.length + feet(2):
                    joints.append(cut_plain_cross_lap_house_joint(CrossJointTimberArrangement(piece, rafter)))
            for tie in tie_beams:
                if abs(tie.get_bottom_position_global()[0] - x) < (TIE_BEAM_SIZE[0] + RAFTER_SIZE[0]) / 2:
                    joints.append(cut_plain_cross_lap_house_joint(CrossJointTimberArrangement(tie, rafter)))
        joints.append(cut_tongue_and_fork_corner_joint_on_plane_aligned_timbers(
            CornerJointTimberArrangement(pair[0], pair[1], TimberEnd.TOP, TimberEnd.TOP)))
        rafter_pairs.append(pair)

    built = Frame.from_joints(joints, name="Poffenberger bank barn", kiwari=k)

    def housings(pair: list) -> list:
        seats = [*tie_beams, *(piece for side in walls for piece in (*plates[side], *purlins[side]))]
        return [joint for rafter in pair for seat in seats for joint in built.joints_between(seat, rafter)]

    lift = feet(4)
    return built.with_assembly_beta([
        # Each pair lifts straight up: its housings are open that way, though cut square to the roof.
        AssemblyStage("rafters", members=[
            AssemblyUnit(pair, moves=[AssemblyMotion.slide_along(up, lift)], override=AssemblyOverride.PERSUADE,
                         joints=housings(pair)) for pair in rafter_pairs]),
        AssemblyStage("rafter pairs", members=[pair[0] for pair in rafter_pairs], min_travel=feet(1)),
        AssemblyStage("purlins", members=[AssemblyUnit(list(purlins[side])) for side in walls], min_travel=feet(3)),
        AssemblyStage("purlin scarfs", members=[purlins[side][1] for side in walls], min_travel=feet(2)),
        AssemblyStage("purlin braces", members=purlin_braces, min_travel=feet(1)),
        AssemblyStage("queen posts", members=[AssemblyUnit(members) for members in queen_frames], min_travel=feet(3)),
        AssemblyStage("struts", members=struts, min_travel=feet(1)),
        AssemblyStage("tie beams", members=tie_beams, min_travel=feet(3)),
        AssemblyStage("plates", members=[AssemblyUnit(list(plates[side])) for side in walls], min_travel=feet(3)),
        AssemblyStage("plate scarfs", members=[plates[side][1] for side in walls], min_travel=feet(2)),
        AssemblyStage("long walls", min_travel=feet(8), members=[
            AssemblyUnit([*long_sills[side], *wall_posts[side], *girts[side], *wall_braces[side]]) for side in walls]),
        AssemblyStage("long walls off the sills", min_travel=feet(2), members=[
            AssemblyUnit([*wall_posts[side], *girts[side], *wall_braces[side]]) for side in walls]),
        AssemblyStage("sill scarfs", members=[long_sills[side][1] for side in walls], min_travel=feet(2)),
        AssemblyStage("wall braces", members=[brace for side in walls for brace in wall_braces[side]], min_travel=feet(1)),
        AssemblyStage("long wall girts and posts", min_travel=feet(1),
                      members=[timber for side in walls for timber in (*wall_posts[side], *girts[side])]),
        AssemblyStage("bents", members=[AssemblyUnit(members) for members in bent_frames], min_travel=feet(3)),
        AssemblyStage("upper posts", members=upper_posts, min_travel=feet(1)),
        AssemblyStage("cross beams", members=cross_beams, min_travel=feet(1)),
        AssemblyStage("gable braces", members=gable_braces, min_travel=feet(2)),
    ])
