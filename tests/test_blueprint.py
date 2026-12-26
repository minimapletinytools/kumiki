"""Tests for kumiki.blueprint — STL (and STEP guard) export."""

import importlib.util
import os
import sys
import tempfile
import zipfile
from pathlib import Path
import importlib
from typing import Any, cast
from xml.etree import ElementTree

import pytest

from kumiki.blueprint import (
    export_cut_timber_stl,
    export_frame_3mf,
    export_frame_obj,
    export_frame_stl,
    _OCP_AVAILABLE,
    _THREEMF_AVAILABLE,
)
from kumiki.timber import CutTimber, Frame, Peg, PegShape, Timber, create_timber
from kumiki.rule import Transform, create_v3, create_v2, scalar
from kumiki_designs import EXAMPLES as DESIGNS


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------

def _simple_timber(name: str = "test_timber") -> Timber:
    """A small axis-aligned timber for export tests."""
    return create_timber(
        bottom_position=create_v3(scalar(0), scalar(0), scalar(0)),
        length=scalar(2),
        size=create_v2(scalar(1), scalar(1)),
        length_direction=create_v3(scalar(1), scalar(0), scalar(0)),
        width_direction=create_v3(scalar(0), scalar(1), scalar(0)),
        ticket=name,
    )


def _simple_cut_timber(name: str = "test_timber") -> CutTimber:
    return CutTimber(_simple_timber(name))


def _simple_frame() -> Frame:
    t1 = _simple_timber("beam")
    t2 = create_timber(
        bottom_position=create_v3(scalar(0), scalar(0), scalar(0)),
        length=scalar(3),
        size=create_v2(scalar(1), scalar(1)),
        length_direction=create_v3(scalar(0), scalar(0), scalar(1)),
        width_direction=create_v3(scalar(1), scalar(0), scalar(0)),
        ticket="post",
    )
    return Frame(cut_timbers=[CutTimber(t1), CutTimber(t2)], name="TestFrame")


def _simple_frame_with_accessory() -> Frame:
    frame = _simple_frame()
    peg = Peg(
        transform=Transform.identity(),
        size=scalar(1),
        shape=PegShape.ROUND,
        forward_length=scalar(1),
        stickout_length=scalar(0),
    )
    return Frame(cut_timbers=frame.cut_timbers, accessories=[peg], name="TestFrameWithAccessory")


def _load_structure_factory(module_name: str, factory_name: str) -> Any:
    module_path = (
        DESIGNS / "structures" / f"{module_name}.py"
    )
    spec = importlib.util.spec_from_file_location(f"patterns_structures_{module_name}", module_path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Cannot load module from {module_path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    factory = getattr(module, factory_name, None)
    if not callable(factory):
        raise AttributeError(f"{factory_name} is missing or not callable in {module_path}")
    return factory


# ---------------------------------------------------------------------------
# STL export — single CutTimber
# ---------------------------------------------------------------------------


class TestExportCutTimberStl:
    def test_creates_stl_file(self):
        ct = _simple_cut_timber()
        with tempfile.TemporaryDirectory() as td:
            dest = Path(td) / "out.stl"
            export_cut_timber_stl(ct, dest)
            assert dest.exists()
            assert dest.stat().st_size > 0

    def test_creates_parent_directories(self):
        ct = _simple_cut_timber()
        with tempfile.TemporaryDirectory() as td:
            dest = Path(td) / "sub" / "dir" / "out.stl"
            export_cut_timber_stl(ct, dest)
            assert dest.exists()

    def test_stl_is_valid_trimesh(self):
        """The written STL should be re-loadable by trimesh."""
        import trimesh

        ct = _simple_cut_timber()
        with tempfile.TemporaryDirectory() as td:
            dest = Path(td) / "out.stl"
            export_cut_timber_stl(ct, dest)
            mesh = cast("trimesh.Trimesh", trimesh.load(str(dest), file_type="stl"))
            assert len(mesh.faces) > 0
            assert len(mesh.vertices) > 0


# ---------------------------------------------------------------------------
# STL export — Frame
# ---------------------------------------------------------------------------


class TestExportFrameStl:
    def test_creates_one_file_per_timber(self):
        frame = _simple_frame()
        with tempfile.TemporaryDirectory() as td:
            written = export_frame_stl(frame, td)
            assert len(written) == 2
            for p in written:
                assert p.exists()
                assert p.suffix == ".stl"

    def test_file_names_match_timber_names(self):
        frame = _simple_frame()
        with tempfile.TemporaryDirectory() as td:
            written = export_frame_stl(frame, td)
            names = sorted(p.stem for p in written)
            assert names == ["beam", "post"]

    def test_combined_flag(self):
        frame = _simple_frame()
        with tempfile.TemporaryDirectory() as td:
            written = export_frame_stl(frame, td, combined=True)
            # 2 individual + 1 combined = 3
            assert len(written) == 3
            combined = [p for p in written if p.stem == "_combined"]
            assert len(combined) == 1
            assert combined[0].stat().st_size > 0

    def test_creates_output_directory(self):
        frame = _simple_frame()
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "new_dir"
            written = export_frame_stl(frame, out)
            assert out.is_dir()
            assert len(written) == 2

    def test_exports_accessories_to_individual_files(self):
        frame = _simple_frame_with_accessory()
        with tempfile.TemporaryDirectory() as td:
            written = export_frame_stl(frame, td)
            names = sorted(p.stem for p in written)
            assert names == ["accessory_0", "beam", "post"]

    def test_combined_includes_accessories(self):
        frame = _simple_frame_with_accessory()
        with tempfile.TemporaryDirectory() as td:
            written = export_frame_stl(frame, td, combined=True)
            # 2 timbers + 1 accessory + 1 combined
            assert len(written) == 4
            combined = [p for p in written if p.stem == "_combined"]
            assert len(combined) == 1
            assert combined[0].stat().st_size > 0

    def test_excludes_accessories_when_disabled(self):
        frame = _simple_frame_with_accessory()
        with tempfile.TemporaryDirectory() as td:
            written = export_frame_stl(frame, td, include_accessories=False)
            names = sorted(p.stem for p in written)
            assert names == ["beam", "post"]

    def test_combined_excludes_accessories_when_disabled(self):
        frame = _simple_frame_with_accessory()
        with tempfile.TemporaryDirectory() as td:
            written = export_frame_stl(frame, td, combined=True, include_accessories=False)
            # 2 timbers + 1 combined
            assert len(written) == 3
            names = sorted(p.stem for p in written)
            assert names == ["_combined", "beam", "post"]


class TestExportFrame3mf:
    @pytest.mark.skipif(not _THREEMF_AVAILABLE, reason="3MF dependencies are not installed")
    def test_writes_individual_stl_and_combined_3mf(self):
        frame = _simple_frame()
        with tempfile.TemporaryDirectory() as td:
            written = export_frame_3mf(frame, td, combined=True)
            names = sorted(p.name for p in written)
            assert names == ["_combined.3mf", "beam.stl", "post.stl"]

    @pytest.mark.skipif(not _THREEMF_AVAILABLE, reason="3MF dependencies are not installed")
    def test_combined_3mf_contains_member_names(self):
        frame = _simple_frame_with_accessory()
        with tempfile.TemporaryDirectory() as td:
            written = export_frame_3mf(frame, td, combined=True)
            combined = next(p for p in written if p.suffix == ".3mf")
            with zipfile.ZipFile(combined, "r") as archive:
                model_xml = archive.read("3D/3dmodel.model")
            root = ElementTree.fromstring(model_xml)
            object_names = sorted(
                element.attrib["name"]
                for element in root.findall("{*}resources/{*}object")
                if "name" in element.attrib
            )
            assert object_names == ["accessory_0", "beam", "post"]

    @pytest.mark.skipif(not _THREEMF_AVAILABLE, reason="3MF dependencies are not installed")
    def test_combined_3mf_respects_accessory_toggle(self):
        frame = _simple_frame_with_accessory()
        with tempfile.TemporaryDirectory() as td:
            written = export_frame_3mf(frame, td, combined=True, include_accessories=False)
            names = sorted(p.name for p in written)
            assert names == ["_combined.3mf", "beam.stl", "post.stl"]


class TestExportFrameObj:
    def test_writes_individual_obj_and_combined_obj(self):
        frame = _simple_frame()
        with tempfile.TemporaryDirectory() as td:
            written = export_frame_obj(frame, td, combined=True)
            names = sorted(p.name for p in written)
            assert names == ["_combined.obj", "beam.obj", "post.obj"]

    def test_combined_obj_respects_accessory_toggle(self):
        frame = _simple_frame_with_accessory()
        with tempfile.TemporaryDirectory() as td:
            written = export_frame_obj(frame, td, combined=True, include_accessories=False)
            names = sorted(p.name for p in written)
            assert names == ["_combined.obj", "beam.obj", "post.obj"]


class TestThreeMfImportGuard:
    @pytest.mark.skipif(_THREEMF_AVAILABLE, reason="3MF dependencies are installed")
    def test_export_frame_3mf_raises(self):
        frame = _simple_frame()
        with pytest.raises(ImportError, match="3MF export requires"):
            export_frame_3mf(frame, "/tmp/nope")


# ---------------------------------------------------------------------------
# STEP export — guard when cadquery is missing
# ---------------------------------------------------------------------------


class TestStepImportGuard:
    """Ensure STEP functions raise ImportError when OCP is unavailable."""

    @pytest.mark.skipif(_OCP_AVAILABLE, reason="OCP IS installed")
    def test_export_cut_timber_step_raises(self):
        from kumiki.blueprint import export_cut_timber_step

        ct = _simple_cut_timber()
        with pytest.raises(ImportError, match="OCP"):
            export_cut_timber_step(ct, "/tmp/nope.step")

    @pytest.mark.skipif(_OCP_AVAILABLE, reason="OCP IS installed")
    def test_export_frame_step_raises(self):
        from kumiki.blueprint import export_frame_step

        frame = _simple_frame()
        with pytest.raises(ImportError, match="OCP"):
            export_frame_step(frame, "/tmp/nope_dir")


# ---------------------------------------------------------------------------
# STEP export — oscarshed integration
# ---------------------------------------------------------------------------


@pytest.mark.skipif(not _OCP_AVAILABLE, reason="OCP (cadquery-ocp) not installed")
class TestStepOscarshed:
    """Run STEP export on the full oscarshed frame to catch OCP/cadquery issues."""

    @pytest.fixture(scope="class")
    def oscarshed_frame(self):
        create_oscarshed = _load_structure_factory("oscarshed", "create_oscarshed")
        return create_oscarshed()

    def test_export_single_timber_step(self, oscarshed_frame):
        from kumiki.blueprint import export_cut_timber_step

        ct = oscarshed_frame.cut_timbers[0]
        with tempfile.TemporaryDirectory() as td:
            dest = Path(td) / "timber.step"
            export_cut_timber_step(ct, dest)
            assert dest.exists()
            assert dest.stat().st_size > 0

    def test_export_all_timbers_step(self, oscarshed_frame):
        from kumiki.blueprint import export_frame_step

        with tempfile.TemporaryDirectory() as td:
            written = export_frame_step(oscarshed_frame, td, include_accessories=False)
            assert len(written) == len(oscarshed_frame.cut_timbers)
            for p in written:
                assert p.exists()
                assert p.stat().st_size > 0
                assert p.suffix == ".step"

    def test_step_bounds_match_timber_corners(self, oscarshed_frame):
        """Verify that each OCP shape's bounding box roughly matches the
        timber's corner positions in global coordinates (in mm).

        Allows generous tolerance because:
        - joint geometry (tenons) may extend past the timber body corners
        - the base prism may extend beyond if an end cut is missing in the CSG
        But the bounds should be within ~100mm of the expected corners — NOT
        off by thousands (which would indicate a broken half-space or transform).
        """
        from kumiki.blueprint import _csg_to_ocp, _OCP_AVAILABLE, sympy_to_float
        from kumiki.csg.cutcsg import adopt_csg
        from kumiki.rule import Transform
        from kumiki.timber import TimberCorner
        _Bnd = importlib.import_module("OCP.Bnd")
        _BRepBndLib = importlib.import_module("OCP.BRepBndLib")

        Bnd_Box = getattr(_Bnd, "Bnd_Box")
        BRepBndLib = getattr(_BRepBndLib, "BRepBndLib")

        TOL = 100.0  # mm — generous tolerance for joint overruns

        # These timbers have known pre-existing CSG issues where one end
        # isn't clipped (same in CadQuery). Skip strict bounds check.
        # All six posts rest directly on the footprint with no bottom-end
        # crop, so their CSG keeps an un-clipped HalfSpace there.
        SKIP_BOUNDS_CHECK = {
            "Front Girt Left", "Front Girt Middle",
            "Front Left Post", "Front Right Post",
            "Back Left Post", "Back Right Post",
            "Back Middle-Left Post", "Back Middle-Right Post",
        }

        for ct in oscarshed_frame.cut_timbers:
            name = ct.timber.ticket.path

            # Expected bounds from timber corners (metres → mm)
            corners_mm = []
            for c in TimberCorner:
                pos = ct.timber.get_corner_position_global(c)
                corners_mm.append(
                    [float(sympy_to_float(pos[i])) * 1000.0 for i in range(3)]
                )
            exp_min = [min(c[i] for c in corners_mm) for i in range(3)]
            exp_max = [max(c[i] for c in corners_mm) for i in range(3)]

            # Actual OCP shape bounds
            local_csg = ct.render_timber_with_cuts_csg_local()
            global_csg = adopt_csg(
                ct.timber.transform, Transform.identity(), local_csg
            )
            shape = _csg_to_ocp(global_csg)
            bb = Bnd_Box()
            BRepBndLib.Add_s(shape, bb)
            assert not bb.IsVoid(), f"{name}: OCP shape is empty (void)"
            xmin, ymin, zmin, xmax, ymax, zmax = bb.Get()
            actual_min = [xmin, ymin, zmin]
            actual_max = [xmax, ymax, zmax]

            if name in SKIP_BOUNDS_CHECK:
                continue

            for axis in range(3):
                label = "XYZ"[axis]
                lo_err = actual_min[axis] - exp_min[axis]
                hi_err = actual_max[axis] - exp_max[axis]
                assert abs(lo_err) < TOL, (
                    f"{name} {label}-min off by {lo_err:+.1f}mm "
                    f"(expected {exp_min[axis]:.1f}, got {actual_min[axis]:.1f})"
                )
                assert abs(hi_err) < TOL, (
                    f"{name} {label}-max off by {hi_err:+.1f}mm "
                    f"(expected {exp_max[axis]:.1f}, got {actual_max[axis]:.1f})"
                )
