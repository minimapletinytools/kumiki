"""Tests of what an Analysis keeps for picking: declared features for the frame, point tests for one pick."""

import pytest

from kumiki.csg.analysis import Analysis
from kumiki.csg.cutcsg import FeatureTestTolerances, csg_children, declared_features, on_boundary
from kumiki.csg.feature_extent import extents_of
from kumiki.rule import create_v3, scalar
from kumiki.viewer import picking
from kumiki.viewer.rule_at_home import Float3
from tests.test_wedged_mortise_picking import _JOINTS, _pattern

TOLERANCES = FeatureTestTolerances(face=5e-4, edge=0.006, point=0.01)


@pytest.fixture(scope="module")
def cut():
    """Return a cut timber with a mortise, a peg hole and several labelled cuts."""
    from kumiki.timber import Frame

    frame = Frame.from_joints([_pattern(*_JOINTS["through"])()])
    return next(one for one in frame.cut_timbers if one.timber.ticket.path == "receiving_timber")


def _pick(cut, analysis, along=0.0):
    root = cut.render_timber_with_cuts_csg_local()
    at = Float3(float(cut.timber.size[0]) / 2, 0.0, float(cut.timber.length) / 2 + along)
    ray = (at + Float3(1.0, 0.0, 0.0), Float3(-1.0, 0.0, 0.0))
    return picking.candidates_under_pointer(root, at, TOLERANCES, ray, cut.timber, analysis=analysis)


def _kept(analysis):
    """Return how many values each field of `analysis` keeps, and how many feature places in all."""
    counts = {name: len(kept._by_id) for name, kept in vars(analysis).items() if hasattr(kept, "_by_id")}
    places = sum(len(by_feature._by_id) for _node, by_feature in analysis.located_features._by_id.values())
    return counts, places


def test_the_same_pick_again_keeps_nothing_more(cut):
    analysis = Analysis()
    first = _pick(cut, analysis.for_one_pick())
    kept = _kept(analysis)
    assert kept[1] > 0
    second = _pick(cut, analysis.for_one_pick())
    assert _kept(analysis) == kept
    assert [one.hit.name for one in first] == [one.hit.name for one in second]


def test_a_pick_finds_the_same_with_what_earlier_ones_kept(cut):
    kept = Analysis()
    for along in (-0.05, -0.02, 0.0, 0.03, 0.1):
        with_kept = [(one.hit.name, one.place, one.score) for one in _pick(cut, kept.for_one_pick(), along)]
        assert with_kept == [(one.hit.name, one.place, one.score) for one in _pick(cut, None, along)]


def test_a_picks_point_tests_are_dropped_with_it(cut):
    analysis = Analysis()
    pick = analysis.for_one_pick()
    _pick(cut, pick)
    assert pick.point_tests and analysis.point_tests is None
    # The extents are kept for the frame, so they must not hold on to the pick.
    extents = extents_of(cut.render_timber_with_cuts_csg_local(), cut.timber, analysis=pick)
    assert extents.analysis is analysis


def test_a_node_lists_its_features_once(cut):
    analysis = Analysis()
    nodes = [cut.render_timber_with_cuts_csg_local()]
    while nodes:
        node = nodes.pop()
        nodes += csg_children(node)
        assert declared_features(node, analysis) is declared_features(node, analysis.for_one_pick())
        assert declared_features(node, analysis) == node.get_declared_features()


def test_a_point_is_asked_about_once_a_pick(cut, monkeypatch):
    root = cut.render_timber_with_cuts_csg_local()
    asked = []
    real = type(root).is_point_on_boundary
    monkeypatch.setattr(type(root), "is_point_on_boundary",
                        lambda self, *rest: asked.append(self) or real(self, *rest))
    at = create_v3(scalar(0), scalar(0), scalar(0))
    pick = Analysis().for_one_pick()
    assert on_boundary(root, at, analysis=pick) == on_boundary(root, at, analysis=pick)
    assert len(asked) == 1
    on_boundary(root, at)
    assert len(asked) == 2
