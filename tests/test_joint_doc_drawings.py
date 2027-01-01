from dataclasses import replace
from math import radians

import pytest

from kumiki import Measure, TimberLongFace, create_v2, mm
from kumiki.example_shavings import (
    create_canonical_example_butt_joint_timbers, create_canonical_example_right_angle_corner_joint_timbers,
    create_canonical_example_splice_joint_timbers,
)
from kumiki.joints.workshop.butt import cut_dropin_dovetail_butt_joint_on_face_aligned_timbers
from kumiki.joints.workshop.splice import (
    SpliceLapStubTenonParameters,
    cut_lapped_gooseneck_joint_on_aligned_timbers, cut_rebated_oblique_and_dadoed_scarf_joint_on_parallel_and_face_aligned_timbers,
)
from kumiki.joints.workshop.corner import cut_tongue_and_fork_corner_joint_on_plane_aligned_timbers
from kumiki.joints.workshop.mixed import cut_mortise_and_tenon_joint
from patterns.basic_joints_patterns import example_basic_mortise_and_tenon_joint, example_basic_tongue_and_fork_joint
from tools.render_joint_docs import dovetail, gooseneck, mortise_and_tenon, scarf, tongue_and_fork


@pytest.fixture
def values(monkeypatch):
    values = {}
    format_label = Measure.format_label

    def capture(measure, value):
        values[measure.label] = value
        return format_label(measure, value)

    monkeypatch.setattr(Measure, 'format_label', capture)
    return values


def test_tenon_dimensions_measure_their_own_arguments(values):
    arrangement = create_canonical_example_butt_joint_timbers()
    face = TimberLongFace.FRONT
    joint = cut_mortise_and_tenon_joint(
        arrangement,
        set_mortise_shoulder_parallel_to_face=face,
        mortise_shoulder_distance_from_centerline_or_centerplane=arrangement.receiving_timber.get_size_in_face_normal_axis(face) / 2,
        tenon_size=create_v2(mm(24), mm(73)),
        tenon_length=mm(49),
        mortise_depth=mm(61),
        tenon_position=create_v2(mm(-17), mm(11)),
    )
    tenon, mortise, end, plan = mortise_and_tenon(joint).findall('svg')
    assert values == {'tenon_size[0]': '24mm', 'tenon_size[1]': '73mm',
                      'tenon_length': '49mm', 'mortise_depth': '61mm',
                      'tenon_position[0]': '17mm', 'tenon_position[1]': '11mm',
                      'mortise_shoulder_distance_from_centerline_or_centerplane': '63.5mm'}
    assert {node.text for view in (tenon, mortise, end, plan)
            for node in view.findall('g/text')} == set(values)
    assert end.find(".//g[@class='xray-edges']") is None
    assert plan.find(".//g[@class='xray-edges']") is not None
    assert tenon.find(".//g[@class='xray-edges']") is None
    assert mortise.find(".//g[@class='xray-edges']/path[@data-feature='mortise_front']") is not None


def test_centered_basic_pattern_omits_zero_offsets_clearance_and_absent_peg():
    root = mortise_and_tenon(example_basic_mortise_and_tenon_joint())
    assert {node.text for view in root.findall('svg') for node in view.findall('g/text')} == {
        'tenon_size[0]', 'tenon_size[1]', 'tenon_length', 'mortise_depth', 'mortise_shoulder_distance_from_centerline_or_centerplane',
    }


def test_corner_keeps_both_members_opaque_and_labels_only():
    drawing = tongue_and_fork(example_basic_tongue_and_fork_joint())
    assert drawing.find(".//g[@class='xray-edges']") is None
    assert {node.text for view in drawing.findall('svg') for node in view.iter('text')} == {
        'tongue_thickness', '(stock thickness − tongue_thickness) / 2',
    }


def test_fork_formula_rejects_an_offset_tongue():
    joint = cut_tongue_and_fork_corner_joint_on_plane_aligned_timbers(
        create_canonical_example_right_angle_corner_joint_timbers(),
        tongue_thickness=mm(22), tongue_position=mm(8),
    )
    with pytest.raises(ValueError, match="centered fork slot"):
        tongue_and_fork(joint)


def test_dovetail_dimensions_measure_the_flare_and_the_housed_shoulder(values):
    joint = cut_dropin_dovetail_butt_joint_on_face_aligned_timbers(
        create_canonical_example_butt_joint_timbers(), dovetail_length=mm(49), dovetail_small_width=mm(59),
        dovetail_angle=radians(12), dovetail_depth=mm(33), receiving_timber_shoulder_inset=mm(15),
    )
    root = dovetail(joint)
    assert values == {'dovetail_length': '49mm', 'dovetail_small_width': '59mm', 'dovetail_angle': '12deg',
                      'dovetail_depth': '33mm', 'receiving_timber_shoulder_inset': '15mm'}
    assert {t.text for view in root.findall('svg') for t in view.findall("g[@class='dimension']/text")} == set(values)
    assert root.find(".//g[@class='xray-edges']") is None


def test_gooseneck_dimensions_distinguish_neck_head_and_socket(values):
    arr = create_canonical_example_splice_joint_timbers()
    joint = cut_lapped_gooseneck_joint_on_aligned_timbers(
        replace(arr, timber1=arr.timber2, timber2=arr.timber1, timber1_end=arr.timber2_end, timber2_end=arr.timber1_end),
        gooseneck_length=mm(211), gooseneck_small_width=mm(27), gooseneck_large_width=mm(62),
        gooseneck_head_length=mm(54), gooseneck_depth=mm(41),
    )
    gooseneck(joint)
    assert values == {'gooseneck_length': '211mm', 'gooseneck_small_width': '27mm', 'gooseneck_large_width': '62mm',
                      'gooseneck_head_length': '54mm', 'gooseneck_depth': '41mm'}


def test_scarf_dimensions_distinguish_the_rebate_dado_and_stub(values):
    arr = create_canonical_example_splice_joint_timbers()
    joint = cut_rebated_oblique_and_dadoed_scarf_joint_on_parallel_and_face_aligned_timbers(
        replace(arr, front_face_on_timber1=TimberLongFace.FRONT), scarf_length=mm(330), rebated_shoulder_depth=mm(14),
        dado_depth=mm(22), stub_tenons=SpliceLapStubTenonParameters.single_stub_tenon(mm(35)),
    )
    scarf(joint)
    assert values == {'scarf_length': '330mm', 'rebated_shoulder_depth': '14mm',
                      'dado_depth': '22mm', 'dado_height': '14.01mm', 'stub_tenons': '35mm'}


def test_published_drawings_cover_the_reviewed_patterns():
    import ast
    from pathlib import Path
    from xml.etree import ElementTree
    from patterns import basic_joints_patterns
    from tools.joint_doc_patterns import CATALOG
    from tools.render_joint_docs import OUT

    pilots = {
        'example_basic_mortise_and_tenon_joint': 'mortise-and-tenon',
        'example_basic_tongue_and_fork_joint': 'tongue-and-fork',
        'example_basic_round_mortise_and_tenon_joint': 'round-tenon',
        'example_basic_lapped_gooseneck_joint': 'lapped-gooseneck',
        'example_basic_lapped_dovetail_joint': 'lapped-dovetail',
        'example_basic_half_blind_tenoned_dadoed_rabbeted_scarf_joint': 'kanawa-tsugi',
        'example_basic_dropin_dovetail_butt_joint': 'drop-in-dovetail',
        'example_basic_blind_housed_dovetail_joint': 'yose-ari',
        'example_basic_blind_dadoed_and_rebated_scarf_joint': 'kakushi-kanawa-tsugi',
        'example_basic_L_shaped_dadoed_and_rebated_scarf_joint': 'hakosen-tsugi',
        'example_basic_stub_tenoned_scarf_joint': 'daimochi-tsugi',
        'example_basic_four_face_oblique_scarf_joint': 'shiho-isuka-tsugi',
        'example_basic_double_faced_halved_oblique_scarf_joint': 'isuka-tsugi',
        'example_basic_four_sided_gooseneck_splice_joint': 'shiho-kama-tsugi',
        'example_basic_four_sided_dovetail_splice_joint': 'shiho-ari-tsugi',
        'example_basic_plus_shaped_stub_mortise_and_tenon_splice_joint': 'mechigai-tsugi',
        'example_basic_x_shaped_dadoed_scarf_joint': 'kai-no-kuchi-tsugi',
        'example_basic_diagonal_gooseneck_splice_joint': 'sumi-niho-kama-tsugi',
    }
    definitions = ast.parse(Path(basic_joints_patterns.__file__).read_text())
    basic = {fn.name for fn in definitions.body if isinstance(fn, ast.FunctionDef)
             and any(isinstance(d, ast.Call) and ast.unparse(d.func) == 'pattern' for d in fn.decorator_list)}
    # The lapped dovetail without its stub tenon shares the stub-tenoned one's drawing, the hako kakushi
    # tsugi the blind dadoed and rebated scarf's, and the L-shaped scarf on oblong timbers the square one's.
    # The angled tenons have no drawing: the square ones show the same arguments. The X-shaped notch takes none.
    omitted = {'basic_multi_cross_lap', 'example_basic_butt_joint', 'example_basic_miter_joint_face_aligned',
               'example_basic_lapped_dovetail_joint_without_stub_tenon', 'example_basic_hako_kakushi_tsugi',
               'example_basic_L_shaped_dadoed_and_rebated_scarf_joint_on_oblong_timbers',
               'rectangular_tenon', 'round_tenon', 'example_basic_cross_lap_joint_with_X_shaped_notch'}
    assert basic - omitted == set(pilots) | {fn.__name__ for fn, *_ in CATALOG if fn.__module__ == basic_joints_patterns.__name__}
    assets = {file.stem for file in OUT.glob('*.svg')}
    assert assets == set(pilots.values()) | {slug for _, slug, *_ in CATALOG}
    ns = {'s': 'http://www.w3.org/2000/svg'}
    for _, slug, _, _, panels in CATALOG:
        root = ElementTree.parse(OUT / f'{slug}.svg')
        assert len(root.findall('s:svg', ns)) == panels, slug
        if slug not in {'angled-butt', 'butt-splice', 'profiled-end'}:
            assert root.findall(".//s:g[@class='dimension']/s:text", ns), slug
    assert 'peg' not in (OUT / 'mortise-and-tenon.svg').read_text().lower()


@pytest.fixture
def measured_spans(monkeypatch):
    import numpy as np
    from tools import joint_doc_patterns

    lengths = {}
    def record(view, label, ends, *args):
        lengths[label] = np.linalg.norm(ends[1] - ends[0]) * 1000
    monkeypatch.setattr(joint_doc_patterns, 'annotate', record)
    return lengths


def test_housing_dimensions_follow_independent_arguments(measured_spans):
    from kumiki.joints.workshop.butt import cut_dropin_housed_butt_joint_on_face_aligned_timbers
    from tools.joint_doc_patterns import Plate, housed

    joint = cut_dropin_housed_butt_joint_on_face_aligned_timbers(
        create_canonical_example_butt_joint_timbers(), receiving_timber_shoulder_inset=mm(18),
        housing_length=mm(54), housing_width=mm(62), housing_depth=mm(32), housing_lateral_offset=mm(7))
    housed(Plate(joint, 'Housing', 2))
    assert measured_spans == pytest.approx(dict(receiving_timber_shoulder_inset=18, housing_length=54,
                                               housing_width=62, housing_depth=32))


def test_tusk_dimensions_follow_the_exit_face(measured_spans):
    from kumiki.joints.workshop.mixed.mortise_and_tenon_joints import (
        TuskParameters, cut_practice_tusked_mortise_and_tenon_joint_on_plane_aligned_timbers,
    )
    from tools.joint_doc_patterns import Plate, tusked

    joint = cut_practice_tusked_mortise_and_tenon_joint_on_plane_aligned_timbers(
        create_canonical_example_butt_joint_timbers(), tenon_length_past_opposite_shoulder=mm(91),
        tenon_width_relative_to_joint=mm(65), tenon_height_relative_to_joint=mm(37),
        tusk_parameters=TuskParameters(tusk_thickness=mm(23), tusk_small_width=mm(29),
                                      tusk_back_stickout=mm(12), tusk_tip_stickout=mm(19)))
    tusked(Plate(joint, 'Tusk', 4))
    assert measured_spans == pytest.approx(dict(tenon_length_past_opposite_shoulder=91,
        tenon_width_relative_to_joint=65, tenon_height_relative_to_joint=37,
        tusk_thickness=23, tusk_small_width=29, tusk_tip_stickout=19))


def test_splice_lap_dimensions_follow_the_removed_depth(measured_spans):
    from kumiki.joints.workshop.splice import cut_plain_splice_lap_joint_on_aligned_timbers
    from tools.joint_doc_patterns import Plate, splice_lap

    joint = cut_plain_splice_lap_joint_on_aligned_timbers(create_canonical_example_splice_joint_timbers(),
        lap_length=mm(145), lap_depth=mm(31), joint_center_relative_to_timber1_end=mm(0))
    splice_lap(Plate(joint, 'Splice', 2))
    assert measured_spans == pytest.approx(dict(lap_length=145, lap_depth=31))


def test_cross_lap_ratio_measures_the_removed_side_of_each_member(measured_spans):
    from kumiki.example_shavings import create_canonical_example_cross_joint_timbers
    from kumiki.joints.workshop.cross import cut_plain_cross_lap_joint
    from tools.joint_doc_patterns import Plate, cross_lap

    joint = cut_plain_cross_lap_joint(create_canonical_example_cross_joint_timbers(), cut_ratio=0.25)
    cross_lap(Plate(joint, 'Cross lap', 2))
    assert measured_spans['overlap × cut_ratio'] == pytest.approx(25.4)
    assert measured_spans['overlap × (1 − cut_ratio)'] == pytest.approx(76.2)


def test_cross_lap_mouth_widths_measure_between_the_mouth_walls(measured_spans):
    from kumiki.example_shavings import create_canonical_example_cross_joint_timbers
    from kumiki.joints.workshop.cross import cut_cross_lap_joint
    from tools.joint_doc_patterns import Plate, mouthed_cross_lap

    joint = cut_cross_lap_joint(create_canonical_example_cross_joint_timbers(), cut_ratio=0.25,
                                timber_1_mouth_width=mm(80), timber_2_mouth_width=mm(60))
    mouthed_cross_lap(Plate(joint, 'Cross lap', 3))
    assert measured_spans == pytest.approx({'timber_1_mouth_width': 80, 'timber_2_mouth_width': 60,
                                            'overlap × cut_ratio': 25.4, 'overlap × (1 − cut_ratio)': 76.2})


def test_sliding_housing_width_lands_on_the_finished_board_edge(monkeypatch):
    import numpy as np
    from tools import joint_doc_patterns as drawings
    from kumiki.drawings.svg import DrawingSolid
    from patterns.basic_joints_patterns import sliding_dovetail

    plate = drawings.Plate(sliding_dovetail(), 'Sliding dovetail', 2)
    _, receiver = plate.cuts.values()
    edges = []
    def record(view, label, ends, *args):
        if label.startswith('dovetail_small_width +'):
            edges.append(np.asarray(ends))

    monkeypatch.setattr(drawings, 'annotate', record)
    drawings.sliding(plate)
    actual, = edges
    solid = DrawingSolid(receiver.render_timber_with_cuts_csg_local(), receiver.timber.transform)
    finished = [np.asarray([a, b]) @ solid.rotation.T + solid.origin for _, a, b in solid.lines]
    assert any(np.allclose(actual, edge) or np.allclose(actual, edge[::-1]) for edge in finished)


def test_scarf_overview_measures_to_original_timber_end(monkeypatch):
    import numpy as np
    from tools import render_joint_docs as drawings

    arrangement = replace(create_canonical_example_splice_joint_timbers(), front_face_on_timber1=TimberLongFace.FRONT)
    joint = cut_rebated_oblique_and_dadoed_scarf_joint_on_parallel_and_face_aligned_timbers(
        arrangement, scarf_length=mm(330), rebated_shoulder_depth=mm(14), dado_depth=mm(22),
        stub_tenons=SpliceLapStubTenonParameters.single_stub_tenon(mm(35)), joint_center_relative_to_timber1_end=mm(73))
    anchors = []
    def record(view, label, ends, *args):
        if label == 'joint_center_relative_to_timber1_end':
            anchors.append(ends)

    monkeypatch.setattr(drawings, 'annotate', record)
    root = drawings.scarf(joint)
    (end, center), = anchors
    timber = arrangement.timber1
    axis = drawings.as_ndarray(timber.get_length_direction_global())
    assert np.dot(end - drawings.as_ndarray(timber.get_bottom_position_global()), axis) == pytest.approx(float(timber.length))
    assert np.dot(end - center, axis) == pytest.approx(float(mm(73)))
    assert root.findall('svg')[-1].get('width') == str(2 * drawings.WIDTH)


def test_a_round_timbers_own_surface_is_drawn_as_stock():
    """Only the faces of a notch in a round timber are cut faces; its bark and ends are stock."""
    from kumiki import Transform, create_v3
    from kumiki.csg.cutcsg import Cylinder, Difference, RectangularPrism
    from kumiki.drawings import svg as S
    from tools.joint_style import _faces

    post = Cylinder(axis_direction=create_v3(0, 0, 1), radius=1, start_distance=0, end_distance=10)
    notch = RectangularPrism(size=create_v2(4, 4), transform=Transform(position=create_v3(2.5, 0, 0), orientation=Transform.identity().orientation),
                             start_distance=4, end_distance=6)
    view = S._Viewport(dict(center=[0, 0, 5], right=(0, 1, 0), up=(0, 0, 1), width=12, height=12), 100, 100)

    def cut_and_stock(root):
        [(_, faces)] = _faces({'post': S.DrawingSolid(root, Transform.identity())}, view)
        return sum(cut for _, _, cut in faces), sum(not cut for _, _, cut in faces)

    assert cut_and_stock(post)[0] == 0
    cut, stock = cut_and_stock(Difference(post, [notch]))
    assert cut and stock
