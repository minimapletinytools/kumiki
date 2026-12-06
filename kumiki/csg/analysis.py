"""What has been worked out about a frame's objects, kept by whoever is working on them.

Timbers, cut timbers, frames and CSG nodes can't be changed, so a value worked out from one stays
true. An Analysis keeps such values. Whoever starts a piece of work makes one, passes it to the
functions it calls, and drops it when the work is done::

    analysis = Analysis()
    for drawing in drawings:
        placed.append(with_placed_dimensions(drawing, frame, analysis=analysis))

A function given no Analysis works out what it needs each time it is asked.
"""

from typing import Any, Callable, Dict, Hashable, Optional, Tuple, TypeVar

__all__ = ["Analysis", "kept"]

Value = TypeVar("Value")


class Analysis:
    """Values worked out from objects, each kept with the object it is of.

    It holds on to every object it has a value for. Make a new one when the frame is rebuilt.
    It has no lock: two threads asking for the same value at once may each work it out.
    """

    def __init__(self) -> None:
        #: (what, id of the object) -> (the object, the value). Holding the object keeps its id its own.
        self._kept: Dict[Tuple[Hashable, int], Tuple[Any, Any]] = {}

    def kept(self, what: Hashable, of: Any, work_out: Callable[[], Value]) -> Value:
        """Return `work_out()`, called once for `what` of the object `of` and kept after.

        `what` names the value: by convention the function that returns it, in a tuple with any
        further arguments it depends on.
        """
        key = (what, id(of))
        entry = self._kept.get(key)
        if entry is None:
            entry = self._kept[key] = (of, work_out())
        return entry[1]


def kept(analysis: Optional[Analysis], what: Hashable, of: Any, work_out: Callable[[], Value]) -> Value:
    """Return `analysis.kept(what, of, work_out)`, or `work_out()` if there is no analysis."""
    return work_out() if analysis is None else analysis.kept(what, of, work_out)
