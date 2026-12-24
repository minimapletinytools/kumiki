"""
Kumiki - Timber framing CAD system
Based on the API specification in morenotes.md

This is the main entry point that imports and re-exports all kumiki functionality.
"""

__version__ = "0.9.21"

# Import everything from the organized modules
from .rule import *
from .csg.cutcsg import *
from .ticket import (
    AccessoryTicket,
    BoardTicket,
    GenericTag,
    JointTicket,
    Member,
    MemberTag,
    SliceTag,
    Ticket,
    TimberTag,
    TimberTicket,
    as_timber_tag,
    normalize_timber_tags,
)
from .materials import MaterialColor, MaterialDatabase, MaterialInfo, MaterialName, MaterialType, WoodInfo, built_in_material_names
from .identity import (
    DerivedFeaturePath,
    DrawingId,
    FeaturePath,
    FeatureRef,
    MeasurementId,
    ResolvedTimberPath,
    SingleFeaturePath,
    TimberPath,
    ViewportId,
)
from .drawings.layout import PlacedViewport, resolve_drawing, resolve_viewports
from .drawings.drawing import (Drawing, ELEVATION_IDS, Length, Page, Portion, Share, View,
                      SHOP_DRAWING_IDS, SplitDirection, Subdivision, Viewport,
                      columns, covering_page, default_viewports_for,
                      elevation_viewports, rows, shop_drawing_viewports,
                      FeatureLabel, Measure, Measurement, MeasurementDirection, MeasurementFeature,
                      MeasurementKind, MeasurementOperation, MeasurementPlacement,
                      MeasurementSpace, kinds_for, Placement, Auto, Offset, Beside, DimensionSide)
from .drawings.note import FLOOR_PLANE, Note
from .timber import *
from .footprint import *
from .construction import *
from .csg.pathcsg import *
from .csg.symmetry import *
from .joints.workshop.shavings import *
from .joints.workshop.butt import *
from .joints.workshop.corner import *
from .joints.workshop.cross import *
from .joints.workshop.splice import *
from .joints.workshop.board import *
from .joints.workshop.decorative import *
from .joints.workshop.free import *
from .joints.workshop.mixed import *
from .joints.workshop.basic_joints import *
from .measuring import *
from .patternbook import *
from .kiwari import *
from .frame_decorators import *
from .names import *
from .pattern_folder_names import *
from .csg.analysis import Analysis
from .cut_list import *
from .finishing import *

# Optional heavy mesh/export modules.
# FreeCAD's bundled Python may not have trimesh installed; keep base imports usable.
try:
    from .csg.triangles import *
except ModuleNotFoundError as exc:
    if exc.name != "trimesh":
        raise

try:
    from .blueprint import *
except ModuleNotFoundError as exc:
    if exc.name != "trimesh":
        raise


from .stl import STLTimber, STLPlacement, create_stl_timber
from .csg.meshcsg import TriangleSolid
from .csg.print_clearance import with_print_clearance
