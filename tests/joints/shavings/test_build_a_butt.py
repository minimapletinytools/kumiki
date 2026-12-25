"""
Tests for build-a-butt-joint shoulder helpers
"""

import pytest
from kumiki.rule import create_v2, inches, radians, are_vectors_parallel, safe_zero_test, safe_dot_product, safe_normalize_vector as safe_normalize_vector, safe_compare, Comparison, scalar, cos, sin, pi
from kumiki.timber import (
    TimberEnd,
    create_timber, create_v3
)
from kumiki.construction import ButtJointTimberArrangement
from kumiki.csg.cutcsg import CutCSGLabel
from kumiki.joints.workshop.shavings.build_a_butt import (
    DovetailTenonWedgeAccessoryParameters,
    compute_butt_joint_shoulder,
    dovetail_tenon_geometry,
    locate_mortise_timber_shoulder_plane_from_centerline_towards_tenon_timber,
    locate_mortise_timber_shoulder_plane_from_centerplane_towards_long_face,
    resolve_parallel_shoulder_face,
)
from kumiki.joints.workshop.mixed.mortise_and_tenon_joints import cut_mortise_and_tenon_joint
from kumiki.joints.workshop.shavings.relief import does_shoulder_plane_need_notching
from kumiki.timber import TimberLongFace


class TestMeasureMortiseShoulderPlane:
    """Tests for locate_mortise_timber_shoulder_plane_from_centerline_towards_tenon_timber"""

    def test_perpendicular_intersecting_centerlines(self):
        """90-degree butt joint where centerlines intersect at origin.

        Receiving (mortise) timber along +X, butt (tenon) timber along +Y.
        Both timbers are 4"x5"x48" centered at origin.
        Direction from mortise centerline toward tenon = +Y.

        With distance_from_centerline = 0, the plane passes through the
        mortise centerline. With distance = 1, the plane is 1" toward the tenon.
        """
        from kumiki.example_shavings import create_canonical_example_butt_joint_timbers
        arrangement = create_canonical_example_butt_joint_timbers()

        plane_at_center = locate_mortise_timber_shoulder_plane_from_centerline_towards_tenon_timber(
            arrangement, scalar(0)
        )
        # The plane normal points AWAY from the tenon (into the mortise interior).
        # Tenon runs in +Y, so normal is -Y.
        assert are_vectors_parallel(plane_at_center.normal, create_v3(0, -1, 0)), \
            f"Plane normal should point away from tenon (-Y), got {plane_at_center.normal}"
        mortise_length_dir = arrangement.receiving_timber.get_length_direction_global()
        mortise_center = arrangement.receiving_timber.get_bottom_position_global() + mortise_length_dir * arrangement.receiving_timber.length / 2
        assert plane_at_center.point.equals(mortise_center), \
            f"At distance 0, plane point should be the mortise centerline midpoint, got {plane_at_center.point} vs {mortise_center}"

        # Positive distance moves the plane TOWARD the tenon (+Y),
        # but the direction_in_plane is -Y, so the point moves in -Y.
        # The shoulder conceptually moves toward the tenon, so positive distance
        # means the plane point goes away from centerline toward tenon face.
        plane_offset = locate_mortise_timber_shoulder_plane_from_centerline_towards_tenon_timber(
            arrangement, scalar(1)
        )
        expected_offset_point = mortise_center + create_v3(0, -1, 0)
        assert plane_offset.point.equals(expected_offset_point), \
            f"At distance 1, plane point should be offset 1 in -Y (normal dir), got {plane_offset.point} vs {expected_offset_point}"

    def test_angled_non_intersecting_centerlines(self):
        """40-degree butt joint where centerlines do NOT intersect.

        Mortise timber along +X at origin, tenon timber at 40 degrees in the
        XY plane offset 3" in +Z so the centerlines are skew (non-intersecting).
        """
        angle_rad = radians(scalar(2, 9) * pi)  # 40 degrees

        mortise_timber = create_timber(
            length=inches(48), size=create_v2(inches(4), inches(5)),
            bottom_position=create_v3(-inches(24), scalar(0), scalar(0)),
            length_direction=create_v3(scalar(1), scalar(0), scalar(0)),
            width_direction=create_v3(scalar(0), scalar(0), scalar(1)),
            ticket="mortise"
        )
        tenon_length_dir = create_v3(cos(angle_rad), sin(angle_rad), scalar(0))
        tenon_timber = create_timber(
            length=inches(48), size=create_v2(inches(4), inches(5)),
            bottom_position=create_v3(-inches(24) * cos(angle_rad), -inches(24) * sin(angle_rad), inches(3)),
            length_direction=tenon_length_dir,
            width_direction=create_v3(scalar(0), scalar(0), scalar(1)),
            ticket="tenon"
        )
        arrangement = ButtJointTimberArrangement(
            butt_timber=tenon_timber,
            receiving_timber=mortise_timber,
            butt_timber_end=TimberEnd.TOP,
        )

        plane = locate_mortise_timber_shoulder_plane_from_centerline_towards_tenon_timber(
            arrangement, scalar(0)
        )
        # The plane normal should be in the mortise cross-section, pointing
        # toward the tenon (which is offset at +Z=3").
        mortise_length_dir = mortise_timber.get_length_direction_global()
        assert safe_zero_test(safe_dot_product(plane.normal, mortise_length_dir)), \
            "Plane normal should be perpendicular to the mortise length direction"
        dot_z = safe_dot_product(plane.normal, create_v3(scalar(0), scalar(0), scalar(1)))
        assert safe_compare(dot_z, 0, Comparison.GE), \
            "Plane normal should have a non-negative Z component (toward the tenon which is at +Z=3)"

        plane_positive = locate_mortise_timber_shoulder_plane_from_centerline_towards_tenon_timber(
            arrangement, inches(1)
        )
        plane_negative = locate_mortise_timber_shoulder_plane_from_centerline_towards_tenon_timber(
            arrangement, -inches(1)
        )
        direction_to_tenon = plane_positive.point - plane.point
        dot_to_tenon = safe_dot_product(direction_to_tenon, create_v3(scalar(0), scalar(0), scalar(1)))
        assert safe_compare(dot_to_tenon, 0, Comparison.GE), \
            "Positive distance should offset toward the tenon (which is at +Z)"
        direction_away = plane_negative.point - plane.point
        dot_away = safe_dot_product(direction_away, create_v3(scalar(0), scalar(0), scalar(1)))
        assert safe_compare(dot_away, 0, Comparison.LE), \
            "Negative distance should offset away from the tenon"

    def test_set_mortise_shoulder_parallel_to_face(self):
        """Test forcing the shoulder plane to be parallel to a specific face."""
        from kumiki.timber import TimberLongFace
        from kumiki.example_shavings import create_canonical_example_butt_joint_timbers
        arrangement = create_canonical_example_butt_joint_timbers()

        # Let's force it to be parallel to TimberLongFace.FRONT
        resolved_face_front = resolve_parallel_shoulder_face(arrangement, TimberLongFace.FRONT)
        plane_front = locate_mortise_timber_shoulder_plane_from_centerplane_towards_long_face(
            arrangement, scalar(0), resolved_face_front
        )
        expected_normal = arrangement.receiving_timber.get_face_direction_global(TimberLongFace.FRONT)
        if safe_dot_product(expected_normal, plane_front.normal) < 0:
            expected_normal = -expected_normal
        assert are_vectors_parallel(plane_front.normal, expected_normal)

    @pytest.mark.parametrize("butt_end", [TimberEnd.BOTTOM, TimberEnd.TOP])
    @pytest.mark.parametrize("azimuth_degrees, expected_face", [
        (0, TimberLongFace.RIGHT),
        (30, TimberLongFace.RIGHT),
        (60, TimberLongFace.FRONT),
        (90, TimberLongFace.FRONT),
        (180, TimberLongFace.LEFT),
        (270, TimberLongFace.BACK),
    ])
    def test_true_picks_the_long_face_toward_the_butt_timber(self, azimuth_degrees, expected_face, butt_end):
        azimuth = radians(scalar(azimuth_degrees, 180) * pi)
        away_from_post = create_v3(cos(azimuth), sin(azimuth), scalar(0))
        post = create_timber(
            length=inches(48), size=create_v2(inches(4), inches(6)),
            bottom_position=create_v3(scalar(0), scalar(0), -inches(24)),
            length_direction=create_v3(scalar(0), scalar(0), scalar(1)),
            width_direction=create_v3(scalar(1), scalar(0), scalar(0)), ticket="post",
        )
        at_bottom = butt_end is TimberEnd.BOTTOM
        beam = create_timber(
            length=inches(48), size=create_v2(inches(4), inches(4)),
            bottom_position=create_v3(scalar(0), scalar(0), scalar(0)) if at_bottom else away_from_post * inches(48),
            length_direction=away_from_post if at_bottom else -away_from_post,
            width_direction=create_v3(scalar(0), scalar(0), scalar(1)), ticket="beam",
        )
        arrangement = ButtJointTimberArrangement(beam, post, butt_end)
        assert resolve_parallel_shoulder_face(arrangement, True) == expected_face

        # The post is 4" x 6": only a shoulder below the chosen face needs a notch. Timbers that are not
        # plane-aligned always get one.
        half_size = inches(2) if expected_face in (TimberLongFace.RIGHT, TimberLongFace.LEFT) else inches(3)
        for distance, needs_notch in ((half_size, False), (half_size - inches(1, 2), True)):
            assert does_shoulder_plane_need_notching(
                arrangement, distance, set_mortise_shoulder_parallel_to_face=True
            ) is (needs_notch or azimuth_degrees % 90 != 0)

        # Cutting the joint with True is the same as naming the face.
        joints = [
            cut_mortise_and_tenon_joint(
                arrangement, create_v2(inches(1), inches(2)), inches(2), inches(3),
                set_mortise_shoulder_parallel_to_face=choice,
                mortise_shoulder_distance_from_centerline_or_centerplane=half_size,
            )
            for choice in (True, expected_face)
        ]
        for name in ("post", "beam"):
            by_true, by_name = (joint.cuttings[name].negative_csg for joint in joints)
            assert by_true == by_name


class TestDovetailTenonGeometryLabels:
    """The two nodes this builder returns are named, and the caller can rename
    them -- the same bargain the chop_* helpers in shavings.py make."""

    def _geometry(self, **label_overrides):
        from kumiki.example_shavings import create_canonical_example_butt_joint_timbers

        arrangement = create_canonical_example_butt_joint_timbers()
        shoulder_result = compute_butt_joint_shoulder(
            arrangement=arrangement,
            distance_from_centerline_or_centerplane=scalar(0),
            up_direction=arrangement.butt_timber.get_height_direction_global(),
        )
        # The dovetail's top side has to face along the receiving timber's
        # length, which is what the joint itself resolves before calling in.
        receiving_length = arrangement.receiving_timber.get_length_direction_global()
        dovetail_top_side = next(
            face for face in TimberLongFace
            if are_vectors_parallel(
                arrangement.butt_timber.get_face_direction_global(face), receiving_length
            )
        )
        return dovetail_tenon_geometry(
            arrangement=arrangement,
            shoulder_result=shoulder_result,
            dovetail_top_side_on_butt_timber=dovetail_top_side,
            tenon_size=create_v2(inches(2), inches(2)),
            tenon_depth=inches(2),
            dovetail_depth=inches(1, 2),
            wedge_accessory_parameters=DovetailTenonWedgeAccessoryParameters(),
            **label_overrides,
        )

    def test_the_returned_nodes_default_to_naming_what_they_are(self):
        geometry = self._geometry()
        assert geometry.tenon_negative_csg.label.name == "tenon_waste"
        # The mortise cavity always comes back with the wedge's slot beside it,
        # so the union is what is returned and the cavity itself sits inside.
        assert geometry.mortise_negative_csg.label.name == "mortise"
        assert [child.label.name for child in geometry.mortise_negative_csg.children] == [
            "mortise_hole", "wedge_slot",
        ]

    def test_a_caller_can_rename_the_mortise(self):
        geometry = self._geometry(mortise_label=CutCSGLabel("dovetail_socket"))
        assert geometry.mortise_negative_csg.label.name == "dovetail_socket"

    def test_a_caller_can_rename_the_waste(self):
        geometry = self._geometry(tenon_waste_label=CutCSGLabel("dovetail_waste"))
        assert geometry.tenon_negative_csg.label.name == "dovetail_waste"

    def test_the_pieces_inside_keep_their_own_names(self):
        # The caller names the node it owns; what the shape is made of is the
        # builder's business.
        geometry = self._geometry(tenon_waste_label=CutCSGLabel("dovetail_waste"))
        assert geometry.tenon_negative_csg.base.label.name == "shoulder"
        assert geometry.tenon_negative_csg.subtract[0].label.name == "tenon"
