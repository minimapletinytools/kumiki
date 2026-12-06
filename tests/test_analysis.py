"""An Analysis keeps what is worked out about objects, for whoever passes it down."""

import pytest

from kumiki import Analysis, CutTimber, Frame
from kumiki.csg.analysis import kept
from kumiki.csg.edges_on_csg import convex_hull
from kumiki.csg.feature_paths import features_by_name, node_positions
from tests.testing_shavings import create_standard_vertical_timber


@pytest.fixture
def cut():
    return CutTimber(create_standard_vertical_timber(), cuts=[])


def test_a_value_is_worked_out_once_per_object_and_name():
    analysis, made = Analysis(), []
    one, other = [1], [1]

    def work_out(thing, name):
        return analysis.kept(name, thing, lambda: made.append((id(thing), name)) or object())

    assert work_out(one, "a") is work_out(one, "a")
    assert work_out(one, "a") is not work_out(one, "b")
    assert work_out(one, "a") is not work_out(other, "a")
    assert len(made) == 3


def test_without_an_analysis_it_is_worked_out_each_time():
    made = []
    for _ in range(2):
        kept(None, "a", made, lambda: made.append(1))
    assert made == [1, 1]


def test_it_keeps_its_objects_alive_so_an_id_is_never_another_objects():
    import gc
    import weakref

    class Thing:
        pass

    analysis, thing = Analysis(), Thing()
    alive = weakref.ref(thing)
    analysis.kept("a", thing, lambda: 1)
    del thing
    gc.collect()
    assert alive() is not None
    del analysis
    gc.collect()
    assert alive() is None


def test_nothing_is_left_on_the_objects_themselves(cut):
    root = cut.render_timber_with_cuts_csg_local()
    before = (dict(vars(root)), dict(vars(cut)))
    analysis = Analysis()
    convex_hull(root, analysis), node_positions(root, analysis), features_by_name(root, analysis)
    cut.get_triangle_mesh_global(analysis), cut.feature("rptw.top", analysis=analysis)
    assert (dict(vars(root)), dict(vars(cut))) == before


def test_hulls_paths_and_features_by_name_are_shared_through_an_analysis(cut):
    root = cut.render_timber_with_cuts_csg_local()
    analysis = Analysis()
    for work_out in (convex_hull, node_positions, features_by_name):
        assert work_out(root, analysis) is work_out(root, analysis)
        assert work_out(root) is not work_out(root)


def test_a_feature_is_the_same_found_with_and_without_an_analysis(cut):
    analysis = Analysis()
    for name in ("rptw.top", "rptw.left"):
        assert cut.feature(name, analysis=analysis).hit.owner is cut.feature(name).hit.owner
        assert cut.feature(name, analysis=analysis).feature.name == name
    with pytest.raises(KeyError, match="did you mean 'rptw.top'"):
        cut.feature("rptw.tip", analysis=analysis)


def test_a_frames_timbers_are_looked_up_the_same_with_and_without_an_analysis(cut):
    frame, analysis = Frame(cut_timbers=[cut]), Analysis()
    stranger = create_standard_vertical_timber()
    assert frame.cut_timber_of(cut.timber, analysis) is frame.cut_timber_of(cut.timber) is cut
    assert frame.cut_timber_of(stranger, analysis) is frame.cut_timber_of(stranger) is None
    path = frame.resolved_timber_path_of(cut.timber, analysis)
    assert path == frame.resolved_timber_path_of(cut.timber) and path is not None
    assert frame.cut_timber_at(path, analysis) is frame.cut_timber_at(path) is cut


def test_a_finishing_routine_is_handed_an_analysis(cut):
    seen = []
    Frame(cut_timbers=[cut]).with_finishing(lambda finishing: seen.append(finishing.analysis)).finish()
    assert isinstance(seen[0], Analysis)
