"""Render the joints page's assembled and exploded views, and write its manifest.

Run with python -m tools.render_joint_catalog. Writes docs/assets/joint-renders/<id>-{assembled,exploded}.svg
and website/src/data/joints.json.
--only <id>... renders just those joints and leaves the others' files and records alone.
"""

import importlib
import inspect
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Callable
from xml.etree import ElementTree as ET

import numpy as np
from PIL import Image, ImageDraw

from kumiki import Frame, TimberEnd, TimberLongFace, create_timber, create_v3 as v3
from kumiki.example_shavings import create_canonical_example_butt_joint_timbers
from kumiki.joints.workshop.basic_joints import cut_basic_wedged_half_dovetail_mortise_and_tenon_joint_on_face_aligned_timbers
from kumiki.drawings.svg import DrawingSolid
from kumiki.rule import Transform, as_ndarray, create_v3
from kumiki.timber import Peg, solve_frame_assembly
from patterns import basic_joints_patterns as basic
from patterns.board.board_joints_patterns import example_board_in_grooved_frame
from patterns.splice import lapped_gooseneck_joint_patterns as gooseneck
from patterns.free.free_dovetail_joint_patterns import example_free_sliding_dovetail, example_free_tapered_dovetail
from tools import joint_doc_patterns as catalog
from tools import render_joint_docs as docs
from tools.joint_style import render_view
from tools.render_joint_docs import offset_scarf_example, offset_tenon_example

ROOT = Path(__file__).resolve().parents[1]
RENDERS = ROOT / "docs/assets/joint-renders"
MANIFEST = ROOT / "website/src/data/joints.json"
SOURCE_URL = "https://github.com/minimapletinytools/kumiki/blob/main/"
API_URL = "https://kumiki.build/docs/reference/joints/workshop/"
PACKAGES = ("mixed", "butt", "corner", "cross", "splice", "board", "free", "decorative")

WIDTH, HEIGHT = 800, 600
# Gap between exploded members, past the distance that just frees them, in timber depths.
EXPLODE_GAP = 0.8
# The view spans at least this many timber depths.
MIN_VIEW = 3.5
# How far a member with nothing to slide out of moves apart, in timber depths.
BUTT_GAP = 0.4
FRONT_LEFT = (-1, -1, 1)
# Each try widens the gap by this much until the members' joinery no longer overlaps on screen.
GAP_STEPS = (1, 1.5, 2, 2.5, 3)
# The faces and ends each joint's pattern gives its function, as its drawing labels them.
FACES = {
    **catalog.FACES, **docs.FACES,
    # The page renders the stub-tenon pattern, which names its timbers and passes an arrangement.
    "lapped-gooseneck": lambda: (
        docs.Face("gooseneck_timber", TimberEnd.TOP, "timber1_end"),
        docs.Face("receiving_timber", TimberEnd.BOTTOM, "timber2_end"),
        docs.Face("gooseneck_timber", TimberLongFace.RIGHT, "front_face_on_timber1")),
}


@dataclass(frozen=True)
class Entry:
    """One joint on the page: `kind` is main or variant, `family` and `arrangement` are tag ids."""

    id: str
    pattern: Callable
    function: str
    family: str
    kind: str
    arrangement: str
    toward: tuple = FRONT_LEFT
    # "top", "bottom" or "middle" frames that part of the first timber instead of where the members meet.
    focus: str = "joint"
    # Put where the members meet in the middle of both views, rather than everything shown.
    centered: bool = False
    # Pull the timber that ends at the joint straight off it when disassembly moves nothing.
    separate: bool = False
    # Accessories other than pegs stay where they are assembled; the timbers come off them.
    accessories_stay: bool = False
    # Also move the members apart vertically by this many timber depths, upward for those that rise.
    lift: float = 0
    # The basic function to list when the pattern doesn't call one.
    basic: str | None = None
    # Outline the finished surface, not each cut: for roundovers that run into each other.
    mesh_outline: bool = False
    # A corner of two timbers is looked at square on to its elbow, from "outside" it or "inside" it.
    corner: str = "outside"


def facing_wedge_example():
    """The basic wedged half-dovetail with the mortise timber reversed, so the wedge faces the camera."""
    arrangement = create_canonical_example_butt_joint_timbers()
    receiving = arrangement.receiving_timber
    reversed_receiving = create_timber(
        length=receiving.length, size=receiving.size,
        bottom_position=receiving.get_bottom_position_global() + receiving.get_length_direction_global() * receiving.length,
        length_direction=-receiving.get_length_direction_global(), width_direction=v3(0, 0, 1),
        ticket="receiving_timber",
    )
    return cut_basic_wedged_half_dovetail_mortise_and_tenon_joint_on_face_aligned_timbers(
        tenon_timber=arrangement.butt_timber, mortise_timber=reversed_receiving, tenon_end=arrangement.butt_timber_end,
    )


# Japanese joints' names, as (romaji, kanji): the joints page shows them under the joint's name.
JAPANESE = {
    "lapped-gooseneck": ("Koshikake kama tsugi", "腰掛鎌継ぎ"),
    "lapped-dovetail": ("Koshikake ari tsugi", "腰掛蟻継ぎ"),
    "drop-in-dovetail": ("Ari otoshi", "蟻落し"),
    "kanawa-tsugi": ("Kanawa tsugi", "金輪継ぎ"),
    "kakushi-kanawa-tsugi": ("Kakushi kanawa tsugi", "隠し金輪継ぎ"),
    "hakosen-tsugi": ("Hakosen tsugi", "箱栓継ぎ"),
    "daimochi-tsugi": ("Daimochi tsugi", "台持ち継ぎ"),
    "shiho-isuka-tsugi": ("Shiho isuka tsugi", "四方いすか継ぎ"),
    "isuka-tsugi": ("Isuka tsugi", "いすか継ぎ"),
    "shiho-kama-tsugi": ("Shiho kama tsugi", "四方鎌継ぎ"),
    "shiho-ari-tsugi": ("Shiho ari tsugi", "四方蟻継ぎ"),
    "mechigai-tsugi": ("Mechigai tsugi", "目違い継ぎ"),
    "yose-ari": ("Yose ari", "寄せ蟻"),
    "sumi-niho-kama-tsugi": ("Sumi niho kama tsugi", "隅二方鎌継ぎ"),
    "mitered-keyed-lap": ("Hako aikaki shachi-sen", "箱相欠き車知栓仕口"),
    "nuki": ("Nuki", "貫"),
    "nuki-end": ("Sage kama", "下げ鎌"),
    "kiguchi-ari": ("Kiguchi ari", "木口蟻"),
    "kama-hozo-kumi": ("Kama hozo kumi", "鎌枘組み"),
    "cog": ("Watari ago", "渡り腮"),
}

CATALOG = {pattern_id: pattern for pattern, pattern_id, *_ in catalog.CATALOG}
E = Entry
ENTRIES = [
    E("mortise-and-tenon", offset_tenon_example, "cut_mortise_and_tenon_joint", "mortise-and-tenon", "main", "butt"),
    E("round-tenon", CATALOG["round-tenon"], "cut_round_mortise_and_tenon_joint", "mortise-and-tenon", "variant", "butt",
      basic="cut_basic_round_mortise_and_tenon_joint"),
    E("tusked-tenon", basic.example_basic_tusked_mortise_and_tenon_joint,
      "cut_practice_tusked_mortise_and_tenon_joint_on_plane_aligned_timbers", "mortise-and-tenon", "variant", "butt"),
    E("wedged-half-dovetail", facing_wedge_example,
      "cut_wedged_half_dovetail_mortise_and_tenon_joint_on_face_aligned_timbers", "mortise-and-tenon", "variant", "butt"),
    E("corner-tenon", CATALOG["corner-tenon"],
      "cut_practice_mortise_and_tenon_corner_joint_on_plane_aligned_timbers", "mortise-and-tenon", "variant", "corner"),
    E("rice-dumpling", basic.example_basic_practice_simplified_rice_dumping_joint,
      "cut_practice_simplified_rice_dumping_joint", "mortise-and-tenon", "variant", "corner"),
    E("tongue-and-fork", basic.example_basic_tongue_and_fork_joint,
      "cut_tongue_and_fork_corner_joint_on_plane_aligned_timbers", "tongue-and-fork", "main", "corner"),
    E("fork-butt", CATALOG["fork-butt"],
      "cut_tongue_and_fork_butt_joint_on_plane_aligned_timbers", "tongue-and-fork", "variant", "butt"),
    E("drop-in-dovetail", basic.example_basic_dropin_dovetail_butt_joint,
      "cut_dropin_dovetail_butt_joint_on_face_aligned_timbers", "drop-in", "main", "butt"),
    E("drop-in-housing", basic.example_basic_dropin_housed_butt_joint,
      "cut_dropin_housed_butt_joint_on_face_aligned_timbers", "drop-in", "variant", "butt"),
    E("splined-double-butt", basic.example_basic_splined_opposing_double_butt_joint,
      "cut_splined_opposing_double_butt_joint_on_face_aligned_timbers", "splined", "main", "butt", accessories_stay=True),
    E("splined-stub-tenons", basic.example_basic_splined_opposing_double_butt_joint_with_stubby_tenons,
      "cut_splined_opposing_double_butt_joint_on_face_aligned_timbers", "splined", "variant", "butt", accessories_stay=True),
    # From the back right, where the brace's cut end shows.
    E("angled-butt", CATALOG["angled-butt"], "cut_plain_butt_joint", "butt", "main", "butt",
      toward=(1, 1, 1), separate=True),
    E("butt-splice", basic.example_basic_butt_splice_joint,
      "cut_plain_butt_splice_joint_on_aligned_timbers", "butt", "variant", "splice", separate=True),
    E("lapped-gooseneck", gooseneck.create_gooseneck_with_stub_tenon_example,
      "cut_lapped_gooseneck_joint_on_aligned_timbers", "scarf", "main", "splice",
      basic="cut_basic_lapped_gooseneck_joint_on_aligned_timbers"),
    E("lapped-dovetail", basic.example_basic_lapped_dovetail_joint,
      "cut_half_lapped_stub_tenoned_dovetail_joint_on_face_aligned_timbers", "scarf", "variant", "splice",
      basic="cut_basic_half_lapped_stub_tenoned_dovetail_joint_on_face_aligned_timbers"),
    E("kanawa-tsugi", offset_scarf_example,
      "cut_rebated_oblique_and_dadoed_scarf_joint_on_parallel_and_face_aligned_timbers", "scarf", "variant", "splice", lift=1),
    E("kakushi-kanawa-tsugi", basic.example_basic_blind_dadoed_and_rebated_scarf_joint,
      "cut_practice_blind_dadoed_and_rebated_scarf_joint_on_parallel_and_face_aligned_timbers", "scarf", "variant", "splice", lift=1),
    E("hakosen-tsugi", basic.example_basic_L_shaped_dadoed_and_rebated_scarf_joint,
      "cut_practice_L_shaped_dadoed_and_rebated_scarf_joint_on_coaxial_matched_square_timbers", "scarf", "variant", "splice", lift=1,
      # The capital L hides the call from the search for the pattern's basic function.
      basic="cut_basic_practice_L_shaped_dadoed_and_rebated_scarf_joint_on_coaxial_matched_square_timbers"),
    E("daimochi-tsugi", basic.example_basic_stub_tenoned_scarf_joint,
      "cut_practice_stub_tenoned_scarf_joint_on_aligned_timbers", "scarf", "variant", "splice", lift=1),
    E("shiho-isuka-tsugi", basic.example_basic_four_face_oblique_scarf_joint,
      "cut_practice_four_face_oblique_scarf_joint_on_coaxial_matched_timbers", "scarf", "variant", "splice"),
    E("isuka-tsugi", basic.example_basic_double_faced_halved_oblique_scarf_joint,
      "cut_practice_double_faced_halved_rebated_and_oblique_scarf_joint_on_coaxial_matched_timbers", "scarf", "variant", "splice"),
    E("shiho-kama-tsugi", basic.example_basic_four_sided_gooseneck_splice_joint,
      "cut_practice_four_sided_gooseneck_with_dadoes_splice_joint_on_coaxial_matched_timbers", "scarf", "variant", "splice"),
    E("shiho-ari-tsugi", basic.example_basic_four_sided_dovetail_splice_joint,
      "cut_practice_four_sided_dovetail_splice_joint_on_coaxial_matched_timbers", "scarf", "variant", "splice"),
    E("mechigai-tsugi", basic.example_basic_plus_shaped_stub_mortise_and_tenon_splice_joint,
      "cut_plus_shaped_stub_mortise_and_tenon_splice_joint_on_coaxial_matched_timbers", "mortise-and-tenon", "variant", "splice"),
    E("sumi-niho-kama-tsugi", basic.example_basic_diagonal_gooseneck_splice_joint,
      "cut_practice_diagonal_gooseneck_with_dadoes_splice_joint_on_coaxial_matched_timbers", "scarf", "variant", "splice"),
    E("cross-lap", basic.example_basic_cross_lap_joint, "cut_plain_cross_lap_joint", "lap", "main", "cross"),
    E("cross-lap-house", basic.example_basic_house_joint, "cut_plain_cross_lap_house_joint", "lap", "variant", "cross"),
    E("nuki", basic.example_basic_nuki_joint, "cut_practice_nuki_joint_on_plane_aligned_timbers", "nuki", "main", "cross"),
    E("nuki-end", basic.example_basic_nuki_end_joint, "cut_nuki_end_joint_on_face_aligned_timbers", "nuki", "variant", "butt",
      toward=(1, -1, 1)),
    E("cross-lap-mouths", basic.example_basic_cross_lap_joint_with_mouths, "cut_cross_lap_joint", "lap", "variant", "cross",
      toward=catalog.OFF_DIAGONAL),
    E("cog", basic.example_basic_simple_cog_cross_lap_joint, "cut_simple_cog_cross_lap_joint", "lap", "variant", "cross"),
    E("corner-lap", CATALOG["corner-lap"],
      "cut_plain_corner_lap_joint_on_plane_aligned_timbers", "lap", "variant", "corner"),
    E("splice-lap", basic.example_basic_splice_lap_joint,
      "cut_plain_splice_lap_joint_on_aligned_timbers", "lap", "variant", "splice"),
    E("mitered-keyed-lap", basic.example_basic_mitered_and_keyed_lap_joint,
      "cut_mitered_and_keyed_lap_joint_on_plane_aligned_timbers", "miter", "variant", "corner", corner="inside"),
    E("diagonal-keyed-splice", CATALOG["diagonal-keyed-splice"],
      "cut_practice_blind_stub_tenoned_diagonal_keyed_splice_joint_on_aligned_timbers", "scarf", "variant", "splice"),
    E("angled-miter", basic.example_basic_miter_joint, "cut_plain_miter_joint", "miter", "main", "corner", separate=True),
    E("finger-corner", CATALOG["finger-corner"], "cut_uniform_finger_corner_joint", "finger", "main", "corner"),
    E("finger-splice", CATALOG["finger-splice"], "cut_uniform_finger_splice_joint_on_coaxial_matched_timbers", "finger", "variant", "splice"),
    E("through-dovetails", CATALOG["through-dovetails"], "cut_dovetail_corner_joint", "dovetail", "main", "corner"),
    E("half-blind-dovetails", CATALOG["half-blind-dovetails"], "cut_dovetail_corner_joint", "dovetail", "variant", "corner"),
    E("kiguchi-ari", CATALOG["kiguchi-ari"], "cut_practice_hammerhead_corner_joint", "dovetail", "variant", "corner"),
    E("kama-hozo-kumi", CATALOG["kama-hozo-kumi"], "cut_practice_gooseneck_corner_joint", "dovetail", "variant", "corner"),
    E("yose-ari", basic.example_basic_blind_housed_dovetail_joint,
      "cut_practice_blind_housed_dovetail_joint_on_plane_aligned_timbers", "dovetail", "variant", "butt"),
    E("sliding-dovetail", CATALOG["sliding-dovetail"],
      "cut_practice_sliding_dovetail_joint_on_orthogonal_boards", "dovetail", "variant", "board"),
    E("free-sliding-dovetail", example_free_sliding_dovetail, "cut_free_dovetail_joint", "dovetail", "variant", "free"),
    E("free-tapered-dovetail", example_free_tapered_dovetail, "cut_free_dovetail_joint", "dovetail", "variant", "free"),
    E("tongue-and-groove", CATALOG["tongue-and-groove"], "cut_tongue_and_groove_joint", "groove", "main", "board",
      toward=(-1, -2, 4), focus="top", centered=True),
    E("grooved-frame", example_board_in_grooved_frame,
      "cut_practice_board_in_grooved_rectangular_frame_joint_on_face_aligned_timbers", "groove", "variant", "board",
      focus="top"),
    E("rounded-end", CATALOG["rounded-end"], "cut_practice_rounded_end_decoration", "decoration", "main", "decorative",
      focus="top"),
    E("rafter-scallop", CATALOG["rafter-scallop"],
      "cut_practice_rafter_tail_scallop_corner_end_decoration", "decoration", "variant", "decorative",
      focus="top"),
    E("roundover", CATALOG["roundover"], "cut_practice_roundover_decoration", "decoration", "variant", "decorative",
      focus="top", toward=(1, -1, 1), mesh_outline=True),
    E("profiled-end", CATALOG["profiled-end"], "cut_practice_path_extrusion_corner_end_decoration", "decoration", "variant",
      "decorative", focus="bottom", toward=(1, -1, -1)),
    E("angled-end-cut", CATALOG["angled-end-cut"], "cut_practice_straight_angled_end_cut_decoration", "decoration", "variant",
      "decorative", focus="top", toward=(1, 1, 1)),
    E("arc-cutout", CATALOG["arc-cutout"], "cut_practice_circular_arc_cutout_decoration", "decoration", "variant",
      "decorative", focus="middle", toward=(1, -1, -1)),
]


def members(frame):
    """Yield each member's kumiki id, kind (timber, peg or accessory), local solid and placement."""
    for cut in frame.cut_timbers:
        yield cut.timber.ticket.kumiki_id, "timber", cut.render_timber_with_cuts_csg_local(), cut.timber.transform
    for accessory in frame.accessories:
        kind = "peg" if isinstance(accessory, Peg) else "accessory"
        yield accessory.ticket.kumiki_id, kind, accessory.get_csg_local(), accessory.transform


def depth(frame):
    """Return the largest timber cross-section size in the frame, in metres."""
    return max(float(max(cut.timber.size)) for cut in frame.cut_timbers)


def exploded_offsets(frame, solution, spread=1):
    """Return each moved member's offset at the end of disassembly, in metres."""
    gap = EXPLODE_GAP * depth(frame) * spread
    offsets = {}
    for step in solution.steps if solution else ():
        for move in step.movements:
            if move.rotation is None and not move.dragged:
                # An exact slide is part of how the joint comes apart: it gets no gap.
                offset = as_ndarray(move.direction) * (float(move.distance) + (0 if move.exact else gap))
                offsets[move.member_key] = offsets.get(move.member_key, 0) + offset
    return offsets


def separation(frame, solids):
    """Return an offset for the timber with an end nearest the joint, straight along its length away from it."""
    meet = joint_box(solids).mean(axis=0)

    def ends(cut, solid):
        along = as_ndarray(cut.timber.get_length_direction_global())
        spans = (solid.triangles.reshape(-1, 3) @ solid.rotation.T + solid.origin - meet) @ along
        return spans.min(), spans.max(), along

    cut, solid = min(zip(frame.cut_timbers, solids), key=lambda pair: min(abs(end) for end in ends(*pair)[:2]))
    low, high, along = ends(cut, solid)
    return {cut.timber.ticket.kumiki_id: np.sign(low + high) * along * BUTT_GAP * depth(frame)}


def timber_solids(frame, parts):
    """Return (cut timber, its assembled solid) for each timber in the frame."""
    solids = {key: DrawingSolid(root, placement) for key, kind, root, placement in parts if kind == "timber"}
    return [(cut, solids[cut.timber.ticket.kumiki_id]) for cut in frame.cut_timbers]


def corner_toward(frame, parts, side):
    """Return the direction to the camera that looks square at a two-timber corner's elbow.

    `side` is "outside", with the elbow nearest the camera, or "inside". None when the frame is not
    two timbers meeting in a level plane.
    """
    timbers = timber_solids(frame, parts)
    if len(timbers) != 2:
        return None
    meet = joint_box([solid for _, solid in timbers]).mean(axis=0)
    away = []
    for cut, solid in timbers:
        along = as_ndarray(cut.timber.get_length_direction_global())
        low, high = box_of(solid)
        away.append(along * np.sign(((low + high) / 2 - meet) @ along))
    between = away[0] + away[1]
    if abs(np.cross(away[0], away[1])[2]) < 0.99 * np.linalg.norm(np.cross(away[0], away[1])) or np.linalg.norm(between) < 1e-6:
        return None
    between /= np.linalg.norm(between)
    return between * np.sqrt(2) * (1 if side == "inside" else -1) + np.array([0, 0, 1])


def staying(entry, frame, parts, right):
    """Return the key of the timber that stays put in the taken-apart view, or None to leave the moves as solved.

    A butt joint's receiving timber stays. At a corner or a splice the timber on the left stays.
    Where the accessories stay, the moves are left as solved.
    """
    timbers = timber_solids(frame, parts)
    if len(timbers) < 2:
        return None
    meet = joint_box([solid for _, solid in timbers]).mean(axis=0)
    if entry.arrangement == "butt":
        def nearest_end(pair):
            cut, solid = pair
            spans = (solid.triangles.reshape(-1, 3) @ solid.rotation.T + solid.origin - meet) @ as_ndarray(
                cut.timber.get_length_direction_global())
            return min(abs(spans.min()), abs(spans.max()))
        return max(timbers, key=nearest_end)[0].timber.ticket.kumiki_id
    if entry.arrangement in ("corner", "splice") and len(timbers) == 2:
        return min(timbers, key=lambda pair: sum(box_of(pair[1])) @ right)[0].timber.ticket.kumiki_id
    return None


def end_box(frame, every=False, part="top"):
    """Return the corners of a cube one timber depth wide, at the first timber's `part`: just under its
    TOP end, just over its BOTTOM end, or four depths long about its middle.

    With `every`, the cube sits between all the timbers' TOP ends.
    """
    along = {"top": 1, "middle": 0.5, "bottom": 0}[part]
    ends = [as_ndarray(timber.get_bottom_position_global()) + as_ndarray(timber.get_length_direction_global()) * float(timber.length) * along
            for timber in (cut.timber for cut in frame.cut_timbers[:None if every else 1])]
    end = np.mean(ends, axis=0)
    reach = depth(frame) / 2
    low, high = {"top": (-reach, 0), "middle": (-4 * reach, 4 * reach), "bottom": (0, reach)}[part]
    return np.array([end + np.array([x, y, z]) for x in (-reach, reach) for y in (-reach, reach) for z in (low, high)])


def joint_box(solids):
    """Return the corners of where the assembled members' bounding boxes overlap."""
    boxes = []
    for solid in solids:
        points = solid.triangles.reshape(-1, 3) @ solid.rotation.T + solid.origin
        boxes.append((points.min(axis=0), points.max(axis=0)))
    overlaps = [
        (np.maximum(a[0], b[0]), np.minimum(a[1], b[1]))
        for i, a in enumerate(boxes) for b in boxes[i + 1:]
        if (np.minimum(a[1], b[1]) >= np.maximum(a[0], b[0]) - 1e-9).all()
    ] or boxes
    return corners_of(np.min([o[0] for o in overlaps], axis=0), np.max([o[1] for o in overlaps], axis=0))


def box_of(solid):
    points = solid.triangles.reshape(-1, 3) @ solid.rotation.T + solid.origin
    return points.min(axis=0), points.max(axis=0)


def corners_of(low, high):
    return np.array([[x, y, z] for x in (low[0], high[0]) for y in (low[1], high[1]) for z in (low[2], high[2])])


def joinery_overlaps(parts, offsets, right, up):
    """Return whether two members that moved apart still cover each other's joinery on screen.

    A member's joinery is the part of its bounding box inside the joint box.
    """
    solids = [DrawingSolid(root, placement) for _, _, root, placement in parts]
    corners = joint_box(solids)
    meet_low, meet_high = corners.min(axis=0), corners.max(axis=0)
    regions = {}
    for (key, *_), solid in zip(parts, solids):
        low, high = box_of(solid)
        low, high = np.maximum(low, meet_low), np.minimum(high, meet_high)
        if (high > low - 1e-9).all():
            regions[key] = corners_of(low, high) + offsets.get(key, 0)
    flat = {key: np.stack([c @ right, c @ up], axis=1) for key, c in regions.items()}
    everything = np.concatenate(list(flat.values()))
    low, scale = everything.min(axis=0), 300 / max(np.ptp(everything, axis=0).max(), 1e-9)
    masks = {}
    for key, points in flat.items():
        image = Image.new("1", (302, 302))
        draw = ImageDraw.Draw(image)
        for face in ((0, 1, 3, 2), (4, 5, 7, 6), (0, 1, 5, 4), (2, 3, 7, 6), (0, 2, 6, 4), (1, 3, 7, 5)):
            draw.polygon([tuple(p) for p in (points[list(face)] - low) * scale], fill=1)
        masks[key] = np.array(image)
    keys = list(masks)
    for i, a in enumerate(keys):
        for b in keys[i + 1:]:
            if np.allclose(offsets.get(a, 0), offsets.get(b, 0)):
                continue
            shared = (masks[a] & masks[b]).sum()
            if shared > 0.02 * min(masks[a].sum(), masks[b].sum()):
                return True
    return False


def taken_apart(entry, frame, parts, right, up):
    """Return each member's offset in the taken-apart view, spread until the joinery shows."""
    solution = solve_frame_assembly(frame.with_assembly_beta())
    for spread in GAP_STEPS:
        offsets = exploded_offsets(frame, solution, spread)
        if not offsets and entry.separate:
            offsets = separation(frame, [DrawingSolid(root, placement) for _, _, root, placement in parts])
        stay = staying(entry, frame, parts, right)
        if stay in offsets and not entry.accessories_stay:
            # Only the moves between members matter: take the staying timber's move off every member.
            shift = offsets[stay]
            offsets = {key: offsets.get(key, 0) - shift for key, *_ in parts}
            offsets = {key: offset for key, offset in offsets.items() if np.abs(offset).max() > 1e-9}
        if entry.accessories_stay:
            offsets = {key: offset for key, offset in offsets.items()
                       if not any(k == key and kind == "accessory" for k, kind, *_ in parts)}
        if entry.lift:
            rise = entry.lift * depth(frame) * spread / 2
            offsets = {key: offset + np.array([0, 0, rise if offset[2] >= 0 else -rise])
                       for key, offset in offsets.items()}
        if entry.centered and offsets:
            # Share the moves out evenly so where the members meet stays in the middle.
            mean = sum(offsets.values()) / len(parts)
            offsets = {key: offsets.get(key, 0) - mean for key, *_ in parts}
        if not offsets or entry.separate or not joinery_overlaps(parts, offsets, right, up):
            return offsets
    print(f"  {entry.id}: joinery still overlaps at the widest gap")
    return offsets


def label_faces(entry, frame, parts, svg, camera):
    """Label the arrangement's faces and ends on the assembled view."""
    faces = FACES.get(entry.id, lambda: ())()
    labels = [label for cut in frame.cut_timbers for label in docs.feature_labels(cut, faces)]
    if len(labels) != len(faces):
        raise ValueError(f"{entry.id}: a labelled face names a timber the pattern does not have")
    center, right, up = camera["center"], camera["right"], camera["up"]

    def project(point):
        return np.array([WIDTH / 2, HEIGHT / 2]) + (point - center) @ np.stack([right, -up], axis=1) * WIDTH / camera["width"]

    occluders = [(placement, root) for _, _, root, placement in parts]
    docs.draw_labels(svg, project, labels, np.cross(right, up), occluders, width=WIDTH, height=HEIGHT)
    svg.set("font-family", "system-ui, sans-serif")


def render(entry, frame):
    """Write the joint's assembled and exploded views, framed the same so they line up.

    Return whether there is an exploded view: there is none when no member can move.
    """
    parts = list(members(frame))
    toward = corner_toward(frame, parts, entry.corner) if entry.arrangement == "corner" else None
    toward = np.array(entry.toward if toward is None else toward, float)
    toward /= np.linalg.norm(toward)
    right = np.cross((0, 0, 1), toward)
    right /= np.linalg.norm(right)
    up = np.cross(toward, right)
    offsets = taken_apart(entry, frame, parts, right, up)
    if entry.focus != "joint":
        corners = end_box(frame, every=entry.centered, part=entry.focus)
    else:
        corners = joint_box([DrawingSolid(root, placement) for _, _, root, placement in parts])
    spots = np.concatenate([corners] + [corners + offset for offset in offsets.values()])
    across, high = spots @ right, spots @ up
    least = depth(frame) * (MIN_VIEW if entry.focus == "joint" else 1.6)
    width = max(np.ptp(across) * 1.3, np.ptp(high) * 1.3 * WIDTH / HEIGHT, least)
    center = right * (across.max() + across.min()) / 2 + up * (high.max() + high.min()) / 2 + toward * (spots @ toward).mean()
    camera = dict(center=center, right=right, up=up, width=width, height=width * HEIGHT / WIDTH)
    for state, moved in (("assembled", {}), ("exploded", offsets))[:2 if offsets else 1]:
        solids = {}
        for key, _, root, placement in parts:
            offset = moved.get(key, np.zeros(3))
            solid = DrawingSolid(root, Transform(position=placement.position + create_v3(*offset),
                                                 orientation=placement.orientation))
            if entry.mesh_outline:
                docs.outline_from_mesh(solid, root, toward)
            solids[f"member-{key}"] = solid
        accessories = {f"member-{key}": {"accessory": True} for key, kind, *_ in parts if kind != "timber"}
        svg = render_view(solids, set(), camera, WIDTH, HEIGHT, appearances=accessories)
        if state == "assembled":
            label_faces(entry, frame, parts, svg, camera)
        ET.ElementTree(svg).write(RENDERS / f"{entry.id}-{state}.svg", encoding="unicode")
    return bool(offsets)


def package_of(function):
    """Return the joint package whose reference page documents `function`."""
    for package in PACKAGES:
        if hasattr(importlib.import_module(f"kumiki.joints.workshop.{package}"), function):
            return package
    raise ValueError(f"{function} is not in a joint package")


def signature(function):
    """Return the function's signature with one parameter per line; long defaults show as `...`."""
    def annotation(value):
        return value if isinstance(value, str) else inspect.formatannotation(value)

    lines = []
    for param in inspect.signature(function).parameters.values():
        text = param.name
        if param.annotation is not inspect.Parameter.empty:
            text += f": {annotation(param.annotation)}"
        if param.default is not inspect.Parameter.empty:
            default = repr(param.default)
            text += f" = {default if len(default) <= 40 and '<' not in default else '...'}"
        lines.append(f"    {text},\n")
    returns = inspect.signature(function).return_annotation
    arrow = "" if returns is inspect.Signature.empty else f" -> {annotation(returns)}"
    return f"{function.__name__}(\n" + "".join(lines) + ")" + arrow


def describe(entry, exploded):
    """Return the entry's manifest record."""
    package = package_of(entry.function)
    function = getattr(importlib.import_module(f"kumiki.joints.workshop.{package}"), entry.function)
    source = Path(inspect.getfile(function)).resolve().relative_to(ROOT)
    line = inspect.getsourcelines(function)[1]
    basic_calls = sorted(set(re.findall(r"\b(cut_basic_[a-z_]+)\(", inspect.getsource(entry.pattern))))
    return {
        "id": entry.id,
        "exploded": exploded,
        "function": entry.function,
        "signature": signature(function),
        "basic": entry.basic or (basic_calls[0] if basic_calls else None),
        "family": entry.family,
        "kind": entry.kind,
        "arrangement": entry.arrangement,
        "japanese": dict(zip(("romaji", "kanji"), JAPANESE[entry.id])) if entry.id in JAPANESE else None,
        "api": f"{API_URL}{package}/#kumiki.joints.workshop.{package}.{entry.function}",
        "source": f"{SOURCE_URL}{source}#L{line}",
    }


def main(only=()):
    """Render the views and write the manifest: every joint, or just the ids in `only`, leaving the rest as they are."""
    unknown = set(only) - {entry.id for entry in ENTRIES}
    if unknown:
        raise SystemExit(f"no entry for {sorted(unknown)}")
    RENDERS.mkdir(parents=True, exist_ok=True)
    kept = {}
    if only:
        kept = {record["id"]: record for record in json.loads(MANIFEST.read_text())}
        for entry_id in only:
            for old in RENDERS.glob(f"{entry_id}-*.svg"):
                if old.stem in (f"{entry_id}-assembled", f"{entry_id}-exploded"):
                    old.unlink()
    else:
        for old in RENDERS.glob("*.svg"):
            old.unlink()
    records = []
    for entry in ENTRIES:
        if only and entry.id not in only:
            if entry.id in kept:
                records.append(kept[entry.id])
            continue
        built = entry.pattern()
        exploded = render(entry, built if isinstance(built, Frame) else Frame.from_joints([built]))
        records.append(describe(entry, exploded))
        print(entry.id)
    MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST.write_text(json.dumps(records, indent=2, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--only", nargs="+", default=(), metavar="ID", help="render just these joints")
    main(parser.parse_args().only)
