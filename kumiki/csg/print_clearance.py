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
from typing import TYPE_CHECKING, Dict, List, Optional, Sequence, Set, Tuple, Union, cast, overload

import numpy as np

from .cross_sections import PlaneFrame, PolygonRegions, _CannotCrossSection, _intersect, _sides, _square, _subtract, _union, area
from .cutcsg import (CSGFeature, CSGParity, ConvexPolygonExtrusion, ConvexPolygonSimpleLoft, CutCSG, Cylinder, CylinderPart, Difference, ExtrusionCap,
                     FaceFeature, FeatureOverride, HalfSpace, adopt_csg, HalfSpaceFeature, HasFeatures, Intersection, MidplaneFeature, PrismFace, map_feature_properties,
                     RectangularPrism, SimpleConvexPolygonExtrusionFeature, SimpleCylinderBarrelFeature,
                     SimpleCylinderCapFeature, SimpleLoftFeature, SimpleRectangularPrismFeature, SolidUnion,
                     walk_csg_with_parity)
from ..geometry import Plane
from .feature_extent import timber_reach
from ..rule import Matrix, Numeric, Orientation, Transform, create_v2, create_v3
from ..user_warnings import warn_user

if TYPE_CHECKING:
    from ..timber import Cutting, Joint, PerfectTimberWithin

#: Area, in square metres, below which a face's region counts as none.
TINY_AREA = 1e-10


@overload
def with_print_clearance(csg: 'Joint', *faces: str, on: Optional['PerfectTimberWithin'] = None) -> 'Joint': ...
@overload
def with_print_clearance(csg: 'Cutting', *faces: str, on: None = None) -> 'Cutting': ...
@overload
def with_print_clearance(csg: CutCSG, *faces: str, on: None = None) -> CutCSG: ...
def with_print_clearance(csg: Union[CutCSG, 'Joint', 'Cutting'], *faces: str,
                         on: Optional['PerfectTimberWithin'] = None) -> Union[CutCSG, 'Joint', 'Cutting']:
    """Return `csg` marked for print clearance: every face under it, or only the faces of a primitive
    named `faces` (as its features are named, e.g. "side.0").

    A Joint is returned with its cuts marked: on every timber, or only `on`; whole, or only the faces
    named (a joint's names, e.g. "mortise_left"). A Cutting is returned with its whole cut marked.
    """
    from ..timber import Cutting, Joint
    if isinstance(csg, Joint):
        return _joint_with_print_clearance(csg, faces, on)
    if isinstance(csg, Cutting):
        if faces or on is not None:
            raise ValueError("a Cutting is marked whole; name faces on its joint instead")
        return csg if csg.negative_csg is None else replace(csg, negative_csg=with_print_clearance(csg.negative_csg))
    if on is not None:
        raise ValueError("`on` picks a joint's timber; a CSG node has none")
    if not faces:
        return map_feature_properties(csg, lambda properties: replace(properties, print_clearance=True))
    if not isinstance(csg, HasFeatures):
        raise ValueError(f"only a primitive's faces can be named; {type(csg).__name__} has none of its own")
    return _with_marks(csg, faces, True)


def _with_marks(csg: CutCSG, faces: Sequence[str], value: bool) -> CutCSG:
    """`csg` (a primitive) with the faces named `faces` marked (or unmarked) for print clearance."""
    assert isinstance(csg, HasFeatures)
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
            override = replace(override, properties=replace(properties, print_clearance=value))
        if override.properties is not None or override.name is not None:
            overrides.append(override)
    extras = []
    for extra in csg.extra_features:
        if extra.name in wanted:
            wanted.discard(extra.name)
            extra = replace(extra, properties=replace(extra.properties, print_clearance=value))
        extras.append(extra)
    if wanted:
        known = ", ".join(sorted(feature.name for feature in csg.get_declared_features()))
        raise ValueError(f"{type(csg).__name__} has no face {', '.join(sorted(wanted))}; its features are: {known}")
    return cast(CutCSG, replace(csg, feature_overrides=tuple(overrides), extra_features=tuple(extras)))


def without_print_clearance(cutting: 'Cutting', reason: str) -> 'Cutting':
    """`cutting` with its print clearance marks taken off, tagged with why it takes none (exporting
    it with a clearance warns with `reason`)."""
    negative = cutting.negative_csg
    if negative is not None:
        negative = map_feature_properties(negative, lambda properties: replace(properties, print_clearance=False))
    return replace(cutting, negative_csg=negative, print_clearance_unsupported=reason)


def with_print_clearance_on_contacts(joint: 'Joint') -> 'Joint':
    """`joint` with each cut face that touches another of its timbers' uncut faces, or an accessory,
    also marked: the other side has nothing to move, so this side does. Where an accessory bears on a
    face, the mate's face in that plane is unmarked, so the two don't both move; a marked face that
    touches nothing (a flush end) is unmarked too. A cutting tagged with no clearance is left."""
    from ..timber import CutTimber
    timbers = list({id(cutting.timber): cutting.timber for cutting in joint.cuttings.values()}.values())
    wood = {id(timber): CutTimber(timber, cuts=[c for c in joint.cuttings.values() if c.timber is timber])
            .render_timber_with_cuts_csg_local() for timber in timbers}
    stock = {id(timber): _stock(joint, timber) for timber in timbers}
    shapes = [(transform, accessory.get_csg_local()) for accessory in joint.jointAccessories.values()
              for transform in [getattr(accessory, "transform", None)] if transform is not None]
    cuttings, held = dict(joint.cuttings), []
    for key, cutting in joint.cuttings.items():
        if cutting.negative_csg is None or cutting.print_clearance_unsupported:
            continue
        timber = cutting.timber
        mates = [_Mate(_planes(stock[id(other)], other.transform), adopt_csg(other.transform, timber.transform, wood[id(other)]),
                       adopt_csg(other.transform, timber.transform, stock[id(other)]))
                 for other in timbers if other is not timber]
        mates += [_Mate(_planes(shape, transform), here, here, accessory=True)
                  for transform, shape in shapes for here in [adopt_csg(transform, timber.transform, shape)]]
        planes: List[Tuple[np.ndarray, float]] = []
        cuttings[key] = replace(cutting, negative_csg=_mark_touching(cutting.negative_csg, _Contact(timber, wood[id(timber)], mates), planes))
        held += [(timber, plane) for plane in planes]
    for key, cutting in cuttings.items():
        theirs = [plane for timber, plane in held if timber is not cutting.timber]
        if theirs and cutting.negative_csg is not None:
            cuttings[key] = replace(cutting, negative_csg=_unmark_on_planes(cutting.negative_csg, cutting.timber.transform, theirs))
    return replace(joint, cuttings=cuttings)


@dataclass
class _Mate:
    planes: List[Tuple[np.ndarray, float]]    # its faces that can't move, global
    shape: CutCSG                             # as it is, in the cut timber's space
    uncut: CutCSG                             # with no cut but its ends, there
    accessory: bool = False


@dataclass
class _Contact:
    timber: 'PerfectTimberWithin'
    wood: CutCSG    # the timber, cut, in its own space
    mates: List[_Mate]

    def touches_anything(self, node: CutCSG, feature: CSGFeature) -> bool:
        """Whether this timber's wood meets any mate's across the face."""
        plane = feature.locate_simple_unbounded(node)
        if not isinstance(plane, Plane):
            return True
        frame = PlaneFrame(plane, plane.point)
        try:
            front, back = _sides(node, frame, [_square(timber_reach(self.timber))])
            seed = _union(front, back)
            wood_front, wood_back = _sides(self.wood, frame, seed)
            for mate in self.mates:
                mate_front, mate_back = _sides(mate.shape, frame, seed)
                if area(_intersect(_subtract(wood_back, wood_front), _subtract(mate_front, mate_back))) \
                        + area(_intersect(_subtract(wood_front, wood_back), _subtract(mate_back, mate_front))) >= TINY_AREA:
                    return True
        except _CannotCrossSection:
            return True
        return False

    def touching(self, node: CutCSG, feature: CSGFeature) -> List[_Mate]:
        """The mates whose unmovable face the face lies on, with this timber's wood meeting them there."""
        located = _global_plane(node, feature, self.timber.transform)
        if located is None:
            return []
        candidates = [mate for mate in self.mates if any(_on_plane(located, p) for p in mate.planes)]
        if not candidates:
            return []
        plane = feature.locate_simple_unbounded(node)
        assert isinstance(plane, Plane)
        frame = PlaneFrame(plane, plane.point)
        try:
            front, back = _sides(node, frame, [_square(timber_reach(self.timber))])
            seed = _union(front, back)
            wood_front, wood_back = _sides(self.wood, frame, seed)
            touched = []
            for mate in candidates:
                mate_front, mate_back = _sides(mate.shape, frame, seed)
                uncut_front, uncut_back = _sides(mate.uncut, frame, seed)
                # Its wood on one side, the mate's on the other, where the mate's face is its stock's.
                facing_front = _intersect(_intersect(_subtract(wood_back, wood_front), _subtract(mate_front, mate_back)),
                                          _subtract(uncut_front, uncut_back))
                facing_back = _intersect(_intersect(_subtract(wood_front, wood_back), _subtract(mate_back, mate_front)),
                                         _subtract(uncut_back, uncut_front))
                if area(facing_front) + area(facing_back) >= TINY_AREA:
                    touched.append(mate)
            return touched
        except _CannotCrossSection:
            return candidates


def _stock(joint: 'Joint', timber) -> CutCSG:
    """`timber`'s stock (rough, as it renders) with the joint's end cuts but no other cut, in its own
    space: what nothing can mark."""
    from ..timber import CutTimber
    ends = [replace(cutting, negative_csg=None) for cutting in joint.cuttings.values() if cutting.timber is timber]
    return CutTimber(timber, cuts=ends).render_timber_with_cuts_csg_local()


def _planes(csg: CutCSG, transform: Transform) -> List[Tuple[np.ndarray, float]]:
    """The flat faces of `csg` (in `transform`'s space) as global (unit normal, offset) planes."""
    return [(normal, float(normal @ point)) for node, _ in walk_csg_with_parity(csg) if isinstance(node, HasFeatures)
            for feature in node.get_declared_features()
            for normal, point in [_global_plane(node, feature, transform) or (None, None)] if normal is not None]


def _global_plane(node: CutCSG, feature: CSGFeature, transform: Transform) -> Optional[Tuple[np.ndarray, np.ndarray]]:
    """The face's (unit normal, point), global, or None if it isn't flat."""
    plane = feature.locate_simple_unbounded(node) if _is_face(feature) else None
    if not isinstance(plane, Plane):
        return None
    normal = np.array([float(v) for v in transform.local_to_global_direction(plane.normal)])
    return normal / np.linalg.norm(normal), np.array([float(v) for v in transform.local_to_global(plane.point)])


def _on_plane(face: Tuple[np.ndarray, np.ndarray], plane: Tuple[np.ndarray, float], tolerance: float = 1e-6) -> bool:
    (normal, point), (n, offset) = face, plane
    return abs(abs(normal @ n) - 1) < tolerance and abs(n @ point - offset) < tolerance


def _mark_touching(node: CutCSG, contact: _Contact, held: List[Tuple[np.ndarray, float]]) -> CutCSG:
    """`node` with its faces that touch a mate marked and its marked faces that touch nothing unmarked;
    adds the planes of those an accessory touches to `held`."""
    if isinstance(node, HasFeatures):
        names, idle = [], []
        for feature in node.get_declared_features():
            if not _is_face(feature):
                continue
            if feature.properties.print_clearance:
                if not contact.touches_anything(node, feature):
                    idle.append(feature.name)
                continue
            mates = contact.touching(node, feature)
            if mates:
                names.append(feature.name)
            located = _global_plane(node, feature, contact.timber.transform)
            if located is not None and any(mate.accessory for mate in mates):
                held.append((located[0], float(located[0] @ located[1])))
        node = _with_marks(node, idle, False) if idle else node
        return _with_marks(node, names, True) if names else node
    if isinstance(node, SolidUnion):
        return replace(node, children=[_mark_touching(child, contact, held) for child in node.children])
    if isinstance(node, Intersection):
        return replace(node, left=_mark_touching(node.left, contact, held), right=_mark_touching(node.right, contact, held))
    if isinstance(node, Difference):
        return replace(node, base=_mark_touching(node.base, contact, held),
                       subtract=[_mark_touching(child, contact, held) for child in node.subtract])
    return node


def _unmark_on_planes(node: CutCSG, transform: Transform, planes: List[Tuple[np.ndarray, float]]) -> CutCSG:
    if isinstance(node, HasFeatures):
        names = [feature.name for feature in node.get_declared_features()
                 if feature.properties.print_clearance and _is_face(feature)
                 and any(_on_plane(located, plane) for plane in planes
                         for located in [_global_plane(node, feature, transform)] if located is not None)]
        return _with_marks(node, names, False) if names else node
    if isinstance(node, SolidUnion):
        return replace(node, children=[_unmark_on_planes(child, transform, planes) for child in node.children])
    if isinstance(node, Intersection):
        return replace(node, left=_unmark_on_planes(node.left, transform, planes),
                       right=_unmark_on_planes(node.right, transform, planes))
    if isinstance(node, Difference):
        return replace(node, base=_unmark_on_planes(node.base, transform, planes),
                       subtract=[_unmark_on_planes(child, transform, planes) for child in node.subtract])
    return node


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
    if isinstance(owner, ConvexPolygonSimpleLoft):
        return isinstance(feature, SimpleLoftFeature)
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
    if isinstance(owner, ConvexPolygonSimpleLoft) and isinstance(feature, SimpleLoftFeature):
        return _moved_loft(owner, feature.key, grow)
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
        # The bottom cap is at z = start_distance (contains_point), so it moves out down -Z.
        return extrusion if extrusion.start_distance is None else replace(extrusion, start_distance=extrusion.start_distance - grow)
    return replace(extrusion, points=_offset_side(extrusion.points, key, grow))


def _moved_loft(loft: ConvexPolygonSimpleLoft, key, grow: float) -> ConvexPolygonSimpleLoft:
    bottom_z, top_z = float(loft.bottom_points_z_pos), float(loft.top_points_z_pos)
    height = top_z - bottom_z
    if key in (ExtrusionCap.TOP, ExtrusionCap.BOTTOM):
        # A cap moves out along Z; its profile follows the sides so they stay flat.
        at_top = key is ExtrusionCap.TOP
        near, far = (loft.top_points, loft.bottom_points) if at_top else (loft.bottom_points, loft.top_points)
        ratio = grow / abs(height)
        moved = [create_v2(*(float(a[i]) + (float(a[i]) - float(b[i])) * ratio for i in range(2))) for a, b in zip(near, far)]
        outward = np.sign(height) * grow  # along Z, away from the other cap
        if at_top:
            return replace(loft, top_points=moved, top_points_z_pos=top_z + outward)
        return replace(loft, bottom_points=moved, bottom_points_z_pos=bottom_z - outward)
    # A side moves `grow` square to itself: further along each profile, as far as the side leans.
    count = len(loft.bottom_points)
    b0, b1 = (np.array([float(p[0]), float(p[1]), bottom_z]) for p in (loft.bottom_points[key], loft.bottom_points[(key + 1) % count]))
    t0, t1 = (np.array([float(p[0]), float(p[1]), top_z]) for p in (loft.top_points[key], loft.top_points[(key + 1) % count]))
    span = b1 - b0 if np.linalg.norm(b1 - b0) > np.linalg.norm(t1 - t0) else t1 - t0
    normal = np.cross(span, (t0 + t1) / 2 - (b0 + b1) / 2)
    flat = np.linalg.norm(normal[:2]) / np.linalg.norm(normal)
    if flat < 1e-9:
        return loft
    return replace(loft, bottom_points=_offset_side(loft.bottom_points, key, grow / flat),
                   top_points=_offset_side(loft.top_points, key, grow / flat))


def _offset_side(points: Sequence, side: int, grow: float) -> list:
    """A convex polygon with side `side` (from point `side` to the next) moved `grow` outward: its two
    corners slide along the neighbouring sides to meet the moved line. A repeated corner moves with
    its twin, and a side of no length (two corners on one point) has nothing to move."""
    count = len(points)
    as_float = [np.array([float(point[0]), float(point[1])]) for point in points]
    first, last = side, (side + 1) % count
    if np.linalg.norm(as_float[last] - as_float[first]) < 1e-12:
        return list(points)
    centre = sum(as_float) / count
    start, end = as_float[first], as_float[last]
    run = (end - start) / np.linalg.norm(end - start)
    normal = np.array([run[1], -run[0]])
    if normal @ (start - centre) < 0:
        normal = -normal

    def twins(at: int, step: int) -> List[int]:
        """`at` and the corners next to it, going `step`, on the same point."""
        found = [at]
        while len(found) < count and np.linalg.norm(as_float[(found[-1] + step) % count] - as_float[at]) < 1e-12:
            found.append((found[-1] + step) % count)
        return found

    def meet(corner: np.ndarray, neighbour: np.ndarray, on: np.ndarray) -> np.ndarray:
        """Where the neighbouring side, from `neighbour` to `corner`, meets the moved line."""
        along = corner - neighbour
        denominator = run[0] * along[1] - run[1] * along[0]
        if abs(denominator) < 1e-12:
            return corner + normal * grow  # neighbour parallel: just slide the corner
        offset = neighbour - on
        t = (offset[0] * along[1] - offset[1] * along[0]) / denominator
        return on + run * t

    new_points = list(points)
    for corner, step, moved in ((first, -1, start + normal * grow), (last, 1, end + normal * grow)):
        group = twins(corner, step)
        neighbour = as_float[(group[-1] + step) % count]
        point = create_v2(*meet(as_float[corner], neighbour, moved))
        for index in group:
            new_points[index] = point
    return new_points
