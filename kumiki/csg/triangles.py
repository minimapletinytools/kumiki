"""
Triangle meshing and raw raycasting for CutCSG.

This module is the float-boundary adapter between the exact symbolic CutCSG
model and trimesh. All SymPy-to-float conversion happens here.
"""

from __future__ import annotations

from contextvars import ContextVar
from dataclasses import dataclass, replace
from typing import Iterable, Optional, Sequence, Tuple, Union

import numpy as np
import trimesh


from .cutcsg import (
    ConvexPolygonExtrusion,
    ConvexPolygonSimpleLoft,
    CutCSG,
    Cylinder,
    EmptyCSG,
    Difference,
    HalfSpace,
    Intersection,
    RectangularPrism,
    SolidUnion,
)
from .pathcsg import PathExtrusion, decompose_path_into_convex_pieces
from .meshcsg import TriangleSolid
from .coplanar_cuts import detach_coplanar_cuts
from ..rule import Matrix, Numeric, Transform, V2, V3
from ..user_warnings import warn_user


TRIANGLES_FLOAT_DIGITS = 8
# Before a difference, move cutter faces off the faces they coincide with (see coplanar_cuts).
TRIANGLES_DETACH_COPLANAR_CUTS = True
# Mesh a timber left open at an end only as far as its end cut needs (see _end_at_end_cuts).
TRIANGLES_END_OPEN_BASE_AT_END_CUTS = True
# A half space or open-ended prism is meshed as a box sized to the solid it cuts (see _Reach):
# manifold's tolerance grows with a solid's size, so one big box loses fine cuts.
# This size is only for one meshed with nothing to cut.
TRIANGLES_PRISM_INFINITE_EXTENT = 100.0
TRIANGLES_HALF_SPACE_INFINITE_EXTENT = 100.0
# How far past the solid's bounding sphere a sized box reaches, as a share of its radius, plus a floor.
TRIANGLES_REACH_MARGIN = 1.0
TRIANGLES_REACH_MIN = 0.01
TRIANGLES_CYLINDER_SECTIONS = 32
TRIANGLES_RAY_EPSILON = 1e-8
TRIANGLES_TINY_COMPONENT_VOLUME_RATIO = 1e-4
TRIANGLES_TINY_COMPONENT_MIN_ABS_VOLUME = 1e-10
# Chord-sagitta tolerance (meters) used to tessellate PathExtrusion arcs into
# straight mesh segments -- see pathcsg.Path.tessellate.
TRIANGLES_PATH_TESSELLATION_TOLERANCE = 0.0005


Float3 = Tuple[float, float, float]


@dataclass(frozen=True)
class _Reach:
    """The sphere an unbounded solid must cover: the solid it cuts, plus a margin."""
    center: np.ndarray
    radius: float


_REACH: ContextVar[Optional[_Reach]] = ContextVar("kumiki_triangles_reach", default=None)


def _reach_of(mesh: trimesh.Trimesh) -> Optional[_Reach]:
    if len(mesh.vertices) == 0:
        return None
    low, high = np.asarray(mesh.bounds, dtype=float)
    radius = float(np.linalg.norm(high - low)) / 2.0
    return _Reach(center=(low + high) / 2.0, radius=radius * (1.0 + TRIANGLES_REACH_MARGIN) + TRIANGLES_REACH_MIN)


def _within(reach: Optional[_Reach], mesh_fn, *args):
    """Mesh with infinite solids sized to `reach` (or to the enclosing one, if None)."""
    if reach is None:
        return mesh_fn(*args)
    token = _REACH.set(reach)
    try:
        return mesh_fn(*args)
    finally:
        _REACH.reset(token)


def _is_bounded(csg: CutCSG) -> bool:
    """Whether a solid is finite, so its mesh does not depend on the reach."""
    if isinstance(csg, HalfSpace):
        return False
    if isinstance(csg, (RectangularPrism, Cylinder, ConvexPolygonExtrusion, PathExtrusion)):
        return csg.start_distance is not None and csg.end_distance is not None
    if isinstance(csg, Difference):
        return _is_bounded(csg.base)
    if isinstance(csg, Intersection):
        return _is_bounded(csg.left) or _is_bounded(csg.right)
    if isinstance(csg, SolidUnion):
        return all(_is_bounded(child) for child in csg.children)
    return True


@dataclass(frozen=True)
class TriangleMesh:
    mesh: trimesh.Trimesh
    face_sources: Optional[Tuple[str, ...]] = None

    @property
    def vertices(self) -> np.ndarray:
        return self.mesh.vertices

    @property
    def faces(self) -> np.ndarray:
        return self.mesh.faces

    @property
    def face_normals(self) -> np.ndarray:
        return self.mesh.face_normals


@dataclass(frozen=True)
class RaycastHit:
    position: Float3
    normal: Float3
    distance: float
    face_index: int
    triangle: Tuple[Float3, Float3, Float3]


# TODO DELETE ME
MeshableTarget = Union[TriangleMesh, CutCSG]


def triangulate_cutcsg(csg: CutCSG) -> TriangleMesh:
    return _triangulate_with_label(csg, label=type(csg).__name__)


def mesh_cutcsg(csg: CutCSG) -> TriangleMesh:
    return triangulate_cutcsg(csg)


# TODO raycast on TriangleMesh only
def raw_raycast_first(target: MeshableTarget, origin: V3, direction: V3) -> Optional[RaycastHit]:
    hits = raw_raycast_all(target, origin, direction)
    if not hits:
        return None
    return hits[0]


# TODO raycast on TriangleMesh only
def raw_raycast_all(target: MeshableTarget, origin: V3, direction: V3) -> list[RaycastHit]:
    triangle_mesh = target if isinstance(target, TriangleMesh) else triangulate_cutcsg(target)
    mesh = triangle_mesh.mesh

    origin_array = _vector3_to_numpy(origin)
    direction_array = _vector3_to_numpy(direction)
    direction_norm = np.linalg.norm(direction_array)
    if direction_norm <= TRIANGLES_RAY_EPSILON:
        raise ValueError("Ray direction must be non-zero")
    direction_unit = direction_array / direction_norm

    triangles = np.asarray(mesh.triangles, dtype=float)
    normals = np.asarray(mesh.face_normals, dtype=float)

    hits: list[RaycastHit] = []
    for face_index, triangle in enumerate(triangles):
        hit = _ray_intersect_triangle(origin_array, direction_unit, triangle)
        if hit is None:
            continue
        distance, position = hit
        hits.append(
            RaycastHit(
                position=_tuple3(position),
                normal=_tuple3(normals[face_index]),
                distance=round(float(distance), TRIANGLES_FLOAT_DIGITS),
                face_index=face_index,
                triangle=(
                    _tuple3(triangle[0]),
                    _tuple3(triangle[1]),
                    _tuple3(triangle[2]),
                ),
            )
        )

    hits.sort(key=lambda item: item.distance)
    return hits


def _triangulate_with_label(csg: CutCSG, label: str) -> TriangleMesh:
    if isinstance(csg, TriangleSolid):
        return TriangleMesh(mesh=csg.mesh.copy())
    if isinstance(csg, EmptyCSG):
        mesh = trimesh.Trimesh(vertices=np.empty((0, 3)), faces=np.empty((0, 3), dtype=np.int64))
        return TriangleMesh(mesh=mesh, face_sources=tuple())
    if isinstance(csg, RectangularPrism):
        mesh = _mesh_rectangular_prism(csg)
        return TriangleMesh(mesh=mesh, face_sources=tuple(label for _ in range(len(mesh.faces))))
    if isinstance(csg, Cylinder):
        mesh = _mesh_cylinder(csg)
        return TriangleMesh(mesh=mesh, face_sources=tuple(label for _ in range(len(mesh.faces))))
    if isinstance(csg, ConvexPolygonExtrusion):
        mesh = _mesh_convex_polygon_extrusion(csg)
        return TriangleMesh(mesh=mesh, face_sources=tuple(label for _ in range(len(mesh.faces))))
    if isinstance(csg, PathExtrusion):
        mesh = _mesh_path_extrusion(csg)
        return TriangleMesh(mesh=mesh, face_sources=tuple(label for _ in range(len(mesh.faces))))
    if isinstance(csg, ConvexPolygonSimpleLoft):
        mesh = _mesh_convex_polygon_loft(csg)
        return TriangleMesh(mesh=mesh, face_sources=tuple(label for _ in range(len(mesh.faces))))
    if isinstance(csg, HalfSpace):
        mesh = _mesh_half_space(csg)
        return TriangleMesh(mesh=mesh, face_sources=tuple(label for _ in range(len(mesh.faces))))
    if isinstance(csg, SolidUnion):
        return _mesh_union(csg)
    if isinstance(csg, Difference):
        return _mesh_difference(csg)
    if isinstance(csg, Intersection):
        return _mesh_intersection(csg)
    raise TypeError(f"Unsupported CutCSG type for triangulation: {type(csg).__name__}")


def _mesh_union(csg: SolidUnion) -> TriangleMesh:
    child_meshes = [
        triangulate_cutcsg(child).mesh
        for child in csg.children
        if not isinstance(child, EmptyCSG)
    ]
    result_mesh = _run_boolean("union", child_meshes)
    return TriangleMesh(mesh=result_mesh)


def _collect_subtract_meshes(node: CutCSG, out: list) -> None:
    """Recursively expand SolidUnion nodes into individual subtract meshes.

    Subtracting a union is equivalent to subtracting each member separately:
    X - union(A, B) == X - A - B.  Expanding the union avoids computing a
    potentially non-watertight intermediate union mesh (which breaks manifold
    boolean operations) and lets the manifold engine handle all operands in a
    single pass.
    """
    if isinstance(node, EmptyCSG):
        return
    if isinstance(node, SolidUnion):
        for child in node.children:
            _collect_subtract_meshes(child, out)
    else:
        out.append(triangulate_cutcsg(node).mesh)


def _mesh_difference(csg: Difference) -> TriangleMesh:
    if isinstance(csg.base, EmptyCSG):
        empty = trimesh.Trimesh(
            vertices=np.empty((0, 3)), faces=np.empty((0, 3), dtype=np.int64)
        )
        return TriangleMesh(mesh=empty, face_sources=tuple())
    base_csg = csg.base
    if TRIANGLES_END_OPEN_BASE_AT_END_CUTS and isinstance(base_csg, RectangularPrism):
        base_csg = _end_at_end_cuts(base_csg, csg.subtract)
    base = triangulate_cutcsg(base_csg).mesh
    return _within(_reach_of(base), _mesh_difference_cuts, csg, base)


def _end_at_end_cuts(prism: RectangularPrism, cuts: Sequence[CutCSG]) -> RectangularPrism:
    """Return `prism` with each open end closed past the half space in `cuts` that removes it.

    Ad hoc fix for one issue: a timber with an end cut is modelled running to infinity at that end,
    so without this its mesh is 100 m long, every cutter is sized to match, and the booleans lose
    precision at that scale. A better fix would bound the timber in the model itself.
    Nothing past the end cut survives, so the closed prism leaves the same solid. Ends with no
    such half space stay open.
    """
    if prism.start_distance is not None and prism.end_distance is not None:
        return prism
    matrix = _transform_to_numpy(prism.transform)
    origin, axis = matrix[:3, 3], matrix[:3, 2]
    half_x, half_y = _numeric_to_float(prism.size[0]) / 2.0, _numeric_to_float(prism.size[1]) / 2.0
    edges = [origin + sx * half_x * matrix[:3, 0] + sy * half_y * matrix[:3, 1]
             for sx in (-1, 1) for sy in (-1, 1)]
    # The cap sits this far past the end cut, so it never touches the cut plane.
    clearance = float(np.hypot(half_x, half_y))
    top: Optional[float] = None
    bottom: Optional[float] = None
    for cut in _half_spaces(cuts):
        normal = _vector3_to_numpy(cut.normal)
        rate = float(normal @ axis)
        if abs(rate) <= TRIANGLES_RAY_EPSILON:
            continue
        # Where the cut plane crosses each long edge, as a distance along the axis.
        crossings = [(_numeric_to_float(cut.offset) - float(normal @ point)) / rate for point in edges]
        if rate > 0:
            top = min(top, max(crossings)) if top is not None else max(crossings)
        else:
            bottom = max(bottom, min(crossings)) if bottom is not None else min(crossings)
    start, end = prism.start_distance, prism.end_distance
    if start is None and bottom is not None and (end is None or bottom < _numeric_to_float(end)):
        start = bottom - clearance
    if end is None and top is not None and (start is None or top > _numeric_to_float(start)):
        end = top + clearance
    if start is prism.start_distance and end is prism.end_distance:
        return prism
    return replace(prism, start_distance=start, end_distance=end)


def _half_spaces(cuts: Sequence[CutCSG]) -> Iterable[HalfSpace]:
    """Yield the half spaces in `cuts`, looking inside unions."""
    for cut in cuts:
        if isinstance(cut, HalfSpace):
            yield cut
        elif isinstance(cut, SolidUnion):
            yield from _half_spaces(cut.children)


def _mesh_difference_cuts(csg: Difference, base: trimesh.Trimesh) -> TriangleMesh:
    meshes = [base]
    for child in csg.subtract:
        # Flattening a SolidUnion into its individual members (rather than
        # unioning them first) is normally the safer, cheaper path -- see
        # _collect_subtract_meshes. But occasionally one flattened member
        # triangulates to a non-watertight mesh on its own (e.g. a scribe-relief
        # Intersection whose clipping plane lands exactly coincident with an
        # internal seam of one of its operands -- a known weak spot for the
        # underlying mesh boolean engine), and handing that directly to a
        # multi-body difference silently corrupts the *entire* result instead
        # of just that member. When that happens, fall back to unioning this
        # child into a single mesh first: the non-watertight piece is typically
        # redundant with a sibling in the same union (e.g. fully enclosed by an
        # adjacent shoulder half-space), so the union naturally absorbs/heals it.
        flattened: list = []
        _collect_subtract_meshes(child, flattened)
        if all(m.is_watertight for m in flattened if len(m.vertices) > 0):
            meshes.extend(flattened)
        else:
            meshes.append(triangulate_cutcsg(child).mesh)
    if TRIANGLES_DETACH_COPLANAR_CUTS:
        meshes = [base, *detach_coplanar_cuts(base, meshes[1:])]
    result_mesh = _run_boolean("difference", meshes)
    return TriangleMesh(mesh=result_mesh)


def _mesh_intersection(csg: Intersection) -> TriangleMesh:
    if isinstance(csg.left, EmptyCSG) or isinstance(csg.right, EmptyCSG):
        empty = trimesh.Trimesh(
            vertices=np.empty((0, 3)), faces=np.empty((0, 3), dtype=np.int64)
        )
        return TriangleMesh(mesh=empty, face_sources=tuple())
    # A bounded side is meshed first, and the other sized to it.
    sides = [csg.left, csg.right]
    order = sorted(range(2), key=lambda index: not _is_bounded(sides[index]))
    meshes: list = [None, None]
    meshes[order[0]] = triangulate_cutcsg(sides[order[0]]).mesh
    reach = _reach_of(meshes[order[0]]) if _is_bounded(sides[order[0]]) else None
    meshes[order[1]] = _within(reach, lambda: triangulate_cutcsg(sides[order[1]]).mesh)
    result_mesh = _run_boolean("intersection", meshes)
    return TriangleMesh(mesh=result_mesh)


def _run_boolean(operation: str, meshes: Sequence[trimesh.Trimesh]) -> trimesh.Trimesh:
    # Filter out empty meshes (those with no vertices)
    non_empty_meshes = [mesh for mesh in meshes if len(mesh.vertices) > 0]

    # An empty operand forces the whole result empty for intersection (A ∩ ∅ = ∅),
    # and for difference when the *base* (meshes[0]) is the empty one (∅ − X = ∅).
    if len(non_empty_meshes) < len(meshes):
        if operation == "intersection":
            return trimesh.Trimesh(vertices=np.empty((0, 3)), faces=np.empty((0, 3), dtype=np.int64))
        if operation == "difference" and len(meshes) > 0 and len(meshes[0].vertices) == 0:
            return trimesh.Trimesh(vertices=np.empty((0, 3)), faces=np.empty((0, 3), dtype=np.int64))

    if len(non_empty_meshes) == 0:
        # All meshes are empty, return an empty mesh
        warn_user(f"Every mesh in a boolean {operation} is empty, so the result is empty")
        return trimesh.Trimesh(vertices=np.empty((0, 3)), faces=np.empty((0, 3), dtype=np.int64))
    
    if len(non_empty_meshes) == 1:
        # Only one non-empty mesh, return it directly
        return _operand(non_empty_meshes[0])

    copied_meshes = [_operand(mesh) for mesh in non_empty_meshes]
    try:
        result = _manifold_boolean(operation, copied_meshes)
    except BaseException as exc:
        raise RuntimeError(f"manifold boolean {operation} failed: {exc}") from exc
    return _finalize_mesh(result)


def _manifold_boolean(operation: str, meshes: Sequence[trimesh.Trimesh]) -> trimesh.Trimesh:
    """Run a boolean in manifold3d at float64.

    Not trimesh.boolean: it hands manifold float32, and manifold's tolerance scales with a solid's
    size, so a half space's kilometre-wide box gets a millimetre tolerance and loses fine cuts.
    """
    from manifold3d import Manifold, Mesh64, OpType

    # Plain writable copies: manifold takes nothing else.
    solids = [Manifold(Mesh64(vert_properties=np.array(mesh.vertices, dtype=np.float64),
                              tri_verts=np.array(mesh.faces, dtype=np.uint64)))
              for mesh in meshes]
    if operation == "union":
        solid = Manifold.batch_boolean(solids, OpType.Add)
    elif operation == "difference":
        # One cut at a time, each worked out before the next: a batch (or a lazily built chain, which
        # manifold flattens into one) has lost or overcut cuts (dovetailed sawhorse legs).
        solid = solids[0]
        for cut in solids[1:]:
            solid = solid - cut
            solid.status()
    elif operation == "intersection":
        solid = Manifold.batch_boolean(solids, OpType.Intersect)
    else:
        raise ValueError(f"Unsupported boolean operation: {operation}")
    out = solid.to_mesh64()
    return trimesh.Trimesh(vertices=np.asarray(out.vert_properties)[:, :3],
                           faces=np.asarray(out.tri_verts, dtype=np.int64), process=False)


def _mesh_rectangular_prism(prism: RectangularPrism) -> trimesh.Trimesh:
    start_distance, end_distance = _finite_extent_pair(prism.start_distance, prism.end_distance, *_axis_of(prism.transform))
    length = end_distance - start_distance
    if length <= 0:
        size_x = _numeric_to_float(prism.size[0])
        size_y = _numeric_to_float(prism.size[1])
        warn_user(f"Skipping a RectangularPrism of length {length * 1000:.1f} mm "
                  f"(size {size_x * 1000:.1f} x {size_y * 1000:.1f} mm, from {start_distance} to {end_distance})")
        # Return an empty mesh instead of raising an exception
        # This allows the rest of the CSG tree to be processed correctly
        return trimesh.Trimesh(vertices=np.empty((0, 3)), faces=np.empty((0, 3), dtype=np.int64))

    extents = [
        _numeric_to_float(prism.size[0]),
        _numeric_to_float(prism.size[1]),
        1.0,
    ]
    # Cap coordinates are the declared ends, not reconstructed from a midpoint.
    return _box(extents[0], extents[1], start_distance, end_distance, _transform_to_numpy(prism.transform))


_UNIT_BOX: Optional[trimesh.Trimesh] = None


def _box(size_x: float, size_y: float, low: float, high: float, transform: np.ndarray) -> trimesh.Trimesh:
    """Return a box `size_x` by `size_y` about z, from z = `low` to `high`, placed by `transform` (4x4)."""
    global _UNIT_BOX
    if _UNIT_BOX is None:
        _UNIT_BOX = trimesh.creation.box(extents=[1.0, 1.0, 1.0])
    vertices = np.asarray(_UNIT_BOX.vertices) * [size_x, size_y, 1.0]
    vertices[:, 2] = np.where(vertices[:, 2] < 0, low, high)
    mesh = trimesh.Trimesh(vertices=trimesh.transform_points(vertices, transform),
                           faces=np.array(_UNIT_BOX.faces), process=False)
    if np.linalg.det(transform[:3, :3]) < 0:
        mesh.invert()
    return _finalize_mesh(mesh)


def _mesh_cylinder(cylinder: Cylinder) -> trimesh.Trimesh:
    start_distance, end_distance = _finite_extent_pair(cylinder.start_distance, cylinder.end_distance,
                                                       _vector3_to_numpy(cylinder.position),
                                                       _normalize_vector(_vector3_to_numpy(cylinder.axis_direction)))
    height = end_distance - start_distance
    if height <= 0:
        radius = _numeric_to_float(cylinder.radius)
        warn_user(f"Skipping a Cylinder of height {height * 1000:.1f} mm "
                  f"(radius {radius * 1000:.1f} mm, from {start_distance} to {end_distance})")
        # Return an empty mesh instead of raising an exception
        # This allows the rest of the CSG tree to be processed correctly
        return trimesh.Trimesh(vertices=np.empty((0, 3)), faces=np.empty((0, 3), dtype=np.int64))

    mesh = trimesh.creation.cylinder(
        radius=_numeric_to_float(cylinder.radius),
        height=height,
        sections=TRIANGLES_CYLINDER_SECTIONS,
    )

    axis = _normalize_vector(_vector3_to_numpy(cylinder.axis_direction))
    center = _vector3_to_numpy(cylinder.position) + axis * ((start_distance + end_distance) / 2.0)
    transform = np.eye(4)
    transform[:3, :3] = _basis_from_z_axis(axis)
    transform[:3, 3] = center
    mesh.apply_transform(transform)
    return _finalize_mesh(mesh)


def _mesh_half_space(half_space: HalfSpace) -> trimesh.Trimesh:
    unit_normal = _normalize_vector(_vector3_to_numpy(half_space.normal))
    plane_point = _half_space_point_on_plane(half_space)
    reach = _REACH.get()
    if reach is None:
        width, depth = 2.0 * TRIANGLES_HALF_SPACE_INFINITE_EXTENT, TRIANGLES_HALF_SPACE_INFINITE_EXTENT
    else:
        # Centred under the reach, deep enough to pass it: it covers all of the reach on its side.
        height = float(np.dot(reach.center - plane_point, unit_normal))
        plane_point = plane_point + ((reach.center - plane_point) - unit_normal * height)
        width = 2.0 * reach.radius
        depth = max(height + reach.radius, TRIANGLES_REACH_MIN)

    transform = np.eye(4)
    transform[:3, :3] = _basis_from_z_axis(unit_normal)
    transform[:3, 3] = plane_point

    return _box(width, width, 0.0, depth, transform)


def _mesh_convex_polygon_extrusion(extrusion: ConvexPolygonExtrusion) -> trimesh.Trimesh:
    if not extrusion.is_valid():
        raise ValueError("ConvexPolygonExtrusion must be valid before triangulation")

    start_distance, end_distance = _finite_extent_pair(extrusion.start_distance, extrusion.end_distance, *_axis_of(extrusion.transform))
    if end_distance <= start_distance:
        raise ValueError("ConvexPolygonExtrusion must have positive height after finite conversion")

    ordered_points = _polygon_points_ccw(extrusion.points)
    point_count = len(ordered_points)
    bottom_z = start_distance
    top_z = end_distance

    vertices: list[list[float]] = []
    for point in ordered_points:
        vertices.append([_numeric_to_float(point[0]), _numeric_to_float(point[1]), bottom_z])
    for point in ordered_points:
        vertices.append([_numeric_to_float(point[0]), _numeric_to_float(point[1]), top_z])

    faces: list[list[int]] = []
    for index in range(1, point_count - 1):
        faces.append([0, index + 1, index])
        faces.append([point_count, point_count + index, point_count + index + 1])

    for index in range(point_count):
        next_index = (index + 1) % point_count
        bottom_a = index
        bottom_b = next_index
        top_a = point_count + index
        top_b = point_count + next_index
        faces.append([bottom_a, bottom_b, top_b])
        faces.append([bottom_a, top_b, top_a])

    mesh = trimesh.Trimesh(vertices=np.asarray(vertices), faces=np.asarray(faces), process=False)
    mesh.apply_transform(_transform_to_numpy(extrusion.transform))
    return _finalize_mesh(mesh)


def _mesh_path_extrusion(extrusion: PathExtrusion) -> trimesh.Trimesh:
    start_distance, end_distance = _finite_extent_pair(extrusion.start_distance, extrusion.end_distance, *_axis_of(extrusion.transform))
    if end_distance <= start_distance:
        raise ValueError("PathExtrusion must have positive height after finite conversion")

    tolerance = TRIANGLES_PATH_TESSELLATION_TOLERANCE
    perimeter = _polygon_points_ccw(extrusion.path.tessellate_for_mesh(tolerance))
    point_count = len(perimeter)

    vertices: list[list[float]] = []
    for point in perimeter:
        vertices.append([_numeric_to_float(point[0]), _numeric_to_float(point[1]), start_distance])
    for point in perimeter:
        vertices.append([_numeric_to_float(point[0]), _numeric_to_float(point[1]), end_distance])

    faces: list[list[int]] = []
    for index in range(point_count):
        next_index = (index + 1) % point_count
        bottom_a = index
        bottom_b = next_index
        top_a = point_count + index
        top_b = point_count + next_index
        faces.append([bottom_a, bottom_b, top_b])
        faces.append([bottom_a, top_b, top_a])

    # Caps: decompose the Path (over its own segments, not the tessellated
    # perimeter above -- see decompose_path_into_convex_pieces) into convex
    # pieces and fan-triangulate each one independently. Cap vertices are
    # NOT index-shared with the wall ring built above (a curved band-edge's
    # extra sample points generally aren't wall vertices at all) -- they're
    # geometrically coincident at the shared boundary instead, and
    # _finalize_mesh's merge_vertices() stitches the two into one manifold
    # mesh, same as how separately-triangulated CSG operands get welded.
    for piece in decompose_path_into_convex_pieces(extrusion.path, tolerance):
        piece_ccw = _polygon_points_ccw(piece)
        piece_count = len(piece_ccw)
        if piece_count < 3:
            continue
        bottom_base = len(vertices)
        for point in piece_ccw:
            vertices.append([_numeric_to_float(point[0]), _numeric_to_float(point[1]), start_distance])
        top_base = len(vertices)
        for point in piece_ccw:
            vertices.append([_numeric_to_float(point[0]), _numeric_to_float(point[1]), end_distance])
        for index in range(1, piece_count - 1):
            faces.append([bottom_base, bottom_base + index + 1, bottom_base + index])
            faces.append([top_base, top_base + index, top_base + index + 1])

    mesh = trimesh.Trimesh(vertices=np.asarray(vertices), faces=np.asarray(faces), process=False)
    mesh.apply_transform(_transform_to_numpy(extrusion.transform))
    return _finalize_mesh(mesh)


def _mesh_convex_polygon_loft(loft: ConvexPolygonSimpleLoft) -> trimesh.Trimesh:
    if not loft.is_valid():
        raise ValueError("ConvexPolygonSimpleLoft must be valid before triangulation")

    bottom_points, top_points = _polygon_point_pairs_ccw(loft.bottom_points, loft.top_points)
    point_count = len(bottom_points)
    bottom_z = _numeric_to_float(loft.bottom_points_z_pos)
    top_z = _numeric_to_float(loft.top_points_z_pos)

    vertices: list[list[float]] = []
    for point in bottom_points:
        vertices.append([_numeric_to_float(point[0]), _numeric_to_float(point[1]), bottom_z])
    for point in top_points:
        vertices.append([_numeric_to_float(point[0]), _numeric_to_float(point[1]), top_z])

    faces: list[list[int]] = []
    for index in range(1, point_count - 1):
        faces.append([0, index + 1, index])
        faces.append([point_count, point_count + index, point_count + index + 1])

    for index in range(point_count):
        next_index = (index + 1) % point_count
        bottom_a = index
        bottom_b = next_index
        top_a = point_count + index
        top_b = point_count + next_index
        faces.append([bottom_a, bottom_b, top_b])
        faces.append([bottom_a, top_b, top_a])

    mesh = trimesh.Trimesh(vertices=np.asarray(vertices), faces=np.asarray(faces), process=False)
    mesh.apply_transform(_transform_to_numpy(loft.transform))
    return _finalize_mesh(mesh)


def _finite_extent_pair(
    start_distance: Optional[Numeric], end_distance: Optional[Numeric], origin: np.ndarray, axis: np.ndarray
) -> Tuple[float, float]:
    """A prism's ends along its axis (from `origin` along the unit `axis`), an open end just past the reach."""
    reach = _REACH.get()
    if reach is None:
        low, high = -TRIANGLES_PRISM_INFINITE_EXTENT, TRIANGLES_PRISM_INFINITE_EXTENT
    else:
        along = float(np.dot(reach.center - origin, axis))
        low, high = along - reach.radius, along + reach.radius
    start = low if start_distance is None else _numeric_to_float(start_distance)
    end = high if end_distance is None else _numeric_to_float(end_distance)
    # An open end that falls short of the other (the prism misses the reach) still gives a thin solid.
    if start_distance is None and start >= end:
        start = end - TRIANGLES_REACH_MIN
    if end_distance is None and end <= start:
        end = start + TRIANGLES_REACH_MIN
    return start, end


def _axis_of(transform: Transform) -> Tuple[np.ndarray, np.ndarray]:
    """A transform's origin and its local +Z, along which a prism runs."""
    matrix = _transform_to_numpy(transform)
    return matrix[:3, 3], matrix[:3, 2]


def _half_space_point_on_plane(half_space: HalfSpace) -> np.ndarray:
    normal = _vector3_to_numpy(half_space.normal)
    normal_dot = float(np.dot(normal, normal))
    if normal_dot <= TRIANGLES_RAY_EPSILON:
        raise ValueError("HalfSpace normal must be non-zero")
    scale = _numeric_to_float(half_space.offset) / normal_dot
    return normal * scale


def _basis_from_z_axis(direction: np.ndarray) -> np.ndarray:
    z_axis = _normalize_vector(direction)
    helper = np.array([1.0, 0.0, 0.0], dtype=float)
    if abs(float(np.dot(helper, z_axis))) > 0.9:
        helper = np.array([0.0, 1.0, 0.0], dtype=float)
    x_axis = np.cross(helper, z_axis)
    x_axis = _normalize_vector(x_axis)
    y_axis = np.cross(z_axis, x_axis)
    y_axis = _normalize_vector(y_axis)
    return np.column_stack((x_axis, y_axis, z_axis))


def _transform_to_numpy(transform: Transform) -> np.ndarray:
    matrix = np.eye(4)
    matrix[:3, :3] = _matrix3_to_numpy(transform.orientation.matrix)
    matrix[:3, 3] = _vector3_to_numpy(transform.position)
    return matrix


def _vector3_to_numpy(vector: V3) -> np.ndarray:
    return np.asarray([_numeric_to_float(vector[index]) for index in range(3)], dtype=float)


def _matrix3_to_numpy(matrix: Matrix) -> np.ndarray:
    return np.asarray(
        [[_numeric_to_float(matrix[row, col]) for col in range(3)] for row in range(3)],
        dtype=float,
    )


def _numeric_to_float(value: Numeric) -> float:
    return round(float(value), TRIANGLES_FLOAT_DIGITS)


def _normalize_vector(vector: np.ndarray) -> np.ndarray:
    norm = float(np.linalg.norm(vector))
    if norm <= TRIANGLES_RAY_EPSILON:
        raise ValueError("Vector must be non-zero")
    return vector / norm


def _polygon_points_ccw(points: Iterable[V2]) -> list[V2]:
    ordered = list(points)
    signed_area = 0.0
    for index, point in enumerate(ordered):
        next_point = ordered[(index + 1) % len(ordered)]
        signed_area += _numeric_to_float(point[0]) * _numeric_to_float(next_point[1])
        signed_area -= _numeric_to_float(next_point[0]) * _numeric_to_float(point[1])
    if signed_area < 0:
        ordered.reverse()
    return ordered


def _polygon_point_pairs_ccw(bottom: Iterable[V2], top: Iterable[V2]) -> Tuple[list[V2], list[V2]]:
    """Like _polygon_points_ccw, but reorders two index-matched point rings
    together (based on the winding of ``bottom``) so the vertex correspondence
    between them is preserved."""
    bottom_ordered = list(bottom)
    top_ordered = list(top)
    signed_area = 0.0
    for index, point in enumerate(bottom_ordered):
        next_point = bottom_ordered[(index + 1) % len(bottom_ordered)]
        signed_area += _numeric_to_float(point[0]) * _numeric_to_float(next_point[1])
        signed_area -= _numeric_to_float(next_point[0]) * _numeric_to_float(point[1])
    if signed_area < 0:
        bottom_ordered.reverse()
        top_ordered.reverse()
    return bottom_ordered, top_ordered


def _remove_nonmanifold_faces(mesh: trimesh.Trimesh) -> trimesh.Trimesh:
    """Remove faces with non-manifold edges (edges shared by != 2 faces).

    Coplanar CSG boolean operations can emit zero-thickness flap faces that create
    non-manifold edges. Valid solid geometry from the manifold engine is fully
    manifold, so this targets the artifact faces without affecting valid geometry.

    However, if removing these faces would disconnect the mesh or leave it empty,
    keep the original mesh to preserve geometry. (note this seems like a bug to me, why would nonmanifold faces do this, it was happening on tongue and fork rafter joints in tinyhouse120, but whatever it works for now)
    """
    n_faces = len(mesh.faces)
    if n_faces == 0:
        return mesh

    # edges_sorted: (3*n_faces, 2) — each face contributes 3 sorted-vertex-pair edges
    edges = mesh.edges_sorted
    _, inverse_indices, counts = np.unique(edges, axis=0, return_inverse=True, return_counts=True)

    # For each face's 3 edge slots, check if the edge is shared by exactly 2 faces
    edge_count_per_slot = counts[inverse_indices]  # (3*n_faces,)
    is_bad_face = (edge_count_per_slot != 2).reshape(n_faces, 3).any(axis=1)  # (n_faces,)

    if not is_bad_face.any():
        return mesh

    new_faces = mesh.faces[~is_bad_face]
    if len(new_faces) == 0:
        return mesh  # safety: never discard the entire mesh

    result = trimesh.Trimesh(vertices=mesh.vertices.copy(), faces=new_faces, process=False)
    result.remove_unreferenced_vertices()

    # Check if the result is disconnected or empty after removing non-manifold faces
    # If so, return the original mesh to preserve geometry
    try:
        components = result.split()
        if len(components) == 0 or len(result.vertices) == 0:
            return mesh
    except Exception:
        return mesh

    return result


def _connected_face_components(faces: np.ndarray) -> list[np.ndarray]:
    """Return connected face components where connectivity is shared edges."""
    face_count = len(faces)
    if face_count == 0:
        return []

    edge_to_faces: dict[Tuple[int, int], list[int]] = {}
    for face_index, (a, b, c) in enumerate(faces):
        edges = ((a, b), (b, c), (c, a))
        for u, v in edges:
            edge = (int(u), int(v)) if u <= v else (int(v), int(u))
            edge_to_faces.setdefault(edge, []).append(face_index)

    adjacency: list[set[int]] = [set() for _ in range(face_count)]
    for attached_faces in edge_to_faces.values():
        if len(attached_faces) < 2:
            continue
        for i, face_a in enumerate(attached_faces):
            for face_b in attached_faces[i + 1 :]:
                adjacency[face_a].add(face_b)
                adjacency[face_b].add(face_a)

    visited = np.zeros(face_count, dtype=bool)
    components: list[np.ndarray] = []
    for start in range(face_count):
        if visited[start]:
            continue
        stack = [start]
        visited[start] = True
        component: list[int] = []
        while stack:
            current = stack.pop()
            component.append(current)
            for nxt in adjacency[current]:
                if not visited[nxt]:
                    visited[nxt] = True
                    stack.append(nxt)
        components.append(np.asarray(component, dtype=np.int64))
    return components


def _remove_tiny_disconnected_components(mesh: trimesh.Trimesh) -> trimesh.Trimesh:
    """Drop tiny disconnected solids created by boolean numeric artifacts."""
    components = _connected_face_components(mesh.faces)
    if len(components) <= 1:
        return mesh

    parts: list[trimesh.Trimesh] = []
    volumes: list[float] = []
    for component_faces in components:
        part = trimesh.Trimesh(
            vertices=mesh.vertices.copy(),
            faces=mesh.faces[component_faces],
            process=False,
        )
        part.remove_unreferenced_vertices()
        try:
            vol = abs(float(part.volume))
            if np.isnan(vol):
                vol = 0.0
        except Exception:
            vol = 0.0
        parts.append(part)
        volumes.append(vol)

    max_volume = max(volumes)
    if max_volume <= 0.0:
        return mesh

    keep_threshold = max(
        TRIANGLES_TINY_COMPONENT_MIN_ABS_VOLUME,
        max_volume * TRIANGLES_TINY_COMPONENT_VOLUME_RATIO,
    )
    kept_parts = [part for part, volume in zip(parts, volumes) if volume >= keep_threshold]

    if not kept_parts or len(kept_parts) == len(parts):
        return mesh

    result = trimesh.util.concatenate(kept_parts)
    result.remove_unreferenced_vertices()
    return result


def fix_normals(mesh: trimesh.Trimesh) -> None:
    """Make `mesh`'s winding consistent and, if it is closed, facing out. In place.

    trimesh's fix_normals, without the inertia it works out to get the volume's sign.
    """
    trimesh.repair.fix_winding(mesh)
    if mesh.is_watertight:
        properties = trimesh.triangles.mass_properties(mesh.triangles, crosses=mesh.triangles_cross, skip_inertia=True)
        if properties["volume"] < 0.0:
            mesh.invert()


def _finalize_mesh(mesh: trimesh.Trimesh) -> trimesh.Trimesh:
    """Return `mesh` cleaned up for a boolean; one already cleaned up is returned as it is."""
    if getattr(mesh, "_kumiki_finalized", False):
        return mesh
    mesh.remove_unreferenced_vertices()
    if not mesh.is_watertight:
        mesh.merge_vertices()
        mesh = _remove_tiny_disconnected_components(mesh)
        mesh = _remove_nonmanifold_faces(mesh)
    fix_normals(mesh)
    setattr(mesh, "_kumiki_finalized", True)
    return mesh


def _operand(mesh: trimesh.Trimesh) -> trimesh.Trimesh:
    """Return `mesh` cleaned up for a boolean, leaving `mesh` itself alone."""
    return mesh if getattr(mesh, "_kumiki_finalized", False) else _finalize_mesh(mesh.copy())


def _ray_intersect_triangle(
    origin: np.ndarray, direction: np.ndarray, triangle: np.ndarray
) -> Optional[Tuple[float, np.ndarray]]:
    vertex0 = triangle[0]
    vertex1 = triangle[1]
    vertex2 = triangle[2]

    edge1 = vertex1 - vertex0
    edge2 = vertex2 - vertex0
    pvec = np.cross(direction, edge2)
    determinant = float(np.dot(edge1, pvec))
    if abs(determinant) <= TRIANGLES_RAY_EPSILON:
        return None

    inv_determinant = 1.0 / determinant
    tvec = origin - vertex0
    u_coord = float(np.dot(tvec, pvec)) * inv_determinant
    if u_coord < 0.0 or u_coord > 1.0:
        return None

    qvec = np.cross(tvec, edge1)
    v_coord = float(np.dot(direction, qvec)) * inv_determinant
    if v_coord < 0.0 or (u_coord + v_coord) > 1.0:
        return None

    distance = float(np.dot(edge2, qvec)) * inv_determinant
    if distance <= TRIANGLES_RAY_EPSILON:
        return None

    hit_position = origin + direction * distance
    return distance, hit_position


def _tuple3(values: object) -> Float3:
    array = np.asarray(values, dtype=float)
    return (
        round(float(array[0]), TRIANGLES_FLOAT_DIGITS),
        round(float(array[1]), TRIANGLES_FLOAT_DIGITS),
        round(float(array[2]), TRIANGLES_FLOAT_DIGITS),
    )