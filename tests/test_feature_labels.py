import numpy as np
import pytest

from kumiki import Auto, FeatureLabel, Frame, Offset, TimberEnd, TimberLongFace, create_v3
from kumiki.csg.feature_paths import nominal_face_feature
from kumiki.drawings.label_placement import label_spots, place_label
from patterns.basic_joints_patterns import example_basic_mortise_and_tenon_joint

# Looking down -y from the front, x to the right and z up, at 1000 pixels a metre.
TOWARD = np.array([0.0, -1.0, 0.0])


def project(point):
    return np.array([500 + point[0] * 1000, 500 - point[2] * 1000])


@pytest.fixture(scope="module")
def cuts():
    frame = Frame.from_joints([example_basic_mortise_and_tenon_joint()])
    return {c.timber.ticket.path: c for c in frame.cut_timbers}


def test_labels_are_placed_automatically_only(cuts):
    anchor = nominal_face_feature(cuts["butt_timber"].timber, TimberLongFace.FRONT)
    assert FeatureLabel(anchor, "front").placement == Auto()
    assert FeatureLabel(anchor, "front", placement=None).placement == Auto()
    with pytest.raises(ValueError):
        FeatureLabel(anchor, "front", placement=Offset(1.0))


def test_a_face_is_marked_on_its_material_pointing_outward(cuts):
    cut = cuts["receiving_timber"]
    body = cut.render_timber_with_cuts_csg_local()
    label = FeatureLabel(nominal_face_feature(cut.timber, TimberLongFace.FRONT), "front")
    spots = label_spots(label, body)
    timber = cut.timber
    normal = np.array(timber.get_face_direction_global(TimberLongFace.FRONT), dtype=float).ravel()
    assert np.allclose(spots.direction, normal)
    for point in spots.points:
        local = timber.transform.global_to_local(create_v3(*(point - normal * 1e-3)))
        assert body.contains_point(local)
    # Only an end is outlined.
    assert not spots.outline


def test_an_end_is_marked_on_the_tenon_tip_and_outlined_at_its_nominal_end(cuts):
    cut = cuts["butt_timber"]
    timber = cut.timber
    body = cut.render_timber_with_cuts_csg_local()
    spots = label_spots(FeatureLabel(nominal_face_feature(timber, TimberEnd.TOP), "top"), body)
    along = np.array(timber.get_length_direction_global(), dtype=float).ravel()
    assert np.allclose(spots.direction, along)
    assert len(spots.outline) == 4 and spots.tiers[0] == 0
    # The first spot is on material facing the end, and no material lies just past it.
    first = spots.points[0]
    assert body.contains_point(timber.transform.global_to_local(create_v3(*(first - along * 1e-3))))
    assert not body.contains_point(timber.transform.global_to_local(create_v3(*(first + along * 1e-3))))
    # The tenon tip reaches furthest toward the nominal end.
    assert max(float(p @ along) for p, tier in zip(spots.points, spots.tiers) if tier < 2) == float(first @ along)


def test_placement_keeps_the_label_inside_and_clear_of_other_text(cuts):
    cut = cuts["receiving_timber"]
    body = cut.render_timber_with_cuts_csg_local()
    label = FeatureLabel(nominal_face_feature(cut.timber, TimberLongFace.RIGHT), "right")
    bounds = (24, 24, 976, 976)
    free = place_label(label, project, TOWARD, bounds, body=body, text_width=100)
    assert free.fits
    left, top, right, bottom = free.text_box
    assert bounds[0] <= left and right <= bounds[2] and bounds[1] <= top and bottom <= bounds[3]
    crowded = place_label(label, project, TOWARD, bounds, body=body, text_width=100, avoid=[free.text_box])
    a, b = free.text_box, crowded.text_box
    assert not (a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3])


def test_a_face_toward_the_viewer_is_marked_end_on(cuts):
    cut = cuts["receiving_timber"]
    timber = cut.timber
    facing = max(TimberLongFace, key=lambda f: np.array(timber.get_face_direction_global(f), dtype=float).ravel() @ TOWARD)
    label = FeatureLabel(nominal_face_feature(timber, facing), "toward")
    placed = place_label(label, project, TOWARD, (0, 0, 1000, 1000), body=cut.render_timber_with_cuts_csg_local())
    assert placed.end_on == 1 and not placed.hidden
