"""
Ready meshes whose faces coincide for a boolean.

The boolean engine cancels coincident faces only when they are exactly coplanar. Two faces that
lie in the same plane in the exact model can come out a few nanometres apart once meshed, and the
engine then leaves a sliver between them.

`snap_coordinates` makes nearly equal vertex coordinates equal, before every boolean. It lines up
faces square to the mesh's axes. Turn it off with `triangles.TRIANGLES_SNAP_COORDINATES`.

`detach_coplanar_cuts` handles faces at any angle, before a difference. Both its steps enlarge a cutter
only by space that is removed anyway, so base - cutters is the same solid:

- a cutter face lying in a face of the convex base is swept straight out past the base, when the
  whole cutter is behind that face;
- a cutter face lying against a face of a convex cutter is swept partway into that cutter.

Its plane tolerance decides which faces coincide; it never moves geometry by that amount.
Turn it off with `triangles.TRIANGLES_DETACH_COPLANAR_CUTS`.
"""

from __future__ import annotations

from typing import Optional, Sequence

import numpy as np
import trimesh

# Two faces coincide when their normals agree this closely...
_SAME_DIRECTION = 1.0 - 1e-9
# ...and their planes are this close (meters): the mesher's coordinate precision.
_PLANE_GAP = 1e-8
# A sweep into a neighbouring cutter goes this share of the way it could while staying inside.
_NEIGHBOUR_DEPTH_SHARE = 0.5


class _Body:
    """A mesh with its faces' planes, worked out once. Neither is changed after."""

    __slots__ = ("mesh", "normals", "offsets")

    def __init__(self, mesh: trimesh.Trimesh) -> None:
        self.mesh = mesh
        self.normals, self.offsets = _planes(mesh)


def snap_coordinates(meshes: Sequence[trimesh.Trimesh]) -> list[trimesh.Trimesh]:
    """Return copies of `meshes` in which vertex coordinates within `_PLANE_GAP` of each other, along
    x, y or z, are equal. Faces square to the axes that share a plane then share it exactly."""
    snapped = [mesh.copy() for mesh in meshes]
    if not snapped:
        return snapped
    vertices = np.vstack([mesh.vertices for mesh in snapped])
    for axis in range(3):
        order = np.argsort(vertices[:, axis], kind="stable")
        values = vertices[order, axis]
        starts = np.concatenate([[True], np.diff(values) > _PLANE_GAP])
        vertices[order, axis] = values[starts][np.cumsum(starts) - 1]
    ends = np.cumsum([len(mesh.vertices) for mesh in snapped])[:-1]
    for mesh, moved in zip(snapped, np.split(vertices, ends)):
        mesh.vertices = moved
    return snapped


def detach_coplanar_cuts(base: trimesh.Trimesh, cutters: Sequence[trimesh.Trimesh]) -> list[trimesh.Trimesh]:
    """Return cutters to subtract from `base` instead of `cutters`, with the same result.

    Leaves the cutters as they are unless `base` is convex; a cutter that is open is passed through
    unchanged.
    """
    if not _is_convex(base):
        return list(cutters)
    base_body = _Body(base)
    whole = [_Body(cutter) for cutter in cutters]
    if not _any_coincide(base_body, whole):
        return list(cutters)
    reach = _diagonal(base) + max((_diagonal(cutter) for cutter in cutters if len(cutter.faces)), default=0.0)
    bodies = [body for cutter in whole for body in _bodies(cutter)]
    convex = [_is_convex(body.mesh, body) for body in bodies]
    # Into neighbours first: a body swept out past the base no longer fits inside its neighbours.
    bodies = _sweep_into_neighbours(bodies, convex)
    return [_sweep_out_of(base_body, body, reach).mesh if is_convex or _is_solid(body.mesh) else body.mesh
            for body, is_convex in zip(bodies, convex)]


def _any_coincide(base: _Body, cutters: Sequence[_Body]) -> bool:
    """Return whether any cutter face lies in a face of `base`, or against a face of another cutter."""
    cutters = [cutter for cutter in cutters if len(cutter.offsets)]
    if not cutters:
        return False
    normals = np.concatenate([cutter.normals for cutter in cutters])
    offsets = np.concatenate([cutter.offsets for cutter in cutters])
    if ((normals @ base.normals.T > _SAME_DIRECTION)
            & (np.abs(offsets[:, None] - base.offsets[None, :]) < _PLANE_GAP)).any():
        return True
    if len(cutters) == 1:
        return False
    # Faces back to back. A cutter's own are compared too: a match there only costs the full pass.
    return bool(((normals @ normals.T < -_SAME_DIRECTION)
                 & (np.abs(offsets[:, None] + offsets[None, :]) < _PLANE_GAP)).any())


def _bodies(cutter: _Body) -> list[_Body]:
    """Return a closed cutter's separate bodies, or the cutter itself if any is open or flat."""
    mesh = cutter.mesh
    if len(mesh.faces) == 0 or not mesh.is_watertight or _is_one_body(mesh):
        return [cutter]
    parts = mesh.split(only_watertight=False)
    if len(parts) > 1 and all(part.is_watertight and _volume(part) > 0 for part in parts):
        return [_Body(part) for part in parts]
    return [cutter]


def _is_one_body(mesh: trimesh.Trimesh) -> bool:
    """Return whether every face of `mesh` is joined to every other through shared edges."""
    first, second = np.asarray(mesh.face_adjacency).T
    labels = np.arange(len(mesh.faces))
    while True:
        lowest = np.minimum(labels[first], labels[second])
        spread = labels.copy()
        np.minimum.at(spread, first, lowest)
        np.minimum.at(spread, second, lowest)
        spread = spread[spread]
        if (spread == labels).all():
            return not labels.any()
        labels = spread


def _sweep_out_of(base: _Body, cutter: _Body, reach: float) -> _Body:
    """Sweep each face of closed `cutter` that lies in a face of convex `base` out by `reach`.

    Only a face the whole cutter is behind, so the swept part cannot run into the rest of it. Every
    face of a convex cutter is one.
    """
    for _ in range(len(base.mesh.faces) + 1):
        normals, offsets = cutter.normals, cutter.offsets
        on_base = np.flatnonzero(
            ((normals @ base.normals.T > _SAME_DIRECTION)
             & (np.abs(offsets[:, None] - base.offsets[None, :]) < _PLANE_GAP)).any(axis=1))
        vertices = cutter.mesh.vertices
        face = next((int(face) for face in on_base
                     if (vertices @ normals[face] - offsets[face] <= _PLANE_GAP).all()), None)
        if face is None:
            break
        cutter = _Body(_sweep(cutter.mesh, _patch(normals, offsets, face), normals[face], reach))
    return cutter


def _sweep_into_neighbours(bodies: list[_Body], convex: list[bool]) -> list[_Body]:
    """Sweep each face of a body lying against a convex body partway into it.

    A body that is not convex is swept only into a neighbour it touches without overlapping, so the
    swept part cannot run into the rest of it.
    """
    closed = [bool(body.mesh.is_watertight) for body in bodies]
    for i in range(len(bodies)):
        for j in range(len(bodies)):
            if i == j or not convex[j] or not closed[i]:
                continue
            other = bodies[j]
            for _ in range(len(other.mesh.faces) + 1):
                normals, offsets = bodies[i].normals, bodies[i].offsets
                touching = ((normals @ other.normals.T < -_SAME_DIRECTION)
                            & (np.abs(offsets[:, None] + other.offsets[None, :]) < _PLANE_GAP)).any(axis=1)
                swept = False
                for face in np.flatnonzero(touching):
                    patch = _patch(normals, offsets, int(face))
                    mesh = bodies[i].mesh
                    points = mesh.vertices[np.unique(mesh.faces[patch])]
                    depth = _NEIGHBOUR_DEPTH_SHARE * _depth_inside(points, normals[face], other)
                    if depth > 1e3 * _PLANE_GAP and (convex[i] or not _overlap(mesh, other.mesh)):
                        bodies[i] = _Body(_sweep(mesh, patch, normals[face], depth))
                        closed[i] = bool(bodies[i].mesh.is_watertight)
                        swept = True
                        break
                if not swept:
                    break
    return bodies


def _overlap(first: trimesh.Trimesh, second: trimesh.Trimesh) -> bool:
    """Return whether two closed meshes share any volume."""
    # Not trimesh.boolean: it needs more of manifold3d than the web build has.
    from manifold3d import Manifold, Mesh64, OpType

    solids = [Manifold(Mesh64(vert_properties=np.array(mesh.vertices, dtype=np.float64).reshape(-1, 3),
                              tri_verts=np.array(mesh.faces, dtype=np.uint64).reshape(-1, 3)))
              for mesh in (first, second)]
    found = Manifold.batch_boolean(solids, OpType.Intersect).to_mesh64()
    faces = np.asarray(found.tri_verts, dtype=np.int64).reshape(-1, 3)
    if len(faces) == 0:
        return False
    shared = trimesh.Trimesh(np.asarray(found.vert_properties, dtype=float)[:, :3], faces, process=False)
    return abs(_volume(shared)) > 1e-9 * min(_volume(first), _volume(second))


def _depth_inside(points: np.ndarray, direction: np.ndarray, body: _Body) -> float:
    """Return how far `points` can all move along `direction` and stay in convex `body`.

    Returns 0 when a point starts outside it.
    """
    normals, offsets = body.normals, body.offsets
    outside = points @ normals.T - offsets
    if (outside > _PLANE_GAP).any():
        return 0.0
    rate = normals @ direction
    ahead = rate > 1e-12
    if not ahead.any():
        return 0.0
    return float(np.min(-outside[:, ahead] / rate[ahead]))


def _sweep(mesh: trimesh.Trimesh, patch: np.ndarray, direction: np.ndarray, distance: float) -> trimesh.Trimesh:
    """Return `mesh` with the planar faces `patch` swept along `direction` by `distance`.

    `direction` must be the patch's outward unit normal.
    """
    faces = mesh.faces[patch]
    edges = np.concatenate([faces[:, [0, 1]], faces[:, [1, 2]], faces[:, [2, 0]]])
    _, inverse, counts = np.unique(np.sort(edges, axis=1), axis=0, return_inverse=True, return_counts=True)
    rim = edges[counts[inverse.ravel()] == 1]
    used = np.unique(faces)
    moved = np.full(len(mesh.vertices), -1, dtype=np.int64)
    moved[used] = len(mesh.vertices) + np.arange(len(used))
    walls = np.concatenate([
        np.stack([rim[:, 0], rim[:, 1], moved[rim[:, 1]]], axis=1),
        np.stack([rim[:, 0], moved[rim[:, 1]], moved[rim[:, 0]]], axis=1),
    ])
    kept = np.delete(mesh.faces, patch, axis=0)
    swept = trimesh.Trimesh(
        vertices=np.vstack([mesh.vertices, mesh.vertices[used] + direction * distance]),
        faces=np.concatenate([kept, walls, moved[faces]]),
        process=False,
    )
    swept.fix_normals(multibody=False)
    return swept


def _patch(normals: np.ndarray, offsets: np.ndarray, face: int) -> np.ndarray:
    """Return the faces in the same plane as `face`, facing the same way."""
    return np.flatnonzero((normals @ normals[face] > _SAME_DIRECTION) & (np.abs(offsets - offsets[face]) < _PLANE_GAP))


def _planes(mesh: trimesh.Trimesh) -> tuple[np.ndarray, np.ndarray]:
    """Return each face's unit normal and plane offset (normal · point)."""
    normals = mesh.face_normals
    return normals, np.einsum("ij,ij->i", normals, mesh.triangles_center)


def _is_convex(mesh: trimesh.Trimesh, body: Optional[_Body] = None) -> bool:
    """Return whether a closed mesh has every vertex behind every face's plane. `body` is `mesh` with its planes."""
    if len(mesh.faces) == 0 or not mesh.is_watertight or _volume(mesh) <= 0:
        return False
    normals, offsets = (body.normals, body.offsets) if body is not None else _planes(mesh)
    return bool((mesh.vertices @ normals.T - offsets <= _PLANE_GAP).all())


def _is_solid(mesh: trimesh.Trimesh) -> bool:
    """Return whether a mesh is closed and has volume."""
    return len(mesh.faces) > 0 and bool(mesh.is_watertight) and _volume(mesh) > 0


def _volume(mesh: trimesh.Trimesh) -> float:
    """Return a closed mesh's signed volume; 0 for a flat one."""
    triangles = mesh.triangles
    return float(np.einsum("ij,ij->i", triangles[:, 0], np.cross(triangles[:, 1], triangles[:, 2])).sum() / 6.0)


def _diagonal(mesh: trimesh.Trimesh) -> float:
    low, high = np.asarray(mesh.bounds, dtype=float)
    return float(np.linalg.norm(high - low))
