"""Notes: text set on a drawing, or laid in a plane in the 3D view."""

from dataclasses import dataclass
from typing import TYPE_CHECKING, Optional, Sequence, Union

from ..rule import V2, V3, Numeric, create_v2, create_v3, mm
from .measure import Measurement, MeasurementPlane

if TYPE_CHECKING:
    from ..csg.feature_paths import FeatureHandle

#: The floor: where a 3D note lies when it names no plane.
FLOOR_PLANE = MeasurementPlane(at=create_v3(0, 0, 0), normal=create_v3(0, 0, 1))

#: Text height when a note gives none: on a drawing's sheet, and in the 3D view's world.
DEFAULT_SHEET_FONT_SIZE = mm(3.5)
DEFAULT_WORLD_FONT_SIZE = mm(100)


@dataclass(frozen=True)
class Note(Measurement):
    """A measurement that measures nothing: text set at a feature or a point. It goes where a `Measure` does.

    On a drawing it lies flat on the sheet, and its sizes are the sheet's (a `font_size` of
    `mm(3.5)` prints 3.5 mm tall). In the 3D view it lies in `plane`, and its sizes are the world's.
    """

    text: str
    #: Where it sits: a feature, which it follows as the frame changes, or a point in the world.
    anchor: Union['FeatureHandle', V3, Sequence[float]]
    #: How far from `anchor` its lower left corner is: across, then up, as the text reads.
    offset: Union[V2, Sequence[Numeric], None] = None
    #: The height of its text. None takes the default for where it is shown.
    font_size: Optional[Numeric] = None
    #: The width and height of the box its text is set in. Text wraps at the width and lines past
    #: the height are left out. None: one line as long as the text.
    box_size: Union[V2, Sequence[Numeric], None] = None
    #: The plane it lies in, in the 3D view: a plane, or a flat feature. None: the floor. A drawing
    #: takes no plane, since its notes lie on the sheet.
    plane: Union[MeasurementPlane, 'FeatureHandle', None] = None

    def __post_init__(self):
        if not isinstance(self.text, str) or not self.text.strip():
            raise ValueError("A note needs some text")
        if self.offset is not None:
            object.__setattr__(self, "offset", create_v2(*self.offset))
        if self.box_size is not None:
            object.__setattr__(self, "box_size", create_v2(*self.box_size))
            if not all(float(side) > 0 for side in self.box_size):
                raise ValueError(f"A note's box_size is a width and a height above zero, got {self.box_size!r}")
        if self.font_size is not None and not float(self.font_size) > 0:
            raise ValueError(f"A note's font_size is above zero, got {self.font_size!r}")
        from ..csg.feature_paths import FeatureHandle

        if not isinstance(self.anchor, FeatureHandle):
            if len(self.anchor) != 3:
                raise ValueError(f"A note's anchor is a feature or a point [x, y, z], got {self.anchor!r}")
            object.__setattr__(self, "anchor", create_v3(*self.anchor))


def placed_note(note: Note, frame, in_three_d: bool, analysis=None) -> Optional[dict]:
    """Return a note as Kigumi draws it: its text, where it sits in the world, and its sizes as floats.

    In 3D it also carries the plane's `right` and `up`, the way the text reads. None if its feature
    is not on `frame`.

    Raises:
        ValueError: If its plane is a feature that is not flat.
    """
    import numpy as np

    from ..csg.feature_paths import FeatureHandle, resolve_feature_path, to_feature_path
    from ..geometry import Plane
    from ..rule import as_ndarray
    from .kigumi_measuring_helpers import feature_anchor, world_geometry

    def on_frame(handle):
        path = to_feature_path(handle, frame, analysis=analysis)
        return None if path is None else resolve_feature_path(path, frame, analysis=analysis)

    at = note.anchor
    if isinstance(at, FeatureHandle):
        handle = on_frame(at)
        cut_timber = None if handle is None else frame.cut_timber_of(handle.timber, analysis=analysis)
        if handle is None or cut_timber is None:
            return None
        at = feature_anchor(handle, cut_timber.render_timber_with_cuts_csg_local(), analysis=analysis)
        if at is None:
            return None
    default = DEFAULT_WORLD_FONT_SIZE if in_three_d else DEFAULT_SHEET_FONT_SIZE
    placed = {
        "text": note.text,
        "at": [float(part) for part in at],
        "offset": None if note.offset is None else [float(part) for part in note.offset],
        "fontSize": float(note.font_size if note.font_size is not None else default),
        "boxSize": None if note.box_size is None else [float(part) for part in note.box_size],
        "space": "world" if in_three_d else "sheet",
    }
    if not in_three_d:
        return placed

    plane = note.plane if note.plane is not None else FLOOR_PLANE
    if isinstance(plane, FeatureHandle):
        handle = on_frame(plane)
        flat = None if handle is None else world_geometry(handle)
        if handle is None:
            return None
        if not isinstance(flat, Plane):
            raise ValueError(f"The note {note.text!r} lies in the plane of {plane.feature.name!r}, which is not flat")
        normal = as_ndarray(flat.normal)
    else:
        normal = as_ndarray(plane.normal)
    normal = normal / np.linalg.norm(normal)
    # Text reads level on a wall, and along +x on a floor or a ceiling.
    vertical = np.array([0.0, 0.0, 1.0])
    if abs(float(normal @ vertical)) > 1 - 1e-9:
        right = np.array([1.0, 0.0, 0.0])
        up = np.cross(normal, right)
    else:
        up = vertical - normal * float(vertical @ normal)
        up = up / np.linalg.norm(up)
        right = np.cross(up, normal)
    placed["right"], placed["up"] = [float(part) for part in right], [float(part) for part in up]
    return placed
