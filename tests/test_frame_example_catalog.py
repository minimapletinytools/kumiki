"""Check public and hidden example discovery and the multi-frame scene's parameter groups."""

import importlib.util
import json
import warnings
from dataclasses import replace
from pathlib import Path

import pytest

from kumiki import CutTimber, Frame, RoundTimber, create_timber, create_v2, create_v3, cos, degrees, mm, sin
from kumiki.frame_decorators import module_entries

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / "patterns" / "structures"
HIDDEN = ROOT / "hidden_structures"
FRAME_FILES = sorted([
    *EXAMPLES.glob("*.py"),
    *(path for path in HIDDEN.rglob("*.py") if path.name != "relief_example_patterns.py"),
])


@pytest.mark.parametrize("path", FRAME_FILES, ids=lambda p: p.stem)
def test_examples_have_explicit_buildable_entries_without_warnings(path):
    spec = importlib.util.spec_from_file_location("example_catalog_" + path.stem, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    entries = module_entries(module)
    assert not entries.rejected
    assert entries.frames
    for entry in entries.frames:
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            frame = entry.function()
        assert isinstance(frame, Frame)
        assert frame.cut_timbers


def test_packaged_catalog_promotes_multiple_frames_and_excludes_development_examples():
    index = json.loads((ROOT / "kumiki" / "_pattern_index.json").read_text())
    paths = index["entries"]
    assert "patterns/structures/multiple_frames.py" in paths
    assert not any("onlypoop" in path or "hidden_structures" in path for path in paths)
    entry = paths["patterns/structures/multiple_frames.py"]
    assert len(entry["frames"]) == 4


@pytest.mark.parametrize("pairs,rise", [(3, mm(500)), (5, mm(900)), (9, mm(1500))])
def test_pavilion_roof_controls_change_members_and_ridge_height(pairs, rise):
    from patterns.structures.multiple_frames import PAVILION, pavilion

    frame = pavilion(replace(PAVILION, values={"rafter_pairs": pairs, "roof_rise": rise}))
    rafters = [cut for cut in frame.cut_timbers if "_rafter_" in cut.timber.ticket.path]
    assert len(rafters) == 2 * pairs
    ridge = next(cut.timber for cut in frame.cut_timbers if cut.timber.ticket.path == "roof/ridge")
    assert float(ridge.get_bottom_position_global()[2]) == pytest.approx(2.2 + float(rise))
    assert len(frame.cut_timbers) == 11 + 2 * pairs


def test_scene_shares_model_parameters_and_keeps_pavilion_parameters_separate():
    from patterns.structures.multiple_frames import MODELS, cottage, tower, shed, pavilion

    models = [build() for build in (cottage, tower, shed)]
    assert all(frame.kiwari is not None and frame.kiwari.origin is MODELS for frame in models)
    structure = pavilion()
    assert structure.kiwari is not None and structure.kiwari.origin is not MODELS


@pytest.mark.parametrize("bays", [6, 7, 8])
@pytest.mark.parametrize("shape", ["ROUND", "SQUARE"])
def test_da_vinci_bridge_weaves_two_bay_beam_groups_over_its_crossbars(bays, shape):
    from patterns.structures.davinci_bridge import DAVINCI_BRIDGE, TimberShape, davinci_bridge

    frame = davinci_bridge(replace(DAVINCI_BRIDGE, values={"bays": bays, "timber_shape": TimberShape[shape]}))
    paths = [cut.timber.ticket.path for cut in frame.cut_timbers]
    assert sum(path.startswith("crossbar") for path in paths) == bays + 1
    # Three beams on each side of the middle in every group.
    assert sum(path.startswith("beam") for path in paths) == 6 * (bays - 1)
    assert all(isinstance(cut.timber, RoundTimber) == (shape == "ROUND") for cut in frame.cut_timbers)
    # Each beam is notched where it crosses three crossbars.
    assert len(frame.source_joints) == 3 * 6 * (bays - 1)
    assert {joint.ticket.joint_type for joint in frame.source_joints} == {
        "saddle_notch" if shape == "ROUND" else "cross_lap"}


def test_da_vinci_bridge_is_three_times_as_wide_as_one_pair_per_group():
    from patterns.structures.davinci_bridge import DAVINCI_BRIDGE, davinci_bridge

    def crossbar_length(frame):
        return next(cut.timber.length for cut in frame.cut_timbers if cut.timber.ticket.path == "crossbar 0")

    wide, narrow = davinci_bridge(), davinci_bridge(replace(DAVINCI_BRIDGE, values={"beams_per_side": 1}))
    assert len(narrow.cut_timbers) == 7 + 2 * 5
    assert 2.8 < float(crossbar_length(wide) / crossbar_length(narrow)) < 3


def test_da_vinci_bridge_saddle_notches_cradle_each_log_in_the_other():
    from patterns.structures.davinci_bridge import _cut_saddle_notch_custom_joint

    # A crossbar along y at the origin; a beam crossing 120 mm above it, sloping 20 degrees in xz.
    # Both are 150 mm logs, so they overlap by 30 mm, split 15 mm into each.
    tilt = degrees(20)
    along = create_v3(cos(tilt), 0, sin(tilt))
    up = create_v3(-sin(tilt), 0, cos(tilt))

    def log(length, bottom, direction, width):
        timber = create_timber(length=length, size=create_v2(mm(150), mm(150)), bottom_position=bottom,
                               length_direction=direction, width_direction=width)
        return RoundTimber.from_perfect_timber_within(timber, diameter=mm(150))

    crossbar = log(mm(800), create_v3(0, mm(-400), 0), create_v3(0, 1, 0), create_v3(0, 0, 1))
    beam = log(mm(2000), up * mm(120) - along * mm(300), along, create_v3(0, 1, 0))
    joint = _cut_saddle_notch_custom_joint(crossbar, beam)

    def contains(cutting, point):
        csg = CutTimber(cutting.timber, cuts=[cutting]).render_timber_with_cuts_csg_local()
        return csg.contains_point(cutting.timber.transform.global_to_local(point))

    cut_crossbar, cut_beam = joint.cuttings["timberA"], joint.cuttings["timberB"]
    across = create_v3(0, 1, 0)
    # The plane is 60 mm up the line between the centerlines: the crossbar keeps the wood below it and
    # the beam the wood above.
    assert contains(cut_crossbar, up * mm(55)) and not contains(cut_crossbar, up * mm(65))
    assert contains(cut_beam, up * mm(65)) and not contains(cut_beam, up * mm(55))
    # The crossbar's notch is as wide as the beam is round: 45 mm either side at the plane, wider
    # higher up, and its top is whole past that.
    assert not contains(cut_crossbar, up * mm(70) + across * mm(50))
    assert contains(cut_crossbar, up * mm(62) + across * mm(50))
    assert contains(cut_crossbar, up * mm(70) + across * mm(60))
    assert joint.cuttings["timberA"].assembly_freedom is not None


def test_da_vinci_bridge_names_the_bays_that_fit_when_the_notches_would_not():
    from patterns.structures.davinci_bridge import DAVINCI_BRIDGE, davinci_bridge

    with pytest.raises(ValueError, match="Use 6 to 8 bays"):
        davinci_bridge(replace(DAVINCI_BRIDGE, values={"bays": 4}))
