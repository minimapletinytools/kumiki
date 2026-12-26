"""The timber frame shed's hand-placed drawings, as the viewer gets them: every dimension drawable."""

import contextlib
import importlib.util
import io
import sys
from pathlib import Path

import pytest
from tests.module_isolation import restore_modules
from kumiki_designs import EXAMPLES as DESIGNS

ROOT = Path(__file__).resolve().parent.parent


def _load_runner():
    spec = importlib.util.spec_from_file_location("kigumi_runner_shed", ROOT / "kigumi" / "runner.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules["kigumi_runner_shed"] = module
    spec.loader.exec_module(module)
    return module


runner = _load_runner()


@pytest.fixture(scope="module")
def drawings():
    """The shed's drawings, serialized and resolved as the viewer gets them."""
    saved_modules = dict(sys.modules)
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        slot = runner.load_slot_state(str(DESIGNS / "structures" / "12x16_shed.py"))
        # The drawings come from a finishing routine, after the frame is shown.
        assert slot.frame.drawings == ()
        slot.frame = slot.frame.finish()
        state = runner.RunnerState(slots={"main": slot}, active_slot="main")
        runner.build_real_geometry(state, slot)
        yield runner.collect_drawings(slot.frame, None)
    restore_modules(saved_modules)


def test_the_frame_the_floor_and_one_drawing_per_distinct_piece(drawings):
    assert [drawing["name"] for drawing in drawings[:2]] == ["12x16 timber frame shed", "Mudsills and floor joists"]
    assert len(drawings) == 36


def test_every_dimension_resolves_and_settles(drawings):
    for drawing in drawings:
        measures = [measure for viewport in drawing["viewports"] for measure in viewport.get("measurements", [])]
        assert measures, drawing["name"]
        for measure in measures:
            assert not measure.get("unresolved"), (drawing["name"], measure)
            assert measure["settled"]["reason"] is None, (drawing["name"], measure["a"], measure["b"])
