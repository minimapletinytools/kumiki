#!/usr/bin/env python3
"""Export pre-merged 3D mesh + sharp-edge JSON files for the website hero viewer.

Each model merges all timbers into one indexed mesh (`t`) and all accessories
into another (`a`), with sharp dihedral edges (`e`) precomputed so the browser
does zero per-member edge extraction and renders every frame in <= 4 draw calls.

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

ROOT = Path(__file__).resolve().parents[2]
OUT_DIR = ROOT / "website" / "public" / "models"
sys.path.insert(0, str(ROOT))

from kumiki.kigumi_at_home import RenderMode, _accessory_to_trimesh, _cut_timber_to_trimesh  # noqa: E402
from patterns.structures import dovetailed_sawhorse, learn_to_timber_frame_shed, tinyhouse120  # noqa: E402


MODELS = [
    ("shed", learn_to_timber_frame_shed.learn_to_timber_frame_shed),
    ("tinyhouse", tinyhouse120.example),
    ("sawhorse", dovetailed_sawhorse.dovetailed_sawhorse),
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


def _merge_meshes(meshes) -> dict:
    """Merge a list of trimeshes into flat rounded-mm vertex, triangle, and edge index arrays."""
    verts: list[float] = []
    faces: list[int] = []
    edges: list[int] = []
    offset = 0
    for mesh in meshes:
        if len(mesh.vertices) == 0 or len(mesh.faces) == 0:
            continue
        verts.extend(round(float(c) * 1000.0, 1) for p in mesh.vertices for c in p)
        faces.extend(int(i) + offset for tri in mesh.faces for i in tri)
        edge_pairs = _sharp_edge_pairs(mesh)
        if len(edge_pairs) > 0:
            edges.extend(int(i) + offset for pair in edge_pairs for i in pair)
        offset += len(mesh.vertices)
    return {"v": verts, "f": faces, "e": edges}


def export_frame(slug: str, builder) -> None:
    """Build a frame and write its pre-merged timbers and accessories to OUT_DIR/{slug}.json."""
    frame = builder()
    timber_meshes = [_cut_timber_to_trimesh(ct, RenderMode.FULL_CUTS) for ct in frame.cut_timbers]
    accessory_meshes = [_accessory_to_trimesh(acc) for acc in frame.accessories]
    payload = {
        "t": _merge_meshes(timber_meshes),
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
    for slug, builder in MODELS:
        export_frame(slug, builder)


if __name__ == "__main__":
    main()
