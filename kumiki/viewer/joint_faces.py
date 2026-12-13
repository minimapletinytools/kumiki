"""Which triangles of a cut timber's mesh a joint cut, for shading them apart from its stock."""

from typing import List

import numpy as np

from ..csg.cutcsg import CutCSG, Difference
from ..rule import Transform, as_ndarray, create_v3


def joint_face_triangles(rendered: CutCSG, placement: Transform, triangles: np.ndarray) -> List[int]:
    """Return the indices of the triangles that are not on the uncut timber's surface.

    Args:
        rendered: the timber with its cuts, timber-local (`render_timber_with_cuts_csg_local`).
        placement: the timber's transform, local to world.
        triangles: the mesh of `rendered` in world space, shaped (n, 3, 3).
    """
    if not isinstance(rendered, Difference):
        return []
    body = rendered.base
    rotation = np.asarray(placement.orientation.matrix.tolist(), dtype=float)
    centers = (np.asarray(triangles, dtype=float).mean(axis=1) - as_ndarray(placement.position)) @ rotation
    return [index for index, center in enumerate(centers) if not body.is_point_on_boundary(create_v3(*center))]
