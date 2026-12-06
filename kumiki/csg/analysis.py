"""What has been worked out about a frame's objects, kept by whoever is working on them.

Timbers, cut timbers, frames and CSG nodes can't be changed, so a value worked out from one stays
true. An Analysis keeps such values. Whoever starts a piece of work makes one, passes it to the
functions it calls, and drops it when the work is done::

    analysis = Analysis()
    for drawing in drawings:
        placed.append(with_placed_dimensions(drawing, frame, analysis=analysis))

A function given no Analysis works out what it needs each time it is asked.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Callable, Dict, Generic, Hashable, List, Sequence, Tuple, TypeVar

if TYPE_CHECKING:
    from ..timber import CutTimber, _TimberIndex
    from .cutcsg import CutCSG, OwnedFeatureHit
    from .edges_on_csg import ConvexHull
    from .feature_extent import FeatureExtents

__all__ = ["Analysis", "Kept"]

Of = TypeVar("Of")
Value = TypeVar("Value")


class Kept(Generic[Of, Value]):
    """One kind of value, kept with the object each is of.

    It holds on to every object it has a value for, so an object's id stays its own.
    """

    def __init__(self) -> None:
        self._by_id: Dict[Tuple[int, Hashable], Tuple[Of, Value]] = {}

    def get(self, of: Of, work_out: Callable[[], Value], also: Hashable = None) -> Value:
        """Return `work_out()`, called once for the object `of` and kept after.

        `also` is anything else the value depends on.
        """
        key = (id(of), also)
        entry = self._by_id.get(key)
        if entry is None:
            entry = self._by_id[key] = (of, work_out())
        return entry[1]


class Analysis:
    """Everything kept about a frame's objects, one field per kind of value.

    Make a new one when the frame is rebuilt. Read the values through the functions that work them
    out (`convex_hull`, `features_by_name`, ...), not from these fields.
    It has no lock: two threads asking for the same value at once may each work it out.
    """

    def __init__(self) -> None:
        #: A CSG node's convex hull: `edges_on_csg.convex_hull`.
        self.convex_hulls: Kept[CutCSG, ConvexHull] = Kept()
        #: Every node under a CSG root: `feature_paths.node_positions`.
        self.node_positions: Kept[CutCSG, Dict[int, Tuple[int, int, List[str]]]] = Kept()
        #: The features declared under a CSG root: `feature_paths.features_by_name`.
        self.features_by_name: Kept[CutCSG, Dict[str, List[OwnedFeatureHit]]] = Kept()
        #: Where a cut timber's features lie on it, by its CSG root: `feature_extent.extents_of`.
        self.feature_extents: Kept[CutCSG, FeatureExtents] = Kept()
        #: A cut timber's mesh in world coordinates: `CutTimber.get_triangle_mesh_global`.
        self.world_meshes: Kept[CutTimber, Any] = Kept()
        #: A frame's cut timbers by timber and by name, of its `cut_timbers` tuple.
        self.timber_indexes: Kept[Sequence[CutTimber], _TimberIndex] = Kept()
        #: Where a cut timber's finished piece starts and ends, also by stock length: `cut_extent`.
        self.cut_extents: Kept[CutTimber, Tuple[float, float]] = Kept()
