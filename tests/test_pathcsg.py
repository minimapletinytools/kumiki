"""
Tests for pathcsg.py: Path/StraightSegment/ArcSegment and the PathExtrusion CutCSG
primitive, including decompose_path_into_convex_pieces.
"""

import pytest

from kumiki.rule import create_v2, create_v3, Transform, scalar, pi
from kumiki.csg.cutcsg import CSGFeatureType, ExtrusionCap
from kumiki.geometry import Plane
from kumiki.csg.pathcsg import (
    FlatSide,
    CurvedSide,
    side_index,
    ArcSegment, StraightSegment, FancyPath, Path, PathExtrusion,
    SimplePathExtrusionCurvedFeature,
    SimplePathExtrusionFeature,
)
from kumiki.csg.triangles import mesh_cutcsg


class TestPathCSG:

    # ------------------------------------------------------------------
    # A plain circle (two semicircular ArcSegments) -- the simplest curved,
    # convex case. Regression coverage for two real bugs found while
    # building this: the pole-search only ever walking angles *upward*
    # (silently missing poles on an entirely-negative angle range), and a
    # single ArcSegment contributing more than one crossing to the same
    # decomposition band (the old algorithm assumed at most one).
    # ------------------------------------------------------------------
    def test_circle_extrusion_contains_and_meshes_correctly(self):
        radius = scalar(1, 20)
        height = scalar(1, 10)
        center = create_v2(scalar(0), scalar(0))
        path = FancyPath(segments=[
            ArcSegment(center=center, radius=radius, start_angle=scalar(0), sweep_angle=pi),
            ArcSegment(center=center, radius=radius, start_angle=pi, sweep_angle=pi),
        ])
        assert path.is_valid()

        import math
        assert float(path.signed_area()) == pytest.approx(math.pi * float(radius) ** 2)

        extrusion = PathExtrusion(
            path=path, transform=Transform.identity(),
            start_distance=scalar(0), end_distance=height,
        )
        assert extrusion.contains_point(create_v3(scalar(0), scalar(0), height / 2))
        assert not extrusion.contains_point(create_v3(radius * 2, scalar(0), height / 2))
        on_boundary = create_v3(radius, scalar(0), height / 2)
        assert extrusion.is_point_on_boundary(on_boundary)
        normal = extrusion.get_outward_normal(on_boundary)
        assert normal is not None
        assert [float(n) for n in normal] == pytest.approx([1.0, 0.0, 0.0])

        mesh = mesh_cutcsg(extrusion).mesh
        assert mesh.is_watertight
        # Chord tessellation always slightly undershoots a true circle's area.
        expected_volume = math.pi * float(radius) ** 2 * float(height)
        assert mesh.volume == pytest.approx(expected_volume, rel=0.02)

    def test_path_alias(self):
        assert Path is FancyPath

    # ------------------------------------------------------------------
    # A square with a concave semicircular bite taken out of the top edge.
    # This is the shape the whole curved-extrusion effort is for (a
    # simplified ankle tuck): it requires a CW (negative sweep_angle) arc,
    # and it's the case that first exposed the wall/cap and cap/cap
    # T-junction bugs (a straight wall edge split by a foreign extremum, and
    # two cap pieces meeting at a pole disagreeing on the seam).
    # ------------------------------------------------------------------
    def test_concave_notch_excludes_void_and_meshes_watertight(self):
        r = scalar(1, 50)
        notch_center = create_v2(scalar(1, 20), scalar(1, 10))
        p_bl = create_v2(scalar(0), scalar(0))
        p_br = create_v2(scalar(1, 10), scalar(0))
        p_tr = create_v2(scalar(1, 10), scalar(1, 10))
        notch_start = create_v2(scalar(1, 20) + r, scalar(1, 10))
        notch_end = create_v2(scalar(1, 20) - r, scalar(1, 10))
        p_tl = create_v2(scalar(0), scalar(1, 10))
        notch_arc = ArcSegment(center=notch_center, radius=r, start_angle=scalar(0), sweep_angle=-pi)

        path = FancyPath([
            StraightSegment(p_bl, p_br),
            StraightSegment(p_br, p_tr),
            StraightSegment(p_tr, notch_start),
            notch_arc,
            StraightSegment(notch_end, p_tl),
            StraightSegment(p_tl, p_bl),
        ])
        assert path.is_valid()

        import math
        expected_area = 0.1 * 0.1 - 0.5 * math.pi * float(r) ** 2
        assert float(path.signed_area()) == pytest.approx(expected_area)

        # Directly under the notch (in the bitten-out void) is NOT material...
        assert not path.contains_point_2d(create_v2(scalar(1, 20), scalar(1, 10) - r / 2))
        # ...but the rest of the square body still is.
        assert path.contains_point_2d(create_v2(scalar(1, 20), scalar(1, 50)))

        height = scalar(1, 50)
        extrusion = PathExtrusion(path=path, transform=Transform.identity(),
                                   start_distance=scalar(0), end_distance=height)
        mesh = mesh_cutcsg(extrusion).mesh
        assert mesh.is_watertight
        assert mesh.volume == pytest.approx(expected_area * float(height), rel=0.02)

    # ------------------------------------------------------------------
    # A stylized cabriole-leg-like cross-section: three arcs (a convex
    # "knee" bulge, a concave "ankle" tuck, and a convex "foot" bulge)
    # chained together with four straight lines, deliberately non-convex.
    # This is the shape decompose_path_into_convex_pieces exists for --
    # a single convex-only piece could never represent it.
    # ------------------------------------------------------------------
    def _leg_profile_path(self) -> FancyPath:
        p0 = create_v2(scalar(0), scalar(0))
        p1 = create_v2(scalar(3, 100), scalar(0))
        line_foot = StraightSegment(p0, p1)

        knee = ArcSegment(center=create_v2(scalar(3, 100), scalar(5, 100)),
                           radius=scalar(5, 100), start_angle=-pi / 2, sweep_angle=pi / 2)
        ankle = ArcSegment(center=create_v2(scalar(8, 100), scalar(9, 100)),
                            radius=scalar(4, 100), start_angle=-pi / 2, sweep_angle=-pi / 2)
        foot_bulge = ArcSegment(center=create_v2(scalar(4, 100), scalar(11, 100)),
                                 radius=scalar(2, 100), start_angle=-pi / 2, sweep_angle=pi / 2)

        p5 = create_v2(scalar(2, 100), scalar(15, 100))
        p6 = create_v2(scalar(0), scalar(15, 100))
        line_shin = StraightSegment(foot_bulge.end, p5)
        line_top = StraightSegment(p5, p6)
        line_back = StraightSegment(p6, p0)

        return FancyPath([line_foot, knee, ankle, foot_bulge, line_shin, line_top, line_back])

    def test_leg_profile_is_valid_and_non_convex(self):
        path = self._leg_profile_path()
        assert path.is_valid()

        min_corner, max_corner = path.bounds()
        bbox_area = float((max_corner[0] - min_corner[0]) * (max_corner[1] - min_corner[1]))
        area = float(path.signed_area())
        # Non-degenerate, and strictly less than its own bounding box (true
        # for any non-trivial concave-or-convex shape, just a sanity bound).
        assert 0 < area < bbox_area

        # The point at the middle of the straight chord the concave "ankle"
        # arc replaces sits outside the material -- proof the shape is
        # actually concave there, not just a rounded-corner convex blob.
        chord_mid = create_v2(scalar(6, 100), scalar(7, 100))
        assert not path.contains_point_2d(chord_mid)

        # Deep inside the "knee" bulge, and against the flat back, are both material.
        assert path.contains_point_2d(create_v2(scalar(3, 100), scalar(3, 100)))
        assert path.contains_point_2d(create_v2(scalar(1, 100), scalar(1, 10)))

        # Far outside the whole silhouette is not.
        assert not path.contains_point_2d(create_v2(scalar(15, 100), scalar(7, 100)))

    def test_leg_profile_extrusion_meshes_watertight_and_matches_analytic_area(self):
        path = self._leg_profile_path()
        height = scalar(1, 25)
        extrusion = PathExtrusion(path=path, transform=Transform.identity(),
                                   start_distance=scalar(0), end_distance=height)

        mesh = mesh_cutcsg(extrusion).mesh
        assert mesh.is_watertight
        # Cross-checks the analytic Path.signed_area() against the meshed
        # volume from an entirely different code path (decompose + tessellate
        # + trimesh) -- both must agree since the cross-section is constant.
        expected_volume = float(path.signed_area()) * float(height)
        assert mesh.volume == pytest.approx(expected_volume, rel=0.02)

    def test_leg_profile_named_features(self):
        """A named feature on a straight segment or cap resolves; one on a
        curved segment is gracefully skipped -- never raises, just absent."""
        path = self._leg_profile_path()
        extrusion = PathExtrusion(
            path=path, transform=Transform.identity(),
            start_distance=scalar(0), end_distance=scalar(1, 25),
            extra_features=[
                # The key says which kind of side it is, so the knee cannot be
                # written down as flat.
                SimplePathExtrusionFeature("foot", key=FlatSide(0)),
                SimplePathExtrusionCurvedFeature("knee_bulge", key=CurvedSide(1)),
                SimplePathExtrusionFeature("top", key=ExtrusionCap.TOP),
            ],
        )

        on_foot = create_v3(scalar(1, 100), scalar(0), scalar(1, 50))
        assert [f.name for f in extrusion.find_all_features(on_foot)] == ["foot"]

        knee_mid_local = path.segments[1].closest_point(create_v2(scalar(6, 100), scalar(2, 100)))
        on_knee = create_v3(knee_mid_local[0], knee_mid_local[1], scalar(1, 50))
        assert extrusion.find_all_features(on_knee) == []

        on_top = create_v3(scalar(1, 100), scalar(15, 100), scalar(1, 25))
        assert [f.name for f in extrusion.find_all_features(on_top)] == ["top"]


class TestPathExtrusionTolerance:
    """PathExtrusion must hand its eps all the way down.

    This is the primitive that motivated threading the tolerance explicitly
    rather than scoping it globally. PathExtrusion does almost none of its own
    comparing: containment and boundary tests delegate to FancyPath, which
    delegates to each PathSegment's ray_crossings / closest_point. A tolerance
    that stopped at PathExtrusion's own methods would be useless here -- and
    silently so, since the answer would just be "not on the boundary".
    """

    def _circle(self, radius):
        center = create_v2(scalar(0), scalar(0))
        return FancyPath(segments=[
            ArcSegment(center=center, radius=radius, start_angle=scalar(0), sweep_angle=pi),
            ArcSegment(center=center, radius=radius, start_angle=pi, sweep_angle=pi),
        ])

    def _square(self):
        a = create_v2(scalar(0), scalar(0))
        b = create_v2(scalar(1, 10), scalar(0))
        c = create_v2(scalar(1, 10), scalar(1, 10))
        d = create_v2(scalar(0), scalar(1, 10))
        return FancyPath([StraightSegment(a, b), StraightSegment(b, c),
                          StraightSegment(c, d), StraightSegment(d, a)])

    def test_eps_reaches_a_line_segment_boundary(self):
        """Through FancyPath.locate_boundary_segment into StraightSegment."""
        extrusion = PathExtrusion(
            path=self._square(), transform=Transform.identity(),
            start_distance=scalar(0), end_distance=scalar(1, 10),
        )
        # A hair outside the x = 0.1 wall.
        near_miss = create_v3(scalar(1, 10) + 1e-4, scalar(5, 100), scalar(5, 100))
        assert not extrusion.is_point_on_boundary(near_miss)
        assert extrusion.is_point_on_boundary(near_miss, 5e-4)

    def test_eps_reaches_an_arc_segment_boundary(self):
        """Through FancyPath into ArcSegment.closest_point / ray_crossings."""
        radius = scalar(1, 20)
        extrusion = PathExtrusion(
            path=self._circle(radius), transform=Transform.identity(),
            start_distance=scalar(0), end_distance=scalar(1, 10),
        )
        # A hair outside the barrel, on the +x side.
        near_miss = create_v3(radius + 1e-4, scalar(0), scalar(5, 100))
        assert not extrusion.is_point_on_boundary(near_miss)
        assert extrusion.is_point_on_boundary(near_miss, 5e-4)

    def test_widened_eps_does_not_raise_on_an_arc(self):
        """Regression: ArcSegment.ray_crossings' sqrt(1 - sin^2).

        The hit gate accepts y within the comparison tolerance of a monotonic
        subrange's endpoints, so at a widened tolerance sin_theta can land
        outside [-1, 1] -- far enough to blow past rule.sqrt's own
        small-negative guard and raise "math domain error". sin_theta is
        clamped now.
        """
        radius = scalar(1, 20)
        extrusion = PathExtrusion(
            path=self._circle(radius), transform=Transform.identity(),
            start_distance=scalar(0), end_distance=scalar(1, 10),
        )
        # Level with the circle's top pole, where the subrange endpoints meet.
        at_pole = create_v3(scalar(0), radius, scalar(5, 100))
        assert extrusion.contains_point(at_pole, 5e-4) in (True, False)
        assert extrusion.is_point_on_boundary(at_pole, 5e-4)

    def test_eps_does_not_persist_into_later_calls(self):
        extrusion = PathExtrusion(
            path=self._square(), transform=Transform.identity(),
            start_distance=scalar(0), end_distance=scalar(1, 10),
        )
        near_miss = create_v3(scalar(1, 10) + 1e-4, scalar(5, 100), scalar(5, 100))
        assert extrusion.is_point_on_boundary(near_miss, 5e-4)
        assert not extrusion.is_point_on_boundary(near_miss)


class TestPathExtrusionLocate:
    """locate() on a path extrusion, where planarity depends on the segment."""

    def _square(self):
        a = create_v2(scalar(0), scalar(0))
        b = create_v2(scalar(1, 10), scalar(0))
        c = create_v2(scalar(1, 10), scalar(1, 10))
        d = create_v2(scalar(0), scalar(1, 10))
        return FancyPath([StraightSegment(a, b), StraightSegment(b, c),
                          StraightSegment(c, d), StraightSegment(d, a)])

    def _extrusion(self, path):
        return PathExtrusion(path=path, transform=Transform.identity(),
                             start_distance=scalar(0), end_distance=scalar(1, 10))

    def test_a_straight_side_locates_as_an_outward_plane(self):
        extrusion = self._extrusion(self._square())
        # segment 1 runs (0.1, 0) -> (0.1, 0.1), so it faces +X
        plane = SimplePathExtrusionFeature("east", key=FlatSide(1)).locate_simple_unbounded(extrusion)
        assert isinstance(plane, Plane)
        assert float(plane.normal[0]) == pytest.approx(1.0)
        assert float(plane.point[0]) == pytest.approx(0.1)

    def test_a_cap_locates_along_the_extrusion_axis(self):
        extrusion = self._extrusion(self._square())
        plane = SimplePathExtrusionFeature("top", key=ExtrusionCap.TOP).locate_simple_unbounded(extrusion)
        assert isinstance(plane, Plane)
        assert float(plane.normal[2]) == pytest.approx(1.0)
        assert float(plane.point[2]) == pytest.approx(0.1)

    def test_a_curved_side_declines(self):
        """An arc wall has no plane, the same way test_point_unbounded never matches."""
        radius = scalar(1, 20)
        centre = create_v2(scalar(0), scalar(0))
        circle = FancyPath(segments=[
            ArcSegment(center=centre, radius=radius, start_angle=scalar(0), sweep_angle=pi),
            ArcSegment(center=centre, radius=radius, start_angle=pi, sweep_angle=pi),
        ])
        assert SimplePathExtrusionFeature("wall", key=FlatSide(0)).locate_simple_unbounded(self._extrusion(circle)) is None


class TestAPathFeatureSaysWhetherItIsCurved:
    """A side is curved exactly when the segment under it is not planar.

    The feature cannot work that out: curvature lives on
    owner.path.segments[key], and feature_type() is given no owner. So the type
    is said at construction -- and `PathExtrusion.feature` says it by asking the
    path, rather than the author having to remember which segments bend.
    """

    def _extrusion(self):
        # A straight foot (0), a curved knee (1), and the rest of the profile.
        path = TestPathCSG()._leg_profile_path()
        return PathExtrusion(
            path=path, transform=Transform.identity(),
            start_distance=scalar(0), end_distance=scalar(1, 25))

    def test_the_path_names_a_straight_segment_a_flat_side(self):
        assert self._extrusion().side(0) == FlatSide(0)

    def test_and_an_arc_a_curved_one(self):
        assert self._extrusion().side(1) == CurvedSide(1)

    def test_a_flat_side_is_a_face(self):
        assert (SimplePathExtrusionFeature("foot", key=FlatSide(0)).feature_type()
                == CSGFeatureType.FACE)

    def test_a_curved_side_is_a_curved_face(self):
        assert (SimplePathExtrusionCurvedFeature("knee", key=CurvedSide(1)).feature_type()
                == CSGFeatureType.CURVED_FACE)

    def test_both_caps_are_faces_whatever_the_path_does(self):
        """They are the path's own footprint, and a footprint is a closed
        region however curved its boundary."""
        for cap in (ExtrusionCap.TOP, ExtrusionCap.BOTTOM):
            assert (SimplePathExtrusionFeature("cap", key=cap).feature_type()
                    == CSGFeatureType.FACE)

    def test_the_helper_builds_one_with_the_key_the_path_gives(self):
        extrusion = self._extrusion()

        foot = extrusion.feature("foot", extrusion.side(0))
        knee = extrusion.feature("knee_bulge", extrusion.side(1))

        assert foot.feature_type() == CSGFeatureType.FACE
        assert knee.feature_type() == CSGFeatureType.CURVED_FACE

    def test_side_index_insists_it_is_looking_at_a_side(self):
        """Every rule that indexes the path has already checked for a cap, so
        answering None there would be an optionality that cannot happen."""
        assert side_index(FlatSide(3)) == 3
        assert side_index(CurvedSide(4)) == 4
        with pytest.raises(ValueError):
            side_index(ExtrusionCap.TOP)

    def test_a_curved_side_still_declines_to_locate(self):
        """Saying it is curved does not make it measurable -- it still lies on
        no plane. The type is what keeps it out of derivation; this is what
        keeps it out of measurement."""
        extrusion = self._extrusion()

        assert SimplePathExtrusionCurvedFeature("knee", key=CurvedSide(1)).locate_simple_unbounded(extrusion) is None
        assert SimplePathExtrusionFeature("foot", key=FlatSide(0)).locate_simple_unbounded(extrusion) is not None

    def test_a_key_of_the_other_kind_is_refused(self):
        with pytest.raises(ValueError):
            SimplePathExtrusionFeature("knee", key=CurvedSide(1))
        with pytest.raises(ValueError):
            SimplePathExtrusionCurvedFeature("foot", key=FlatSide(0))


def test_float_arc_pole_crossing_lands_on_the_pole():
    """A band edge through an arc's pole crosses it at the pole, not a float hair inside the arc.

    The hair put a sliver vertex in the mesh wall the caps didn't share, and manifold3d 4 rejects the
    result (decorative/path_extrusion_corner_end).
    """
    import math
    inch = 0.0254
    tuck = ArcSegment(center=create_v2(2 * inch, 2 * inch), radius=inch, start_angle=math.pi / 2, sweep_angle=math.pi / 2)
    assert tuck.ray_crossings(3 * inch, inclusive=True) == [2 * inch]
    path = FancyPath(segments=[
        StraightSegment(create_v2(0.0, 3 * inch), create_v2(0.0, 0.0)),
        StraightSegment(create_v2(0.0, 0.0), create_v2(4 * inch, 0.0)),
        StraightSegment(create_v2(4 * inch, 0.0), tuck.start),
        tuck,
        ArcSegment(center=create_v2(inch, 3 * inch), radius=inch, start_angle=3 * math.pi / 2, sweep_angle=-math.pi / 2),
    ])
    extrusion = PathExtrusion(path=path, transform=Transform.identity(), start_distance=scalar(0), end_distance=scalar(1, 10))
    assert mesh_cutcsg(extrusion).mesh.is_watertight
