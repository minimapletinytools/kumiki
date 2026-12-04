"""Print clearance: faces moved back for a 3D-printed part to fit its mate.

Mark every face of a CSG subtree (`with_print_clearance(csg)`), some of a primitive's faces by name
(`with_print_clearance(prism, "side.0")`), or a joint's cuts, all or on one timber, all their faces or
those named (`with_print_clearance(joint, "mortise_left", on=post)`). Each face carries the mark
(FeatureProperties.print_clearance). On export, `apply_print_clearance` moves each marked face by the
clearance so as to take material away: a shape that is cut out (a mortise's waste) grows, a solid one
shrinks. The drawing and the frame keep the faces where they were.

Only the part of a face on the finished surface should move. Each marked face is cut by its plane
(cross_sections), and:

- a face none of which is on the surface (shared with a shape it blends into, or buried) stays put;
- a face partly blended into solid material moves, and the slab it opens there is filled back, so
  two shapes that were one piece stay one piece.

Planar faces of prisms, extrusions and half-spaces move, and cylinders' caps and barrels. A face of
a primitive that can't be offset (an imported mesh, a loft's side, a path's side) is warned about
and left.
"""

from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, Dict, List, Optional, Sequence, Set, Tuple, Union, overload

import numpy as np

from .cross_sections import PlaneFrame, PolygonRegions, _CannotCrossSection, _intersect, _sides, _square, _subtract, _union, area
from .cutcsg import (CSGFeature, CSGParity, ConvexPolygonExtrusion, CutCSG, Cylinder, CylinderPart, Difference, ExtrusionCap,
                     FaceFeature, FeatureOverride, HalfSpace, HalfSpaceFeature, HasFeatures, Intersection, MidplaneFeature, PrismFace, map_feature_properties,
                     RectangularPrism, SimpleConvexPolygonExtrusionFeature, SimpleCylinderBarrelFeature,
                     SimpleCylinderCapFeature, SimpleRectangularPrismFeature, SolidUnion, walk_csg_with_parity)
from ..geometry import Plane
from ..rule import Matrix, Numeric, Orientation, Transform, create_v2, create_v3
from ..user_warnings import warn_user

if TYPE_CHECKING:
    from ..timber import Joint, PerfectTimberWithin

#: Area, in square metres, below which a face's region counts as none.
TINY_AREA = 1e-10


@overload
def with_print_clearance(csg: 'Joint', *faces: str, on: Optional['PerfectTimberWithin'] = None) -> 'Joint': ...
@overload
def with_print_clearance(csg: CutCSG, *faces: str, on: None = None) -> CutCSG: ...
def with_print_clearance(csg: Union[CutCSG, 'Joint'], *faces: str,
                         on: Optional['PerfectTimberWithin'] = None) -> Union[CutCSG, 'Joint']:
    """Return `csg` marked for print clearance: every face under it, or only the faces of a primitive
    named `faces` (as its features are named, e.g. "side.0").

    A Joint is returned with its cuts marked: on every timber, or only `on`; whole, or only the faces
    named (a joint's names, e.g. "mortise_left").
    """
    from ..timber import Joint
    if isinstance(csg, Joint):
        return _joint_with_print_clearance(csg, faces, on)
    if on is not None:
        raise ValueError("`on` picks a joint's timber; a CSG node has none")
    if not faces:
        return map_feature_properties(csg, lambda properties: replace(properties, print_clearance=True))
    if not isinstance(csg, HasFeatures):
        raise ValueError(f"only a primitive's faces can be named; {type(csg).__name__} has none of its own")
    wanted = set(faces)
    defaults = csg.default_features()
    authored = {override.key: override for override in csg.feature_overrides}
    overrides = []
    for key, default in defaults.items():
        override = authored.get(key, FeatureOverride(key))
        name = default.name if override.name is None else override.name
        if name in wanted:
            wanted.discard(name)
            properties = override.properties if override.properties is not None else default.properties
            override = replace(override, properties=replace(properties, print_clearance=True))
        if override.properties is not None or override.name is not None:
            overrides.append(override)
    extras = []
    for extra in csg.extra_features:
        if extra.name in wanted:
            wanted.discard(extra.name)
            extra = replace(extra, properties=replace(extra.properties, print_clearance=True))
        extras.append(extra)
    if wanted:
        known = ", ".join(sorted(feature.name for feature in csg.get_declared_features()))
        raise ValueError(f"{type(csg).__name__} has no face {', '.join(sorted(wanted))}; its features are: {known}")
    return replace(csg, feature_overrides=tuple(overrides), extra_features=tuple(extras))


def _joint_with_print_clearance(joint: 'Joint', faces: Sequence[str], on) -> 'Joint':
    found: Set[str] = set()
    cuttings = {}
    for key, cutting in joint.cuttings.items():
        if cutting.negative_csg is not None and (on is None or cutting.timber is on):
            marked = _marked_faces(cutting.negative_csg, set(faces), found) if faces else with_print_clearance(cutting.negative_csg)
            cutting = replace(cutting, negative_csg=marked)
        cuttings[key] = cutting
    if on is not None and not any(cutting.timber is on for cutting in joint.cuttings.values()):
        raise ValueError(f"the joint cuts nothing on {on.ticket.path!r}")
    if missing := set(faces) - found:
        raise ValueError(f"the joint's cuts have no face {', '.join(sorted(missing))}")
    return replace(joint, cuttings=cuttings)


def _marked_faces(node: CutCSG, names: Set[str], found: Set[str]) -> CutCSG:
    """`node` with the faces named `names` marked wherever they are under it; adds the names met to `found`."""
    if isinstance(node, HasFeatures):
        here = names & {feature.name for feature in node.get_declared_features() if _is_face(feature)}
        found |= here
        return with_print_clearance(node, *sorted(here)) if here else node
    if isinstance(node, SolidUnion):
        return replace(node, children=[_marked_faces(child, names, found) for child in node.children])
    if isinstance(node, Intersection):
        return replace(node, left=_marked_faces(node.left, names, found), right=_marked_faces(node.right, names, found))
    if isinstance(node, Difference):
        return replace(node, base=_marked_faces(node.base, names, found),
                       subtract=[_marked_faces(child, names, found) for child in node.subtract])
    return node


@dataclass(frozen=True)
class ClearanceFace:
    """A marked face and what clearance does to it.

    `grow` is how far it moves out of its own shape (negative: into it). `exposed`, `fused` and
    `whole` are areas of the face: on the finished surface, inside solid material on both sides, and
    all of it (None for a curved face, which isn't cut). `fill` is the part re-filled after it moves.
    """
    owner: CutCSG
    feature: CSGFeature
    grow: float
    moved: bool
    exposed: Optional[float] = None
    fused: Optional[float] = None
    whole: Optional[float] = None
    fill: Tuple[CutCSG, ...] = ()


def print_clearance_plan(root: CutCSG, clearance: Numeric, near, reach: float) -> List[ClearanceFace]:
    """Return every marked face under `root` with what `clearance` does to it.

    `near` is a point in the middle of the work and `reach` a distance past all of it, both in root's
    space (a timber's middle and feature_extent.timber_reach, for a timber).
    """
    amount = float(clearance)
    plan: List[ClearanceFace] = []
    for node, parity in walk_csg_with_parity(root):
        if not isinstance(node, HasFeatures):
            continue
        # Clearance takes material away: a cut-out shape grows, a solid one shrinks.
        grow = amount if parity is CSGParity.SUBTRACTIVE else -amount
        for feature in node.get_declared_features():
            if not feature.properties.print_clearance or not _is_face(feature):
                continue
            plan.append(_planned(root, node, feature, grow, near, reach))
    return plan


def apply_print_clearance(root: CutCSG, clearance: Numeric, near, reach: float) -> CutCSG:
    """Return `root` with its marked faces moved by `clearance` (print_clearance_plan), blended parts
    filled back. `root` itself is unchanged."""
    plan = print_clearance_plan(root, clearance, near, reach)
    moves: Dict[int, List[ClearanceFace]] = {}
    for face in plan:
        if face.moved:
            moves.setdefault(id(face.owner), []).append(face)
    if not moves:
        return root
    moved = _rebuild(root, moves)
    fills = [piece for face in plan for piece in face.fill]
    return SolidUnion(children=[moved, *fills]) if fills else moved


# --- Which faces ----------------------------------------------------------------------------------

def _is_face(feature: CSGFeature) -> bool:
    """Whether `feature` is a face on the surface: not a centre plane or other reference inside it."""
    return isinstance(feature, (FaceFeature, SimpleCylinderBarrelFeature)) and feature.real \
        and not isinstance(feature, MidplaneFeature)


def _planned(root: CutCSG, owner: CutCSG, feature: CSGFeature, grow: float, near, reach: float) -> ClearanceFace:
    if not _can_move(owner, feature):
        warn_user(f"print clearance: can't move {type(owner).__name__}'s face {feature.name}; it is left as it is")
        return ClearanceFace(owner, feature, grow, moved=False)
    plane = feature.locate_simple_unbounded(owner)
    if not isinstance(plane, Plane):
        return ClearanceFace(owner, feature, grow, moved=True)  # curved: not cut, always moved
    frame = PlaneFrame(plane, near)
    try:
        own_front, own_back = _sides(owner, frame, [_square(reach)])
        own = own_front or own_back
        front, back = _sides(root, frame, own)
    except _CannotCrossSection:
        return ClearanceFace(owner, feature, grow, moved=True)
    exposed = _intersect(own, _subtract(_union(front, back), _intersect(front, back)))
    fused = _intersect(own, _intersect(front, back))
    if area(exposed) < TINY_AREA:
        return ClearanceFace(owner, feature, grow, moved=False, exposed=0.0, fused=area(fused), whole=area(own))
    # The face moves along its outward normal: away from the side its own shape is on.
    outward = -frame.normal if own_front else frame.normal
    fill = tuple(_slab(frame, polygon, outward * np.sign(grow), abs(grow))
                 for polygon in fused if abs(grow) > 0) if area(fused) >= TINY_AREA else ()
    return ClearanceFace(owner, feature, grow, moved=True, exposed=area(exposed), fused=area(fused),
                         whole=area(own), fill=fill)


def _slab(frame: PlaneFrame, polygon, toward: np.ndarray, depth: float) -> CutCSG:
    """`polygon` (in the frame's plane) swept `depth` along `toward`: what a face moving there leaves
    behind where it was blended into solid material."""
    u, v = frame.u, frame.v
    points = list(polygon)
    if float(np.cross(u, v) @ toward) < 0:
        u, v = v, u
        points = [(b, a) for a, b in points]
    signed = sum(x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in zip(points, points[1:] + points[:1]))
    if signed < 0:
        points.reverse()
    axes = np.column_stack([u, v, toward])
    orientation = Orientation(Matrix([[float(axes[row, col]) for col in range(3)] for row in range(3)]))
    return ConvexPolygonExtrusion(points=[create_v2(float(x), float(y)) for x, y in points],
                                  transform=Transform(position=create_v3(*map(float, frame.origin)), orientation=orientation),
                                  start_distance=0, end_distance=depth)


# --- Moving faces ---------------------------------------------------------------------------------

def _can_move(owner: CutCSG, feature: CSGFeature) -> bool:
    if isinstance(owner, RectangularPrism):
        return isinstance(feature, SimpleRectangularPrismFeature)
    if isinstance(owner, ConvexPolygonExtrusion):
        return isinstance(feature, SimpleConvexPolygonExtrusionFeature)
    if isinstance(owner, Cylinder):
        return isinstance(feature, (SimpleCylinderCapFeature, SimpleCylinderBarrelFeature))
    if isinstance(owner, HalfSpace):
        return isinstance(feature, HalfSpaceFeature)
    return False


def _rebuild(node: CutCSG, moves: Dict[int, List[ClearanceFace]]) -> CutCSG:
    if id(node) in moves:
        moved = node
        for face in moves[id(node)]:
            moved = _moved(moved, face.feature, face.grow)
        return moved
    if isinstance(node, SolidUnion):
        return replace(node, children=[_rebuild(child, moves) for child in node.children])
    if isinstance(node, Intersection):
        return replace(node, left=_rebuild(node.left, moves), right=_rebuild(node.right, moves))
    if isinstance(node, Difference):
        return replace(node, base=_rebuild(node.base, moves), subtract=[_rebuild(child, moves) for child in node.subtract])
    return node


def _moved(owner: CutCSG, feature: CSGFeature, grow: float) -> CutCSG:
    """`owner` with `feature`'s face moved `grow` out of it."""
    if isinstance(owner, RectangularPrism) and isinstance(feature, SimpleRectangularPrismFeature):
        return _moved_prism(owner, feature.face, grow)
    if isinstance(owner, ConvexPolygonExtrusion) and isinstance(feature, SimpleConvexPolygonExtrusionFeature):
        return _moved_extrusion(owner, feature.key, grow)
    if isinstance(owner, Cylinder):
        part = feature.part if isinstance(feature, SimpleCylinderCapFeature) else CylinderPart.BARREL
        if part is CylinderPart.BARREL:
            return replace(owner, radius=owner.radius + grow)
        if part is CylinderPart.TOP:
            return owner if owner.end_distance is None else replace(owner, end_distance=owner.end_distance + grow)
        return owner if owner.start_distance is None else replace(owner, start_distance=owner.start_distance - grow)
    if isinstance(owner, HalfSpace):
        return replace(owner, offset=owner.offset - grow)  # the solid is P · normal >= offset
    return owner


#: A prism side's local axis and which way it faces.
_PRISM_SIDES = {PrismFace.RIGHT: (0, 1), PrismFace.LEFT: (0, -1), PrismFace.FRONT: (1, 1), PrismFace.BACK: (1, -1)}


def _moved_prism(prism: RectangularPrism, face: PrismFace, grow: float) -> RectangularPrism:
    if face is PrismFace.TOP:
        return prism if prism.end_distance is None else replace(prism, end_distance=prism.end_distance + grow)
    if face is PrismFace.BOTTOM:
        return prism if prism.start_distance is None else replace(prism, start_distance=prism.start_distance - grow)
    axis, sign = _PRISM_SIDES[face]
    size = [prism.size[0], prism.size[1]]
    size[axis] = size[axis] + grow
    shift = [0, 0, 0]
    shift[axis] = sign * grow / 2
    transform = Transform(position=prism.transform.position + prism.transform.orientation.matrix * create_v3(*shift),
                          orientation=prism.transform.orientation)
    return replace(prism, size=create_v2(*size), transform=transform)


def _moved_extrusion(extrusion: ConvexPolygonExtrusion, key, grow: float) -> ConvexPolygonExtrusion:
    if key is ExtrusionCap.TOP:
        return extrusion if extrusion.end_distance is None else replace(extrusion, end_distance=extrusion.end_distance + grow)
    if key is ExtrusionCap.BOTTOM:
        # start_distance runs along -Z: the bottom cap is at -start_distance.
        return extrusion if extrusion.start_distance is None else replace(extrusion, start_distance=extrusion.start_distance + grow)
    return replace(extrusion, points=_offset_side(extrusion.points, key, grow))


def _offset_side(points: Sequence, side: int, grow: float) -> list:
    """A convex polygon with side `side` (from point `side` to the next) moved `grow` outward: its two
    corners slide along the neighbouring sides to meet the moved line."""
    count = len(points)
    as_float = [np.array([float(point[0]), float(point[1])]) for point in points]
    centre = sum(as_float) / count
    start, end = as_float[side], as_float[(side + 1) % count]
    run = (end - start) / np.linalg.norm(end - start)
    normal = np.array([run[1], -run[0]])
    if normal @ (start - centre) < 0:
        normal = -normal
    moved_start, moved_end = start + normal * grow, end + normal * grow

    def meet(corner_at: int, neighbour_from: int, on: np.ndarray) -> np.ndarray:
        """Where the neighbouring side through `corner_at` meets the moved line."""
        along = as_float[corner_at] - as_float[neighbour_from]
        denominator = run[0] * along[1] - run[1] * along[0]
        if abs(denominator) < 1e-12:
            return as_float[corner_at] + normal * grow  # neighbour parallel: just slide the corner
        offset = as_float[neighbour_from] - on
        t = (offset[0] * along[1] - offset[1] * along[0]) / denominator
        return on + run * t

    new_points = list(points)
    new_points[side] = create_v2(*meet(side, (side - 1) % count, moved_start))
    new_points[(side + 1) % count] = create_v2(*meet((side + 1) % count, (side + 2) % count, moved_end))
    return new_points
