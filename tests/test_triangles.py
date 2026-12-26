import importlib.util
import math
from pathlib import Path
from typing import Sequence

import pytest
import trimesh
from sympy import Rational

import kumiki.csg.triangles as triangles

from kumiki import (
    scalar,
    ConvexPolygonExtrusion,
    ConvexPolygonSimpleLoft,
    Cylinder,
    Difference,
    EmptyCSG,
    HalfSpace,
    Intersection,
    Orientation,
    RectangularPrism,
    SolidUnion,
    Transform,
    TRIANGLES_HALF_SPACE_INFINITE_EXTENT,
    TRIANGLES_PRISM_INFINITE_EXTENT,
    create_v2,
    create_v3,
    raw_raycast_first,
    triangulate_cutcsg,
)
from kumiki_designs import EXAMPLES as DESIGNS


class TestTriangles:
    def test_triangulate_empty_csg_returns_empty_mesh(self):
        triangle_mesh = triangulate_cutcsg(EmptyCSG())

        assert len(triangle_mesh.mesh.vertices) == 0
        assert len(triangle_mesh.mesh.faces) == 0
        assert triangle_mesh.face_sources == ()

    def test_triangulate_rectangular_prism_bounds(self):
        prism = RectangularPrism(
            size=create_v2(scalar(2), scalar(4)),
            transform=Transform.identity(),
            start_distance=scalar(0),
            end_distance=scalar(6),
        )

        triangle_mesh = triangulate_cutcsg(prism)

        assert triangle_mesh.mesh.is_watertight
        bounds = triangle_mesh.mesh.bounds
        assert pytest.approx(bounds[0][0], abs=1e-6) == -1.0
        assert pytest.approx(bounds[1][0], abs=1e-6) == 1.0
        assert pytest.approx(bounds[0][1], abs=1e-6) == -2.0
        assert pytest.approx(bounds[1][1], abs=1e-6) == 2.0
        assert pytest.approx(bounds[0][2], abs=1e-6) == 0.0
        assert pytest.approx(bounds[1][2], abs=1e-6) == 6.0

    def test_triangulate_infinite_prism_uses_fake_extent(self):
        prism = RectangularPrism(
            size=create_v2(scalar(2), scalar(2)),
            transform=Transform.identity(),
            start_distance=None,
            end_distance=scalar(5),
        )

        bounds = triangulate_cutcsg(prism).mesh.bounds

        assert pytest.approx(bounds[0][2], abs=1e-6) == -TRIANGLES_PRISM_INFINITE_EXTENT
        assert pytest.approx(bounds[1][2], abs=1e-6) == 5.0

    def test_triangulate_half_space_uses_larger_fake_extent(self):
        half_space = HalfSpace(
            normal=create_v3(scalar(0), scalar(0), scalar(1)),
            offset=scalar(3),
        )

        bounds = triangulate_cutcsg(half_space).mesh.bounds

        assert pytest.approx(bounds[0][2], abs=1e-6) == 3.0
        assert pytest.approx(bounds[1][2], abs=1e-6) == 3.0 + TRIANGLES_HALF_SPACE_INFINITE_EXTENT
        assert pytest.approx(bounds[0][0], abs=1e-6) == -TRIANGLES_HALF_SPACE_INFINITE_EXTENT
        assert pytest.approx(bounds[1][0], abs=1e-6) == TRIANGLES_HALF_SPACE_INFINITE_EXTENT

    def test_triangulate_convex_polygon_extrusion_bounds(self):
        extrusion = ConvexPolygonExtrusion(
            points=[
                create_v2(scalar(0), scalar(0)),
                create_v2(scalar(2), scalar(0)),
                create_v2(scalar(1), scalar(2)),
            ],
            transform=Transform.identity(),
            start_distance=scalar(1),
            end_distance=scalar(4),
        )

        triangle_mesh = triangulate_cutcsg(extrusion)

        assert triangle_mesh.mesh.is_watertight
        bounds = triangle_mesh.mesh.bounds
        assert pytest.approx(bounds[0][0], abs=1e-6) == 0.0
        assert pytest.approx(bounds[1][0], abs=1e-6) == 2.0
        assert pytest.approx(bounds[0][2], abs=1e-6) == 1.0
        assert pytest.approx(bounds[1][2], abs=1e-6) == 4.0

    def test_triangulate_convex_polygon_loft_matches_frustum_volume(self):
        """A square-to-square loft (frustum) has a closed-form volume:
        (h/3)*(A_bottom + A_top + sqrt(A_bottom*A_top))."""
        bottom = [
            create_v2(scalar(1), scalar(1)),
            create_v2(scalar(-1), scalar(1)),
            create_v2(scalar(-1), scalar(-1)),
            create_v2(scalar(1), scalar(-1)),
        ]
        top = [
            create_v2(scalar(1, 2), scalar(1, 2)),
            create_v2(scalar(-1, 2), scalar(1, 2)),
            create_v2(scalar(-1, 2), scalar(-1, 2)),
            create_v2(scalar(1, 2), scalar(-1, 2)),
        ]
        loft = ConvexPolygonSimpleLoft(
            bottom_points=bottom,
            top_points=top,
            transform=Transform.identity(),
            bottom_points_z_pos=scalar(0),
            top_points_z_pos=scalar(2),
        )

        mesh = triangulate_cutcsg(loft).mesh
        assert mesh.is_watertight

        h, a_bottom, a_top = 2.0, 4.0, 1.0
        expected_volume = (h / 3.0) * (a_bottom + a_top + (a_bottom * a_top) ** 0.5)
        assert mesh.volume == pytest.approx(expected_volume)

    def test_triangulate_convex_polygon_loft_asymmetric_offset(self):
        """Bottom and top profiles need not share a center or size -- volume
        should still match the exact prismatoid (Simpson's rule) formula,
        which holds for any straight-line loft regardless of offset."""
        bottom = [
            create_v2(scalar(1), scalar(1)),
            create_v2(scalar(-1), scalar(1)),
            create_v2(scalar(-1), scalar(-1)),
            create_v2(scalar(1), scalar(-1)),
        ]
        top = [p + create_v2(scalar(3), scalar(0)) for p in [
            create_v2(scalar(1, 5), scalar(1, 5)),
            create_v2(scalar(-1, 5), scalar(1, 5)),
            create_v2(scalar(-1, 5), scalar(-1, 5)),
            create_v2(scalar(1, 5), scalar(-1, 5)),
        ]]
        loft = ConvexPolygonSimpleLoft(
            bottom_points=bottom,
            top_points=top,
            transform=Transform.identity(),
            bottom_points_z_pos=scalar(0),
            top_points_z_pos=scalar(4),
        )

        mesh = triangulate_cutcsg(loft).mesh
        assert mesh.is_watertight

        # Simpson's rule over height is exact here because cross-sectional area
        # is quadratic in height for any straight-line vertex loft.
        a_bottom = 4.0
        a_top = 0.16
        mid_points = [(b + t) / 2 for b, t in zip(bottom, top)]
        # shoelace formula for the (rectangular) midpoint cross-section
        xs = [float(p[0]) for p in mid_points]
        ys = [float(p[1]) for p in mid_points]
        a_mid = 0.5 * abs(sum(xs[i] * ys[(i + 1) % 4] - xs[(i + 1) % 4] * ys[i] for i in range(4)))

        h = 4.0
        expected_volume = (h / 6.0) * (a_bottom + 4 * a_mid + a_top)
        assert mesh.volume == pytest.approx(expected_volume)

    def test_triangulate_difference_reduces_volume(self):
        base = RectangularPrism(
            size=create_v2(scalar(4), scalar(4)),
            transform=Transform.identity(),
            start_distance=scalar(0),
            end_distance=scalar(4),
        )
        subtract = Cylinder(
            axis_direction=create_v3(scalar(0), scalar(0), scalar(1)),
            radius=scalar(1),
            position=create_v3(scalar(0), scalar(0), scalar(0)),
            start_distance=scalar(0),
            end_distance=scalar(4),
        )

        mesh = triangulate_cutcsg(Difference(base=base, subtract=[subtract])).mesh

        assert mesh.is_watertight
        assert mesh.volume > 0
        assert mesh.volume < 64.0

    def test_cuts_with_no_ends_are_sized_to_the_solid_they_cut(self, monkeypatch):
        base = RectangularPrism(
            size=create_v2(scalar(2), scalar(2)),
            transform=Transform.identity(),
            start_distance=scalar(0),
            end_distance=scalar(2),
        )
        top = HalfSpace(normal=create_v3(scalar(0), scalar(0), scalar(1)), offset=scalar(1))
        hole = Cylinder(
            axis_direction=create_v3(scalar(0), scalar(0), scalar(1)),
            radius=scalar(Rational(1, 2)),
            position=create_v3(scalar(0), scalar(0), scalar(0)),
        )
        seen = []
        original = triangles._run_boolean

        def spy(operation: str, meshes: Sequence[trimesh.Trimesh]) -> trimesh.Trimesh:
            seen.extend(meshes[1:])
            return original(operation, meshes)

        monkeypatch.setattr(triangles, "_run_boolean", spy)
        mesh = triangulate_cutcsg(Difference(base=base, subtract=[top, hole])).mesh

        assert mesh.is_watertight
        assert mesh.volume == pytest.approx(4.0 - 0.25 * math.pi * (32 / (2 * math.pi)) * math.sin(2 * math.pi / 32))
        assert all(abs(bound) < 10 for cut in seen for bound in cut.bounds.ravel())

    def test_the_dovetailed_sawhorse_legs_keep_their_cuts(self):
        path = DESIGNS / "woodworking" / "dovetailed_sawhorse.py"
        spec = importlib.util.spec_from_file_location("sawhorse_under_test", path)
        assert spec is not None and spec.loader is not None
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        legs = [cut for cut in module.dovetailed_sawhorse().cut_timbers if cut.timber.ticket.path.startswith("leg")]

        volumes = [triangulate_cutcsg(cut.render_timber_with_cuts_csg_local()).mesh.volume for cut in legs]

        assert len(volumes) == 4
        assert max(volumes) == pytest.approx(min(volumes), rel=1e-6)

    def test_triangulate_union_grows_volume(self):
        prism_a = RectangularPrism(
            size=create_v2(scalar(2), scalar(2)),
            transform=Transform.identity(),
            start_distance=scalar(0),
            end_distance=scalar(2),
        )
        prism_b = RectangularPrism(
            size=create_v2(scalar(2), scalar(2)),
            transform=Transform(
                position=create_v3(scalar(1), scalar(0), scalar(0)),
                orientation=Orientation.identity(),
            ),
            start_distance=scalar(0),
            end_distance=scalar(2),
        )

        mesh = triangulate_cutcsg(SolidUnion(children=[prism_a, prism_b])).mesh

        assert mesh.is_watertight
        assert mesh.volume > 8.0

    def test_triangulate_intersection_with_geometrically_empty_operand_is_empty(self):
        # A Difference of two coincident prisms is geometrically empty (zero
        # volume) but is NOT a symbolic EmptyCSG node, so the EmptyCSG-typed
        # short-circuit in _mesh_intersection can't catch it. Regression test
        # for a bug where intersecting such an operand with a non-empty prism
        # incorrectly returned the *other*, non-empty operand in full instead
        # of the empty set (A ∩ ∅ must be ∅).
        prism = RectangularPrism(
            size=create_v2(scalar(2), scalar(2)),
            transform=Transform.identity(),
            start_distance=scalar(0),
            end_distance=scalar(2),
        )
        geometrically_empty = Difference(base=prism, subtract=[prism])

        other = RectangularPrism(
            size=create_v2(scalar(4), scalar(4)),
            transform=Transform.identity(),
            start_distance=scalar(0),
            end_distance=scalar(4),
        )

        mesh = triangulate_cutcsg(Intersection(left=geometrically_empty, right=other)).mesh

        assert len(mesh.vertices) == 0
        assert len(mesh.faces) == 0

    def test_raw_raycast_first_hits_top_face(self):
        prism = RectangularPrism(
            size=create_v2(scalar(2), scalar(2)),
            transform=Transform.identity(),
            start_distance=scalar(0),
            end_distance=scalar(2),
        )

        hit = raw_raycast_first(
            prism,
            origin=create_v3(scalar(0), scalar(0), scalar(5)),
            direction=create_v3(scalar(0), scalar(0), scalar(-1)),
        )

        assert hit is not None
        assert hit.position == (0.0, 0.0, 2.0)
        assert hit.normal == (0.0, 0.0, 1.0)
        assert pytest.approx(hit.distance, abs=1e-6) == 3.0

    def test_raw_raycast_first_miss_returns_none(self):
        prism = RectangularPrism(
            size=create_v2(scalar(2), scalar(2)),
            transform=Transform.identity(),
            start_distance=scalar(0),
            end_distance=scalar(2),
        )

        hit = raw_raycast_first(
            prism,
            origin=create_v3(scalar(5), scalar(5), scalar(5)),
            direction=create_v3(scalar(1), scalar(0), scalar(0)),
        )

        assert hit is None

    def test_triangulate_timber_with_roundover_and_miter_cuts(self):
        from kumiki.construction import Frame, CornerJointTimberArrangement
        from kumiki.joints.workshop.basic_joints import cut_basic_plain_miter_joint
        from kumiki.joints.workshop.decorative import cut_practice_roundover_decoration
        from kumiki.rule import inches
        from kumiki.ticket import normalize_timber_tags
        from kumiki.timber import Timber, TimberTicket, compute_timber_orientation, TimberEdge, TimberEnd

        t1 = Timber(
            length=inches(30),
            size=create_v2(inches(1.5), inches(1.0)),
            transform=Transform(position=create_v3(0, 0, 0), orientation=compute_timber_orientation(create_v3(1, 0, 0), create_v3(0, 0, 1))),
            ticket=TimberTicket(path="t1", tags=normalize_timber_tags(("stretcher",))),
        )
        t2 = Timber(
            length=inches(15),
            size=create_v2(inches(1.5), inches(1.0)),
            transform=Transform(position=create_v3(0, 0, 0), orientation=compute_timber_orientation(create_v3(0, 1, 0), create_v3(0, 0, 1))),
            ticket=TimberTicket(path="t2", tags=normalize_timber_tags(("stretcher",))),
        )
        miter = cut_basic_plain_miter_joint(
            arrangement=CornerJointTimberArrangement(timber1=t1, timber2=t2, timber1_end=TimberEnd.BOTTOM, timber2_end=TimberEnd.BOTTOM)
        )
        ro = cut_practice_roundover_decoration(
            timber=t1,
            edges=[TimberEdge.RIGHT_FRONT, TimberEdge.FRONT_LEFT, TimberEdge.LEFT_BACK, TimberEdge.BACK_RIGHT],
            radius=inches(0.5),
        )
        frame = Frame.from_joints([miter, ro], [], name="test_frame")
        ct1 = [ct for ct in frame.cut_timbers if ct.timber.ticket.path == "t1"][0]
        mesh = triangulate_cutcsg(ct1.render_timber_with_cuts_csg_local()).mesh

        assert mesh.is_watertight
        # Nominal volume of 1.5" x 1.0" x 30" is ~0.000737 m^3.
        # With roundovers and a miter end cut, volume should be around ~0.0006 m^3 (not dropped to 0 or sliver).
        assert mesh.volume > 0.0005
        assert len(mesh.faces) > 0

@pytest.mark.parametrize("builder_name", [
    "example_basic_splice_lap_joint",
    "example_basic_dropin_dovetail_butt_joint",
])
@pytest.mark.parametrize("world_space", [False, True])
def test_basic_joint_meshes_have_no_shoulder_seams(builder_name, world_space):
    from kumiki import Frame
    from kumiki.csg.cutcsg import adopt_csg
    from patterns import basic_joints_patterns

    frame = Frame.from_joints([getattr(basic_joints_patterns, builder_name)()])
    for cut_timber in frame.cut_timbers:
        csg = cut_timber.render_timber_with_cuts_csg_local()
        if world_space:
            csg = adopt_csg(cut_timber.timber.transform, Transform.identity(), csg)
        mesh = triangulate_cutcsg(csg).mesh
        assert mesh.is_watertight
        assert len(mesh.split()) == 1, "The tail must remain connected to its timber"
        assert all(angle < math.pi - 1e-6 for angle in mesh.face_adjacency_angles), "No folded sheets at coincident cut planes"
        # Every triangle must separate retained material from removed material.
        for center, normal in zip(mesh.triangles_center, mesh.face_normals):
            inside = create_v3(*(center - normal * 1e-6))
            outside = create_v3(*(center + normal * 1e-6))
            assert csg.contains_point(inside)
            assert not csg.contains_point(outside)
