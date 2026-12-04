#!/usr/bin/env python3
"""Export compact 3D mesh JSON files for the website's interactive hero viewer.

Run from the repository root with the project Python environment:
    .venv/bin/python website/scripts/export-preview-models.py
"""

from __future__ import annotations

import gzip
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT_DIR = ROOT / "website" / "public" / "models"
sys.path.insert(0, str(ROOT))

from kumiki.kigumi_at_home import RenderMode, _accessory_to_trimesh, _cut_timber_to_trimesh  # noqa: E402
from patterns.structures import dovetailed_sawhorse, learn_to_timber_frame_shed, tinyhouse120  # noqa: E402


MODELS = [
    ("shed", learn_to_timber_frame_shed.build_shed_frame),
    ("tinyhouse", tinyhouse120.example),
    ("sawhorse", dovetailed_sawhorse.dovetailed_sawhorse),
]


def _pack_mesh(mesh) -> dict:
    """Convert a trimesh into rounded millimetre vertex and index arrays."""
    verts = [round(float(coord) * 1000.0, 1) for point in mesh.vertices for coord in point]
    faces = [int(idx) for tri in mesh.faces for idx in tri]
    return {"v": verts, "f": faces}


def export_frame(slug: str, builder) -> None:
    """Build a frame and write its timbers and accessories to OUT_DIR/{slug}.json."""
    frame = builder()
    timbers = [_pack_mesh(_cut_timber_to_trimesh(ct, RenderMode.FULL_CUTS)) for ct in frame.cut_timbers]
    accessories = [_pack_mesh(_accessory_to_trimesh(acc)) for acc in frame.accessories]
    payload = {"timbers": timbers, "accessories": accessories}

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out_path = OUT_DIR / f"{slug}.json"
    raw = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    out_path.write_bytes(raw)
    gz_kb = len(gzip.compress(raw, compresslevel=9)) / 1024.0
    print(
        f"{slug:12s} -> {out_path.relative_to(ROOT)} "
        f"({len(timbers)} timbers, {len(accessories)} accessories, "
        f"{len(raw)/1024:.1f} KB raw, {gz_kb:.1f} KB gzip)"
    )


def main() -> None:
    for slug, builder in MODELS:
        export_frame(slug, builder)


if __name__ == "__main__":
    main()
