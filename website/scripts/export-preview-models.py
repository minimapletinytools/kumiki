#!/usr/bin/env python3
"""Export pre-merged 3D mesh + sharp-edge JSON files for the website hero viewer.

Each model merges all timbers into one indexed mesh (`t`) and all accessories
into another (`a`), with sharp dihedral edges (`e`) precomputed so the browser
does zero per-member edge extraction and renders every frame in <= 5 draw calls.
A timber mesh lists its stock faces first, then the faces the joinery cut; `s` is
how many indices the stock faces take, so the viewer can colour the cuts apart.
The joints are exported exploded: taken apart as Kigumi's assembly preview takes
them, at its default spacing.

Run from the repository root with the project Python environment:
    .venv/bin/python website/scripts/export-preview-models.py
"""

from __future__ import annotations

import gzip
import json
import math
import sys
from pathlib import Path

import numpy as np
import trimesh

ROOT = Path(__file__).resolve().parents[2]
OUT_DIR = ROOT / "website" / "public" / "models"
sys.path.insert(0, str(ROOT))

from kumiki.kigumi_at_home import RenderMode, _accessory_to_trimesh, _cut_timber_to_trimesh  # noqa: E402
from patterns.structures import japanese_coffee_table  # noqa: E402
from kumiki_designs import EXAMPLES as DESIGNS  # noqa: E402
from kumiki_designs.examples.woodworking import dovetailed_sawhorse  # noqa: E402
from patterns.mixed import mortise_and_tenon_joints_patterns  # noqa: E402
from patterns.splice import rebated_oblique_and_dadoed_scarf_joint_patterns as kanawa  # noqa: E402
from kumiki import (Frame, SingleDovetailSizeParameter, TimberFace, TimberLongFace, atan, create_v2, cut_dovetail_corner_joint,  # noqa: E402
                    cut_mitered_and_keyed_lap_joint_on_plane_aligned_timbers, inches, scalar)
from kumiki.example_shavings import create_canonical_example_right_angle_corner_joint_timbers  # noqa: E402
from kumiki.timber import solve_frame_assembly  # noqa: E402


def _load_frame(file_name: str, builder: str):
    """A builder from a kumiki-designs file whose name isn't a module name (it starts with a digit)."""
    import importlib.util
    spec = importlib.util.spec_from_file_location(Path(file_name).stem, DESIGNS / file_name)
    if spec is None or spec.loader is None:
        raise ImportError(f"can't load {file_name}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return getattr(module, builder)

# How far a joint's parts move apart, as a share of the assembled joint's size: each part keeps the
# direction Kigumi's assembly preview takes it out in, but not the distance, which is too small to
# see on some joints and runs off the screen on others (the keyed lap's keys).
EXPLODE_LEAST, EXPLODE_MOST = 0.3, 0.55


def half_blind_dovetail_boards() -> Frame:
    """Two 3/4" x 8" boards in a half-blind dovetail corner, four tails."""
    arrangement = create_canonical_example_right_angle_corner_joint_timbers(
        timber_size=create_v2(inches(8), inches(3, 4)), timber_length=inches(12))
    tail = SingleDovetailSizeParameter(angle=atan(scalar(1, 6)), small_width=inches(3, 4), depth=inches(1, 2))
    joint = cut_dovetail_corner_joint(arrangement, distances=[inches(1)] + [inches(2)] * 3, dovetails=[tail] * 4)
    return Frame.from_joints([joint], name="Half-blind dovetail")


def keyed_mitered_lap() -> Frame:
    """The five fingers mitered and keyed lap pattern, on shorter timbers."""
    from dataclasses import replace
    arrangement = replace(
        create_canonical_example_right_angle_corner_joint_timbers(
            timber_size=create_v2(inches(7), inches(7)), timber_length=inches(24)),
        front_face_on_timber1=TimberLongFace.RIGHT)
    joint = cut_mitered_and_keyed_lap_joint_on_plane_aligned_timbers(
        arrangement=arrangement, num_laps=5, lap_thickness=inches(1), distance_between_lap_and_outside=inches(3, 2))
    return Frame.from_joints([joint], name="Mitered and keyed lap")


def tusked_mortise_and_tenon() -> Frame:
    """The tusked tenon example on shorter timbers, with a 3" tenon (room beside the tusk) and the
    tusk going in from the tenon's other side."""
    from dataclasses import replace
    from kumiki.example_shavings import create_canonical_example_butt_joint_timbers as canonical
    module = mortise_and_tenon_joints_patterns
    shorter = lambda: replace(canonical(timber_length=inches(24)), front_face_on_butt_timber=TimberLongFace.LEFT)
    setattr(module, "create_canonical_example_butt_joint_timbers", shorter)
    try:
        k = module.TUSKED.resolve({"width": inches(3), "height": inches(3)})
        return Frame.from_joints([module._tusked(k, module.TuskEntryFace.Front)], name="Tusked mortise and tenon")
    finally:
        setattr(module, "create_canonical_example_butt_joint_timbers", canonical)


def kanawa_tsugi() -> Frame:
    """The kanawa tsugi example, on shorter timbers."""
    full = kanawa.TIMBER_LENGTH
    kanawa.TIMBER_LENGTH = inches(22)
    try:
        return kanawa.create_rebated_oblique_and_dadoed_scarf_example()
    finally:
        kanawa.TIMBER_LENGTH = full


def _along_lengths(frame: Frame, moves: dict, size: float) -> dict:
    """Kanawa tsugi: the pieces apart along the timbers' length only; the peg stays between them."""
    axis = np.array([float(v) for v in frame.cut_timbers[0].timber.get_length_direction_global()])
    return {key: (q, shift, axis * float(offset @ axis)) for key, (q, shift, offset) in moves.items()}


def _keyed_lap(frame: Frame, moves: dict, size: float) -> dict:
    """The keyed lap: both timbers out along their own lengths at once, so the corner opens on the
    diagonal, and the keys out together, in the row they sit in."""
    timbers = {ct.timber.ticket.kumiki_id: ct.timber for ct in frame.cut_timbers}
    keys = [acc.ticket.kumiki_id for acc in frame.accessories]
    # The keys are Wedges, which carry where they sit.
    corner = np.mean([np.array([float(v) for v in getattr(acc, "transform").position]) for acc in frame.accessories], axis=0)
    adjusted = dict(moves)
    for key, timber in timbers.items():
        axis = np.array([float(v) for v in timber.get_length_direction_global()])
        middle = np.array([float(v) for v in timber.get_bottom_position_global()]) + axis * float(timber.length) / 2
        outward = axis if float((middle - corner) @ axis) > 0 else -axis
        q, shift, _ = moves.get(key, ((0.0, 0.0, 0.0, 1.0), np.zeros(3), np.zeros(3)))
        adjusted[key] = (q, shift, outward * EXPLODE_MOST * 0.6 * size)
    together = next(moves[key][2] for key in keys if key in moves)
    for key in keys:
        q, shift, _ = moves.get(key, ((0.0, 0.0, 0.0, 1.0), np.zeros(3), np.zeros(3)))
        adjusted[key] = (q, shift, together)
    return adjusted


def _tusk_with_mortise(frame: Frame, moves: dict, size: float) -> dict:
    """The tusked tenon: the tusk goes with the mortise timber, so it stays past that timber's far face,
    in line with where it goes in, and is only pulled out along its own axis."""
    mortise = next(ct.timber.ticket.kumiki_id for ct in frame.cut_timbers if ct.timber.ticket.path == "receiving_timber")
    carried = moves[mortise][2] if mortise in moves else np.zeros(3)
    adjusted = dict(moves)
    for acc in frame.accessories:
        q, shift, offset = moves.get(acc.ticket.kumiki_id, ((0.0, 0.0, 0.0, 1.0), np.zeros(3), np.zeros(3)))
        adjusted[acc.ticket.kumiki_id] = (q, shift, offset + carried)
    return adjusted


# Models turned about the vertical, in degrees, where the viewer's fixed camera would look straight
# along how the parts come apart (the keyed lap opens along the corner's diagonal).
TURNED = {"keyedlap": 45.0}

# (slug, builder, how it is exploded: None for assembled, else (spread scale, adjustment or None)).
MODELS = [
    ("shed", _load_frame("structures/12x16_shed.py", "shed_12x16"), None),
    ("coffeetable", japanese_coffee_table.japanese_coffee_table, None),
    ("sawhorse", dovetailed_sawhorse.dovetailed_sawhorse, None),
    ("dovetail", half_blind_dovetail_boards, (0.5, None)),
    ("keyedlap", keyed_mitered_lap, (1.0, _keyed_lap)),
    ("kanawa", kanawa_tsugi, (1.0, _along_lengths)),
    ("tusked", tusked_mortise_and_tenon, (1.0, _tusk_with_mortise)),
]

EDGE_THRESHOLD_RAD = math.radians(22.0)


def _sharp_edge_pairs(mesh) -> np.ndarray:
    """Return (K, 2) vertex index pairs for edges sharper than EDGE_THRESHOLD_RAD or boundary edges."""
    edges_unique = mesh.edges_unique
    if len(edges_unique) == 0:
        return np.empty((0, 2), dtype=np.int32)

    sharp = []
    # Interior adjacent face pairs whose dihedral angle exceeds the threshold.
    adj = mesh.face_adjacency
    if len(adj) > 0:
        angles = mesh.face_adjacency_angles
        mask = angles > EDGE_THRESHOLD_RAD
        if np.any(mask):
            sharp.append(mesh.face_adjacency_edges[mask])

    # Open boundary edges (edges referenced by only one face), if any.
    counts = np.bincount(mesh.edges_unique_inverse, minlength=len(edges_unique))
    boundary = edges_unique[counts == 1]
    if len(boundary) > 0:
        sharp.append(boundary)

    if not sharp:
        return np.empty((0, 2), dtype=np.int32)
    return np.vstack(sharp)


def _cut_faces(mesh, timber) -> np.ndarray:
    """Return, for each face of a timber's mesh, whether the joinery cut it: stock faces lie on the
    timber's bounding box in its own axes, as on the joints page."""
    position = np.array([float(v) for v in timber.get_bottom_position_global()])
    axes = np.array([[float(v) for v in timber.get_face_direction_global(face)]
                     for face in (TimberFace.RIGHT, TimberFace.FRONT, TimberFace.TOP)])
    local = (np.asarray(mesh.vertices) - position) @ axes.T
    corners = local[np.asarray(mesh.faces)]
    low, high = local.min(axis=0), local.max(axis=0)
    on_box = np.zeros(len(corners), dtype=bool)
    for bound in (low, high):
        on_box |= np.any(np.all(np.abs(corners - bound) < 1e-6, axis=1), axis=1)
    return ~on_box


def _merge_meshes(meshes, cut_flags=None) -> dict:
    """Merge a list of trimeshes into flat rounded-mm vertex, triangle, and edge index arrays.
    With `cut_flags` (per mesh, per face), stock faces come first and `s` counts their indices."""
    verts: list[float] = []
    faces: list[int] = []
    cut: list[int] = []
    edges: list[int] = []
    offset = 0
    for index, mesh in enumerate(meshes):
        if len(mesh.vertices) == 0 or len(mesh.faces) == 0:
            continue
        verts.extend(round(float(c) * 1000.0, 1) for p in mesh.vertices for c in p)
        flags = cut_flags[index] if cut_flags is not None else np.zeros(len(mesh.faces), dtype=bool)
        for tri, is_cut in zip(mesh.faces, flags):
            (cut if is_cut else faces).extend(int(i) + offset for i in tri)
        edge_pairs = _sharp_edge_pairs(mesh)
        if len(edge_pairs) > 0:
            edges.extend(int(i) + offset for pair in edge_pairs for i in pair)
        offset += len(mesh.vertices)
    merged = {"v": verts, "f": faces + cut, "e": edges}
    if cut_flags is not None:
        merged["s"] = len(faces)
    return merged


def _quaternion_rotate(q, points: np.ndarray) -> np.ndarray:
    x, y, z, w = q
    u = np.array([x, y, z])
    t = 2.0 * np.cross(u, points)
    return points + w * t + np.cross(u, t)


def _quaternion_multiply(a, b):
    return (
        a[3] * b[0] + a[0] * b[3] + a[1] * b[2] - a[2] * b[1],
        a[3] * b[1] - a[0] * b[2] + a[1] * b[3] + a[2] * b[0],
        a[3] * b[2] + a[0] * b[1] - a[1] * b[0] + a[2] * b[3],
        a[3] * b[3] - a[0] * b[0] - a[1] * b[1] - a[2] * b[2],
    )


def _exploded_moves(frame: Frame) -> dict:
    """Each member's full disassembly, by kumiki_id: (quaternion, shift, offset), as Kigumi's
    assembly-timeline.js works them out at the end of the timeline. A point p ends at
    rotate(quaternion, p) + shift + offset."""
    # A frame is only taken apart once it has an assembly plan; an empty one is proposed from its joints.
    solution = solve_frame_assembly(frame if frame.assembly is not None else frame.with_assembly_beta())
    if solution is None:
        raise RuntimeError(f"{frame.name}: no assembly to explode")
    if solution.failure is not None:
        print(f"  warning: {frame.name} disassembles only partway: {solution.failure.message}")
    moves: dict = {}
    for step in solution.steps:
        for movement in step.movements:
            q, shift, offset = moves.get(movement.member_key, ((0.0, 0.0, 0.0, 1.0), np.zeros(3), np.zeros(3)))
            direction = np.array([float(movement.direction[i, 0]) for i in range(3)])
            offset = offset + direction * float(movement.distance)
            rotation = movement.rotation
            if rotation is not None:
                axis = np.array([float(rotation.axis_direction[i, 0]) for i in range(3)])
                if np.linalg.norm(axis) > 0:
                    half = float(rotation.angle) / 2
                    turn = tuple(axis / np.linalg.norm(axis) * math.sin(half)) + (math.cos(half),)
                    pivot = np.array([float(rotation.axis_position[i, 0]) for i in range(3)])
                    shift = _quaternion_rotate(turn, (shift - pivot)[None, :])[0] + pivot
                    q = _quaternion_multiply(turn, q)
            moves[movement.member_key] = (q, shift, offset)
    return moves


def _spread(moves: dict, size: float) -> dict:
    """Each part's offset scaled to between EXPLODE_LEAST and EXPLODE_MOST of `size` (a joint's
    spread scale already in it)."""
    spread = {}
    for key, (q, shift, offset) in moves.items():
        length = float(np.linalg.norm(offset))
        if length > 1e-9:
            offset = offset / length * min(max(length, EXPLODE_LEAST * size), EXPLODE_MOST * size)
        spread[key] = (q, shift, offset)
    return spread


def _moved(mesh, move):
    if move is None:
        return mesh
    q, shift, offset = move
    mesh = mesh.copy()
    mesh.vertices = _quaternion_rotate(q, np.asarray(mesh.vertices)) + shift + offset
    return mesh


def export_frame(slug: str, builder, exploded=None) -> None:
    """Build a frame and write its pre-merged timbers and accessories to OUT_DIR/{slug}.json."""
    frame = builder()
    timbers = [(ct.timber.ticket.kumiki_id, _cut_timber_to_trimesh(ct, RenderMode.FULL_CUTS)) for ct in frame.cut_timbers]
    cut_flags = [_cut_faces(mesh, ct.timber) for (_, mesh), ct in zip(timbers, frame.cut_timbers)]
    accessories = [(acc.ticket.kumiki_id, _accessory_to_trimesh(acc)) for acc in frame.accessories]
    moves = {}
    if exploded:
        scale, adjust = exploded
        corners = np.vstack([mesh.bounds for _, mesh in timbers + accessories])
        size = float(np.max(corners.max(axis=0) - corners.min(axis=0)))
        moves = _spread(_exploded_moves(frame), size * scale)
        if adjust:
            moves = adjust(frame, moves, size)
    timber_meshes = [_moved(mesh, moves.get(key)) for key, mesh in timbers]
    accessory_meshes = [_moved(mesh, moves.get(key)) for key, mesh in accessories]
    if slug in TURNED:
        turn = trimesh.transformations.rotation_matrix(math.radians(TURNED[slug]), [0, 0, 1])
        for mesh in timber_meshes + accessory_meshes:
            mesh.apply_transform(turn)
    payload = {
        "t": _merge_meshes(timber_meshes, cut_flags),
        "a": _merge_meshes(accessory_meshes),
    }

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out_path = OUT_DIR / f"{slug}.json"
    raw = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    out_path.write_bytes(raw)
    gz_kb = len(gzip.compress(raw, compresslevel=9)) / 1024.0
    print(
        f"{slug:12s} -> {out_path.relative_to(ROOT)} "
        f"(timbers {len(payload['t']['f'])//3} tris / {len(payload['t']['e'])//2} edges, "
        f"acc {len(payload['a']['f'])//3} tris / {len(payload['a']['e'])//2} edges, "
        f"{len(raw)/1024:.1f} KB raw, {gz_kb:.1f} KB gzip)"
    )


def main() -> None:
    only = set(sys.argv[1:])
    for slug, builder, exploded in MODELS:
        if not only or slug in only:
            export_frame(slug, builder, exploded)


if __name__ == "__main__":
    main()
