"""No pattern's timbers mesh with a zero-thickness skin: two faces back to back with nothing between."""

import importlib.util
from pathlib import Path

import numpy as np
import pytest
from manifold3d import CrossSection, FillRule

from kumiki.csg import triangles
from kumiki.frame_decorators import module_patterns

PATTERNS = Path(__file__).resolve().parent.parent / "patterns"
SOURCES = sorted(str(path.relative_to(PATTERNS)) for path in PATTERNS.rglob("*.py") if not path.name.startswith("_"))
# Skins are looked for between faces closer than this, in meters.
GAP = 1e-6
# Overlaps smaller than this, in square millimeters, are rounding along edges.
LEAST_AREA = 0.5


def _skin_area(mesh) -> float:
    """Return the area, in square millimeters, over which faces lie back to back within GAP, however close."""
    kept = mesh.area_faces > 1e-12
    normals, corners = mesh.face_normals[kept], mesh.triangles[kept]
    offsets = np.einsum("ij,ij->i", normals, corners.mean(axis=1))
    left = np.ones(len(normals), dtype=bool)
    total = 0.0
    for i in range(len(normals)):
        if not left[i]:
            continue
        facing = normals @ normals[i]
        same = (facing > 1 - 1e-9) & (np.abs(offsets - offsets[i]) < GAP)
        against = (facing < -1 + 1e-9) & (np.abs(offsets + offsets[i]) < GAP)
        left &= ~same
        if not against.any():
            continue
        left &= ~against
        across = np.cross(normals[i], np.eye(3)[np.argmin(np.abs(normals[i]))])
        across /= np.linalg.norm(across)
        axes = np.stack([across, np.cross(normals[i], across)], axis=1)
        front = CrossSection(list(corners[same] @ axes * 1000), FillRule.NonZero)
        back = CrossSection(list(corners[against][:, ::-1] @ axes * 1000), FillRule.NonZero)
        total += (front ^ back).area()
    return total


def _skins(source: str) -> dict:
    """Return the skin area of each timber that has one, by (pattern, timber)."""
    spec = importlib.util.spec_from_file_location("skins_" + Path(source).stem, PATTERNS / source)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    found = {}
    for pattern in module_patterns(module)[0]:
        for cut in getattr(pattern.raise_at(), "cut_timbers", ()):
            mesh = triangles.triangulate_cutcsg(cut.render_timber_with_cuts_csg_local()).mesh
            area = _skin_area(mesh)
            if area > LEAST_AREA:
                found[pattern.path, cut.timber.ticket.path] = area
    return found


@pytest.mark.parametrize("source", SOURCES)
def test_no_pattern_has_a_skin(source):
    assert _skins(source) == {}


def test_a_skin_is_found_when_coordinates_are_not_snapped(monkeypatch):
    monkeypatch.setattr(triangles, "TRIANGLES_SNAP_COORDINATES", False)
    assert _skins("splice/diagonal_keyed_splice_joint_patterns.py")
