"""Generated drawings: a frame's plan and a shop drawing per distinct piece, dimensioned by auto_dimensioning.

Deprecated: with_auto_drawings, with_drawings, plan_drawing and piece_drawing. Draw by hand instead.

The plan is solved in the world's front and top elevations from a fixed timber's reference features
and bottom end; each piece on its own four long faces, plus any extra views asked for, from its
reference features and bottom end. Matching pieces (match_timbers) share one shop drawing.

Dimension placement (`with_placed_dimensions`): each view is framed as the viewer frames it
(kigumi_drawing_view_helpers) and laid out in sheet millimetres, y down. Each dimension, shortest
first, is tried at a few lanes out on both sides, with its witness lines either where its ends are or
slid to where its two features stop. The cheapest try wins: a label or line over the drawn timbers
costs most, then landing on what is already placed, leaving the viewport, and distance from the work.
"""

from dataclasses import dataclass, replace
from typing import Callable, Dict, List, Mapping, Optional, Sequence, Tuple, Union
from ..csg.analysis import Analysis

from typing_extensions import deprecated

import numpy as np

from ..csg.assumptions import sheet_axis_assumptions, square_assumptions
from ..csg.carriers import Row
from ..csg.cutcsg import Datum, MidplaneFeature, OwnedFeatureHit, measured_by_default
from ..csg.feature_paths import FeatureHandle, hit_identity
from ..csg.required_features import planning_features, required_features
from ..csg.symmetry import SymmetricTimberGroup, SymmetryKind, match_timbers
from ..geometry import Plane
from ..identity import DrawingId, ViewportId
from ..rule import Orientation, Transform, create_v3
from ..finishing import Finishing
from ..timber import PTW_FACE_PREFIX, RPTW_FACE_PREFIX, CutTimber, Frame, PerfectTimberWithin
from ..csg.dof_solver import remaining
from .auto_dimensioning import (ANGLE, DEFAULT_POLICY, PERPENDICULAR, AutoDimensioning, Criterion, DimensionCandidate, PickContext, Policy,
                                auto_dimension, coincidence_assumptions, derived_edge_anchors, faces_to_edges, fixed,
                                is_reference, measurable_targets, sheet_candidates, without_edges_on_faces)
from .drawing import ELEVATION_IDS, Drawing, Page, View, Viewport, columns, covering_page, elevation_viewports, rows
from .measure import (Auto, Beside, DimensionSide, FromViewport, Measure, MeasurementKind, MeasurementOperation, Offset,
                      Placement, ViewAxes)
from ..user_warnings import warn_user
from .measure_solving import DrawingSolve
from .visibility import visible_by_view
from .xray import xray_sides

#: World elevations for the plan: name -> (right, up, look).
PLAN_VIEWS = {
    "top": ((1, 0, 0), (0, 1, 0), (0, 0, -1)),
    "front": ((1, 0, 0), (0, 0, 1), (0, 1, 0)),
}

#: A shop drawing's long-face views: name -> (timber axis the face looks along, its sign).
SHOP_VIEWS = {"front": ("height", 1), "right": ("width", 1), "back": ("height", -1), "left": ("width", -1)}

#: Extra views for one piece's shop drawing, by label, given its cut timber.
ExtraViews = Callable[[CutTimber], Mapping[str, ViewAxes]]

Sheet = Tuple[ViewAxes, Transform]


def _feature_key(handle: FeatureHandle) -> Tuple:
    return hit_identity(handle.feature, handle.owner)


def _sheet(axes: ViewAxes) -> Sheet:
    """Return `axes` and the sheet they draw on."""
    return axes, Transform(position=create_v3(0, 0, 0), orientation=Orientation.from_x_and_y(axes.right, axes.up))


def _plan_sheets() -> Dict[str, Sheet]:
    return {view: _sheet(ViewAxes(look=create_v3(*look), right=create_v3(*right), up=create_v3(*up)))
            for view, (right, up, look) in PLAN_VIEWS.items()}


def shop_sheets(timber: PerfectTimberWithin) -> Dict[str, Sheet]:
    """Return one sheet per long face, square on, the length across the sheet."""
    along = timber.get_length_direction_global()
    axes = {"width": timber.get_width_direction_global(), "height": timber.get_height_direction_global()}
    sheets = {}
    for view, (axis, sign) in SHOP_VIEWS.items():
        normal = axes[axis] * sign
        sheets[view] = _sheet(ViewAxes(look=-normal, right=along, up=normal.cross(along)))
    return sheets


def _end_datum(targets: Sequence[FeatureHandle], timber: PerfectTimberWithin) -> FeatureHandle:
    """Return the face nearest the bottom end that a piece's length is measured from.

    A face square to the length if there is one, else one cut across it at a slant (within 60
    degrees of square); never one marked to avoid measuring from.
    """
    along = [float(v) for v in timber.get_length_direction_global()]
    square, slanted = [], []
    for handle in targets:
        plane = handle.feature.locate_simple_unbounded(handle.owner)
        if not isinstance(plane, Plane) or handle.feature.properties.datum is Datum.AVOID:
            continue
        normal = [float(v) for v in timber.transform.local_to_global_direction(plane.normal)]
        across = abs(sum(a * b for a, b in zip(normal, along)))
        if across < 0.5:
            continue
        point = [float(v) for v in timber.transform.local_to_global(plane.point)]
        end = (sum(a * b for a, b in zip(point, along)), handle)
        (square if abs(across - 1) <= 1e-9 else slanted).append(end)
    return min(square or slanted, key=lambda end: end[0])[1]


def _rows(handles: Sequence[FeatureHandle], solve: DrawingSolve) -> List[Row]:
    return [row for handle in handles for row in solve.dof_rows(handle)]


@dataclass(frozen=True)
class _Known:
    """What a drawing says before any dimension: the known rows, and per view what can be dimensioned there."""
    rows: List[Row]
    visible: Dict[str, List[FeatureHandle]]
    measurable: List[FeatureHandle]
    directed: List[FeatureHandle]
    views: Dict[str, ViewAxes]


def _known(cut_timbers: Sequence[CutTimber], targets: Sequence[FeatureHandle], known: Sequence[FeatureHandle],
           sheets: Mapping[str, Sheet], solve: DrawingSolve, analysis: Optional[Analysis] = None) -> _Known:
    """Return the known rows of `known` and the assumptions `sheets` make (square, along the sheet's
    axes, lined up in a view), with what each view can see."""
    carriers = solve.carriers
    directed = list({_feature_key(handle): handle for handle in [*targets, *known]}.values())
    assumptions = square_assumptions(directed, carriers)
    for _, sheet in sheets.values():
        assumptions += sheet_axis_assumptions(directed, carriers, sheet)

    views = {view: axes for view, (axes, _) in sheets.items()}
    anchors = [handle for handle in directed if not isinstance(handle.feature, MidplaneFeature)]
    # Edges where faces meet (a shoulder against a face) draw as points, which a slanted face needs.
    anchors += [edge for cut in cut_timbers for edge in derived_edge_anchors(
        cut, [handle for handle in directed if handle.timber is cut.timber], views, analysis=analysis)]
    # Edges lying on a face seen edge-on are measured through that face, and moved onto after solving.
    visible = without_edges_on_faces(visible_by_view(anchors, views, cut_timbers, analysis=analysis), views)
    measurable, visible = measurable_targets(targets, visible, views, cut_timbers, directed, carriers,
                                             analysis=analysis)
    assumptions += coincidence_assumptions(visible, views, solve)

    known_rows = _rows(known, solve) + [row for assumption in assumptions for row in assumption.rows]
    return _Known(known_rows, dict(visible), list(measurable), directed, views)


def _dimension(cut_timbers: Sequence[CutTimber], targets: Sequence[FeatureHandle], known: Sequence[FeatureHandle],
               sheets: Mapping[str, Sheet], solve: DrawingSolve, policy: Policy, onto_edges: bool = True,
               analysis: Optional[Analysis] = None) -> AutoDimensioning:
    """Return dimensions in `sheets` solving `targets`, starting from `known`; with `onto_edges`, picked
    faces are moved onto their nearest edges."""
    said = _known(cut_timbers, targets, known, sheets, solve, analysis=analysis)
    known_rows, visible, measurable, directed, views = said.rows, said.visible, said.measurable, said.directed, said.views
    carriers = solve.carriers
    revealed = set()
    for view, handles in visible.items():
        tagged = [handle for handle in handles if xray_sides(handle.hit)]
        if tagged:
            ordinary = visible_by_view(tagged, {view: views[view]}, cut_timbers, allow_xray=False,
                                       analysis=analysis)[view]
            revealed.update((view, handle) for handle in set(tagged).difference(ordinary))
    if revealed:
        @fixed
        def needs_xray(candidate: DimensionCandidate, context: PickContext) -> float:
            return float(any((candidate.view, end) in revealed
                             for end in (candidate.measure.anchor_a, candidate.measure.anchor_b)))
        policy = replace(policy, prefer=(*policy.prefer, needs_xray))
    result = auto_dimension(sheet_candidates(visible, views, solve), measurable, known_rows, solve, policy)
    return faces_to_edges(result, cut_timbers, directed, views, carriers, analysis=analysis) if onto_edges else result


def solve_plan(cut_timbers: Sequence[CutTimber], fixed_path: str, dimensioned: Optional[Sequence[CutTimber]] = None,
               policy: Policy = DEFAULT_POLICY, onto_edges: bool = True,
               analysis: Optional[Analysis] = None) -> AutoDimensioning:
    """Return the plan's dimensions in the world's top and front elevations, from the timber at `fixed_path`:
    its reference faces and bottom end. `dimensioned` is which members are solved (all by default)."""
    analysis = analysis or Analysis()
    solve = DrawingSolve(cut_timbers)
    fixed = next(cut for cut in cut_timbers if cut.timber.ticket.path == fixed_path)
    body = fixed.get_extended_rough_csg_with_perfect_features_local()
    faces = [FeatureHandle(timber=fixed.timber, hit=OwnedFeatureHit(feature=feature, owner=body))
             for feature in body.get_declared_features()
             if feature.feature_type().name == "FACE" and not isinstance(feature, MidplaneFeature)
             and measured_by_default(feature.properties.purpose)]
    known = [handle for handle in faces if is_reference(handle)] + [_end_datum(faces, fixed.timber)]
    targets = [required.handle for cut in (dimensioned or cut_timbers) for required in planning_features(cut)]
    # The fixed timber's own faces are solved too.
    targets = list({_feature_key(handle): handle for handle in targets + faces}.values())
    return _dimension(cut_timbers, targets, known, _plan_sheets(), solve, policy, onto_edges, analysis=analysis)


def _plan_drawing(cut_timbers: Sequence[CutTimber], fixed_path: str, name: str,
                  dimensioned: Optional[Sequence[CutTimber]] = None, policy: Policy = DEFAULT_POLICY,
                  analysis: Optional[Analysis] = None) -> Drawing:
    """Return the whole frame in world elevations, dimensioned by solve_plan; every timber is drawn."""
    analysis = analysis or Analysis()
    result = solve_plan(cut_timbers, fixed_path, dimensioned, policy, analysis=analysis)
    measurements: Dict = {ELEVATION_IDS[view]: [] for view in PLAN_VIEWS}
    for pick in result.picks:
        measurements[ELEVATION_IDS[pick.candidate.view]].append(pick.candidate.measure)
    return Drawing(name=name, timbers=[cut.timber for cut in cut_timbers],
                   viewports=elevation_viewports(), measurements=measurements)


def in_views(views: Sequence[str]) -> Criterion:
    """Return a criterion preferring a dimension drawn in one of `views`."""
    @fixed
    def criterion(candidate: DimensionCandidate, context: PickContext) -> float:
        return 0.0 if candidate.view in views else 1.0
    return criterion


def solve_piece(cut: CutTimber, extra_views: Mapping[str, ViewAxes] = {}, policy: Policy = DEFAULT_POLICY,
                onto_edges: bool = True, analysis: Optional[Analysis] = None) -> AutoDimensioning:
    """Return one piece's dimensions on its four long faces and any `extra_views`, solving every required
    feature from its reference faces and bottom end."""
    analysis = analysis or Analysis()
    solve = DrawingSolve([cut])
    targets = list({_feature_key(required.handle): required.handle for required in required_features(cut)}.values())
    known = [handle for handle in targets if is_reference(handle)] + [_end_datum(targets, cut.timber)]
    sheets = {**shop_sheets(cut.timber), **{label: _sheet(axes) for label, axes in extra_views.items()}}
    if extra_views:
        policy = replace(policy, prefer=(in_views(list(extra_views)), *policy.prefer))
    return _dimension([cut], targets, known, sheets, solve, policy, onto_edges, analysis=analysis)


@dataclass(frozen=True)
class UnknownFeature:
    """A feature a drawing's dimensions leave unknown."""
    handle: FeatureHandle
    #: How many ways it could still move (along, tilting) without changing anything the drawing says.
    free: int
    #: Whether one of the drawing's views can see it to dimension; if not, it needs another view.
    seen: bool


def _measured_rows(solve: DrawingSolve, measure: Measure, axes: ViewAxes) -> List[Row]:
    """Return what `measure` pins down, read in a view along `axes`: as it says, else as the viewer
    draws it there (a distance square to the lines, or failing that the angle between them)."""
    kinds = [measure.kind] if measure.kind else [PERPENDICULAR, ANGLE]
    for kind in kinds:
        try:
            return [solve.row(replace(measure, kind=kind), axes)]
        except ValueError:
            continue
    return []


_STOCK_NAMES = frozenset(prefix + name for prefix in (PTW_FACE_PREFIX, RPTW_FACE_PREFIX)
                         for name in ("right", "left", "front", "back",
                                      "centerplane_left_right", "centerplane_front_back"))


def _stock_face(handle: FeatureHandle) -> bool:
    """Return whether the feature is one of its timber's long faces or centerplanes, as it comes to size."""
    return not handle.feature.is_derived() and handle.feature.name in _STOCK_NAMES


def _sized_by_its_peg(handle: FeatureHandle) -> bool:
    """Return whether the feature is a peg hole's own wall or end: the hole is bored to the peg's size,
    so only where it is (its axis, or a square one's centreplanes) is dimensioned."""
    label = getattr(handle.owner, "label", None)
    return (label is not None and label.name.startswith("peg_hole")
            and not isinstance(handle.feature, MidplaneFeature) and handle.feature.name != "peg_hole_axis")


def unknown_features(frame: Frame, drawing: Drawing, analysis: Optional[Analysis] = None) -> List[UnknownFeature]:
    """Return the features of a one-piece drawing that its dimensions leave unknown.

    Solved as a generated shop drawing is, from the piece's bottom end and its stock (long faces and
    centerplanes, which come to size from the cut list), with what is square staying square and
    what a view shows lined up known, plus every dimension in each view. A feature is unknown when it could still move without changing any of that. Raises
    ValueError for a drawing of more or less than one timber.
    """
    analysis = analysis or Analysis()
    if len(drawing.timbers) != 1:
        raise ValueError(f"{drawing.name!r} draws {len(drawing.timbers)} timbers; unknown_features checks one piece")
    cut = frame.cut_timber_of(drawing.timbers[0], analysis=analysis)
    if cut is None:
        raise ValueError(f"{drawing.name!r} draws a timber that is not in the frame")
    solve = DrawingSolve([cut])
    targets = list({_feature_key(required.handle): required.handle for required in required_features(cut)}.values())
    # The stock comes to size from the cut list: its long faces and centerplanes need no dimension.
    known = [handle for handle in targets if is_reference(handle) or _stock_face(handle)]
    known += [_end_datum(targets, cut.timber)]
    axes = {drawing.viewport_name(viewport_id): (viewport.camera.axes if isinstance(viewport.camera, View)
                                                 else viewport.camera)
            for viewport_id, viewport in drawing.leaves() if viewport.camera is not None}
    said = _known([cut], targets, known, {name: _sheet(view) for name, view in axes.items()}, solve, analysis=analysis)
    rows = list(said.rows)
    for name, measures in drawing.measurements_by_viewport().items():
        if name in axes:
            rows += [row for measure in measures for row in _measured_rows(solve, measure, axes[name])]
    # A midplane is never hidden, but no view lists it as something to dimension to.
    seen = {_feature_key(handle) for handle in said.measurable}
    unknown = []
    for handle in targets:
        if _sized_by_its_peg(handle):
            continue
        free = remaining(rows, solve.dof_rows(handle)).count
        if free:
            unknown.append(UnknownFeature(handle, free, _feature_key(handle) in seen
                                          or isinstance(handle.feature, MidplaneFeature)))
    return unknown


def _piece_drawing(group: SymmetricTimberGroup, extra_views: Mapping[str, ViewAxes] = {},
                   policy: Policy = DEFAULT_POLICY, analysis: Optional[Analysis] = None) -> Drawing:
    """Return one shop drawing for a group of matching pieces, dimensioned on its representative.

    `extra_views` are more views, by label, in world space; they sit under the preview, and what can
    be dimensioned in them is. The drawing is named with how many to make; its id stays the
    representative's path.
    """
    analysis = analysis or Analysis()
    cut = group.representative
    result = solve_piece(cut, extra_views, policy, analysis=analysis)
    labels = {view: view.capitalize() for view in SHOP_VIEWS}
    labels.update({label: label for label in extra_views})

    viewports = (covering_page(columns(
        rows(*(Viewport(label=labels[view]) for view in SHOP_VIEWS)),
        rows(Viewport(label="Preview"), *(Viewport(label=label, camera=axes) for label, axes in extra_views.items())),
    )),)
    ids = _ids_by_label(viewports)
    measurements: Dict[Union[ViewportId, str], List] = {ids[labels[view]]: [] for view in labels}
    for pick in result.picks:
        measurements[ids[labels[pick.candidate.view]]].append(pick.candidate.measure)
    path = cut.timber.ticket.path
    return Drawing(name=f"{path}{_count(group)} (generated)", drawing_id=DrawingId(f"{path} (generated)"),
                   timbers=[cut.timber], viewports=viewports, measurements=measurements)


@deprecated("generated drawings are deprecated: draw by hand (Drawing, Measure); see \"Drawing by hand\" in agent_usage_instructions.md")
def plan_drawing(cut_timbers: Sequence[CutTimber], fixed_path: str, name: str,
                 dimensioned: Optional[Sequence[CutTimber]] = None, policy: Policy = DEFAULT_POLICY,
                 analysis: Optional[Analysis] = None) -> Drawing:
    """Return the whole frame in world elevations, dimensioned by solve_plan; every timber is drawn."""
    return _plan_drawing(cut_timbers, fixed_path, name, dimensioned, policy, analysis=analysis)


@deprecated("generated drawings are deprecated: draw by hand (Drawing, Measure); see \"Drawing by hand\" in agent_usage_instructions.md")
def piece_drawing(group: SymmetricTimberGroup, extra_views: Mapping[str, ViewAxes] = {},
                  policy: Policy = DEFAULT_POLICY, analysis: Optional[Analysis] = None) -> Drawing:
    """Return one shop drawing for a group of matching pieces, dimensioned on its representative."""
    return _piece_drawing(group, extra_views, policy, analysis=analysis)


def _ids_by_label(viewports: Sequence[Viewport]) -> Dict[str, ViewportId]:
    """Return each labelled leaf's id in `viewports`."""
    return {viewport.label: viewport_id for viewport_id, viewport in Drawing(name="", viewports=viewports).walk()
            if viewport.is_leaf and viewport.label}


def _count(group: SymmetricTimberGroup) -> str:
    """Return " ×N" for a group of N > 1, with ", M mirrored" when M of them are reflections."""
    if not group.matches:
        return ""
    mirrored = sum(1 for match in group.matches if match.kind is SymmetryKind.REFLECTION)
    return f" ×{1 + len(group.matches)}" + (f", {mirrored} mirrored" if mirrored else "")


@deprecated("generated drawings are deprecated: draw by hand (Drawing, Measure); see \"Drawing by hand\" in agent_usage_instructions.md")
def with_auto_drawings(frame: Frame, fixed_path: str, extra_views: Optional[ExtraViews] = None,
                       dimensioned: Optional[Callable[[CutTimber], bool]] = None) -> Frame:
    """Return `frame` with a finishing routine adding a generated plan and a shop drawing per distinct piece,
    their dimensions placed clear of the work (with_placed_dimensions).

    `fixed_path` names the timber the plan is measured from. `extra_views` adds views to a piece's
    shop drawing; `dimensioned` picks which members the plan dimensions (all by default).
    """
    cut_timbers = list(frame.cut_timbers)
    members = [cut for cut in cut_timbers if dimensioned(cut)] if dimensioned else None

    def generate(finishing: Finishing) -> None:
        groups = match_timbers(cut_timbers)
        finishing.progress(0, 1 + len(groups), "plan")
        plan = _plan_drawing(cut_timbers, fixed_path, f"{frame.name} plan (generated)", members,
                             analysis=finishing.analysis)
        finishing.add_drawing(with_placed_dimensions(plan, frame, analysis=finishing.analysis))
        for done, group in enumerate(groups, start=1):
            finishing.progress(done, 1 + len(groups), group.representative.timber.ticket.path)
            piece = _piece_drawing(group, extra_views(group.representative) if extra_views else {},
                                   analysis=finishing.analysis)
            finishing.add_drawing(with_placed_dimensions(piece, frame, analysis=finishing.analysis))

    return frame.with_finishing(generate)


class ViewEdit:
    """One view of a drawing being edited in `with_drawings`: add or remove its dimensions."""

    def __init__(self, measures: List[Measure], frame: Frame):
        self._measures = measures
        self._frame = frame

    def measure(self, a: FeatureHandle, b: FeatureHandle, *, kind: Optional[MeasurementKind] = None,
                placement: Optional[Placement] = None, label: Optional[str] = None, flip: bool = False) -> Measure:
        """Add a dimension between `a` and `b` and return it. Placed automatically unless `placement` says."""
        measure = Measure(a, b, kind=kind, placement=placement or Auto(), label=label, flip=flip)
        self._measures.append(measure)
        return measure

    def remove(self, a: FeatureHandle, b: FeatureHandle) -> int:
        """Remove every dimension between `a` and `b`, either way round; return how many there were."""
        wanted = Measure(a, b).pair_identity(self._frame)
        kept = [measure for measure in self._measures if measure.pair_identity(self._frame) != wanted]
        removed = len(self._measures) - len(kept)
        self._measures[:] = kept
        return removed


class DrawingEdit:
    """A drawing being edited in `with_drawings`: its views by name, and the timbers it draws."""

    def __init__(self, drawing: Drawing, frame: Frame):
        self.drawing = drawing
        self._frame = frame
        self._measures: Dict[str, List[Measure]] = {name: list(measures)
                                                    for name, measures in drawing.measurements_by_viewport().items()}

    @property
    def cut_timbers(self) -> List[CutTimber]:
        """Return the cut timbers it draws, the frame's own."""
        return [cut for cut in (self._frame.cut_timber_of(timber) for timber in self.drawing.timbers) if cut is not None]

    def view(self, name: str) -> ViewEdit:
        """Return the view `name` ("Front", or a viewport's id); raises KeyError, naming them, if there is none."""
        found = self.drawing.viewport_at(name)
        if found is None or not found.is_leaf:
            names = [str(placed) for placed, viewport in self.drawing.leaves()]
            raise KeyError(f"Drawing {self.drawing.name!r} has no view {name!r}; it has "
                           + ", ".join(self.drawing.viewport_name(one) for one in names))
        return ViewEdit(self._measures.setdefault(self.drawing.viewport_name(name), []), self._frame)

    def built(self) -> Drawing:
        """Return the drawing with the edits made."""
        return replace(self.drawing, viewports=[_without_measurements(root) for root in self.drawing.roots],
                       measurements={ViewportId(name): measures for name, measures in self._measures.items()})


class DrawingEdits:
    """What a `with_drawings` routine is handed: the generated drawings to change, and a way to add more."""

    def __init__(self, plan: DrawingEdit, pieces: List[Tuple[SymmetricTimberGroup, DrawingEdit]], frame: Frame):
        #: The plan: every timber in world elevations.
        self.plan = plan
        self._pieces = pieces
        self._frame = frame
        self._added: List[Drawing] = []

    def piece(self, path: str) -> DrawingEdit:
        """Return the shop drawing of the piece the timber at `path` is (or matches); raises KeyError if none is."""
        for group, edit in self._pieces:
            if path in [cut.timber.ticket.path for cut in (group.representative, *(m.cut for m in group.matches))]:
                return edit
        raise KeyError(f"No piece drawing has a timber at {path!r}; the pieces are "
                       + ", ".join(group.representative.timber.ticket.path for group, _ in self._pieces))

    def add(self, drawing: Drawing) -> None:
        """Add a drawing of your own."""
        self._added.append(drawing)

    def all(self) -> List[Drawing]:
        """Return every drawing, edited, then those added."""
        return [self.plan.built(), *(edit.built() for _, edit in self._pieces), *self._added]


@deprecated("generated drawings are deprecated: draw by hand (Drawing, Measure); see \"Drawing by hand\" in agent_usage_instructions.md")
def with_drawings(frame: Frame, edit: Callable[[DrawingEdits], None], fixed_path: str,
                  extra_views: Optional[ExtraViews] = None,
                  dimensioned: Optional[Callable[[CutTimber], bool]] = None) -> Frame:
    """Return `frame` with the generated plan and piece drawings (as with_auto_drawings), changed by `edit`.

    `edit(drawings)` runs once they are generated, in the frame's finishing work: it can add and remove
    dimensions in any view (`drawings.piece("post").view("Front").measure(a, b)`) and add drawings of its
    own. Every dimension not given a placement is then placed clear of the work.
    """
    cut_timbers = list(frame.cut_timbers)
    members = [cut for cut in cut_timbers if dimensioned(cut)] if dimensioned else None

    def generate(finishing: Finishing) -> None:
        groups = match_timbers(cut_timbers)
        finishing.progress(0, 2 + len(groups), "plan")
        plan = DrawingEdit(_plan_drawing(cut_timbers, fixed_path, f"{frame.name} plan (generated)", members,
                             analysis=finishing.analysis), frame)
        pieces = []
        for done, group in enumerate(groups, start=1):
            finishing.progress(done, 2 + len(groups), group.representative.timber.ticket.path)
            drawing = _piece_drawing(group, extra_views(group.representative) if extra_views else {},
                                   analysis=finishing.analysis)
            pieces.append((group, DrawingEdit(drawing, frame)))
        finishing.progress(1 + len(groups), 2 + len(groups), "edits")
        edits = DrawingEdits(plan, pieces, frame)
        edit(edits)
        for drawing in edits.all():
            finishing.add_drawing(with_placed_dimensions(drawing, frame, analysis=finishing.analysis))

    return frame.with_finishing(generate)


#: The sheet the viewer draws code drawings on (A3 landscape), in metres.
SHEET = Page(0.420, 0.297)

#: A label on the sheet: cap height, and width per character, in millimetres.
TEXT_MM = 4.8
CHAR_MM = 2.8
#: The first lane's distance from the features, and lane to lane, in sheet millimetres.
BASE_MM = 9.0
PITCH_MM = 8.0
LANES = 8
#: The material grid's cell, in sheet millimetres.
CELL_MM = 0.5

#: A mesh: world vertices (n, 3) and triangle indices (m, 3).
Mesh = Tuple[np.ndarray, np.ndarray]


@dataclass
class SheetView:
    """A viewport's orthographic camera on the page: world metres to sheet millimetres, y down."""

    right: np.ndarray
    up: np.ndarray
    target: np.ndarray
    extent: float
    rect: Tuple[float, float, float, float]
    page_mm: Tuple[float, float]

    @property
    def axes(self) -> ViewAxes:
        return ViewAxes(right=self.right.tolist(), up=self.up.tolist(), look=np.cross(self.up, self.right).tolist())

    @property
    def mm_per_world(self) -> float:
        return self.rect[3] * self.page_mm[1] / (2 * self.extent)

    def to_sheet(self, points) -> np.ndarray:
        """Return world points as sheet points, (n, 2)."""
        p = np.atleast_2d(np.asarray(points, float)) - self.target
        scale = self.mm_per_world
        cx = (self.rect[0] + self.rect[2] / 2) * self.page_mm[0]
        cy = (self.rect[1] + self.rect[3] / 2) * self.page_mm[1]
        return np.stack([cx + (p @ self.right) * scale, cy - (p @ self.up) * scale], axis=1)

    def direction_to_sheet(self, vector) -> np.ndarray:
        """Return a world direction on the sheet, unscaled."""
        v = np.asarray(vector, float)
        return np.array([v @ self.right, -(v @ self.up)])

    def rect_mm(self) -> Tuple[float, float, float, float]:
        """Return the viewport's left, top, right and bottom on the sheet."""
        x, y, w, h = self.rect
        return x * self.page_mm[0], y * self.page_mm[1], (x + w) * self.page_mm[0], (y + h) * self.page_mm[1]


class MaterialGrid:
    """Which sheet cells around a viewport have a drawn member on them.

    `closed` says every mesh is closed, which lets half their triangles stand for all of them.
    """

    def __init__(self, view: SheetView, meshes: Sequence[Mesh], closed: bool = False):
        x0, y0, x1, y1 = view.rect_mm()
        margin = 60.0
        self.origin = np.array([x0 - margin, y0 - margin])
        self.shape = (int((y1 - y0 + 2 * margin) / CELL_MM) + 1, int((x1 - x0 + 2 * margin) / CELL_MM) + 1)
        self.cells = np.zeros(self.shape, dtype=bool)
        for vertices, faces in meshes:
            if len(faces):
                sheet = (view.to_sheet(vertices) - self.origin) / CELL_MM
                triangles = sheet[np.asarray(faces)]
                if closed:
                    # The triangles wound one way on the sheet cover all a closed mesh does.
                    first, second = triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0]
                    triangles = triangles[first[:, 0] * second[:, 1] > first[:, 1] * second[:, 0]]
                self._fill(triangles)

    def _fill(self, triangles: np.ndarray) -> None:
        """Mark the cells whose centres any of `triangles` (n, 3, 2, in cells) covers.

        Triangles are tested together, grouped by the size of the cell window around them, rounded up
        to powers of two so there are few groups.
        """
        lo = np.maximum(np.floor(triangles.min(axis=1)).astype(int), 0)
        hi = np.minimum(np.ceil(triangles.max(axis=1)).astype(int), [self.shape[1] - 1, self.shape[0] - 1])
        (ax, ay), (bx, by), (cx, cy) = (triangles[:, corner].T for corner in range(3))
        det = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
        keep = (hi >= lo).all(axis=1) & (np.abs(det) >= 1e-9)
        window = 1 << np.ceil(np.log2(np.maximum(hi - lo + 1, 1))).astype(int)
        for width, height in np.unique(window[keep], axis=0):
            group = np.nonzero(keep & (window[:, 0] == width) & (window[:, 1] == height))[0]
            dx, dy = (offsets.ravel() for offsets in np.meshgrid(np.arange(width), np.arange(height)))
            # Bounded batches keep a big group's arrays small.
            for batch in np.array_split(group, max(1, len(group) * width * height // 2_000_000)):
                x, y = lo[batch, 0, None] + dx, lo[batch, 1, None] + dy
                xs, ys = x + 0.5, y + 0.5
                a_x, a_y, b_x, b_y, c_x, c_y, d = (v[batch, None] for v in (ax, ay, bx, by, cx, cy, det))
                l1 = ((b_y - c_y) * (xs - c_x) + (c_x - b_x) * (ys - c_y)) / d
                l2 = ((c_y - a_y) * (xs - c_x) + (a_x - c_x) * (ys - c_y)) / d
                inside = ((l1 >= -1e-6) & (l2 >= -1e-6) & (1 - l1 - l2 >= -1e-6)
                          & (x <= hi[batch, 0, None]) & (y <= hi[batch, 1, None]))
                self.cells[y[inside], x[inside]] = True

    def material(self) -> np.ndarray:
        """Return the centres of the cells with material on them, in sheet mm, (n, 2)."""
        if not hasattr(self, "_material"):
            rows, cols = np.nonzero(self.cells)
            self._material = self.origin + (np.stack([cols, rows], axis=1) + 0.5) * CELL_MM
        return self._material

    def beyond(self, a: np.ndarray, b: np.ndarray, toward: np.ndarray, gap: float) -> float:
        """Return how far to move the line from `a` to `b` along unit `toward` (sheet) so it lies `gap` mm
        past the work's outline in that direction, over the stretch between the two ends."""
        run = b - a
        run = run / max(float(np.linalg.norm(run)), 1e-9)
        low, high = sorted((float(a @ run), float(b @ run)))
        points = self.material()
        along = points @ run
        near = points[(along >= low - CELL_MM) & (along <= high + CELL_MM)]
        edge = max([float(a @ toward), float(b @ toward)] + ([float((near @ toward).max())] if len(near) else []))
        return max(edge + gap - float(a @ toward), edge + gap - float(b @ toward))

    def fraction(self, points: np.ndarray) -> float:
        """Return the fraction of sheet `points` that sit on material."""
        cells = np.floor((np.atleast_2d(points) - self.origin) / CELL_MM).astype(int)
        ok = (cells[:, 0] >= 0) & (cells[:, 1] >= 0) & (cells[:, 0] < self.shape[1]) & (cells[:, 1] < self.shape[0])
        hits = np.zeros(len(cells), dtype=bool)
        hits[ok] = self.cells[cells[ok, 1], cells[ok, 0]]
        return float(hits.mean()) if len(hits) else 0.0


@dataclass
class Box:
    """A label's box on the sheet: `along` is its unit reading direction, `half` its half length and height."""

    center: np.ndarray
    along: np.ndarray
    half: Tuple[float, float]

    @property
    def across(self) -> np.ndarray:
        return np.array([-self.along[1], self.along[0]])

    def corners(self) -> np.ndarray:
        a, b = self.half
        return np.array([self.center + self.along * sa * a + self.across * sb * b
                         for sa, sb in ((-1, -1), (1, -1), (1, 1), (-1, 1))])

    def samples(self) -> np.ndarray:
        a, b = self.half
        return np.array([self.center + self.along * u * a + self.across * v * b
                         for u in np.linspace(-1, 1, 7) for v in np.linspace(-1, 1, 3)])

    def overlaps(self, other: 'Box') -> bool:
        mine, theirs = self.corners(), other.corners()
        for axis in (self.along, self.across, other.along, other.across):
            p, q = mine @ axis, theirs @ axis
            if p.max() <= q.min() or q.max() <= p.min():
                return False
        return True

    def hits_segment(self, start: np.ndarray, end: np.ndarray) -> bool:
        d = start + np.outer(_SEGMENT_T, end - start) - self.center
        return bool(((np.abs(d @ self.along) <= self.half[0]) & (np.abs(d @ self.across) <= self.half[1])).any())


_SEGMENT_T = np.linspace(0, 1, 24)


def text_up(run: np.ndarray) -> np.ndarray:
    """Return which way a label stands on the sheet: the viewer reads it along `run`, within 90
    degrees of upright, set on the line's upper side."""
    angle = np.degrees(np.arctan2(run[1], run[0]))
    # As the viewer turns it (measurements.js dimensionLayout): a vertical one reads bottom to top.
    while angle > 90 - 1e-6:
        angle -= 180
    while angle < -90:
        angle += 180
    a = np.radians(angle)
    return np.array([np.sin(a), -np.cos(a)])


def _segments_cross(p1, p2, q1, q2) -> bool:
    def orient(a, b, c):
        return np.sign((b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]))
    return (orient(p1, p2, q1) * orient(p1, p2, q2) < 0) and (orient(q1, q2, p1) * orient(q1, q2, p2) < 0)


@dataclass
class Dim:
    """A dimension to place. `a` and `b` are its ends on the sheet; `stretch` is where along `slide`
    (world) its two features overlap, and `t0` where its ends are now along it."""

    index: int
    a: np.ndarray
    b: np.ndarray
    text: str
    slide: Optional[np.ndarray]
    stretch: Optional[Tuple[float, float]]
    t0: float = 0.0

    @property
    def span(self) -> float:
        return float(np.linalg.norm(self.b - self.a))

    @property
    def run(self) -> np.ndarray:
        return (self.b - self.a) / max(self.span, 1e-9)

    @property
    def away(self) -> np.ndarray:
        """The sheet direction a positive offset moves the line, as the viewer draws it."""
        r = self.run
        return np.array([-r[1], r[0]])


@dataclass
class Placed:
    """A tried placement: `along` in world metres (None leaves the ends), `offset` in sheet mm."""

    dim: Dim
    along: Optional[float]
    offset: float
    a: np.ndarray
    b: np.ndarray
    line: Tuple[np.ndarray, np.ndarray]
    label: Box
    cost: float


def _lane_gap(lane: int) -> float:
    """Return how far lane `lane` (from 1) sits past the work's outline, in sheet mm."""
    return BASE_MM + (lane - 1) * PITCH_MM


def _candidates(dim: Dim, view: SheetView, grid: MaterialGrid) -> List[Tuple[Optional[float], float, np.ndarray, np.ndarray]]:
    """Return the (along, offset, a, b) to try: each lane past the work's outline, on either side."""
    out = []
    ends = [(None, dim.a, dim.b)]
    if dim.slide is not None and dim.stretch is not None:
        slide_sheet = view.direction_to_sheet(dim.slide)
        facing = float(slide_sheet @ dim.away)
        for side in (1.0, -1.0):
            # The ends slid to the end of the stretch on this side.
            along = (dim.stretch[1] if facing * side > 0 else dim.stretch[0]) - dim.t0
            shift = slide_sheet * along * view.mm_per_world
            ends.append((along, dim.a + shift, dim.b + shift))
    for along, a, b in ends:
        for side in (1.0, -1.0):
            out += [(along, side * grid.beyond(a, b, side * dim.away, _lane_gap(lane)), a, b)
                    for lane in range(1, LANES + 1)]
    return out


#: Each side as a sheet direction (y down).
_SIDE_DIRECTIONS = {DimensionSide.LEFT: (-1.0, 0.0), DimensionSide.RIGHT: (1.0, 0.0),
                    DimensionSide.ABOVE: (0.0, -1.0), DimensionSide.BELOW: (0.0, 1.0)}


def _beside(dim: Dim, beside: Beside, grid: MaterialGrid) -> Optional[float]:
    """Return the offset (sheet mm, along `dim.away`) putting `dim` in `beside`'s lane, or None if its line
    can't lie on that side (the dimension runs across it)."""
    toward = np.array(_SIDE_DIRECTIONS[beside.side])
    facing = float(dim.away @ toward)
    if abs(facing) < 0.5:
        return None
    return float(np.sign(facing)) * grid.beyond(dim.a, dim.b, toward, _lane_gap(beside.lane)) / abs(facing)


def _try(dim: Dim, along, offset, a, b, grid: MaterialGrid, placed: List[Placed], rect) -> Placed:
    """Return the placement and its cost."""
    away = dim.away
    la, lb = a + away * offset, b + away * offset
    text_len = len(dim.text) * CHAR_MM + 1.5
    label = Box((la + lb) / 2 + text_up(dim.run) * (TEXT_MM / 2 + 0.3), dim.run,
                (text_len / 2 + 1.0, TEXT_MM / 2 + 0.6))
    line_pts = np.array([la + (lb - la) * t for t in np.linspace(0.05, 0.95, 16)])
    witness = np.array([p + away * offset * t for p in (a, b) for t in np.linspace(0.15, 1.0, 8)])
    cost = (120 * grid.fraction(label.samples())
            + 30 * grid.fraction(line_pts)
            + 8 * grid.fraction(witness)
            + 1000 * sum(label.overlaps(other.label) for other in placed)
            + 60 * sum(label.hits_segment(*other.line) for other in placed)
            + 60 * sum(other.label.hits_segment(la, lb) for other in placed)
            + 6 * sum(_segments_cross(la, lb, p, q) for other in placed
                      for p, q in (other.line, (other.a, other.line[0]), (other.b, other.line[1])))
            + 0.4 * abs(offset))
    x0, y0, x1, y1 = rect
    corners = label.corners()
    outside = (np.clip(x0 - corners[:, 0], 0, None).sum() + np.clip(corners[:, 0] - x1, 0, None).sum()
               + np.clip(y0 - corners[:, 1], 0, None).sum() + np.clip(corners[:, 1] - y1, 0, None).sum())
    if outside > 0:
        cost += 400 + 40 * float(outside)
    return Placed(dim, along, offset, a, b, (la, lb), label, cost)


def place(dims: Sequence[Dim], view: SheetView, meshes: Sequence[Mesh], beside: Mapping[int, Beside] = {},
          grid: Optional[MaterialGrid] = None, closed: bool = False) -> Dict[int, Offset]:
    """Return a placement for each of `dims`, by its index, with the offset as the viewer reads it
    for the ends in the order given (positive along `Dim.away`).

    A dim whose index is in `beside` goes in that lane, if it can lie on that side; the rest are placed
    clear of the work and of each other. `closed` says every mesh is closed (see MaterialGrid).
    """
    if not dims:
        return {}
    grid = grid or MaterialGrid(view, meshes, closed)
    rect = view.rect_mm()
    placed: List[Placed] = []
    free = []
    for dim in dims:
        wanted = beside.get(dim.index)
        offset = _beside(dim, wanted, grid) if wanted is not None else None
        if wanted is not None and offset is None:
            warn_user(f"A dimension ({dim.text}) can't go {wanted.side.value} of the work: it runs across "
                      "that side, so it is placed automatically.")
        if offset is None:
            free.append(dim)
        else:
            placed.append(_try(dim, None, offset, dim.a, dim.b, grid, placed, rect))
    for dim in sorted(free, key=lambda d: d.span):
        placed.append(min((_try(dim, along, offset, a, b, grid, placed, rect)
                           for along, offset, a, b in _candidates(dim, view, grid)), key=lambda p: p.cost))
    return {one.dim.index: Offset(offset=one.offset / view.mm_per_world, along=one.along)
            for one in placed}


# --- from a drawing ---------------------------------------------------------------------------

#: A shop drawing's long faces: label -> (timber axis the face looks along, its sign), as the viewer has them.
_LONG_FACES = {"front": ("height", 1), "right": ("width", 1), "back": ("height", -1), "left": ("width", -1)}
#: World elevations: label -> (right, up), as the viewer has them.
_ELEVATIONS = {"front": ((1, 0, 0), (0, 0, 1)), "top": ((1, 0, 0), (0, 1, 0)), "right": ((0, 1, 0), (0, 0, 1))}


def sheet_views(drawing: Drawing, cuts: Sequence['CutTimber'], page: Page = SHEET,
                analysis: Optional[Analysis] = None) -> Dict[str, SheetView]:
    """Return each orthographic leaf's view, by viewport id, framed as the viewer frames a code drawing
    of `cuts`: one timber's long faces, several timbers' world elevations, or a leaf's own camera."""
    analysis = analysis or Analysis()
    from .kigumi_drawing_view_helpers import camera_looking_at_face, view_extent, world_bounds
    from .layout import resolve_viewports

    def floats(vector) -> List[float]:
        return [float(v) for v in vector]

    centre, half = world_bounds(cuts, analysis=analysis)
    page_mm = (float(page.width) * 1000, float(page.height) * 1000)
    views = {}
    for placed in resolve_viewports(drawing.roots, page):
        x, y, w, h = (float(v) for v in placed.rect)
        rect = (x, y, w, h)
        label = (placed.label or "").lower()
        camera = placed.viewport.camera
        target, extent = centre, None
        if isinstance(camera, View):
            if camera.centre is not None:
                target = floats(camera.centre)
            if camera.scale is not None:
                extent = rect[3] * float(page.height) / (2 * float(camera.scale))
            camera = camera.axes
        if camera is not None:
            right = floats(camera.right)
            up = floats(camera.up)
            right, up = (list(np.array(v) / np.linalg.norm(v)) for v in (right, up))
        elif len(cuts) == 1 and label in _LONG_FACES:
            timber = cuts[0].timber
            axis, sign = _LONG_FACES[label]
            normal = floats(timber.get_height_direction_global() if axis == "height"
                            else timber.get_width_direction_global())
            frame = camera_looking_at_face([v * sign for v in normal], floats(timber.get_length_direction_global()))
            right, up = frame.right, frame.up
        elif len(cuts) != 1 and label in _ELEVATIONS:
            right, up = (list(map(float, v)) for v in _ELEVATIONS[label])
        else:
            continue
        aspect = rect[2] * page_mm[0] / (rect[3] * page_mm[1])
        views[str(placed.id)] = SheetView(np.array(right, float), np.array(up, float), np.array(target, float),
                                          extent if extent is not None else view_extent(half, right, up, aspect),
                                          rect, page_mm)
    return views


def _world_mesh(cut: 'CutTimber', analysis: Optional[Analysis] = None) -> Optional[Mesh]:
    """Return a cut timber's world mesh as (vertices, faces), or None if it has none."""
    mesh = cut.get_triangle_mesh_global(analysis)
    return (np.asarray(mesh.vertices, float), np.asarray(mesh.faces, int)) if len(mesh.faces) else None


def _dim(index: int, measure: Measure, view: SheetView, frame: 'Frame',
         analysis: Optional[Analysis] = None) -> Optional[Tuple[Dim, bool]]:
    """Return a length in a view as a Dim, its ends in the order the viewer has them, and whether
    that order is the measure's own reversed; None for anything else."""
    from .feature_span import feature_span
    from .kigumi_measuring_helpers import place_pair, world_geometry

    if not isinstance(measure.plane, FromViewport):
        return None
    from ..csg.feature_paths import to_feature_path

    path_a, path_b = to_feature_path(measure.anchor_a, frame,
                                     analysis=analysis), to_feature_path(measure.anchor_b, frame,
                                                                                                  analysis=analysis)
    if path_a is None or path_b is None:
        return None
    # The viewer runs a length from the anchor whose path sorts first (Measure.wire_anchors).
    swapped = not path_a.sort_key <= path_b.sort_key
    first, second = (measure.anchor_b, measure.anchor_a) if swapped else (measure.anchor_a, measure.anchor_b)
    axes = view.axes
    spans = []
    for handle in (first, second):
        cut = frame.cut_timber_of(handle.timber, analysis=analysis)
        if cut is None:
            return None
        spans.append(feature_span(handle, cut.render_timber_with_cuts_csg_local(), axes.look, analysis=analysis))
    if spans[0] is None or spans[1] is None:
        return None
    placement = place_pair(world_geometry(first), world_geometry(second), spans[0], spans[1], measure.kind,
                           axes.look, axes, False)
    settled = placement.settled
    if (placement.kind is None or placement.kind.operation is not MeasurementOperation.DISTANCE
            or placement.anchors is None or settled.unit != "length" or settled.value is None):
        return None
    a, b = (np.array([float(v) for v in end], float) for end in placement.anchors)
    stretch, t0, slide = None, 0.0, None
    ends = placement.extents
    if placement.slide is not None and ends[0] is not None and ends[1] is not None:
        slide = np.array([float(v) for v in placement.slide], float)
        ta = [float(np.dot([float(v) for v in p], slide)) for p in ends[0]]
        tb = [float(np.dot([float(v) for v in p], slide)) for p in ends[1]]
        low, high = max(min(ta), min(tb)), min(max(ta), max(tb))
        if high > low:
            stretch, t0 = (low, high), float(a @ slide)
    sa, sb = view.to_sheet([a, b])
    dim = Dim(index, sa, sb, f"{float(settled.value) * 1000:.0f}mm", slide, stretch, t0)
    return (dim, swapped) if dim.span > 0.3 else None


def _without_measurements(viewport: Viewport) -> Viewport:
    """Return `viewport` and everything inside it with no measurements of their own."""
    subdivision = viewport.subdivision
    if subdivision is not None:
        subdivision = replace(subdivision, portions=[replace(portion, viewport=_without_measurements(portion.viewport))
                                                     for portion in subdivision.portions])
    return replace(viewport, measurements=(), subdivision=subdivision)


def needs_placing(drawing: Drawing) -> bool:
    """Return whether any of `drawing`'s measurements has a placement still to be worked out."""
    return any(not isinstance(measure.placement, Offset)
               for measures in drawing.measurements_by_viewport().values() for measure in measures)


def with_placed_dimensions(drawing: Drawing, frame: 'Frame', page: Page = SHEET,
                           analysis: Optional[Analysis] = None) -> Drawing:
    """Return `drawing` with each length's `Auto` or `Beside` placement worked out as an `Offset`, in the
    orthographic views the viewer frames on `page`. Its measurements all end up in `Drawing.measurements`.

    A placement that can't be worked out (an angle, a 3D measurement, a view with no camera) stays as it is.
    """
    analysis = analysis or Analysis()
    by_viewport = drawing.measurements_by_viewport()
    if not needs_placing(drawing):
        return drawing
    cuts = [cut for cut in (frame.cut_timber_of(timber,
                                                analysis=analysis) for timber in drawing.timbers) if cut is not None]
    views = sheet_views(drawing, cuts, page, analysis=analysis)
    meshes = [mesh for mesh in (_world_mesh(cut, analysis=analysis) for cut in cuts) if mesh is not None]
    closed = all(cut.get_triangle_mesh_global(analysis).is_watertight for cut in cuts)
    measurements = {}
    for viewport_id, measures in by_viewport.items():
        measures = list(measures)
        view = views.get(str(viewport_id))
        if view is None:
            measurements[ViewportId(viewport_id)] = measures
            continue
        found = {}
        for index, measure in enumerate(measures):
            one = None if isinstance(measure.placement, Offset) else _dim(index, measure, view, frame,
                                                                          analysis=analysis)
            if one is not None:
                found[index] = one
        beside = {index: measures[index].placement for index in found
                  if isinstance(measures[index].placement, Beside)}
        for index, placement in place([dim for dim, _ in found.values()], view, meshes, beside,
                                      closed=closed).items():
            if found[index][1] and placement.offset is not None:
                # The measure's own order runs the other way: wire_anchors negates it back.
                placement = replace(placement, offset=-placement.offset)
            measures[index] = replace(measures[index], placement=placement)
        measurements[ViewportId(viewport_id)] = measures
    # Notes take no placing: they go back as they were.
    for viewport_id, notes in drawing.notes_by_viewport().items():
        key = ViewportId(viewport_id)
        measurements[key] = [*measurements.get(key, ()), *notes]
    return replace(drawing, viewports=[_without_measurements(root) for root in drawing.roots],
                   measurements=measurements)
