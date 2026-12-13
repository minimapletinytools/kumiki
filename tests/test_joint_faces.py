import numpy as np
import pytest

from kumiki import Frame
from kumiki.rule import as_ndarray
from kumiki.viewer.joint_faces import joint_face_triangles
from patterns.basic_joints_patterns import example_basic_mortise_and_tenon_joint


@pytest.fixture(scope="module")
def cuts():
    frame = Frame.from_joints([example_basic_mortise_and_tenon_joint()])
    return {c.timber.ticket.path: c for c in frame.cut_timbers}


def off_stock(cut, ends):
    """Return the triangles whose centre is on none of the timber's long faces nor the given ends (0 bottom, 1 top)."""
    timber = cut.timber
    mesh = cut.get_triangle_mesh_global()
    rotation = np.asarray(timber.orientation.matrix.tolist(), dtype=float)
    centers = (mesh.triangles.mean(axis=1) - as_ndarray(timber.get_bottom_position_global())) @ rotation
    width, height, length = float(timber.size[0]), float(timber.size[1]), float(timber.length)
    on_stock = np.isclose(np.abs(centers[:, 0]), width / 2) | np.isclose(np.abs(centers[:, 1]), height / 2)
    for end in ends:
        on_stock |= np.isclose(centers[:, 2], end * length)
    return list(np.flatnonzero(~on_stock))


def found(cut):
    return joint_face_triangles(cut.render_timber_with_cuts_csg_local(), cut.timber.transform,
                                cut.get_triangle_mesh_global().triangles)


def test_the_tenon_and_its_shoulder_are_joint_faces(cuts):
    # The tenon is on the top end, so only the bottom end is stock.
    expected = off_stock(cuts["butt_timber"], ends=(0,))
    assert expected and found(cuts["butt_timber"]) == expected


def test_the_mortise_walls_are_joint_faces(cuts):
    expected = off_stock(cuts["receiving_timber"], ends=(0, 1))
    assert expected and found(cuts["receiving_timber"]) == expected


def test_an_uncut_timber_has_no_joint_faces(cuts):
    cut = cuts["receiving_timber"]
    body = cut.render_timber_with_cuts_csg_local().base
    assert joint_face_triangles(body, cut.timber.transform, cut.get_triangle_mesh_global().triangles) == []
