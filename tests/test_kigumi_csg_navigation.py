"""
Tests for kigumi's CSG tree navigation (kigumi/runner.py).

These cover the runner's point-based CSG picking: given a point on a cut
timber's surface, it walks the CSG tree and reports which labeled node and
which named face the point belongs to.

Regression context: kigumi navigated the tree by reading ``csg.tag``, but
kumiki renamed that field to ``csg.label``. Because the reads went through
``getattr(csg, "tag", None)`` the breakage was silent -- every path came back
empty, ctrl+click drilling became a no-op, and the CSG tree panel collected
nothing. ``test_cutcsg_label_field_is_named_label`` exists so the next such
rename fails loudly here instead.
"""

import importlib.util
import math
import sys
import warnings
from pathlib import Path

import pytest

from kumiki.viewer import picking
from kumiki.csg.cutcsg import (
    ConvexPolygonExtrusion,
    EmptyCSG,
    CutCSG,
    CutCSGLabel,
    Cylinder,
    Difference,
    HalfSpace,
    HalfSpaceFeature,
    SimpleRectangularPrismFeature,
    PrismFace,
    RectangularPrism,
    FeatureOverride,
    prism_face_key,
    HALF_SPACE_PLANE,
)
from kumiki.example_shavings import create_canonical_example_butt_joint_timbers
from kumiki.joints.workshop.mixed import (
    cut_mortise_and_tenon_joint_on_face_aligned_timbers,
)
from kumiki.joints.workshop.shavings.build_a_butt import SimplePegParameters
from kumiki.rule import Matrix, Transform, create_v3, inches, scalar
from kumiki.timber import Frame, PegShape
from kumiki.csg.triangles import triangulate_cutcsg

from kumiki.csg.feature_paths import find_csg_by_labels, find_declared_feature, roots_for_path, timber_body_csg
from kumiki.viewer.rule_at_home import Float3
# Generous epsilon: mesh vertices come out of a boolean op, so surface points
# are only approximately on the analytic primitives. Matches the runner's own
# raycast epsilon.
PICK_EPS = 5e-4

# Where the tenon sits in a mortise-and-tenon tree: the joint's node, the waste
# removed around the tenon, then the tenon prism subtracted back out of it.
# A segment is numbered only when something shares its label -- the first is
# bare, which reads as #0. Nothing is doubled here, so every segment is plain.
TENON_PATH = ["mortise_and_tenon", "tenon_waste", "tenon"]


def _resolve_anchor(runner, frame, anchor):
    """Where one end of a measurement is, on its own."""
    placed = runner._resolve_anchor_placed(frame, anchor, None)
    return None if placed is None else placed[0]


def _load_runner():
    """Import kigumi/runner.py by path -- kigumi is not an installed package."""
    runner_path = Path(__file__).resolve().parent.parent / "kigumi" / "runner.py"
    spec = importlib.util.spec_from_file_location("kigumi_runner", runner_path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules["kigumi_runner"] = module
    spec.loader.exec_module(module)
    return module


runner = _load_runner()


@pytest.fixture(scope="module")
def mortise_and_tenon_frame():
    """A basic blind mortise and tenon on canonical 4"x4"x16" butt joint timbers."""
    arrangement = create_canonical_example_butt_joint_timbers(create_v3(0, 0, 0))
    joint = cut_mortise_and_tenon_joint_on_face_aligned_timbers(
        arrangement=arrangement,
        tenon_width_relative_to_joint=inches(3),
        tenon_height_relative_to_joint=inches(1),
        tenon_length=inches(3),
        mortise_depth=inches(7, 2),
    )
    return Frame.from_joints([joint])


@pytest.fixture(scope="module")
def pegged_mortise_and_tenon_frame():
    """The same joint, pegged with one round peg -- so there is a bore to aim down."""
    arrangement = create_canonical_example_butt_joint_timbers(create_v3(0, 0, 0))
    joint = cut_mortise_and_tenon_joint_on_face_aligned_timbers(
        arrangement=arrangement,
        tenon_width_relative_to_joint=inches(3),
        tenon_height_relative_to_joint=inches(1),
        tenon_length=inches(3),
        mortise_depth=inches(7, 2),
        peg_parameters=SimplePegParameters(
            shape=PegShape.ROUND,
            peg_positions=[(inches(1), scalar(0))],
            size=inches(1, 2),
        ),
    )
    return Frame.from_joints([joint])


def _cut_timber_by_name(frame, name):
    for cut_timber in frame.cut_timbers:
        if cut_timber.timber.ticket.path == name:
            return cut_timber
    raise AssertionError(f"no cut timber named {name!r} in frame")


def _navigate_every_surface_point(csg):
    """Run the runner's picker over every triangle centroid of *csg*.

    Returns {(path_tuple, face_label): triangle_count}.
    """
    found: dict = {}
    for triangle in triangulate_cutcsg(csg).mesh.triangles:
        centroid = [
            (triangle[0][i] + triangle[1][i] + triangle[2][i]) / 3.0 for i in range(3)
        ]
        path, _target, face_label = picking.navigate_csg_to_leaf(csg, Float3.of(centroid), PICK_EPS)
        found[(tuple(path), face_label)] = found.get((tuple(path), face_label), 0) + 1
    return found


def test_cutcsg_label_field_is_named_label():
    """kigumi navigates by CutCSG.label; fail loudly if that field is renamed.

    kigumi reads this attribute defensively (getattr with a default), so a
    rename here does not raise -- it silently degrades every CSG selection.
    """
    field_names = set(CutCSG.__dataclass_fields__)
    assert "label" in field_names, (
        "CutCSG no longer has a 'label' field. kigumi/runner.py navigates the "
        "CSG tree by reading it (_walk_labeled_csg, _resolve_csg_at_path, "
        "_navigate_csg_one_level); update those reads to match."
    )


def test_cutcsg_label_name_is_reachable_as_name():
    """The name lives at ``csg.label.name``, and kigumi reads it through a
    getattr chain -- so renaming it degrades silently too, exactly like
    renaming the field itself."""
    labeled = HalfSpace(normal=create_v3(0, 0, 1), label=CutCSGLabel("shoulder"))
    assert labeled.label.name == "shoulder"
    assert picking.label_name(labeled) == "shoulder"


def test_an_unlabeled_csg_reports_no_name():
    """NoLabel() is not None, so a naive truth test on csg.label would call
    every node labelled. kigumi must see None here."""
    unlabeled = HalfSpace(normal=create_v3(0, 0, 1))
    assert unlabeled.label == CutCSGLabel.NoLabel()
    assert picking.label_name(unlabeled) is None


class TestCSGTreeSerialization:
    """The CSG tree the viewer renders for debugging.

    It serializes the timber's *rendered* CSG -- the tree picking actually runs
    against -- rather than one cutting's negative CSG, and it keeps every node
    including untagged intermediates, since the shape of the tree is exactly
    what you need to see when the shape is what has gone wrong.
    """

    def _tree(self, frame, name):
        return runner.serialize_cut_csg_tree(_cut_timber_by_name(frame, name))["tree"]

    def _walk(self, node):
        yield node
        for child in node["children"]:
            yield from self._walk(child)

    def _by_label(self, node):
        return {n["label"]: n for n in self._walk(node) if n["label"]}

    def test_the_root_is_the_rendered_difference(self, mortise_and_tenon_frame):
        tree = self._tree(mortise_and_tenon_frame, "butt_timber")
        assert tree["kind"] == "Difference"
        assert tree["role"] is None
        roles = [child["role"] for child in tree["children"]]
        assert roles[0] == "base" and set(roles[1:]) == {"subtract"}

    def test_untagged_intermediates_are_kept(self, mortise_and_tenon_frame):
        """The old walker collected only labelled nodes, hiding the shape."""
        tree = self._tree(mortise_and_tenon_frame, "butt_timber")
        assert any(node["label"] is None for node in self._walk(tree))

    def test_labelled_nodes_carry_their_navigable_path(self, mortise_and_tenon_frame):
        tree = self._tree(mortise_and_tenon_frame, "butt_timber")
        labelled = self._by_label(tree)
        # The label people read stays bare; only the path is numbered.
        assert labelled["mortise_and_tenon"]["path"] == ["mortise_and_tenon"]
        assert labelled["tenon_waste"]["path"] == ["mortise_and_tenon", "tenon_waste"]
        assert labelled["tenon"]["path"] == TENON_PATH

    def test_features_carry_their_metadata(self, mortise_and_tenon_frame):
        tree = self._tree(mortise_and_tenon_frame, "butt_timber")
        tenon = self._by_label(tree)["tenon"]
        by_name = {f["name"]: f for f in tenon["features"]}
        assert {"tenon_right", "tenon_left", "tenon_front", "tenon_back"} <= set(by_name)
        assert by_name["tenon_right"]["type"] == "FACE"
        assert by_name["tenon_right"]["real"] is True
        # TENON: a tenon's faces are named and selectable, and pair with nothing
        # yet, so they still form no edges.
        assert by_name["tenon_right"]["group"] == "TENON"

    def test_the_timber_body_carries_its_reserved_face_names(self, mortise_and_tenon_frame):
        tree = self._tree(mortise_and_tenon_frame, "butt_timber")
        base = tree["children"][0]
        names = {f["name"] for f in base["features"]}
        assert {"rptw.right", "rptw.left", "rptw.top"} <= names
        # The four long arrises are declared alongside the faces.
        assert {"rptw.front_left", "rptw.back_right"} <= names
        # The arrises at each end are named too, so a timber's body has a name
        # for every face and every edge it has.
        assert {"rptw.bottom_right", "rptw.top_back"} <= names
        # PERFECT: a timber with no rough allowance has its rough body lying on its
        # perfect one (rptw.*). It meets a joint's shoulder plane and not itself,
        # since the arrises it used to make by meeting are named outright now.
        # And its two centerplanes, which pair with nothing.
        centerplanes = {"ptw.centerplane_left_right", "ptw.centerplane_front_back"}
        assert centerplanes <= names
        assert all(f["group"] == ("NONE" if f["name"] in centerplanes else "PERFECT") for f in base["features"])
        # Six faces, four long arrises, eight at the ends, eight corners: every
        # slot the prism offers, so none of its anonymous defaults survive the
        # override.
        assert len(base["features"]) == 26 + len(centerplanes)
        assert not [f for f in base["features"] if f["name"].startswith(
            ("cap.", "side.", "arris.", "corner."))]

    def test_joint_attribution_flows_down_the_cut(self, mortise_and_tenon_frame):
        """The body belongs to no joint; everything under a cut belongs to one."""
        tree = self._tree(mortise_and_tenon_frame, "butt_timber")
        assert tree["children"][0]["jointName"] is None  # the timber body
        cut = tree["children"][1]
        assert cut["jointName"] is not None
        assert all(node["jointName"] == cut["jointName"] for node in self._walk(cut))

    def test_cut_index_and_joint_id_flow_down_the_cut(self, mortise_and_tenon_frame):
        """The viewer joins the joint list against these, so they travel with
        jointName rather than being re-derived per node."""
        tree = self._tree(mortise_and_tenon_frame, "butt_timber")

        body = tree["children"][0]
        assert body["cutIndex"] is None and body["jointId"] is None

        cuts = [child for child in tree["children"] if child["role"] == "subtract"]
        for expected_index, cut in enumerate(cuts):
            assert cut["cutIndex"] == expected_index
            assert cut["jointId"] is not None
            # A joint id is only useful if it matches the one the layers
            # payload publishes for the same joint.
            assert all(
                node["cutIndex"] == expected_index and node["jointId"] == cut["jointId"]
                for node in self._walk(cut)
            )

    def test_joint_ids_match_the_layers_payload(self, mortise_and_tenon_frame):
        layers = runner.serialize_layers(mortise_and_tenon_frame)
        published = {str(joint["kumikiEphemeralId"]) for joint in layers["joints"]}
        tree = self._tree(mortise_and_tenon_frame, "butt_timber")
        from_tree = {
            node["jointId"] for node in self._walk(tree) if node["jointId"] is not None
        }
        assert from_tree and from_tree <= published

    def test_a_cut_without_a_joint_still_gets_an_index(self, mortise_and_tenon_frame):
        """Attribution degrades one field at a time: a hand-built CutTimber has
        no joints to name, but its cuts are still indexable."""
        from kumiki.timber import CutTimber

        jointed = _cut_timber_by_name(mortise_and_tenon_frame, "butt_timber")
        by_hand = CutTimber(jointed.timber, cuts=list(jointed.cuts))

        tree = runner.serialize_cut_csg_tree(by_hand)["tree"]
        cuts = [child for child in tree["children"] if child["role"] == "subtract"]
        assert cuts, "the hand-built timber should still have its cuts"
        for expected_index, cut in enumerate(cuts):
            assert cut["cutIndex"] == expected_index
            assert cut["jointId"] is None and cut["jointName"] is None

    def test_the_mortise_shows_up_on_the_receiving_timber(self, mortise_and_tenon_frame):
        tree = self._tree(mortise_and_tenon_frame, "receiving_timber")
        assert "mortise_hole" in self._by_label(tree)


class TestNavigateToLeaf:
    def test_tenon_faces_resolve_to_a_labeled_path(self, mortise_and_tenon_frame):
        """Points on the tenon report the tenon's path, not an empty one.

        This is the direct regression: with the tag/label mismatch every point
        returned path == [] because no child ever appeared to carry a label.
        """
        cut_timber = _cut_timber_by_name(mortise_and_tenon_frame, "butt_timber")
        found = _navigate_every_surface_point(
            cut_timber.render_timber_with_cuts_csg_local()
        )

        tenon_hits = {
            (path, face): count
            for (path, face), count in found.items()
            if path == tuple(TENON_PATH)
        }
        assert tenon_hits, (
            "no surface point resolved to the tenon; paths found were "
            f"{sorted({path for path, _ in found})}"
        )
        assert {face for _, face in tenon_hits} >= {"tenon_top", "tenon_front"}

    def test_uncut_timber_faces_resolve_to_the_body(self, mortise_and_tenon_frame):
        """Faces of the timber body report the body's path and a rough name.

        The body names itself after the timber type it came from, so a pick on
        it resolves there rather than to an empty path -- which is what makes
        the body addressable in the tree alongside the cuts.

        The rendered CSG is built from the timber's actual (as-sawn) body, so
        its faces are the ``rough.*`` set. The ``ptw.*`` set names the same six
        directions on the perfect-timber-within prism, which is a different
        solid -- keeping them distinct is what lets drawing generation tell a
        reference face from a rough one.
        """
        cut_timber = _cut_timber_by_name(mortise_and_tenon_frame, "butt_timber")
        body_path = (type(cut_timber.timber).csg_label("rough", "extended").name,)
        assert body_path == ("timber (rough, extended)",)

        found = _navigate_every_surface_point(
            cut_timber.render_timber_with_cuts_csg_local()
        )

        body_faces = {face for path, face in found if path == body_path}
        assert body_faces >= {"rptw.left", "rptw.right", "rptw.front", "rptw.back"}
        assert not any(f.startswith("ptw.") for f in body_faces)

    def test_mortise_hole_faces_resolve_to_a_labeled_path(
        self, mortise_and_tenon_frame
    ):
        cut_timber = _cut_timber_by_name(mortise_and_tenon_frame, "receiving_timber")
        found = _navigate_every_surface_point(
            cut_timber.render_timber_with_cuts_csg_local()
        )

        assert any(
            path == ("mortise_and_tenon", "mortise_hole") for path, _ in found
        ), f"paths found were {sorted({path for path, _ in found})}"


class TestResolveCSGAtPath:
    def test_round_trips_a_path_produced_by_navigation(self, mortise_and_tenon_frame):
        """A path from _navigate_csg_to_leaf resolves back to a real node."""
        cut_timber = _cut_timber_by_name(mortise_and_tenon_frame, "butt_timber")
        local_csg = cut_timber.render_timber_with_cuts_csg_local()

        resolved = picking.resolve_csg_at_path(local_csg, TENON_PATH)
        assert resolved is not local_csg
        assert resolved.label.name == "tenon"


class TestSerializeCuttingSummary:
    def test_uses_the_cutting_label_as_display_name(self, mortise_and_tenon_frame):
        """Cuttings show their authored label rather than a generic 'cut N'."""
        cut_timber = _cut_timber_by_name(mortise_and_tenon_frame, "butt_timber")
        cuts_meta = runner._serialize_cutting_summary(cut_timber)

        assert cuts_meta, "expected at least one cutting on the tenon timber"
        assert cuts_meta[0]["label"] == "mortise_and_tenon"
        assert cuts_meta[0]["displayName"] == "mortise_and_tenon"


def _timber_prism(named=True):
    """A plain 4x6x100 timber body, optionally with its faces named."""
    return RectangularPrism(
        size=Matrix([scalar(4), scalar(6)]),
        transform=Transform.identity(),
        start_distance=scalar(0),
        end_distance=scalar(100),
        feature_overrides=[FeatureOverride(prism_face_key(PrismFace.RIGHT), "rough.right")] if named else [],
    )


class TestNonPrismPrimitivesArePickable:
    """Extrusions, path extrusions and lofts used to be invisible to picking.

    kigumi carried its own float reimplementation of the point tests that only
    understood HalfSpace, RectangularPrism and Cylinder. Every other primitive
    failed the boundary test outright, so a click on (say) a dovetail cheek
    fell through to the timber body and came back labeled with a bare "face".
    The runner now calls kumiki's own CutCSG methods, which cover every
    primitive.
    """

    def test_extrusion_surface_is_on_the_boundary(self):
        """A point on a subtracted extrusion's wall registers as boundary."""
        extrusion = ConvexPolygonExtrusion(
            points=[
                Matrix([scalar(0), scalar(-1)]),
                Matrix([scalar(2), scalar(-1)]),
                Matrix([scalar(2), scalar(1)]),
                Matrix([scalar(0), scalar(1)]),
            ],
            transform=Transform.identity(),
            start_distance=scalar(10),
            end_distance=scalar(20),
            label=CutCSGLabel("dovetail_housing"),
        )
        # On the extrusion's x=2 wall, inside the timber body.
        point = [2.0, 0.0, 15.0]
        assert picking.csg_point_on_boundary(extrusion, Float3.of(point), PICK_EPS)

    def test_extrusion_cut_resolves_to_its_label_not_the_timber_body(self):
        csg = Difference(base=_timber_prism(), subtract=[
            ConvexPolygonExtrusion(
                points=[
                    Matrix([scalar(0), scalar(-1)]),
                    Matrix([scalar(2), scalar(-1)]),
                    Matrix([scalar(2), scalar(1)]),
                    Matrix([scalar(0), scalar(1)]),
                ],
                transform=Transform.identity(),
                start_distance=scalar(10),
                end_distance=scalar(20),
                label=CutCSGLabel("dovetail_housing"),
            ),
        ])
        path, target, _face = picking.navigate_csg_to_leaf(csg, Float3(2.0, 0.0, 15.0), PICK_EPS)
        assert path == ["dovetail_housing"]
        assert isinstance(target, ConvexPolygonExtrusion)

    def test_cylinder_cut_resolves_to_its_label(self):
        csg = Difference(base=_timber_prism(), subtract=[
            Cylinder(
                axis_direction=create_v3(scalar(0), scalar(1), scalar(0)),
                radius=scalar(1),
                position=create_v3(scalar(0), scalar(-5), scalar(50)),
                start_distance=scalar(0),
                end_distance=scalar(10),
                label=CutCSGLabel("peg_hole"),
            ),
        ])
        # On the bore wall, one radius off the axis.
        path, target, face = picking.navigate_csg_to_leaf(csg, Float3(1.0, 0.0, 50.0), PICK_EPS)
        assert path == ["peg_hole"]
        assert isinstance(target, Cylinder)
        # The cylinder's own default for its barrel. It used to reach the
        # "cylindrical_surface" fallback, which said the same thing more
        # plainly -- the fallback is still there, it just no longer answers.
        assert face == "side.0"


class TestPickTolerancesScaleWithTheView:
    """How close a click has to be depends on how big the timber looks.

    A face is clicked directly, so its slack is the gap between the analytic
    surface and the mesh -- fixed. An edge or a vertex is SNAPPED to, and how
    much slack that wants is a matter of what the eye sees: a millimetre is
    generous on a timber filling the screen and unusable on a whole frame
    zoomed out. The viewer converts pixels to world units and sends them.
    """

    def test_without_them_the_built_in_defaults_stand(self):
        from kumiki.csg.cutcsg import FeatureTestTolerances

        tolerances = runner._pick_tolerances({}, 5e-4)

        assert float(tolerances.face) == pytest.approx(5e-4)
        assert float(tolerances.edge) == pytest.approx(float(FeatureTestTolerances().edge))
        assert float(tolerances.point) == pytest.approx(float(FeatureTestTolerances().point))

    def test_what_the_viewer_sends_is_used(self):
        tolerances = runner._pick_tolerances(
            {"tolerances": {"edge": 0.02, "point": 0.05}}, 5e-4)

        assert float(tolerances.edge) == pytest.approx(0.02)
        assert float(tolerances.point) == pytest.approx(0.05)
        # The face is not scaled: clicking one is not a snap.
        assert float(tolerances.face) == pytest.approx(5e-4)

    def test_zooming_in_never_makes_a_snap_tighter_than_the_mesh(self):
        # The surface tolerance is the floor. Below it a click could land
        # between the analytic edge and the triangle the ray actually struck.
        tolerances = runner._pick_tolerances(
            {"tolerances": {"edge": 1e-9, "point": 1e-9}}, 5e-4)

        assert float(tolerances.edge) == pytest.approx(5e-4)
        assert float(tolerances.point) == pytest.approx(5e-4)

    def test_nonsense_is_ignored_rather_than_trusted(self):
        from kumiki.csg.cutcsg import FeatureTestTolerances

        for sent in ({"edge": 0, "point": -1}, {"edge": "wide"}, {"tolerances": None}):
            tolerances = runner._pick_tolerances({"tolerances": sent}, 5e-4)
            assert float(tolerances.edge) == pytest.approx(float(FeatureTestTolerances().edge))


class TestDescribeLeafCsg:
    def test_prefers_a_declared_named_feature(self):
        """A declared name beats the geometric guess.

        A prism built in its own local frame has a "top" that need not be the
        timber's top, so a name the author gave always wins.
        """
        prism = RectangularPrism(
            size=Matrix([scalar(4), scalar(6)]),
            transform=Transform.identity(),
            start_distance=scalar(0),
            end_distance=scalar(100),
            feature_overrides=[FeatureOverride(prism_face_key(PrismFace.RIGHT), "tenon_right")],
        )
        assert picking.describe_leaf_csg(prism, Float3(2.0, 0.0, 50.0), PICK_EPS) == "tenon_right"

    def test_a_face_nobody_named_answers_with_the_prisms_own_default(self):
        """No longer the timber-local direction, because nothing is unnamed now.

        A prism names its own boundary, so "side.0" is a true answer about the
        shape that has the face. Less friendly than "right", which said where
        the face is on the TIMBER -- see the note on _describe_leaf_csg
        about composing the two.
        """
        prism = _timber_prism(named=False)

        assert picking.describe_leaf_csg(prism, Float3(2.0, 0.0, 50.0), PICK_EPS) == "side.0"
        assert picking.describe_leaf_csg(prism, Float3(-2.0, 0.0, 50.0), PICK_EPS) == "side.2"
        assert picking.describe_leaf_csg(prism, Float3(0.0, 3.0, 50.0), PICK_EPS) == "side.1"
        assert picking.describe_leaf_csg(prism, Float3(0.0, 0.0, 100.0), PICK_EPS) == "cap.1"

    def test_a_shape_that_names_nothing_still_gets_a_label_and_a_warning(self):
        """The fallbacks are kept for the gap, not for the common case.

        PathExtrusion has no default_features() yet, so it is the one shape
        that still reaches them. It warns, because a label that is not a
        feature's name is otherwise indistinguishable from one that is.
        """
        import warnings as warnings_module

        from kumiki.csg.pathcsg import FancyPath, PathExtrusion, StraightSegment
        from kumiki.rule import create_v2

        def corner(x, y):
            return create_v2(scalar(x), scalar(y))

        extrusion = PathExtrusion(
            path=FancyPath(segments=[
                StraightSegment(corner(-2, -2), corner(2, -2)),
                StraightSegment(corner(2, -2), corner(2, 2)),
                StraightSegment(corner(2, 2), corner(-2, 2)),
                StraightSegment(corner(-2, 2), corner(-2, -2)),
            ]),
            transform=Transform.identity(),
            start_distance=scalar(0), end_distance=scalar(100),
        )

        with warnings_module.catch_warnings(record=True) as caught:
            warnings_module.simplefilter("always")
            label = picking.describe_leaf_csg(extrusion, Float3(2.0, 0.0, 50.0), PICK_EPS)

        assert label == "unknown face feature"
        assert any("does not" in str(w.message) for w in caught)

    def test_a_half_space_answers_with_its_own_default(self):
        # It used to reach the "cut_plane" fallback, which is a friendlier name
        # than "side.0" -- see the note on _describe_leaf_csg. The fallback
        # is still there, it is just no longer the thing that answers.
        from kumiki.csg.cutcsg import HalfSpace

        plane = HalfSpace(
            normal=create_v3(scalar(0), scalar(0), scalar(1)), offset=scalar(50)
        )
        assert picking.describe_leaf_csg(plane, Float3(0.0, 0.0, 50.0), PICK_EPS) == "side.0"

    def test_half_space_named_feature_wins_over_cut_plane(self):
        from kumiki.csg.cutcsg import HalfSpace

        plane = HalfSpace(
            normal=create_v3(scalar(0), scalar(0), scalar(1)),
            offset=scalar(50),
            feature_overrides=[FeatureOverride(HALF_SPACE_PLANE, "shoulder")],
        )
        assert picking.describe_leaf_csg(plane, Float3(0.0, 0.0, 50.0), PICK_EPS) == "shoulder"


class TestPickingToleranceIsPerCall:
    def test_widened_picking_does_not_affect_a_later_default_query(
        self, mortise_and_tenon_frame
    ):
        """Picking passes a wide eps; that must not leak into anything else."""
        cut_timber = _cut_timber_by_name(mortise_and_tenon_frame, "butt_timber")
        csg = cut_timber.render_timber_with_cuts_csg_local()

        # A point 1e-4 off the timber's bottom face: inside the pick tolerance,
        # outside the default one.
        near_miss = create_v3(scalar(0), scalar(0), scalar(-1e-4))
        assert csg.is_point_on_boundary(near_miss, PICK_EPS)

        picking.navigate_csg_to_leaf(csg, Float3(0.0, 0.0, 0.0), PICK_EPS)

        assert not csg.is_point_on_boundary(near_miss)


class TestJointAttribution:
    """Which joint produced a piece of geometry.

    Derived, never stored. A Joint already owns its cuttings, so the reverse
    link is read from that rather than duplicated onto Cutting or CutCSG --
    a second copy would need keeping in sync (anything that rebuilds cuttings
    via replace(), so it genuinely can drift), and putting a joint ticket on
    CutCSG would make a pure geometry module carry a construction concept.
    """

    @pytest.fixture
    def named_joint_frame(self):
        """The mortise-and-tenon, with a joint ticket worth reading back."""
        from dataclasses import replace

        from kumiki.ticket import JointTicket

        arrangement = create_canonical_example_butt_joint_timbers(create_v3(0, 0, 0))
        joint = cut_mortise_and_tenon_joint_on_face_aligned_timbers(
            arrangement=arrangement,
            tenon_width_relative_to_joint=inches(3),
            tenon_height_relative_to_joint=inches(1),
            tenon_length=inches(3),
            mortise_depth=inches(7, 2),
        )
        joint = replace(joint, ticket=JointTicket(path="joints/corner_a",
                                                  joint_type="mortise_and_tenon"))
        return Frame.from_joints([joint])

    def _leaf_at(self, csg, point):
        _path, target, label = picking.navigate_csg_to_leaf(csg, point, PICK_EPS)
        return target, label

    def test_joint_geometry_reports_its_joint(self, named_joint_frame):
        cut_timber = _cut_timber_by_name(named_joint_frame, "butt_timber")
        csg = cut_timber.render_timber_with_cuts_csg_local()

        tenon_point = None
        for triangle in triangulate_cutcsg(csg).mesh.triangles:
            centroid = [
                (triangle[0][i] + triangle[1][i] + triangle[2][i]) / 3.0 for i in range(3)
            ]
            _target, label = self._leaf_at(csg, centroid)
            if label is not None and label.startswith("tenon"):
                tenon_point = centroid
                break
        assert tenon_point is not None, "no tenon face found to click on"

        target, _label = self._leaf_at(csg, tenon_point)
        assert runner._joint_name_for_node(csg, cut_timber, target) == "corner_a"

    def test_the_timber_body_belongs_to_no_joint(self, named_joint_frame):
        """A rough face is the timber itself, not something a joint cut."""
        cut_timber = _cut_timber_by_name(named_joint_frame, "butt_timber")
        csg = cut_timber.render_timber_with_cuts_csg_local()
        half_width = float(cut_timber.timber.size[0]) / 2

        target, label = self._leaf_at(csg, [half_width, 0.0, 0.3])
        assert label.startswith("rptw.")
        assert runner._joint_name_for_node(csg, cut_timber, target) is None

    def test_a_hand_built_cut_timber_declines_rather_than_guesses(self):
        """Attribution comes from CutTimber.joints, which a hand-built one lacks."""
        from kumiki.timber import CutTimber

        arrangement = create_canonical_example_butt_joint_timbers(create_v3(0, 0, 0))
        joint = cut_mortise_and_tenon_joint_on_face_aligned_timbers(
            arrangement=arrangement,
            tenon_width_relative_to_joint=inches(3),
            tenon_height_relative_to_joint=inches(1),
            tenon_length=inches(3),
            mortise_depth=inches(7, 2),
        )
        jointed = _cut_timber_by_name(Frame.from_joints([joint]), "butt_timber")
        by_hand = CutTimber(jointed.timber, cuts=list(jointed.cuts))

        assert by_hand.joints == ()
        assert runner._joint_by_cutting_id(by_hand) == {}

        csg = by_hand.render_timber_with_cuts_csg_local()
        target, _ = self._leaf_at(csg, [0.0, 0.0, 0.0])
        assert runner._joint_name_for_node(csg, by_hand, target) is None

    def test_attribution_does_not_depend_on_the_frame(self, named_joint_frame):
        """A cut timber can name its joints on its own, with no frame in hand."""
        cut_timber = _cut_timber_by_name(named_joint_frame, "butt_timber")
        assert [j.ticket.get_name() for j in cut_timber.joints] == ["corner_a"]

    def test_nothing_is_stored_on_the_cutting_or_the_csg(self):
        """The link stays derived -- guard against reintroducing a stored copy."""
        from kumiki.csg.cutcsg import CutCSG
        from kumiki.timber import Cutting

        assert "joint_ticket" not in Cutting.__dataclass_fields__
        assert "joint_ticket" not in CutCSG.__dataclass_fields__


class TestEdgePicking:
    """Clicking a derived edge.

    An edge comes from a face on each of two primitives, so it exists only
    where both are in scope. Navigation lands on one leaf, and a leaf can never
    see the pair -- which is why edges were unselectable while derivation
    itself worked. The pick asks the root for them instead.
    """

    def _slot(self, frame, name):
        import types

        cut_timber = _cut_timber_by_name(frame, name)
        local_csg = cut_timber.render_timber_with_cuts_csg_local()
        mesh = runner._cut_timber_to_triangle_mesh_payload(cut_timber, local_csg, "m#0")
        slot = types.SimpleNamespace(analysis=None, mesh_cache={"m#0": {
            "mesh": mesh, "local_csg": local_csg, "cut_timber": cut_timber,
        }})
        return slot, cut_timber, local_csg

    def _to_global(self, cut_timber, local_point):
        transform = cut_timber.timber.transform
        moved = transform.position + transform.orientation.matrix * picking.to_v3(local_point)
        return [float(coordinate) for coordinate in moved]

    def _point_where(self, local_csg, predicate):
        """A surface point the whole tree resolves to a feature matching *predicate*."""
        from kumiki.csg.cutcsg import CSGFeatureType

        for triangle in triangulate_cutcsg(local_csg).mesh.triangles:
            candidates = [
                [(triangle[a][i] + triangle[b][i]) / 2 for i in range(3)]
                for a, b in ((0, 1), (1, 2), (2, 0))
            ]
            candidates.append([sum(v[i] for v in triangle) / 3 for i in range(3)])
            for point in candidates:
                hit = local_csg.find_first_feature(picking.to_v3(point))
                if hit is not None and predicate(hit.feature):
                    return point
        raise AssertionError("no matching point found")

    def _pick(self, slot, cut_timber, point, ctrl_click=False, path=None):
        return runner._handle_find_csg_at_point(None, {
            "memberKey": "m#0",
            "point": self._to_global(cut_timber, point),
            "currentPath": path or [],
            "ctrlClick": ctrl_click,
        }, slot)

    def test_a_click_on_the_shoulder_line_selects_the_edge(self, mortise_and_tenon_frame):
        from kumiki.csg.cutcsg import CSGFeatureType

        slot, cut_timber, local_csg = self._slot(mortise_and_tenon_frame, "butt_timber")
        point = self._point_where(local_csg, lambda f: (
            f.feature_type() == CSGFeatureType.EDGE and "shoulder" in f.name))

        result = self._pick(slot, cut_timber, point)
        assert result["featureType"] == "EDGE"
        assert "shoulder" in result["featureLabel"]
        assert "\u00d7" in result["featureLabel"]   # the name of a pair

    def test_the_edge_comes_back_as_a_line_to_draw(self, mortise_and_tenon_frame):
        """The viewer draws a selected edge rather than shading triangles beside
        it, so the pick returns the span the line should cover."""
        from kumiki.csg.cutcsg import CSGFeatureType

        slot, cut_timber, local_csg = self._slot(mortise_and_tenon_frame, "butt_timber")
        point = self._point_where(local_csg, lambda f: (
            f.feature_type() == CSGFeatureType.EDGE and "shoulder" in f.name))

        result = self._pick(slot, cut_timber, point)
        segments = result["highlightEdgeSegments"]
        assert len(segments) >= 1
        for segment in segments:
            assert len(segment["start"]) == 3 and len(segment["end"]) == 3
            assert segment["start"] != segment["end"]

    def test_the_clicked_point_lies_on_the_drawn_line(self, mortise_and_tenon_frame):
        """A line somewhere else on the timber would look like a stray mark."""
        from kumiki.csg.cutcsg import CSGFeatureType

        slot, cut_timber, local_csg = self._slot(mortise_and_tenon_frame, "butt_timber")
        point = self._point_where(local_csg, lambda f: (
            f.feature_type() == CSGFeatureType.EDGE and "shoulder" in f.name))
        clicked = self._to_global(cut_timber, point)

        segments = self._pick(slot, cut_timber, point)["highlightEdgeSegments"]
        # The clicked point is on one of the pieces, not necessarily the first:
        # a cut through the middle of an edge leaves one either side of it.
        segment = min(segments, key=lambda s: min(
            sum((clicked[i] - s[end_key][i]) ** 2 for i in range(3))
            for end_key in ("start", "end")))
        start, end = segment["start"], segment["end"]
        span = [end[i] - start[i] for i in range(3)]
        length_sq = sum(component * component for component in span)
        # Distance from the clicked point to the segment's line.
        offset = [clicked[i] - start[i] for i in range(3)]
        along = sum(offset[i] * span[i] for i in range(3)) / length_sq
        closest = [start[i] + span[i] * along for i in range(3)]
        distance_sq = sum((clicked[i] - closest[i]) ** 2 for i in range(3))
        assert distance_sq < (2e-3) ** 2
        assert -0.001 <= along <= 1.001   # and within the span, not off its end

    def test_an_edge_pick_does_not_shade_triangles(self, mortise_and_tenon_frame):
        """The strip beside the edge was what read as a stray wedge; the line
        replaces it rather than joining it."""
        from kumiki.csg.cutcsg import CSGFeatureType

        slot, cut_timber, local_csg = self._slot(mortise_and_tenon_frame, "butt_timber")
        point = self._point_where(local_csg, lambda f: (
            f.feature_type() == CSGFeatureType.EDGE and "shoulder" in f.name))

        result = self._pick(slot, cut_timber, point)
        assert result["stats"]["trianglesMatched"] == 0

    def test_a_face_pick_draws_no_line(self, mortise_and_tenon_frame):
        from kumiki.csg.cutcsg import CSGFeatureType

        slot, cut_timber, local_csg = self._slot(mortise_and_tenon_frame, "butt_timber")
        point = self._point_where(local_csg, lambda f: (
            f.feature_type() == CSGFeatureType.FACE and f.name == "shoulder"))

        result = self._pick(slot, cut_timber, point)
        assert "highlightEdgeSegments" not in result
        assert result["stats"]["trianglesMatched"] > 0

    def test_the_edge_shows_up_as_something(self, mortise_and_tenon_frame):
        """A selection that shows nothing looks exactly like a click that did
        not land, which is how this looked before: the feature resolved and the
        mesh filter then matched no triangle at all, because no triangle's
        centroid sits on a line. A line is the answer, with the triangle strip
        left as the fallback when no span can be measured."""
        from kumiki.csg.cutcsg import CSGFeatureType

        slot, cut_timber, local_csg = self._slot(mortise_and_tenon_frame, "butt_timber")
        point = self._point_where(local_csg, lambda f: (
            f.feature_type() == CSGFeatureType.EDGE and "shoulder" in f.name))

        result = self._pick(slot, cut_timber, point)
        assert result.get("highlightEdgeSegments") or result["stats"]["trianglesMatched"] > 0

    def test_the_middle_of_a_face_still_selects_the_face(self, mortise_and_tenon_frame):
        from kumiki.csg.cutcsg import CSGFeatureType

        slot, cut_timber, local_csg = self._slot(mortise_and_tenon_frame, "butt_timber")
        point = self._point_where(local_csg, lambda f: (
            f.feature_type() == CSGFeatureType.FACE and f.name == "shoulder"))

        result = self._pick(slot, cut_timber, point)
        assert result["featureType"] == "FACE"
        assert result["featureLabel"] == "shoulder"

    def test_the_edge_is_shown_under_the_deeper_of_its_two_parents(self, mortise_and_tenon_frame):
        """The shoulder sits inside the joint; the timber body is a child of
        the root. The rule puts the edge with the shoulder."""
        from kumiki.csg.cutcsg import CSGFeatureType

        slot, cut_timber, local_csg = self._slot(mortise_and_tenon_frame, "butt_timber")
        point = self._point_where(local_csg, lambda f: (
            f.feature_type() == CSGFeatureType.EDGE and "shoulder" in f.name))

        result = self._pick(slot, cut_timber, point)
        assert result["path"][-1] == "shoulder"
        assert result["nodeLabel"] == "shoulder"

    def test_ctrl_holds_the_click_to_one_level(self, mortise_and_tenon_frame):
        """Ctrl is the way down through the compounds, which are selectable in
        their own right -- so the first one stops above the edge."""
        from kumiki.csg.cutcsg import CSGFeatureType

        slot, cut_timber, local_csg = self._slot(mortise_and_tenon_frame, "butt_timber")
        point = self._point_where(local_csg, lambda f: (
            f.feature_type() == CSGFeatureType.EDGE and "shoulder" in f.name))

        first = self._pick(slot, cut_timber, point, ctrl_click=True)
        assert first["featureLabel"] is None
        assert first["path"] == ["mortise_and_tenon"]

    def test_ctrl_clicking_down_reaches_the_edge_once_it_is_deep_enough(self, mortise_and_tenon_frame):
        from kumiki.csg.cutcsg import CSGFeatureType

        slot, cut_timber, local_csg = self._slot(mortise_and_tenon_frame, "butt_timber")
        point = self._point_where(local_csg, lambda f: (
            f.feature_type() == CSGFeatureType.EDGE and "shoulder" in f.name))

        path: list = []
        for _step in range(6):
            result = self._pick(slot, cut_timber, point, ctrl_click=True, path=path)
            if result["featureType"] == "EDGE":
                return
            path = result["path"]
        raise AssertionError("ctrl-clicking down never reached the edge")

    def test_a_plain_click_needs_no_drilling(self, mortise_and_tenon_frame):
        """The whole point of the swap: one click on the line selects it."""
        from kumiki.csg.cutcsg import CSGFeatureType

        slot, cut_timber, local_csg = self._slot(mortise_and_tenon_frame, "butt_timber")
        point = self._point_where(local_csg, lambda f: (
            f.feature_type() == CSGFeatureType.EDGE and "shoulder" in f.name))

        result = self._pick(slot, cut_timber, point, ctrl_click=False)
        assert result["featureType"] == "EDGE"


class TestPickDescription:
    """What the selection display gets from one click.

    featureLabel / featureType / jointName / facesToward, computed once per
    pick -- unlike _describe_leaf_csg, which runs per triangle during highlight
    extraction and stays a cheap string lookup.
    """

    def _describe(self, frame, name, point):
        cut_timber = _cut_timber_by_name(frame, name)
        csg = cut_timber.render_timber_with_cuts_csg_local()
        _path, target, label = picking.navigate_csg_to_leaf(csg, point, PICK_EPS)
        return runner._describe_pick(target, csg, cut_timber, point, PICK_EPS, label)

    def _point_on(self, frame, name, predicate):
        """A surface point whose feature label satisfies *predicate*."""
        cut_timber = _cut_timber_by_name(frame, name)
        csg = cut_timber.render_timber_with_cuts_csg_local()
        for triangle in triangulate_cutcsg(csg).mesh.triangles:
            centroid = [
                (triangle[0][i] + triangle[1][i] + triangle[2][i]) / 3.0 for i in range(3)
            ]
            _p, _t, label = picking.navigate_csg_to_leaf(csg, Float3.of(centroid), PICK_EPS)
            if predicate(label):
                return centroid
        raise AssertionError("no matching surface point found")

    def test_a_whole_node_names_itself_rather_than_a_face_inside_it(
        self, mortise_and_tenon_frame,
    ):
        """An ordinary click descends one level at a time, so it selects
        compounds on the way down. Those must not report a feature: the
        highlight lights the whole node, and naming a descendant's face made
        the display contradict it."""
        cut_timber = _cut_timber_by_name(mortise_and_tenon_frame, "butt_timber")
        csg = cut_timber.render_timber_with_cuts_csg_local()
        point = self._point_on(mortise_and_tenon_frame, "butt_timber",
                               lambda label: label is not None and label.startswith("tenon_"))

        # What the first click on that point selects.
        path, target, label = picking.navigate_csg_one_level(csg, point, [], PICK_EPS)
        assert path == ["mortise_and_tenon"] and label is None
        described = runner._describe_pick(target, csg, cut_timber, point, PICK_EPS, label)

        assert described["featureLabel"] is None
        assert described["featureType"] is None
        assert described["facesToward"] is None
        # It says what it is instead.
        assert described["nodeKind"] == "SolidUnion"
        assert described["nodeDisplayName"] == "union"
        assert described["nodeLabel"] == "mortise_and_tenon"

    def test_a_node_identifies_itself_even_when_a_feature_is_selected(
        self, mortise_and_tenon_frame,
    ):
        point = self._point_on(mortise_and_tenon_frame, "butt_timber",
                               lambda label: label == "rptw.right")
        described = self._describe(mortise_and_tenon_frame, "butt_timber", point)
        assert described["nodeKind"] == "RectangularPrism"
        assert described["nodeLabel"] == "timber (rough, extended)"

    def test_a_timber_face_describes_itself(self, mortise_and_tenon_frame):
        point = self._point_on(mortise_and_tenon_frame, "butt_timber",
                               lambda label: label == "rptw.right")
        described = self._describe(mortise_and_tenon_frame, "butt_timber", point)
        assert described["featureLabel"] == "rptw.right"
        assert described["featureType"] == "FACE"
        assert described["jointName"] is None
        assert described["facesToward"] == "right"

    def test_a_tenon_cheek_faces_the_way_the_tenon_does(self, mortise_and_tenon_frame):
        """A tenon is inside a cutting but is not a hole.

        The cut is ``body - Union(Difference(shoulder, tenon), ...)``, so the
        tenon prism is subtracted from something that is itself subtracted, and
        ends up net additive: its cheeks face the way the prism does. Any rule
        along the lines of "inside a cutting means flip" reports every cheek as
        the opposite face of the timber.
        """
        point = self._point_on(mortise_and_tenon_frame, "butt_timber",
                               lambda label: label == "tenon_right")
        described = self._describe(mortise_and_tenon_frame, "butt_timber", point)
        assert described["featureLabel"] == "tenon_right"
        assert described["jointName"] is not None
        assert described["facesToward"] == "right"

    def test_a_mortise_wall_faces_into_the_timber(self, mortise_and_tenon_frame):
        """A hole's wall faces the opposite way to the prism that cut it.

        The mortise prism's own outward normal points out of the hole and into
        the material; the surface someone clicked is the wall of the hole. The
        composed solid is what settles the sign.
        """
        # The mortise declares its walls now, so a pick reports the declared
        # mortise_back rather than the geometric guess "back" it fell back to
        # before. Those names are not interchangeable -- a declared name is in
        # the prism's own frame and the guess is in the timber's -- so the sign
        # is asserted against the geometry rather than a fixed direction.
        from kumiki.rule import safe_dot_product

        point = self._point_on(mortise_and_tenon_frame, "receiving_timber",
                               lambda label: label == "mortise_back")
        cut_timber = _cut_timber_by_name(mortise_and_tenon_frame, "receiving_timber")
        csg = cut_timber.render_timber_with_cuts_csg_local()
        _path, target, _label = picking.navigate_csg_to_leaf(csg, point, PICK_EPS)

        prism_normal = target.get_outward_normal(picking.to_v3(point), PICK_EPS)
        composed_normal = csg.get_outward_normal(picking.to_v3(point), PICK_EPS)
        # The prism's own normal points out of the hole and into the material;
        # the wall someone clicked faces the other way.
        assert safe_dot_product(prism_normal, composed_normal) < 0

        described = self._describe(mortise_and_tenon_frame, "receiving_timber", point)
        assert described["facesToward"] == picking.nearest_timber_local_face_name(composed_normal)

    def test_it_agrees_with_the_composed_solid_everywhere(self, mortise_and_tenon_frame):
        """The reported direction always matches the finished timber's own normal.

        This is the property the whole thing rests on, so it is checked over
        every surface point rather than a few chosen ones.

        Two independent routes to the same answer, which is the point: the code
        under test signs the leaf's normal by its structural parity and never
        looks at the composed solid, while this asks the composed solid
        directly. They agree here because the parity rule is right, not because
        one is derived from the other.
        """
        from kumiki.rule import safe_dot_product

        for name in ("butt_timber", "receiving_timber"):
            cut_timber = _cut_timber_by_name(mortise_and_tenon_frame, name)
            csg = cut_timber.render_timber_with_cuts_csg_local()
            for triangle in triangulate_cutcsg(csg).mesh.triangles:
                centroid = [
                    (triangle[0][i] + triangle[1][i] + triangle[2][i]) / 3.0
                    for i in range(3)
                ]
                composed = csg.get_outward_normal(picking.to_v3(centroid), PICK_EPS)
                if composed is None:
                    continue
                expected = picking.nearest_timber_local_face_name(composed)
                _p, target, _l = picking.navigate_csg_to_leaf(csg, Float3.of(centroid), PICK_EPS)
                normal, faces_toward = picking.outward_normal_and_face(
                    target, csg, Float3.of(centroid), PICK_EPS)
                assert faces_toward == expected
                # The exact normal is reported alongside the nearest-of-six
                # name, so the display can show both rather than rounding
                # silently.
                assert normal is not None and len(normal) == 3
                assert picking.nearest_timber_local_face_name(normal) == expected


class TestSerializedParity:
    """Every node in the payload says whether it adds material or removes it.

    role says which edge a node sits on; parity says what that means for the
    finished solid, and they differ -- two subtract edges cancel.
    """

    def _tree(self, frame, name):
        return runner.serialize_cut_csg_tree(_cut_timber_by_name(frame, name))["tree"]

    def _walk(self, node):
        yield node
        for child in node["children"]:
            yield from self._walk(child)

    def test_the_timber_body_adds_and_its_cuts_remove(self, mortise_and_tenon_frame):
        tree = self._tree(mortise_and_tenon_frame, "butt_timber")
        assert tree["parity"] == "ADDITIVE"
        body, cut = tree["children"][0], tree["children"][1]
        assert body["parity"] == "ADDITIVE"
        assert cut["parity"] == "SUBTRACTIVE"

    def test_the_tenon_is_additive_though_it_sits_inside_a_cut(self, mortise_and_tenon_frame):
        """The case role alone gets wrong: the tenon is two subtract edges
        down, so the material it describes is left standing."""
        tree = self._tree(mortise_and_tenon_frame, "butt_timber")
        tenon = next(n for n in self._walk(tree) if n["label"] == "tenon")
        assert tenon["role"] == "cut" or tenon["role"] == "subtract"
        assert tenon["parity"] == "ADDITIVE"

    def test_the_payload_agrees_with_kumikis_own_rule(self, mortise_and_tenon_frame):
        """The guard against the two drifting apart: the serializer threads
        parity as it recurses, so it must still match the walk."""
        from kumiki.csg.cutcsg import walk_csg_with_parity

        for name in ("butt_timber", "receiving_timber"):
            cut_timber = _cut_timber_by_name(mortise_and_tenon_frame, name)
            expected = [p.name for _n, p in
                        walk_csg_with_parity(cut_timber.render_timber_with_cuts_csg_local())]
            serialized = [n["parity"] for n in self._walk(self._tree(mortise_and_tenon_frame, name))]
            assert serialized == expected

    def test_parity_matches_which_way_the_surface_actually_faces(self, mortise_and_tenon_frame):
        """Ground truth: a SUBTRACTIVE leaf's own normal opposes the finished
        solid's, an ADDITIVE one agrees. Checked at every surface point."""
        from kumiki.csg.cutcsg import walk_csg_with_parity
        from kumiki.rule import safe_dot_product

        for name in ("butt_timber", "receiving_timber"):
            cut_timber = _cut_timber_by_name(mortise_and_tenon_frame, name)
            csg = cut_timber.render_timber_with_cuts_csg_local()
            parity_by_id = {id(n): p for n, p in walk_csg_with_parity(csg)}
            checked = 0
            for triangle in triangulate_cutcsg(csg).mesh.triangles:
                centroid = [
                    (triangle[0][i] + triangle[1][i] + triangle[2][i]) / 3.0 for i in range(3)
                ]
                _p, target, _l = picking.navigate_csg_to_leaf(csg, Float3.of(centroid), PICK_EPS)
                point = picking.to_v3(centroid)
                own = target.get_outward_normal(point, PICK_EPS)
                composed = csg.get_outward_normal(point, PICK_EPS)
                if own is None or composed is None:
                    continue
                opposed = safe_dot_product(own, composed) < 0
                assert opposed == (parity_by_id[id(target)].name == "SUBTRACTIVE")
                checked += 1
            assert checked > 0


class TestJointDisplayName:
    """How a joint is named, wherever a joint is named.

    Name, then type, then id. The name its ticket was given says WHICH joint;
    the joint_type says what KIND it is, which is a weaker answer but a far
    better one than an id, since almost every joint in the library sets a type
    and almost none set a path. A joint with neither falls back to its kumiki
    id rather than a shared placeholder: several unnamed joints can touch one
    timber, and "which of these did I just click?" is the question the display
    exists to answer.
    """

    def _joint(self, ticket=None):
        from kumiki.ticket import JointTicket
        from kumiki.timber import Cutting, Joint

        timber = create_canonical_example_butt_joint_timbers(create_v3(0, 0, 0)).butt_timber
        return Joint(
            cuttings={"a": Cutting(timber=timber, negative_csg=EmptyCSG())},
            ticket=ticket if ticket is not None else JointTicket(),
            jointAccessories={},
        )

    def test_a_named_joint_shows_its_name(self):
        from kumiki.ticket import JointTicket

        joint = self._joint(JointTicket(path="joints/corner_a"))
        assert runner._joint_display_name(joint) == "corner_a"

    def test_an_unnamed_joint_falls_back_to_its_kumiki_id(self):
        joint = self._joint()
        name = runner._joint_display_name(joint)
        assert name == f"<unnamed joint - {joint.ticket.kumiki_id}>"

    def test_two_unnamed_joints_are_distinguishable(self):
        """The whole point of using the id rather than a fixed placeholder."""
        first, second = self._joint(), self._joint()
        assert runner._joint_display_name(first) != runner._joint_display_name(second)

    def test_the_joint_type_stands_in_when_there_is_no_name(self):
        """Weaker than a name -- it says what kind, not which one -- but the
        library sets a type on nearly every joint and a path on nearly none."""
        from kumiki.ticket import JointTicket

        joint = self._joint(JointTicket(joint_type="mortise_and_tenon"))
        assert runner._joint_display_name(joint) == "mortise_and_tenon"

    def test_an_authored_name_outranks_the_type(self):
        from kumiki.ticket import JointTicket

        joint = self._joint(JointTicket(path="joints/corner_a", joint_type="plain_butt"))
        assert runner._joint_display_name(joint) == "corner_a"

    def test_the_joint_list_and_the_csg_tree_agree(self, mortise_and_tenon_frame):
        """The divergence this rule exists to prevent: the layers payload used
        to fall back to joint_type while the tree fell back to the id, so one
        joint read two different ways depending on where you looked."""
        listed = {
            entry["kumikiEphemeralId"]: entry["name"]
            for entry in runner.serialize_layers(mortise_and_tenon_frame)["joints"]
        }
        assert listed
        for joint in mortise_and_tenon_frame.source_joints:
            assert listed[joint.ticket.kumiki_id] == runner._joint_display_name(joint)

    def test_a_joint_with_no_ticket_at_all_has_no_id_to_show(self):
        class TicketlessJoint:
            ticket = None

        assert runner._joint_display_name(TicketlessJoint()) == "<unnamed joint>"

    def test_it_reaches_the_pick_result(self, mortise_and_tenon_frame):
        """The fixture's joint has a type but no name, so a picked cut shows
        the type."""
        cut_timber = _cut_timber_by_name(mortise_and_tenon_frame, "butt_timber")
        csg = cut_timber.render_timber_with_cuts_csg_local()
        for triangle in triangulate_cutcsg(csg).mesh.triangles:
            centroid = [
                (triangle[0][i] + triangle[1][i] + triangle[2][i]) / 3.0 for i in range(3)
            ]
            _p, target, label = picking.navigate_csg_to_leaf(csg, Float3.of(centroid), PICK_EPS)
            if label is not None and label.startswith("tenon"):
                name = runner._joint_name_for_node(csg, cut_timber, target)
                assert name == "mortise_and_tenon"
                return
        raise AssertionError("no tenon face found to click on")


class TestEdgeHighlightSpan:
    """How far a selected edge's highlight runs.

    A face feature's test_point_unbounded checks the face's PLANE and nothing
    edge built from two of them answers yes all the way along its line. Asking
    the mesh which vertices are on the edge therefore collected vertices a
    timber's length away, and the highlight stretched to match.
    """

    def _edge(self, frame, a_name, b_name, member="butt_timber"):
        from kumiki.csg.cutcsg import DerivedEdgeFeature, OwnedFeatureHit, csg_children

        # The tenon timber by default: a derived edge needs two features whose
        # groups pair, and the shoulder against the timber's own faces is the
        # only such pairing there is.
        cut_timber = _cut_timber_by_name(frame, member)
        local = cut_timber.render_timber_with_cuts_csg_local()
        nodes = {}
        stack = [local]
        while stack:
            node = stack.pop()
            for feature in node.get_declared_features():
                nodes.setdefault(feature.name, (feature, node))
            stack.extend(csg_children(node))

        first, first_owner = nodes[a_name]
        second, second_owner = nodes[b_name]
        edge = DerivedEdgeFeature.derive(
            OwnedFeatureHit(feature=first, owner=first_owner),
            OwnedFeatureHit(feature=second, owner=second_owner),
        )
        assert edge is not None, f"{a_name} and {b_name} form no edge"
        return edge, first_owner, cut_timber.timber, local

    def _declared_edge(self, frame, name):
        """A timber's own arris, which is declared rather than derived."""
        from kumiki.csg.cutcsg import csg_children

        cut_timber = _cut_timber_by_name(frame, "receiving_timber")
        local = cut_timber.render_timber_with_cuts_csg_local()
        stack = [local]
        while stack:
            node = stack.pop()
            for feature in node.get_declared_features():
                if feature.name == name:
                    return feature, node, cut_timber.timber, local
            stack.extend(csg_children(node))
        raise AssertionError(f"no feature named {name!r}")

    def _span_mm(self, segments):
        """The longest piece, in mm. A cut can leave an edge in several."""
        return max(math.dist(s["start"], s["end"]) for s in segments) * 1000

    def _total_mm(self, segments):
        return sum(math.dist(s["start"], s["end"]) for s in segments) * 1000

    def test_a_real_edge_is_the_width_of_the_face_it_crosses(self, mortise_and_tenon_frame):
        # The shoulder against the timber's own front face: the line you would
        # square across before sawing, and the one pairing the library asks for.
        edge, owner, timber, root = self._edge(
            mortise_and_tenon_frame, "shoulder", "rptw.front")

        segment, absent = picking.edge_highlight_segments(edge, owner, timber, root)

        assert not absent
        # Exactly the timber's width. This edge lies IN the shoulder's cutting
        # plane and ON the timber's front face -- the same pair of facts as an
        # arris a cut has planed away, which is why the line alone cannot tell
        # them apart. contains_point can, and does.
        assert self._span_mm(segment) == pytest.approx(float(timber.size[0]) * 1000, abs=0.5)
        # And nowhere near the timber's own length, which is what it used to say.
        # (Half the length, not a tenth: the example timber is only 4 widths long.)
        assert self._span_mm(segment) < float(timber.length) * 1000 / 2

    def test_an_edge_that_is_not_there_says_so(self):
        """Two planes crossing is not two faces meeting.

        Built rather than taken from a fixture: the only pairing the library
        still asks for is a shoulder against the timber's own faces, and those
        all meet on the piece. This is the case that has to keep working
        anyway -- a plane run far enough sideways crosses another plane
        somewhere, and that somewhere is on neither face.
        """
        from kumiki.csg.cutcsg import (DerivedEdgeFeature, FeatureGroup, FeatureProperties,
                                   HalfSpace, HalfSpaceFeature, OwnedFeatureHit,
                                   PrismFace, RectangularPrism,
                                   SimpleRectangularPrismFeature)
        from kumiki.timber import Timber
        from kumiki.rule import Transform, create_v2

        body = RectangularPrism(
            size=create_v2(scalar(0.1), scalar(0.2)),
            transform=Transform.identity(),
            start_distance=scalar(0), end_distance=scalar(1),
            feature_overrides=[FeatureOverride(prism_face_key(PrismFace.RIGHT), "rough.right", FeatureProperties(group=FeatureGroup.ROUGH))],
        )
        # Parallel to the length and far past the end of it, so the line where
        # the two planes cross runs nowhere near the solid.
        far = HalfSpace(
            normal=create_v3(scalar(0), scalar(0), scalar(1)), offset=scalar(9),
            feature_overrides=[FeatureOverride(HALF_SPACE_PLANE, "shoulder", FeatureProperties(group=FeatureGroup.SHOULDER_PLANE))],
        )
        edge = DerivedEdgeFeature.derive(
            OwnedFeatureHit(feature=body.get_declared_features()[0], owner=body),
            OwnedFeatureHit(feature=far.get_declared_features()[0], owner=far),
        )
        assert edge is not None, "the two planes do cross; that is the point"
        timber = Timber(length=scalar(1), size=create_v2(scalar(0.1), scalar(0.2)),
                        transform=Transform.identity())

        segment, absent = picking.edge_highlight_segments(edge, body, timber, body)

        assert segment is None
        assert absent, "an edge cropped away to nothing is not merely unknown"

    def test_an_edge_that_only_exists_within_tolerance_is_still_found(
            self, mortise_and_tenon_frame):
        """The reason the tolerance is there at all.

        Two faces count as meeting within the edge tolerance, so a real edge's
        line can sit a fraction outside the solids that formed it and clip away
        to nothing when clipped exactly. Those keep the tolerant span; only the
        exactly-clippable ones get the exact one.
        """
        from kumiki.csg.cutcsg import CSGFeatureType
        from kumiki.csg.triangles import triangulate_cutcsg

        cut_timber = _cut_timber_by_name(mortise_and_tenon_frame, "receiving_timber")
        local = cut_timber.render_timber_with_cuts_csg_local()
        found = 0
        for triangle in triangulate_cutcsg(local).mesh.triangles:
            for vertex in triangle:
                point = picking.to_v3([float(vertex[i]) for i in range(3)])
                for hit in local.find_all_features(point):
                    if hit.feature.feature_type() != CSGFeatureType.EDGE:
                        continue
                    segment, absent = picking.edge_highlight_segments(
                        hit.feature, hit.owner, cut_timber.timber, local)
                    assert not absent, f"{hit.feature.name} vanished"
                    assert segment is not None
                    found += 1
                    if found > 20:
                        return
        assert found > 0

    def test_the_timbers_own_edge_still_runs_its_full_length(self, mortise_and_tenon_frame):
        # The crop must not shorten an edge that really is that long.
        edge, owner, timber, root = self._declared_edge(
            mortise_and_tenon_frame, "rptw.front_left")

        segments, absent = picking.edge_highlight_segments(edge, owner, timber, root)

        assert not absent and segments is not None
        # Nothing cuts this corner, so it survives whole and in one piece.
        assert len(segments) == 1
        assert self._span_mm(segments) == pytest.approx(float(timber.length) * 1000, rel=0.01)

    def test_every_edge_on_a_real_timber_can_be_cropped(self, mortise_and_tenon_frame):
        """The tree walk should answer for everything a real timber is made of.

        None means it met a primitive it could not describe as half spaces, and
        the caller then falls back to lighting the triangles beside the line --
        the code that made a selected edge span a whole timber. Nothing here
        should reach it.
        """
        from kumiki.csg.cutcsg import DerivedEdgeFeature, OwnedFeatureHit, csg_children

        cut_timber = _cut_timber_by_name(mortise_and_tenon_frame, "butt_timber")
        local = cut_timber.render_timber_with_cuts_csg_local()
        nodes = {}
        stack = [local]
        while stack:
            node = stack.pop()
            for feature in node.get_declared_features():
                nodes.setdefault(feature.name, (feature, node))
            stack.extend(csg_children(node))

        checked = 0
        for a_name, (first, first_owner) in nodes.items():
            for b_name, (second, second_owner) in nodes.items():
                if a_name >= b_name:
                    continue
                edge = DerivedEdgeFeature.derive(
                    OwnedFeatureHit(feature=first, owner=first_owner),
                    OwnedFeatureHit(feature=second, owner=second_owner),
                )
                if edge is None:
                    continue
                segments, absent = picking.edge_highlight_segments(
                    edge, first_owner, cut_timber.timber, local)
                assert segments is not None or absent, (
                    f"{a_name} x {b_name} could not be cropped at all")
                checked += 1

        # Twelve: the shoulder against each of the timber's four long faces, the
        # four its tenon's cheeks make where they leave it at the shoulder --
        # the tenon's base -- and the end cut (side.0) against the four long faces. Not the shoulder against the timber's top: the rough
        # prism runs to infinity that way, so there is no face there for an edge
        # to be against, and derive says so rather than handing back an edge that
        # locates to nothing. Nor the shoulder against the tenon's tip: the two
        # planes are parallel, so they meet in no line.
        assert checked == 12, f"expected the shoulder, tenon base and end cut edges, got {checked}"


class TestAnArrisStopsWhereTheSurfaceDoes:
    """An arris runs along the face of the piece, never buried inside it.

    The cutter that shapes a tenon is extended back past the shoulder on
    purpose, so that an oblique shoulder comes out clean. Its arrises run back
    with it, into the shank -- where there is material all around them, and so
    no edge. Cropping to where there is MATERIAL keeps all of that: every
    arris of this tenon came back the full 198.8mm of the prism (202.8mm once
    a tolerant clip had padded both ends), instead of stopping at the
    shoulder. Cropping to where there is SURFACE is what it means.
    """

    @pytest.fixture(scope="class")
    def oblique_shoulder_frame(self):
        """A brace tenoned into a post: 45 degrees, so the shoulder is oblique.

        The square case cannot show this -- a perpendicular shoulder needs no
        back extension, so the prism stops at the shoulder anyway and a
        material crop happens to give the right answer.
        """
        from kumiki.construction import ButtJointTimberArrangement
        from kumiki.example_shavings import create_canonical_example_brace_joint_timbers
        from kumiki.joints.workshop.mixed import cut_mortise_and_tenon_joint
        from kumiki.timber import TimberEnd

        arrangement = create_canonical_example_brace_joint_timbers(create_v3(0, 0, 0))
        joint = cut_mortise_and_tenon_joint(
            arrangement=ButtJointTimberArrangement(
                butt_timber=arrangement.brace_timber,
                receiving_timber=arrangement.timber1,
                butt_timber_end=TimberEnd.BOTTOM,
            ),
            tenon_size=Matrix([inches(2), inches(2)]),
            tenon_length=inches(5),
            mortise_depth=inches(3),
        )
        return Frame.from_joints([joint])

    def _tenon_arris(self, frame, name):
        from kumiki.csg.cutcsg import csg_children

        cut_timber = _cut_timber_by_name(frame, "brace_timber")
        local = cut_timber.render_timber_with_cuts_csg_local()
        stack = [local]
        while stack:
            node = stack.pop()
            if getattr(node.label, "name", None) == "tenon":
                for feature in node.get_declared_features():
                    if feature.name == name:
                        return feature, node, cut_timber.timber, local
            stack.extend(csg_children(node))
        raise AssertionError(f"no feature named {name!r} on the tenon")

    def _lengths_mm(self, segments):
        return sorted(round(math.dist(s["start"], s["end"]) * 1000, 2)
                      for s in segments)

    @pytest.mark.parametrize("name, expected_mm", [
        # 5" of tenon measured at the centreline, and a shoulder at 45 degrees
        # to the tenon's axis: each arris sits 1" off that centreline in the
        # height axis, so the shoulder meets it an inch early on one side and
        # an inch late on the other. 4" and 6", twice each.
        ("arris.0", 101.6),
        ("arris.1", 101.6),
        ("arris.2", 152.4),
        ("arris.3", 152.4),
    ])
    def test_a_tenons_arris_stops_at_the_shoulder(
            self, oblique_shoulder_frame, name, expected_mm):
        feature, owner, timber, root = self._tenon_arris(oblique_shoulder_frame, name)

        segments, absent = picking.edge_highlight_segments(feature, owner, timber, root)

        assert not absent
        assert self._lengths_mm(segments) == pytest.approx([expected_mm], abs=0.01)

    def test_the_tenons_tip_is_exactly_its_own_cross_section(
            self, oblique_shoulder_frame):
        """Not a hair over.

        These four are entirely on the surface either way, so they are here for
        the other half of the bug: a declared arris lies IN two of its own
        prism's faces, the exact clip mistook that for lying outside them, and
        every one of them was drawn by a 2mm-tolerant clip that pushed both
        ends out. 50.8mm of tenon read as 54.8mm.
        """
        for name in ("arris.8", "arris.9", "arris.10", "arris.11"):
            feature, owner, timber, root = self._tenon_arris(oblique_shoulder_frame, name)

            segments, absent = picking.edge_highlight_segments(
                feature, owner, timber, root)

            assert not absent, name
            assert self._lengths_mm(segments) == pytest.approx(
                [float(inches(2)) * 1000], abs=0.01), name

    def test_the_back_of_the_cutter_is_not_an_edge_at_all(
            self, oblique_shoulder_frame):
        """Where the extension ends, buried in the shank.

        The prism has a cap back there and four arrises around it, and they are
        inside solid wood. Absent, not merely short -- there is no stretch of
        them anywhere on the piece.
        """
        for name in ("arris.4", "arris.5", "arris.6", "arris.7"):
            feature, owner, timber, root = self._tenon_arris(oblique_shoulder_frame, name)

            segments, absent = picking.edge_highlight_segments(
                feature, owner, timber, root)

            assert segments is None, name
            assert absent, name

    def test_every_reported_stretch_is_really_on_the_surface(
            self, oblique_shoulder_frame):
        """The property the whole change is for, asked of the solid itself.

        is_point_on_boundary is the independent answer here: it is not how the
        segments are worked out, so agreeing with it is evidence rather than a
        tautology.
        """
        from kumiki.csg.cutcsg import CSGFeatureType, csg_children

        cut_timber = _cut_timber_by_name(oblique_shoulder_frame, "brace_timber")
        root = cut_timber.render_timber_with_cuts_csg_local()
        checked = 0
        stack = [root]
        while stack:
            node = stack.pop()
            stack.extend(csg_children(node))
            for feature in node.get_declared_features():
                if feature.feature_type() != CSGFeatureType.EDGE:
                    continue
                segments, _ = picking.edge_highlight_segments(
                    feature, node, cut_timber.timber, root)
                for segment in segments or []:
                    start = picking.to_v3(segment["start"])
                    end = picking.to_v3(segment["end"])
                    for fraction in (0.15, 0.5, 0.85):
                        local = cut_timber.timber.transform.global_to_local(
                            start + (end - start) * scalar(repr(fraction)))
                        assert root.is_point_on_boundary(local, eps=scalar("1e-7")), (
                            f"{feature.name} reports a stretch that is not on the piece")
                        checked += 1
        assert checked > 0


class TestAHousingsInsideEdgeOnAPitchedRafter:
    """A cross lap's inside edge is the crossing prism's own arris, lying exactly on the cut.

    Off axis, float error puts it a few nanometres off that surface, and an exact clip
    lost it entirely: picked, then nothing drawn (oscarshed's top plates).
    """

    def test_it_is_picked_and_drawn(self):
        from kumiki import (CrossJointTimberArrangement, CutTimber, create_timber, create_v2,
                            cross_product, cut_plain_cross_lap_house_joint, mm, safe_normalize_vector)
        from kumiki.csg.cutcsg import CSGFeatureType

        plate = create_timber(bottom_position=create_v3(mm(-500), 0, 0), length=mm(1000),
                              size=create_v2(mm(100), mm(150)), length_direction=create_v3(1, 0, 0),
                              width_direction=create_v3(0, 1, 0), ticket="plate")
        # A 5:12 rafter across the plate, its underside let 40mm into the plate's top.
        up = safe_normalize_vector(create_v3(0, 12, 5))
        down = safe_normalize_vector(cross_product(up, create_v3(1, 0, 0)))
        centre = create_v3(0, 0, mm(35)) - down * mm(50)
        rafter = create_timber(bottom_position=centre - up * mm(500), length=mm(1000),
                               size=create_v2(mm(100), mm(100)), length_direction=up,
                               width_direction=create_v3(1, 0, 0), ticket="rafter")
        joint = cut_plain_cross_lap_house_joint(CrossJointTimberArrangement(timber1=plate, timber2=rafter))
        root = CutTimber(plate, cuts=[joint.cuttings["timberA"]]).render_timber_with_cuts_csg_local()

        # Where the housing's floor meets its wall, across the middle of the plate.
        local = plate.transform.global_to_local(create_v3(mm(50), 0, mm(35)))
        best = picking.features_at_point(root, Float3.of(local), PICK_EPS)[0]
        assert best.feature.feature_type() == CSGFeatureType.EDGE

        segments, absent = picking.edge_highlight_segments(best.feature, best.owner, plate, root)

        assert not absent and segments, "the inside edge was picked but nothing was drawn"
        start, end = picking.to_v3(segments[0]["start"]), picking.to_v3(segments[0]["end"])
        assert abs(float((end - start).norm()) - 0.1 / float(12 / 13)) < 1e-3, "it runs across the plate"


class TestTheRayReachesASegment:
    """The snap test behind picking a feature that lies in a void.

    Plain geometry, so it is tested as plain geometry: the closest approach of a
    ray and a segment, clamped to the segment and to what is in front of the
    ray's origin.
    """

    ENDS = ([0.0, 0.0, 0.0], [0.0, 0.0, 10.0])

    def _reaches(self, origin, direction, tolerance):
        return picking.ray_reaches_segment(
            origin, runner._normalize(direction), self.ENDS, tolerance)

    def test_a_ray_straight_through_it_reaches_it(self):
        assert self._reaches([5, 0, 5], [-1, 0, 0], 0.01)

    def test_a_ray_that_misses_by_less_than_the_tolerance_reaches_it(self):
        assert self._reaches([5, 0.5, 5], [-1, 0, 0], 1.0)

    def test_a_ray_that_misses_by_more_does_not(self):
        """A snap, not a magnet."""
        assert not self._reaches([5, 0.5, 5], [-1, 0, 0], 0.1)

    def test_it_is_bounded_by_the_segment_not_the_line(self):
        """Past the end, so a peg hole is not selectable from off the timber."""
        assert self._reaches([5, 0, 10], [-1, 0, 0], 0.01)
        assert not self._reaches([5, 0, 20], [-1, 0, 0], 1.0)

    def test_a_ray_pointing_away_does_not_reach_it(self):
        """Behind the origin is behind the camera."""
        assert not self._reaches([5, 0, 5], [1, 0, 0], 0.01)

    def test_a_parallel_ray_is_measured_from_the_middle(self):
        assert self._reaches([0, 0.5, -5], [0, 0, 1], 1.0)
        assert not self._reaches([0, 0.5, -5], [0, 0, 1], 0.1)

    def test_a_ray_down_the_segment_itself_reaches_it(self):
        assert self._reaches([0, 0, -5], [0, 0, 1], 0.01)

    def test_a_segment_of_no_length_is_not_reachable(self):
        assert not picking.ray_reaches_segment(
            [0, 0, 0], [0, 0, 1], ([1.0, 1.0, 1.0], [1.0, 1.0, 1.0]), 100.0)


class TestTheRayFromThePayload:
    """Turning what the viewer sent into the timber's own space."""

    def _identity(self):
        from kumiki.rule import Transform
        return picking.LocalFrame.of(Transform.identity())

    def test_no_ray_is_not_a_fault(self):
        """A pick can be made without one -- everything on a surface still works."""
        rot = self._identity()
        assert runner._local_ray_from_payload({}, rot) is None
        assert runner._local_ray_from_payload({"ray": None}, rot) is None

    def test_a_malformed_ray_is_declined_rather_than_guessed_at(self):
        rot = self._identity()
        for ray in ({"origin": [0, 0, 0]}, {"origin": [0, 0], "direction": [0, 0, 1]},
                    {"origin": "nope", "direction": [0, 0, 1]}):
            assert runner._local_ray_from_payload({"ray": ray}, rot) is None

    def test_the_direction_is_rotated_but_not_moved(self):
        """A direction has no position; offsetting it would tilt the ray."""
        from kumiki.rule import Transform, create_v3, Orientation
        transform = Transform(position=create_v3(10, 20, 30),
                              orientation=Orientation.identity())
        rot = picking.LocalFrame.of(transform)
        origin, direction = runner._local_ray_from_payload(
            {"ray": {"origin": [10, 20, 35], "direction": [0, 0, 1]}}, rot)

        assert [round(c, 6) for c in origin] == [0, 0, 5]
        assert [round(c, 6) for c in direction] == [0, 0, 1]


class TestPickingAlongTheRay:
    """Aiming down a bore selects its centre line.

    A hit point is on a surface, and a bore's axis is the bore's RADIUS from
    every surface the bore has -- so no tolerance on the point can ever reach
    it. The ray can, because the pointer goes through the middle of the hole on
    its way to whatever it struck.
    """

    def _slot(self, frame):
        from kumiki.csg.cutcsg import CylinderAxisFeature, csg_children

        cut_timber = _cut_timber_by_name(frame, "butt_timber")
        timber = cut_timber.timber
        local = cut_timber.render_timber_with_cuts_csg_local()

        axis = owner = None
        def walk(node):
            nonlocal axis, owner
            for feature in node.get_declared_features():
                if isinstance(feature, CylinderAxisFeature):
                    axis, owner = feature, node
            for child in csg_children(node):
                walk(child)
        walk(local)
        assert axis is not None, "the pegged fixture has no peg hole axis"

        vertices = []
        nearest = None
        line = axis.locate_simple_unbounded(owner)
        for triangle in triangulate_cutcsg(local).mesh.triangles:
            for vertex in triangle:
                local_point = [float(vertex[i]) for i in range(3)]
                world = timber.transform.local_to_global(picking.to_v3(local_point))
                vertices.extend([float(world[i, 0]) for i in range(3)])
                offset = picking.to_v3(local_point) - line.point
                along = offset - line.direction * (offset.T * line.direction)[0, 0]
                radial = math.sqrt(float((along.T * along)[0, 0]))
                if nearest is None or radial < nearest[0]:
                    nearest = (radial, [float(world[i, 0]) for i in range(3)])

        mesh = {"vertices": vertices, "indices": list(range(len(vertices) // 3))}

        class Slot:
            analysis = None
            mesh_cache = {"butt_timber": {
                "local_csg": local, "cut_timber": cut_timber, "mesh": mesh}}

        class State:
            _active = Slot()

        return State(), Slot(), axis, owner, timber, nearest

    def _aim(self, axis, owner, timber, sideways):
        """A ray down the bore, *sideways* metres off its centre line."""
        ends = axis.declared_ends(owner)
        start = timber.transform.local_to_global(ends[0])
        end = timber.transform.local_to_global(ends[1])
        direction = [float(end[i, 0] - start[i, 0]) for i in range(3)]
        length = math.sqrt(sum(c * c for c in direction))
        direction = [c / length for c in direction]
        # Any perpendicular will do to step off the line.
        seed = [0, 0, 1] if abs(direction[2]) < 0.9 else [1, 0, 0]
        across = [
            direction[1] * seed[2] - direction[2] * seed[1],
            direction[2] * seed[0] - direction[0] * seed[2],
            direction[0] * seed[1] - direction[1] * seed[0],
        ]
        across_length = math.sqrt(sum(c * c for c in across))
        across = [c / across_length for c in across]
        origin = [float(start[i, 0]) - direction[i] * 0.5 + across[i] * sideways
                  for i in range(3)]
        return {"origin": origin, "direction": direction}

    def _pick(self, frame, sideways=None):
        state, slot, axis, owner, timber, nearest = self._slot(frame)
        payload = {
            "memberKey": "butt_timber",
            # What a raycast down the hole actually strikes: the bore wall.
            "point": nearest[1],
            "currentPath": [], "ctrlClick": False,
            "tolerances": {"edge": 0.002, "point": 0.004},
        }
        if sideways is not None:
            payload["ray"] = self._aim(axis, owner, timber, sideways)
        return runner._handle_find_csg_at_point(state, payload, slot), axis, owner

    def test_the_surface_is_a_whole_bore_radius_from_the_axis(self, pegged_mortise_and_tenon_frame):
        """The premise of this whole class, pinned.

        The nearest the rendered mesh ever comes to the axis is the bore's own
        radius -- necessarily, since the barrel IS that surface. A pick built on
        the hit point cannot reach the middle however generous its tolerance,
        which is why the ray had to be sent at all.
        """
        _state, _slot, _axis, owner, _timber, nearest = self._slot(pegged_mortise_and_tenon_frame)
        # rel, because the barrel is triangulated as a polygon: its vertices sit
        # a facet's worth inside the true radius.
        assert nearest[0] == pytest.approx(float(owner.radius), rel=1e-3)
        assert nearest[0] > float(picking.edge_tolerance())

    def test_without_a_ray_the_axis_is_not_even_a_candidate(self, pegged_mortise_and_tenon_frame):
        result, _axis, _owner = self._pick(pegged_mortise_and_tenon_frame)
        labels = [candidate["label"] for candidate in result["candidates"]]
        assert "peg_hole_axis" not in labels
        assert result["featureLabel"] != "peg_hole_axis"

    def test_aiming_down_the_bore_selects_the_axis(self, pegged_mortise_and_tenon_frame):
        result, _axis, _owner = self._pick(pegged_mortise_and_tenon_frame, sideways=0.001)
        assert result["featureLabel"] == "peg_hole_axis"
        assert result["featureType"] == "EDGE"
        assert "peg_hole_axis" in [c["label"] for c in result["candidates"]]

    def test_aiming_wide_of_it_does_not(self, pegged_mortise_and_tenon_frame):
        """3mm off, outside the 2mm edge tolerance: a snap, not a magnet."""
        result, _axis, _owner = self._pick(pegged_mortise_and_tenon_frame, sideways=0.003)
        assert result["featureLabel"] != "peg_hole_axis"

    def test_the_selected_axis_is_measurable(self, pegged_mortise_and_tenon_frame):
        """A line to measure against, and a reference that can be written down."""
        result, _axis, _owner = self._pick(pegged_mortise_and_tenon_frame, sideways=0.001)
        assert result["geometry"]["kind"] == "line"
        assert result["at"] is not None
        assert result["reference"] is not None
        assert result["reference"]["feature"] == "peg_hole_axis"

    def test_it_draws_as_a_line_the_length_of_the_bore(self, pegged_mortise_and_tenon_frame):
        """Not cropped to the cut solid: the axis lies in the void the bore made,
        so clipping it to what the cuts left would report it absent."""
        result, axis, owner = self._pick(pegged_mortise_and_tenon_frame, sideways=0.001)
        segments = result.get("highlightEdgeSegments")

        assert segments and len(segments) == 1
        drawn = math.sqrt(sum(
            (segments[0]["end"][i] - segments[0]["start"][i]) ** 2 for i in range(3)))
        bore = owner
        assert drawn == pytest.approx(float(bore.end_distance - bore.start_distance))

    def test_it_lights_no_triangles(self, pegged_mortise_and_tenon_frame):
        """It has no surface; the line IS the highlight."""
        result, _axis, _owner = self._pick(pegged_mortise_and_tenon_frame, sideways=0.001)
        assert result["highlightMesh"]["vertices"] == []


class TestResolvingADerivedEdge:
    """A picked edge, written down and found again.

    An edge is not among any node's declared features, so there is nothing to
    look up by name: the reference names its two parent faces and the edge is
    derived again from them.
    """

    def _picked_edge(self, frame):
        from kumiki.csg.cutcsg import CSGFeatureType
        from kumiki.csg.triangles import triangulate_cutcsg

        # The tenon timber: a derived edge needs two features whose groups
        # pair, and the shoulder against the timber's own faces is the only
        # such pairing in the library.
        cut_timber = _cut_timber_by_name(frame, "butt_timber")
        local = cut_timber.render_timber_with_cuts_csg_local()
        for triangle in triangulate_cutcsg(local).mesh.triangles:
            for vertex in triangle:
                point = picking.to_v3([float(vertex[i]) for i in range(3)])
                for hit in local.find_all_features(point):
                    # Derived specifically: a timber's own arris is an edge as
                    # well, and a declared one, with no parents to name.
                    if (hit.feature.feature_type() == CSGFeatureType.EDGE
                            and getattr(hit.feature, "a", None) is not None):
                        return local, hit.feature
        raise AssertionError("no derived edge found on the finished surface")

    def _reference(self, frame, local, derived, member_key, kind="EDGE"):
        from kumiki.identity import DerivedFeaturePath, FeatureRef, ResolvedTimberPath

        positions = picking.node_positions(local)
        return DerivedFeaturePath(
            timber=ResolvedTimberPath.parse(member_key),
            a=FeatureRef(tuple(positions[id(derived.parents[0].owner)][2]), derived.parents[0].feature.name),
            b=FeatureRef(tuple(positions[id(derived.parents[1].owner)][2]), derived.parents[1].feature.name),
            kind=kind,
        )

    def test_a_picked_edge_resolves_to_a_place(self, mortise_and_tenon_frame):
        entries, _ = runner._assign_member_keys(mortise_and_tenon_frame)
        # The same timber _picked_edge took the edge from, or the reference
        # names a tree the edge is not in.
        entry = next(e for e in entries if "butt" in e["memberKey"])
        local, edge = self._picked_edge(mortise_and_tenon_frame)
        reference = self._reference(mortise_and_tenon_frame, local, edge, entry["memberKey"])

        resolved = _resolve_anchor(runner,
            mortise_and_tenon_frame, runner.serialize_feature_path(reference))

        assert resolved is not None, f"{reference.describe()} did not resolve"
        assert resolved["at"] is not None
        assert resolved["geometry"]["kind"] == "line"

    def test_a_picked_point_resolves_to_a_place(self, mortise_and_tenon_frame):
        """The same round trip for a derived POINT, which names an edge and a face.

        A mortise and tenon leaves four of them: the corners where the shoulder
        plane crosses the tenon timber's four long arrises.
        """
        from kumiki.csg.cutcsg import CSGFeatureType, DerivedPointFeature
        from kumiki.csg.triangles import triangulate_cutcsg

        entries, _ = runner._assign_member_keys(mortise_and_tenon_frame)
        entry = next(e for e in entries if "butt" in e["memberKey"])
        cut_timber = _cut_timber_by_name(mortise_and_tenon_frame, "butt_timber")
        local = cut_timber.render_timber_with_cuts_csg_local()

        found = None
        for triangle in triangulate_cutcsg(local).mesh.triangles:
            for vertex in triangle:
                point = picking.to_v3([float(vertex[i]) for i in range(3)])
                for hit in local.find_all_features(point):
                    if isinstance(hit.feature, DerivedPointFeature):
                        found = hit.feature
                        break
                if found is not None:
                    break
            if found is not None:
                break
        assert found is not None, "no derived point found on the finished surface"

        reference = self._reference(
            mortise_and_tenon_frame, local, found, entry["memberKey"], kind="POINT")
        wire = runner.serialize_feature_path(reference)
        assert wire["kind"] == "point" and wire["type"] == "POINT"
        assert runner.deserialize_feature_path(wire).identity() == reference.identity()

        resolved = _resolve_anchor(runner, mortise_and_tenon_frame, wire)
        assert resolved is not None, f"{reference.describe()} did not resolve"
        assert resolved["at"] is not None
        assert resolved["geometry"]["kind"] == "point"

    def test_an_edge_and_a_point_from_one_pair_are_two_references(self, mortise_and_tenon_frame):
        """The kind is part of the identity, not inferred from the parents."""
        entries, _ = runner._assign_member_keys(mortise_and_tenon_frame)
        entry = next(e for e in entries if "butt" in e["memberKey"])
        local, edge = self._picked_edge(mortise_and_tenon_frame)
        as_edge = self._reference(mortise_and_tenon_frame, local, edge, entry["memberKey"])
        as_point = self._reference(
            mortise_and_tenon_frame, local, edge, entry["memberKey"], kind="POINT")

        assert as_edge.identity() != as_point.identity()

    def test_a_parent_that_is_gone_breaks_the_reference(self, mortise_and_tenon_frame):
        # Rather than resolving to whichever edge happens to be nearby.
        from kumiki.identity import DerivedFeaturePath, FeatureRef, ResolvedTimberPath

        entries, _ = runner._assign_member_keys(mortise_and_tenon_frame)
        entry = next(e for e in entries if "receiving" in e["memberKey"])
        local, edge = self._picked_edge(mortise_and_tenon_frame)
        good = self._reference(mortise_and_tenon_frame, local, edge, entry["memberKey"])
        broken = DerivedFeaturePath(
            timber=good.timber, a=good.a,
            b=FeatureRef(good.b.csg_path, "renamed_since"),
        )

        assert _resolve_anchor(runner,
            mortise_and_tenon_frame, runner.serialize_feature_path(broken)) is None

    def test_the_timbers_own_body_is_reachable(self, mortise_and_tenon_frame):
        # One parent of nearly every edge is a face of the body, which is the
        # base of the rendered Difference rather than one of the cuts.
        cut_timber = _cut_timber_by_name(mortise_and_tenon_frame, "receiving_timber")

        body = timber_body_csg(cut_timber)

        assert body is not None
        assert any(f.name.startswith("rptw.") for f in body.get_declared_features())


class TestSameNamedSiblings:
    """Two nodes under one parent sharing a label.

    A keyed lap joint cuts two key_slots, and until every path segment carried
    an occurrence they had the same path -- so a reference to the second one
    silently resolved to the first. The joint segment alone was not enough:
    both slots are inside the same cut.
    """

    def _frame(self):
        import sys
        from pathlib import Path as _Path

        sys.path.insert(0, str(_Path(__file__).resolve().parent.parent))
        from patterns.corner.mitered_and_keyed_lap_joint_patterns import create_mitered_and_keyed_lap_joint_example

        return create_mitered_and_keyed_lap_joint_example()

    def _tree_paths(self, frame, label):
        cut_timber = next(ct for ct in frame.cut_timbers
                          if ct.timber.ticket.path == "timber_A")
        tree = runner.serialize_cut_csg_tree(cut_timber)["tree"]
        found, stack = [], [tree]
        while stack:
            node = stack.pop()
            if node["label"] == label:
                found.append(tuple(node["path"]))
            stack.extend(node["children"])
        return cut_timber, sorted(found)

    def test_two_key_slots_get_different_paths(self):
        _cut_timber, paths = self._tree_paths(self._frame(), "key_slot")

        assert len(paths) == 2, f"expected two key_slots, got {paths}"
        assert paths[0] != paths[1]
        # The first is bare, which reads as #0; only the second needs saying.
        assert not paths[0][-1].endswith("#1") and paths[1][-1].endswith("#1")

    def test_each_path_resolves_to_its_own_node(self):
        # The point of the numbering: not merely different strings, but
        # different nodes. First-wins would have returned the same one twice.
        cut_timber, paths = self._tree_paths(self._frame(), "key_slot")
        local = cut_timber.render_timber_with_cuts_csg_local()

        first = picking.resolve_csg_at_path(local, list(paths[0]))
        second = picking.resolve_csg_at_path(local, list(paths[1]))

        assert first is not None and second is not None
        assert first is not second

    def test_an_occurrence_past_the_end_finds_nothing(self):
        cut_timber, paths = self._tree_paths(self._frame(), "key_slot")
        local = cut_timber.render_timber_with_cuts_csg_local()
        beyond = list(paths[0][:-1]) + [paths[0][-1].split("#")[0] + "#7"]

        roots, labels = roots_for_path(cut_timber, tuple(beyond))
        found = [find_csg_by_labels(root, labels) for root in roots]

        assert all(node is None for node in found)


class TestPickYieldsAMeasurementReference:
    """What a pick hands back for a measurement to hold.

    Only the runner can build this: a path means nothing without the CSG it is
    read against, and a derived edge is not a declared feature at all, so it has
    to name the two faces that form it.
    """

    def _pick_at(self, frame, member, predicate):
        from kumiki.csg.triangles import triangulate_cutcsg

        cut_timber = _cut_timber_by_name(frame, member)
        local = cut_timber.render_timber_with_cuts_csg_local()
        for triangle in triangulate_cutcsg(local).mesh.triangles:
            for vertex in triangle:
                point = picking.to_v3([float(vertex[i]) for i in range(3)])
                for hit in local.find_all_features(point):
                    if predicate(hit.feature):
                        return local, hit.feature
        raise AssertionError("no such feature on the finished surface")

    def test_a_face_pick_references_that_face(self, mortise_and_tenon_frame):
        from kumiki.csg.cutcsg import CSGFeatureType

        local, feature = self._pick_at(
            mortise_and_tenon_frame, "receiving_timber",
            lambda f: f.feature_type() == CSGFeatureType.FACE and f.name.startswith("mortise"))

        reference = runner._pick_reference(
            local, "receiving_timber#0", ["mortise_and_tenon", "mortise_hole"],
            feature.name, "FACE", None)

        assert reference["timber"] == "receiving_timber#0"
        assert reference["feature"] == feature.name
        assert reference.get("kind") != "edge"

    def test_an_edge_pick_references_both_its_parents(self, mortise_and_tenon_frame):
        from kumiki.csg.cutcsg import CSGFeatureType

        local, edge = self._pick_at(
            mortise_and_tenon_frame, "butt_timber",
            lambda f: (f.feature_type() == CSGFeatureType.EDGE
                       and getattr(f, "a", None) is not None))

        reference = runner._pick_reference(
            local, "butt_timber#0", [], edge.name, "EDGE", edge)

        assert reference["kind"] == "edge"
        assert {reference["a"]["feature"], reference["b"]["feature"]} == {
            edge.a.feature.name, edge.b.feature.name}

    def test_the_reference_resolves_back_to_a_place(self, mortise_and_tenon_frame):
        # The round trip that matters: what a pick writes down, resolve_anchor
        # finds again.
        from kumiki.csg.cutcsg import CSGFeatureType

        local, edge = self._pick_at(
            mortise_and_tenon_frame, "butt_timber",
            lambda f: (f.feature_type() == CSGFeatureType.EDGE
                       and getattr(f, "a", None) is not None))
        reference = runner._pick_reference(
            local, "butt_timber#0", [], edge.name, "EDGE", edge)

        resolved = _resolve_anchor(runner, mortise_and_tenon_frame, reference)

        assert resolved is not None and resolved["at"] is not None

    def test_a_pick_still_drilling_down_references_nothing(self, mortise_and_tenon_frame):
        # No feature reached yet, so there is nothing to measure to.
        assert runner._pick_reference(None, "t#0", ["cut"], None, None, None) is None


class TestHoveringOverAFeature:
    """What the pointer is over: the answer a click would give, without clicking.

    Deliberately the same code as a click. An outline drawn from the CSG was
    cheaper and wrong in a way that showed -- a face with mortises through it
    outlined as a whole rectangle over the openings -- so hover asks the same
    question and the viewer draws the answer differently.
    """

    def _slot(self, frame, member):
        from kumiki.csg.triangles import triangulate_cutcsg

        cut_timber = _cut_timber_by_name(frame, member)
        timber = cut_timber.timber
        local = cut_timber.render_timber_with_cuts_csg_local()
        vertices = []
        for triangle in triangulate_cutcsg(local).mesh.triangles:
            for vertex in triangle:
                world = timber.transform.local_to_global(
                    picking.to_v3([float(vertex[i]) for i in range(3)]))
                vertices.extend([float(world[i, 0]) for i in range(3)])
        mesh = {"vertices": vertices, "indices": list(range(len(vertices) // 3))}

        class Slot:
            analysis = None
            mesh_cache = {member: {"local_csg": local, "cut_timber": cut_timber, "mesh": mesh}}

        class State:
            _active = Slot()

        return State(), Slot(), local, cut_timber

    def _a_point_on(self, local, cut_timber, predicate):
        """A surface point where the wanted kind of feature is the best answer.

        Least specific place first -- a triangle's centroid is on a face and
        nothing else, a midpoint on an arris is on an edge, and only a mesh
        vertex is on a corner. Asking in that order is what makes the point
        found also the point where that kind ANSWERS: every feature at a corner
        includes a face and an edge, but a corner answers with its vertex.
        """
        from kumiki.csg.triangles import triangulate_cutcsg

        timber = cut_timber.timber
        for triangle in triangulate_cutcsg(local).mesh.triangles:
            corners = [[float(vertex[i]) for i in range(3)] for vertex in triangle]
            centroid = [sum(c[i] for c in corners) / 3.0 for i in range(3)]
            halfway = [[(a[i] + b[i]) / 2 for i in range(3)]
                       for a, b in ((corners[0], corners[1]), (corners[1], corners[2]),
                                    (corners[2], corners[0]))]
            for local_pt in [centroid] + halfway + corners:
                found = local.find_all_features(picking.to_v3(local_pt))
                if found and predicate(found[0].feature):
                    world = timber.transform.local_to_global(picking.to_v3(local_pt))
                    return [float(world[i, 0]) for i in range(3)]
        raise AssertionError("no such feature on the surface")

    def _hover(self, frame, member, predicate, **extra):
        state, slot, local, cut_timber = self._slot(frame, member)
        point = self._a_point_on(local, cut_timber, predicate)
        payload = {"memberKey": member, "point": point, "currentPath": [], "ctrlClick": False}
        payload.update(extra)
        return runner._handle_hover_feature_at_point(state, payload, slot)

    def _hover_until(self, frame, member, wanted, **extra):
        """Hover over surface points until one answers what is wanted.

        By the result rather than the feature under the point: a point on a
        face is often on one of its edges too, and an edge is the better answer
        there -- which is what a click does as well.
        """
        from kumiki.csg.triangles import triangulate_cutcsg

        state, slot, local, cut_timber = self._slot(frame, member)
        timber = cut_timber.timber
        for triangle in triangulate_cutcsg(local).mesh.triangles:
            # Centroids as well as corners. Every primitive names its own
            # arrises now, and a mesh vertex is exactly where arrises meet, so
            # a corner always answers EDGE -- correctly, but it means a caller
            # after a FACE would never find one. A centroid is interior to its
            # triangle and so on a face and nothing else.
            #
            # And edge midpoints, for the same reason one step further: a prism
            # names its CORNERS too, so a mesh vertex now answers POINT, and a
            # caller after an EDGE needs somewhere along an arris rather than at
            # either end of it.
            centroid = [
                sum(float(vertex[axis]) for vertex in triangle) / 3.0
                for axis in range(3)
            ]
            corners = [[float(vertex[i]) for i in range(3)] for vertex in triangle]
            halfway = [[(a[i] + b[i]) / 2 for i in range(3)]
                       for a, b in ((corners[0], corners[1]), (corners[1], corners[2]),
                                    (corners[2], corners[0]))]
            for vertex in corners + halfway + [centroid]:
                world = timber.transform.local_to_global(
                    picking.to_v3([float(vertex[i]) for i in range(3)]))
                payload = {"memberKey": member,
                           "point": [float(world[i, 0]) for i in range(3)],
                           "currentPath": [], "ctrlClick": False}
                payload.update(extra)
                result = runner._handle_hover_feature_at_point(state, payload, slot)
                if wanted(result):
                    return result
        raise AssertionError("nothing on the surface answered what was wanted")

    def test_a_face_answers_with_the_triangles_a_click_would_light(self, mortise_and_tenon_frame):
        result = self._hover_until(
            mortise_and_tenon_frame, "receiving_timber",
            lambda r: r["featureType"] == "FACE" and r["highlightMesh"]["vertices"])

        # Real triangles off the rendered mesh -- so a face with something cut
        # through it comes back with the hole missing, which is the whole point
        # of not drawing this from the CSG.
        assert len(result["highlightMesh"]["vertices"]) % 9 == 0
        assert result["featureLabel"] is not None

    def test_a_click_on_a_vertex_answers_with_the_derived_point(self, mortise_and_tenon_frame):
        """The whole path, as the viewer walks it: pick, type, reference.

        The tenon timber's shoulder crosses its four long arrises, and each
        crossing is a point nothing declares -- so this is a derived one all the
        way out to the reference a measurement would hold.
        """
        from kumiki.csg.cutcsg import DerivedPointFeature

        state, slot, local, cut_timber = self._slot(mortise_and_tenon_frame, "butt_timber")
        point = self._a_point_on(
            local, cut_timber, lambda f: isinstance(f, DerivedPointFeature))
        clicked = runner._handle_find_csg_at_point(state, {
            "memberKey": "butt_timber", "point": point,
            "currentPath": [], "ctrlClick": False,
        }, slot)

        assert clicked["featureType"] == "POINT"
        assert clicked["featureLabel"].startswith("shoulder\u00d7rptw.")

        reference = clicked["reference"]
        assert reference is not None
        assert reference["kind"] == "point" and reference["type"] == "POINT"
        assert reference["a"]["feature"] and reference["b"]["feature"]

        # And it resolves back to somewhere, which is what makes it measurable.
        resolved = _resolve_anchor(runner, mortise_and_tenon_frame, reference)
        assert resolved is not None
        assert resolved["geometry"]["kind"] == "point"

    def test_the_pick_log_is_off_unless_asked_for(self, mortise_and_tenon_frame, capsys, monkeypatch):
        """Hover asks this on every rest of the pointer, into a shared channel."""
        state, slot, local, cut_timber = self._slot(mortise_and_tenon_frame, "butt_timber")
        point = self._a_point_on(local, cut_timber, lambda f: True)
        payload = {"memberKey": "butt_timber", "point": point,
                   "currentPath": [], "ctrlClick": False}

        monkeypatch.delenv("KIGUMI_PICK_LOG", raising=False)
        runner._handle_find_csg_at_point(state, dict(payload), slot)
        assert "[pick]" not in capsys.readouterr().err

        monkeypatch.setenv("KIGUMI_PICK_LOG", "1")
        runner._handle_find_csg_at_point(state, dict(payload), slot)
        logged = capsys.readouterr().err
        assert "[pick]" in logged
        # Every candidate, not just the winner: the question it answers is
        # usually why something is NOT in the list.
        assert "declared" in logged or "derived" in logged

    def test_a_vertex_lights_no_triangles(self, mortise_and_tenon_frame):
        """A point has no surface to highlight, so the mesh walk is skipped.

        Without that, picking one sends the viewer the strip of triangles
        around the vertex, which reads as a smear rather than as a point.
        """
        from kumiki.csg.cutcsg import DerivedPointFeature

        state, slot, local, cut_timber = self._slot(mortise_and_tenon_frame, "butt_timber")
        point = self._a_point_on(
            local, cut_timber, lambda f: isinstance(f, DerivedPointFeature))
        clicked = runner._handle_find_csg_at_point(state, {
            "memberKey": "butt_timber", "point": point,
            "currentPath": [], "ctrlClick": False,
        }, slot)

        assert clicked["highlightMesh"]["vertices"] == []
        assert not clicked.get("highlightEdgeSegments")

    def test_it_is_the_same_answer_a_click_gives(self, mortise_and_tenon_frame):
        # Not a likeness of it. The only difference is what the viewer does
        # with it: another colour, and under the selection.
        from kumiki.csg.cutcsg import CSGFeatureType

        state, slot, local, cut_timber = self._slot(mortise_and_tenon_frame, "receiving_timber")
        point = self._a_point_on(local, cut_timber,
                                 lambda f: f.feature_type() == CSGFeatureType.FACE)
        payload = {"memberKey": "receiving_timber", "point": point,
                   "currentPath": [], "ctrlClick": False}

        hovered = runner._handle_hover_feature_at_point(state, dict(payload), slot)
        clicked = runner._handle_find_csg_at_point(state, dict(payload), slot)

        assert hovered["path"] == clicked["path"]
        assert hovered["featureLabel"] == clicked["featureLabel"]
        assert hovered["highlightMesh"] == clicked["highlightMesh"]
        # .get, because which of these a feature carries depends on its kind: a
        # face answers with triangles and no segments. Asking for both outright
        # only worked while the point found for a FACE was a mesh vertex, where
        # an edge was the real answer.
        assert hovered.get("highlightEdgeSegments") == clicked.get("highlightEdgeSegments")

    def test_an_edge_comes_back_as_a_line_to_draw(self, mortise_and_tenon_frame):
        from kumiki.csg.cutcsg import CSGFeatureType

        result = self._hover(
            mortise_and_tenon_frame, "receiving_timber",
            lambda f: f.feature_type() == CSGFeatureType.EDGE)


        assert result["featureType"] == "EDGE"
        segments = result["highlightEdgeSegments"]
        assert segments and all(s["start"] and s["end"] for s in segments)

    def test_it_says_what_a_measurement_would_hold(self, mortise_and_tenon_frame):
        # So the viewer can say whether this and whatever is already held could
        # be measured -- before the click, which is the point of hovering.
        from kumiki.csg.cutcsg import CSGFeatureType

        result = self._hover(
            mortise_and_tenon_frame, "receiving_timber",
            lambda f: f.feature_type() == CSGFeatureType.EDGE)


        assert result["reference"] is not None
        assert _resolve_anchor(runner, mortise_and_tenon_frame, result["reference"]) is not None

    def test_it_drills_from_where_the_selection_already_is(self, mortise_and_tenon_frame):
        # Hover has to follow the same rules as clicking, or it shows something
        # a click would not do. Held path and ctrl included: whatever they mean
        # to a click, they mean the same here.
        state, slot, local, cut_timber = self._slot(mortise_and_tenon_frame, "receiving_timber")
        point = self._a_point_on(local, cut_timber, lambda f: True)
        payload = {"memberKey": "receiving_timber", "point": point,
                   "currentPath": ["mortise_and_tenon"], "ctrlClick": True}

        hovered = runner._handle_hover_feature_at_point(state, dict(payload), slot)
        clicked = runner._handle_find_csg_at_point(state, dict(payload), slot)

        assert hovered["path"] == clicked["path"]
        assert hovered["nodeLabel"] == clicked["nodeLabel"]

    def test_an_unknown_member_is_refused(self):
        class Slot:
            analysis = None
            mesh_cache = {}

        class State:
            _active = Slot()

        with pytest.raises(ValueError, match="Unknown memberKey"):
            runner._handle_hover_feature_at_point(
                State(), {"memberKey": "nope", "point": [0, 0, 0]}, Slot())

    def test_the_command_answers_through_the_runner_protocol(self, mortise_and_tenon_frame):
        # The dispatch, not just the handler: a command the protocol does not
        # know about is a viewer that silently never hovers.
        state, slot, local, cut_timber = self._slot(mortise_and_tenon_frame, "receiving_timber")
        point = self._a_point_on(local, cut_timber, lambda f: True)

        class Runner:
            _active = slot

        original = runner._resolve_slot
        runner._resolve_slot = lambda state, payload: slot
        try:
            _state, response, _stop = runner.handle_request(Runner(), {
                "id": "hover-1",
                "command": "hover_feature_at_point",
                "payload": {"memberKey": "receiving_timber", "point": point},
            })
        finally:
            runner._resolve_slot = original

        assert response.get("ok") is not False, response
        result = response.get("result") or response.get("payload") or {}
        assert result.get("highlightMesh") is not None, response


class TestTheBroadphase:
    """Rejecting triangles by a box before asking the CSG about them."""

    def test_an_edge_lights_no_triangles_and_does_not_look_for_any(self):
        # The line is the edge's highlight. Without the early return the walk
        # still runs, comparing every triangle against a name no face answers
        # to, and arrives at nothing the slow way.
        from kumiki.csg.cutcsg import EmptyCSG

        verts, idx, matched, total = picking.extract_highlight_mesh(
            [0.0] * 9, [0, 1, 2], EmptyCSG(), picking.LocalFrame((Float3(1.0, 0, 0), Float3(0, 1.0, 0), Float3(0, 0, 1.0)), Float3(0.0, 0, 0)), 5e-4,
            feature_label="a\u00d7b", feature_type="EDGE")

        assert verts == [] and idx == [] and matched == 0
        assert total == 1

    def test_a_box_rejects_what_is_outside_it(self, mortise_and_tenon_frame):
        cut_timber = _cut_timber_by_name(mortise_and_tenon_frame, "receiving_timber")
        local = cut_timber.render_timber_with_cuts_csg_local()
        node = find_csg_by_labels(
            roots_for_path(cut_timber, ("mortise_hole",))[0][0], ("mortise_hole",))

        assert node is not None
        inside = picking.aabb_filter(node, 5e-4)

        assert inside is not None
        box = node.get_aabb()
        low = [float(v) for v in (box.min_x, box.min_y, box.min_z) if v is not None]
        high = [float(v) for v in (box.max_x, box.max_y, box.max_z) if v is not None]
        assert len(low) == len(high) == 3
        middle = [(a + b) / 2 for a, b in zip(low, high)]
        assert inside(Float3.of(middle))
        assert not inside(Float3.of([high[0] + 1.0, middle[1], middle[2]]))

    def test_an_unbounded_solid_cannot_be_filtered(self):
        # A half space has no box worth having, so the walk goes ahead
        # unfiltered rather than rejecting everything.
        from kumiki.csg.cutcsg import HalfSpace
        from kumiki.rule import create_v3, scalar

        unbounded = HalfSpace(normal=create_v3(scalar(0), scalar(0), scalar(1)),
                              offset=scalar(0))

        assert picking.aabb_filter(unbounded, 5e-4) is None

    def test_an_empty_solid_rejects_everything(self):
        from kumiki.csg.cutcsg import EmptyCSG

        rejects = picking.aabb_filter(EmptyCSG(), 5e-4)

        assert rejects is not None
        assert not rejects(Float3(0.0, 0.0, 0.0))

    def test_the_highlight_is_the_same_with_the_filter_as_without(self, mortise_and_tenon_frame, monkeypatch):
        # The point: faster, not different. A broadphase that changed the answer
        # would be a bug wearing an optimisation's clothes.
        from kumiki.csg.triangles import triangulate_cutcsg

        cut_timber = _cut_timber_by_name(mortise_and_tenon_frame, "receiving_timber")
        timber = cut_timber.timber
        local = cut_timber.render_timber_with_cuts_csg_local()
        verts = []
        for triangle in triangulate_cutcsg(local).mesh.triangles:
            for vertex in triangle:
                world = timber.transform.local_to_global(
                    picking.to_v3([float(vertex[i]) for i in range(3)]))
                verts.extend([float(world[i, 0]) for i in range(3)])
        indices = list(range(len(verts) // 3))
        rot = picking.LocalFrame.of(timber.transform)
        node = find_csg_by_labels(
            roots_for_path(cut_timber, ("mortise_hole",))[0][0], ("mortise_hole",))
        assert node is not None

        with_filter = picking.extract_highlight_mesh(
            verts, indices, node, rot, 5e-4, root_csg=local)

        monkeypatch.setattr(picking, "aabb_filter", lambda csg, eps: None)
        without = picking.extract_highlight_mesh(
            verts, indices, node, rot, 5e-4, root_csg=local)

        assert with_filter[0] == without[0]
        assert with_filter[2] == without[2]


class TestAFeatureOnALabelledRoot:
    """Pickable, and then never found again.

    Navigation records a label only when it steps ONTO a child, so a feature
    declared on a labelled ROOT comes back with an empty path. Refusing an empty
    path on a labelled node made every such feature selectable and then
    unresolvable -- a reference to it broke the moment anything looked it up.
    Rafters and other timbers whose root carries a label are the case.
    """

    def _labelled_root(self, frame):
        """A cut timber whose root carries a label AND declares features."""
        for cut_timber in frame.cut_timbers:
            roots, _ = roots_for_path(cut_timber, ())
            for root in roots:
                if picking.label_name(root) is not None and root.get_declared_features():
                    return cut_timber, root
        return None, None

    @pytest.fixture
    def rooted(self):
        from tests.testing_shavings import load_module

        root = Path(__file__).resolve().parent.parent
        return load_module(
            "labelled_root_fixture",
            root / "kigumi" / "test-fixtures" / "measured_frame.py",
        ).build_frame()

    def test_the_fixture_has_one_to_check(self, rooted):
        # Without this, every test below would pass by being about nothing.
        _, root = self._labelled_root(rooted)

        assert root is not None
        assert picking.label_name(root) is not None

    def test_an_empty_path_means_the_node_you_are_on(self, rooted):
        _, root = self._labelled_root(rooted)

        assert find_csg_by_labels(root, ()) is root

    def test_so_a_feature_it_declares_can_be_found_again(self, rooted):
        cut_timber, root = self._labelled_root(rooted)
        name = root.get_declared_features()[0].name

        found = find_declared_feature(
            cut_timber,
            runner.deserialize_feature_path(
                {"timber": cut_timber.name, "csgPath": [], "feature": name}).ref)

        assert found is not None
        assert found.feature.name == name


class TestChoosingAmongTheFeaturesAtAPoint:
    """Which feature under the pointer a pick takes, when several are there.

    The most specific one answers "what is this thing here" -- an edge beats the
    two faces that form it. While a measurement is being made that is the wrong
    default: holding a face and being handed the arris beside it means most
    hovers refuse, and the face you want is never the best answer anywhere,
    since it shows as a line and on that line the edge wins.
    """

    def _slot(self, frame, member):
        from kumiki.csg.triangles import triangulate_cutcsg

        cut_timber = _cut_timber_by_name(frame, member)
        timber = cut_timber.timber
        local = cut_timber.render_timber_with_cuts_csg_local()
        vertices = []
        for triangle in triangulate_cutcsg(local).mesh.triangles:
            for vertex in triangle:
                world = timber.transform.local_to_global(
                    picking.to_v3([float(vertex[i]) for i in range(3)]))
                vertices.extend([float(world[i, 0]) for i in range(3)])
        mesh = {"vertices": vertices, "indices": list(range(len(vertices) // 3))}

        class Slot:
            analysis = None
            mesh_cache = {member: {"local_csg": local, "cut_timber": cut_timber, "mesh": mesh}}

        class State:
            _active = Slot()

        return State(), Slot(), vertices

    def _at_an_edge(self, frame, member):
        state, slot, vertices = self._slot(frame, member)
        for point in self._places_to_try(vertices):
            payload = {"memberKey": member, "point": point,
                       "currentPath": [], "ctrlClick": False}
            first = runner._handle_find_csg_at_point(state, dict(payload), slot)
            if first.get("featureType") == "EDGE" and first.get("candidateCount", 0) > 1:
                return state, slot, payload, first
        raise AssertionError("no point offered an edge and something else")

    def _places_to_try(self, vertices):
        """Mesh vertices, then the midpoints between them.

        The vertices alone will not do: a mesh vertex is a CORNER of the solid,
        and a prism names its corners, so the most specific feature there is the
        point and not an edge. A midpoint along an arris is on the edge and not
        at either end of it.
        """
        points = [vertices[i:i + 3] for i in range(0, len(vertices), 3)]
        for point in points:
            yield point
        for one, other in zip(points, points[1:]):
            yield [(a + b) / 2 for a, b in zip(one, other)]

    def test_a_plain_pick_takes_the_most_specific_feature(self, mortise_and_tenon_frame):
        _state, _slot, _payload, first = self._at_an_edge(
            mortise_and_tenon_frame, "receiving_timber")

        assert first["featureType"] == "EDGE"

    def test_the_count_says_how_many_there_are_to_step_through(self, mortise_and_tenon_frame):
        _state, _slot, _payload, first = self._at_an_edge(
            mortise_and_tenon_frame, "receiving_timber")

        assert first["candidateCount"] >= 2

    def test_naming_one_outright_reaches_a_face(self, mortise_and_tenon_frame):
        state, slot, payload, first = self._at_an_edge(
            mortise_and_tenon_frame, "receiving_timber")

        second = runner._handle_find_csg_at_point(
            state, dict(payload, candidateIndex=1), slot)

        assert second["featureLabel"] != first["featureLabel"]
        assert second["reference"] is not None

    def test_a_named_choice_is_final(self, mortise_and_tenon_frame):
        """The preferences exist to guess what was meant, and it has been said.

        Letting them run anyway puts the most specific feature back, so stepping
        to a face landed on the arris again every time.
        """
        state, slot, payload, _first = self._at_an_edge(
            mortise_and_tenon_frame, "receiving_timber")
        hits = self._hits_at(mortise_and_tenon_frame, "receiving_timber", payload["point"])

        reached = [
            runner._handle_find_csg_at_point(
                state, dict(payload, candidateIndex=index), slot)["featureLabel"]
            for index in range(1, len(hits))
        ]

        assert reached == [hit.feature.name for hit in hits[1:]]

    def _hits_at(self, frame, member, point):
        from kumiki.csg.cutcsg import FeatureTestTolerances

        cut_timber = _cut_timber_by_name(frame, member)
        timber = cut_timber.timber
        local = cut_timber.render_timber_with_cuts_csg_local()
        rot = picking.LocalFrame.of(timber.transform)
        local_pt = rot.point([float(p) for p in point])
        return picking.features_at_point(
            local, local_pt, 5e-4, FeatureTestTolerances(face=5e-4))

    def test_a_chosen_face_can_still_be_measured_to(self, mortise_and_tenon_frame):
        # The point of reaching it.
        state, slot, payload, _first = self._at_an_edge(
            mortise_and_tenon_frame, "receiving_timber")

        second = runner._handle_find_csg_at_point(
            state, dict(payload, candidateIndex=1), slot)

        assert _resolve_anchor(runner, mortise_and_tenon_frame, second["reference"]) is not None


class TestWhatAPickCarriesBack:
    """Enough for the viewer to judge the pair without asking again."""

    def _first_pick(self, frame, member, extra=None):
        from kumiki.csg.triangles import triangulate_cutcsg

        cut_timber = _cut_timber_by_name(frame, member)
        timber = cut_timber.timber
        local = cut_timber.render_timber_with_cuts_csg_local()
        vertices = []
        for triangle in triangulate_cutcsg(local).mesh.triangles:
            for vertex in triangle:
                world = timber.transform.local_to_global(
                    picking.to_v3([float(vertex[i]) for i in range(3)]))
                vertices.extend([float(world[i, 0]) for i in range(3)])
        mesh = {"vertices": vertices, "indices": list(range(len(vertices) // 3))}

        class Slot:
            analysis = None
            mesh_cache = {member: {"local_csg": local, "cut_timber": cut_timber, "mesh": mesh}}

        class State:
            _active = Slot()

        for index in range(0, len(vertices), 3):
            payload = {"memberKey": member, "point": vertices[index:index + 3],
                       "currentPath": [], "ctrlClick": False, **(extra or {})}
            result = runner._handle_find_csg_at_point(State(), payload, Slot())
            if result.get("reference") and result.get("geometry"):
                return result
        raise AssertionError("no point resolved to a measurable feature")

    def test_it_carries_the_feature_s_own_geometry(self, mortise_and_tenon_frame):
        pick = self._first_pick(mortise_and_tenon_frame, "receiving_timber")

        assert pick["geometry"]["kind"] in {"plane", "line", "point"}

    def test_and_where_a_dimension_would_attach(self, mortise_and_tenon_frame):
        pick = self._first_pick(mortise_and_tenon_frame, "receiving_timber")

        assert pick["at"] is not None
        assert len(pick["at"]) == 3

    def test_the_anchor_is_the_one_a_saved_measurement_resolves_to(
            self, mortise_and_tenon_frame):
        # The viewer decides from this anchor whether a pair measures anything,
        # and the saved dimension attaches at the resolved one. Two answers, and
        # a pair accepted while hovering can be drawn reading zero.
        pick = self._first_pick(mortise_and_tenon_frame, "receiving_timber")

        resolved = _resolve_anchor(runner, mortise_and_tenon_frame, pick["reference"])

        assert pick["at"] == pytest.approx(resolved["at"])

    def test_a_first_pick_is_judged_about_nothing(self, mortise_and_tenon_frame):
        # No measurement is being made, which is a different answer from "this
        # pair admits nothing" -- and the viewer reads both. A plane needs both
        # ends and a camera, and a first pick has neither.
        pick = self._first_pick(mortise_and_tenon_frame, "receiving_timber")

        assert pick["verdict"] is None

    def test_a_second_pick_brings_the_plane_with_it(self, mortise_and_tenon_frame):
        held = {"kind": "plane", "normal": [0, 0, 1], "at": [0, 0, 0]}
        pick = self._first_pick(
            mortise_and_tenon_frame, "receiving_timber",
            {"heldGeometry": held, "heldAt": [0, 0, 0], "look": [0, 1, 0]})

        assert pick["verdict"] is not None
        assert pick["verdict"]["plane"] is not None
        assert len(pick["verdict"]["plane"]["normal"]) == 3

    def test_the_verdict_says_why_when_it_admits_nothing(
            self, mortise_and_tenon_frame):
        # Empty kinds and a reason, rather than a bare absence: the viewer draws
        # the refusal and says it, and both come from this one answer.
        held = {"kind": "plane", "normal": [0, 0, 1], "at": [0, 0, 0]}
        pick = self._first_pick(
            mortise_and_tenon_frame, "receiving_timber",
            {"heldGeometry": held, "heldAt": [0, 0, 0], "look": [0, 1, 0]})

        verdict = pick["verdict"]
        if verdict["kinds"]:
            assert verdict["reason"] is None
        else:
            assert verdict["reason"] == "no-kind" 


class TestPreferringAFeatureThatCanFinishTheMeasurement:
    """While something is held, which feature under the pointer is offered.

    Valid first: a candidate that admits a measurement with the held feature
    beats one that does not. Then type: holding a face offers a face, holding an
    edge offers an edge. Type is the tie-break rather than the rule, since a
    candidate matching by type that admits nothing is worse than one that does
    not match and admits a distance.
    """

    LOOK = [0, 1, 0]
    #: The held end, in the wire form the viewer sends it as.
    HELD_FACE = {"kind": "plane", "normal": [0, 0, 1], "at": [0, 0, 0]}

    def _slot(self, frame, member):
        from kumiki.csg.triangles import triangulate_cutcsg

        cut_timber = _cut_timber_by_name(frame, member)
        timber = cut_timber.timber
        local = cut_timber.render_timber_with_cuts_csg_local()
        vertices = []
        for triangle in triangulate_cutcsg(local).mesh.triangles:
            for vertex in triangle:
                world = timber.transform.local_to_global(
                    picking.to_v3([float(vertex[i]) for i in range(3)]))
                vertices.extend([float(world[i, 0]) for i in range(3)])
        mesh = {"vertices": vertices, "indices": list(range(len(vertices) // 3))}

        class Slot:
            analysis = None
            mesh_cache = {member: {"local_csg": local, "cut_timber": cut_timber, "mesh": mesh}}

        class State:
            _active = Slot()

        return State(), Slot(), vertices

    def _where_the_default_is_an_edge(self, frame, member):
        """A point whose plain answer is an edge, with a face also on offer.

        Midpoints as well as mesh vertices: a prism names its corners, so a
        vertex answers POINT and an edge is only the plain answer away from the
        ends of one.
        """
        state, slot, vertices = self._slot(frame, member)
        points = [vertices[i:i + 3] for i in range(0, len(vertices), 3)]
        midpoints = [[(a + b) / 2 for a, b in zip(one, other)]
                     for one, other in zip(points, points[1:])]
        for point in points + midpoints:
            # In a drawing's view, where what is offered is judged as projected.
            base = {"memberKey": member, "point": point, "space": "projected",
                    "currentPath": [], "ctrlClick": False}
            plain = runner._handle_find_csg_at_point(state, dict(base), slot)
            if plain.get("featureType") != "EDGE" or plain.get("candidateCount", 0) < 2:
                continue
            held = runner._handle_find_csg_at_point(state, dict(
                base, heldGeometry=self.HELD_FACE, heldAt=[0, 0, 0], look=self.LOOK), slot)
            if held.get("featureType") == "FACE":
                return plain, held
        raise AssertionError("no point offered an edge by default and a face as well")

    def test_holding_a_face_offers_a_face_where_a_click_would_take_the_edge(
            self, mortise_and_tenon_frame):
        plain, held = self._where_the_default_is_an_edge(
            mortise_and_tenon_frame, "receiving_timber")

        assert plain["featureType"] == "EDGE"
        assert held["featureType"] == "FACE"

    def test_and_what_it_offers_can_be_measured_against_what_is_held(
            self, mortise_and_tenon_frame):
        from kumiki.drawings.measure import projected_kinds

        _plain, held = self._where_the_default_is_an_edge(
            mortise_and_tenon_frame, "receiving_timber")

        # Both ends as the rules take them. The wire form is what crosses to
        # the viewer and back; kumiki.drawings.drawing works in the primitives.
        from kumiki.geometry import Plane
        from kumiki.rule import create_v3

        wire = held["geometry"]
        assert projected_kinds(
            Plane(point=create_v3(0, 0, 0), normal=create_v3(0, 0, 1)),
            Plane(point=create_v3(*wire["at"]), normal=create_v3(*wire["normal"])),
            self.LOOK)

    def test_holding_nothing_leaves_the_ordinary_answer_standing(
            self, mortise_and_tenon_frame):
        # No held feature is a plain click, and a plain click means "what is
        # this thing here" -- for which the most specific answer is right.
        state, slot, vertices = self._slot(mortise_and_tenon_frame, "receiving_timber")
        base = {"memberKey": "receiving_timber", "point": vertices[0:3],
                "currentPath": [], "ctrlClick": False}

        plain = runner._handle_find_csg_at_point(state, dict(base), slot)
        with_camera = runner._handle_find_csg_at_point(
            state, dict(base, look=self.LOOK), slot)

        assert with_camera["featureLabel"] == plain["featureLabel"]


class TestPointingAtAnAccessory:
    """A wedge is drawn, so a ray hits it. There is nothing inside one to pick.

    An accessory is cached with a mesh and nothing else -- no CSG, no declared
    features -- and asking about one used to raise. The HOVER asks about
    whatever the pointer crosses, and a raise there is reported once and then
    suppressed, so passing the pointer over a single wedge left hover silently
    dead for the rest of the session.
    """

    def _slot_with_accessory(self):
        class Slot:
            analysis = None
            mesh_cache = {
                "accessory:Wedge#3": {"mesh": {"vertices": [], "indices": []}},
                "brokenTimber#0": {"mesh": {"vertices": [], "indices": []}},
            }

        class State:
            _active = Slot()

        return State(), Slot()

    def test_it_answers_rather_than_raising(self):
        state, slot = self._slot_with_accessory()

        result = runner._handle_find_csg_at_point(
            state, {"memberKey": "accessory:Wedge#3", "point": [0, 0, 0]}, slot)

        assert result["memberKey"] == "accessory:Wedge#3"
        assert result["featureLabel"] is None
        assert result["geometry"] is None

    def test_and_says_there_is_no_measurement_to_be_made_here(self):
        # None, not an empty verdict: nothing is being judged, which is a
        # different answer from "this pair admits nothing".
        state, slot = self._slot_with_accessory()

        result = runner._handle_find_csg_at_point(
            state, {"memberKey": "accessory:Wedge#3", "point": [0, 0, 0],
                    "heldGeometry": {"kind": "plane", "normal": [0, 0, 1]},
                    "look": [0, 1, 0]}, slot)

        assert result["verdict"] is None

    def test_it_carries_every_key_the_viewer_reads(self):
        state, slot = self._slot_with_accessory()

        result = runner._handle_find_csg_at_point(
            state, {"memberKey": "accessory:Wedge#3", "point": [0, 0, 0]}, slot)

        for key in ("path", "reference", "at", "candidates", "candidateCount",
                    "featureType", "nodeDisplayName", "highlightMesh", "stats"):
            assert key in result, key

    def test_but_a_timber_with_nothing_cached_is_still_a_fault(self):
        # Timbers are cached with their CSG or not at all, so this one is a bug
        # worth hearing about rather than a place with nothing in it.
        state, slot = self._slot_with_accessory()

        with pytest.raises(ValueError):
            runner._handle_find_csg_at_point(
                state, {"memberKey": "brokenTimber#0", "point": [0, 0, 0]}, slot)


class TestAPickSaysWhichCandidateItIs:
    """So the viewer can mark the row it is showing, rather than guess at it.

    The right-click menu lists the features at the point and has to light the
    one the view is lighting. Without this it would have to keep an opinion of
    its own about which that is, and two opinions about one fact is how they
    come to disagree.
    """

    def _at_an_edge(self, frame, member):
        # The same fixture point the cycling tests use: somewhere an edge and
        # the faces that form it are all under the pointer.
        return TestChoosingAmongTheFeaturesAtAPoint()._at_an_edge(frame, member)

    def test_a_named_choice_is_reported_back(self, mortise_and_tenon_frame):
        state, slot, payload, _first = self._at_an_edge(
            mortise_and_tenon_frame, "receiving_timber")

        answer = runner._handle_find_csg_at_point(
            state, dict(payload, candidateIndex=1), slot)

        assert answer["candidateIndex"] == 1

    def test_every_step_round_reports_the_step_it_took(self, mortise_and_tenon_frame):
        state, slot, payload, first = self._at_an_edge(
            mortise_and_tenon_frame, "receiving_timber")
        count = first["candidateCount"]
        assert count >= 2, "the fixture has nothing to step through"

        reported = [
            runner._handle_find_csg_at_point(
                state, dict(payload, candidateIndex=index), slot)["candidateIndex"]
            for index in range(count)
        ]

        assert reported == list(range(count))

    def test_an_unnamed_pick_says_which_one_it_settled_on(self, mortise_and_tenon_frame):
        # The case the menu needs most: nothing has been cycled yet, so the row
        # to mark is whichever the runner's own preference chose.
        _state, _slot, _payload, first = self._at_an_edge(
            mortise_and_tenon_frame, "receiving_timber")

        assert first["candidateIndex"] is not None
        assert (first["candidates"][first["candidateIndex"]]["label"]
                == first["featureLabel"])

    def test_a_pick_that_found_nothing_says_nothing(self):
        assert runner._nothing_at_point("post")["candidateIndex"] is None
