"""
Kumiki - Blueprint export module (STL and STEP)

Exports CutTimber and Frame objects to standard CAD interchange formats.

STL export uses trimesh (triangle mesh). STEP export uses OCP
(OpenCascade Python bindings from cadquery-ocp) to produce exact B-rep geometry.
"""

from __future__ import annotations

import os
import importlib
from pathlib import Path
from typing import Any, List, Optional, Union, cast

from .csg.cutcsg import (
    ConvexPolygonExtrusion,
    ConvexPolygonSimpleLoft,
    CutCSG,
    Cylinder,
    Difference,
    EmptyCSG,
    HalfSpace,
    RectangularPrism,
    SolidUnion,
    adopt_csg,
)
from .rule import Numeric, Transform, create_v3
from .timber import CutTimber, Frame, Accessory
from .user_warnings import warn_user

import numpy as np
import trimesh


def sympy_to_float(value: Union[float, int]) -> float:
    return float(value)

BRepPrimAPI_MakeBox = cast(Any, None)
BRepPrimAPI_MakeCylinder = cast(Any, None)
BRepAlgoAPI_Fuse = cast(Any, None)
BRepAlgoAPI_Cut = cast(Any, None)
BRepBuilderAPI_MakeEdge = cast(Any, None)
BRepBuilderAPI_MakeWire = cast(Any, None)
BRepBuilderAPI_MakeFace = cast(Any, None)
BRepBuilderAPI_Transform = cast(Any, None)
BRepPrimAPI_MakePrism = cast(Any, None)
BRepOffsetAPI_ThruSections = cast(Any, None)
gp_Pnt = cast(Any, None)
gp_Vec = cast(Any, None)
gp_Dir = cast(Any, None)
gp_Ax2 = cast(Any, None)
gp_Trsf = cast(Any, None)
gp_Mat = cast(Any, None)
gp_XYZ = cast(Any, None)
TopoDS_Shape = cast(Any, None)
TopoDS_Compound = cast(Any, None)
BRep_Builder = cast(Any, None)
STEPControl_Writer = cast(Any, None)
STEPControl_AsIs = cast(Any, None)
STEPCAFControl_Writer = cast(Any, None)
Interface_Static = cast(Any, None)
TopLoc_Location = cast(Any, None)
TDocStd_Document = cast(Any, None)
XCAFDoc_DocumentTool = cast(Any, None)
TDataStd_Name = cast(Any, None)
TCollection_ExtendedString = cast(Any, None)

try:
    _BRepPrimAPI = importlib.import_module("OCP.BRepPrimAPI")
    _BRepAlgoAPI = importlib.import_module("OCP.BRepAlgoAPI")
    _BRepBuilderAPI = importlib.import_module("OCP.BRepBuilderAPI")
    _BRepOffsetAPI = importlib.import_module("OCP.BRepOffsetAPI")
    _gp = importlib.import_module("OCP.gp")
    _TopoDS = importlib.import_module("OCP.TopoDS")
    _BRep = importlib.import_module("OCP.BRep")
    _STEPControl = importlib.import_module("OCP.STEPControl")
    _STEPCAFControl = importlib.import_module("OCP.STEPCAFControl")
    _Interface = importlib.import_module("OCP.Interface")
    _TopLoc = importlib.import_module("OCP.TopLoc")
    _TDocStd = importlib.import_module("OCP.TDocStd")
    _XCAFDoc = importlib.import_module("OCP.XCAFDoc")
    _TDataStd = importlib.import_module("OCP.TDataStd")
    _TCollection = importlib.import_module("OCP.TCollection")

    BRepPrimAPI_MakeBox = getattr(_BRepPrimAPI, "BRepPrimAPI_MakeBox")
    BRepPrimAPI_MakeCylinder = getattr(_BRepPrimAPI, "BRepPrimAPI_MakeCylinder")
    BRepPrimAPI_MakePrism = getattr(_BRepPrimAPI, "BRepPrimAPI_MakePrism")

    BRepAlgoAPI_Fuse = getattr(_BRepAlgoAPI, "BRepAlgoAPI_Fuse")
    BRepAlgoAPI_Cut = getattr(_BRepAlgoAPI, "BRepAlgoAPI_Cut")

    BRepBuilderAPI_MakeEdge = getattr(_BRepBuilderAPI, "BRepBuilderAPI_MakeEdge")
    BRepBuilderAPI_MakeWire = getattr(_BRepBuilderAPI, "BRepBuilderAPI_MakeWire")
    BRepBuilderAPI_MakeFace = getattr(_BRepBuilderAPI, "BRepBuilderAPI_MakeFace")
    BRepBuilderAPI_Transform = getattr(_BRepBuilderAPI, "BRepBuilderAPI_Transform")
    BRepOffsetAPI_ThruSections = getattr(_BRepOffsetAPI, "BRepOffsetAPI_ThruSections")

    gp_Pnt = getattr(_gp, "gp_Pnt")
    gp_Vec = getattr(_gp, "gp_Vec")
    gp_Dir = getattr(_gp, "gp_Dir")
    gp_Ax2 = getattr(_gp, "gp_Ax2")
    gp_Trsf = getattr(_gp, "gp_Trsf")
    gp_Mat = getattr(_gp, "gp_Mat")
    gp_XYZ = getattr(_gp, "gp_XYZ")

    TopoDS_Shape = getattr(_TopoDS, "TopoDS_Shape")
    TopoDS_Compound = getattr(_TopoDS, "TopoDS_Compound")
    BRep_Builder = getattr(_BRep, "BRep_Builder")
    STEPControl_Writer = getattr(_STEPControl, "STEPControl_Writer")
    STEPControl_AsIs = getattr(_STEPControl, "STEPControl_AsIs")
    STEPCAFControl_Writer = getattr(_STEPCAFControl, "STEPCAFControl_Writer")
    Interface_Static = getattr(_Interface, "Interface_Static")
    TopLoc_Location = getattr(_TopLoc, "TopLoc_Location")
    TDocStd_Document = getattr(_TDocStd, "TDocStd_Document")
    XCAFDoc_DocumentTool = getattr(_XCAFDoc, "XCAFDoc_DocumentTool")
    TDataStd_Name = getattr(_TDataStd, "TDataStd_Name")
    TCollection_ExtendedString = getattr(_TCollection, "TCollection_ExtendedString")

    _OCP_AVAILABLE = True
except ImportError:
    _OCP_AVAILABLE = False

try:
    importlib.import_module("networkx")
    importlib.import_module("lxml.etree")
    _THREEMF_AVAILABLE = True
except ImportError:
    _THREEMF_AVAILABLE = False


# ---------------------------------------------------------------------------
# STL export
# ---------------------------------------------------------------------------


def _cut_timber_to_trimesh(cut_timber: CutTimber, local: bool = False,
                           clearance: Optional[Numeric] = None, scale: Numeric = 1) -> "trimesh.Trimesh":
    """Return a trimesh for a single CutTimber.

    Args:
        cut_timber: The timber to convert.
        local: If True, return the mesh in the timber's own local coordinates
            (bottom of timber at the origin). If False, return it in global
            coordinates (its actual assembled position and orientation).
        clearance: If given, move the faces marked for print clearance back by
            this much (csg/print_clearance.py), measured after scaling.
        scale: Scale the mesh by this ratio, about the origin.
    """
    from .csg.triangles import triangulate_cutcsg

    _check_scale(scale)
    local_csg = cut_timber.render_timber_with_cuts_csg_local()
    if clearance:
        for reason in dict.fromkeys(cut.print_clearance_unsupported for cut in cut_timber.cuts
                                    if cut.print_clearance_unsupported):
            warn_user(f"print clearance: {cut_timber.timber.ticket.path or 'a timber'}: {reason}, "
                      f"so that joint is exported as drawn")
        from .csg.feature_extent import timber_reach
        from .csg.print_clearance import apply_print_clearance
        timber = cut_timber.timber
        # The clearance holds in the scaled output, so it is set before scaling.
        local_csg = apply_print_clearance(local_csg, clearance / scale, create_v3(0, 0, float(timber.length) / 2),
                                          timber_reach(timber))
    csg = local_csg if local else adopt_csg(cut_timber.timber.transform, Transform.identity(), local_csg)
    return _scaled_mesh(triangulate_cutcsg(csg).mesh, scale)


def _check_scale(scale: Numeric) -> None:
    if not float(scale) > 0:
        raise ValueError(f"export scale must be positive, not {scale!r}")


def _scaled_mesh(mesh: "trimesh.Trimesh", scale: Numeric) -> "trimesh.Trimesh":
    """A copy of the mesh scaled about the origin, or the mesh itself at scale 1."""
    if float(scale) == 1:
        return mesh
    scaled = mesh.copy()
    scaled.apply_scale(float(scale))
    return scaled


def _joint_accessory_to_trimesh(accessory: Accessory, local: bool = False, scale: Numeric = 1) -> "trimesh.Trimesh":
    """Return a trimesh for a single Accessory.

    Args:
        accessory: The accessory to convert.
        local: If True, return the mesh in the accessory's own local coordinates.
            If False, return it in global coordinates (its actual assembled
            position and orientation).
        scale: Scale the mesh by this ratio, about the origin.
    """
    from .csg.triangles import triangulate_cutcsg

    _check_scale(scale)
    local_csg = accessory.get_csg_local()
    transform = getattr(accessory, "transform", None)
    if transform is None:
        raise ValueError(
            f"Accessory '{accessory.ticket.path}' does not define a global transform"
        )
    csg = local_csg if local else adopt_csg(transform, Transform.identity(), local_csg)
    return _scaled_mesh(triangulate_cutcsg(csg).mesh, scale)


def export_cut_timber_stl(cut_timber: CutTimber, filepath: Union[str, Path], *, local: bool = True,
                          clearance: Optional[Numeric] = None, scale: Numeric = 1) -> None:
    """Export a single CutTimber to an STL file (metres).

    Args:
        cut_timber: The timber (with cuts applied) to export.
        filepath: Destination path. Parent directories are created if needed.
        local: If True (default), export in the timber's own local coordinates
            (bottom of timber at the origin). If False, export in global
            coordinates (its actual assembled position and orientation).
        clearance: If given, move the faces marked for print clearance back by
            this much, for a printed part to fit its mate (csg/print_clearance.py).
            It is measured after scaling, so it is not scaled.
        scale: Scale the output by this ratio, e.g. 0.1 for a 1:10 model.
    """
    filepath = Path(filepath)
    filepath.parent.mkdir(parents=True, exist_ok=True)
    mesh = _cut_timber_to_trimesh(cut_timber, local=local, clearance=clearance, scale=scale)
    mesh.export(str(filepath), file_type="stl")


def export_frame_stl(
    frame: Frame,
    output_dir: Union[str, Path],
    *,
    local: bool = True,
    combined: bool = False,
    include_accessories: bool = True,
    clearance: Optional[Numeric] = None,
    scale: Numeric = 1,
) -> List[Path]:
    """Export every timber and accessory in a Frame to STL files.

    Args:
        frame: The frame to export.
        output_dir: Directory for the STL files.
        local: If True (default), each individual file is exported in that
            part's own local coordinates (bottom at the origin). If False,
            individual files are exported in global coordinates (their actual
            assembled position and orientation). The optional combined file is
            always in global coordinates regardless of this flag, since a
            merged mesh is only meaningful with parts in their real positions.
        combined: If True, also write a single ``_combined.stl`` with all
            timbers and accessories merged into one mesh.
        include_accessories: If True, export accessory meshes. If False,
            export only timbers.
        clearance: If given, move the timbers' faces marked for print clearance
            back by this much (csg/print_clearance.py), measured after scaling.
        scale: Scale the output by this ratio, e.g. 0.1 for a 1:10 model.

    Returns:
        List of paths written.
    """
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    written: List[Path] = []
    used_names: set[str] = set()

    def _next_available_name(base_name: str) -> str:
        candidate = base_name
        suffix = 2
        while candidate in used_names:
            candidate = f"{base_name}_{suffix}"
            suffix += 1
        used_names.add(candidate)
        return candidate

    combined_meshes: list[trimesh.Trimesh] = []
    for i, ct in enumerate(frame.cut_timbers):
        name = _next_available_name(ct.timber.ticket.path or f"timber_{i}")
        mesh = _cut_timber_to_trimesh(ct, local=local, clearance=clearance, scale=scale)
        dest = output_dir / f"{name}.stl"
        mesh.export(str(dest), file_type="stl")
        written.append(dest)
        if combined:
            combined_meshes.append(mesh if not local else _cut_timber_to_trimesh(ct, local=False, clearance=clearance, scale=scale))

    if include_accessories:
        for i, accessory in enumerate(frame.accessories):
            ticket_name = accessory.ticket.path
            if ticket_name and ticket_name != "[no-name]":
                base_name = ticket_name
            else:
                base_name = f"accessory_{i}"
            name = _next_available_name(base_name)
            mesh = _joint_accessory_to_trimesh(accessory, local=local, scale=scale)
            dest = output_dir / f"{name}.stl"
            mesh.export(str(dest), file_type="stl")
            written.append(dest)
            if combined:
                combined_meshes.append(mesh if not local else _joint_accessory_to_trimesh(accessory, local=False, scale=scale))

    if combined and combined_meshes:
        merged = trimesh.util.concatenate(combined_meshes)
        dest = output_dir / "_combined.stl"
        merged.export(str(dest), file_type="stl")
        written.append(dest)

    return written


def export_frame_obj(
    frame: Frame,
    output_dir: Union[str, Path],
    *,
    local: bool = True,
    combined: bool = False,
    include_accessories: bool = True,
    scale: Numeric = 1,
) -> List[Path]:
    """Export every timber and accessory in a Frame to OBJ files.

    local: If True (default), each individual file is exported in that part's
        own local coordinates (bottom at the origin). If False, individual
        files are exported in global coordinates. The combined file (if
        requested) is always in global coordinates regardless of this flag.
    scale: Scale the output by this ratio, e.g. 0.1 for a 1:10 model.
    """
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    written: List[Path] = []
    used_names: set[str] = set()

    def _next_available_name(base_name: str) -> str:
        candidate = base_name
        suffix = 2
        while candidate in used_names:
            candidate = f"{base_name}_{suffix}"
            suffix += 1
        used_names.add(candidate)
        return candidate

    combined_meshes: list[trimesh.Trimesh] = []
    for i, ct in enumerate(frame.cut_timbers):
        name = _next_available_name(ct.timber.ticket.path or f"timber_{i}")
        mesh = _cut_timber_to_trimesh(ct, local=local, scale=scale)
        dest = output_dir / f"{name}.obj"
        mesh.export(str(dest), file_type="obj")
        written.append(dest)
        if combined:
            combined_meshes.append(mesh if not local else _cut_timber_to_trimesh(ct, local=False, scale=scale))

    if include_accessories:
        for i, accessory in enumerate(frame.accessories):
            ticket_name = accessory.ticket.path
            if ticket_name and ticket_name != "[no-name]":
                base_name = ticket_name
            else:
                base_name = f"accessory_{i}"
            name = _next_available_name(base_name)
            mesh = _joint_accessory_to_trimesh(accessory, local=local, scale=scale)
            dest = output_dir / f"{name}.obj"
            mesh.export(str(dest), file_type="obj")
            written.append(dest)
            if combined:
                combined_meshes.append(mesh if not local else _joint_accessory_to_trimesh(accessory, local=False, scale=scale))

    if combined and combined_meshes:
        merged = trimesh.util.concatenate(combined_meshes)
        dest = output_dir / "_combined.obj"
        merged.export(str(dest), file_type="obj")
        written.append(dest)

    return written


def _mesh_to_millimeters(mesh: "trimesh.Trimesh") -> "trimesh.Trimesh":
    """Return a mesh copy scaled from Kumiki metres to 3MF millimetres."""
    mesh_mm = mesh.copy()
    mesh_mm.apply_scale(_M_TO_MM)
    return mesh_mm


def export_frame_3mf(
    frame: Frame,
    output_dir: Union[str, Path],
    *,
    local: bool = True,
    combined: bool = False,
    include_accessories: bool = True,
    clearance: Optional[Numeric] = None,
    scale: Numeric = 1,
) -> List[Path]:
    """Export individual STL members plus an optional combined 3MF scene.

    local: If True (default), each individual STL member is exported in its
        own local coordinates (bottom at the origin). If False, in global
        coordinates. The combined 3MF scene (if requested) is always in
        global coordinates regardless of this flag.
    clearance: If given, move the timbers' faces marked for print clearance
        back by this much (csg/print_clearance.py), measured after scaling.
    scale: Scale the output by this ratio, e.g. 0.1 for a 1:10 model.
    """
    if not _THREEMF_AVAILABLE:
        raise ImportError(
            "3MF export requires trimesh soft dependencies 'lxml' and 'networkx'. "
            "Install them with: pip install lxml networkx"
        )

    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    written: List[Path] = []
    used_names: set[str] = set()
    scene = trimesh.Scene()

    def _next_available_name(base_name: str) -> str:
        candidate = base_name
        suffix = 2
        while candidate in used_names:
            candidate = f"{base_name}_{suffix}"
            suffix += 1
        used_names.add(candidate)
        return candidate

    for i, ct in enumerate(frame.cut_timbers):
        name = _next_available_name(ct.timber.ticket.path or f"timber_{i}")
        mesh = _cut_timber_to_trimesh(ct, local=local, clearance=clearance, scale=scale)
        dest = output_dir / f"{name}.stl"
        mesh.export(str(dest), file_type="stl")
        written.append(dest)
        if combined:
            scene_mesh = mesh if not local else _cut_timber_to_trimesh(ct, local=False, clearance=clearance, scale=scale)
            scene.add_geometry(_mesh_to_millimeters(scene_mesh), geom_name=name, node_name=name)

    if include_accessories:
        for i, accessory in enumerate(frame.accessories):
            ticket_name = accessory.ticket.path
            if ticket_name and ticket_name != "[no-name]":
                base_name = ticket_name
            else:
                base_name = f"accessory_{i}"
            name = _next_available_name(base_name)
            mesh = _joint_accessory_to_trimesh(accessory, local=local, scale=scale)
            dest = output_dir / f"{name}.stl"
            mesh.export(str(dest), file_type="stl")
            written.append(dest)
            if combined:
                scene_mesh = mesh if not local else _joint_accessory_to_trimesh(accessory, local=False, scale=scale)
                scene.add_geometry(_mesh_to_millimeters(scene_mesh), geom_name=name, node_name=name)

    if combined and len(scene.geometry) > 0:
        dest = output_dir / "_combined.3mf"
        scene.export(file_obj=str(dest), file_type="3mf")
        written.append(dest)

    return written


# ---------------------------------------------------------------------------
# STEP export helpers (OCP / OpenCascade direct)
# ---------------------------------------------------------------------------

# Kumiki uses metres; OCP/STEP uses millimetres
_M_TO_MM = 1000.0
_STEP_HALF_SPACE_EXTENT = 10_000.0  # mm — large box stand-in for HalfSpace


def _to_mm(val) -> float:
    """Convert a SymPy linear value (in metres) to float millimetres."""
    return sympy_to_float(val) * _M_TO_MM


def _where(csg: CutCSG) -> str:
    """Where a primitive sits, for a message: " at (x, y, z) mm", or nothing if it has no position."""
    transform = getattr(csg, "transform", None)
    position = transform.position if transform is not None else getattr(csg, "position", None)
    if position is None:
        return ""
    return " at (" + ", ".join(f"{float(axis) * 1000:.1f}" for axis in position) + ") mm"


def _csg_to_ocp(csg: CutCSG) -> "TopoDS_Shape":
    """Recursively convert a CutCSG tree (in global coords) to an OCP shape."""
    try:
        if isinstance(csg, EmptyCSG):
            return _empty_to_ocp()
        if isinstance(csg, RectangularPrism):
            return _prism_to_ocp(csg)
        if isinstance(csg, Cylinder):
            return _cylinder_to_ocp(csg)
        if isinstance(csg, ConvexPolygonExtrusion):
            return _extrusion_to_ocp(csg)
        if isinstance(csg, ConvexPolygonSimpleLoft):
            return _loft_to_ocp(csg)
        if isinstance(csg, HalfSpace):
            return _halfspace_to_ocp(csg)
        if isinstance(csg, SolidUnion):
            return _union_to_ocp(csg)
        if isinstance(csg, Difference):
            return _difference_to_ocp(csg)
        raise TypeError(f"Unsupported CutCSG type for STEP export: {type(csg).__name__}")
    except Exception as exc:
        # Said once, by the primitive that failed, not again by each node above it.
        if not getattr(exc, "_kumiki_step_reported", False):
            warn_user(f"STEP export failed on a {type(csg).__name__}{_where(csg)}: {exc}")
            setattr(exc, "_kumiki_step_reported", True)
        raise


def _make_trsf(rot: list[list[float]], tx: float, ty: float, tz: float) -> "gp_Trsf":
    """Build a gp_Trsf from a 3x3 rotation matrix and translation."""
    trsf = gp_Trsf()
    trsf.SetValues(
        rot[0][0], rot[0][1], rot[0][2], tx,
        rot[1][0], rot[1][1], rot[1][2], ty,
        rot[2][0], rot[2][1], rot[2][2], tz,
    )
    return trsf


def _rotation_matrix_from_z_to_dir(dx: float, dy: float, dz: float) -> list[list[float]]:
    """Build an orthogonal 3x3 rotation matrix that maps +Z to (dx, dy, dz)."""
    import math
    import numpy as _np
    norm = math.sqrt(dx * dx + dy * dy + dz * dz)
    if norm < 1e-12:
        return [[1, 0, 0], [0, 1, 0], [0, 0, 1]]
    dx, dy, dz = dx / norm, dy / norm, dz / norm
    new_z = _np.array([dx, dy, dz])
    if abs(dx) < 0.9:
        ref = _np.array([1.0, 0.0, 0.0])
    else:
        ref = _np.array([0.0, 1.0, 0.0])
    new_x = _np.cross(ref, new_z)
    new_x /= _np.linalg.norm(new_x)
    new_y = _np.cross(new_z, new_x)
    rot = _np.column_stack([new_x, new_y, new_z])
    return _orthogonalize_rotation(rot.tolist())


def _orthogonalize_rotation(rot: list[list[float]]) -> list[list[float]]:
    """Re-orthogonalize a 3x3 rotation matrix via SVD to satisfy OpenCascade."""
    import numpy as _np
    u, _, vt = _np.linalg.svd(_np.array(rot, dtype=float))
    r = u @ vt
    if _np.linalg.det(r) < 0:
        u[:, -1] *= -1
        r = u @ vt
    return r.tolist()


def _apply_transform(shape: "TopoDS_Shape", trsf: "gp_Trsf") -> "TopoDS_Shape":
    """Apply a gp_Trsf to a shape, returning a new shape."""
    return BRepBuilderAPI_Transform(shape, trsf, True).Shape()


def _scaled_shape(shape: "TopoDS_Shape", scale: Numeric) -> "TopoDS_Shape":
    """The shape scaled about the origin, or the shape itself at scale 1."""
    if float(scale) == 1:
        return shape
    trsf = gp_Trsf()
    trsf.SetScale(gp_Pnt(0, 0, 0), float(scale))
    return _apply_transform(shape, trsf)


def _transform_shape(shape: "TopoDS_Shape", transform: Transform) -> "TopoDS_Shape":
    """Apply a Kumiki Transform to an OCP shape."""
    m = transform.orientation.matrix
    p = transform.position
    rot = [
        [sympy_to_float(m[0, 0]), sympy_to_float(m[0, 1]), sympy_to_float(m[0, 2])],
        [sympy_to_float(m[1, 0]), sympy_to_float(m[1, 1]), sympy_to_float(m[1, 2])],
        [sympy_to_float(m[2, 0]), sympy_to_float(m[2, 1]), sympy_to_float(m[2, 2])],
    ]
    rot = _orthogonalize_rotation(rot)
    px, py, pz = _to_mm(p[0]), _to_mm(p[1]), _to_mm(p[2])
    trsf = _make_trsf(rot, px, py, pz)
    return _apply_transform(shape, trsf)


def _prism_to_ocp(prism: RectangularPrism) -> "TopoDS_Shape":
    w = _to_mm(prism.size[0])
    h = _to_mm(prism.size[1])
    start = _to_mm(prism.start_distance) if prism.start_distance is not None else -_STEP_HALF_SPACE_EXTENT
    end = _to_mm(prism.end_distance) if prism.end_distance is not None else _STEP_HALF_SPACE_EXTENT
    length = end - start

    # BRepPrimAPI_MakeBox takes two corner points
    box = BRepPrimAPI_MakeBox(
        gp_Pnt(-w / 2, -h / 2, start),
        gp_Pnt(w / 2, h / 2, start + length),
    ).Shape()
    return _transform_shape(box, prism.transform)


def _cylinder_to_ocp(cyl: Cylinder) -> "TopoDS_Shape":
    r = _to_mm(cyl.radius)
    start = _to_mm(cyl.start_distance) if cyl.start_distance is not None else -_STEP_HALF_SPACE_EXTENT
    end = _to_mm(cyl.end_distance) if cyl.end_distance is not None else _STEP_HALF_SPACE_EXTENT
    length = end - start

    # Create cylinder along Z, then rotate/translate to match axis
    ax = gp_Ax2(gp_Pnt(0, 0, start), gp_Dir(0, 0, 1))
    shape = BRepPrimAPI_MakeCylinder(ax, r, length).Shape()

    # Rotate to align with actual axis direction
    adx = sympy_to_float(cyl.axis_direction[0])
    ady = sympy_to_float(cyl.axis_direction[1])
    adz = sympy_to_float(cyl.axis_direction[2])
    px = _to_mm(cyl.position[0])
    py = _to_mm(cyl.position[1])
    pz = _to_mm(cyl.position[2])

    rot = _rotation_matrix_from_z_to_dir(adx, ady, adz)
    trsf = _make_trsf(rot, px, py, pz)
    return _apply_transform(shape, trsf)


def _extrusion_to_ocp(ext: ConvexPolygonExtrusion) -> "TopoDS_Shape":
    pts = [(_to_mm(p[0]), _to_mm(p[1])) for p in ext.points]
    start = _to_mm(ext.start_distance) if ext.start_distance is not None else -_STEP_HALF_SPACE_EXTENT
    end = _to_mm(ext.end_distance) if ext.end_distance is not None else _STEP_HALF_SPACE_EXTENT
    length = end - start

    # Build a wire from the polygon points
    wire_builder = BRepBuilderAPI_MakeWire()
    for i in range(len(pts)):
        p1 = pts[i]
        p2 = pts[(i + 1) % len(pts)]
        edge = BRepBuilderAPI_MakeEdge(
            gp_Pnt(p1[0], p1[1], start),
            gp_Pnt(p2[0], p2[1], start),
        ).Edge()
        wire_builder.Add(edge)
    wire = wire_builder.Wire()

    # Make face from wire, then extrude along Z
    face = BRepBuilderAPI_MakeFace(wire).Face()
    shape = BRepPrimAPI_MakePrism(face, gp_Vec(0, 0, length)).Shape()

    return _transform_shape(shape, ext.transform)


def _loft_to_ocp(loft: ConvexPolygonSimpleLoft) -> "TopoDS_Shape":
    start = _to_mm(loft.bottom_points_z_pos)
    end = _to_mm(loft.top_points_z_pos)

    def _make_wire(points: list, z: float) -> "TopoDS_Shape":
        pts = [(_to_mm(p[0]), _to_mm(p[1])) for p in points]
        wire_builder = BRepBuilderAPI_MakeWire()
        for i in range(len(pts)):
            p1 = pts[i]
            p2 = pts[(i + 1) % len(pts)]
            edge = BRepBuilderAPI_MakeEdge(
                gp_Pnt(p1[0], p1[1], z),
                gp_Pnt(p2[0], p2[1], z),
            ).Edge()
            wire_builder.Add(edge)
        return wire_builder.Wire()

    bottom_wire = _make_wire(loft.bottom_points, start)
    top_wire = _make_wire(loft.top_points, end)

    # ruled=True gives straight-line lofting between corresponding wire vertices,
    # matching ConvexPolygonSimpleLoft's own index-to-index vertex correspondence.
    loft_builder = BRepOffsetAPI_ThruSections(True, True)
    loft_builder.AddWire(bottom_wire)
    loft_builder.AddWire(top_wire)
    loft_builder.Build()
    shape = loft_builder.Shape()

    return _transform_shape(shape, loft.transform)


def _halfspace_to_ocp(hs: HalfSpace) -> "TopoDS_Shape":
    """Approximate a HalfSpace as a very large box on the 'kept' side.

    HalfSpace keeps {P : P·normal >= offset}. In the normal-aligned frame
    (Z = normal direction), this is Z >= offset/|normal|. The box extends
    from offset/|n| to offset/|n| + extent along Z and ±extent in X/Y.
    """
    import math

    nx = sympy_to_float(hs.normal[0])
    ny = sympy_to_float(hs.normal[1])
    nz = sympy_to_float(hs.normal[2])
    offset = _to_mm(hs.offset)
    norm = math.sqrt(nx * nx + ny * ny + nz * nz)
    if norm < 1e-12:
        raise ValueError("HalfSpace normal is zero")
    nx, ny, nz = nx / norm, ny / norm, nz / norm

    extent = _STEP_HALF_SPACE_EXTENT
    # Box covers the kept half: Z from offset/norm to offset/norm + extent
    box = BRepPrimAPI_MakeBox(
        gp_Pnt(-extent, -extent, offset / norm),
        gp_Pnt(extent, extent, offset / norm + extent),
    ).Shape()

    rot = _rotation_matrix_from_z_to_dir(nx, ny, nz)
    trsf = _make_trsf(rot, 0.0, 0.0, 0.0)
    return _apply_transform(box, trsf)


def _union_to_ocp(union: SolidUnion) -> "TopoDS_Shape":
    children = [_csg_to_ocp(c) for c in union.children if not isinstance(c, EmptyCSG)]
    if not children:
        return _empty_to_ocp()
    result = children[0]
    for child in children[1:]:
        result = BRepAlgoAPI_Fuse(result, child).Shape()
    return result


def _difference_to_ocp(diff: Difference) -> "TopoDS_Shape":
    if isinstance(diff.base, EmptyCSG):
        return _empty_to_ocp()
    result = _csg_to_ocp(diff.base)
    for sub in diff.subtract:
        if isinstance(sub, EmptyCSG):
            continue
        sub_shape = _csg_to_ocp(sub)
        result = BRepAlgoAPI_Cut(result, sub_shape).Shape()
    return result


def _empty_to_ocp() -> "TopoDS_Shape":
    compound = TopoDS_Compound()
    builder = BRep_Builder()
    builder.MakeCompound(compound)
    return compound


class _SilenceCStdout:
    """Redirect OS-level stdout (fd 1) to /dev/null inside a ``with`` block.

    OpenCascade prints "Statistics on Transfer" messages directly to fd 1
    from C++, bypassing Python's ``sys.stdout``. The Kigumi runner uses
    stdout for JSON IPC, so those prints corrupt the protocol stream.
    Python-level redirection (``contextlib.redirect_stdout``) does not help;
    we have to dup the underlying file descriptor.
    """

    def __enter__(self):
        import sys
        sys.stdout.flush()
        self._saved_fd = os.dup(1)
        self._devnull_fd = os.open(os.devnull, os.O_WRONLY)
        os.dup2(self._devnull_fd, 1)
        return self

    def __exit__(self, exc_type, exc, tb):
        import sys
        sys.stdout.flush()
        os.dup2(self._saved_fd, 1)
        os.close(self._saved_fd)
        os.close(self._devnull_fd)
        return False


def _write_step(
    shape: "TopoDS_Shape",
    filepath: str,
    name: Optional[str] = None,
) -> None:
    """Write a single TopoDS_Shape to a STEP file, optionally with a body name."""
    label = name if name else Path(filepath).stem
    _write_step_named([(label, shape)], filepath)


def _write_step_named(
    named_shapes: List[tuple],
    filepath: str,
) -> None:
    """Write multiple named TopoDS_Shapes to a STEP file via XCAF.

    Each (name, shape) becomes a separately named PRODUCT in the resulting
    STEP file so downstream CAD tools (FreeCAD, Fusion 360, SolidWorks, etc.)
    show the bodies under their original timber / accessory names.
    """
    doc = TDocStd_Document(TCollection_ExtendedString("XmlOcaf"))
    shape_tool = XCAFDoc_DocumentTool.ShapeTool_s(doc.Main())
    for raw_name, shape in named_shapes:
        label = shape_tool.AddShape(shape, False)
        TDataStd_Name.Set_s(label, TCollection_ExtendedString(str(raw_name)))

    writer = STEPCAFControl_Writer()
    Interface_Static.SetIVal_s("write.surfacecurve.mode", 1)
    Interface_Static.SetIVal_s(
        "write.step.assembly", 1 if len(named_shapes) > 1 else 0
    )
    with _SilenceCStdout():
        writer.Transfer(doc, STEPControl_AsIs)
        status = writer.Write(filepath)
    if int(status) != 1:  # IFSelect_RetDone = 1
        raise RuntimeError(f"STEP write failed with status {status}")


# ---------------------------------------------------------------------------
# STEP export public API
# ---------------------------------------------------------------------------


def export_cut_timber_step(cut_timber: CutTimber, filepath: Union[str, Path], *, local: bool = True,
                           scale: Numeric = 1) -> None:
    """Export a single CutTimber to a STEP file (millimetres).

    Requires OCP (cadquery-ocp). Install with: ``pip install cadquery-ocp``

    Args:
        cut_timber: The timber (with cuts applied) to export.
        filepath: Destination path. Parent directories are created if needed.
        local: If True (default), export in the timber's own local coordinates
            (bottom of timber at the origin). If False, export in global
            coordinates (its actual assembled position and orientation).
        scale: Scale the output by this ratio, e.g. 0.1 for a 1:10 model.
    """
    _check_scale(scale)
    if not _OCP_AVAILABLE:
        raise ImportError(
            "OCP (cadquery-ocp) is required for STEP export. "
            "Install it with: pip install cadquery-ocp"
        )
    filepath = Path(filepath)
    filepath.parent.mkdir(parents=True, exist_ok=True)

    local_csg = cut_timber.render_timber_with_cuts_csg_local()
    export_csg = local_csg if local else adopt_csg(cut_timber.timber.transform, Transform.identity(), local_csg)
    shape = _scaled_shape(_csg_to_ocp(export_csg), scale)
    body_name = cut_timber.timber.ticket.path or filepath.stem
    _write_step(shape, str(filepath), name=body_name)


def export_frame_step(
    frame: Frame,
    output_dir: Union[str, Path],
    *,
    local: bool = True,
    combined: bool = False,
    include_accessories: bool = True,
    scale: Numeric = 1,
) -> List[Path]:
    """Export every timber in a Frame to individual STEP files.

    Requires OCP (cadquery-ocp). Install with: ``pip install cadquery-ocp``

    Geometry is in millimetres (standard STEP/CAD convention).

    Args:
        frame: The frame to export.
        output_dir: Directory for the STEP files.
        local: If True (default), each individual file is exported in that
            part's own local coordinates (bottom at the origin). If False,
            individual files are exported in global coordinates (their actual
            assembled position and orientation). The optional combined file is
            always in global coordinates regardless of this flag, since a
            merged compound is only meaningful with parts in their real
            positions.
        combined: If True, also write a single ``_combined.step`` containing
            all timbers as a compound shape.
        include_accessories: If True, export accessory solids. If False,
            export only timbers.
        scale: Scale the output by this ratio, e.g. 0.1 for a 1:10 model.

    Returns:
        List of paths written.
    """
    _check_scale(scale)
    if not _OCP_AVAILABLE:
        raise ImportError(
            "OCP (cadquery-ocp) is required for STEP export. "
            "Install it with: pip install cadquery-ocp"
        )
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    written: List[Path] = []

    named_combined_shapes: list[tuple] = []
    used_names: set[str] = set()

    def _next_available_name(base_name: str) -> str:
        candidate = base_name
        suffix = 2
        while candidate in used_names:
            candidate = f"{base_name}_{suffix}"
            suffix += 1
        used_names.add(candidate)
        return candidate

    for i, ct in enumerate(frame.cut_timbers):
        name = _next_available_name(ct.timber.ticket.path or f"timber_{i}")
        local_csg = ct.render_timber_with_cuts_csg_local()
        global_csg = (
            adopt_csg(ct.timber.transform, Transform.identity(), local_csg)
            if (combined or not local) else None
        )
        if local:
            shape = _scaled_shape(_csg_to_ocp(local_csg), scale)
        else:
            # global_csg is computed above whenever `combined or not local`,
            # which `not local` here already satisfies.
            assert global_csg is not None
            shape = _scaled_shape(_csg_to_ocp(global_csg), scale)
        dest = output_dir / f"{name}.step"
        _write_step(shape, str(dest), name=name)
        written.append(dest)
        if combined:
            if not local:
                combined_shape = shape
            else:
                assert global_csg is not None
                combined_shape = _scaled_shape(_csg_to_ocp(global_csg), scale)
            named_combined_shapes.append((name, combined_shape))

    if include_accessories:
        for i, accessory in enumerate(frame.accessories):
            ticket_name = accessory.ticket.path
            if ticket_name and ticket_name != "[no-name]":
                base_name = ticket_name
            else:
                base_name = f"accessory_{i}"
            name = _next_available_name(base_name)
            transform = getattr(accessory, "transform", None)
            if transform is None:
                raise ValueError(
                    f"Accessory '{accessory.ticket.path}' does not define a global transform"
                )
            local_csg = accessory.get_csg_local()
            global_csg = (
                adopt_csg(transform, Transform.identity(), local_csg)
                if (combined or not local) else None
            )
            if local:
                shape = _scaled_shape(_csg_to_ocp(local_csg), scale)
            else:
                # global_csg is computed above whenever `combined or not local`,
                # which `not local` here already satisfies.
                assert global_csg is not None
                shape = _scaled_shape(_csg_to_ocp(global_csg), scale)
            dest = output_dir / f"{name}.step"
            _write_step(shape, str(dest), name=name)
            written.append(dest)
            if combined:
                if not local:
                    combined_shape = shape
                else:
                    assert global_csg is not None
                    combined_shape = _scaled_shape(_csg_to_ocp(global_csg), scale)
                named_combined_shapes.append((name, combined_shape))

    if combined and named_combined_shapes:
        dest = output_dir / "_combined.step"
        _write_step_named(named_combined_shapes, str(dest))
        written.append(dest)

    return written