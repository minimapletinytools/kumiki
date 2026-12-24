#!/usr/bin/env python3
"""
Persistent stdio runner for the Kigumi VS Code extension.

Protocol:
- stdin: newline-delimited JSON requests
- stdout: newline-delimited JSON responses/events only
- stderr: logs, warnings, tracebacks
"""

from __future__ import annotations

import contextlib
import copy
import importlib
import importlib.util
import inspect
import json
import math
import os
import re
import select
import sys
import threading
import time
import traceback
from dataclasses import dataclass, field, replace
from pathlib import Path
from types import ModuleType
from typing import (TYPE_CHECKING, Any, Callable, Dict, Final, List, Mapping, NamedTuple, Optional, Sequence,
                    Tuple, TypedDict, Union, cast)

# Stations along a line, low then high.
Interval = Tuple[float, float]
# A pointer's ray in timber-local space: origin, direction.
LocalRay = Tuple['Float3', 'Float3']

# --- wire forms ---------------------------------------------------------------
#
# What crosses to the viewer and into the drawings file. Plain dicts at runtime;
# these only tell ty which keys there are. total=False because most are built up
# a key at a time, and a file written by an older version may lack any of them.

Vec3 = List[float]


class GeometryWire(TypedDict, total=False):
    """A located Point, Line or Plane in world space. See _geometry_payload."""
    kind: str  # "point" | "line" | "plane"
    at: Vec3
    direction: Vec3
    normal: Vec3


class FeatureRefWire(TypedDict):
    csgPath: List[str]
    feature: Optional[str]


class AnchorWire(TypedDict, total=False):
    """A FeaturePath (see serialize_feature_path), plus where it resolved to."""
    timber: str
    csgPath: List[str]
    feature: Optional[str]
    type: Optional[str]
    kind: str  # a derived feature's: "edge" | "point"
    a: FeatureRefWire
    b: FeatureRefWire
    at: Optional[Vec3]
    geometry: Optional[GeometryWire]
    xray: Vec3


class PlaneWire(TypedDict):
    at: Vec3
    normal: Vec3


class MeasureKindWire(TypedDict):
    operation: str
    space: str
    direction: str


class PlacementWire(TypedDict, total=False):
    offset: float
    along: float  # Offset.along


class ExtentsWire(TypedDict):
    """Each end's line, as far as its feature goes, or None (a point, a plane). See PairPlacement."""
    a: Optional[List[Vec3]]
    b: Optional[List[Vec3]]


#: AngleRays.as_wire: the corner, the two ways it opens, its plane, and the dashed extensions.
AngleWire = TypedDict("AngleWire", {"vertex": Vec3, "from": Vec3, "to": Vec3, "normal": Vec3,
                                    "phantoms": List[List[Vec3]]})


class SettledEndWire(TypedDict, total=False):
    form: str  # "point" | "line" | "plane" | "area" | "none"
    normal: Vec3
    direction: Vec3


class SettledValueWire(TypedDict):
    unit: str  # "length" | "angle"
    value: float


class SettledWire(TypedDict):
    """What a measurement comes to. See _settled_measurement."""
    kind: Optional[MeasureKindWire]
    available: List[str]
    space: Optional[str]
    value: Optional[SettledValueWire]
    reason: Optional[str]
    a: Optional[SettledEndWire]
    b: Optional[SettledEndWire]


class MeasureWire(TypedDict, total=False):
    a: AnchorWire
    b: AnchorWire
    measureId: Optional[str]
    label: Optional[str]
    # A name ("perpendicular_distance") in files from before kinds were structured.
    kind: Union[MeasureKindWire, str, None]
    placement: Optional[PlacementWire]
    flip: bool  # Measure.flip; anything but true is false
    plane: Optional[PlaneWire]
    origin: str  # ORIGIN_*
    suppressed: bool  # MEASURE_SUPPRESSED
    unresolved: List[str]
    angle: Optional[AngleWire]
    settled: SettledWire
    extents: ExtentsWire
    slide: Optional[Vec3]  # which way `along` slides the anchors; None where they cannot


class MeasurementRequest(MeasureWire, total=False):
    """What the viewer sends to add, change, restore or delete a measurement."""
    drawingId: str
    viewportId: str
    changes: MeasureWire


class RayWire(TypedDict):
    origin: Vec3
    direction: Vec3


class TolerancesWire(TypedDict, total=False):
    """World units, from what a pixel is worth where the pointer is."""
    edge: float
    point: float


class PickRequest(TypedDict, total=False):
    """A click or hover on a member: find_csg_at_point, hover_feature_at_point."""
    slot: str
    memberKey: str
    point: Vec3
    currentPath: List[str]
    ctrlClick: bool
    tolerances: Optional[TolerancesWire]
    ray: Optional[RayWire]
    candidateIndex: Optional[int]
    # The end already held while measuring, and the camera to judge the pair by.
    heldGeometry: Optional[GeometryWire]
    heldAt: Optional[Vec3]
    heldReference: Optional[AnchorWire]
    look: Optional[Vec3]
    right: Optional[Vec3]
    up: Optional[Vec3]
    space: Optional[str]  # "3d" | "projected"
    xrayMembers: List[str]
    drawnMembers: Optional[List[str]]  # in a drawing, the members it draws: what can hide something
    facesOnly: bool  # editing a drawing's layout: only a face can be taken


class PathPickRequest(TypedDict, total=False):
    """A pick from the tree: find_csg_by_path."""
    slot: str
    memberKey: str
    path: List[str]
    featureLabel: Optional[str]

class MeshWire(TypedDict):
    vertices: List[float]
    indices: List[int]


class SegmentWire(TypedDict):
    start: 'Float3'
    end: 'Float3'


class AnchorPointsWire(TypedDict):
    a: Vec3
    b: Vec3


class PickPlacementWire(TypedDict):
    """Where a measurement to the pick would sit. See _pick_placement."""
    anchors: Optional[AnchorPointsWire]
    angle: Optional[AngleWire]
    settled: Optional[SettledWire]
    extents: Optional[ExtentsWire]


class VerdictWire(TypedDict, total=False):
    """What a measurement to the pick would be. See _pick_verdict."""
    kinds: List[MeasureKindWire]
    plane: Optional[PlaneWire]
    anchors: Optional[AnchorPointsWire]
    angle: Optional[AngleWire]
    settled: Optional[SettledWire]
    extents: Optional[ExtentsWire]
    reason: Optional[str]


class CandidateWire(TypedDict, total=False):
    memberKey: str  # in a drawing, which member it is on
    label: str
    type: str
    real: bool
    derived: bool
    group: str
    priority: int
    path: List[str]
    hidden: bool
    xray: bool


class PickStatsWire(TypedDict, total=False):
    meshWalkMs: float  # not timed for a pick from the tree
    trianglesMatched: int
    totalTriangles: int


class NodeDescriptionWire(TypedDict, total=False):
    """The picked node, and the feature on it if one was. See _describe_pick."""
    nodeKind: str
    nodeDisplayName: Optional[str]
    nodeLabel: Optional[str]
    jointName: Optional[str]
    featureLabel: Optional[str]
    featureType: Optional[str]
    facesToward: Optional[str]
    outwardNormal: Optional['Float3']
    worldNormal: Optional['Float3']


class DerivationParentWire(TypedDict):
    path: List[str]
    name: str


class DerivationWire(TypedDict):
    """How a derived feature was formed: the node that owns it, and its two parents."""
    ownerPath: Optional[List[str]]
    parents: List[DerivationParentWire]


class PickResultWire(NodeDescriptionWire, total=False):
    """The answer to a click, a hover or a pick from the tree."""
    xrayLook: Vec3
    memberKey: str
    path: List[str]
    reference: Optional[AnchorWire]
    candidateCount: int
    candidates: List[CandidateWire]
    candidateIndex: Optional[int]
    geometry: Optional[GeometryWire]
    at: Optional[Vec3]
    verdict: Optional[VerdictWire]
    highlightMesh: MeshWire
    parentHighlightMesh: MeshWire
    highlightEdgeSegments: List[SegmentWire]
    derivation: Optional[DerivationWire]
    stats: PickStatsWire

class CameraWire(TypedDict, total=False):
    right: Vec3
    up: Vec3
    look: Vec3
    target: Vec3
    extent: float


class OrbitWire(TypedDict, total=False):
    mode: str  # "free" | "axis"
    axis: Vec3


class PageWire(TypedDict):
    width: float
    height: float


class ViewportWire(TypedDict, total=False):
    id: str
    name: Optional[str]
    rect: List[float]
    locked: bool
    projection: str  # "orthographic" | "perspective"
    orbit: OrbitWire
    camera: CameraWire
    members: Optional[List[str]]
    ghostOthers: bool
    measurements: List[MeasureWire]
    # Text set in the view (kumiki.drawings.note.placed_note). The code's only: never saved.
    notes: List[Dict[str, Any]]


class DrawingWire(TypedDict, total=False):
    id: str
    name: str
    members: List[str]
    page: Optional[PageWire]
    cameraControls: List[str]
    viewports: List[ViewportWire]
    origin: str  # ORIGIN_*
    overriddenBy: str
    overridesPythonDrawing: str  # OVERRIDES_KEY
    dangling: bool
    dirty: bool
    unplaceableMeasurements: Dict[str, List[MeasureWire]]
    # The viewport tree the viewer edits (kumiki.drawings.layout.layout_to_wire), and whether the
    # drawings file has changed it from the code's.
    layout: Dict[str, Any]
    layoutEdited: bool
    # Views of a drawing of the file's own its layout leaves out, so their measurements aren't warned about.
    hiddenViewports: List[str]


# --- frame and geometry --------------------------------------------------------

# Kiwari.to_payload(), plus the id, frames, canSave and stale the runner adds.
KiwariSectionWire = Dict[str, Any]

# What serialize_sympy turns a number into: a float, or a string for an expression.
Scalar = Union[str, int, float, bool, None]


class TagWire(TypedDict):
    kind: str
    name: str


class TimberSummaryWire(TypedDict):
    name: str
    length: Scalar
    width: Scalar
    height: Scalar
    bottom_position: Any  # serialize_vector
    length_direction: Any
    width_direction: Any
    height_direction: Any
    cuts_count: int


class ToolWire(TypedDict, total=False):
    name: str
    description: str
    kiwari: Dict[str, Any]  # its parameters, as a frame's kiwari section, if it takes any


class FrameSummaryWire(TypedDict, total=False):
    name: Optional[str]
    timber_count: int
    accessories_count: int
    timbers: List[TimberSummaryWire]
    accessories: List[Dict[str, str]]
    kiwari: Optional[List[KiwariSectionWire]]
    tools: List[ToolWire]
    kumikiVersion: Optional[str]


class CylinderAxisWire(TypedDict):
    axisStart: Vec3
    axisEnd: Vec3
    radius: float


class PlaneOutlineWire(TypedDict, total=False):
    """A perfect reference plane's outline, cropped to the cut timber, in world space, for drawing it edge-on."""
    normal: Vec3
    positions: List[float]  # segment pairs, flat
    feature: str  # its feature's name (ptw.front, ptw.centerplane_...), absent on X-ray lines


class ReferenceFacePlane(TypedDict):
    normal: Vec3
    offset: float
    color: str


class MaterialColorWire(TypedDict):
    """The color of what a member is made of."""
    color: str  # "#rrggbb"
    wood: bool  # tints the theme's timber color, rather than being shown as it is


class MemberMeshWire(TypedDict, total=False):
    """One member's mesh and what the viewer shows about it. See _base_member_payload."""
    name: str
    memberName: str
    memberType: str  # "timber" | "accessory"
    memberKey: str
    extraAccessory: bool  # shown by a tool (Kigumi.add_extra_accessory), not part of the frame
    timberKey: str
    kumikiEphemeralId: int
    tags: List[TagWire]
    vertices: List[float]
    indices: List[int]
    prism_length: float
    prism_width: float
    prism_height: float
    perfect_width: float
    perfect_height: float
    nominal_width: float
    nominal_height: float
    csg_nodes: int
    csg_features: int
    timberToWorld: List[float]  # Row-major stock frame for wood grain.
    timberClass: str
    stlPlacement: Dict[str, bool]
    isPerfectTimber: bool
    cut_length: Optional[float]
    meshSource: str
    hasActualGeometryDifferentFromPerfect: bool
    perfectTimberWithinVertices: List[float]
    perfectTimberWithinIndices: List[int]
    referenceFacePlanes: List[ReferenceFacePlane]
    # Triangle indices of `indices` (and of the perfect timber within's) that a joint cut.
    jointFaces: List[int]
    perfectTimberWithinJointFaces: List[int]
    perfectBoxNoJointsVertices: List[float]
    perfectBoxNoJointsIndices: List[int]
    roughBoxNoJointsVertices: List[float]
    roughBoxNoJointsIndices: List[int]
    cylinderAxis: CylinderAxisWire
    materialColor: MaterialColorWire


class TriangulatedMesh(TypedDict):
    vertices: List[float]
    indices: List[int]
    bounds: Any  # numpy (2, 3): low corner, high corner
    jointFaces: Optional[List[int]]  # triangle indices a joint cut; None when kumiki can't tell


#: A mesh's triangles as three (n, 3) arrays: every triangle's first, second and third corner.
WorldTriangles = Tuple['np.ndarray', 'np.ndarray', 'np.ndarray']


class DrawingLinesWire(TypedDict):
    """The lines a drawing's views draw over one timber, in world space."""
    centerplanes: List[PlaneOutlineWire]
    xrayLines: List[PlaneOutlineWire]
    perfectFaces: List[PlaneOutlineWire]


class MeshCacheEntry(TypedDict, total=False):
    """Not a wire form: what a slot keeps per member between builds."""
    mesh: MemberMeshWire
    local_csg: Optional['CutCSG']
    cut_timber: 'CutTimber'
    # The mesh's world box, (lows, highs): worked out on first use.
    world_box: Tuple[List[float], List[float]]
    # The mesh's triangles, world space: worked out on first use.
    world_triangles: 'WorldTriangles'
    # The mesh's drawn lines (creases and open edges), world space, as (starts, runs): on first use.
    world_creases: Tuple['np.ndarray', 'np.ndarray']
    # What a drawing draws over the timber: on first use.
    drawing_lines: DrawingLinesWire


class RemeshMetricWire(TypedDict, total=False):
    timberKey: str
    memberType: str
    remesh_s: float
    csg_depth: int
    triangle_count: int


class FootprintWire(TypedDict):
    key: str
    corners: List[Vec3]


class FrameGeometryWire(TypedDict, total=False):
    kind: str
    meshes: List[MemberMeshWire]
    footprints: List[FootprintWire]
    changedKeys: List[str]
    removedKeys: List[str]
    remeshMetrics: List[RemeshMetricWire]
    counts: Dict[str, int]
    profiling: Dict[str, float]


class CuttingSummaryWire(TypedDict):
    cutIndex: int
    label: Optional[str]
    hasCSG: bool
    hasEndCut: bool
    displayName: str


class HighlightWire(TypedDict, total=False):
    """What to light for a feature reference. See _feature_highlight."""
    highlightMesh: MeshWire
    featureType: str
    at: Optional[Vec3]
    highlightEdgeSegments: List[SegmentWire]


class ReferenceLineWire(TypedDict):
    name: str
    primary: bool
    edgePositions: List[float]


# --- trees: layers, assembly, CSG ---------------------------------------------------

class LayerTimberWire(TypedDict):
    kumikiEphemeralId: int
    memberKey: str
    name: str
    tags: List[TagWire]
    cuts: List[CuttingSummaryWire]
    referenceFeatures: List[ReferenceLineWire]


class LayerAccessoryWire(TypedDict):
    kumikiEphemeralId: int
    memberKey: str
    name: str
    type: str
    jointKumikiEphemeralId: Optional[int]


class JointMemberWire(TypedDict):
    timberKumikiEphemeralId: int
    cutIndices: List[int]


class LayerJointWire(TypedDict):
    kumikiEphemeralId: int
    name: str
    jointType: Optional[str]
    members: List[JointMemberWire]
    accessoryKumikiEphemeralIds: List[int]


class FramePartWire(TypedDict):
    """One @frame of several drawn together."""
    name: str
    timberKumikiEphemeralIds: List[int]
    jointKumikiEphemeralIds: List[int]


class LayersWire(TypedDict):
    frameName: Optional[str]
    timbers: List[LayerTimberWire]
    accessories: List[LayerAccessoryWire]
    joints: List[LayerJointWire]
    frames: Optional[List[FramePartWire]]
    assembly: Optional[Dict[str, bool]]


class RotationWire(TypedDict):
    axisPosition: Vec3
    axisDirection: Vec3
    angle: float


class MovementWire(TypedDict, total=False):
    kumikiEphemeralId: int
    memberKey: Optional[str]
    direction: Vec3
    distance: float
    dragged: bool
    # Not to be scaled by the viewer's spacing: part of how a joint comes apart.
    exact: bool
    rotation: RotationWire


class AssemblyStepWire(TypedDict, total=False):
    order: int
    suborder: int
    substep: int
    # The stage's name, from a kumiki that takes frames apart by a plan.
    label: str
    movements: List[MovementWire]


class AssemblyFailureWire(TypedDict):
    order: Optional[int]
    suborder: int
    message: str
    diagnostics: List[str]


class AssemblyWire(TypedDict):
    steps: List[AssemblyStepWire]
    warnings: List[str]
    failure: Optional[AssemblyFailureWire]


class FeatureWire(TypedDict):
    name: str
    type: str
    group: str
    real: bool


class CSGNodeWire(TypedDict):
    kind: str
    displayName: str
    label: Optional[str]
    path: List[str]
    role: Optional[str]
    parity: str
    jointName: Optional[str]
    jointId: Optional[str]
    cutIndex: Optional[int]
    features: List[FeatureWire]
    children: List['CSGNodeWire']


class CSGTreeWire(TypedDict, total=False):
    tree: CSGNodeWire
    memberKey: str


# --- slots, patterns and responses ----------------------------------------------



class FrameCountsWire(TypedDict):
    name: Optional[str]
    timber_count: int
    accessories_count: int


class SlotLoadedWire(TypedDict, total=False):
    slot: str
    examplePath: str
    patternName: str
    frame: FrameCountsWire
    kiwari: Optional[List[KiwariSectionWire]]
    profiling: Dict[str, float]


class PatternEntryWire(TypedDict):
    path: str
    name: str
    tags: List[str]
    groups: List[str]
    source_file: Optional[str]


class PatternSourceWire(TypedDict):
    source: str  # "shipped" | "local"
    folder: str
    patterns: List[PatternEntryWire]


class PatternListWire(TypedDict):
    sources: List[PatternSourceWire]
    scan_s: float


class ReadyEventWire(TypedDict):
    type: str
    examplePath: str
    commands: List[str]
    frame: FrameCountsWire
    kiwari: Optional[List[KiwariSectionWire]]
    rejectedEntries: List[Dict[str, str]]


class ErrorWire(TypedDict):
    message: str
    type: str
    traceback: str


class JobTimingWire(TypedDict, total=False):
    """Seconds from the job's start: `elapsedS` once it has ended."""
    elapsedS: float


class JobWire(TypedDict, total=False):
    """A background job, as job events and list_jobs give it."""
    jobId: str
    kind: str
    slot: str
    state: str  # "running" | "done" | "failed" | "cancelled"
    timing: JobTimingWire


class JobEventWire(JobWire, total=False):
    """An unsolicited message about a job: job_started, job_progress, job_result, job_failed or
    job_cancelled (`type`), with the result, the error, or progress (`done` of `total`, `label`)."""
    type: str
    result: Any
    error: ErrorWire
    done: int
    total: Optional[int]
    label: Optional[str]


class ResponseWire(TypedDict, total=False):
    """Every answer to a request: `result` when ok, `error` when not."""
    id: Any
    ok: bool
    command: str
    result: Any
    error: ErrorWire
    kiwari: Optional[List[KiwariSectionWire]]  # a failed reload's, marked stale

# --- member entries -------------------------------------------------------------
#
# Not wire forms: what _assign_member_keys pairs each member's key with.

class TimberEntry(TypedDict):
    memberKey: str
    kumikiEphemeralId: int
    timber: 'PerfectTimberWithin'
    cutTimber: 'CutTimber'
    displayName: str


class AccessoryEntry(TypedDict):
    memberKey: str
    kumikiEphemeralId: int
    accessory: 'Accessory'
    displayName: str
    type: str

if TYPE_CHECKING:
    import numpy as np
    # Annotations only: import kumiki inside functions at runtime, since a reload purges it.
    from kumiki.csg.cutcsg import CSGFeature, CSGParity, CutCSG, FeatureTestTolerances, OwnedFeatureHit
    from kumiki.drawings.drawing import Viewport, ViewportId
    from kumiki.drawings.measure import (AngleRays, MeasureSpan, MeasurementKind, MeasurementPlacement, Offset,
                                           MeasurementPlane, MeasurementSpace, VectorLike, ViewAxes)
    from kumiki.csg.feature_paths import FeatureHandle
    from kumiki.drawings.kigumi_drawing_view_helpers import CameraFrame, OrientedBox
    from kumiki.drawings.kigumi_measuring_helpers import EndForm, PairPlacement, Settled
    from kumiki.viewer.picking import Candidates, DrawnMember, MemberCandidate, Pick
    from kumiki.drawings.layout import PlacedViewport
    from kumiki.geometry import Line, Plane, Point
    from kumiki.identity import FeaturePath
    from kumiki.kiwari import Kiwari
    from kumiki.ticket import Ticket
    from kumiki.timber import Accessory, CutTimber, Cutting, Frame, Joint, PerfectTimberWithin
    from kumiki.viewer.rule_at_home import Float3, LocalFrame

    Located = Union[Point, Line, Plane]
    # A picked feature, the node that owns it, and what it lies on.
    LocatedPick = Tuple[CSGFeature, CutCSG, Optional[Located]]


def _find_project_root_from_argv() -> "Tuple[Path | None, bool]":
    """Return (project_root, is_local_dev), or (None, False).

    Uses argv[2] if given, else walks up from argv[1].
    """
    explicit_root: Path | None = None
    if len(sys.argv) >= 3 and sys.argv[2]:
        candidate_root = Path(sys.argv[2]).resolve()
        if candidate_root.exists():
            explicit_root = candidate_root

    if explicit_root is not None:
        if (explicit_root / "kumiki").is_dir() and (explicit_root / "pyproject.toml").is_file():
            return explicit_root, True
        return explicit_root, False

    if len(sys.argv) < 2:
        return None, False

    candidate = Path(sys.argv[1]).resolve().parent
    while True:
        # Local-dev should only match an actual kumiki repo root.
        if (candidate / "kumiki").is_dir() and (candidate / "pyproject.toml").is_file():
            return candidate, True
        if (candidate / ".kigumi" / "kumiki.yaml").is_file():
            return candidate, False
        if (candidate / ".kigumi.yaml").is_file():
            return candidate, False
        parent = candidate.parent
        if parent == candidate:
            return None, False
        candidate = parent


_project_root, _is_local_dev = _find_project_root_from_argv()
if _project_root is not None:
    _project_root_str = str(_project_root)
    if _is_local_dev and _project_root_str not in sys.path:
        sys.path.insert(0, _project_root_str)

    # If we're not running from the venv, re-exec with the venv python so all
    # dependencies (sympy etc.) are available.
    def _find_venv_python(root: Path) -> "Path | None":
        for rel in (".venv/bin/python3", ".venv/bin/python", "venv/bin/python3", "venv/bin/python"):
            p = root / rel
            if p.exists():
                return p
        return None

    # Only when run as the runner: imported (by a test), argv is someone else's,
    # and exec would replace their process.
    _venv_python = _find_venv_python(_project_root)
    if (__name__ == "__main__" and _venv_python is not None
            and Path(sys.executable).resolve() != _venv_python.resolve()):
        os.execv(str(_venv_python), [str(_venv_python)] + sys.argv)
        # os.execv replaces the current process; code below never runs if it succeeds


# Enable milestone emission so pattern scripts can report progress to the viewer.
os.environ["KIGUMI_VIEWER_MILESTONES"] = "1"

TARGET_MODULE_NAME = "_kigumi_viewer_target"


@dataclass(frozen=True)
class KiwariGroup:
    """One set of parameters and the frames built from it (frames whose kiwari came from the same declaration)."""
    frames: Tuple[str, ...]
    kiwari: Any

    @property
    def id(self) -> str:
        """Return the group's viewer id: its frames."""
        return ",".join(self.frames)


def _new_analysis() -> Any:
    """Return a kumiki Analysis, or None for a kumiki too old to have one."""
    try:
        from kumiki.csg.analysis import Analysis
    except ImportError:
        return None
    return Analysis()


def _an(analysis: Any) -> Dict[str, Any]:
    """Return the keyword that passes `analysis` to a kumiki function; none without one, for older kumiki."""
    return {} if analysis is None else {"analysis": analysis}


def _pick_analysis(analysis: Any) -> Any:
    """Return an Analysis for one pick: `analysis`, keeping point tests too where kumiki can (after 0.9.21)."""
    return analysis.for_one_pick() if hasattr(analysis, "for_one_pick") else analysis


def _an_pick(analysis: Any) -> Dict[str, Any]:
    """Return the keyword that passes a pick's `analysis` to functions that take one only after kumiki 0.9.21."""
    return _an(analysis) if hasattr(analysis, "for_one_pick") else {}


@dataclass
class SlotState:
    """State for a single named viewer slot (e.g. 'main' or a pattern)."""
    file_path: Path
    module: Any
    frame: Any
    mesh_cache: Dict[str, MeshCacheEntry] = field(default_factory=dict)
    patternbook: Optional[Any] = None
    single_pattern_name: Optional[str] = None
    # What this slot was last built from, bound: one group per kiwari its frames
    # returned, or the Pattern's for a pattern. Kept on the slot rather than only
    # on the frames so a build that fails leaves the panel something to dial
    # back from.
    kiwari_groups: Tuple[KiwariGroup, ...] = ()
    # Each @frame's name and its own frame, when a file shows several as one.
    frame_parts: Tuple[Tuple[str, Any], ...] = ()
    # Any @frame rejected for its signature.
    rejected_entries: Tuple[Any, ...] = ()
    # Drawings made in this session and not yet saved. They live here rather
    # than in the viewer so python stays the one place a drawing comes from,
    # and they are lost on reload, which is what "unsaved" should mean.
    pending_drawings: List[DrawingWire] = field(default_factory=list)
    # The job running the frame's finishing routines, once started, and the frame from before it.
    finishing_job: Optional["Job"] = None
    # What tools have shown (Kigumi.add_extra_accessory), as (memberKey, name, accessory, mesh). Lost on
    # reload with the rest of the slot.
    extra_accessories: List[Tuple[str, str, Any, "MemberMeshWire"]] = field(default_factory=list)
    extra_accessory_serial: int = 0
    finishing_base: Any = None
    # Which import of the project's modules (kumiki, in a dev checkout) this was built
    # with. See _project_generation.
    generation: int = 0
    # What kumiki has worked out about this slot's frame, passed to its functions; gone with the slot.
    analysis: Any = field(default_factory=lambda: _new_analysis())


@dataclass
class RunnerState:
    """Top-level runner state containing one or more named slots."""
    slots: Dict[str, SlotState] = field(default_factory=dict)
    active_slot: str = "main"

    # --- backwards-compat shims so existing code that reads state.frame etc. still works ---
    @property
    def _active(self) -> SlotState:
        return self.slots[self.active_slot]

    @property
    def file_path(self) -> Path:
        return self._active.file_path

    @property
    def module(self) -> Any:
        return self._active.module

    @property
    def frame(self) -> Any:
        return self._active.frame

    @property
    def mesh_cache(self) -> Dict[str, MeshCacheEntry]:
        return self._active.mesh_cache

    def get_slot(self, slot: str) -> SlotState:
        if slot not in self.slots:
            raise KeyError(f"No slot named '{slot}'. Active slots: {list(self.slots.keys())}")
        return self.slots[slot]


def log_stderr(message: str) -> None:
    print(message, file=sys.stderr, flush=True)


def log_debug(message: str) -> None:
    """A line for looking into the runner, hidden in the Log tab unless it shows debug."""
    log_stderr(f"[debug] {message}")


def log_warning(message: str) -> None:
    """A warning in the view's log: the "[warn] " tag gives the line its level there."""
    log_stderr(f"[warn] {message}")


def log_error(message: str) -> None:
    """An error in the view's log, which fails an agent's build report."""
    log_stderr(f"[error] {message}")


# Serializes protocol writes from the main loop and job threads, so lines don't interleave.
_stdout_lock = threading.Lock()
# Where protocol messages go. main() keeps the real stdout here and sends sys.stdout to stderr,
# so a print from frame code on any thread lands in the log, not in the protocol.
_protocol_out: Optional[Any] = None


def emit_message(payload: Mapping[str, Any]) -> None:
    with _stdout_lock:
        print(json.dumps(payload), file=_protocol_out or sys.stdout, flush=True)


def serialize_sympy(obj: Any) -> Scalar:
    if hasattr(obj, "evalf"):
        return str(obj)
    if hasattr(obj, "__float__"):
        try:
            return float(obj)
        except Exception:
            return str(obj)
    return obj if isinstance(obj, (str, int, float, bool)) or obj is None else str(obj)


def serialize_vector(vec: Any) -> Any:
    if vec is None:
        return None
    try:
        return [serialize_sympy(vec[i, 0]) for i in range(vec.shape[0])]
    except Exception:
        return str(vec)


def _vector3_to_floats(vec: Any) -> list:
    """Return a 3x1 Matrix as a float triple."""
    return [float(vec[i, 0]) for i in range(3)]


def get_timber_display_name(timber: 'PerfectTimberWithin') -> str:
    if hasattr(timber, "ticket") and hasattr(timber.ticket, "path"):
        return timber.ticket.path
    name = getattr(timber, "name", None)
    return str(name) if name is not None else type(timber).__name__


def _compute_csg_depth(csg: 'CutCSG') -> int:
    from kumiki.csg.cutcsg import SolidUnion, Difference

    if isinstance(csg, SolidUnion):
        if not csg.children:
            return 1
        return 1 + max(_compute_csg_depth(child) for child in csg.children)

    if isinstance(csg, Difference):
        depths: List[int] = [_compute_csg_depth(csg.base)]
        depths.extend(_compute_csg_depth(child) for child in csg.subtract)
        return 1 + max(depths)

    return 1


def _count_csg_nodes_and_features(csg: 'CutCSG') -> Tuple[int, int]:
    """Return (node_count, named_feature_count) for the CSG tree."""
    from kumiki.csg.cutcsg import SolidUnion, Difference

    nodes = 1
    features = 0

    features += len(_declared_feature_names(csg))

    if isinstance(csg, SolidUnion):
        for child in csg.children:
            cn, cf = _count_csg_nodes_and_features(child)
            nodes += cn
            features += cf
    elif isinstance(csg, Difference):
        cn, cf = _count_csg_nodes_and_features(csg.base)
        nodes += cn
        features += cf
        for sub in csg.subtract:
            cn, cf = _count_csg_nodes_and_features(sub)
            nodes += cn
            features += cf

    return (nodes, features)


def serialize_cut_timber(cut_timber: 'CutTimber') -> TimberSummaryWire:
    timber = cut_timber.timber
    return {
        "name": get_timber_display_name(timber),
        "length": serialize_sympy(timber.length),
        "width": serialize_sympy(timber.size[0]),
        "height": serialize_sympy(timber.size[1]),
        "bottom_position": serialize_vector(timber.get_bottom_position_global()),
        "length_direction": serialize_vector(timber.get_length_direction_global()),
        "width_direction": serialize_vector(timber.get_width_direction_global()),
        "height_direction": serialize_vector(timber.get_height_direction_global()),
        "cuts_count": len(cut_timber.cuts) if hasattr(cut_timber, "cuts") else 0,
    }


def prism_to_mesh(prism: Any) -> MeshWire:
    """Return a RectangularPrism as flat vertex and index lists.

    Corners 0-3 are at start_distance and 4-7 at end_distance, each going (-,-), (+,-), (+,+), (-,+).
    """
    hw = float(prism.size[0]) / 2.0
    hh = float(prism.size[1]) / 2.0
    z0 = float(prism.start_distance) if prism.start_distance is not None else 0.0
    z1 = float(prism.end_distance) if prism.end_distance is not None else 0.0

    M = prism.transform.orientation.matrix
    P = prism.transform.position
    # Convert SymPy values to Python floats once
    m = [[float(M[r, c]) for c in range(3)] for r in range(3)]
    p = [float(P[0]), float(P[1]), float(P[2])]

    def g(x: float, y: float, z: float) -> list:
        return [
            p[0] + m[0][0] * x + m[0][1] * y + m[0][2] * z,
            p[1] + m[1][0] * x + m[1][1] * y + m[1][2] * z,
            p[2] + m[2][0] * x + m[2][1] * y + m[2][2] * z,
        ]

    verts = [
        g(-hw, -hh, z0),  # 0
        g( hw, -hh, z0),  # 1
        g( hw,  hh, z0),  # 2
        g(-hw,  hh, z0),  # 3
        g(-hw, -hh, z1),  # 4
        g( hw, -hh, z1),  # 5
        g( hw,  hh, z1),  # 6
        g(-hw,  hh, z1),  # 7
    ]

    # 12 triangles with outward-facing CCW normals (verified via cross-product)
    # Face naming matches kumiki.timber.TimberFace: RIGHT=+X, FRONT=+Y, LEFT=-X, BACK=-Y
    # (see RectangularPrismFeature.test_point_unbounded in kumiki/csg/cutcsg.py).
    indices = [
        0, 2, 1,   0, 3, 2,  # bottom (-Z face)
        4, 5, 6,   4, 6, 7,  # top    (+Z face)
        0, 1, 5,   0, 5, 4,  # back   (-Y face)
        3, 7, 6,   3, 6, 2,  # front  (+Y face)
        3, 0, 4,   3, 4, 7,  # left   (-X face)
        1, 2, 6,   1, 6, 5,  # right  (+X face)
    ]

    return {
        "vertices": [coord for v in verts for coord in v],  # flat [x0,y0,z0, x1,y1,z1, ...]
        "indices": indices,
    }


def _triangulate_local_csg(cut_timber: 'CutTimber', local_csg: 'CutCSG', analysis: Any = None) -> TriangulatedMesh:
    """Return a timber-local CSG triangulated, as flat vertex and index lists."""
    from kumiki.csg.cutcsg import adopt_csg
    from kumiki.rule import Transform
    from kumiki.csg.triangles import triangulate_cutcsg

    # The cut timber's own mesh is shared with its drawings through the analysis; older kumiki has neither.
    own_mesh = getattr(cut_timber, "get_triangle_mesh_global", None)
    if own_mesh is not None and local_csg is cut_timber.render_timber_with_cuts_csg_local():
        triangle_mesh = own_mesh(**_an(analysis))
    else:
        global_csg = adopt_csg(cut_timber.timber.transform, Transform.identity(), local_csg)
        triangle_mesh = triangulate_cutcsg(global_csg).mesh

    if triangle_mesh.vertices.size == 0 or triangle_mesh.faces.size == 0:
        raise RuntimeError("triangulate_cutcsg produced empty mesh")

    bounds = triangle_mesh.bounds
    if bounds is None:
        raise RuntimeError("triangulate_cutcsg produced mesh without bounds")

    return {
        "vertices": triangle_mesh.vertices.reshape(-1).tolist(),
        "indices": triangle_mesh.faces.reshape(-1).tolist(),
        "bounds": bounds,
        "jointFaces": _joint_faces(cut_timber, local_csg, triangle_mesh),
    }


def _joint_faces(cut_timber: 'CutTimber', local_csg: 'CutCSG', triangle_mesh: Any) -> Optional[List[int]]:
    """Return the indices of the mesh's triangles that a joint cut, or None on a kumiki that can't tell."""
    try:
        from kumiki.viewer.joint_faces import joint_face_triangles
    except ImportError:
        return None
    try:
        return joint_face_triangles(local_csg, cut_timber.timber.transform, triangle_mesh.triangles)
    except Exception as exc:  # noqa: BLE001 — best-effort optional payload
        log_warning(f"could not tell joint faces of {get_timber_display_name(cut_timber.timber)}: {exc}")
        return None


def _perfect_reference_outlines(
    timber: 'PerfectTimberWithin', root: 'CutCSG', centerplanes: bool, analysis: Any = None,
) -> List[PlaneOutlineWire]:
    """Return picking.perfect_reference_outlines as wire forms."""
    from kumiki.viewer.picking import perfect_reference_outlines

    return [{"normal": outline.normal, "positions": outline.positions, "feature": outline.feature}
            for outline in perfect_reference_outlines(timber, root, centerplanes, **_an(analysis))]


def drawing_lines(slot_state: 'SlotState', member_keys: Optional[Sequence[str]] = None) -> Dict[str, DrawingLinesWire]:
    """Return the lines drawings draw over each of `member_keys`' timbers (every timber, without), by key.

    A member that isn't a timber with a CSG, or whose lines fail, is left out.
    """
    found: Dict[str, DrawingLinesWire] = {}
    for key in list(slot_state.mesh_cache) if member_keys is None else member_keys:
        entry = slot_state.mesh_cache.get(key)
        if entry is None or entry.get("cut_timber") is None or entry.get("local_csg") is None:
            continue
        try:
            if "drawing_lines" not in entry:
                entry["drawing_lines"] = _work_out_drawing_lines(entry, analysis=slot_state.analysis)
            found[key] = entry["drawing_lines"]
        except Exception as exc:
            log_error(f"no drawing lines for {key}: {exc}")
    return found


def _work_out_drawing_lines(entry: MeshCacheEntry, analysis: Any = None) -> DrawingLinesWire:
    import numpy as np
    from kumiki.drawings.svg import hidden_xray_lines

    timber = entry["cut_timber"].timber
    root = entry["local_csg"]
    assert root is not None
    mesh = entry["mesh"]
    triangles = np.asarray(mesh["vertices"]).reshape(-1, 3)[np.asarray(mesh["indices"], dtype=int).reshape(-1, 3)]
    return {
        "centerplanes": _perfect_reference_outlines(timber, root, centerplanes=True, analysis=analysis),
        "xrayLines": [PlaneOutlineWire(normal=normal.tolist(), positions=lines.ravel().tolist())
                      for normal, lines in hidden_xray_lines(root, timber, triangles, **_an(analysis))],
        "perfectFaces": _perfect_reference_outlines(timber, root, centerplanes=False, analysis=analysis),
    }


def _base_member_payload(
    *,
    name: str,
    member_type: str,
    member_key: str,
    kumiki_id: int,
    tags: List[TagWire],
    vertices: List[float],
    indices: List[int],
    prism_length: Any,
    prism_width: Any,
    prism_height: Any,
    perfect_width: Any,
    perfect_height: Any,
    nominal_width: Any,
    nominal_height: Any,
) -> MemberMeshWire:
    """Return the member-mesh payload fields every serializer shares; callers add their own extras."""
    return {
        "name": name,
        "memberName": name,
        "memberType": member_type,
        "memberKey": member_key,
        "timberKey": member_key,
        "kumikiEphemeralId": kumiki_id,
        "tags": tags,
        "vertices": vertices,
        "indices": indices,
        "prism_length": round(float(prism_length), 6),
        "prism_width": round(float(prism_width), 6),
        "prism_height": round(float(prism_height), 6),
        "perfect_width": round(float(perfect_width), 6),
        "perfect_height": round(float(perfect_height), 6),
        "nominal_width": round(float(nominal_width), 6),
        "nominal_height": round(float(nominal_height), 6),
    }


def _cut_length(cut_timber: 'CutTimber') -> Optional[float]:
    """Return the timber's length after its end cuts (from its cropped bounding prism)."""
    try:
        prism = cut_timber.get_perfect_timber_within_bounding_box_prism()
        if prism.start_distance is None or prism.end_distance is None:
            return None
        return round(float(prism.end_distance - prism.start_distance), 6)
    except Exception as exc:
        log_warning(f"could not measure cut length: {exc}")
        return None


def _cut_timber_to_triangle_mesh_payload(
    cut_timber: 'CutTimber',
    local_csg: 'CutCSG',
    timber_key: str,
    analysis: Any = None,
) -> MemberMeshWire:
    from kumiki.drawings.reference_lines import reference_face_colors
    from kumiki.measuring import locate_face

    actual = _triangulate_local_csg(cut_timber, local_csg, analysis)
    vertices = actual["vertices"]
    indices = actual["indices"]
    joint_faces = actual["jointFaces"]
    dims = actual["bounds"][1] - actual["bounds"][0]

    timber = cut_timber.timber
    timber_tags = _serialize_timber_tags(getattr(timber, "ticket", None))
    perfect_size = timber.get_perfect_size()
    nominal_size = timber.get_rough_size()
    csg_nodes, csg_features = _count_csg_nodes_and_features(local_csg)
    timber_kumiki_id = int(timber.ticket.kumiki_id)
    timber_class = type(timber).__name__
    is_perfect = bool(timber.is_perfect_timber())
    # By class, since is_perfect_timber() is true for a RoundTimber whose diameter equals its size.
    non_rectangular_classes = ('RoundTimber', 'MeshTimber', 'STLTimber', 'RegularPolygonTimber')
    has_non_rectangular_actual = timber_class in non_rectangular_classes

    # Top-level vertices/indices remain the actual-geometry mesh for
    # backwards compatibility with viewers that pre-date the dual mesh.
    payload = _base_member_payload(
        name=get_timber_display_name(timber),
        member_type="timber",
        member_key=timber_key,
        kumiki_id=timber_kumiki_id,
        tags=timber_tags,
        vertices=vertices,
        indices=indices,
        prism_length=getattr(timber, "length", dims[2]),
        prism_width=getattr(timber, "size", [dims[0], dims[1]])[0],
        prism_height=getattr(timber, "size", [dims[0], dims[1]])[1],
        perfect_width=perfect_size[0],
        perfect_height=perfect_size[1],
        nominal_width=nominal_size[0],
        nominal_height=nominal_size[1],
    )
    payload.update(
        csg_nodes=csg_nodes,
        csg_features=csg_features,
        timberToWorld=[float(value) for value in timber.get_transform_matrix()],
        timberClass=timber_class,
        isPerfectTimber=is_perfect,
        cut_length=_cut_length(cut_timber),
    )

    planes: List[ReferenceFacePlane] = []
    for face, color in reference_face_colors(timber).items():
        plane = locate_face(timber, face)
        planes.append({"normal": _vector3_to_floats(plane.normal),
                       "offset": float(plane.point.dot(plane.normal)), "color": color})
    if planes:
        payload["referenceFacePlanes"] = planes
    if joint_faces is not None:
        payload["jointFaces"] = joint_faces

    if hasattr(timber, "needs_stl_placement"):
        payload["stlPlacement"] = {"needed": bool(timber.needs_stl_placement)}

    # For non-rectangular-actual timbers, also triangulate the perfect-AABB CSG
    # so the viewer can swap meshes locally without round-tripping to Python.
    if has_non_rectangular_actual:
        try:
            perfect_csg = cut_timber.render_perfect_timber_within_with_cuts_csg_local()
            perfect = _triangulate_local_csg(cut_timber, perfect_csg, analysis=analysis)
            payload["perfectTimberWithinVertices"] = perfect["vertices"]
            payload["perfectTimberWithinIndices"] = perfect["indices"]
            if perfect["jointFaces"] is not None:
                payload["perfectTimberWithinJointFaces"] = perfect["jointFaces"]
            payload["hasActualGeometryDifferentFromPerfect"] = True
        except Exception as exc:  # noqa: BLE001 — best-effort optional payload
            log_warning(
                f"failed to build perfect-AABB mesh for "
                f"{get_timber_display_name(timber)}: {exc}"
            )
            payload["hasActualGeometryDifferentFromPerfect"] = False
    else:
        payload["hasActualGeometryDifferentFromPerfect"] = False

    # No-joints box: the plain box cropped only by end-cut trims, for every timber shape.
    try:
        perfect_box_mesh = prism_to_mesh(cut_timber.get_perfect_timber_within_bounding_box_prism())
        payload["perfectBoxNoJointsVertices"] = perfect_box_mesh["vertices"]
        payload["perfectBoxNoJointsIndices"] = perfect_box_mesh["indices"]
    except Exception as exc:  # noqa: BLE001 — best-effort optional payload
        log_warning(
            f"failed to build perfect-box-no-joints mesh for "
            f"{get_timber_display_name(timber)}: {exc}"
        )

    try:
        rough_box_mesh = prism_to_mesh(cut_timber.get_rough_bounding_box_prism())
        payload["roughBoxNoJointsVertices"] = rough_box_mesh["vertices"]
        payload["roughBoxNoJointsIndices"] = rough_box_mesh["indices"]
    except Exception as exc:  # noqa: BLE001 — best-effort optional payload
        log_warning(
            f"failed to build rough-box-no-joints mesh for "
            f"{get_timber_display_name(timber)}: {exc}"
        )

    return payload


def _accessory_to_triangle_mesh_payload(
    accessory: 'Accessory',
    local_csg: 'CutCSG',
    accessory_key: str,
    accessory_name: str,
) -> MemberMeshWire:
    import math

    from kumiki.csg.cutcsg import Cylinder, adopt_csg
    from kumiki.rule import Transform
    from kumiki.csg.triangles import triangulate_cutcsg

    # Accessory itself declares no transform; the kinds placed in the world do.
    placed = getattr(accessory, "transform", None)
    if placed is not None:
        global_csg = adopt_csg(placed, Transform.identity(), local_csg)
    else:
        # Accessories that already carry global-space CSG (e.g. CSGAccessory)
        # do not need an additional transform adoption.
        global_csg = local_csg
    triangle_mesh = triangulate_cutcsg(global_csg).mesh

    vertices = triangle_mesh.vertices.reshape(-1).tolist()
    indices = triangle_mesh.faces.reshape(-1).tolist()

    bounds = triangle_mesh.bounds
    dims = bounds[1] - bounds[0]

    accessory_kumiki_id = int(accessory.ticket.kumiki_id) if getattr(accessory, "ticket", None) is not None else 0
    payload = _base_member_payload(
        name=accessory_name,
        member_type="accessory",
        member_key=accessory_key,
        kumiki_id=accessory_kumiki_id,
        # Only timbers carry tags; an accessory has just its material.
        tags=_serialize_timber_tags(getattr(accessory, "ticket", None)),
        vertices=vertices,
        indices=indices,
        prism_length=dims[2],
        prism_width=dims[0],
        prism_height=dims[1],
        perfect_width=dims[0],
        perfect_height=dims[1],
        nominal_width=dims[0],
        nominal_height=dims[1],
    )

    # Round accessories: send the cylinder so the viewer can draw its silhouette lines
    # (updateCylinderSilhouettes in viewer-app.js).
    if (
        isinstance(global_csg, Cylinder)
        and global_csg.start_distance is not None
        and global_csg.end_distance is not None
    ):
        axis = _vector3_to_floats(global_csg.axis_direction)
        axis_len = math.sqrt(sum(c * c for c in axis)) or 1.0
        axis = [c / axis_len for c in axis]
        position = _vector3_to_floats(global_csg.position)
        start = float(global_csg.start_distance)
        end = float(global_csg.end_distance)
        payload["cylinderAxis"] = {
            "axisStart": [position[i] + axis[i] * start for i in range(3)],
            "axisEnd": [position[i] + axis[i] * end for i in range(3)],
            "radius": float(global_csg.radius),
        }

    return payload


def _cut_timber_to_bbox_mesh_payload(
    cut_timber: 'CutTimber',
    timber_key: str,
) -> MemberMeshWire:
    """Return a fallback mesh payload from a cut timber's bounding prism, without boolean triangulation.

    Untested; the box may not be oriented correctly.
    """
    timber = cut_timber.timber
    timber_tags = _serialize_timber_tags(getattr(timber, "ticket", None))
    perfect_size = timber.get_perfect_size()
    nominal_size = timber.get_rough_size()
    prism = cut_timber.get_perfect_timber_within_bounding_box_prism()
    mesh = prism_to_mesh(prism)

    csg_nodes, csg_features = _count_csg_nodes_and_features(cut_timber.render_timber_with_cuts_csg_local())
    timber_kumiki_id = int(timber.ticket.kumiki_id)
    timber_class = type(timber).__name__
    is_perfect = bool(timber.is_perfect_timber())
    payload = _base_member_payload(
        name=get_timber_display_name(timber),
        member_type="timber",
        member_key=timber_key,
        kumiki_id=timber_kumiki_id,
        tags=timber_tags,
        vertices=mesh["vertices"],
        indices=mesh["indices"],
        prism_length=getattr(timber, "length", 0.0),
        prism_width=getattr(timber, "size", [0.0, 0.0])[0],
        prism_height=getattr(timber, "size", [0.0, 0.0])[1],
        perfect_width=perfect_size[0],
        perfect_height=perfect_size[1],
        nominal_width=nominal_size[0],
        nominal_height=nominal_size[1],
    )
    payload.update(
        csg_nodes=csg_nodes,
        csg_features=csg_features,
        meshSource="bounding-prism-fallback",
        timberToWorld=[float(value) for value in timber.get_transform_matrix()],
        timberClass=timber_class,
        isPerfectTimber=is_perfect,
        hasActualGeometryDifferentFromPerfect=False,
        cut_length=_cut_length(cut_timber),
    )
    return payload


def _add_material_color(payload: MemberMeshWire, frame: 'Frame', member: Any) -> None:
    """Set the payload's materialColor when the timber or accessory is made of something with a color."""
    # kumiki 0.9.20 and before has no materials. Remove this guard, and the one below, once
    # kumikiMinimum in package.json is 0.9.21 or newer (written 2026-12; fine to drop after a few months).
    try:
        from kumiki.materials import MaterialType

        info = frame.get_material_info_for(member)
    except (ImportError, AttributeError):
        return
    if info is None or info.color is None:
        return
    payload["materialColor"] = {"color": f"#{info.color.rrggbb}", "wood": info.type is MaterialType.WOOD}


def _warn_of_unknown_materials(frame: 'Frame') -> None:
    """Log one warning naming the materials the frame's members are made of that its material database doesn't know."""
    try:
        names = [material.name for material in frame.unknown_materials()]
    except AttributeError:  # kumiki 0.9.20 and before; see _add_material_color
        return
    if names:
        log_warning(f"no material named {', '.join(names)} in the frame's material database; what is made of it is shown in the theme's color")


def build_real_geometry(state: RunnerState, slot_state: Optional['SlotState'] = None) -> FrameGeometryWire:
    """Return triangle mesh payloads for every cut timber and accessory."""
    ss = slot_state if slot_state is not None else state._active
    frame = ss.frame
    meshes: List[MemberMeshWire] = []
    changed_keys: List[str] = []
    remesh_metrics: List[RemeshMetricWire] = []
    seen_keys = set()
    key_counts: Dict[str, int] = {}
    # The timbers left out, by why: one line for many timbers that fail the same way.
    skipped: Dict[str, List[str]] = {}

    for cut_timber in frame.cut_timbers:
        try:
            timber = cut_timber.timber
            key_base = get_timber_display_name(timber)

            occurrence = key_counts.get(key_base, 0)
            key_counts[key_base] = occurrence + 1
            timber_key = f"{key_base}#{occurrence}"

            local_csg = cut_timber.render_timber_with_cuts_csg_local()

            remesh_t0 = time.monotonic()
            csg_depth = _compute_csg_depth(local_csg)
            mesh_payload = _cut_timber_to_triangle_mesh_payload(
                cut_timber,
                local_csg,
                timber_key,
                ss.analysis,
            )
            _add_material_color(mesh_payload, frame, timber)
            remesh_s = time.monotonic() - remesh_t0
            triangle_count = len(mesh_payload.get("indices", [])) // 3
            ss.mesh_cache[timber_key] = {
                "mesh": mesh_payload,
                "local_csg": local_csg,
                "cut_timber": cut_timber,
            }
            changed_keys.append(timber_key)
            remesh_metrics.append({
                "timberKey": timber_key,
                "remesh_s": remesh_s,
                "csg_depth": csg_depth,
                "triangle_count": triangle_count,
            })

            meshes.append(mesh_payload)
            seen_keys.add(timber_key)
        except Exception as exc:
            triangulation_empty_or_invalid = (
                "triangulate_cutcsg produced empty mesh" in str(exc)
                or "triangulate_cutcsg produced mesh without bounds" in str(exc)
                or "'NoneType' object is not subscriptable" in str(exc)
            )

            if triangulation_empty_or_invalid:
                try:
                    mesh_payload = _cut_timber_to_bbox_mesh_payload(cut_timber, timber_key)
                    _add_material_color(mesh_payload, frame, cut_timber.timber)
                    triangle_count = len(mesh_payload.get("indices", [])) // 3
                    ss.mesh_cache[timber_key] = {
                        "mesh": mesh_payload,
                        "local_csg": None,
                        "cut_timber": cut_timber,
                    }
                    changed_keys.append(timber_key)
                    remesh_metrics.append({
                        "timberKey": timber_key,
                        "remesh_s": 0.0,
                        "csg_depth": 1,
                        "triangle_count": triangle_count,
                    })

                    meshes.append(mesh_payload)
                    seen_keys.add(timber_key)
                    log_warning(
                        "triangulation produced empty/invalid mesh; "
                        f"rendered fallback bounding prism for {get_timber_display_name(cut_timber.timber)}"
                    )
                    continue
                except Exception as fallback_exc:
                    log_warning(
                        f"fallback geometry failed for {get_timber_display_name(cut_timber.timber)}: {fallback_exc}"
                    )

            skipped.setdefault(str(exc), []).append(get_timber_display_name(cut_timber.timber))

    _warn_of_unknown_materials(frame)

    for why, names in skipped.items():
        shown = ", ".join(names[:5]) + (f" and {len(names) - 5} more" if len(names) > 5 else "")
        log_error(f"skipping geometry for {shown}: {why}" if len(names) == 1
                  else f"skipping geometry for {len(names)} timbers ({shown}): {why}")

    accessories = list(frame.accessories) if hasattr(frame, "accessories") and frame.accessories else []
    for accessory in accessories:
        try:
            accessory_type = type(accessory).__name__
            key_base = f"accessory:{accessory_type}"

            occurrence = key_counts.get(key_base, 0)
            key_counts[key_base] = occurrence + 1
            accessory_key = f"{key_base}#{occurrence}"
            accessory_name = f"{accessory_type} {occurrence + 1}"

            local_csg = accessory.get_csg_local()

            remesh_t0 = time.monotonic()
            csg_depth = _compute_csg_depth(local_csg)
            mesh_payload = _accessory_to_triangle_mesh_payload(
                accessory,
                local_csg,
                accessory_key,
                accessory_name,
            )
            _add_material_color(mesh_payload, frame, accessory)
            remesh_s = time.monotonic() - remesh_t0
            triangle_count = len(mesh_payload.get("indices", [])) // 3
            ss.mesh_cache[accessory_key] = {
                "mesh": mesh_payload,
            }
            changed_keys.append(accessory_key)
            remesh_metrics.append({
                "timberKey": accessory_key,
                "memberType": "accessory",
                "remesh_s": remesh_s,
                "csg_depth": csg_depth,
                "triangle_count": triangle_count,
            })

            meshes.append(mesh_payload)
            seen_keys.add(accessory_key)
        except Exception as exc:
            log_warning(f"skipping geometry for accessory {type(accessory).__name__}: {exc}")

    for key, _, _, mesh_payload in getattr(ss, "extra_accessories", ()):
        ss.mesh_cache[key] = {"mesh": mesh_payload}
        meshes.append(mesh_payload)
        seen_keys.add(key)

    removed_keys: List[str] = []
    for cached_key in list(ss.mesh_cache.keys()):
        if cached_key not in seen_keys:
            removed_keys.append(cached_key)
            del ss.mesh_cache[cached_key]

    # Footprints are flat polygons in the XY (z=0) ground plane. We send their corners (as
    # [x, y, 0] points) and let the viewer build a light fill + darkened edge.
    footprints_payload: List[FootprintWire] = []
    frame_footprints = list(getattr(frame, "footprints", None) or [])
    for index, footprint in enumerate(frame_footprints):
        try:
            corners = []
            for corner in footprint.corners:
                corners.append([float(corner[0]), float(corner[1]), 0.0])
            footprints_payload.append({
                "key": f"footprint#{index}",
                "corners": corners,
            })
        except Exception as exc:
            log_warning(f"skipping footprint {index}: {exc}")

    return {
        "kind": "triangle-geometry",
        "meshes": meshes,
        "footprints": footprints_payload,
        "changedKeys": changed_keys,
        "removedKeys": removed_keys,
        "remeshMetrics": remesh_metrics,
        "counts": {
            "totalTimbers": len(meshes),
            "changedTimbers": len(changed_keys),
            "removedTimbers": len(removed_keys),
            "totalAccessories": len(accessories),
            "totalMembers": len(meshes),
        },
    }


def serialize_frame(frame: 'Frame') -> FrameSummaryWire:
    accessories = list(frame.accessories) if hasattr(frame, "accessories") and frame.accessories else []
    timbers = [serialize_cut_timber(cut_timber) for cut_timber in frame.cut_timbers]
    return {
        "name": frame.name if hasattr(frame, "name") else None,
        "timber_count": len(frame.cut_timbers),
        "accessories_count": len(accessories),
        "timbers": timbers,
        "accessories": [
            {
                "type": type(accessory).__name__,
            }
            for accessory in accessories
        ],
    }


def _assign_member_keys(frame: 'Frame') -> Tuple[List[TimberEntry], List[AccessoryEntry]]:
    """Return (timber_entries, accessory_entries) with the memberKeys build_real_geometry uses, in stable order."""
    timber_entries: List[TimberEntry] = []
    accessory_entries: List[AccessoryEntry] = []
    key_counts: Dict[str, int] = {}

    for cut_timber in frame.cut_timbers:
        timber = cut_timber.timber
        display = get_timber_display_name(timber)
        occurrence = key_counts.get(display, 0)
        key_counts[display] = occurrence + 1
        member_key = f"{display}#{occurrence}"
        timber_entries.append({
            "memberKey": member_key,
            "kumikiEphemeralId": int(timber.ticket.kumiki_id),
            "timber": timber,
            "cutTimber": cut_timber,
            "displayName": display,
        })

    accessories = list(frame.accessories) if hasattr(frame, "accessories") and frame.accessories else []
    for accessory in accessories:
        accessory_type = type(accessory).__name__
        key_base = f"accessory:{accessory_type}"
        occurrence = key_counts.get(key_base, 0)
        key_counts[key_base] = occurrence + 1
        member_key = f"{key_base}#{occurrence}"
        ticket = getattr(accessory, "ticket", None)
        kumiki_id = int(ticket.kumiki_id) if ticket is not None else 0
        ticket_name = getattr(ticket, "name", None) if ticket is not None else None
        display = ticket_name if ticket_name and ticket_name != "[no-name]" else f"{accessory_type} {occurrence + 1}"
        accessory_entries.append({
            "memberKey": member_key,
            "kumikiEphemeralId": kumiki_id,
            "accessory": accessory,
            "displayName": display,
            "type": accessory_type,
        })

    return timber_entries, accessory_entries


def _serialize_cutting_summary(cut_timber: 'CutTimber') -> List[CuttingSummaryWire]:
    from kumiki.csg.feature_paths import label_name
    cuts_meta: List[CuttingSummaryWire] = []
    cuts = list(getattr(cut_timber, "cuts", []) or [])
    for idx, cut in enumerate(cuts):
        label = label_name(cut)
        has_csg = getattr(cut, "negative_csg", None) is not None
        has_top = getattr(cut, "maybe_top_end_cut_distance_from_bottom", None) is not None
        has_bot = getattr(cut, "maybe_bottom_end_cut_distance_from_bottom", None) is not None
        if label and isinstance(label, str):
            display = label
        elif has_csg:
            display = f"cut {idx + 1}"
        elif has_top or has_bot:
            display = f"end-cut {idx + 1}"
        else:
            display = f"cut {idx + 1}"
        cuts_meta.append({
            "cutIndex": idx,
            "label": label,
            "hasCSG": has_csg,
            "hasEndCut": has_top or has_bot,
            "displayName": display,
        })
    return cuts_meta


def _timber_tag_kinds() -> List[Tuple[type, str]]:
    """Return the tag classes with their wire names, most specific first. Imported per call so reloads match."""
    from kumiki.ticket import GenericTag, MemberTag, SliceTag

    return [(SliceTag, "slice"), (MemberTag, "member"), (GenericTag, "generic")]


def _serialize_timber_tags(ticket: Optional['Ticket']) -> List[TagWire]:
    """Return a ticket's tags as {"kind", "name"}, sorted, its material among them as kind "material".

    Unknown tag classes are skipped with a warning.
    """
    raw_tags = getattr(ticket, "tags", ())
    if not isinstance(raw_tags, (list, tuple)):
        return []

    kinds = _timber_tag_kinds()
    tags: List[TagWire] = []
    # A string or None in kumiki 0.9.20 and before, where nothing read it.
    material = getattr(getattr(ticket, "material", None), "name", None)
    if material is not None:
        tags.append({"kind": "material", "name": material})
    seen: set[Tuple[str, str]] = set()
    for tag in raw_tags:
        if isinstance(tag, str):
            kind, name = "generic", tag
        else:
            kind = next((wire for cls, wire in kinds if isinstance(tag, cls)), "")
            if not kind:
                log_warning(f"skipping tag of unknown kind {type(tag).__name__}")
                continue
            name = getattr(tag, "name", "")
        if not isinstance(name, str):
            continue
        name = name.strip()
        if not name or (kind, name) in seen:
            continue
        seen.add((kind, name))
        tags.append({"kind": kind, "name": name})
    tags.sort(key=lambda tag: (tag["kind"], tag["name"]))
    return tags


# --- drawings ---------------------------------------------------------------
#
# TESTING SCAFFOLDING. This builds one hard-coded drawing so the viewer's
# multi-viewport path has something to render before real drawing sets exist.
# Nothing in kumiki produces or stores it, no UI creates it, and it is expected
# to be deleted once drawings are authored for real.


# Camera frames, in kumiki world axes (Z up, +Y north, +X east). `look` is the
# direction the camera faces; the viewer derives the position back along it, so
# a frame is purely an orientation. right x up == -look, matching a camera that
# looks down its own -Z.
_DEBUG_DRAWING_VIEWS: List[Tuple[str, List[float], List[float], List[float]]] = [
    # id        right          up             look
    ("front", [1.0, 0.0, 0.0], [0.0, 0.0, 1.0], [0.0, 1.0, 0.0]),
    ("top", [1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, -1.0]),
    ("right", [0.0, 1.0, 0.0], [0.0, 0.0, 1.0], [-1.0, 0.0, 0.0]),
]

# A3 landscape, in metres. Customizable per drawing in the real thing; this one
# is scaffolding, so it just picks a common sheet.
_DEBUG_DRAWING_PAGE: PageWire = {"width": 0.420, "height": 0.297}

def _placed_by_role(
    viewports: Sequence['Viewport'], ids: Mapping[str, 'ViewportId'], page: PageWire,
) -> Dict[str, 'PlacedViewport']:
    """Return a drawing's viewports laid out on `page`, keyed by role via `ids`."""
    from kumiki.drawings.drawing import Page, viewport_names
    from kumiki.drawings.layout import resolve_viewports

    placed = {str(view.id): view
              for view in resolve_viewports(viewports, Page(page["width"], page["height"]))}
    names = viewport_names(viewports)
    return {role: placed[names.get(str(viewport_id), str(viewport_id))] for role, viewport_id in ids.items()}


def _viewport_spec(
    placed: 'PlacedViewport', *, locked: bool, projection: str, camera: CameraWire,
    orbit: Optional[OrbitWire] = None,
) -> ViewportWire:
    """Return the wire form of a placed viewport."""
    spec: ViewportWire = {"id": str(placed.id), "name": placed.label, "rect": list(placed.rect),
                          "locked": locked, "projection": projection, "camera": camera}
    if orbit is not None:
        spec["orbit"] = orbit
    return spec


def _viewport_aspect(rect: List[float], page: PageWire) -> float:
    """Return a viewport's aspect: its share of the sheet times the sheet's aspect."""
    height = rect[3] * page["height"]
    return (rect[2] * page["width"]) / height if height > 0 else 1.0


def _dot(a: List[float], b: List[float]) -> float:
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def build_default_drawing_for_debugging(frame: 'Frame', analysis: Any = None) -> DrawingWire:
    """Return a four-viewport debug scene over the whole frame: three locked elevations and a free preview."""
    from kumiki.drawings.kigumi_drawing_view_helpers import orient_by_search, view_extent, world_bounds, world_box
    from kumiki.drawings.drawing import ELEVATION_IDS, elevation_viewports

    centre, half_size = world_bounds(frame.cut_timbers, **_an(analysis))
    placed = _placed_by_role(elevation_viewports(), ELEVATION_IDS, _DEBUG_DRAWING_PAGE)
    viewports: List[ViewportWire] = []
    for view_id, right, up, look in _DEBUG_DRAWING_VIEWS:
        rect = list(placed[view_id].rect)
        viewport = _viewport_spec(
            placed[view_id],
            locked=True,
            projection="orthographic",
            camera={
                "right": right,
                "up": up,
                "look": look,
                "target": centre,
                "extent": view_extent(half_size, right, up, _viewport_aspect(rect, _DEBUG_DRAWING_PAGE)),
            },
        )
        # Every timber, which is also what a scene defaults to; spelled out
        # because a real drawing is the interesting case and would not.
        viewport.update(members=None, ghostOthers=True, measurements=[])
        viewports.append(viewport)

    viewports.append(_preview_viewport(
        placed["preview"], world_box(centre, half_size), _DEBUG_DRAWING_PAGE,
        {"mode": "free"}, orient_by_search,
    ))

    return {
        "id": "debug-default-drawing",
        # The sheet these sit on. Rects above are fractions of it, so the four
        # views tile an A3 page rather than the window.
        "page": PageWire(**_DEBUG_DRAWING_PAGE),
        # A drawing shows no camera gizmos.
        "cameraControls": [],
        "viewports": viewports,
    }


# A3 landscape, in metres. Fixed for now; the page is meant to be the drawing's
# to choose, and this is where that choice will arrive from.
_SELECTION_DRAWING_PAGE: PageWire = {"width": 0.420, "height": 0.297}

SELECTION_DRAWING_ID = "selection-drawing"

#: The reserved drawing holding the 3D view's measurements. Its one viewport has no camera; each
#: measurement carries its own plane.
THREE_D_MEASUREMENTS_ID = "three-d-measurements"
THREE_D_MEASUREMENTS_VIEWPORT = "main"

# One timber gets its four long faces rolled out down the left of the sheet,
# with a live preview beside them -- the shop drawing for a single piece. Which
# face each view looks at, in the timber's own frame, going around it.
_LONG_FACE_VIEWS: List[Tuple[str, str, int]] = [
    # id       axis      sign
    ("front", "height", 1),
    ("right", "width", 1),
    ("back", "height", -1),
    ("left", "width", -1),
]



def _normalize(vec: List[float]) -> List[float]:
    length = math.sqrt(sum(component * component for component in vec))
    return [component / length for component in vec] if length > 0 else [0.0, 0.0, 1.0]


def _preview_viewport(
    placed: 'PlacedViewport',
    box: 'OrientedBox',
    page: PageWire,
    orbit: OrbitWire,
    orient: Callable[['OrientedBox', float], 'CameraFrame'],
) -> ViewportWire:
    """Return the 3D preview viewport aimed at what is drawn, angled by `orient` and limited by `orbit`."""
    from kumiki.drawings.kigumi_drawing_view_helpers import preview_extent

    rect = list(placed.rect)
    aspect = _viewport_aspect(rect, page)
    frame = orient(box, aspect)
    centre = box.centre
    return _viewport_spec(
        placed,
        locked=False,
        projection="perspective",
        orbit=orbit,
        camera={
            **frame.as_dict(),
            "target": centre,
            "extent": preview_extent(box, frame, aspect),
        },
    )


def _long_face_viewports(entry: TimberEntry, page: PageWire,
                         placed_by_role: Dict[str, 'PlacedViewport'], analysis: Any = None) -> List[ViewportWire]:
    """Return four viewports, each square-on to one long face of a timber."""
    timber = entry["timber"]
    along = _vector3_to_floats(timber.get_length_direction_global())
    axes = {
        "width": _vector3_to_floats(timber.get_width_direction_global()),
        "height": _vector3_to_floats(timber.get_height_direction_global()),
    }
    from kumiki.drawings.kigumi_drawing_view_helpers import camera_looking_at_face, view_extent, world_bounds

    centre, half_size = world_bounds([entry["cutTimber"]], **_an(analysis))

    viewports: List[ViewportWire] = []
    for view_id, axis_name, sign in _LONG_FACE_VIEWS:
        if view_id not in placed_by_role:
            continue
        normal = [component * sign for component in axes[axis_name]]
        frame = camera_looking_at_face(normal, along)
        placed = placed_by_role[view_id]
        rect = list(placed.rect)
        viewports.append(_viewport_spec(
            placed,
            locked=True,
            projection="orthographic",
            camera={
                **frame.as_dict(),
                "target": centre,
                "extent": view_extent(half_size, frame.right, frame.up, _viewport_aspect(rect, page)),
            },
        ))
    return viewports


def _world_elevation_viewports(
    entries: List[TimberEntry], page: PageWire, placed_by_role: Dict[str, 'PlacedViewport'], analysis: Any = None,
) -> List[ViewportWire]:
    """Return front, top and right world elevations of a group of members."""
    from kumiki.drawings.kigumi_drawing_view_helpers import view_extent, world_bounds

    centre, half_size = world_bounds([entry["cutTimber"] for entry in entries], **_an(analysis))
    viewports: List[ViewportWire] = []
    for view_id, right, up, look in _DEBUG_DRAWING_VIEWS:
        if view_id not in placed_by_role:
            continue
        placed = placed_by_role[view_id]
        rect = list(placed.rect)
        viewports.append(_viewport_spec(
            placed,
            locked=True,
            projection="orthographic",
            camera={
                "right": right,
                "up": up,
                "look": look,
                "target": centre,
                "extent": view_extent(half_size, right, up, _viewport_aspect(rect, page)),
            },
        ))
    return viewports


def _placed_by_label(
    layout: Sequence['Viewport'], page: PageWire,
) -> Tuple[Dict[str, 'PlacedViewport'], List['PlacedViewport']]:
    """Return `layout`'s leaves on `page`: those without a camera keyed by lowercased label, and those with one."""
    from kumiki.drawings.drawing import Page
    from kumiki.drawings.layout import resolve_viewports

    by_label: Dict[str, 'PlacedViewport'] = {}
    custom: List['PlacedViewport'] = []
    for placed in resolve_viewports(layout, Page(page["width"], page["height"])):
        if placed.viewport.camera is not None:
            custom.append(placed)
        elif placed.label:
            by_label[placed.label.lower()] = placed
    return by_label, custom


def _custom_camera_viewport(
    placed: 'PlacedViewport', centre: List[float], half_size: List[float], page: PageWire,
) -> ViewportWire:
    """Return a locked orthographic viewport looking along its own camera at what is drawn."""
    from kumiki.drawings.kigumi_drawing_view_helpers import view_extent

    from kumiki.drawings.measure import ViewAxes

    camera = placed.viewport.camera
    assert camera is not None, "only a viewport with a camera of its own is placed here"
    # A View carries its own scale and centre; bare ViewAxes fit what is drawn.
    if isinstance(camera, ViewAxes):
        axes, scale, at = camera, None, None
    else:
        axes, scale, at = camera.axes, camera.scale, camera.centre
    right, up, look = (_normalize(_vector3_to_floats(axis)) for axis in (axes.right, axes.up, axes.look))
    extent = (placed.rect[3] * page["height"] / (2 * float(scale)) if scale is not None
              else view_extent(half_size, right, up, _viewport_aspect(list(placed.rect), page)))
    return _viewport_spec(
        placed,
        locked=True,
        projection="orthographic",
        camera={
            "right": right,
            "up": up,
            "look": look,
            "target": _vector3_to_floats(at) if at is not None else centre,
            "extent": extent,
        },
    )


def _unique_drawing_id(base: str, taken: set) -> str:
    """Return a drawing id not already in use."""
    candidate = base
    suffix = 2
    while candidate in taken:
        candidate = f"{base} ({suffix})"
        suffix += 1
    return candidate


def _selection_drawing_name(entries: List[TimberEntry], total: int) -> str:
    """Return a default drawing name: the piece's name, or a count of members."""
    if len(entries) == 1:
        return entries[0]["displayName"]
    if not entries:
        return f"whole frame ({total})"
    return f"{len(entries)} members"


def create_drawing_from_selection(frame: 'Frame', member_keys: List[str],
                                  layout: Optional[Sequence['Viewport']] = None, analysis: Any = None) -> DrawingWire:
    """Return a drawing of the selected members.

    One timber gets a shop drawing (four long faces and a preview); several get world elevations.
    Other timbers stay in the scene, ghosted. `layout` replaces the default viewports: a leaf with
    a camera looks along it, and the others take the default view their label names
    ("Front", "Top", "Preview", ...).
    """
    from kumiki.drawings.kigumi_drawing_view_helpers import orient_by_search, orient_from_box, timber_box, world_bounds, world_box
    from kumiki.drawings.layout import layout_to_wire

    page = PageWire(**_SELECTION_DRAWING_PAGE)
    timber_entries, _ = _assign_member_keys(frame)
    wanted = list(member_keys or [])
    by_key = {entry["memberKey"]: entry for entry in timber_entries}
    entries = [by_key[key] for key in wanted if key in by_key]

    drawn = entries or timber_entries
    centre, half_size = world_bounds([entry["cutTimber"] for entry in drawn], **_an(analysis))

    placed_custom: List['PlacedViewport'] = []
    if layout is not None:
        placed, placed_custom = _placed_by_label(layout, page)
    if len(entries) == 1:
        from kumiki.drawings.drawing import SHOP_DRAWING_IDS, shop_drawing_viewports
        if layout is None:
            layout = shop_drawing_viewports()
            placed = _placed_by_role(layout, SHOP_DRAWING_IDS, page)
        viewports = _long_face_viewports(entries[0], page, placed, analysis=analysis)
        # One piece: oriented from its own box rather than the world box it
        # happens to occupy, and turned about its own length, so it can be
        # looked at from every side without ever being tumbled out of the
        # attitude it is drawn in.
        preview_box = timber_box(entries[0]["cutTimber"], **_an(analysis))
        orient = orient_from_box
        orbit = OrbitWire(mode="axis", axis=list(preview_box.axes[0]))
    else:
        # No selection is treated as the whole frame, so asking for a drawing
        # before selecting anything gives you something rather than nothing.
        from kumiki.drawings.drawing import ELEVATION_IDS, elevation_viewports
        if layout is None:
            layout = elevation_viewports()
            placed = _placed_by_role(layout, ELEVATION_IDS, page)
        viewports = _world_elevation_viewports(entries or timber_entries, page, placed, analysis=analysis)
        # Several pieces have no length of their own to speak of, so the angle
        # is searched for -- and kept upright, since which way is up is part of
        # what a preview of an assembly is telling you.
        preview_box = world_box(centre, half_size)
        orient = orient_by_search
        orbit = OrbitWire(mode="free")

    viewports += [_custom_camera_viewport(one, centre, half_size, page) for one in placed_custom]
    members = [entry["memberKey"] for entry in entries]
    for viewport in viewports:
        viewport["members"] = members or None
        viewport["ghostOthers"] = True
        viewport["measurements"] = []
    if "preview" in placed:
        viewports.append(_preview_viewport(placed["preview"], preview_box, page, orbit, orient))

    return {
        "id": SELECTION_DRAWING_ID,
        "name": _selection_drawing_name(entries, len(timber_entries)),
        "members": members,
        "page": page,
        # A drawing shows no camera gizmos.
        "cameraControls": [],
        "viewports": viewports,
        "layout": layout_to_wire(layout or ()),
    }


# --- where drawings come from ------------------------------------------------
#
# Code (Frame.drawings) and the drawings file, which may override those and add its own.
# Each drawing carries which it came from.

ORIGIN_CODE = "code"
ORIGIN_OVERRIDDEN = "overridden"
ORIGIN_FILE = "file"
# A code measurement the file has deleted. Still listed -- greyed, to be put back -- but not drawn.
ORIGIN_DELETED = "deleted"


# --- measurements -----------------------------------------------------------
#
# A file measurement overrides a code one with the same identity.

MEASURE_SUPPRESSED: Final = "suppressed"

# Warned about once per parse rather than per duplicate: a hand-edited file with
# a repeated entry would otherwise fill the log with the same sentence.
_duplicate_warning_given = False


def _measure_pair_identity(measure: MeasureWire) -> Tuple[Tuple, Tuple]:
    """Return a wire measurement's pair identity (kumiki's pair_identity)."""
    from kumiki.drawings.measure import pair_identity
    return pair_identity(deserialize_feature_path(measure.get("a")), deserialize_feature_path(measure.get("b")))


def _measure_identity(measure: MeasureWire) -> Tuple[Tuple, Tuple, Tuple, str]:
    """Return a wire measurement's identity within its viewport (kumiki's measurement_identity)."""
    from kumiki.drawings.measure import MeasurementKind, measurement_identity

    kind = measure.get("kind")
    return measurement_identity(_measure_pair_identity(measure),
                                MeasurementKind.from_wire(kind) if kind else None, measure.get("measureId"))


def serialize_feature_path(path: 'FeaturePath') -> AnchorWire:
    """Return a FeaturePath's wire form (kumiki.csg.feature_paths)."""
    from kumiki.csg.feature_paths import serialize_feature_path as serialize
    return cast(AnchorWire, serialize(path))


def deserialize_feature_path(source: Any) -> Optional['FeaturePath']:
    """Parse a FeaturePath from its wire form, or None."""
    from kumiki.csg.feature_paths import deserialize_feature_path as deserialize
    return deserialize(source)


# --- the plane a measurement is taken on -------------------------------------
#
# Each measurement's own, not the viewport camera's (which orbits in 3D).

def _derivation_wire(
    local_csg: 'CutCSG', feature_hits: List['OwnedFeatureHit'], feature: Optional['CSGFeature'], analysis: Any = None,
) -> Optional[DerivationWire]:
    """Return a derived feature's owner path and parents as wire forms."""
    from kumiki.viewer.picking import derivation

    found = derivation(local_csg, feature_hits, feature, **_an(analysis))
    if found is None:
        return None
    return {"ownerPath": found.owner_path,
            "parents": [{"path": path, "name": name} for path, name in found.parents]}


def _sight_blocker(
    ss: 'SlotState', own: 'CutTimber', own_root: 'CutCSG', payload: PickRequest, direction: 'Float3', *, through_own: bool = False,
) -> Callable[['Float3'], bool]:
    """Return `blocked(place)`: whether a drawn member hides `place` (in `own`'s local space) from the camera.

    The members considered are the request's `drawnMembers` (all if None), including `own`.
    """
    from kumiki.viewer.picking import sight_blocker

    drawn = payload.get("drawnMembers")
    occluders = ([] if through_own else [(own_root, own.timber.transform)]) + [
        (cast('CutCSG', entry["local_csg"]), entry["cut_timber"].timber.transform)
        for key, entry in ss.mesh_cache.items()
        if entry.get("cut_timber") is not None and entry.get("cut_timber") is not own
        and entry.get("local_csg") is not None and (drawn is None or key in drawn)]
    return sight_blocker(own.timber.transform, occluders, direction, **_an(ss.analysis))


def _pick_verdict(
    state: RunnerState, located_pick: Optional['LocatedPick'], timber: 'PerfectTimberWithin',
    payload: PickRequest, slot_state: Optional[SlotState],
) -> Optional[VerdictWire]:
    """Return what a measurement to this pick would be, or None if nothing is held.

    Gives the kinds the pair admits (empty: refused), the plane, the anchors (placed as a saved
    measurement would be), and a reason when there are no kinds.
    """
    from kumiki.drawings.measure import ViewAxes
    from kumiki.drawings.kigumi_measuring_helpers import pick_verdict, world_geometry

    held_geometry, look = payload.get("heldGeometry"), payload.get("look")
    if not held_geometry or not look:
        return None
    if located_pick is None:
        return {"kinds": [], "plane": None, "anchors": None,
                "reason": "nothing-under-pointer"}
    geometry = world_geometry(_handle_of(located_pick[0], located_pick[1], timber))
    # The plane only for something measurable: a cylinder's barrel is good to select, and nothing
    # to measure to.
    ss = slot_state if slot_state is not None else state._active
    plane = _plane_for_pick(located_pick, timber, payload,
                            analysis=ss.analysis) if geometry is not None else None
    verdict = pick_verdict(_geometry_from_wire(held_geometry), geometry, plane, look, _pick_space(payload),
                           ViewAxes.from_wire(payload))
    plane_wire = cast(PlaneWire, plane.as_wire()) if plane is not None else None
    if not verdict.kinds:
        refused: VerdictWire = {"kinds": [], "plane": plane_wire, "anchors": None, "reason": verdict.reason}
        if verdict.reason == "degenerate":
            refused["angle"] = None
        return refused
    # Where it would sit, by the rules that place it once written, so the preview IS the
    # measurement rather than a likeness of one.
    placement = _pick_placement(state, located_pick, timber, payload, slot_state)
    return {
        "kinds": [cast(MeasureKindWire, kind.as_wire()) for kind in verdict.kinds],
        "plane": plane_wire,
        **placement,
        "reason": None,
    }


def _pick_space(payload: PickRequest) -> 'MeasurementSpace':
    """Return the space a pick is judged in: projected for a drawing view, else 3D."""
    from kumiki.drawings.measure import MeasurementSpace

    named = (payload or {}).get("space")
    return (MeasurementSpace.PROJECTED
            if named == MeasurementSpace.PROJECTED.value
            else MeasurementSpace.THREE_D)


def _pick_placement(
    state: RunnerState, located_pick: Optional['LocatedPick'], timber: 'PerfectTimberWithin', payload: PickRequest,
    slot_state: Optional[SlotState],
) -> PickPlacementWire:
    """Return where a measurement to this pick would be drawn: anchors for a distance, a corner for an angle.

    Resolves the held end from its reference, so it is placed exactly as a saved measurement is.
    """
    from kumiki.drawings.measure import MeasurementSpace, ViewAxes
    from kumiki.drawings.feature_span import feature_span
    from kumiki.drawings.kigumi_measuring_helpers import place_pair, world_geometry

    empty = PickPlacementWire(anchors=None, angle=None, settled=None, extents=None)
    held = payload.get("heldReference")
    look = payload.get("look")
    if not held or not look or located_pick is None:
        return empty
    ss = slot_state if slot_state is not None else state._active
    frame = getattr(ss, "frame", None)
    if frame is None:
        return empty

    in_three_d = _pick_space(payload) is MeasurementSpace.THREE_D
    plane = _plane_for_pick(located_pick, timber, payload, analysis=ss.analysis)
    normal = list(plane.normal) if plane is not None else look
    placed = _resolve_anchor_placed(frame, held, normal, in_three_d, analysis=ss.analysis)
    if placed is None or placed[1] is None:
        return empty
    handle = _handle_of(located_pick[0], located_pick[1], timber)
    picked_span = feature_span(handle, _root_csg_of(ss, payload.get("memberKey")), normal, in_three_d,
                               **_an(ss.analysis))
    if picked_span is None:
        return empty
    # The same answer a written measurement travels with, so the preview shows the number the
    # finished one will carry rather than a second derivation of it.
    placement = place_pair(_geometry_from_wire(placed[0].get("geometry")), world_geometry(handle), placed[1],
                           picked_span, None, normal, ViewAxes.from_wire({**payload, "look": look}), in_three_d)
    if not placement.admitted:
        return empty
    settled = _settled_wire(placement.settled)
    if placement.anchors is not None:
        at_held, at_picked = placement.anchors
        return {"anchors": {"a": list(at_held), "b": list(at_picked)}, "angle": None, "settled": settled,
                "extents": _extents_wire(placement)}
    return {"anchors": None, "angle": placement.rays.as_wire() if placement.rays is not None else None,
            "settled": settled, "extents": _extents_wire(placement)}


def _root_csg_of(ss: SlotState, member_key: Optional[str]) -> Optional['CutCSG']:
    cached = (getattr(ss, "mesh_cache", None) or {}).get(member_key) or {}
    return cached.get("local_csg")


def _plane_for_pick(
    located_pick: Optional['LocatedPick'], timber: 'PerfectTimberWithin', payload: PickRequest, analysis: Any = None,
) -> Optional['MeasurementPlane']:
    """Return the plane a measurement to this pick would be taken on, or None without a held end and a camera."""
    from kumiki.drawings.measure import MeasurementSpace
    from kumiki.drawings.kigumi_measuring_helpers import feature_anchor, measurement_plane, world_geometry

    held_geometry = payload.get("heldGeometry")
    look = payload.get("look")
    if located_pick is None or not held_geometry or not look:
        return None
    handle = _handle_of(located_pick[0], located_pick[1], timber)
    geometry = world_geometry(handle)
    if geometry is None:
        return None
    return measurement_plane(
        _geometry_from_wire(held_geometry), geometry, payload.get("heldAt"), feature_anchor(handle,
                                                                                            **_an(analysis)), look,
        in_view_plane=_pick_space(payload) is MeasurementSpace.PROJECTED)


def _placement_wire(placement: Optional['Offset']) -> Optional[PlacementWire]:
    """Return a measure's placement as the viewer reads it, or None when it has none of its own."""
    if placement is None:
        return None
    wire = cast(PlacementWire, {"offset": placement.offset})
    if placement.along is not None:
        wire["along"] = placement.along
    return wire


def _serialize_code_measure(measure: Any, frame: 'Frame', analysis: Any = None) -> Optional[MeasureWire]:
    anchors = measure.wire_anchors(frame, **_an(analysis))
    if anchors is None:
        names = " / ".join(getattr(getattr(end, "feature", None), "name", "?") for end in (measure.anchor_a, measure.anchor_b))
        log_warning(f"the measurement {names} names a feature not on the frame's timbers (from a joint rebuilt "
                    "before it reached the frame?), so it is skipped.")
        return None
    first, second, placement = anchors
    plane = getattr(measure, "plane", None)
    wire: MeasureWire = {
        "a": serialize_feature_path(first),
        "b": serialize_feature_path(second),
        "measureId": str(measure.measure_id) if measure.measure_id else None,
        # Not identity; sent so a file override starts from what the code asked for.
        "kind": measure.kind.as_wire() if getattr(measure, "kind", None) else None,
        "placement": _placement_wire(placement),
        # Likewise not identity. Absent on the wire means "take the viewport's
        # plane", which is what an orthographic viewport's measurements may
        # always mean -- FromViewport.as_wire() is how the python side says it.
        "plane": plane.as_wire() if plane is not None else None,
        "origin": ORIGIN_CODE,
    }
    if getattr(measure, "label", None) is not None:
        wire["label"] = measure.label
    if getattr(measure, "flip", False):
        wire["flip"] = True
    return wire


def merge_measurements(
    code_measures: List[MeasureWire],
    file_measures: List[MeasureWire],
) -> List[MeasureWire]:
    """Return one drawing's measurements merged from code and file.

    A file entry with a code entry's identity replaces it (marked overriding); a suppressed one marks
    it deleted; others are the file's own. Within a tier, a repeated identity: the later wins.
    """
    global _duplicate_warning_given
    from_file: Dict[Tuple[Tuple, Tuple, Tuple, str], MeasureWire] = {}
    for measure in file_measures:
        identity = _measure_identity(measure)
        if identity in from_file and not _duplicate_warning_given:
            log_warning(
                "two measurements share an identity; the later one wins. "
                "Give one of them a measureId to tell them apart."
            )
            _duplicate_warning_given = True
        from_file[identity] = measure

    from kumiki.drawings.measure import MeasurementSource, does_override_identities

    merged: List[MeasureWire] = []
    used = set()
    for measure in code_measures:
        identity = _measure_identity(measure)
        override = None
        for candidate_identity, candidate in from_file.items():
            if does_override_identities(candidate_identity, MeasurementSource.FILE_OVERRIDE,
                                        identity, MeasurementSource.PYTHON_CODED):
                override, identity = candidate, candidate_identity
                break
        if override is None:
            merged.append({**measure, "origin": ORIGIN_CODE})
            continue
        used.add(identity)
        if override.get(MEASURE_SUPPRESSED) is True:
            merged.append({**measure, MEASURE_SUPPRESSED: True, "origin": ORIGIN_DELETED})
            continue
        merged.append({**measure, **override, "origin": ORIGIN_OVERRIDDEN})

    for identity, measure in from_file.items():
        if identity in used or measure.get(MEASURE_SUPPRESSED) is True:
            continue
        merged.append({**measure, "origin": ORIGIN_FILE})

    return merged


def _file_measurements_by_viewport(entry: Optional[DrawingWire]) -> Dict[str, List[MeasureWire]]:
    """Return a file drawing's measurements by viewport id."""
    by_viewport: Dict[str, List[MeasureWire]] = {}
    for viewport in (entry or {}).get("viewports") or []:
        if isinstance(viewport, dict) and isinstance(viewport.get("id"), str):
            by_viewport[viewport["id"]] = list(viewport.get("measurements") or [])
    return by_viewport


_PLACED_DRAWINGS: Dict[int, Tuple[Any, Any]] = {}


def _with_placed_dimensions(declared: Any, frame: 'Frame', analysis: Any = None) -> Any:
    """Return a code drawing with its Auto and Beside placements worked out, once per drawing object."""
    try:
        from kumiki.drawings.auto_drawings import needs_placing, with_placed_dimensions
    except ImportError:
        return declared  # an older kumiki: every placement is already its own
    if not needs_placing(declared):
        return declared
    cached = _PLACED_DRAWINGS.get(id(declared))
    if cached is not None and cached[0] is declared:
        return cached[1]
    try:
        placed = with_placed_dimensions(declared, frame, **_an(analysis))
    except Exception as exc:
        log_warning(f"could not place the dimensions of drawing {declared.name!r}: {exc}")
        placed = declared
    if len(_PLACED_DRAWINGS) > 64:
        _PLACED_DRAWINGS.clear()
    _PLACED_DRAWINGS[id(declared)] = (declared, placed)
    return placed


def _measurements_by_viewport(
    declared: Any,
    override: Optional[DrawingWire],
    frame: 'Frame', analysis: Any = None,
) -> Dict[str, List[MeasureWire]]:
    """Return a drawing's measurements merged across tiers, by viewport id (merged within each viewport)."""
    # Through measurements_by_viewport, so a measurement written ON a viewport
    # and one keyed by id both reach the merge the same way.
    code_by_viewport = declared.measurements_by_viewport() if declared is not None else {}
    file_by_viewport = _file_measurements_by_viewport(override)
    if declared is not None and hasattr(declared, "viewport_name"):
        # A file saved before viewports had names keys them by position ("0.0.0").
        by_name: Dict[str, List[MeasureWire]] = {}
        for key, measures in file_by_viewport.items():
            by_name.setdefault(declared.viewport_name(key), []).extend(measures or [])
        file_by_viewport = by_name
    merged: Dict[str, List[MeasureWire]] = {}
    for viewport in list(code_by_viewport) + [v for v in file_by_viewport if v not in code_by_viewport]:
        merged[viewport] = merge_measurements(
            [wire for wire in (_serialize_code_measure(m, frame,
                                                       analysis=analysis) for m in code_by_viewport.get(viewport, ()))
             if wire is not None],
            list(file_by_viewport.get(viewport) or []),
        )
    return merged


def _drawings_file_path(example_path: Path) -> Path:
    """Return the path of a frame's drawings file (under .kigumi, which the file watcher ignores)."""
    return example_path.parent / ".kigumi" / "drawings" / f"{example_path.stem}.json"


# What a file drawing names when it is overriding one the code declares. Kept
# separate from its own id so that an override is always recognisably an
# override: delete the python drawing and what is left is plainly a dangling
# entry, rather than something that quietly becomes a drawing in its own right.
OVERRIDES_KEY: Final = "overridesPythonDrawing"


def _read_drawings_file(path: Path) -> List[DrawingWire]:
    """Return the drawings file's entries in order, or [] if missing. A malformed file is reported, not raised."""
    if not path.exists():
        return []
    try:
        loaded = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        log_warning(f"could not read {path}: {exc}")
        return []
    if not isinstance(loaded, dict):
        return []
    drawings = loaded.get("drawings")
    if not isinstance(drawings, list):
        return []
    return [
        drawing for drawing in drawings
        if isinstance(drawing, dict) and isinstance(drawing.get("id"), str)
    ]


def _member_keys_for_timbers(frame: 'Frame', timbers: List[Any], analysis: Any = None) -> List[str]:
    """Return the member keys of a code drawing's timbers."""
    keys: List[str] = []
    for timber in timbers or []:
        path = frame.resolved_timber_path_of(timber, **_an(analysis))
        if path is not None:
            keys.append(str(path))
    return keys


def _drawing_from_code(frame: 'Frame', declared: Any, saved_layout: Optional[Dict[str, Any]] = None,
                       analysis: Any = None) -> DrawingWire:
    """Return a code Drawing as a viewer scene, laid out as the drawings file has it if it has edited it."""
    from kumiki.drawings.layout import resolve_viewports
    from kumiki.drawings.drawing import Page

    member_keys = _member_keys_for_timbers(frame, list(declared.timbers), analysis=analysis)
    page = _SELECTION_DRAWING_PAGE
    code_tree = tuple(declared.viewports)
    code_names = [str(placed.id) for placed in resolve_viewports(code_tree, Page(page["width"], page["height"]))]
    tree, copy_of, placeholders = code_tree, {}, {}
    if saved_layout:
        try:
            tree, copy_of, placeholders = _edited_layout(code_tree, saved_layout, page)
        except (ValueError, TypeError, KeyError) as exc:
            log_warning(f"drawing {declared.drawing_id!r}: the drawings file's layout can't be used ({exc}); "
                        "showing the code's.")
            tree, copy_of, placeholders, saved_layout = code_tree, {}, {}, None
    scene = create_drawing_from_selection(frame, member_keys, tree, analysis=analysis)
    _add_copied_viewports(scene, tree, placeholders, page)
    scene["layout"] = _layout_for_viewer(tree, copy_of, code_names)
    _keep_leaf_cameras(scene["layout"], saved_layout)
    scene["layoutEdited"] = bool(saved_layout)
    scene["id"] = str(declared.drawing_id)
    scene["name"] = declared.name
    scene["members"] = member_keys
    return scene


def add_measurement(
    frame: 'Frame',
    example_path: Optional[Path],
    pending: List[DrawingWire],
    drawing_id: str,
    viewport_id: str,
    measure: MeasureWire, analysis: Any = None,
) -> DrawingWire:
    """Add a measurement to a viewport, in the drawings file; return the entry that holds it.

    For a code drawing it goes in that drawing's override. An existing measurement of the same pair
    in the viewport is replaced.
    """
    holder, measures = _measurement_slot(
        frame, example_path, pending, drawing_id, viewport_id, analysis=analysis)
    pair = _measure_pair_identity(measure)
    measures[:] = [m for m in measures if _measure_pair_identity(m) != pair] + [measure]
    return holder


def _check_plane_matches_view(
    scenes: Sequence[DrawingWire], drawing_id: str, viewport_id: str, plane: Any,
) -> None:
    """Raise if a measurement's plane doesn't match its orthographic viewport (a bug in how it was made)."""
    normal = (plane or {}).get("normal") if isinstance(plane, Mapping) else None
    if not normal or len(normal) != 3:
        return
    drawing = next((one for one in scenes if one.get("id") == drawing_id), None)
    viewport = next((one for one in (drawing or {}).get("viewports", []) if one.get("id") == viewport_id), None)
    camera = (viewport or {}).get("camera") or {}
    look = camera.get("look")
    if (viewport or {}).get("projection") != "orthographic" or not look or len(look) != 3:
        return
    unit_normal, unit_look = _normalize([float(v) for v in normal]), _normalize([float(v) for v in look])
    if abs(abs(_dot(unit_normal, unit_look)) - 1.0) > 1e-6:
        raise ValueError(
            f"A measurement in viewport {viewport_id!r} of {drawing_id!r} has to lie on that view's plane "
            f"(normal {unit_look}), not on one with normal {unit_normal}")


def _requested_measure(payload: Dict[str, Any], *, whole: bool = False) -> MeasureWire:
    """Return the measurement a viewer request names: ends and id, plus the rest with `whole`."""
    request = cast(MeasurementRequest, payload)
    a, b = request.get("a"), request.get("b")
    if a is None or b is None:
        raise ValueError("A measurement request needs both payload.a and payload.b")
    if not whole:
        return MeasureWire(a=a, b=b, measureId=request.get("measureId"))
    measure = MeasureWire(a=a, b=b, kind=request.get("kind"), measureId=request.get("measureId"),
                          plane=request.get("plane"), placement=request.get("placement"))
    if "label" in request:
        measure["label"] = request["label"]
    if request.get("flip") is True:
        measure["flip"] = True
    return measure


def _viewer_measure_identity(measure: MeasureWire) -> Tuple[Any, str]:
    """Return the identity of the measurement a viewer edit refers to: its two features and id, not the kind."""
    return (_measure_pair_identity(measure), str(measure.get("measureId") or ""))


def _three_d_measurements_entry() -> DrawingWire:
    """Return the reserved 3D drawing as the file holds it, with no measurements yet."""
    return DrawingWire(
        id=THREE_D_MEASUREMENTS_ID,
        name=THREE_D_MEASUREMENTS_ID,
        origin=ORIGIN_FILE,
        page=None,
        cameraControls=[],
        viewports=[ViewportWire(id=THREE_D_MEASUREMENTS_VIEWPORT, measurements=[])],
    )


class _FrameMeasurements:
    """A frame's own 3D measurements and notes (Frame.measurements), read as a code drawing's are."""

    def __init__(self, frame: 'Frame') -> None:
        # Those with two ends are dimensions; the rest are notes.
        every = tuple(getattr(frame, "measurements", None) or ())
        self._measures = tuple(one for one in every if hasattr(one, "anchor_a"))
        self._notes = tuple(one for one in every if not hasattr(one, "anchor_a"))

    def measurements_by_viewport(self) -> Dict[str, Tuple[Any, ...]]:
        return {THREE_D_MEASUREMENTS_VIEWPORT: self._measures}

    def notes_by_viewport(self) -> Dict[str, Tuple[Any, ...]]:
        return {THREE_D_MEASUREMENTS_VIEWPORT: self._notes}


def _attach_notes(scene: DrawingWire, declared: Any, frame: 'Frame', in_three_d: bool, analysis: Any = None) -> None:
    """Attach a code drawing's notes to its viewports, placed in the world. An older kumiki has none."""
    by_viewport = getattr(declared, "notes_by_viewport", lambda: {})()
    if not by_viewport:
        return
    from kumiki.drawings.note import placed_note

    for viewport in scene.get("viewports") or []:
        placed = []
        for note in by_viewport.get(str(viewport.get("id")), ()):
            try:
                wire = placed_note(note, frame, in_three_d, **_an(analysis))
            except ValueError as error:
                log_warning(str(error))
                continue
            if wire is None:
                log_warning(f"the note {note.text!r} sits at a feature not on the frame's timbers, so it is skipped.")
                continue
            placed.append({**wire, "origin": ORIGIN_CODE})
        if placed:
            viewport["notes"] = placed


def _measurement_slot(
    frame: 'Frame',
    example_path: Optional[Path],
    pending: List[DrawingWire],
    drawing_id: str,
    viewport_id: str, analysis: Any = None,
) -> Tuple[DrawingWire, List[MeasureWire]]:
    """Return the file entry holding a viewport's measurements and that list (to edit in place). Marks the entry pending."""
    existing = collect_drawings(frame, example_path, pending, analysis=analysis)
    target = next((d for d in existing if d["id"] == drawing_id), None)
    if target is None and drawing_id == THREE_D_MEASUREMENTS_ID:
        # The reserved 3D drawing is created on its first measurement.
        target = _three_d_measurements_entry()
        pending.append(target)
        existing = existing + [target]
    if target is None:
        raise ValueError(f"No drawing {drawing_id!r} to measure on")

    holder = _measurement_holder(example_path, pending, target)
    viewport = next(
        (v for v in holder.setdefault("viewports", []) if v.get("id") == viewport_id), None)
    if viewport is None:
        viewport = ViewportWire(id=viewport_id, measurements=[])
        holder["viewports"].append(viewport)
    if holder not in pending:
        pending.append(holder)
    return holder, viewport.setdefault("measurements", [])


def update_measurement(
    frame: 'Frame',
    example_path: Optional[Path],
    pending: List[DrawingWire],
    drawing_id: str,
    viewport_id: str,
    measure: MeasureWire,
    changes: MeasureWire, analysis: Any = None,
) -> DrawingWire:
    """Change a measurement's kind, plane or placement in place (not a replace, so undo sees an edit).

    A code measurement gets a file override carrying its anchors, kind and the change.
    """
    holder, measures = _measurement_slot(
        frame, example_path, pending, drawing_id, viewport_id, analysis=analysis)
    identity = _viewer_measure_identity(measure)
    for entry in measures:
        if _viewer_measure_identity(entry) == identity:
            entry.update(changes)
            return holder
    current = _merged_measurement(frame, example_path, pending, drawing_id, viewport_id, measure, analysis=analysis)
    kind = current.get("kind") if current is not None else None
    measures.append({**measure, "kind": kind, **changes} if kind is not None else {**measure, **changes})
    return holder


def _merged_measurement(
    frame: 'Frame', example_path: Optional[Path], pending: List[DrawingWire],
    drawing_id: str, viewport_id: str, measure: MeasureWire, analysis: Any = None,
) -> Optional[MeasureWire]:
    """Return the measurement as the viewer sees it (tiers merged), or None."""
    identity = _viewer_measure_identity(measure)
    return next((
        m
        for drawing in collect_drawings(frame, example_path, pending, analysis=analysis)
        if drawing["id"] == drawing_id
        for viewport in drawing.get("viewports") or []
        if viewport.get("id") == viewport_id
        for m in viewport.get("measurements") or []
        if _viewer_measure_identity(m) == identity
    ), None)


def delete_measurement(
    frame: 'Frame',
    example_path: Optional[Path],
    pending: List[DrawingWire],
    drawing_id: str,
    viewport_id: str,
    measure: MeasureWire, analysis: Any = None,
) -> Optional[DrawingWire]:
    """Remove a measurement from a viewport; return the file entry that now holds it, or None if unchanged.

    - File-owned: removed.
    - Code-owned and changed in the file: the change is dropped.
    - Code-owned and untouched: marked deleted in the file (listed greyed, restorable).
    """
    current = _merged_measurement(frame, example_path, pending, drawing_id, viewport_id, measure, analysis=analysis)
    if current is None or current.get("origin") == ORIGIN_DELETED:
        return None
    holder, measures = _measurement_slot(
        frame, example_path, pending, drawing_id, viewport_id, analysis=analysis)
    identity = _viewer_measure_identity(measure)
    if current.get("origin") == ORIGIN_CODE:
        # The kind goes with it: an override matches the code measurement on it.
        measures.append({**measure, "kind": current.get("kind"), MEASURE_SUPPRESSED: True})
        return holder
    measures[:] = [m for m in measures if _viewer_measure_identity(m) != identity]
    saved = _read_drawings_file(_drawings_file_path(example_path)) if example_path else []
    if _holds_nothing(holder) and not any(entry["id"] == holder["id"] for entry in saved):
        # Never saved, and nothing left of it to save.
        pending[:] = [entry for entry in pending if entry is not holder]
    return holder


def _holds_nothing(entry: DrawingWire) -> bool:
    """Return whether a file entry is the 3D view's measurements, with none."""
    return entry["id"] == THREE_D_MEASUREMENTS_ID and not any(
        viewport.get("measurements") for viewport in entry.get("viewports") or [])


def restore_measurement(
    frame: 'Frame',
    example_path: Optional[Path],
    pending: List[DrawingWire],
    drawing_id: str,
    viewport_id: str,
    measure: MeasureWire, analysis: Any = None,
) -> Optional[DrawingWire]:
    """Restore a code measurement the file deleted; None if it wasn't deleted."""
    current = _merged_measurement(frame, example_path, pending, drawing_id, viewport_id, measure, analysis=analysis)
    if current is None or current.get("origin") != ORIGIN_DELETED:
        return None
    holder, measures = _measurement_slot(
        frame, example_path, pending, drawing_id, viewport_id, analysis=analysis)
    identity = _viewer_measure_identity(measure)
    measures[:] = [m for m in measures
                   if not (_viewer_measure_identity(m) == identity and m.get(MEASURE_SUPPRESSED) is True)]
    return holder


def _measurement_holder(
    example_path: Optional[Path],
    pending: List[DrawingWire],
    target: DrawingWire,
) -> DrawingWire:
    """Return the file entry for measurements on `target`, creating it (an override named after a code drawing) if needed."""
    if target.get("origin") == ORIGIN_FILE:
        held = next((d for d in pending if d["id"] == target["id"]), None)
        return held if held is not None else _savable_drawing(target)
    # From the file, not the scenes: an override is merged into its code drawing's scene and is not
    # one of them, so looking there started an empty one, and the saved measurements were lost.
    return _override_entry(example_path, pending, target)


# --- editing a drawing's layout ----------------------------------------------
#
# The viewer edits the viewport tree (kumiki.drawings.layout's JSON) and sends the whole of it back.
# For a code drawing it is kept in the drawing's override, laid over the code's tree by viewport name;
# for a drawing of the file's own it is kept on the drawing.


def _edited_layout(
    code_tree: Sequence['Viewport'], saved: Dict[str, Any], page: PageWire,
) -> Tuple[Tuple['Viewport', ...], Dict[str, str], Dict[str, str]]:
    """Return the code's viewports laid out as `saved` has them, which views copy which, and the copies the runner draws.

    A copy of a view with its own camera is that view again; a copy of one the runner points by its
    label ("Front") is drawn by copying the original's (_add_copied_viewports). A view the code has
    gained since the layout was saved floats where the code puts it.
    """
    from kumiki.drawings.drawing import Page, Viewport
    from kumiki.drawings.layout import _on_page, layout_from_wire, resolve_viewports, wire_leaf_nodes

    placed = resolve_viewports(code_tree, Page(page["width"], page["height"]))
    leaves: Dict[str, 'Viewport'] = {str(view.id): view.viewport for view in placed}
    code_names = list(leaves)
    copy_of: Dict[str, str] = {}
    placeholders: Dict[str, str] = {}
    for node in wire_leaf_nodes(saved):
        name, original = str(node["leaf"]), node.get("copyOf")
        if name in code_names or not isinstance(original, str) or original not in code_names:
            continue
        copy_of[name] = original
        base = leaves[original]
        if base.camera is not None:
            leaves[name] = replace(base, id=name)
        else:
            leaves[name] = Viewport(id=name)
            placeholders[name] = original
    tree = list(layout_from_wire(saved, leaves))
    if not tree:
        return tuple(code_tree), {}, {}
    shown = {str(node["leaf"]) for node in wire_leaf_nodes(saved)}
    known = set(saved.get("codeLeaves") or code_names)
    top = max((root.z for root in tree), default=0)
    for view in placed:
        if str(view.id) not in known and str(view.id) not in shown:
            top += 1
            tree.append(replace(view.viewport, id=str(view.id), padding=0, rect=_on_page(view.rect), z=top))
    return tuple(tree), copy_of, placeholders


def _copied_viewport(base: ViewportWire, name: str, rect: List[float], page: PageWire) -> ViewportWire:
    """Return `base` as the viewport `name` at `rect`, still showing all it showed: wide enough, and as tall."""
    view = copy.deepcopy(base)
    view["id"] = name
    if name != base.get("id"):
        view["name"] = name
        view["measurements"] = []
    camera = view.get("camera")
    was = base.get("rect")
    if camera and "extent" in camera and was and was[3] > 0 and rect[3] > 0:
        narrowing = _viewport_aspect(list(was), page) / _viewport_aspect(list(rect), page)
        camera["extent"] = float(camera["extent"]) * max(1.0, narrowing)
    view["rect"] = list(rect)
    return view


def _add_copied_viewports(scene: DrawingWire, tree: Sequence['Viewport'], placeholders: Dict[str, str],
                          page: PageWire) -> None:
    """Draw each copy of a label-pointed view as its original, wherever the layout puts it."""
    if not placeholders:
        return
    from kumiki.drawings.drawing import Page
    from kumiki.drawings.layout import resolve_viewports

    rects = {str(view.id): list(view.rect) for view in resolve_viewports(tree, Page(page["width"], page["height"]))}
    by_id = {view.get("id"): view for view in scene.get("viewports") or []}
    for name, original in placeholders.items():
        if original in by_id and name in rects:
            scene["viewports"].append(_copied_viewport(by_id[original], name, rects[name], page))


def _layout_for_viewer(tree: Sequence['Viewport'], copy_of: Dict[str, str], code_names: List[str]) -> Dict[str, Any]:
    """Return a code drawing's tree as the viewer edits it: copies say what they copy, and which views the code had."""
    from kumiki.drawings.layout import layout_to_wire, wire_leaf_nodes

    wire = layout_to_wire(tree)
    for node in wire_leaf_nodes(wire):
        if node["leaf"] in copy_of:
            cast(Dict[str, Any], node)["copyOf"] = copy_of[node["leaf"]]
    wire["codeLeaves"] = code_names
    return wire


def _lay_out_file_drawing(scene: DrawingWire) -> None:
    """Lay a drawing of the file's own out by its layout, or give it one: each viewport floating where it is."""
    from kumiki.drawings.drawing import Page, Viewport
    from kumiki.drawings.layout import layout_from_wire, layout_to_wire, resolve_viewports

    page = scene.get("page")
    viewports = scene.get("viewports") or []
    if not page:
        return
    layout = scene.get("layout")
    if not isinstance(layout, dict):
        scene["layout"] = {"roots": [{"rect": list(view["rect"]), "z": 0, "leaf": view["id"]}
                                     for view in viewports if view.get("rect") and view.get("id")]}
        return
    leaves = {view["id"]: Viewport(id=view["id"]) for view in viewports if view.get("id")}
    try:
        tree = layout_from_wire(layout, leaves)
        placed = resolve_viewports(tree, Page(page["width"], page["height"]))
    except (ValueError, TypeError, KeyError) as exc:
        log_warning(f"drawing {scene.get('id')!r}: its layout can't be used ({exc}); showing its viewports as saved.")
        scene.pop("layout", None)
        _lay_out_file_drawing(scene)
        return
    by_id = {view["id"]: view for view in viewports if view.get("id")}
    scene["viewports"] = [_copied_viewport(by_id[str(view.id)], str(view.id), list(view.rect), page) for view in placed]
    scene["hiddenViewports"] = sorted(set(by_id) - {str(view.id) for view in placed})
    rewired = layout_to_wire(tree)
    _keep_leaf_cameras(rewired, layout)
    scene["layout"] = rewired


def _keep_leaf_cameras(wire: Dict[str, Any], saved: Optional[Dict[str, Any]]) -> None:
    """Give `wire`'s leaves the cameras `saved`'s leaves of the same name had."""
    from kumiki.drawings.layout import wire_leaf_nodes

    cameras = {str(node["leaf"]): node["camera"] for node in wire_leaf_nodes(saved or {})
               if isinstance(node.get("camera"), dict)}
    for node in wire_leaf_nodes(wire):
        if node["leaf"] in cameras:
            cast(Dict[str, Any], node)["camera"] = copy.deepcopy(cameras[node["leaf"]])


def _aim_viewports(scene: DrawingWire, frame: 'Frame', analysis: Any = None) -> Dict[str, CameraWire]:
    """Point each view its layout gives a camera: along its look and up, fitted to what it draws unless it says where.

    A leaf's camera is {look, up, target?, extent?, projection?}; without target and extent the view
    fits its members (all the drawing's, if it names none). Returns the camera each view had before,
    for the views now looking another way.
    """
    from kumiki.drawings.kigumi_drawing_view_helpers import frame_from_look_and_up, normalize, view_extent, world_bounds
    from kumiki.drawings.layout import wire_leaf_nodes

    cameras = {str(node["leaf"]): node["camera"] for node in wire_leaf_nodes(scene.get("layout") or {})
               if isinstance(node.get("camera"), dict)}
    page = scene.get("page")
    turned: Dict[str, CameraWire] = {}
    if not cameras or not page:
        return turned
    by_key = {entry["memberKey"]: entry["cutTimber"] for entry in _assign_member_keys(frame)[0]}
    for view in scene.get("viewports") or []:
        wanted = cameras.get(str(view.get("id")))
        if not wanted:
            continue
        try:
            look = [float(v) for v in wanted["look"]]
            up = [float(v) for v in wanted["up"]]
            axes = frame_from_look_and_up(look, up)
        except (KeyError, TypeError, ValueError, ZeroDivisionError):
            log_warning(f"drawing {scene.get('id')!r}: view {view.get('id')!r} has a camera that can't be used: {wanted!r}")
            continue
        camera = cast(CameraWire, dict(view.get("camera") or {}))
        was = camera.get("look")
        # Turned round to look from the other side counts: what was measured may be hidden there.
        if was is not None and sum(a * b for a, b in zip(normalize([float(v) for v in was]), axes.look)) < 1 - 1e-6:
            turned[str(view.get("id"))] = cast(CameraWire, dict(camera))
        camera.update(right=list(axes.right), up=list(axes.up), look=list(axes.look))
        if isinstance(wanted.get("target"), list) and isinstance(wanted.get("extent"), (int, float)):
            camera["target"] = [float(v) for v in wanted["target"]]
            camera["extent"] = float(wanted["extent"])
        else:
            keys = view.get("members") or scene.get("members") or list(by_key)
            centre, half_size = world_bounds([by_key[key] for key in keys if key in by_key], **_an(analysis))
            camera["target"] = centre
            camera["extent"] = view_extent(half_size, camera["right"], camera["up"],
                                           _viewport_aspect(list(view.get("rect") or [0, 0, 1, 1]), page))
        view["camera"] = camera
        if wanted.get("projection") == "orthographic":
            view["projection"] = "orthographic"
            view["locked"] = True
            view.pop("orbit", None)
    return turned


def _override_entry(example_path: Optional[Path], pending: List[DrawingWire], target: DrawingWire) -> DrawingWire:
    """Return the file override of a code drawing to change: the unsaved one, else the saved one, else a new one."""
    overriding = target.get("overriddenBy") or f"{target['id']}-measurements"
    held = next((entry for entry in pending if entry.get("id") == overriding), None)
    if held is not None:
        return held
    saved = next((entry for entry in (_read_drawings_file(_drawings_file_path(example_path)) if example_path else [])
                  if entry.get("id") == overriding), None)
    if saved is not None:
        return cast(DrawingWire, copy.deepcopy(saved))
    return {"id": overriding, "name": target.get("name", target["id"]), OVERRIDES_KEY: target["id"], "viewports": []}


def set_drawing_layout(
    frame: 'Frame',
    example_path: Optional[Path],
    pending: List[DrawingWire],
    drawing_id: str,
    layout: Optional[Dict[str, Any]], analysis: Any = None,
) -> DrawingWire:
    """Lay a drawing out as `layout` (None puts back the one it had before any edit); return the file entry that keeps it."""
    from kumiki.drawings.layout import wire_leaf_nodes

    if layout is not None and not (isinstance(layout, dict) and isinstance(layout.get("roots"), list)
                                   and wire_leaf_nodes(layout)):
        raise ValueError("A layout is {\"roots\": [...]} with at least one view")
    existing = collect_drawings(frame, example_path, pending, analysis=analysis)
    target = next((drawing for drawing in existing if drawing["id"] == drawing_id), None)
    if target is None or not target.get("page"):
        raise ValueError(f"No drawing {drawing_id!r} on a sheet to lay out")
    if target.get("origin") == ORIGIN_FILE:
        holder = next((entry for entry in pending if entry["id"] == target["id"]), None) or _savable_drawing(target)
        holder.setdefault("page", target["page"])
        if layout is None:
            holder.pop("layout", None)
        else:
            holder["layout"] = _materialized_copies(holder, layout)
    else:
        holder = _override_entry(example_path, pending, target)
        if layout is None:
            holder.pop("layout", None)
        else:
            holder["layout"] = copy.deepcopy(layout)
    if holder not in pending:
        pending.append(holder)
    return holder


def _materialized_copies(entry: DrawingWire, layout: Dict[str, Any]) -> Dict[str, Any]:
    """Return `layout` with each copy made a viewport of `entry`'s own, which a drawing of the file's own keeps."""
    from kumiki.drawings.layout import wire_leaf_nodes

    layout = copy.deepcopy(layout)
    viewports = entry.setdefault("viewports", [])
    by_id = {view.get("id"): view for view in viewports}
    for node in wire_leaf_nodes(layout):
        name, original = str(node["leaf"]), cast(Dict[str, Any], node).pop("copyOf", None)
        if name not in by_id and original in by_id and by_id[original].get("rect"):
            made = _copied_viewport(by_id[original], name, list(by_id[original]["rect"]), entry.get("page") or _SELECTION_DRAWING_PAGE)
            viewports.append(made)
            by_id[name] = made
    return layout


def collect_drawings(
    frame: 'Frame',
    example_path: Optional[Path],
    pending: Optional[List[DrawingWire]] = None,
    finishing: bool = False,
    analysis: Any = None,
) -> List[DrawingWire]:
    """Return every drawing for a frame: from code, from the file, and unsaved.

    A file drawing either overrides a code drawing (adding measurements), stands alone, or dangles if
    its code drawing is gone. `dirty` marks a drawing not yet in the file. While `finishing`, an
    override's drawing may be yet to come, so it doesn't dangle.
    """
    if analysis is None:
        analysis = _new_analysis()
    saved = _read_drawings_file(_drawings_file_path(example_path)) if example_path else []
    # Unsaved entries replace saved ones of the same id, through the same merge.
    pending_by_id = {entry["id"]: DrawingWire(**entry) for entry in (pending or []) if entry.get("id")}
    from_file = [pending_by_id.pop(entry["id"], entry) for entry in saved]
    from_file.extend(pending_by_id.values())
    unsaved = {entry["id"] for entry in (pending or []) if entry.get("id")}

    overrides = {
        entry[OVERRIDES_KEY]: entry for entry in from_file
        if isinstance(entry.get(OVERRIDES_KEY), str)
    }
    drawings: List[DrawingWire] = []
    overridden = set()

    # The frame's own 3D measurements are the code's side of the reserved 3D drawing.
    three_d = _FrameMeasurements(frame) if getattr(frame, "measurements", None) else None
    if three_d is not None and not any(entry["id"] == THREE_D_MEASUREMENTS_ID for entry in from_file):
        from_file.append(_three_d_measurements_entry())

    for declared in list(getattr(frame, "drawings", None) or []):
        # The layout is always the code's. A file entry that wants a layout of
        # its own is a drawing of its own, which is what keeps adding one
        # dimension from taking a drawing's page and viewports with it.
        declared = _with_placed_dimensions(declared, frame, analysis=analysis)
        override = overrides.get(str(declared.drawing_id))
        scene = _drawing_from_code(frame, declared, (override or {}).get("layout"), analysis=analysis)
        if override is not None:
            overridden.add(id(override))
            scene["overriddenBy"] = override["id"]
        scene["origin"] = ORIGIN_CODE if override is None else ORIGIN_OVERRIDDEN
        turned = _aim_viewports(scene, frame, analysis=analysis)
        _attach_measurements(scene, _measurements_by_viewport(declared, override, frame,
                                                              analysis=analysis), scene["name"], frame, turned,
                             analysis=analysis)
        _attach_notes(scene, declared, frame, False, analysis=analysis)
        drawings.append(scene)

    for entry in from_file:
        if id(entry) in overridden:
            continue
        scene = DrawingWire(**entry)
        scene.setdefault("name", scene["id"])
        target = entry.get(OVERRIDES_KEY)
        if isinstance(target, str) and not finishing:
            # It says it overrides something the code no longer declares. Shown
            # rather than dropped, and shown as what it is, so it can be pointed
            # somewhere else or deleted on purpose.
            scene["dangling"] = True
            log_warning(
                f"drawing {scene['id']!r} overrides {target!r}, "
                "which the frame no longer declares."
            )
        scene["origin"] = ORIGIN_FILE
        _lay_out_file_drawing(scene)
        turned = _aim_viewports(scene, frame, analysis=analysis)
        in_code = three_d if entry["id"] == THREE_D_MEASUREMENTS_ID else None
        if in_code is not None:
            # Its own viewports, so the code's measurements are not attached to the file's entry.
            scene["viewports"] = [ViewportWire(**viewport) for viewport in entry.get("viewports") or []]
        _attach_measurements(scene, _measurements_by_viewport(in_code, entry, frame,
                                                              analysis=analysis), scene["name"], frame, turned,
                             analysis=analysis)
        if in_code is not None:
            _attach_notes(scene, in_code, frame, True, analysis=analysis)
        drawings.append(scene)

    # Not in the file yet: either the drawing itself is unsaved, or the override
    # contributing its measurements is. The second matters as much as the first
    # -- a dimension added to a code drawing is unsaved work in a drawing that
    # otherwise is not.
    for drawing in drawings:
        drawing["dirty"] = (
            drawing["id"] in unsaved or drawing.get("overriddenBy") in unsaved
        )

    return drawings


def _resolve_measurement(
    frame: 'Frame', measure: MeasureWire, view: Optional['ViewAxes'] = None, analysis: Any = None,
) -> MeasureWire:
    """Return a measurement with its anchors resolved to world geometry, or marked unresolved.

    Both ends are placed together (place_pair); only if that fails does each fall back to its own anchor.
    """
    from kumiki.drawings.measure import MeasurementKind, MeasurementOperation, MeasurementSpace, ViewAxes
    from kumiki.drawings.kigumi_measuring_helpers import place_pair

    resolved: MeasureWire = {**measure}
    broken = []
    found = {}
    spans = {}
    plane = (measure.get("plane") or {}).get("normal")
    view = ViewAxes.from_wire(view) if view is not None else None
    if plane is None and view is not None:
        # No plane written means the viewport's, which is the invariant an
        # orthographic viewport's measurements are entitled to rely on.
        plane = view.look

    # Which space this is taken in, needed before the ends are resolved: a face
    # is a PLANE in 3D and a line on a sheet, and that is what each end's
    # span comes back as. A 3D measurement says so in its own kind; one still
    # being inferred is projected, since that is what a sheet has.
    declared = MeasurementKind.from_wire(measure.get("kind"))
    in_three_d = declared is not None and declared.space is MeasurementSpace.THREE_D

    for key in ("a", "b"):
        placed = _resolve_anchor_placed(frame, measure.get(key), plane, in_three_d, analysis=analysis)
        if placed is None:
            broken.append(key)
            continue
        found[key], spans[key] = placed
        resolved[key] = {**(measure.get(key) or {}), **found[key]}
        if not found[key].get("xray"):
            resolved[key].pop("xray", None)

    if broken:
        # Shown greyed rather than dropped: a reference that stops resolving is
        # worth seeing, since the fix is usually a rename away.
        resolved["unresolved"] = broken
        return resolved

    # The resolved ends carry the wire form, since that is what goes to the
    # viewer. The rules take primitives, so they are turned back once here
    # rather than at each of the four places below that ask something of them.
    ends = {key: _geometry_from_wire((resolved.get(key) or {}).get("geometry"))
            for key in ("a", "b")}
    if spans.get("a") is not None and spans.get("b") is not None and plane is not None:
        # Placed for the measurement that will actually be drawn, judged in the space its ends came
        # back in (kigumi_measuring_helpers.place_pair).
        along = (measure.get("placement") or {}).get("along")
        flip = measure.get("flip") is True
        placement = place_pair(ends["a"], ends["b"], spans["a"], spans["b"], declared, plane, view, in_three_d,
                               None if along is None else float(along), flip)
        kind = placement.kind
        if kind is not None and kind.operation is MeasurementOperation.DISTANCE and placement.anchors is not None:
            at_a, at_b = placement.anchors
            resolved["a"] = {**resolved["a"], "at": list(at_a)}
            resolved["b"] = {**resolved["b"], "at": list(at_b)}
        elif kind is not None and kind.operation is MeasurementOperation.ANGLE:
            # Where the corner IS and which two ways it opens, from both features together.
            rays = placement.rays
            resolved["angle"] = cast(AngleWire, rays.as_wire()) if rays is not None else None
        resolved["settled"] = _settled_wire(placement.settled)
        resolved["extents"] = _extents_wire(placement)
        resolved["slide"] = list(placement.slide) if placement.slide is not None else None
    else:
        resolved["settled"] = _unplaceable_measurement(measure, spans, plane)
    return resolved


def _clearance_kwargs(payload: Dict[str, Any]) -> Dict[str, float]:
    """The print clearance an export asks for, as the exporter's keyword: none unless positive. Raises if this
    kumiki is too old to have it, rather than exporting without it."""
    try:
        clearance = float(payload.get("clearance") or 0)
    except (TypeError, ValueError):
        raise ValueError(f"export clearance must be a number, not {payload.get('clearance')!r}")
    if not clearance > 0:
        return {}
    import importlib.util
    if importlib.util.find_spec("kumiki.csg.print_clearance") is None:
        raise ValueError("print clearance needs a newer kumiki: update it, or export with a clearance of 0")
    return {"clearance": clearance}


def _scale_kwargs(payload: Dict[str, Any]) -> Dict[str, Any]:
    """The ratio an export is scaled by, as the exporters' keyword: none at 1. Raises if this kumiki is too old
    to scale, rather than exporting full size."""
    try:
        scale = float(1 if payload.get("scale") is None else payload["scale"])
    except (TypeError, ValueError):
        raise ValueError(f"export scale must be a number, not {payload.get('scale')!r}")
    if not scale > 0:
        raise ValueError(f"export scale must be positive, not {scale}")
    if scale == 1:
        return {}
    import inspect
    from kumiki.blueprint import export_frame_stl
    if "scale" not in inspect.signature(export_frame_stl).parameters:
        raise ValueError("scaled export needs a newer kumiki: update it, or export at a scale of 1")
    return {"scale": scale}


def _unplaceable_measurement(
    measure: MeasureWire, spans: Dict[str, Optional['MeasureSpan']], plane: Optional['VectorLike'],
) -> SettledWire:
    """Return a resolved measurement that can't be worked out (no plane, or an end with no extent), with the
    reason, and warn.
    """
    from kumiki.drawings.kigumi_measuring_helpers import unplaceable

    missing = [key for key in ("a", "b") if spans.get(key) is None]
    if plane is None:
        reason, why = "no-plane", (
            "it carries no plane and its viewport declares no camera, so there "
            "is no direction to judge it along")
    else:
        reason, why = "no-span", (
            f"end {' and '.join(missing)} has no extent -- the timber's CSG did "
            f"not render, or a face would not crop")
    log_warning(
        f"not drawing the measurement between "
        f"{_measure_end_name(measure, 'a')} and {_measure_end_name(measure, 'b')}: "
        f"{why}.")
    settled = unplaceable(has_plane=plane is not None)
    assert settled.reason == reason
    return _settled_wire(settled)


def _measure_end_name(measure: MeasureWire, key: str) -> str:
    """Return a readable name for one end of a measurement."""
    end = measure.get(key) or {}
    return str(end.get("feature") or end.get("timber") or "?")


def _viewport_axes(scene: DrawingWire, viewport_id: str) -> Optional['ViewAxes']:
    """Return a viewport's camera frame as ViewAxes."""
    from kumiki.drawings.measure import ViewAxes

    for viewport in scene.get("viewports") or []:
        if viewport.get("id") != viewport_id:
            continue
        camera = viewport.get("camera")
        if not camera:
            return None
        return ViewAxes.from_wire(camera)
    return None


def _resolve_in_view(
    frame: 'Frame', scene: DrawingWire, viewport: str, measure: MeasureWire, was: Optional[CameraWire],
    analysis: Any = None,
) -> MeasureWire:
    """Resolve a measurement in its view; in a turned view, one without a plane as the view was, and
    marked as not matching it -- turned round, the same plane is seen from the other side, where what it
    measures may be hidden. One with a plane is marked so when the view looks at its back."""
    from kumiki.drawings.measure import ViewAxes

    if was is None or measure.get("plane"):
        axes = _viewport_axes(scene, viewport)
        resolved = _resolve_measurement(frame, measure, axes, analysis=analysis)
        if axes is not None and _seen_from_behind(measure, axes.look, was):
            _mark_plane_mismatch(resolved)
        return resolved
    resolved = _resolve_measurement(frame, measure, ViewAxes.from_wire(was), analysis=analysis)
    resolved["plane"] = {"at": list(was.get("target") or [0.0, 0.0, 0.0]), "normal": list(was["look"])}
    _mark_plane_mismatch(resolved)
    return resolved


def _mark_plane_mismatch(resolved: MeasureWire) -> None:
    settled = resolved.get("settled")
    if settled is not None:
        resolved["settled"] = {**settled, "reason": "plane-mismatch"}


def _seen_from_behind(measure: MeasureWire, look: 'VectorLike', was: Optional[CameraWire]) -> bool:
    """Whether a view looks at the back of a measurement's plane.

    One made in the viewer faces the view it was made in. A plane written in code may face either way,
    so it only counts as behind once its view has been turned to look the other way.
    """
    normal = (measure.get("plane") or {}).get("normal")
    if not normal:
        return False
    if measure.get("origin") == ORIGIN_FILE:
        facing = normal
    elif was is not None:
        facing = was["look"]
    else:
        return False
    return sum(float(a) * float(b) for a, b in zip(facing, look)) < 0


def _attach_measurements(
    scene: DrawingWire,
    by_viewport: Dict[str, List[MeasureWire]],
    drawing_name: str,
    frame: 'Frame',
    turned: Optional[Dict[str, CameraWire]] = None, analysis: Any = None,
) -> None:
    """Attach each viewport's measurements to it, resolved against `frame`.

    Measurements for viewports the layout lacks are warned about and kept, not drawn. One without a
    plane in a view that has been turned (`turned`, from _aim_viewports) keeps the plane of the way
    the view looked, so it shows as not matching the view rather than being measured anew.
    """
    # Each viewport's own camera frame goes with its measurements: the sheet's
    # across and up are what a horizontal or vertical distance is measured
    # along, and its look is the plane of any measurement that did not write one.
    remaining = {
        viewport: [_resolve_in_view(frame, scene, viewport, measure, (turned or {}).get(viewport),
                                    analysis=analysis) for measure in measures]
        for viewport, measures in by_viewport.items()
    }
    for viewport in scene.get("viewports") or []:
        viewport["measurements"] = remaining.pop(viewport.get("id"), [])
    unplaceable = {
        viewport: measures for viewport, measures in remaining.items() if measures
    }
    hidden = set(scene.pop("hiddenViewports", None) or ())
    for viewport in unplaceable:
        if viewport in hidden:
            continue
        log_warning(
            f"drawing {drawing_name!r} has measurements for viewport "
            f"{viewport!r}, which it does not have. They are kept but not shown."
        )
    scene["unplaceableMeasurements"] = unplaceable


def _savable_override(scene: DrawingWire) -> DrawingWire:
    """Return the file override for a code drawing: its measurements only, not the merged scene."""
    saved = _savable_drawing({**scene, OVERRIDES_KEY: scene["id"]})
    override: DrawingWire = {
        "id": scene.get("overriddenBy") or f"{scene['id']}-measurements",
        "name": scene.get("name", scene["id"]),
        OVERRIDES_KEY: scene["id"],
        "viewports": saved["viewports"],
    }
    if scene.get("layoutEdited") and scene.get("layout"):
        override["layout"] = scene["layout"]
    return override


def _savable_drawing(drawing: DrawingWire) -> DrawingWire:
    """Return a drawing as the file stores it, without code-generated measurements."""
    saved = DrawingWire(**drawing)
    for transient in ("origin", "dirty", "unplaceableMeasurements", "overriddenBy", "dangling", "layoutEdited"):
        saved.pop(transient, None)

    def keepers(measures: Optional[List[MeasureWire]]) -> List[MeasureWire]:
        kept = []
        for measure in measures or []:
            if measure.get("origin") in (ORIGIN_OVERRIDDEN, ORIGIN_FILE, ORIGIN_DELETED):
                copy = MeasureWire(**measure)
                copy.pop("origin", None)
                kept.append(copy)
        return kept

    # Written back the way the file holds them: on the viewports. An override
    # keeps only the ids, since the layout is the code's; a drawing of its own
    # keeps whatever it had.
    is_override = isinstance(drawing.get(OVERRIDES_KEY), str)
    viewports: List[ViewportWire] = []
    for viewport in saved.get("viewports") or []:
        kept = keepers(viewport.get("measurements"))
        if is_override and not kept:
            continue
        if is_override:
            entry = ViewportWire()
            if "id" in viewport:
                entry["id"] = viewport["id"]
        else:
            entry = ViewportWire(**viewport)
            entry.pop("notes", None)
        entry["measurements"] = kept
        viewports.append(entry)
    # Ones that could not be placed keep their viewport, so they come back if it
    # does rather than being deleted by the next save.
    for viewport, measures in (drawing.get("unplaceableMeasurements") or {}).items():
        kept = keepers(measures)
        if kept:
            viewports.append(ViewportWire(id=viewport, measurements=kept))
    saved["viewports"] = viewports
    return saved


def write_drawings_file(example_path: Path, drawings: List[DrawingWire]) -> str:
    """Save the drawings the file is responsible for (not untouched code drawings). With none, the file is deleted."""
    path = _drawings_file_path(example_path)
    keep = [_savable_override(drawing) if drawing.get("origin") == ORIGIN_OVERRIDDEN
            else _savable_drawing(drawing)
            for drawing in drawings
            if drawing.get("origin") in (ORIGIN_OVERRIDDEN, ORIGIN_FILE)]
    keep = [entry for entry in keep if not _holds_nothing(entry)]
    if not keep:
        path.unlink(missing_ok=True)
        return str(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"writtenBy": _written_by(), "drawings": keep}, indent=2) + "\n",
                    encoding="utf-8")
    return str(path)


def _written_by() -> Dict[str, Optional[str]]:
    """Return the kumiki and kigumi versions that wrote a file (kigumi's is None when not given)."""
    import kumiki
    return {"kumiki": kumiki.__version__, "kigumi": os.environ.get("KIGUMI_VERSION") or None}


# --- resolving a measurement's anchors --------------------------------------
#
# Finds the feature a FeaturePath names and returns its geometry in world space.


def _candidate_segments(node: 'CutCSG') -> Dict[int, str]:
    from kumiki.csg.feature_paths import candidate_segments
    return candidate_segments(node)


def _handle_of(feature: 'CSGFeature', node: 'CutCSG', timber: 'PerfectTimberWithin') -> 'FeatureHandle':
    from kumiki.csg.cutcsg import OwnedFeatureHit
    from kumiki.csg.feature_paths import FeatureHandle

    return FeatureHandle(timber=timber, hit=OwnedFeatureHit(feature=feature, owner=node))


def _anchor_floats(handle: 'FeatureHandle', root: Optional['CutCSG'] = None,
                   analysis: Any = None) -> Optional[List[float]]:
    """Return a feature's dimension anchor (feature_anchor) as floats."""
    from kumiki.drawings.kigumi_measuring_helpers import feature_anchor

    at = feature_anchor(handle, root, **_an(analysis))
    return None if at is None else _vector3_to_floats(at)


def _world_geometry_payload(handle: 'FeatureHandle') -> Optional[GeometryWire]:
    """Return a feature's world geometry as its wire form."""
    from kumiki.drawings.kigumi_measuring_helpers import world_geometry

    return _geometry_payload(world_geometry(handle))


def _extents_wire(placement: 'PairPlacement') -> ExtentsWire:
    """Return PairPlacement.extents as wire forms."""
    def ends(extent) -> Optional[List[Vec3]]:
        return None if extent is None else [list(extent[0]), list(extent[1])]

    return {"a": ends(placement.extents[0]), "b": ends(placement.extents[1])}


def _settled_wire(settled: 'Settled') -> SettledWire:
    """Return a Settled as its wire form."""
    def end(form: Optional['EndForm']) -> Optional[SettledEndWire]:
        if form is None:
            return None
        wire: SettledEndWire = {"form": form.form}
        if form.normal is not None:
            wire["normal"] = list(form.normal)
        if form.direction is not None:
            wire["direction"] = list(form.direction)
        return wire

    return {"kind": cast(MeasureKindWire, settled.kind.as_wire()) if settled.kind is not None else None,
            "available": list(settled.available), "space": settled.space,
            "value": (None if settled.unit is None or settled.value is None
                      else {"unit": settled.unit, "value": settled.value}),
            "reason": settled.reason, "a": end(settled.a), "b": end(settled.b)}


def _geometry_payload(geometry: Optional['Located']) -> Optional[GeometryWire]:
    """Return a Point, Line or Plane as its wire mapping."""
    from kumiki.geometry import Line, Plane, Point

    if isinstance(geometry, Point):
        return {"kind": "point", "at": _vector3_to_floats(geometry.position)}
    if isinstance(geometry, Line):
        return {"kind": "line", "at": _vector3_to_floats(geometry.point),
                "direction": _vector3_to_floats(geometry.direction)}
    if isinstance(geometry, Plane):
        return {"kind": "plane", "at": _vector3_to_floats(geometry.point),
                "normal": _vector3_to_floats(geometry.normal)}
    return None


def _geometry_from_wire(value: Optional[GeometryWire]) -> Optional['Located']:
    """Return the Point, Line or Plane a wire mapping describes, or None."""
    from kumiki.geometry import Line, Plane, Point
    from kumiki.rule import create_v3

    def vector(parts: Any) -> Any:
        return create_v3(*(float(part) for part in parts))

    if value is None:
        return None
    kind = value.get("kind")
    if kind == "point":
        return Point(position=vector(value["at"]))
    if kind == "line":
        return Line(point=vector(value["at"]),
                    direction=vector(value.get("direction") or (0, 0, 0)))
    if kind == "plane":
        return Plane(point=vector(value["at"]),
                     normal=vector(value.get("normal") or (0, 0, 0)))
    return None


def _resolve_anchor_placed(
    frame: 'Frame', anchor: Optional[AnchorWire], plane: Optional['VectorLike'],
    solid_space: bool = False, analysis: Any = None,
) -> Optional[Tuple[AnchorWire, Optional['MeasureSpan']]]:
    """Return where the feature an anchor names is, in world space, or None if not found."""
    from kumiki.csg.feature_paths import resolve_feature_path

    path = deserialize_feature_path(anchor)
    if path is None:
        return None
    handle = resolve_feature_path(path, frame, **_an(analysis))
    if handle is None:
        return None
    cut_timber = frame.cut_timber_of(handle.timber, **_an(analysis))
    if cut_timber is None:
        return None
    root_csg = cut_timber.render_timber_with_cuts_csg_local()
    located = handle.feature.locate_simple_unbounded(handle.owner)
    return _anchor_payload(handle.feature, handle.owner, handle.timber, located, root_csg, plane, solid_space,
                           analysis=analysis)


def _anchor_payload(
    feature: 'CSGFeature', node: 'CutCSG', timber: 'PerfectTimberWithin', located: Optional['Located'],
    root_csg: 'CutCSG', plane: Optional['VectorLike'], solid_space: bool = False, analysis: Any = None,
) -> Tuple[AnchorWire, Optional['MeasureSpan']]:
    """Return one end of a measurement as a wire form: its anchor, geometry and span."""
    from kumiki.drawings.feature_span import feature_span

    handle = _handle_of(feature, node, timber)
    wire: AnchorWire = {"at": _anchor_floats(handle, root_csg,
                                             analysis=analysis), "geometry": _world_geometry_payload(handle)}
    if plane is not None and not solid_space:
        import numpy as np
        from kumiki.drawings.xray import xray_from_view
        from kumiki.drawings.visibility import nearest_visible_depth
        from kumiki.csg.feature_extent import timber_reach
        from kumiki.rule import unit_ndarray
        look = unit_ndarray(np.asarray(plane, dtype=float).reshape(3))
        if xray_from_view(handle.hit, timber, look):
            if nearest_visible_depth(handle, root_csg, look, [(root_csg, timber.transform)], timber_reach(timber),
                                     **_an(analysis)) is None:
                wire["xray"] = look.tolist()
    return wire, feature_span(handle, root_csg, plane, solid_space, **_an(analysis))


def _reference_features_payload(timber: 'PerfectTimberWithin', root_csg: Optional['CutCSG'] = None) -> List[ReferenceLineWire]:
    from kumiki.drawings.reference_lines import timber_reference_lines
    return timber_reference_lines(timber, root_csg)


def feature_highlights(slot_state: SlotState, references: Sequence[AnchorWire]) -> List[HighlightWire]:
    """Return what to highlight for each feature reference; an unresolvable one gets an empty highlight."""
    return [_feature_highlight(slot_state, reference) for reference in references]


def _feature_highlight(slot_state: SlotState, reference: AnchorWire) -> HighlightWire:
    from kumiki.viewer.picking import edge_highlight_segments, extract_highlight_mesh
    from kumiki.viewer.rule_at_home import LocalFrame
    from kumiki.csg.feature_paths import resolve_feature_path
    from kumiki.identity import SingleFeaturePath

    result: HighlightWire = {"highlightMesh": {"vertices": [], "indices": []}}
    path = deserialize_feature_path(reference)
    handle = resolve_feature_path(path, slot_state.frame, **_an(slot_state.analysis)) if path is not None else None
    if handle is None:
        return result
    cached = slot_state.mesh_cache.get(str((reference or {}).get("timber") or "")) or {}
    timber = handle.timber
    root = cached.get("local_csg") or slot_state.frame.cut_timber_of(
        timber, **_an(slot_state.analysis)).render_timber_with_cuts_csg_local()
    feature_type = handle.feature.feature_type().name
    result["featureType"] = feature_type
    if feature_type == "POINT":
        result["at"] = _anchor_floats(handle, root, analysis=slot_state.analysis)
    elif feature_type == "EDGE":
        segments, _absent = edge_highlight_segments(handle.feature, handle.owner, timber, root,
                                                    **_an(slot_state.analysis))
        if segments:
            result["highlightEdgeSegments"] = segments
    elif cached.get("mesh") is not None and isinstance(path, SingleFeaturePath):
        local_frame = LocalFrame.of(timber.transform)
        vertices, indices, _matched, _total = extract_highlight_mesh(
            cached["mesh"]["vertices"], cached["mesh"]["indices"], handle.owner, local_frame,
            5e-4, root_csg=root, selected_path=list(path.ref.csg_path), selected_ref=handle.owner,
            feature_label=handle.feature.name, feature_type=feature_type,
        )
        result["highlightMesh"] = {"vertices": vertices, "indices": indices}
    return result


def serialize_layers(frame: 'Frame', frame_parts: Sequence[Tuple[str, Any]] = ()) -> LayersWire:
    """Return the Layers panel payload.

    Ids are `ticket.kumiki_id` for timbers, joints and accessories; cuts are
    "<timber_kumiki_id>/cut/<cut_index>". With several `frame_parts`, also each frame's timbers and joints.
    """
    timber_entries, accessory_entries = _assign_member_keys(frame)

    # Build a map of timber object to (timber_kumiki_id, frame's CutTimber)
    timber_to_kumiki_and_cut: Dict[int, tuple[int, Any]] = {}
    for entry in timber_entries:
        timber_id = id(entry["timber"])
        timber_to_kumiki_and_cut[timber_id] = (entry["kumikiEphemeralId"], entry["cutTimber"])

    timber_tags_by_kumiki_id: Dict[int, List[TagWire]] = {}
    for entry in timber_entries:
        timber_ticket = getattr(entry.get("timber"), "ticket", None)
        timber_tags_by_kumiki_id[entry["kumikiEphemeralId"]] = _serialize_timber_tags(timber_ticket)

    # Extract joint records from source_joints
    source_joints = list(getattr(frame, "source_joints", ()) or ())
    accessory_kumiki_ephemeral_to_joint: Dict[int, int] = {}

    joints_payload: List[LayerJointWire] = []
    for joint in source_joints:
        joint_ticket = getattr(joint, "ticket", None)
        if joint_ticket is None:
            continue
        
        joint_kumiki_id = int(getattr(joint_ticket, "kumiki_id", 0))
        joint_name = _joint_display_name(joint)
        joint_type = getattr(joint_ticket, "joint_type", None)
        
        # Extract members (timbers) from cuttings
        members_list: List[JointMemberWire] = []
        cuttings_dict = getattr(joint, "cuttings", {})
        for cutting in cuttings_dict.values():
            timber = getattr(cutting, "timber", None)
            if timber is None:
                continue
            timber_id = id(timber)
            if timber_id not in timber_to_kumiki_and_cut:
                continue
            timber_kumiki_id, frame_cut_timber = timber_to_kumiki_and_cut[timber_id]
            
            # Find which cuts from this timber (in the joint) appear in the frame's merged CutTimber
            # by comparing object identity
            joint_cuts = [cutting]
            frame_cuts = getattr(frame_cut_timber, "cuts", [])
            
            cut_indices = []
            for frame_cut_idx, frame_cut in enumerate(frame_cuts):
                # Check if this frame cut is one of the joint's cuts (by identity)
                for joint_cut in joint_cuts:
                    if frame_cut is joint_cut:
                        cut_indices.append(frame_cut_idx)
                        break
            
            if cut_indices:
                members_list.append({
                    "timberKumikiEphemeralId": timber_kumiki_id,
                    "cutIndices": cut_indices,
                })

        # Extract accessories
        accessory_kumiki_ids: List[int] = []
        joint_accessories = getattr(joint, "jointAccessories", {})
        for accessory in joint_accessories.values():
            accessory_ticket = getattr(accessory, "ticket", None)
            if accessory_ticket is not None:
                accessory_kumiki_id = int(getattr(accessory_ticket, "kumiki_id", 0))
                accessory_kumiki_ids.append(accessory_kumiki_id)
                accessory_kumiki_ephemeral_to_joint[accessory_kumiki_id] = joint_kumiki_id

        joints_payload.append({
            "kumikiEphemeralId": joint_kumiki_id,
            "name": joint_name,
            "jointType": joint_type,
            "members": members_list,
            "accessoryKumikiEphemeralIds": accessory_kumiki_ids,
        })

    timbers_payload: List[LayerTimberWire] = []
    for entry in timber_entries:
        cuts_meta = _serialize_cutting_summary(entry["cutTimber"])
        timbers_payload.append({
            "kumikiEphemeralId": entry["kumikiEphemeralId"],
            "memberKey": entry["memberKey"],
            "name": entry["displayName"] + (" (needs stl placement)" if getattr(entry["timber"], "needs_stl_placement", False) else ""),
            "tags": list(timber_tags_by_kumiki_id.get(entry["kumikiEphemeralId"], [])),
            "cuts": cuts_meta,
            "referenceFeatures": _reference_features_payload(
                entry["timber"], entry["cutTimber"].render_timber_with_cuts_csg_local()),
        })

    accessories_payload: List[LayerAccessoryWire] = []
    for entry in accessory_entries:
        accessories_payload.append({
            "kumikiEphemeralId": entry["kumikiEphemeralId"],
            "memberKey": entry["memberKey"],
            "name": entry["displayName"],
            "type": entry["type"],
            "jointKumikiEphemeralId": accessory_kumiki_ephemeral_to_joint.get(entry["kumikiEphemeralId"]),
        })

    # Solving the disassembly can take a while on big frames, so the layers
    # payload only announces whether a solve is COMING ({"pending": true});
    # the extension then issues a separate get_assembly request and forwards
    # the solved payload to the viewer, which shows a loading state meanwhile.
    return {
        "frameName": frame.name if hasattr(frame, "name") else None,
        "timbers": timbers_payload,
        "accessories": accessories_payload,
        "joints": joints_payload,
        "frames": _serialize_frame_parts(frame_parts, timber_to_kumiki_and_cut),
        "assembly": {"pending": True} if _frame_has_assembly_freedoms(frame) else None,
    }


def _serialize_frame_parts(
    frame_parts: Sequence[Tuple[str, Any]],
    timber_to_kumiki_and_cut: Dict[int, Any],
) -> Optional[List[FramePartWire]]:
    """Return each frame's timbers and joints, or None for a single frame."""
    if len(frame_parts) < 2:
        return None
    parts = []
    for name, part in frame_parts:
        timber_ids = [timber_to_kumiki_and_cut[id(cut.timber)][0] for cut in part.cut_timbers
                      if id(cut.timber) in timber_to_kumiki_and_cut]
        parts.append({
            "name": getattr(part, "name", None) or name,
            "timberKumikiEphemeralIds": timber_ids,
            "jointKumikiEphemeralIds": [int(getattr(joint.ticket, "kumiki_id", 0)) for joint in (part.source_joints or [])
                                        if getattr(joint, "ticket", None) is not None],
        })
    return parts


def _frame_has_assembly_freedoms(frame: 'Frame') -> bool:
    """Return whether any joint, or joint member, says how it comes apart."""
    source_joints = list(getattr(frame, "source_joints", ()) or ())
    for joint in source_joints:
        if getattr(joint, "assembly", None) is not None:
            return True
        for cutting in joint.cuttings.values():
            if cutting.assembly_freedom is not None:
                return True
        for accessory in joint.jointAccessories.values():
            if accessory.assembly_freedom is not None:
                return True
    return False


def _assembly_float(value: Any) -> float:
    """Return `value` as a float, raising rather than falling back to a string."""
    try:
        return float(value)
    except TypeError:
        return float(value.evalf())


def _build_assembly_payload(
    frame: 'Frame',
    timber_entries: List[TimberEntry],
    accessory_entries: List[AccessoryEntry],
    should_cancel: Optional[Any] = None,
) -> Optional[AssemblyWire]:
    """Solve the frame's assembly sequence for the viewer's preview timeline.

    Returns None when no member of any joint declares an assembly freedom
    (the viewer hides the timeline). Payload shape:

        {"steps": [{"order": int, "suborder": int, "substep": int,  # substep is 1-based
                    "movements": [{"kumikiEphemeralId": int, "memberKey": str,
                                   "direction": [x, y, z],  # unit
                                   "distance": float,       # base freed_after amount
                                   "dragged": bool,
                                   "rotation": {"axisPosition": [x, y, z],  # optional
                                                "axisDirection": [x, y, z],
                                                "angle": float}}]}],  # radians
         "warnings": [str],
         "failure": {"order": int | None, "suborder": int,
                     "message": str, "diagnostics": [str]} | None}

    ``distance`` is unscaled; the viewer multiplies by its configurable
    disassembly multiplier. On failure the solved steps are still included so
    the timeline stays scrubbable up to the failure point.
    """
    try:
        from kumiki.timber import solve_frame_assembly
    except ImportError:
        return None

    member_key_by_kumiki_id: Dict[int, str] = {}
    for entry in timber_entries:
        member_key_by_kumiki_id[entry["kumikiEphemeralId"]] = entry["memberKey"]
    for entry in accessory_entries:
        member_key_by_kumiki_id[entry["kumikiEphemeralId"]] = entry["memberKey"]

    try:
        solution = solve_frame_assembly(frame, should_cancel=should_cancel)
    except Exception as exc:  # noqa: BLE001 — assembly must never break the layers tree
        log_error(f"[assembly] solve failed: {exc}")
        return {
            "steps": [],
            "warnings": [],
            "failure": {"order": None, "suborder": 0, "message": str(exc), "diagnostics": []},
        }
    if solution is None:
        return None

    steps_payload: List[AssemblyStepWire] = []
    for step in solution.steps:
        movements_payload: List[MovementWire] = []
        for movement in step.movements:
            member_key = member_key_by_kumiki_id.get(movement.member_key)
            if member_key is None:
                # Member not rendered (e.g. filtered out of the frame); skip defensively.
                continue
            movement_payload: MovementWire = {
                "kumikiEphemeralId": int(movement.member_key),
                "memberKey": member_key,
                "direction": [_assembly_float(movement.direction[i, 0]) for i in range(3)],
                "distance": _assembly_float(movement.distance),
                "dragged": bool(movement.dragged),
                "exact": bool(getattr(movement, "exact", False)),
            }
            if movement.rotation is not None:
                rotation = movement.rotation
                movement_payload["rotation"] = {
                    "axisPosition": [_assembly_float(rotation.axis_position[i, 0]) for i in range(3)],
                    "axisDirection": [_assembly_float(rotation.axis_direction[i, 0]) for i in range(3)],
                    "angle": _assembly_float(rotation.angle),
                }
            movements_payload.append(movement_payload)
        step_payload: AssemblyStepWire = {
            "order": int(step.ordering.order),
            "suborder": int(step.ordering.suborder),
            "substep": int(step.substep),
            "movements": movements_payload,
        }
        if isinstance(getattr(step, "name", None), str):
            step_payload["label"] = step.name
        steps_payload.append(step_payload)

    warnings_payload = list(solution.warnings)
    failure_payload: Optional[AssemblyFailureWire] = None
    problems = getattr(solution, "problems", None)
    if problems is not None:
        # A plan is solved to its end whatever goes wrong in a stage, so its problems are not
        # where the timeline stops: they are listed with the warnings.
        for problem in problems:
            where = f"stage '{problem.stage}': " if problem.stage else ""
            warnings_payload.append("\n".join([where + problem.message, *problem.diagnostics]))
    elif solution.failure is not None:
        failure_payload = {
            "order": int(solution.failure.ordering.order),
            "suborder": int(solution.failure.ordering.suborder),
            "message": solution.failure.message,
            "diagnostics": list(solution.failure.diagnostics),
        }

    return {
        "steps": steps_payload,
        "warnings": warnings_payload,
        "failure": failure_payload,
    }


def _serialize_feature(feature: 'CSGFeature') -> FeatureWire:
    """Return one declared feature with the metadata the tree view shows."""
    return {
        "name": feature.name,
        "type": feature.feature_type().name,
        "group": feature.group.name,
        "real": feature.real,
    }


def _serialize_csg_node(
    csg: 'CutCSG',
    path: List[str],
    role: Optional[str],
    attribution: _CutAttribution,
    cut_timber: 'CutTimber',
    parity: 'CSGParity',
    path_label: Optional[str] = None,
    segments: Optional[Dict[int, str]] = None,
) -> CSGNodeWire:
    """Return a CSG node and its whole subtree, every node included. `path` carries labels only."""
    from kumiki.csg.feature_paths import label_name
    from kumiki.csg.cutcsg import (
        Difference, Intersection, SolidUnion, csg_children, csg_children_with_parity,
    )

    # role says which edge a child sits on; parity says what that edge means
    # for the finished solid, and the two differ -- two subtract edges cancel.
    # The rule itself lives in kumiki, stated once.
    child_parity = {
        id(child): child_par
        for child, child_par in csg_children_with_parity(csg, parity)
    }

    label = label_name(csg)
    # `label` stays the bare name people read; the path segment carries the
    # occurrence that tells same-named siblings apart.
    segment = path_label
    node_path = path + [segment] if segment else path

    node: CSGNodeWire = {
        # kind is the class name and stays machine-readable -- the viewer keys
        # structural decisions off it. displayName is the word people read.
        "kind": type(csg).__name__,
        "displayName": type(csg).display_name(),
        "label": label,
        "path": list(node_path),
        "role": role,
        "parity": parity.name,
        "jointName": attribution.joint_name,
        "jointId": attribution.joint_id,
        "cutIndex": attribution.cut_index,
        "features": [_serialize_feature(f) for f in csg.get_declared_features()],
        "children": [],
    }

    # A labelled node numbers its own children; an unlabelled one passes the
    # scope it was given straight through, since a path drills past it.
    below = _candidate_segments(csg) if segment else (segments or {})

    def child(node_csg: 'CutCSG', child_role: str, child_attribution: _CutAttribution) -> None:
        node["children"].append(_serialize_csg_node(
            node_csg, node_path, child_role, child_attribution, cut_timber,
            child_parity.get(id(node_csg), parity), below.get(id(node_csg)), below,
        ))

    if isinstance(csg, Difference):
        child(csg.base, "base", attribution)
        cuts = list(getattr(cut_timber, "cuts", []) or [])
        # Only the timber's own top-level Difference lines up with its cuts;
        # a nested one inside a joint's own geometry does not, so attribution
        # is inherited there rather than re-derived.
        aligned = len(csg.subtract) == len(cuts) and not path
        joints_by_cutting = _joint_by_cutting_id(cut_timber) if aligned else {}
        for index, sub_csg in enumerate(csg.subtract):
            sub_attribution = attribution
            if aligned:
                sub_attribution = _cut_attribution(joints_by_cutting, cuts[index], index)
            child(sub_csg, "subtract", sub_attribution)
    elif isinstance(csg, SolidUnion):
        for member in csg.children:
            child(member, "child", attribution)
    elif isinstance(csg, Intersection):
        child(csg.left, "left", attribution)
        child(csg.right, "right", attribution)

    return node


def serialize_cut_csg_tree(cut_timber: 'CutTimber') -> CSGTreeWire:
    """Return a timber's rendered CSG tree (what picking runs on), nested."""
    from kumiki.csg.cutcsg import CSGParity

    local_csg = cut_timber.render_timber_with_cuts_csg_local()
    return {"tree": _serialize_csg_node(
        local_csg, [], None, NO_CUT_ATTRIBUTION, cut_timber, CSGParity.ADDITIVE,
        None, _candidate_segments(local_csg))}


def _module_file_path(module: ModuleType) -> Optional[Path]:
    module_file = getattr(module, "__file__", None)
    if not module_file:
        return None
    try:
        return Path(module_file).resolve()
    except Exception:
        return None


def _is_venv_path(path: Path) -> bool:
    path_parts = path.parts
    return ".venv" in path_parts or "venv" in path_parts


# When each project module was imported, by name, so a load purges them only when one has
# changed since; and when the last load was, for a module imported after it.
_project_module_loaded_at: Dict[str, float] = {}
_last_project_load_at = 0.0
# Bumped by every purge. A slot built before one holds objects of classes the purge replaced,
# and new code fails on them (a new Matrix does not know an old one), so it is rebuilt before
# its next use: see _resolve_slot.
_project_generation = 0


def _project_modules(project_root: Path, keep_paths: set[Path]) -> List[Tuple[str, Path]]:
    """Return the modules a purge would drop: under the project root, outside a venv, not kept."""
    found = []
    for module_name, module in list(sys.modules.items()):
        module_path = _module_file_path(module)
        if module_path is None or module_path in keep_paths or _is_venv_path(module_path):
            continue
        if project_root not in module_path.parents and module_path != project_root:
            continue
        found.append((module_name, module_path))
    return found


def _project_modules_changed(project_root: Path, keep_paths: set[Path]) -> bool:
    """Return whether any project module's file changed after it was imported."""
    for module_name, module_path in _project_modules(project_root, keep_paths):
        try:
            written = module_path.stat().st_mtime
        except OSError:
            return True
        if written > _project_module_loaded_at.get(module_name, _last_project_load_at):
            return True
    return False


def _purge_project_modules(project_root: Path, keep_paths: set[Path], verbose: bool = False) -> None:
    """Remove all project modules from sys.modules so they reload fresh."""
    removable: list[str] = []
    removed_count = 0

    for module_name, module in list(sys.modules.items()):
        module_path = _module_file_path(module)
        if module_path is None:
            continue

        if module_path in keep_paths:
            continue

        if _is_venv_path(module_path):
            continue

        if project_root not in module_path.parents and module_path != project_root:
            continue

        removable.append(module_name)

    # Remove all project modules
    for module_name in removable:
        sys.modules.pop(module_name, None)
        _project_module_loaded_at.pop(module_name, None)
        removed_count += 1

    if verbose and removed_count > 0:
        log_stderr(f"[reload] Re-importing {removed_count} changed project module(s): {', '.join(sorted(removable))}")


def _looks_like_frame(value: Any) -> bool:
    return hasattr(value, "cut_timbers") and hasattr(value, "accessories")


def _module_patterns(module: ModuleType) -> List[Any]:
    """The module's @pattern functions as Patterns, in source order. Empty if it marks none."""
    decorators = _frame_decorators()
    if decorators is None or not hasattr(decorators, "module_patterns"):
        return []
    patterns, rejected = decorators.module_patterns(module)
    for entry in rejected:
        log_warning(f"@{entry.kind} {entry.name} is not used: {entry.reason}")
    return patterns


def _is_valid_module_part(name: str) -> bool:
    return name.isidentifier() and not name.startswith("_")


def _module_name_for_path(file_path: Path) -> str:
    if _project_root is None:
        return TARGET_MODULE_NAME

    try:
        rel = file_path.resolve().relative_to(_project_root)
    except ValueError:
        return TARGET_MODULE_NAME

    if rel.suffix != ".py":
        return TARGET_MODULE_NAME

    parts = list(rel.with_suffix("").parts)
    if not parts:
        return TARGET_MODULE_NAME
    if parts[-1] == "__init__":
        parts = parts[:-1]
    if not parts:
        return TARGET_MODULE_NAME
    if not all(_is_valid_module_part(part) for part in parts):
        return TARGET_MODULE_NAME
    return ".".join(parts)


def load_module_from_path(file_path: Path, verbose: bool = False) -> ModuleType:
    """Load a module from `file_path` fresh: invalidate import caches and purge project modules first."""
    global _last_project_load_at, _project_generation
    started = time.time()

    # Step 1: Invalidate Python's built-in import caches
    importlib.invalidate_caches()
    
    # Step 2: Aggressively purge project modules -- when one has changed. Purging when none has
    # gains nothing, and replaces the classes every other slot's frame was built from.
    keep_paths: set[Path] = set()
    if _project_root is not None:
        keep_paths = {Path(__file__).resolve(), file_path.resolve()}
        if _project_modules_changed(_project_root, keep_paths):
            _purge_project_modules(_project_root, keep_paths, verbose=verbose)
            _project_generation += 1
    else:
        if verbose:
            log_warning(f"[reload] no project root (sys.argv={sys.argv}), so changed project "
                        "modules are not re-imported until the runner restarts")

    # Step 3: Ensure target module doesn't exist in sys.modules
    module_name = _module_name_for_path(file_path)
    if TARGET_MODULE_NAME in sys.modules:
        del sys.modules[TARGET_MODULE_NAME]
    if module_name in sys.modules:
        del sys.modules[module_name]

    # Step 4: Load the module fresh
    spec = importlib.util.spec_from_file_location(module_name, file_path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Could not load module from {file_path}")

    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    if module_name != TARGET_MODULE_NAME:
        sys.modules[TARGET_MODULE_NAME] = module

    with contextlib.redirect_stdout(sys.stderr):
        spec.loader.exec_module(module)
    if _project_root is not None:
        for name, _path in _project_modules(_project_root, keep_paths):
            _project_module_loaded_at.setdefault(name, started)
    _last_project_load_at = started
    return module


def _frame_from_pattern_list(pattern_list: List[Any]) -> "tuple[Any, Any]":
    """Return one frame from a list of Patterns.

    One pattern: the first 'main'-tagged one at the origin. Several: laid out in a grid by
    librarian.build_pattern_grid_frame.
    """
    from kumiki.rule import create_v3, scalar

    if not pattern_list:
        raise ValueError("Pattern list is empty")

    if len(pattern_list) == 1:
        origin = create_v3(scalar(0), scalar(0), scalar(0))
        target = pattern_list[0]
        with contextlib.redirect_stdout(sys.stderr):
            result = target.raise_at(origin)
        return _coerce_viewable_frame(result, target.name), pattern_list

    from kumiki.librarian import build_pattern_grid_frame
    return build_pattern_grid_frame(pattern_list), pattern_list


def _accepts_an_argument(entry: Any) -> bool:
    """Return whether `entry` takes an argument (a kiwari)."""
    try:
        signature = inspect.signature(entry)
    except (TypeError, ValueError):
        return False
    return any(
        parameter.kind in (parameter.POSITIONAL_ONLY, parameter.POSITIONAL_OR_KEYWORD, parameter.VAR_POSITIONAL)
        for parameter in signature.parameters.values()
    )


def _call_frame_entry(callable_entry: Any, kiwari: Optional['Kiwari'] = None) -> Any:
    """Build a frame from `entry`, passing `kiwari` if it takes one."""
    with contextlib.redirect_stdout(sys.stderr):
        if _accepts_an_argument(callable_entry):
            return callable_entry(kiwari)
        if kiwari is not None:
            raise TypeError(
                f"{getattr(callable_entry, '__name__', 'this frame')} was given parameters to "
                "build with but takes no argument to receive them. Declare them with a kiwari: "
                "def build_frame(k: Kiwari | None = None) -> Frame"
            )
        return callable_entry()


# --- parameters saved beside the source -------------------------------------
#
# myframe.py -> myframe.parameters.json, next to the source so it can be committed.


def _parameters_file_path(example_path: Path) -> Path:
    return example_path.parent / f"{example_path.stem}.parameters.json"


def _can_save_parameters(slot_state: SlotState) -> bool:
    """Return whether this slot may save its parameters next to its source (not for patterns or files outside the workspace)."""
    if slot_state.single_pattern_name is not None:
        return False
    workspace = _workspace_root()
    if workspace is None:
        return False
    try:
        slot_state.file_path.relative_to(workspace)
    except ValueError:
        return False
    return True


def _workspace_root() -> Optional[Path]:
    root = os.environ.get("KIGUMI_WORKSPACE_ROOT") or _project_root
    return Path(root).resolve() if root else None


def _read_parameters_file(
    example_path: Path,
) -> "tuple[List[tuple[Optional[List[str]], Dict[str, Any]]], Optional[Path]]":
    """Return the saved (frames, values) per group for `example_path`, and the file's path. Pre-group files have one unnamed group."""
    path = _parameters_file_path(example_path)
    if not path.exists():
        return [], None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        log_warning(f"[parameters] ignoring {path.name}: {exc}")
        return [], None
    if not isinstance(data, dict):
        return [], path
    if isinstance(data.get("groups"), list):
        saved = [
            ([str(name) for name in group.get("frames", [])], group["values"])
            for group in data["groups"]
            if isinstance(group, dict) and isinstance(group.get("values"), dict)
        ]
        return saved, path
    values = data.get("values")
    return ([(None, values)] if isinstance(values, dict) and values else []), path


def _write_parameters_file(slot_state: SlotState) -> str:
    """Save the parameter values that differ from the code's defaults."""
    if not slot_state.kiwari_groups:
        raise ValueError("This frame takes no parameters, so there is nothing to save")
    if not _can_save_parameters(slot_state):
        raise ValueError(
            "Parameters can only be saved beside a frame in your own workspace, "
            "not for a library pattern"
        )
    groups = [
        {"frames": list(group.frames),
         "values": {key: group.kiwari.value_payload(key) for key in group.kiwari.changed_from_defaults()}}
        for group in slot_state.kiwari_groups
    ]
    groups = [group for group in groups if group["values"]]
    path = _parameters_file_path(slot_state.file_path)
    if not groups:
        # Nothing differs any more, so the file has nothing left to say.
        if path.exists():
            path.unlink()
        return str(path)
    payload = {
        "schema_version": 2,
        "groups": groups,
    }
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return str(path)


def _bind_kiwari_values(kiwari: Optional['Kiwari'], values: Optional[Mapping[str, Any]]) -> Optional['Kiwari']:
    """Return `kiwari` with `values` applied, or None if there is no kiwari."""
    if kiwari is None:
        return None
    if not values:
        return kiwari
    return kiwari.resolve(dict(values))


def _serialize_kiwari_for_slot(slot_state: SlotState, *, stale: bool = False) -> Optional[List[KiwariSectionWire]]:
    """Return the parameter panel's sections, one per kiwari, or None if nothing takes parameters."""
    if slot_state is None or not slot_state.kiwari_groups:
        return None
    can_save = _can_save_parameters(slot_state)
    sections = []
    for group in slot_state.kiwari_groups:
        payload = group.kiwari.to_payload()
        payload["id"] = group.id
        payload["frames"] = list(group.frames)
        payload["canSave"] = can_save
        if stale:
            # Kept from the last build that worked, so the panel can say the values
            # on screen are not the ones the frame in front of you was built from.
            payload["stale"] = True
        sections.append(payload)
    return sections


def _coerce_viewable_frame(value: Any, name: Optional[str] = None) -> Any:
    if _looks_like_frame(value):
        return value

    from kumiki.csg.cutcsg import CutCSG
    from kumiki.rule import Transform
    from kumiki.timber import CSGAccessory, Frame

    frame_name = name or type(value).__name__

    if isinstance(value, CutCSG):
        return Frame(
            cut_timbers=[],
            accessories=[
                CSGAccessory(
                    transform=Transform.identity(),
                    positive_csg=value,
                )
            ],
            name=frame_name,
        )

    if isinstance(value, list) and all(isinstance(item, CutCSG) for item in value):
        return Frame(
            cut_timbers=[],
            accessories=[
                CSGAccessory(
                    transform=Transform.identity(),
                    positive_csg=item,
                )
                for item in value
            ],
            name=frame_name,
        )

    raise TypeError(
        f"{frame_name} returned {type(value).__name__}, expected frame-like object or CutCSG"
    )


def _frame_decorators() -> Optional[ModuleType]:
    """Return kumiki.frame_decorators, or None on kumiki before 0.8.0."""
    try:
        import kumiki.frame_decorators as frame_decorators
    except ImportError:
        return None
    return frame_decorators


def _build_frame_entry(function: Any, name: str, kiwari: Optional['Kiwari']) -> Any:
    """Build one @frame with its own kiwari's values, or None on a first build."""
    with contextlib.redirect_stdout(sys.stderr):
        result = function(kiwari)
    return _coerce_viewable_frame(result, name)


def _origin_of(kiwari: 'Kiwari') -> Any:
    # A kumiki from before Kiwari.origin shares nothing between frames.
    return getattr(kiwari, "origin", kiwari)


def _group_kiwaris(built: List["tuple[str, Any]"]) -> Tuple[KiwariGroup, ...]:
    """Return the frames' kiwari grouped by declaration, in first-built order."""
    groups: List["tuple[Any, List[str], Any]"] = []
    for name, kiwari in built:
        if kiwari is None:
            continue
        found = next((group for group in groups if group[0] is _origin_of(kiwari)), None)
        if found is None:
            groups.append((_origin_of(kiwari), [name], kiwari))
        else:
            found[1].append(name)
    return tuple(KiwariGroup(tuple(names), kiwari) for _, names, kiwari in groups)


def resolve_frame_from_module(
    module: ModuleType, incoming: Optional[Mapping[str, Any]] = None,
) -> "tuple[Any, Optional[Any], Tuple[KiwariGroup, ...], Tuple[tuple[str, Any], ...]]":
    """Build the frame from a loaded module, each frame with its kiwari from `incoming` (by frame name).

    Uses the file's @pattern functions, else its @frame functions (shown together), else the
    deprecated `build_frame` / `example`. Returns (frame, patternbook_or_None, kiwari_groups,
    frame_parts); frame_parts lists each @frame's name and frame when there are several.
    """
    incoming = incoming or {}
    decorators = _frame_decorators()
    entries = decorators.module_entries(module) if decorators is not None else None
    pattern_list = _module_patterns(module)
    if pattern_list:
        if entries is not None and entries.frames:
            log_warning("this file has @pattern functions, so it is a pattern book and its "
                        f"@frame functions are not shown: {', '.join(e.name for e in entries.frames)}")
        frame, patternbook = _frame_from_pattern_list(pattern_list)
        return frame, patternbook, (), ()

    for rejected in (entries.rejected if entries is not None else ()):
        log_warning(f"@{rejected.kind} {rejected.name} is not used: {rejected.reason}")
    if decorators is not None and entries is not None and entries.frames:
        built = {entry.name: _build_frame_entry(entry.function, entry.name, incoming.get(entry.name))
                 for entry in entries.frames}
        groups = _group_kiwaris([(name, getattr(frame, "kiwari", None)) for name, frame in built.items()])
        # One set of values per kiwari. A frame handed nothing -- new since the last build --
        # is built again with what the rest of its group was handed.
        for group in groups:
            handed = next((incoming[name] for name in group.frames if incoming.get(name) is not None), None)
            for name in group.frames:
                if handed is not None and incoming.get(name) is None:
                    entry = next(entry for entry in entries.frames if entry.name == name)
                    built[name] = _build_frame_entry(entry.function, name, handed)
        groups = _group_kiwaris([(name, getattr(frame, "kiwari", None)) for name, frame in built.items()])
        frames = list(built.values())
        name = frames[0].name if len(frames) == 1 else " + ".join(
            frame.name or entry_name for entry_name, frame in built.items())
        parts = tuple(built.items()) if len(built) > 1 else ()
        return decorators.overlay_frames(frames, name), None, groups, parts

    for legacy in ("build_frame", "example"):
        if not hasattr(module, legacy):
            continue
        entry = getattr(module, legacy)
        if legacy == "build_frame" and not callable(entry):
            continue
        _warn_legacy_entry(legacy, getattr(module, "__file__", None))
        if callable(entry):
            entry = _call_frame_entry(entry, incoming.get(legacy))
        if not _looks_like_frame(entry):
            try:
                entry = _coerce_viewable_frame(entry, legacy)
            except TypeError:
                if legacy == "example":
                    continue
                raise
        return entry, None, _group_kiwaris([(legacy, getattr(entry, "kiwari", None))]), ()

    raise AttributeError(
        "Module must have @pattern or @frame functions, "
        "or (deprecated) a 'build_frame()' function or 'example'"
    )


# The files already told their frame's name is deprecated: once a runner is enough.
_legacy_entries_warned: set = set()


def _warn_legacy_entry(name: str, module_file: Optional[str]) -> None:
    if (module_file, name) in _legacy_entries_warned:
        return
    _legacy_entries_warned.add((module_file, name))
    log_warning(f"picking up the frame by the name '{name}' is deprecated and will be removed. "
                f"Mark it with @frame instead: @frame def {name}(k: Kiwari) -> Frame")


def _incoming_from_groups(
    groups: Sequence[KiwariGroup], values_by_group: Optional[Mapping[str, Any]],
) -> Dict[str, Optional['Kiwari']]:
    """Return each frame's kiwari: its group's last one, with the viewer's values applied."""
    incoming: Dict[str, Optional['Kiwari']] = {}
    for group in groups:
        values = (values_by_group or {}).get(group.id)
        bound = _bind_kiwari_values(group.kiwari, values if isinstance(values, Mapping) else None)
        for name in group.frames:
            incoming[name] = bound
    return incoming


def _incoming_from_saved(groups: Sequence[KiwariGroup], saved: List["tuple[Optional[List[str]], Dict[str, Any]]"]) -> Dict[str, Optional['Kiwari']]:
    """Return each frame's kiwari with its group's saved values applied. A pre-group file applies to every group."""
    incoming: Dict[str, Optional['Kiwari']] = {}
    for group in groups:
        bound = group.kiwari
        for frames, values in saved:
            if frames is not None and not set(frames) & set(group.frames):
                continue
            if frames is None and len(groups) > 1:
                values = {key: value for key, value in values.items() if key in group.kiwari.declarations}
            bound = _bind_kiwari_values(group.kiwari, values)
            break
        for name in group.frames:
            incoming[name] = bound
    return incoming


def load_slot_state(
    file_path: str,
    previous_mesh_cache: Optional[Dict[str, MeshCacheEntry]] = None,
    kiwari_values: Optional[Mapping[str, Any]] = None,
    previous_groups: Sequence[KiwariGroup] = (),
) -> SlotState:
    """Load `file_path` into a slot.

    `kiwari_values` maps a group id to viewer values, applied over that group's last declared kiwari.
    """
    resolved_path = Path(file_path).resolve()
    if not resolved_path.exists():
        raise FileNotFoundError(f"File not found: {resolved_path}")

    module = load_module_from_path(resolved_path, verbose=True)

    frame, patternbook, groups, parts = resolve_frame_from_module(
        module, _incoming_from_groups(previous_groups, kiwari_values))
    saved, saved_path = _read_parameters_file(resolved_path)
    if saved and groups and not kiwari_values:
        # A companion file is the author's saved starting point, so it only
        # applies when the viewer has not already said what it wants.
        frame, patternbook, groups, parts = resolve_frame_from_module(module, _incoming_from_saved(groups, saved))
    decorators = _frame_decorators()
    entries = decorators.module_entries(module) if decorators is not None else None
    return SlotState(
        file_path=resolved_path,
        module=module,
        frame=frame,
        mesh_cache=previous_mesh_cache if previous_mesh_cache is not None else {},
        patternbook=patternbook,
        kiwari_groups=groups,
        frame_parts=parts,
        rejected_entries=entries.rejected if entries is not None else (),
        generation=_project_generation,
    )


def make_ready_event(state: RunnerState) -> ReadyEventWire:
    ss = state._active
    frame_summary = serialize_frame(ss.frame)
    return {
        "type": "ready",
        "examplePath": str(ss.file_path),
        "commands": [
            "ping", "reload_example", "get_frame", "get_geometry",
            "find_csg_at_point", "hover_feature_at_point", "find_csg_by_path",
            "get_layers_tree", "get_csg_tree",
            "get_default_drawing_for_debugging",
            "create_drawing_from_selection",
            "get_drawings", "save_drawings", "add_measurement",
            "update_measurement", "delete_measurement", "restore_measurement", "agent_measure", "feature_highlights",
            "get_drawing_lines",
            "set_drawing_layout",
            "save_parameters",
            "load_slot", "unload_slot", "list_slots",
            "list_available_patterns", "raise_specific_pattern",
            "run_finishing", "list_tools", "run_tool", "remove_extra_accessories", "describe_timber",
            "shutdown",
        ],
        "frame": {
            "name": frame_summary["name"],
            "timber_count": frame_summary["timber_count"],
            "accessories_count": frame_summary["accessories_count"],
        },
        "kiwari": _serialize_kiwari_for_slot(ss),
        "rejectedEntries": _serialize_rejected_entries(ss),
    }


def _serialize_rejected_entries(slot_state: SlotState) -> List[Dict[str, str]]:
    """Return the @frame functions rejected for their signature."""
    return [{"name": r.name, "kind": r.kind, "reason": r.reason} for r in slot_state.rejected_entries]


def make_success_response(request_id: Any, command: str, result: Any) -> ResponseWire:
    return {
        "id": request_id,
        "ok": True,
        "command": command,
        "result": result,
    }


def make_error_response(request_id: Any, command: str, exc: Exception) -> ResponseWire:
    return {
        "id": request_id,
        "ok": False,
        "command": command,
        "error": {
            "message": str(exc),
            "type": type(exc).__name__,
            "traceback": traceback.format_exc(),
        },
    }


# ===========================================================================
# Picking: the requests. What a point or ray lands on, and what to light for it,
# is kumiki.viewer.picking; this turns its answers into wire forms.
# ===========================================================================

def _local_ray_from_payload(
    payload: PickRequest, frame: 'LocalFrame',
) -> Optional[LocalRay]:
    """Return the pointer's ray in timber-local space, or None if none was sent."""
    ray = payload.get("ray")
    if not isinstance(ray, dict):
        return None
    origin, direction = ray.get("origin"), ray.get("direction")
    if not (isinstance(origin, list) and isinstance(direction, list)):
        return None
    if len(origin) != 3 or len(direction) != 3:
        return None
    return (
        frame.point(origin),
        frame.direction(direction),
    )


def _joint_by_cutting_id(cut_timber: 'CutTimber') -> Dict[int, 'Joint']:
    """Return {id(cutting): joint} for the joints that cut this timber (empty for a hand-built CutTimber)."""
    lookup: Dict[int, 'Joint'] = {}
    for joint in getattr(cut_timber, "joints", None) or ():
        for cutting in (getattr(joint, "cuttings", None) or {}).values():
            lookup[id(cutting)] = joint
    return lookup


def _cutting_for_node(
    local_csg: 'CutCSG',
    cut_timber: 'CutTimber',
    target: 'CutCSG',
) -> Optional['Cutting']:
    """Return the Cutting that produced `target` (via the root Difference's subtract children), or None for the body."""
    from kumiki.viewer.picking import subtree_contains
    from kumiki.csg.cutcsg import Difference

    if not isinstance(local_csg, Difference):
        return None
    cuts = list(getattr(cut_timber, "cuts", []) or [])
    if len(local_csg.subtract) != len(cuts):
        return None  # shape changed under us; decline rather than guess
    for subtree, cutting in zip(local_csg.subtract, cuts):
        if subtree_contains(subtree, target):
            return cutting
    return None


def _joint_display_name(joint: 'Joint') -> str:
    """Return a joint's display name: its ticket name, else its type, else its kumiki id."""
    from kumiki.ticket import UNNAMED_TICKET_PATH

    ticket = getattr(joint, "ticket", None)
    if ticket is None:
        return "<unnamed joint>"  # no ticket, so no id to distinguish it by
    name = ticket.get_name()
    if name and name != UNNAMED_TICKET_PATH:
        return name
    joint_type = getattr(ticket, "joint_type", None)
    if joint_type:
        return joint_type
    return f"<unnamed joint - {ticket.kumiki_id}>"


def _joint_for_cutting(cut_timber: 'CutTimber', cutting: 'Cutting') -> Optional['Joint']:
    """Return the joint that owns `cutting`, or None."""
    return _joint_by_cutting_id(cut_timber).get(id(cutting))


def _joint_name_for_cutting(cut_timber: 'CutTimber', cutting: 'Cutting') -> Optional[str]:
    """Return the display name of the joint that owns `cutting`, or None."""
    joint = _joint_for_cutting(cut_timber, cutting)
    return None if joint is None else _joint_display_name(joint)


class _CutAttribution(NamedTuple):
    """The cutting and joint a CSG node came from, inherited by the cutting's whole subtree. All None for the body.

    joint_id matches the layers payload's joint ids.
    """

    joint_name: Optional[str] = None
    joint_id: Optional[str] = None
    cut_index: Optional[int] = None


NO_CUT_ATTRIBUTION = _CutAttribution()


def _cut_attribution(
    joints_by_cutting: Dict[int, 'Joint'],
    cutting: 'Cutting',
    cut_index: int,
) -> _CutAttribution:
    """Return the attribution for one top-level cutting."""
    joint = joints_by_cutting.get(id(cutting))
    if joint is None:
        # The cut is real and indexable even when no joint claims it.
        return _CutAttribution(cut_index=cut_index)
    ticket = getattr(joint, "ticket", None)
    joint_id = None if ticket is None else str(ticket.kumiki_id)
    return _CutAttribution(_joint_display_name(joint), joint_id, cut_index)


def _joint_name_for_node(
    local_csg: 'CutCSG',
    cut_timber: 'CutTimber',
    target: 'CutCSG',
) -> Optional[str]:
    """Return the display name of the joint that produced `target`, or None."""
    cutting = _cutting_for_node(local_csg, cut_timber, target)
    if cutting is None:
        return None
    return _joint_name_for_cutting(cut_timber, cutting)


def _declared_feature_names(csg: 'CutCSG') -> List[str]:
    """Return the names of the features `csg` declares, in order."""
    names: List[str] = []
    for declared in csg.get_declared_features():
        if declared.name not in names:
            names.append(declared.name)
    return names


def _describe_pick(
    target: 'CutCSG',
    local_csg: 'CutCSG',
    cut_timber: 'CutTimber',
    local_pt: 'Float3',
    eps: float,
    feature_label: Optional[str],
    feature_type: Optional[str] = None,
    analysis: Any = None,
) -> NodeDescriptionWire:
    """Return what the selection panel shows for one click.

    Args:
        target: the node the click resolved to (a leaf, or under ctrl a compound).
        local_csg: the root of `target`'s tree (render_timber_with_cuts_csg_local).
        cut_timber: the timber owning that tree.
        local_pt: the click, in timber-local coordinates.
        eps: surface tolerance.
        feature_label: the feature navigation resolved to, or None if `target` was selected whole.
        feature_type: that feature's type, if known (needed for a derived edge); None re-derives it.

    Returns nodeKind and nodeLabel (about `target`); featureLabel, featureType and facesToward (None
    without a feature); and jointName (None for the body).
    """
    from kumiki.csg.feature_paths import label_name
    from kumiki.viewer.picking import outward_normal_and_face, to_v3
    from kumiki.csg.cutcsg import CSGFeatureType, FeatureTestTolerances

    described: NodeDescriptionWire = {
        "nodeKind": type(target).__name__,
        "nodeDisplayName": type(target).display_name(),
        "nodeLabel": label_name(target),
        "jointName": _joint_name_for_node(local_csg, cut_timber, target),
    }

    if feature_label is None:
        return {
            **described,
            "featureLabel": None,
            "featureType": None,
            "facesToward": None,
            "outwardNormal": None,
        }

    point = to_v3(local_pt)
    hit = target.find_first_feature(point, FeatureTestTolerances(face=eps), **_an_pick(analysis))
    resolved_type = feature_type
    if resolved_type is None and hit is not None:
        resolved_type = hit.feature_type().name
    normal, faces_toward = outward_normal_and_face(target, local_csg, local_pt, eps, **_an_pick(analysis))
    return {
        **described,
        # featureLabel is only a name when the primitive declared one. Without
        # that it is describe_leaf_csg's geometric guess, which the display
        # must not present as a name -- it is a direction, and one that has not
        # been sign-corrected, unlike the normal below.
        "featureLabel": feature_label,
        "featureType": resolved_type,
        "facesToward": faces_toward,
        "outwardNormal": normal,
    }


def _pick_reference(
    local_csg: 'CutCSG',
    member_key: str,
    node_path: List[str],
    feature_label: Optional[str],
    feature_type: Optional[str],
    edge: Optional['CSGFeature'] = None, analysis: Any = None,
) -> Optional[AnchorWire]:
    """Return the reference a measurement would hold for the pick, or None (no feature yet, or a derived one that can't be placed)."""
    from kumiki.viewer.picking import node_positions
    from kumiki.identity import (DerivedFeaturePath, FeatureRef, ResolvedTimberPath,
                                 SingleFeaturePath)

    if feature_label is None:
        return None
    timber = ResolvedTimberPath.parse(member_key)

    if edge is not None:
        positions = node_positions(local_csg, **_an(analysis))
        parents = []
        for hit in getattr(edge, "parents", (None, None)):
            if hit is None or id(hit.owner) not in positions:
                return None
            parents.append(FeatureRef(tuple(positions[id(hit.owner)][2]), hit.feature.name))
        return serialize_feature_path(DerivedFeaturePath(
            timber=timber, a=parents[0], b=parents[1],
            kind="POINT" if feature_type == "POINT" else "EDGE"))

    return serialize_feature_path(SingleFeaturePath(
        timber=timber,
        ref=FeatureRef(tuple(node_path), feature_label),
        feature_type=feature_type,
    ))


def _handle_hover_feature_at_point(
    state: RunnerState, payload: PickRequest, slot_state: Optional['SlotState'] = None,
) -> PickResultWire:
    """Return what a click at this point would pick, without selecting it. Same code as a click."""
    return _handle_find_csg_at_point(state, payload, slot_state)


def _pick_tolerances(payload: PickRequest, eps: float) -> 'FeatureTestTolerances':
    """Return the pick tolerances: `eps` for faces, and the viewer's pixel-derived edge and point tolerances (at least `eps`)."""
    from kumiki.csg.cutcsg import FeatureTestTolerances

    sent = payload.get("tolerances")
    if not isinstance(sent, dict):
        return FeatureTestTolerances(face=eps)

    def scaled(name: str, fallback: Any) -> Any:
        value = sent.get(name)
        if not isinstance(value, (int, float)) or value <= 0:
            return fallback
        return max(float(value), eps)

    return FeatureTestTolerances(
        face=eps,
        edge=scaled("edge", FeatureTestTolerances().edge),
        point=scaled("point", FeatureTestTolerances().point),
    )


#: How an accessory -- a wedge, a peg -- is keyed in the mesh cache.
ACCESSORY_KEY_PREFIX = "accessory:"


def _drawing_candidates(
    ss: SlotState, payload: PickRequest, tolerances: 'FeatureTestTolerances', analysis: Any,
) -> Tuple[List['MemberCandidate'], int]:
    """Return what is under the pointer in a drawing, across every drawn member near the ray.

    Each member is asked at its mesh point nearest the ray (a line drawn there), and a member the
    ray hits also at that surface point: the ray can strike deep inside a mortise past its mouth.
    """
    from kumiki.viewer.picking import DrawnMember, drawing_candidates
    from kumiki.viewer.rule_at_home import LocalFrame
    from kumiki.viewer.rule_at_home import Float3

    ray = payload.get("ray") or {}
    origin, direction = Float3.of(ray["origin"]), Float3.of(ray["direction"]).unit()
    if direction is None:
        return [], 0
    reach = max(float(tolerances.edge), float(tolerances.point or 0.0))
    drawn = payload.get("drawnMembers")
    hit_member, point = payload.get("memberKey"), payload.get("point")
    at = point if isinstance(hit_member, str) and isinstance(point, list) and len(point) == 3 else None
    members: List['DrawnMember'] = []
    for key, entry in ss.mesh_cache.items():
        cut_timber, root, mesh = entry.get("cut_timber"), entry.get("local_csg"), entry.get("mesh")
        if cut_timber is None or root is None or mesh is None or (drawn is not None and key not in drawn):
            continue
        box = _member_world_box(entry)
        if not _ray_nears_box(origin, direction, box, reach):
            continue
        local_frame = LocalFrame.of(cut_timber.timber.transform)
        surface = None
        if key == hit_member or _ray_meets_mesh(entry, origin, direction):
            # Nothing of a member is at a surface point out of its reach.
            if at is not None and all(low - reach <= x <= high + reach for x, low, high in zip(at, *box)):
                surface = local_frame.point(at)
        near = _mesh_point_near_ray(entry, origin, direction, reach)
        edge = local_frame.point(near) if near is not None else None
        if surface is None:
            surface, edge = edge, None
        members.append(DrawnMember(key, root, cut_timber.timber, surface, edge))

    def blocked_for(key: str) -> Callable[['Float3'], bool]:
        entry = ss.mesh_cache[key]
        cut_timber, root = entry["cut_timber"], cast('CutCSG', entry["local_csg"])
        local_frame = LocalFrame.of(cut_timber.timber.transform)
        return _sight_blocker(ss, cut_timber, root, payload, local_frame.direction(direction))

    revealed = set(payload.get("xrayMembers") or ())

    def through_own(key: str) -> Optional[Callable[['Float3'], bool]]:
        if key not in revealed:
            return None
        entry = ss.mesh_cache[key]
        timber = entry["cut_timber"]
        local = LocalFrame.of(timber.timber.transform).direction(direction)
        return _sight_blocker(ss, timber, cast('CutCSG', entry["local_csg"]), payload, local, through_own=True)

    return drawing_candidates(members, (origin, direction), tolerances, blocked_for, through_own if revealed else None,
                              **_an(analysis))


def _member_world_box(entry: MeshCacheEntry) -> Tuple[List[float], List[float]]:
    """Return a member's world bounding box, cached on its entry."""
    if "world_box" not in entry:
        vertices = entry["mesh"]["vertices"]
        entry["world_box"] = ([min(vertices[axis::3]) for axis in range(3)],
                              [max(vertices[axis::3]) for axis in range(3)])
    return entry["world_box"]


#: Neighbouring triangles whose normals agree this closely lie on one face: the edge between them is
#: not drawn. About 8 degrees, under the finest facet a cylinder is meshed with.
CREASE_COSINE = 0.99


def _world_creases(entry: MeshCacheEntry) -> Tuple['np.ndarray', 'np.ndarray']:
    """Return a member's drawn lines, world space, as (starts, runs): its triangles' edges, less those
    across a flat face (a face's triangulation is not drawn). Cached on its entry."""
    import numpy as np

    if "world_creases" not in entry:
        a, b, c = _world_triangles(entry)
        normals = np.cross(b - a, c - a)
        lengths = np.linalg.norm(normals, axis=1)
        normals = normals / np.where(lengths > 0, lengths, 1.0)[:, None]
        starts, ends = np.concatenate([a, b, c]), np.concatenate([b, c, a])
        owner = np.tile(np.arange(len(a)), 3)
        # One key per edge, whichever way round: the mesh repeats corners per face, so by position.
        rounded = lambda points: np.round(points, 6)
        keys = [tuple(sorted((tuple(p), tuple(q)))) for p, q in zip(rounded(starts), rounded(ends))]
        sides: Dict[Any, List[int]] = {}
        for index, key in enumerate(keys):
            sides.setdefault(key, []).append(index)
        drawn = [indices[0] for indices in sides.values()
                 if len(indices) != 2 or float(normals[owner[indices[0]]] @ normals[owner[indices[1]]]) < CREASE_COSINE]
        entry["world_creases"] = (starts[drawn], ends[drawn] - starts[drawn])
    return entry["world_creases"]


def _world_triangles(entry: MeshCacheEntry) -> WorldTriangles:
    """Return a member's world-space triangles, cached on its entry."""
    import numpy as np

    if "world_triangles" not in entry:
        vertices = np.array(entry["mesh"]["vertices"], dtype=float).reshape(-1, 3)
        faces = np.array(entry["mesh"]["indices"], dtype=int).reshape(-1, 3)
        entry["world_triangles"] = (vertices[faces[:, 0]], vertices[faces[:, 1]], vertices[faces[:, 2]])
    return entry["world_triangles"]


def _ray_meets_mesh(entry: MeshCacheEntry, origin: 'Float3', direction: 'Float3') -> bool:
    """Return whether the ray passes through any of a member's triangles."""
    import numpy as np

    a, b, c = _world_triangles(entry)
    o, d = np.array(origin, dtype=float), np.array(direction, dtype=float)
    e1, e2 = b - a, c - a
    p = np.cross(d, e2)
    det = (e1 * p).sum(1)
    usable = np.abs(det) > 1e-15
    inverse = np.where(usable, 1.0 / np.where(usable, det, 1.0), 0.0)
    s = o - a
    u = (s * p).sum(1) * inverse
    q = np.cross(s, e1)
    v = (d * q).sum(1) * inverse
    t = (e2 * q).sum(1) * inverse
    return bool(np.any(usable & (u >= 0) & (v >= 0) & (u + v <= 1) & (t > 0)))


def _mesh_point_near_ray(entry: MeshCacheEntry, origin: 'Float3', direction: 'Float3',
                         reach: float) -> Optional[List[float]]:
    """Return the point on a member's drawn lines nearest the ray (nearest the camera among equals), if within `reach`, else None."""
    import numpy as np

    starts, runs = _world_creases(entry)
    if len(starts) == 0:
        return None
    o, d = np.array(origin, dtype=float), np.array(direction, dtype=float)
    # Across the view: everything with its component along the ray taken off.
    flat_starts = (starts - o) - np.outer((starts - o) @ d, d)
    flat_runs = runs - np.outer(runs @ d, d)
    lengths = (flat_runs * flat_runs).sum(1)
    t = np.clip(-(flat_starts * flat_runs).sum(1) / np.where(lengths > 1e-24, lengths, 1.0), 0.0, 1.0)
    across = np.linalg.norm(flat_starts + flat_runs * t[:, None], axis=1)
    nearest = float(across.min())
    if nearest > reach:
        return None
    points = starts + runs * t[:, None]
    # Lines drawn over one another are equally near to within rounding: a micron, not exact.
    depth = np.where(across <= nearest + 1e-6, (points - o) @ d, np.inf)
    return [float(x) for x in points[int(np.argmin(depth))]]


def _ray_nears_box(origin: 'Float3', direction: 'Float3', box: Tuple[List[float], List[float]],
                   reach: float) -> bool:
    """Return whether a ray passes within `reach` of a box (lows, highs)."""
    lows = [low - reach for low in box[0]]
    highs = [high + reach for high in box[1]]
    near, far = 0.0, math.inf
    for axis in range(3):
        start, step = origin[axis], direction[axis]
        if abs(step) < 1e-12:
            if start < lows[axis] or start > highs[axis]:
                return False
            continue
        one, other = (lows[axis] - start) / step, (highs[axis] - start) / step
        near, far = max(near, min(one, other)), min(far, max(one, other))
        if near > far:
            return False
    return True


def _member_candidates_wire(ss: SlotState, merged: List['MemberCandidate'], visible_count: int) -> List[CandidateWire]:
    """_candidates_wire for candidates on several members, each tagged with its member."""
    wires: List[CandidateWire] = []
    for index, one in enumerate(merged):
        wire = _candidates_wire(cast('CutCSG', ss.mesh_cache[one.member]["local_csg"]), [one.candidate.hit],
                                1 if index < visible_count else 0, analysis=ss.analysis)[0]
        if one.xray:
            wire["xray"] = True
        wire["memberKey"] = one.member
        wires.append(wire)
    return wires


def _candidates_wire(
    local_csg: 'CutCSG', feature_hits: List['OwnedFeatureHit'], visible_count: int, analysis: Any = None,
) -> List[CandidateWire]:
    """Return the candidates as wire forms with their sort fields; those from `visible_count` on are hidden."""
    from kumiki.viewer.picking import node_positions

    positions = node_positions(local_csg, **_an(analysis))
    return [
        {
            "label": hit.feature.name,
            "type": hit.feature.feature_type().name,
            "real": bool(hit.feature.real),
            "derived": bool(hit.feature.is_derived()),
            "group": hit.feature.group.name,
            "priority": int(hit.feature.priority),
            # Where it is declared, which tells apart two features named alike.
            "path": positions.get(id(hit.owner), (0, 0, []))[2],
            # Under the pointer but not seen there: offered greyed, never taken.
            "hidden": index >= visible_count,
        }
        for index, hit in enumerate(feature_hits)
    ]


def _nothing_at_point(member_key: str) -> PickResultWire:
    """Return an empty pick answer with every key the viewer reads."""
    return {
        "memberKey": member_key,
        "path": [],
        "reference": None,
        "candidateCount": 0,
        "candidates": [],
        "candidateIndex": None,
        "geometry": None,
        "at": None,
        "verdict": None,
        "featureLabel": None,
        "featureType": None,
        "facesToward": None,
        "outwardNormal": None,
        "worldNormal": None,
        "nodeDisplayName": None,
        "nodeLabel": None,
        "jointName": None,
        "highlightMesh": {"vertices": [], "indices": []},
        "stats": {"meshWalkMs": 0.0, "trianglesMatched": 0, "totalTriangles": 0},
    }


def _handle_find_csg_at_point(state: RunnerState, payload: PickRequest, slot_state: Optional['SlotState'] = None) -> PickResultWire:
    """Handle a find_csg_at_point request."""
    from kumiki.csg import cutcsg

    ss = slot_state if slot_state is not None else state._active
    if hasattr(ss.analysis, "for_one_pick"):
        return _find_csg_at_point(state, payload, slot_state)
    # kumiki 0.9.21 and older: a pick's point tests are kept by a block instead.
    with cutcsg.point_tests_memo():
        return _find_csg_at_point(state, payload, slot_state)


class _PickAsk(NamedTuple):
    """A pick request's fields, read once."""
    eps: float
    tolerances: 'FeatureTestTolerances'
    in_drawing: bool
    space: 'MeasurementSpace'
    look: Any
    ctrl_click: bool
    current_path: List[str]
    held_wire: Optional[GeometryWire]
    #: What is worked out for this pick (_pick_analysis).
    analysis: Any

    def held(self) -> Optional['Located']:
        """Return the held end of a measurement in progress, or None."""
        return _geometry_from_wire(self.held_wire) if self.held_wire else None


#: Everything drawn under the pointer in a drawing (picking.drawing_candidates), how many of it
#: can be taken, and which was taken.
_AcrossMembers = Tuple[List['MemberCandidate'], int, int]


def _find_csg_at_point(state: RunnerState, payload: PickRequest, slot_state: Optional['SlotState']) -> PickResultWire:
    from kumiki.drawings.measure import MeasurementSpace

    ss = slot_state if slot_state is not None else state._active
    eps = 5e-4  # generous epsilon for raycast-based click points
    space = _pick_space(payload)
    ask = _PickAsk(
        eps=eps,
        # Edge and vertex slack scaled to what a pixel is worth where the click
        # landed, which the viewer works out and sends. See _pick_tolerances.
        tolerances=_pick_tolerances(payload, eps),
        in_drawing=space is MeasurementSpace.PROJECTED,
        space=space,
        look=payload.get("look"),
        # A drawing's view picks features directly, every timber alike: there is no drilling down
        # the tree there, so Ctrl is a plain click.
        ctrl_click=bool(payload.get("ctrlClick", False)) and space is not MeasurementSpace.PROJECTED,
        current_path=payload.get("currentPath") or [],
        held_wire=payload.get("heldGeometry"),
        analysis=_pick_analysis(ss.analysis),
    )
    if ask.in_drawing and isinstance(payload.get("ray"), dict) and not ask.ctrl_click:
        return _pick_in_drawing(state, ss, payload, ask)
    return _pick_on_member(state, ss, payload, ask, payload.get("memberKey"), payload.get("point"), None)


def _pick_in_drawing(state: RunnerState, ss: 'SlotState', payload: PickRequest, ask: _PickAsk) -> PickResultWire:
    """Pick in a drawing: gather candidates on every member drawn under the pointer, then pick on the chosen one's member."""
    from kumiki.csg.feature_paths import FeatureHandle
    from kumiki.viewer.picking import best_matching_handle

    member_key, point = payload.get("memberKey"), payload.get("point")
    merged, merged_visible = _drawing_candidates(ss, payload, ask.tolerances, ask.analysis)
    if not merged_visible:
        # Only hidden features here: nothing to take, but the menu still lists them, greyed.
        return {**_nothing_at_point(member_key if isinstance(member_key, str) else ""),
                "candidates": _member_candidates_wire(ss, merged, merged_visible)}
    index = payload.get("candidateIndex")
    if index is None:
        index = best_matching_handle(
            [FeatureHandle(timber=one.timber, hit=one.candidate.hit) for one in merged[:merged_visible]],
            ask.held(), ask.look, ask.space)
    chosen_index = int(index if index is not None else 0) % merged_visible
    chosen = merged[chosen_index]
    if chosen.candidate.place is not None:
        point = [float(v) for v in ss.mesh_cache[chosen.member]["cut_timber"].timber.transform.local_to_global(
            chosen.candidate.place.v3())]
    result = _pick_on_member(state, ss, payload, ask, chosen.member, point, (merged, merged_visible, chosen_index))
    # The menu and Tab go through everything under the pointer, every member's.
    result["candidates"] = _member_candidates_wire(ss, merged, merged_visible)
    ray = payload.get("ray")
    if chosen.xray and ray is not None:
        result["xrayLook"] = ray["direction"]
    result["candidateCount"] = merged_visible
    result["candidateIndex"] = chosen_index
    return result


def _pick_on_member(
    state: RunnerState, ss: 'SlotState', payload: PickRequest, ask: _PickAsk, member_key: Any, point: Any,
    across: Optional[_AcrossMembers],
) -> PickResultWire:
    """Pick on one member at a world point. `across` (in a drawing) gives the candidates on every
    member and which was taken; otherwise this member's own are used.
    """
    from kumiki.viewer.picking import Candidates, best_matching_candidate, choose, find_candidates, navigate
    from kumiki.viewer.rule_at_home import Float3, LocalFrame

    if not isinstance(member_key, str) or member_key not in ss.mesh_cache:
        raise ValueError(f"Unknown memberKey: {member_key}")
    if not isinstance(point, list) or len(point) != 3:
        raise ValueError("point must be [x, y, z]")

    if member_key.startswith(ACCESSORY_KEY_PREFIX):
        # An accessory (wedge, peg) has no CSG to pick: answer nothing rather than raise.
        return _nothing_at_point(member_key)

    cached = ss.mesh_cache[member_key]
    local_csg = cached.get("local_csg")
    cut_timber = cached.get("cut_timber")
    mesh = cached.get("mesh")

    if local_csg is None or cut_timber is None or mesh is None:
        # A TIMBER with nothing cached is a real fault -- they are cached with
        # their CSG or not at all -- so this still raises.
        raise ValueError(f"No CSG data cached for {member_key}")

    timber = cut_timber.timber
    local_frame = LocalFrame.of(timber.transform)

    # Convert global click point to timber-local
    local_pt = local_frame.point(point)

    t0 = time.monotonic()

    # Three steps, kumiki's (picking.py): where navigating the tree lands, what is under the pointer,
    # and which of it is wanted -- named by the caller (Tab, the menu), else the one that finishes the
    # measurement in hand, else the first in a drawing, else what navigation found.
    local_ray = _local_ray_from_payload(payload, local_frame)
    navigated = navigate(local_csg, local_pt, ask.eps, ask.ctrl_click, ask.current_path, **_an_pick(ask.analysis))
    candidate_index = payload.get("candidateIndex")
    if across is not None:
        # This member's share of what is under the pointer, in the same order, and the chosen one.
        merged, merged_visible, chosen_index = across
        mine = [(index, one.candidate.hit) for index, one in enumerate(merged) if one.member == member_key]
        found = Candidates([hit for _index, hit in mine], sum(1 for index, _hit in mine if index < merged_visible))
        candidate_index = next(position for position, (index, _hit) in enumerate(mine) if index == chosen_index)
    else:
        found = find_candidates(local_csg, local_pt, ask.eps, ask.tolerances, local_ray, **_an(ask.analysis))
    if payload.get("facesOnly"):
        found = _faces_only(found)
        if not found.visible_count:
            return _nothing_at_point("")
        # The first face, not an edge derived from two of them.
        candidate_index = 0
    feature_hits, visible_count = found
    look, space, eps = ask.look, ask.space, ask.eps
    pick = choose(local_csg, navigated, found, candidate_index,
                  lambda hits: best_matching_candidate(hits, timber, ask.held(), look, space), ask.in_drawing,
                  ask.ctrl_click, **_an(ask.analysis))
    new_path, target_csg, feature_label = pick.path, pick.node, pick.label
    feature_type, edge = pick.kind, pick.edge
    located_pick: Optional['LocatedPick'] = pick.located()
    lit = _pick_highlights(mesh, local_csg, timber, local_frame, eps, pick, analysis=ask.analysis)
    mesh_walk_ms = (time.monotonic() - t0) * 1000.0
    hl_verts, hl_idx, matched, total = lit.mesh

    result: PickResultWire = {
        # Echoed back because the viewer can have several timbers selected at
        # once, so it cannot infer which one a result belongs to.
        "memberKey": member_key,
        "path": new_path,
        # What a measurement would hold if this pick became one. Built here
        # because only the runner can see the CSG a path has to be read against
        # -- an edge in particular is not a feature anyone declared, so it has
        # to name the two faces that form it.
        "reference": _pick_reference(
            local_csg, member_key, new_path, feature_label, feature_type, edge, analysis=ask.analysis
        ),
        # How many features are at this point, so the viewer knows how many
        # there are to step through, and what they are called, so it can offer
        # them by name rather than as "the next one".
        # Only those that can be taken: Tab steps through these.
        "candidateCount": visible_count,
        "candidates": _candidates_wire(local_csg, feature_hits, visible_count, analysis=ask.analysis),
        # Which candidate was chosen, matched by name, so the menu can mark it.
        "candidateIndex": next(
            (index for index, hit in enumerate(feature_hits) if hit is pick.hit), None),
        # Where the feature is, unbounded, in world space. What decides whether
        # a pair can be dimensioned is what each PROJECTS to, and the viewer
        # projects on every pointer move -- so it gets the plane or the line and
        # works that out itself between asking.
        "geometry": (_world_geometry_payload(_handle_of(located_pick[0], located_pick[1], timber))
                     if located_pick is not None else None),
        # And where a dimension would attach, cropped to the solid the cuts have
        # left, which is the same anchor the saved measurement resolves to. An
        # edge in particular anchors at the middle of its longest surviving
        # piece, not at the extent it was declared with.
        "at": (_anchor_floats(_handle_of(located_pick[0], located_pick[1], timber), local_csg, analysis=ask.analysis)
               if located_pick is not None else None),
        # What a measurement to this pick would BE: one answer, asked once, and
        # read by the hover colour, the preview and the click alike. See
        # .claude/plans/measuring-states.md -- three readers deriving it separately is
        # what every measurement bug on this branch came down to.
        "verdict": _pick_verdict(state, located_pick, timber, payload, ss),
        # What was selected, and the feature within it if navigation resolved
        # one. feature_label is None while a click is still drilling down
        # through compounds, and the display has to say so rather than name a
        # face belonging to something further in.
        **_describe_pick(target_csg, local_csg, cut_timber, local_pt, eps, feature_label, feature_type,
                         analysis=ask.analysis),
        "derivation": _derivation_wire(
            local_csg, feature_hits, edge if edge is not None and edge.name == feature_label else None,
            analysis=ask.analysis),
        "highlightMesh": {
            "vertices": hl_verts,
            "indices": hl_idx,
        },
        "stats": {
            "meshWalkMs": round(mesh_walk_ms, 2),
            "trianglesMatched": matched,
            "totalTriangles": total,
        },
    }
    normal = result.get("outwardNormal")
    if normal is not None:
        rows = local_frame.rows
        result["worldNormal"] = Float3(*(r.x * normal[0] + r.y * normal[1] + r.z * normal[2] for r in rows))
    if lit.parent is not None:
        result["parentHighlightMesh"] = lit.parent
    if lit.edge_segments is not None:
        # A list: a cut through the middle of an edge leaves a piece either side.
        result["highlightEdgeSegments"] = lit.edge_segments
    _log_pick(member_key, local_pt, ask.tolerances, feature_hits, result)
    return result


def _faces_only(found: 'Candidates') -> 'Candidates':
    """Return `found` with only its faces, keeping which can be taken."""
    from kumiki.csg.cutcsg import CSGFeatureType
    from kumiki.viewer.picking import Candidates

    faces = [(index, hit) for index, hit in enumerate(found.hits) if hit.feature.feature_type() is CSGFeatureType.FACE]
    return Candidates([hit for _index, hit in faces], sum(1 for index, _hit in faces if index < found.visible_count))


class _PickHighlights(NamedTuple):
    """What lights a pick: its triangles, its parent node's triangles (dimmer), and line segments."""
    mesh: Tuple[List[float], List[int], int, int]
    parent: Optional[MeshWire]
    edge_segments: Optional[Any]


def _pick_highlights(mesh: MemberMeshWire, local_csg: 'CutCSG', timber: 'PerfectTimberWithin', local_frame: 'LocalFrame',
                     eps: float, pick: 'Pick', analysis: Any = None) -> _PickHighlights:
    """Return the mesh and lines that light `pick` on its member."""
    from kumiki.viewer.picking import (edge_highlight_segments, extract_highlight_mesh, non_real_plane_outline,
                                       resolve_csg_at_path)

    new_path, target_csg, feature_label = pick.path, pick.node, pick.label
    parent_csg = None
    if new_path:
        parent_csg = resolve_csg_at_path(local_csg, new_path)

    # An edge is drawn as a line whether it was derived or declared: a timber's
    # own arris needs the line as much as a joint's does, and without this it
    # was picked and then nothing was drawn for it.
    highlight_edge = None
    edge_absent = False
    edge_feature = pick.edge_feature
    located_pick = pick.located()
    if edge_feature is not None:
        highlight_edge, edge_absent = edge_highlight_segments(
            edge_feature, target_csg, timber, local_csg, **_an(analysis)
        )
    elif located_pick is not None:
        highlight_edge = non_real_plane_outline(located_pick[0], located_pick[1], timber, local_csg, **_an(analysis))

    # Extract highlight mesh for the selected target
    lit = extract_highlight_mesh(
        mesh["vertices"],
        mesh["indices"],
        target_csg,
        local_frame,
        eps,
        root_csg=local_csg,
        selected_path=new_path,
        selected_ref=parent_csg if feature_label is not None else target_csg,
        feature_label=feature_label,
        edge_feature=pick.edge if (highlight_edge is None and not edge_absent) else None,
        feature_type=pick.kind,
        **_an_pick(analysis),
    )

    # When a feature (face) is selected, also extract the parent labeled CSG mesh
    # so the viewer can render the parent dimmer and the feature brighter.
    parent_hl: Optional[MeshWire] = None
    if feature_label is not None and parent_csg is not None:
        p_verts, p_idx, _, _ = extract_highlight_mesh(
            mesh["vertices"],
            mesh["indices"],
            parent_csg,
            local_frame,
            eps,
            root_csg=local_csg,
            selected_path=new_path,
            selected_ref=parent_csg,
            **_an_pick(analysis),
        )
        if p_verts:
            parent_hl = MeshWire(vertices=p_verts, indices=p_idx)
    return _PickHighlights(lit, parent_hl, highlight_edge)


def _log_pick(
    member_key: str, local_pt: 'Float3', tolerances: 'FeatureTestTolerances',
    feature_hits: List['OwnedFeatureHit'], result: PickResultWire,
) -> None:
    """Log every candidate under the pointer, marking the choice, when KIGUMI_PICK_LOG is set."""
    if not os.environ.get("KIGUMI_PICK_LOG"):
        return

    chosen = result.get("candidateIndex")
    where = ", ".join(f"{float(axis):.4f}" for axis in local_pt)
    log_stderr(
        f"[pick] {member_key} at ({where}) local"
        f"  face={float(tolerances.face) * 1000:.2f}mm"
        f" edge={float(tolerances.edge) * 1000:.2f}mm"
        f" point={float(tolerances.point) * 1000:.2f}mm"
    )
    if not feature_hits:
        log_stderr("[pick]   no features here")
    for index, hit in enumerate(feature_hits):
        feature = hit.feature
        log_stderr(
            f"[pick]   {'>' if index == chosen else ' '} [{index}]"
            f" {feature.feature_type().name:5}"
            f" {'derived ' if feature.is_derived() else 'declared'}"
            f" real={str(feature.real):5}"
            f" group={feature.group.name:14}"
            f" prio={feature.priority:<5}"
            f" {feature.name}"
        )
    log_stderr(
        f"[pick]   -> path={result.get('path')}"
        f" feature={result.get('featureLabel')!r}"
        f" type={result.get('featureType')!r}"
    )


def _handle_find_csg_by_path(state: RunnerState, payload: PathPickRequest, slot_state: Optional['SlotState'] = None) -> PickResultWire:
    """Resolve the CSG at a path and return its highlight."""
    from kumiki.csg.feature_paths import label_name
    from kumiki.viewer.picking import extract_highlight_mesh, non_real_plane_outline, resolve_csg_at_path
    from kumiki.viewer.rule_at_home import LocalFrame
    ss = slot_state if slot_state is not None else state._active
    member_key = payload.get("memberKey")
    path = payload.get("path") or []
    feature_label = payload.get("featureLabel") or None
    eps = 5e-4

    if not isinstance(member_key, str) or member_key not in ss.mesh_cache:
        raise ValueError(f"Unknown memberKey: {member_key}")
    if not isinstance(path, list) or len(path) == 0:
        raise ValueError("path must be a non-empty list of tag strings")

    cached = ss.mesh_cache[member_key]
    local_csg = cached.get("local_csg")
    cut_timber = cached.get("cut_timber")
    mesh = cached.get("mesh")

    if local_csg is None or cut_timber is None or mesh is None:
        raise ValueError(f"No CSG data cached for {member_key}")

    timber = cut_timber.timber
    local_frame = LocalFrame.of(timber.transform)

    # Resolve the CSG node at the given path (no point hint needed)
    target_csg = resolve_csg_at_path(local_csg, path)

    # If a feature name was requested, confirm the target actually declares it.
    # The mesh target stays the CSG either way -- extract_highlight_mesh does
    # the per-face narrowing itself, via feature_label.
    actual_feature_label = None
    if feature_label and feature_label in _declared_feature_names(target_csg):
        actual_feature_label = feature_label

    hl_verts, hl_idx, matched, total = extract_highlight_mesh(
        mesh["vertices"],
        mesh["indices"],
        target_csg,
        local_frame,
        eps,
        root_csg=local_csg,
        selected_path=path,
        selected_ref=target_csg,
        feature_label=actual_feature_label,
    )

    parent_hl: Optional[MeshWire] = None
    if actual_feature_label:
        p_verts, p_idx, _, _ = extract_highlight_mesh(
            mesh["vertices"],
            mesh["indices"],
            target_csg,
            local_frame,
            eps,
            root_csg=local_csg,
            selected_path=path,
            selected_ref=target_csg,
        )
        if p_verts:
            parent_hl = MeshWire(vertices=p_verts, indices=p_idx)

    result: PickResultWire = {
        "memberKey": member_key,
        "path": path,
        "featureLabel": actual_feature_label,
        # Same two fields _describe_pick reports, so the display reads the same
        # whether a node was picked in 3D or clicked in the tree.
        "nodeKind": type(target_csg).__name__,
        "nodeDisplayName": type(target_csg).display_name(),
        "nodeLabel": label_name(target_csg),
        "highlightMesh": {
            "vertices": hl_verts,
            "indices": hl_idx,
        },
        "stats": {
            "trianglesMatched": matched,
            "totalTriangles": total,
        },
    }
    if parent_hl is not None:
        result["parentHighlightMesh"] = parent_hl
    if actual_feature_label:
        named = next((f for f in target_csg.get_declared_features() if f.name == actual_feature_label), None)
        outline = None if named is None else non_real_plane_outline(named, target_csg, cut_timber.timber, local_csg,
                                                                    **_an(ss.analysis))
        if outline:
            result["highlightEdgeSegments"] = outline
    return result


def _resolve_slot(state: RunnerState, payload: Dict[str, Any]) -> SlotState:
    """Return the slot a request targets (default: the active one), rebuilt first if its modules were reloaded."""
    slot_name = payload.get("slot", state.active_slot)
    slot = state.get_slot(slot_name)
    if slot.generation != _project_generation:
        slot = _rebuild_stale_slot(slot)
        state.slots[slot_name] = slot
        # Picks read the mesh cache, which the rebuild emptied.
        build_real_geometry(state, slot)
    return slot


def _rebuild_stale_slot(slot: SlotState) -> SlotState:
    """Return `slot` rebuilt with the current modules, keeping its parameter values as plain data."""
    log_stderr(f"[reload] Rebuilding {slot.file_path.name}: the project's modules were re-imported since it was built")
    values = {
        group.id: {key: group.kiwari.value_payload(key) for key in group.kiwari.declarations}
        for group in slot.kiwari_groups if group.kiwari is not None
    }
    if slot.single_pattern_name:
        rebuilt, _ = _raise_specific_pattern(str(slot.file_path), slot.single_pattern_name, kiwari_values=values)
        return rebuilt
    rebuilt = load_slot_state(str(slot.file_path))
    if values and rebuilt.kiwari_groups:
        rebuilt = load_slot_state(str(slot.file_path), kiwari_values=values, previous_groups=rebuilt.kiwari_groups)
    return rebuilt


def _resolve_slot_name(state: RunnerState, payload: Dict[str, Any]) -> str:
    return payload.get("slot", state.active_slot)


# ---------------------------------------------------------------------------
# Pattern discovery
# ---------------------------------------------------------------------------

_patterns_cache: Optional[PatternListWire] = None


def _list_available_patterns(force_rescan: bool = False) -> PatternListWire:
    """Return metadata for the shipped and local patterns. Cached unless `force_rescan`."""
    global _patterns_cache
    if _patterns_cache is not None and not force_rescan:
        return _patterns_cache

    t0 = time.monotonic()
    from kumiki.librarian import scan_library_index

    sources: List[PatternSourceWire] = []

    # Shipped patterns — bundled inside the kumiki package as kumiki/patterns/
    # (pip-installed) or at the sibling patterns/ folder in a dev checkout.
    def _extract_patterns_from_index(index: Any) -> List[PatternEntryWire]:
        items: List[PatternEntryWire] = []
        for pb_record in index.get("patternbooks", []):
            source_file = pb_record.get("file_path")
            for p in (pb_record.get("patterns") or []):
                path = p.get("path", "")
                tags = list(p.get("tags") or [])
                name = path.split("/")[-1] if path else ""
                items.append({
                    "path": path,
                    "name": name,
                    "tags": tags,
                    "groups": [],
                    "source_file": source_file,
                })
        return items

    try:
        import kumiki
        kumiki_dir = Path(kumiki.__file__).resolve().parent
        shipped_patterns_dir = kumiki_dir / "patterns"
        if not shipped_patterns_dir.is_dir():
            shipped_patterns_dir = kumiki_dir.parent / "patterns"
        if shipped_patterns_dir.is_dir():
            with contextlib.redirect_stdout(sys.stderr):
                index = scan_library_index(str(shipped_patterns_dir))
            patterns_list = _extract_patterns_from_index(index)
            if patterns_list:
                sources.append({"source": "shipped", "folder": str(shipped_patterns_dir), "patterns": patterns_list})
    except Exception as exc:
        log_error(f"[patterns] could not scan the shipped patterns: {exc}")

    # Local project patterns
    if _project_root is not None:
        local_patterns_dir = _project_root / "patterns"
        if local_patterns_dir.is_dir():
            try:
                with contextlib.redirect_stdout(sys.stderr):
                    index = scan_library_index(str(local_patterns_dir))
                patterns_list = _extract_patterns_from_index(index)
                if patterns_list:
                    sources.append({"source": "local", "folder": str(local_patterns_dir), "patterns": patterns_list})
            except Exception as exc:
                log_error(f"[patterns] could not scan the project's patterns: {exc}")

    scan_s = time.monotonic() - t0
    total_patterns = sum(len(s["patterns"]) for s in sources)
    log_stderr(f"[patterns] Scanned {total_patterns} patterns in {scan_s:.2f}s")
    result = PatternListWire(sources=sources, scan_s=scan_s)
    _patterns_cache = result
    return result


def _find_pattern_in_list(pattern_list: List[Any], pattern_name: str) -> Optional[Any]:
    """Return the Pattern in `patterns` matching `path` or `name`."""
    for p in pattern_list:
        path = getattr(p, "path", "")
        if path == pattern_name or path.split("/")[-1] == pattern_name:
            return p
    return None


def _raise_specific_pattern(
    source_file: str,
    pattern_name: str,
    kiwari_values: Optional[Mapping[str, Any]] = None,
) -> Tuple[SlotState, SlotLoadedWire]:
    """Load one pattern from a source file; return (SlotState, result_dict)."""
    resolved = Path(source_file).resolve()
    if not resolved.exists():
        raise FileNotFoundError(f"Pattern source file not found: {resolved}")

    t0 = time.monotonic()
    module = load_module_from_path(resolved, verbose=True)

    pattern_list = _module_patterns(module)
    if pattern_list:
        pattern = _find_pattern_in_list(pattern_list, pattern_name)
        if pattern is None:
            available = [getattr(p, "path", "") for p in pattern_list]
            raise ValueError(f"Pattern '{pattern_name}' not found. Available: {available}")

        from kumiki.rule import create_v3, scalar
        origin = create_v3(scalar(0), scalar(0), scalar(0))
        # A pattern declares its kiwari on the Pattern, so the schema is
        # readable without building -- raise_at binds the values onto it and
        # hands the result in only if this pattern takes one.
        values = (kiwari_values or {}).get(pattern.path)
        bound = _bind_kiwari_values(pattern.kiwari, values if isinstance(values, Mapping) else None)
        with contextlib.redirect_stdout(sys.stderr):
            pattern_result = pattern.raise_at(origin, bound)
        frame = _coerce_viewable_frame(pattern_result, f"Pattern '{pattern.name}'")

        reload_s = time.monotonic() - t0
        slot = SlotState(
            file_path=resolved,
            module=module,
            frame=frame,
            mesh_cache={},
            patternbook=pattern_list,
            single_pattern_name=pattern.path,
            kiwari_groups=(KiwariGroup((pattern.path,), bound),) if bound is not None else (),
            generation=_project_generation,
        )
        result: SlotLoadedWire = {
            "examplePath": str(resolved),
            "patternName": pattern.path,
            "frame": {
                "name": frame.name if hasattr(frame, "name") else pattern.name,
                "timber_count": len(frame.cut_timbers),
                "accessories_count": len(frame.accessories) if hasattr(frame, "accessories") else 0,
            },
            "kiwari": _serialize_kiwari_for_slot(slot),
            "profiling": {"reload_s": reload_s},
        }
        return slot, result

    raise ValueError(
        f"No patterns found in {source_file}. A pattern book marks each pattern with "
        "@pattern(\"group/name\") above the function that builds it."
    )


def _opt_mapping(payload: Dict[str, Any], key: str) -> Optional[Dict[str, Any]]:
    """Return payload[key] if it is a dict, else None."""
    value = payload.get(key)
    return value if isinstance(value, dict) else None


def _require_str(payload: Dict[str, Any], key: str, message: str) -> str:
    """Return payload[key] if it is a non-empty string, else raise ValueError(message)."""
    value = payload.get(key)
    if not isinstance(value, str) or not value:
        raise ValueError(message)
    return value


# --- background jobs ----------------------------------------------------------


def _finishing_in_progress(ss: SlotState) -> bool:
    """Whether the slot's finishing routines may still add drawings."""
    if not getattr(ss.frame, "finishing", ()):
        return False
    return ss.finishing_job is None or ss.finishing_job.state == "running"


def _slot_drawings(ss: SlotState) -> List[DrawingWire]:
    """Return every drawing for the slot's frame."""
    return collect_drawings(ss.frame, ss.file_path, ss.pending_drawings, _finishing_in_progress(ss),
                            analysis=ss.analysis)


def _run_finishing(ss: SlotState, context: "JobContext") -> Dict[str, Any]:
    """Run the slot's finishing routines, putting each drawing they add on the slot's frame."""
    from kumiki.finishing import Finishing

    added: List[str] = []

    def add_drawing(drawing: Any) -> None:
        if context.should_cancel():
            return
        # Older kumiki has no with_drawings, and checks every drawing again.
        add = getattr(ss.frame, "with_drawings", None)
        ss.frame = (add([drawing], **_an(ss.analysis)) if add
                    else replace(ss.frame, drawings=[*ss.frame.drawings, drawing]))
        added.append(drawing.name)
        context.report(drawing=drawing.name, drawingsAdded=len(added))

    finishing = Finishing(on_drawing=add_drawing, on_progress=context.progress, should_cancel=context.should_cancel,
                          **_an(ss.analysis))
    for routine in ss.frame.finishing:
        routine(finishing)
    return {"drawings": added}


def _start_finishing(ss: SlotState, slot_name: str) -> Optional["Job"]:
    """Start the slot's finishing job, once; a cancelled one (a failed reload, a cancel_job) starts
    over from the frame before it. Return the job, or None if the frame has no finishing."""
    if ss.finishing_base is None:
        ss.finishing_base = ss.frame
    if not getattr(ss.finishing_base, "finishing", ()):
        return None
    if ss.finishing_job is None or ss.finishing_job.cancel_event.is_set():
        ss.frame = ss.finishing_base
        ss.finishing_job = _jobs.start("finishing", slot_name, lambda context: _run_finishing(ss, context))
    return ss.finishing_job


def _serialize_tools(frame: Any) -> List[ToolWire]:
    """Return the frame's tools for the viewer to list: name, description and any parameters."""
    tools: List[ToolWire] = []
    for tool in getattr(frame, "tools", []):
        wire: ToolWire = {"name": tool.name, "description": tool.description}
        declared = getattr(tool, "kiwari", None)
        if declared is not None:
            wire["kiwari"] = {**declared.to_payload(), "id": f"tool:{tool.name}", "frames": [], "canSave": False}
        tools.append(wire)
    return tools


#: A feature name a primitive gives itself by number ("arris.3"), left out of a description.
_NUMBERED_FEATURE = re.compile(r"^(arris|corner|cap|side|edge)\.\d+$")


def _feature_constants() -> Dict[str, str]:
    """Return the constant each joint feature name has (kumiki.joints.workshop.feature_names), by name."""
    try:
        from kumiki.joints.workshop import feature_names
    except ImportError:
        return {}
    constants: Dict[str, str] = {}
    for holder in vars(feature_names).values():
        if isinstance(holder, type) and holder.__module__ == feature_names.__name__:
            for attribute, value in vars(holder).items():
                if attribute.isupper() and isinstance(value, str):
                    constants.setdefault(value, f"{holder.__name__}.{attribute}")
    return constants


def describe_timber(frame: Any, path: str) -> Dict[str, Any]:
    """Return what can be measured on the timber at `path`: its own faces, and each joint on it with
    the other timbers it joins and the features it names (with their constants, if they have one)."""
    from kumiki.csg.cutcsg import walk_csg_with_parity
    from kumiki.timber_features import TimberFace

    cuts = {cut.timber.ticket.path: cut for cut in frame.cut_timbers}
    cut = cuts.get(path)
    if cut is None:
        raise ValueError(f"No timber at {path!r}. The timbers are: {', '.join(sorted(cuts))}")
    faces = {}
    for face in TimberFace:
        try:
            faces[face.name.lower()] = cut.face(face).feature.name
        except (KeyError, AttributeError):
            pass
    constants = _feature_constants()

    def named(csg: Any, timber_path: str) -> List[Dict[str, Any]]:
        counts: Dict[Tuple[str, str], int] = {}
        for owner, _ in walk_csg_with_parity(csg):
            for feature in owner.get_declared_features():
                if not _NUMBERED_FEATURE.match(feature.name):
                    key = (feature.name, feature.feature_type().name)
                    counts[key] = counts.get(key, 0) + 1
        return [{"name": name, "type": kind, "on": timber_path, **({"count": count} if count > 1 else {}),
                 **({"constant": constants[name]} if name in constants else {})}
                for (name, kind), count in counts.items()]

    joints = []
    for joint in list(getattr(frame, "source_joints", ()) or ()):
        timbers = [cutting.timber.ticket.path for cutting in joint.cuttings.values()]
        if path not in timbers:
            continue
        features = [feature for cutting in joint.cuttings.values() if cutting.negative_csg is not None
                    for feature in named(cutting.negative_csg, cutting.timber.ticket.path)]
        joints.append({"type": getattr(joint.ticket, "joint_type", None), "name": _joint_display_name(joint),
                       "timbers": timbers, "features": features})
    return {"timber": path, "faces": faces, "joints": joints,
            "howTo": "In Python: cut_timber.face(TimberFace.FRONT), cut_timber.feature(name), joint.feature(constant "
                     "or name, index) for one of several, cut_timber.edge(a, b), cut_timber.corner(edge, face)."}


def _agent_feature(frame: Any, end: Any, analysis: Any = None) -> AnchorWire:
    """Return the feature an agent names, as a measurement's end.

    `end` is {"timber": its path, "feature": a face (top, front, ...) or a name describe_timber lists,
    "index": which of several}, or a feature path as the viewer's selection gives it.
    """
    from kumiki.csg.feature_paths import to_feature_path
    from kumiki.timber_features import TimberFace

    if not isinstance(end, Mapping):
        raise ValueError(f"A measurement's end is {{timber, feature}}, got {end!r}")
    if "csgPath" in end or "a" in end:
        path = deserialize_feature_path(end)
        if path is None:
            raise ValueError(f"Not a feature path: {end!r}")
        # Written out again, so where it was and what it looked like (a selection's) are left behind.
        return cast(AnchorWire, serialize_feature_path(path))
    cuts = {cut.timber.ticket.path: cut for cut in frame.cut_timbers}
    cut = cuts.get(str(end.get("timber") or ""))
    if cut is None:
        raise ValueError(f"No timber at {end.get('timber')!r}. The timbers are: {', '.join(sorted(cuts))}")
    name = str(end.get("feature") or "")
    faces = {face.name.lower(): face for face in TimberFace}
    try:
        handle = cut.face(faces[name.lower()]) if name.lower() in faces else cut.feature(name, end.get("index"))
    except (KeyError, ValueError) as error:
        raise ValueError(f"{cut.timber.ticket.path!r} has no feature {name!r} to measure to: {error}. "
                         "describe the timber to list its features.") from error
    path = to_feature_path(handle, frame, **_an(analysis))
    if path is None:
        raise ValueError(f"The feature {name!r} of {cut.timber.ticket.path!r} is not on the frame as built")
    return cast(AnchorWire, serialize_feature_path(path))


def agent_measure(ss: SlotState, payload: Mapping[str, Any]) -> Dict[str, Any]:
    """Add, change or remove a measurement for an agent; return what it measures and the view it is in.

    It is added unsaved, as one made by hand is. With no `drawing` it is the 3D view's; with one it
    is on that drawing's `viewport`. Adding one for a pair already measured there replaces it, which
    is how a dimension from the code is given another label or placement.
    """
    from kumiki.csg.feature_paths import resolve_feature_path
    from kumiki.drawings.measure import Measure, MeasurementKind, MeasurementOperation, MeasurementSpace

    frame = ss.frame
    a, b = (_agent_feature(frame, payload.get(key), analysis=ss.analysis) for key in ("a", "b"))
    scenes = _slot_drawings(ss)
    wanted = payload.get("drawing")
    if wanted in (None, "", "3d"):
        drawing_id, viewport_id, in_three_d = THREE_D_MEASUREMENTS_ID, THREE_D_MEASUREMENTS_VIEWPORT, True
    else:
        drawing = next((one for one in scenes if wanted in (one.get("id"), one.get("name"))
                        and one.get("id") != THREE_D_MEASUREMENTS_ID), None)
        if drawing is None:
            names = sorted(str(one.get("name")) for one in scenes if one.get("id") != THREE_D_MEASUREMENTS_ID)
            raise ValueError(f"No drawing {wanted!r}. The drawings are: {', '.join(names) or 'none'}")
        views = [str(view.get("id")) for view in drawing.get("viewports") or []
                 if view.get("projection") == "orthographic"]
        viewport_id = str(payload.get("viewport") or (views[0] if len(views) == 1 else ""))
        if viewport_id not in views:
            raise ValueError(f"Say which viewport of {drawing.get('name')!r} to measure on: {', '.join(views)}")
        drawing_id, in_three_d = str(drawing["id"]), False

    measure = MeasureWire(a=a, b=b, measureId=None)
    if payload.get("remove") is True:
        removed = delete_measurement(frame, ss.file_path, ss.pending_drawings, drawing_id, viewport_id, measure,
                                     analysis=ss.analysis)
        return {"removed": removed is not None, "drawing": drawing_id, "viewport": viewport_id,
                "scenes": _slot_drawings(ss)}

    asked = payload.get("kind")
    if asked not in (None, "distance", "angle"):
        raise ValueError(f"A measurement's kind is 'distance' or 'angle', got {asked!r}")
    operation = {None: None, "distance": MeasurementOperation.DISTANCE, "angle": MeasurementOperation.ANGLE}[asked]
    if in_three_d:
        try:
            from kumiki.drawings.kigumi_measuring_helpers import settled_in_three_d
        except ImportError:
            raise ValueError("Measuring in the 3D view needs kumiki 0.9.21 or newer") from None

        ends = [resolve_feature_path(cast(Any, deserialize_feature_path(end)), frame, **_an(ss.analysis)) for end in (a, b)]
        if any(end is None for end in ends):
            raise ValueError("One of the features is not on the frame as built")
        kind = None if operation is None else MeasurementKind(operation, MeasurementSpace.THREE_D)
        settled = settled_in_three_d(Measure(cast(Any, ends[0]), cast(Any, ends[1]), kind=kind), **_an(ss.analysis))
        measure["kind"] = cast(Any, settled.kind).as_wire()
        measure["plane"] = cast(Any, settled.plane).as_wire()
    else:
        # A dimension already there for the pair is the one meant: an override matches it on its kind and id.
        pair = _measure_pair_identity(measure)
        there = next((one for scene in scenes if scene.get("id") == drawing_id
                      for view in scene.get("viewports") or [] if view.get("id") == viewport_id
                      for one in view.get("measurements") or [] if _measure_pair_identity(one) == pair), None)
        if there is not None:
            measure["measureId"] = there.get("measureId")
            measure["kind"] = there.get("kind")
        if operation is not None:
            measure["kind"] = cast(MeasureKindWire, MeasurementKind(operation, MeasurementSpace.PROJECTED).as_wire())
    if isinstance(payload.get("label"), str):
        measure["label"] = payload["label"]
    placement = payload.get("placement")
    if isinstance(placement, Mapping) and isinstance(placement.get("offset"), (int, float)):
        measure["placement"] = cast(PlacementWire, {"offset": float(placement["offset"]),
                                                    **({"along": float(placement["along"])}
                                                       if isinstance(placement.get("along"), (int, float)) else {})})
    add_measurement(frame, ss.file_path, ss.pending_drawings, drawing_id, viewport_id, measure, analysis=ss.analysis)

    scenes = _slot_drawings(ss)
    pair = _measure_pair_identity(measure)
    shown = next((one for scene in scenes if scene.get("id") == drawing_id
                  for view in scene.get("viewports") or [] if view.get("id") == viewport_id
                  for one in view.get("measurements") or [] if _measure_pair_identity(one) == pair), None)
    settled_wire = (shown or {}).get("settled") or {}
    return {"value": settled_wire.get("value"), "kind": settled_wire.get("kind"), "reason": settled_wire.get("reason"),
            "unresolved": (shown or {}).get("unresolved"), "drawing": drawing_id, "viewport": viewport_id,
            "scenes": scenes}


EXTRA_ACCESSORY_KEY_PREFIX = "accessory:extra#"


def run_tool(ss: SlotState, name: str, values: Optional[Mapping[str, Any]] = None) -> Dict[str, Any]:
    """Run the frame's tool `name`, with `values` for its parameters if it takes any.

    Return the text it gives and, as `extraAccessories`, the meshes of every extra accessory now shown.
    """
    tools = list(getattr(ss.frame, "tools", []))
    tool = next((tool for tool in tools if tool.name == name), None)
    if tool is None:
        raise ValueError(f"No tool named {name!r}. Available: {[tool.name for tool in tools]}")
    kigumi = None
    try:
        from kumiki.finishing import Kigumi
        kigumi = Kigumi([(shown, accessory) for _, shown, accessory, _ in ss.extra_accessories])
    except ImportError:
        pass  # an older kumiki: its tools take no kigumi
    with contextlib.redirect_stdout(sys.stderr):
        # kumiki 0.9.0's Tool has no call, and no parameters.
        if not hasattr(tool, "call"):
            output = tool.run()
        elif kigumi is not None:
            output = tool.call(values, kigumi=kigumi)
        else:
            output = tool.call(values)
    if not isinstance(output, str):
        raise TypeError(f"tool {name!r} returned {type(output).__name__}, expected str")
    if kigumi is not None:
        _set_extra_accessories(ss, kigumi.extra_accessories)
    return {"name": name, "output": output, "extraAccessories": _extra_accessory_meshes(ss)}


def _set_extra_accessories(ss: SlotState, wanted: Sequence[Tuple[str, Any]]) -> None:
    """Make `wanted` (name, accessory) the slot's extra accessories, meshing only those not already shown."""
    shown = {(id(accessory), name): (key, mesh) for key, name, accessory, mesh in ss.extra_accessories}
    kept: List[Tuple[str, str, Any, MemberMeshWire]] = []
    for name, accessory in wanted:
        existing = shown.pop((id(accessory), name), None)
        if existing is not None:
            kept.append((existing[0], name, accessory, existing[1]))
            continue
        key = f"{EXTRA_ACCESSORY_KEY_PREFIX}{ss.extra_accessory_serial}"
        ss.extra_accessory_serial += 1
        mesh = _accessory_to_triangle_mesh_payload(accessory, accessory.get_csg_local(), key, name)
        mesh["extraAccessory"] = True
        kept.append((key, name, accessory, mesh))
    for key, _ in shown.values():
        ss.mesh_cache.pop(key, None)
    for key, _, _, mesh in kept:
        ss.mesh_cache[key] = {"mesh": mesh}
    ss.extra_accessories = kept


def _extra_accessory_meshes(ss: SlotState) -> List[MemberMeshWire]:
    """Return the meshes of the slot's extra accessories, in order."""
    return [mesh for _, _, _, mesh in ss.extra_accessories]


def remove_extra_accessories(ss: SlotState, keys: Sequence[str]) -> Dict[str, Any]:
    """Remove the extra accessories with member keys `keys`; return the meshes of those left."""
    gone = set(keys)
    for key in gone:
        ss.mesh_cache.pop(key, None)
    ss.extra_accessories = [entry for entry in ss.extra_accessories if entry[0] not in gone]
    return {"extraAccessories": _extra_accessory_meshes(ss)}


class JobContext:
    """What a job's work is given: whether it has been cancelled, and a way to report progress."""

    def __init__(self, job: "Job") -> None:
        self._job = job

    def should_cancel(self) -> bool:
        return self._job.cancel_event.is_set()

    def progress(self, done: int, total: Optional[int] = None, label: Optional[str] = None) -> None:
        """Report `done` of `total` steps, with what is being done now."""
        self.report(done=done, total=total, label=label)

    def report(self, **fields: Any) -> None:
        """Send a job_progress event with `fields`, unless the job has been cancelled."""
        if not self.should_cancel():
            emit_message(self._job.event("job_progress", **fields))


@dataclass
class Job:
    """A piece of work running on its own thread for a slot. `kind` names what it is ("assembly")."""
    job_id: str
    kind: str
    slot: str
    cancel_event: threading.Event
    started_at: float
    state: str = "running"
    elapsed_s: Optional[float] = None

    def wire(self) -> JobWire:
        timing: JobTimingWire = {} if self.elapsed_s is None else {"elapsedS": self.elapsed_s}
        return {"jobId": self.job_id, "kind": self.kind, "slot": self.slot, "state": self.state, "timing": timing}

    def event(self, event_type: str, **fields: Any) -> JobEventWire:
        return cast(JobEventWire, {"type": event_type, **self.wire(), **fields})


class Jobs:
    """The runner's background jobs. Each runs `work(context)` on a thread, at most one of a kind per
    slot, and says how it went in job events: job_started, then job_result, job_failed or
    job_cancelled. A cancelled job's result is never sent."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._running: Dict[str, Job] = {}
        self._next = 0

    def start(self, kind: str, slot: str, work: Callable[[JobContext], Any]) -> Job:
        """Start `work` as a `kind` job for `slot`, cancelling one of the same kind running for it."""
        with self._lock:
            for running in list(self._running.values()):
                if running.kind == kind and running.slot == slot:
                    self._cancel(running)
            self._next += 1
            job = Job(f"{kind}-{self._next}", kind, slot, threading.Event(), time.monotonic())
            self._running[job.job_id] = job
        emit_message(job.event("job_started"))
        threading.Thread(target=self._run, args=(job, work), name=job.job_id, daemon=True).start()
        return job

    def _run(self, job: Job, work: Callable[[JobContext], Any]) -> None:
        try:
            result = work(JobContext(job))
            outcome: Tuple[str, Dict[str, Any]] = ("job_result", {"result": result})
        except Exception as exc:  # noqa: BLE001 -- a job's failure is reported, never raised into the runner
            outcome = ("job_failed", {"error": {"message": str(exc), "type": type(exc).__name__,
                                                "traceback": traceback.format_exc()}})
        with self._lock:
            self._running.pop(job.job_id, None)
            job.elapsed_s = time.monotonic() - job.started_at
            if job.cancel_event.is_set():
                job.state = "cancelled"
            else:
                job.state = "done" if outcome[0] == "job_result" else "failed"
        if job.state == "cancelled":
            log_stderr(f"[job] {job.job_id} [{job.slot}] cancelled after {job.elapsed_s:.3f}s")
            emit_message(job.event("job_cancelled"))
        else:
            log_debug(f"[job] {job.job_id} [{job.slot}] {job.state} in {job.elapsed_s:.3f}s")
            emit_message(job.event(outcome[0], **outcome[1]))

    @staticmethod
    def _cancel(job: Job) -> None:
        job.cancel_event.set()

    def cancel(self, job_id: str) -> bool:
        """Tell job `job_id` to stop; return whether it was running."""
        with self._lock:
            job = self._running.get(job_id)
            if job is not None:
                self._cancel(job)
            return job is not None

    def cancel_slot(self, slot: str) -> None:
        """Tell every job running for `slot` to stop: its frame is being replaced."""
        with self._lock:
            for job in self._running.values():
                if job.slot == slot:
                    self._cancel(job)

    def running(self) -> List[JobWire]:
        with self._lock:
            return [job.wire() for job in self._running.values()]


_jobs = Jobs()


def handle_request(state: RunnerState, request: Dict[str, Any]) -> Tuple[RunnerState, ResponseWire, bool]:
    request_id = request.get("id")
    command = request.get("command")
    payload = request.get("payload") or {}

    if not isinstance(command, str):
        raise ValueError("Request must include a string 'command'")

    if command == "ping":
        return state, make_success_response(request_id, command, {"pong": True}), False

    if command == "reload_example":
        slot_name = _resolve_slot_name(state, payload)
        _jobs.cancel_slot(slot_name)
        old_slot = state.slots.get(slot_name)
        next_path = payload.get("filePath", str(state.get_slot(slot_name).file_path))
        kiwari_values = _opt_mapping(payload, "kiwari")
        old_cache = old_slot.mesh_cache if old_slot else {}
        t0 = time.monotonic()

        # If this slot was loaded for a single pattern, re-raise just that pattern
        if old_slot and old_slot.single_pattern_name:
            next_slot, _ = _raise_specific_pattern(
                next_path,
                old_slot.single_pattern_name,
                kiwari_values=kiwari_values,
            )
            next_slot.mesh_cache = old_cache
        else:
            next_slot = load_slot_state(
                next_path,
                old_cache,
                kiwari_values=kiwari_values,
                previous_groups=old_slot.kiwari_groups if old_slot else (),
            )

        reload_s = time.monotonic() - t0
        state.slots[slot_name] = next_slot
        result = {
            "examplePath": str(next_slot.file_path),
            "frame": {
                "name": next_slot.frame.name,
                "timber_count": len(next_slot.frame.cut_timbers),
                "accessories_count": len(next_slot.frame.accessories),
            },
            "kiwari": _serialize_kiwari_for_slot(next_slot),
            "profiling": {"reload_s": reload_s},
        }
        return state, make_success_response(request_id, command, result), False

    if command == "get_frame":
        ss = _resolve_slot(state, payload)
        frame_payload = serialize_frame(ss.frame)
        frame_payload["kiwari"] = _serialize_kiwari_for_slot(ss)
        frame_payload["tools"] = _serialize_tools(ss.frame)
        frame_payload["kumikiVersion"] = _written_by()["kumiki"]
        return state, make_success_response(request_id, command, frame_payload), False

    if command == "get_drawings":
        ss = _resolve_slot(state, payload)
        return state, make_success_response(request_id, command, {
            "scenes": _slot_drawings(ss),
        }), False

    if command == "save_drawings":
        # Everything at once, and only what the file is responsible for.
        ss = _resolve_slot(state, payload)
        drawings = _slot_drawings(ss)
        written = write_drawings_file(ss.file_path, drawings)
        # They are the file's now, so nothing is pending and the next read finds
        # them there. Keeping them would give the same drawing two answers.
        ss.pending_drawings = []
        return state, make_success_response(request_id, command, {
            "path": written,
            "removed": not Path(written).exists(),
            "scenes": _slot_drawings(ss),
        }), False

    if command == "add_measurement":
        ss = _resolve_slot(state, payload)
        _check_plane_matches_view(
            _slot_drawings(ss),
            str(payload.get("drawingId") or ""), str(payload.get("viewportId") or ""), payload.get("plane"))
        add_measurement(
            ss.frame, ss.file_path, ss.pending_drawings,
            str(payload.get("drawingId") or ""),
            str(payload.get("viewportId") or ""),
            _requested_measure(payload, whole=True),
            analysis=ss.analysis,
        )
        return state, make_success_response(request_id, command, {
            "scenes": _slot_drawings(ss),
        }), False

    if command == "agent_measure":
        ss = _resolve_slot(state, payload)
        return state, make_success_response(request_id, command, agent_measure(ss, payload)), False

    if command == "update_measurement":
        ss = _resolve_slot(state, payload)
        update_measurement(
            ss.frame, ss.file_path, ss.pending_drawings,
            str(payload.get("drawingId") or ""),
            str(payload.get("viewportId") or ""),
            _requested_measure(payload),
            cast(MeasurementRequest, payload).get("changes") or MeasureWire(),
            analysis=ss.analysis,
        )
        return state, make_success_response(request_id, command, {
            "scenes": _slot_drawings(ss),
        }), False

    if command == "set_drawing_layout":
        ss = _resolve_slot(state, payload)
        layout = payload.get("layout")
        set_drawing_layout(ss.frame, ss.file_path, ss.pending_drawings, str(payload.get("drawingId") or ""),
                           layout if isinstance(layout, dict) else None, analysis=ss.analysis)
        return state, make_success_response(request_id, command, {
            "scenes": _slot_drawings(ss),
        }), False

    if command == "feature_highlights":
        ss = _resolve_slot(state, payload)
        references = payload.get("references")
        if not isinstance(references, list):
            raise ValueError("feature_highlights requires payload.references, a list")
        return state, make_success_response(request_id, command, {
            "highlights": feature_highlights(ss, references),
        }), False

    if command == "get_drawing_lines":
        ss = _resolve_slot(state, payload)
        member_keys = payload.get("memberKeys")
        if member_keys is not None and not isinstance(member_keys, list):
            raise ValueError("get_drawing_lines takes payload.memberKeys, a list")
        return state, make_success_response(request_id, command, {"members": drawing_lines(ss, member_keys)}), False

    if command == "restore_measurement":
        ss = _resolve_slot(state, payload)
        restore_measurement(
            ss.frame, ss.file_path, ss.pending_drawings,
            str(payload.get("drawingId") or ""),
            str(payload.get("viewportId") or ""),
            _requested_measure(payload),
            analysis=ss.analysis,
        )
        return state, make_success_response(request_id, command, {
            "scenes": _slot_drawings(ss),
        }), False

    if command == "delete_measurement":
        ss = _resolve_slot(state, payload)
        delete_measurement(
            ss.frame, ss.file_path, ss.pending_drawings,
            str(payload.get("drawingId") or ""),
            str(payload.get("viewportId") or ""),
            _requested_measure(payload),
            analysis=ss.analysis,
        )
        return state, make_success_response(request_id, command, {
            "scenes": _slot_drawings(ss),
        }), False

    if command == "create_drawing_from_selection":
        ss = _resolve_slot(state, payload)
        drawing = create_drawing_from_selection(ss.frame, payload.get("member_keys") or [], analysis=ss.analysis)
        existing = _slot_drawings(ss)
        drawing["id"] = _unique_drawing_id(drawing["name"], {d["id"] for d in existing})
        # The name follows the id, so drawing the same piece twice gives two
        # rows you can tell apart rather than two called the same thing.
        drawing["name"] = drawing["id"]
        drawing["origin"] = ORIGIN_FILE
        ss.pending_drawings.append(drawing)
        return state, make_success_response(request_id, command, {
            "scenes": _slot_drawings(ss),
            "enterId": drawing["id"],
        }), False

    if command == "get_default_drawing_for_debugging":
        # Testing scaffolding; see build_default_drawing_for_debugging. Kept out
        # of the frame payload so a drawing never re-serializes geometry.
        ss = _resolve_slot(state, payload)
        drawing = build_default_drawing_for_debugging(ss.frame, analysis=ss.analysis)
        return state, make_success_response(request_id, command, {"scenes": [drawing]}), False

    if command == "get_layers_tree":
        ss = _resolve_slot(state, payload)
        return state, make_success_response(request_id, command, serialize_layers(ss.frame, ss.frame_parts)), False

    if command == "get_assembly":
        # Deferred from get_layers_tree so the frame renders before the (potentially slow)
        # disassembly solve runs: answered at once, the result comes as a job_result event.
        slot_name = _resolve_slot_name(state, payload)
        ss = _resolve_slot(state, payload)

        def _solve_assembly(context: JobContext) -> Dict[str, Any]:
            timber_entries, accessory_entries = _assign_member_keys(ss.frame)
            return {"assembly": _build_assembly_payload(
                ss.frame, timber_entries, accessory_entries, should_cancel=context.should_cancel)}

        job = _jobs.start("assembly", slot_name, _solve_assembly)
        return state, make_success_response(request_id, command, {"assembly": {"pending": True}, "jobId": job.job_id}), False

    if command == "run_finishing":
        # Asked for once the frame is shown, like get_assembly. Each drawing a routine adds is
        # announced in a job_progress event; get_drawings then includes it.
        slot_name = _resolve_slot_name(state, payload)
        ss = _resolve_slot(state, payload)
        job = _start_finishing(ss, slot_name)
        return state, make_success_response(request_id, command, {"jobId": job and job.job_id}), False

    if command == "list_tools":
        ss = _resolve_slot(state, payload)
        return state, make_success_response(request_id, command, {"tools": _serialize_tools(ss.frame)}), False

    if command == "run_tool":
        ss = _resolve_slot(state, payload)
        name = _require_str(payload, "name", "run_tool requires payload.name")
        return state, make_success_response(request_id, command, run_tool(ss, name, _opt_mapping(payload, "kiwari"))), False

    if command == "describe_timber":
        ss = _resolve_slot(state, payload)
        path = _require_str(payload, "timber", "describe_timber requires payload.timber")
        return state, make_success_response(request_id, command, describe_timber(ss.frame, path)), False

    if command == "remove_extra_accessories":
        ss = _resolve_slot(state, payload)
        keys = payload.get("keys")
        if not isinstance(keys, list) or not all(isinstance(key, str) for key in keys):
            raise ValueError("remove_extra_accessories requires payload.keys, a list of member keys")
        return state, make_success_response(request_id, command, remove_extra_accessories(ss, keys)), False

    if command == "cancel_job":
        job_id = _require_str(payload, "jobId", "cancel_job requires payload.jobId")
        return state, make_success_response(request_id, command, {"cancelled": _jobs.cancel(job_id)}), False

    if command == "list_jobs":
        return state, make_success_response(request_id, command, {"jobs": _jobs.running()}), False

    if command == "get_csg_tree":
        ss = _resolve_slot(state, payload)
        member_key = _require_str(payload, "memberKey", "get_csg_tree requires payload.memberKey")
        cached = ss.mesh_cache.get(member_key)
        cut_timber = cached.get("cut_timber") if cached else None
        if cut_timber is None:
            # Fall back to scanning frame for the matching memberKey by name+occurrence.
            timber_entries, _ = _assign_member_keys(ss.frame)
            match = next((e for e in timber_entries if e["memberKey"] == member_key), None)
            if match is None:
                raise ValueError(f"Unknown memberKey: {member_key}")
            cut_timber = match["cutTimber"]
        result = serialize_cut_csg_tree(cut_timber)
        result["memberKey"] = member_key
        return state, make_success_response(request_id, command, result), False

    if command == "get_geometry":
        ss = _resolve_slot(state, payload)
        t0 = time.monotonic()
        geometry = build_real_geometry(state, ss)
        geometry_s = time.monotonic() - t0
        geometry["profiling"] = {"geometry_s": geometry_s}
        return state, make_success_response(request_id, command, geometry), False

    if command == "hover_feature_at_point":
        ss = _resolve_slot(state, payload)
        result = _handle_hover_feature_at_point(state, cast(PickRequest, payload), ss)
        return state, make_success_response(request_id, command, result), False

    if command == "find_csg_at_point":
        ss = _resolve_slot(state, payload)
        result = _handle_find_csg_at_point(state, cast(PickRequest, payload), ss)
        return state, make_success_response(request_id, command, result), False

    if command == "find_csg_by_path":
        ss = _resolve_slot(state, payload)
        result = _handle_find_csg_by_path(state, cast(PathPickRequest, payload), ss)
        return state, make_success_response(request_id, command, result), False

    if command in ("get_stl_placement", "prepare_stl_placement"):
        from kumiki.stl import STLTimber, STLPlacement
        ss = _resolve_slot(state, payload)
        entries, _ = _assign_member_keys(ss.frame)
        entry = next((entry for entry in entries if entry["memberKey"] == payload.get("memberKey")), None)
        if entry is None or not isinstance(entry["timber"], STLTimber):
            raise ValueError("The selected STL timber is no longer in this frame")
        timber = entry["timber"]
        if command == "get_stl_placement":
            result = {
                "memberKey": entry["memberKey"], "name": entry["displayName"],
                "vertices": timber.mesh.vertices, "faces": timber.mesh.faces,
                "size": [float(timber.size[0]), float(timber.size[1]), float(timber.length)],
                "placement": (timber.placement or STLPlacement()).to_dict(),
                "source": timber.source.path if timber.source else None,
            }
        else:
            from stl_placement import prepare_edit
            count = sum(getattr(e["timber"], "source", None) == timber.source for e in entries)
            result = prepare_edit(timber, payload.get("placement", {}), _project_root or ss.file_path.parent, count)
        return state, make_success_response(request_id, command, result), False

    # --- Slot management ---

    if command == "load_slot":
        slot_name = _require_str(payload, "slot", "load_slot requires payload.slot")
        _jobs.cancel_slot(slot_name)
        file_path = _require_str(payload, "filePath", "load_slot requires payload.filePath")
        t0 = time.monotonic()
        new_slot = load_slot_state(file_path, kiwari_values=_opt_mapping(payload, "kiwari"))
        reload_s = time.monotonic() - t0
        state.slots[slot_name] = new_slot
        log_debug(f"[slot] Loaded slot '{slot_name}' from {file_path}")
        result = {
            "slot": slot_name,
            "examplePath": str(new_slot.file_path),
            "frame": {
                "name": new_slot.frame.name if hasattr(new_slot.frame, "name") else None,
                "timber_count": len(new_slot.frame.cut_timbers),
                "accessories_count": len(new_slot.frame.accessories) if hasattr(new_slot.frame, "accessories") else 0,
            },
            "kiwari": _serialize_kiwari_for_slot(new_slot),
            "profiling": {"reload_s": reload_s},
        }
        return state, make_success_response(request_id, command, result), False

    if command == "unload_slot":
        slot_name = _require_str(payload, "slot", "unload_slot requires payload.slot")
        _jobs.cancel_slot(slot_name)
        if slot_name == state.active_slot:
            raise ValueError(f"Cannot unload the active slot '{slot_name}'")
        removed = slot_name in state.slots
        if removed:
            del state.slots[slot_name]
            log_debug(f"[slot] Unloaded slot '{slot_name}'")
        return state, make_success_response(request_id, command, {"slot": slot_name, "removed": removed}), False

    if command == "list_slots":
        slot_info = {}
        for name, ss in state.slots.items():
            slot_info[name] = {
                "filePath": str(ss.file_path),
                "frameName": ss.frame.name if hasattr(ss.frame, "name") else None,
                "timberCount": len(ss.frame.cut_timbers),
            }
        return state, make_success_response(request_id, command, {
            "slots": slot_info,
            "activeSlot": state.active_slot,
        }), False

    # --- Tools ---


    # --- Pattern discovery ---

    if command == "list_available_patterns":
        force_rescan = bool(payload.get("rescan", False))
        result = _list_available_patterns(force_rescan=force_rescan)
        return state, make_success_response(request_id, command, result), False

    if command == "raise_specific_pattern":
        slot_name = _require_str(payload, "slot", "raise_specific_pattern requires payload.slot")
        source_file = _require_str(payload, "sourceFile", "raise_specific_pattern requires payload.sourceFile")
        pattern_name = _require_str(payload, "patternName", "raise_specific_pattern requires payload.patternName")
        new_slot, result = _raise_specific_pattern(
            source_file, pattern_name, kiwari_values=_opt_mapping(payload, "kiwari")
        )
        state.slots[slot_name] = new_slot
        result["slot"] = slot_name
        log_stderr(f"[slot] Raised pattern '{pattern_name}' in slot '{slot_name}'")
        return state, make_success_response(request_id, command, result), False

    if command == "save_parameters":
        ss = _resolve_slot(state, payload)
        written = _write_parameters_file(ss)
        log_stderr(f"[parameters] Saved to {written}")
        return state, make_success_response(request_id, command, {
            "path": written,
            "saved": {group.id: list(group.kiwari.changed_from_defaults()) for group in ss.kiwari_groups},
        }), False

    if command == "render_drawing_svg":
        from kumiki.drawings.svg import DrawingSolid, render_svg_sheet
        from kumiki.csg.cutcsg import adopt_csg
        from kumiki.rule import Transform

        ss = _resolve_slot(state, payload)
        sheet = payload["sheet"]
        wanted = set(sheet["visible"]) if any("camera" in view for view in sheet["views"]) else set()
        solids = {}
        timbers, accessories = _assign_member_keys(ss.frame)
        for entry in timbers:
            key = entry["memberKey"]
            if key not in wanted:
                continue
            cut, timber = entry["cutTimber"], entry["timber"]
            mode = sheet.get("geometryMode")
            if mode == "perfectTimberWithin":
                root = cut.render_perfect_timber_within_with_cuts_csg_local()
            elif mode in ("perfectBoxNoJoints", "roughBoxNoJoints"):
                box = (cut.get_perfect_timber_within_bounding_box_prism() if mode == "perfectBoxNoJoints"
                       else cut.get_rough_bounding_box_prism())
                root = adopt_csg(Transform.identity(), timber.transform, box)
            else:
                root = cut.render_timber_with_cuts_csg_local()
            solids[key] = DrawingSolid(root, timber.transform, timber, **_an(ss.analysis))
        for item in accessories:
            if item["memberKey"] in wanted:
                accessory = item["accessory"]
                solids[item["memberKey"]] = DrawingSolid(accessory.get_csg_local(),
                                                         getattr(accessory, "transform", Transform.identity()))
        if missing := wanted - solids.keys():
            raise ValueError(f"Drawing members changed before export: {sorted(missing)}")
        return state, make_success_response(request_id, command, {"svg": render_svg_sheet(solids, sheet,
                                                                                          **_an(ss.analysis))}), False

    if command == "export_member":
        ss = _resolve_slot(state, payload)
        member_key = payload.get("memberKey")
        export_format = str(payload.get("format", "stl")).lower()
        output_dir_raw = payload.get("outputDir")

        if export_format not in {"stl", "step"}:
            raise ValueError("export_member requires payload.format to be 'stl' or 'step'")
        if not isinstance(member_key, str) or not member_key:
            raise ValueError("export_member requires payload.memberKey")
        if not isinstance(output_dir_raw, str) or not output_dir_raw:
            raise ValueError("export_member requires payload.outputDir")

        output_dir = Path(output_dir_raw).resolve()
        if _project_root is not None:
            allowed_root = (_project_root / "kigumi_exports").resolve()
            try:
                output_dir.relative_to(allowed_root)
            except ValueError as exc:
                raise ValueError("export_member outputDir must be inside project kigumi_exports/") from exc

        timber_entries, _accessory_entries = _assign_member_keys(ss.frame)
        entry = next((e for e in timber_entries if e["memberKey"] == member_key), None)
        if entry is None:
            raise ValueError(f"Unknown memberKey: {member_key}")

        from kumiki.blueprint import export_cut_timber_stl, export_cut_timber_step

        output_dir.mkdir(parents=True, exist_ok=True)
        base_name = entry["timber"].ticket.path or entry["displayName"]
        dest = output_dir / f"{base_name}.{export_format}"
        if export_format == "stl":
            export_cut_timber_stl(entry["cutTimber"], dest, local=True, **_clearance_kwargs(payload),
                                  **_scale_kwargs(payload))
        else:
            export_cut_timber_step(entry["cutTimber"], dest, local=True, **_scale_kwargs(payload))

        return state, make_success_response(request_id, command, {
            "format": export_format,
            "memberKey": member_key,
            "outputDir": str(output_dir),
            "files": [str(dest)],
        }), False

    if command == "export_frame":
        ss = _resolve_slot(state, payload)
        export_format = str(payload.get("format", "stl")).lower()
        output_dir_raw = payload.get("outputDir")
        include_combined = bool(payload.get("includeCombined", True))
        include_individuals = bool(payload.get("includeIndividuals", True))
        include_accessories = bool(payload.get("includeAccessories", True))

        if export_format not in {"stl", "step", "3mf", "obj"}:
            raise ValueError("export_frame requires payload.format to be 'stl', 'step', '3mf', or 'obj'")
        if not isinstance(output_dir_raw, str) or not output_dir_raw:
            raise ValueError("export_frame requires payload.outputDir")

        output_dir = Path(output_dir_raw).resolve()
        if _project_root is not None:
            allowed_root = (_project_root / "kigumi_exports").resolve()
            try:
                output_dir.relative_to(allowed_root)
            except ValueError as exc:
                raise ValueError("export_frame outputDir must be inside project kigumi_exports/") from exc

        from kumiki.blueprint import (
            export_frame_stl,
            export_frame_3mf,
            export_frame_obj,
            export_frame_step,
        )

        # export_format is validated above, and the file extension equals the
        # format name for every supported format — so combined_name/glob are
        # derived from it directly (no per-format string can drift).
        exporters = {
            "stl": export_frame_stl,
            "3mf": export_frame_3mf,
            "obj": export_frame_obj,
            "step": export_frame_step,
        }
        scale = _scale_kwargs(payload)
        if export_format in {"stl", "3mf"} and (clearance := _clearance_kwargs(payload)):
            # Clearance is for printing: STL and 3MF only.
            print_exporter = export_frame_stl if export_format == "stl" else export_frame_3mf
            written = print_exporter(ss.frame, output_dir, combined=include_combined,
                                     include_accessories=include_accessories, clearance=clearance["clearance"], **scale)
        else:
            written = exporters[export_format](
                ss.frame,
                output_dir,
                combined=include_combined,
                include_accessories=include_accessories,
                **scale,
            )
        combined_name = f"_combined.{export_format}"
        extension_glob = f"*.{export_format}"

        if not include_individuals:
            for candidate in output_dir.glob(extension_glob):
                if candidate.name == combined_name:
                    continue
                try:
                    candidate.unlink()
                except OSError as exc:
                    log_warning(f"failed to remove individual export '{candidate}': {exc}")

            combined_path = output_dir / combined_name
            written = [combined_path] if combined_path.exists() else []

        return state, make_success_response(request_id, command, {
            "format": export_format,
            "outputDir": str(output_dir),
            "includeCombined": include_combined,
            "includeIndividuals": include_individuals,
            "includeAccessories": include_accessories,
            "files": [str(path) for path in written],
            "count": len(written),
        }), False

    if command == "shutdown":
        return state, make_success_response(request_id, command, {"shutting_down": True}), True

    raise ValueError(f"Unknown command: {command}")


def main() -> None:
    global _protocol_out
    _protocol_out = sys.stdout
    sys.stdout = sys.stderr
    if len(sys.argv) < 2:
        emit_message({
            "type": "fatal_error",
            "error": "No example file path provided",
        })
        sys.exit(1)

    target_path = sys.argv[1]

    log_debug(f"[startup] runner ready: python={sys.executable} project={_project_root} file={target_path}")

    try:
        initial_slot = load_slot_state(target_path)
        state = RunnerState(slots={"main": initial_slot}, active_slot="main")
    except Exception as exc:
        emit_message({
            "type": "fatal_error",
            "error": {
                "message": str(exc),
                "type": type(exc).__name__,
                "traceback": traceback.format_exc(),
            },
        })
        sys.exit(1)

    emit_message(make_ready_event(state))

    for raw_line in sys.stdin:
        line = raw_line.strip()
        if not line:
            continue

        request_id = None
        command = "unknown"
        try:
            request = json.loads(line)
            request_id = request.get("id")
            command = request.get("command", "unknown")
            state, response, should_exit = handle_request(state, request)
            emit_message(response)
            if should_exit:
                return
        except Exception as exc:
            # A build that failed leaves the slot it failed on untouched, so
            # the kiwari it last built from still stands. Sending it back means
            # a value someone just typed wrong is still there to be dialled
            # back, rather than the panel emptying along with the frame.
            response = make_error_response(request_id, command, exc)
            failed_slot = state.slots.get(_resolve_slot_name(state, request.get("payload") or {}))
            if failed_slot is not None and failed_slot.kiwari_groups:
                response["kiwari"] = _serialize_kiwari_for_slot(failed_slot, stale=True)
            emit_message(response)


if __name__ == "__main__":
    main()
