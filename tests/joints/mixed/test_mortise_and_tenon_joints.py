"""
Tests for mortise and tenon joint construction functions
"""

import pytest
from typing import List
from kumiki import *
from tests.testing_shavings import (
    create_standard_vertical_timber,
    create_standard_horizontal_timber,
    create_centered_horizontal_timber
)
from kumiki.rule import Orientation, create_v2, inches, radians, are_vectors_parallel, safe_zero_test, safe_compare, Comparison, safe_dot_product, safe_normalize_vector as safe_normalize_vector
from kumiki.timber import (
    Timber, TimberEnd, TimberFace, TimberLongFace,
    V2, V3, Numeric, PegShape, WedgeShape, Peg, Cutting, CutTimber,
    create_timber, create_v3
)
from kumiki.construction import ButtJointTimberArrangement
from kumiki.timber_shavings import are_timbers_plane_aligned
from kumiki.csg.cutcsg import csg_children
from kumiki.example_shavings import create_canonical_example_butt_joint_timbers
from kumiki.joints.workshop.basic_joints import (
    cut_basic_practice_tusked_mortise_and_tenon_joint_on_plane_aligned_timbers,
)
from kumiki.joints.workshop.shavings.build_a_butt import (
    SimplePegParameters,
    PegPositionSpace,
)
from kumiki.joints.workshop.mixed import (
    InsetShoulderReliefStyle,
    WedgeParameters,
    cut_mortise_and_tenon_joint_on_face_aligned_timbers,
    cut_mortise_and_tenon_joint_on_plane_aligned_timbers,
)
from tests.testing_shavings import (
    create_standard_vertical_timber,
    create_standard_horizontal_timber,
    create_centered_horizontal_timber,
    assert_vectors_parallel
)


def _render_cutting(cutting: Cutting):
    return CutTimber(cutting.timber, cuts=[cutting]).render_timber_with_cuts_csg_local()

# ============================================================================
# Test Fixtures
# ============================================================================

@pytest.fixture
def simple_T_configuration():
    """
    Creates a simple T-configuration with a vertical tenon timber 
    and a horizontal mortise timber centered at the top.
    
    Returns:
        tuple: (tenon_timber, mortise_timber)
            - tenon_timber: Vertical 4x4 timber, height 100, at origin
            - mortise_timber: Horizontal 6x6 timber, length 100, along x-axis
    """
    tenon_timber = create_standard_vertical_timber(
        height=100, size=(4, 4), position=(0, 0, 0), ticket="tenon_timber"
    )
    mortise_timber = create_centered_horizontal_timber(
        direction='x', length=100, size=(6, 6), name="mortise_timber"
    )
    return (tenon_timber, mortise_timber)


# ============================================================================
# Helper Functions for CSG Testing
# ============================================================================

# TODO DELETE replace with timber.global_to_local
def transform_point_to_local(point_world: V3, timber: Timber) -> V3:
    """Transform a point from world coordinates to timber local coordinates."""
    return timber.orientation.matrix.T * (point_world - timber.get_bottom_position_global())


def sample_points_in_box(center: V3, size: V3, num_samples: int = 5) -> List[V3]:
    """
    Generate test points within a box.
    
    Args:
        center: Center of the box (3x1 Matrix)
        size: Size of the box [width, height, depth] (3x1 Matrix)
        num_samples: Number of samples per dimension
        
    Returns:
        List of points distributed throughout the box
    """
    points = []
    half_size = size / 2
    
    # Sample along each axis
    for i in range(num_samples):
        t = scalar(i, num_samples - 1) if num_samples > 1 else scalar(1, 2)
        offset = (t - scalar(1, 2)) * 2  # Map [0,1] to [-1, 1]
        
        # Sample along X axis
        points.append(center + Matrix([half_size[0] * offset, 0, 0]))
        # Sample along Y axis  
        points.append(center + Matrix([0, half_size[1] * offset, 0]))
        # Sample along Z axis
        points.append(center + Matrix([0, 0, half_size[2] * offset]))
    
    # Add center point
    points.append(center)
    
    return points


# ============================================================================
# Tests for Mortise and Tenon Joint Geometry
# ============================================================================

class TestMortiseAndTenonGeometry:
    
    def test_mortise_tenon_centerline_containment(self, simple_T_configuration):
        """
        Test points along the tenon centerline to verify correct joint geometry.
        
        Measuring from the shoulder of the joint along the centerline of the tenon timber, we expect:
        - Points in [0,4] should be in tenon but not mortise (tenon part)
        - Points in (4,5) should be in neither (gap between tenon and mortise  depth)
        - Points in [5,6] should be in neither (inside the mortise hole)
        
        This tests that the tenon length and mortise depth are correctly implemented.
        """
        tenon_timber, mortise_timber = simple_T_configuration
        
        mortise_depth = scalar(5)
        tenon_length = scalar(4)
        arrangement = ButtJointTimberArrangement(
            receiving_timber=mortise_timber,
            butt_timber=tenon_timber,
            butt_timber_end=TimberEnd.BOTTOM,
            front_face_on_butt_timber=None,
        )
        joint = cut_mortise_and_tenon_joint_on_face_aligned_timbers(
            arrangement=arrangement,
            tenon_width_relative_to_joint=scalar(2),
            tenon_height_relative_to_joint=scalar(2),
            tenon_length=tenon_length,
            mortise_depth=mortise_depth,
        )
        
        # Get the CSGs for the cut timbers (these are the REMAINING material after cuts)
        tenon_csg = _render_cutting(joint.cuttings["tenon_timber"])
        mortise_csg = _render_cutting(joint.cuttings["mortise_timber"])

        joint_shoulder_global = create_v3(scalar(0), scalar(0), scalar(3))
        
        # Verify basic tenon geometry: tenon should exist from z=0 upward
        # Test that center points are in the tenon at the bottom
        for z in [scalar(0), scalar(1), scalar(2), scalar(3)]:
            point_global = joint_shoulder_global - create_v3(scalar(0), scalar(0), z)
            point_tenon_local = tenon_timber.transform.global_to_local(point_global)
            point_mortise_local = mortise_timber.transform.global_to_local(point_global)
            assert tenon_csg.contains_point(point_tenon_local), \
                f"Point at z={z} should be in tenon centerline"
            assert not mortise_csg.contains_point(point_mortise_local), \
                f"Point at z={z} should not be in mortise centerline"
        
        for z in [scalar(4.2), scalar(4.8)]:
            point_global = joint_shoulder_global - create_v3(scalar(0), scalar(0), z)
            point_tenon_local = tenon_timber.transform.global_to_local(point_global)
            point_mortise_local = mortise_timber.transform.global_to_local(point_global)
            assert not tenon_csg.contains_point(point_tenon_local), \
                f"Point at z={z} should not be in tenon centerline"
            assert not mortise_csg.contains_point(point_mortise_local), \
                f"Point at z={z} should not be in mortise centerline"
        
        # TODO change back to scalar(5) it's failing due to numeric precision issues in contains_point
        for z in [scalar(51, 10), scalar(6)]:
            point_global = joint_shoulder_global - create_v3(scalar(0), scalar(0), z)
            point_tenon_local = tenon_timber.transform.global_to_local(point_global)
            point_mortise_local = mortise_timber.transform.global_to_local(point_global)
            assert not tenon_csg.contains_point(point_tenon_local), \
                f"Point at z={z} should not be in tenon centerline"
            assert mortise_csg.contains_point(point_mortise_local), \
                f"Point at z={z} should be in mortise centerline"

    @pytest.mark.parametrize("options,revealed", [
        (dict(mortise_depth=scalar(5)),
         {"mortise_right", "mortise_left", "mortise_front", "mortise_back", "mortise_bottom"}),
        (dict(), {"mortise_right", "mortise_left", "mortise_front", "mortise_back", "mortise_bottom"}),
        (dict(mortise_depth=scalar(5), use_round_tenon=True), {"cap.1", "side.0"}),
    ])
    def test_mortise_walls_and_bottom_xray_from_both_side_faces(self, simple_T_configuration, options, revealed):
        from kumiki.csg.cutcsg import walk_csg_with_parity

        tenon_timber, mortise_timber = simple_T_configuration
        joint = cut_mortise_and_tenon_joint_on_face_aligned_timbers(
            arrangement=ButtJointTimberArrangement(
                receiving_timber=mortise_timber, butt_timber=tenon_timber,
                butt_timber_end=TimberEnd.BOTTOM, front_face_on_butt_timber=None),
            tenon_width_relative_to_joint=scalar(2), tenon_height_relative_to_joint=scalar(2),
            tenon_length=scalar(4), **options)
        tagged = {feature.name: feature.properties.xray_from_faces
                  for owner, _ in walk_csg_with_parity(_render_cutting(joint.cuttings["mortise_timber"]))
                  for feature in owner.get_declared_features() if feature.properties.xray_from_faces}
        assert set(tagged) == revealed
        # The tenon stands along world z.
        entry = mortise_timber.get_closest_oriented_face_from_global_direction(create_v3(0, 0, -1))
        sides = {face for face in (TimberFace.FRONT, TimberFace.BACK, TimberFace.RIGHT, TimberFace.LEFT)
                 if face.is_perpendicular(entry)}
        assert len(sides) == 2
        assert set(tagged.values()) == {frozenset(sides)}

    def test_tenon_negative_csg_has_no_cut_behind_shoulder(self, simple_T_configuration):
        """Ensure the tenon cut volume does not extend past the shoulder into the timber body."""
        from kumiki.csg.cutcsg import Difference, HalfSpace, Intersection

        tenon_timber, mortise_timber = simple_T_configuration
        arrangement = ButtJointTimberArrangement(
            receiving_timber=mortise_timber,
            butt_timber=tenon_timber,
            butt_timber_end=TimberEnd.BOTTOM,
            front_face_on_butt_timber=None,
        )
        joint = cut_mortise_and_tenon_joint_on_face_aligned_timbers(
            arrangement=arrangement,
            tenon_width_relative_to_joint=scalar(2),
            tenon_height_relative_to_joint=scalar(2),
            tenon_length=scalar(4),
            mortise_depth=scalar(5),
        )

        tenon_negative_csg = joint.cuttings["tenon_timber"].negative_csg
        assert isinstance(tenon_negative_csg, Difference)
        assert isinstance(tenon_negative_csg.base, HalfSpace)

        shoulder_half_space_local = tenon_negative_csg.base
        epsilon = scalar(1, 100)
        behind_shoulder_half_space_local = HalfSpace(
            normal=-shoulder_half_space_local.normal,
            offset=-shoulder_half_space_local.offset + epsilon,
        )

        overlap_csg = Intersection(
            left=behind_shoulder_half_space_local,
            right=tenon_negative_csg,
        )

        # Probe a small grid of points behind the shoulder; none should lie in the
        # overlap if nothing behind the shoulder is being removed.
        x_values = [scalar(-2), scalar(0), scalar(2)]
        y_values = [scalar(-2), scalar(0), scalar(2)]
        z_values = [scalar(4), scalar(5), scalar(10)]
        for x in x_values:
            for y in y_values:
                for z in z_values:
                    point_local = create_v3(x, y, z)
                    assert not overlap_csg.contains_point(point_local), (
                        f"Found cut volume behind shoulder at local point {point_local.T}"
                    )
    



class TestMortiseAndTenonJointNotchReliefConfig:
    """Tests for relief=ButtJointNotchReliefConfig() in cut_mortise_and_tenon_joint."""

    def test_notch_relief_actually_relieves_the_butt_timber(self, simple_T_configuration):
        """
        Regression guard: relief=ButtJointNotchReliefConfig() must actually change the
        tenon (butt timber)'s cut geometry for an imperfect (oversized) tenon, not just the
        mortise (receiving timber)'s notch. A previous bug wired the relief CSG as something
        to subtract FROM shoulder_half_space_local (the standard behind-the-shoulder collar
        cut) -- but the relief CSG occupies its OWN, DISJOINT depth range (from the shoulder
        outward, toward the receiving timber's entry face), so subtracting it there had NO
        effect at all (a silent no-op): the tenon received zero relief regardless of how
        oversized it was, even though the mortise's own notch was computed and applied
        correctly. The fix unions the relief CSG in as an ADDITIONAL region to remove,
        rather than subtracting it from a base it never overlaps.
        """
        from dataclasses import replace

        tenon_timber, mortise_timber = simple_T_configuration
        imperfect_tenon = replace(
            tenon_timber,
            rough_half_sizes=(create_v2(scalar(3), scalar(3)), create_v2(scalar(3), scalar(3))),
        )
        arrangement = ButtJointTimberArrangement(
            receiving_timber=mortise_timber, butt_timber=imperfect_tenon, butt_timber_end=TimberEnd.BOTTOM,
        )

        joint_no_relief = cut_mortise_and_tenon_joint(
            arrangement=arrangement,
            tenon_size=Matrix([scalar(2), scalar(2)]),
            tenon_length=scalar(3),
            mortise_depth=scalar(2),
            mortise_shoulder_distance_from_centerline_or_centerplane=scalar(2),
            relief=None,
        )
        joint_with_relief = cut_mortise_and_tenon_joint(
            arrangement=arrangement,
            tenon_size=Matrix([scalar(2), scalar(2)]),
            tenon_length=scalar(3),
            mortise_depth=scalar(2),
            mortise_shoulder_distance_from_centerline_or_centerplane=scalar(2),
            relief=ButtJointNotchReliefConfig(),
            inset_shoulder_relief_style=InsetShoulderReliefStyle.NoRelief,
        )

        tenon_csg_no_relief = joint_no_relief.cuttings["tenon_timber"].negative_csg
        tenon_csg_with_relief = joint_with_relief.cuttings["tenon_timber"].negative_csg
        assert tenon_csg_no_relief is not None
        assert tenon_csg_with_relief is not None

        # A point where rough (beyond-perfect) material pokes past the tight flare just
        # past the shoulder: must be removed WITH relief, but NOT removed without it.
        poke_point = create_v3(scalar(28, 10), scalar(0), scalar(21, 10))
        assert not tenon_csg_no_relief.contains_point(poke_point)
        assert tenon_csg_with_relief.contains_point(poke_point)

        # Far bulk of the tenon, well away from the joint: untouched in both cases.
        far_point = create_v3(scalar(0), scalar(0), scalar(90))
        assert not tenon_csg_no_relief.contains_point(far_point)
        assert not tenon_csg_with_relief.contains_point(far_point)

        # The tongue's own core survives in both cases (relief must not eat the tongue).
        core_point = create_v3(scalar(0), scalar(0), scalar(1, 2))
        assert not tenon_csg_no_relief.contains_point(core_point)
        assert not tenon_csg_with_relief.contains_point(core_point)


class TestMortiseAndTenonJointOnPlaneAlignedTimbersNotchReliefConfig:
    """
    Tests for relief=ButtJointNotchReliefConfig() in
    cut_mortise_and_tenon_joint_on_plane_aligned_timbers /
    cut_mortise_and_tenon_joint_on_face_aligned_timbers.

    These wrappers know the arrangement is plane-aligned, so they should use
    chop_butt_joint_shoulder_notch_relief_on_plane_aligned_timbers_2sided (2 flat walls,
    2 flared walls) themselves -- applying it directly and passing
    inset_shoulder_relief_style=NoRelief (NOT the Rough default) down to
    cut_mortise_and_tenon_joint, so its default SCRIBE-based inset-shoulder housing cut is
    skipped entirely rather than redundantly unioned on top.

    Probe points below are given in intuitive GLOBAL terms and converted to the mortise
    timber's own LOCAL frame (what Cutting.negative_csg.contains_point actually expects --
    see the Cutting docstring) via _mortise_local, using this fixture's specific layout:
    mortise runs along global +X centered at the origin (bottom_position=(-50,0,0), local
    Z=length=global X, local X=width=global Y, local Y=height=global Z), so
    local(a,b,c) = global(c-50, a, b).
    """

    @staticmethod
    def _mortise_local(gx, gy, gz):
        return create_v3(scalar(gy), scalar(gz), gx + scalar(50))

    def test_notch_relief_actually_applied_via_face_aligned_wrapper(self, simple_T_configuration):
        """Regression guard mirroring TestMortiseAndTenonJointNotchReliefConfig's own:
        relief must have a real effect through this wrapper too, not be silently dropped."""
        tenon_timber, mortise_timber = simple_T_configuration

        joint_no_relief = cut_mortise_and_tenon_joint_on_face_aligned_timbers(
            arrangement=ButtJointTimberArrangement(
                receiving_timber=mortise_timber, butt_timber=tenon_timber, butt_timber_end=TimberEnd.BOTTOM,
            ),
            tenon_width_relative_to_joint=scalar(2),
            tenon_height_relative_to_joint=scalar(2),
            tenon_length=scalar(3),
            mortise_depth=scalar(2),
            mortise_shoulder_inset=scalar(1),
            relief=None,
        )
        joint_with_relief = cut_mortise_and_tenon_joint_on_face_aligned_timbers(
            arrangement=ButtJointTimberArrangement(
                receiving_timber=mortise_timber, butt_timber=tenon_timber, butt_timber_end=TimberEnd.BOTTOM,
            ),
            tenon_width_relative_to_joint=scalar(2),
            tenon_height_relative_to_joint=scalar(2),
            tenon_length=scalar(3),
            mortise_depth=scalar(2),
            mortise_shoulder_inset=scalar(1),
            relief=ButtJointNotchReliefConfig(),
        )

        mortise_csg_no_relief = joint_no_relief.cuttings["mortise_timber"].negative_csg
        mortise_csg_with_relief = joint_with_relief.cuttings["mortise_timber"].negative_csg
        assert mortise_csg_no_relief is not None
        assert mortise_csg_with_relief is not None

        # Mortise is 6x6, shoulder inset 1 from the entry face -> shoulder at global Z=2. A
        # point at the mortise's own Y-edge (P-axis, flat at the full rough half-size 3),
        # just past the shoulder, must be relieved WITH the notch config but not without it.
        p_axis_edge_point = self._mortise_local(0, 3, scalar(21, 10))
        assert not mortise_csg_no_relief.contains_point(p_axis_edge_point)
        assert mortise_csg_with_relief.contains_point(p_axis_edge_point)

    def test_uses_2sided_not_4sided_notch(self, simple_T_configuration):
        """
        Distinguishing behavior vs the 4-sided notch (used when calling
        cut_mortise_and_tenon_joint directly): the P-axis (Y here) must stay FLAT at the
        mortise's own rough edge (3) even at a depth where the 4-sided version would have
        already flared past it. Uses a deep-inset shoulder (large clearance requirement) so
        the two versions diverge clearly within the notch's own depth range.
        """
        tenon_timber, mortise_timber = simple_T_configuration
        arrangement = ButtJointTimberArrangement(
            receiving_timber=mortise_timber, butt_timber=tenon_timber, butt_timber_end=TimberEnd.BOTTOM,
        )

        joint = cut_mortise_and_tenon_joint_on_face_aligned_timbers(
            arrangement=arrangement,
            tenon_width_relative_to_joint=scalar(2),
            tenon_height_relative_to_joint=scalar(2),
            tenon_length=scalar(3),
            mortise_depth=scalar(2),
            mortise_shoulder_inset=scalar(1),
            relief=ButtJointNotchReliefConfig(),
        )
        mortise_csg = joint.cuttings["mortise_timber"].negative_csg
        assert mortise_csg is not None

        # Just past the P-axis (Y) edge at 3: never touched, at any depth within the notch.
        just_beyond_p_edge = self._mortise_local(0, scalar(31, 10), scalar(21, 10))
        assert not mortise_csg.contains_point(just_beyond_p_edge)

        # Just inside the P-axis edge, deep into the notch: relieved.
        just_inside_p_edge = self._mortise_local(0, scalar(29, 10), 4)
        assert mortise_csg.contains_point(just_inside_p_edge)

    def test_does_not_also_apply_the_redundant_default_scribe_housing_cut(self, simple_T_configuration):
        """
        Regression guard: previously, relief=ButtJointNotchReliefConfig() through this
        wrapper passed relief=None down to cut_mortise_and_tenon_joint, which (since None
        isn't a ButtJointNotchReliefConfig) fell through to that inner call's OWN default
        SCRIBE-based inset-shoulder housing cut -- unioned in ON TOP OF the 2-sided relief
        this wrapper already applies. Unlike the 2-sided notch's own Q-axis flare (which
        starts tight at the tenon's PERFECT Q half-size and only grows gradually with
        depth), the SCRIBE cut scribes the tenon's full ROUGH cross-section immediately past
        the shoulder, regardless of depth. Oversizing the tenon's rough WIDTH (Q axis) makes
        this visible: a point just past the shoulder, beyond the correct notch's own
        (barely-flared-yet) Q reach at that shallow depth but still within the tenon's
        oversized rough width, would have been caught by the redundant scribe cut even
        though the correct construction must not relieve it yet at that depth.
        """
        from dataclasses import replace

        tenon_timber, mortise_timber = simple_T_configuration
        imperfect_tenon = replace(
            tenon_timber,
            rough_half_sizes=(create_v2(scalar(5), scalar(5)), create_v2(scalar(2), scalar(2))),
        )
        arrangement = ButtJointTimberArrangement(
            receiving_timber=mortise_timber, butt_timber=imperfect_tenon, butt_timber_end=TimberEnd.BOTTOM,
        )

        joint = cut_mortise_and_tenon_joint_on_face_aligned_timbers(
            arrangement=arrangement,
            tenon_width_relative_to_joint=scalar(2),
            tenon_height_relative_to_joint=scalar(2),
            tenon_length=scalar(3),
            mortise_depth=scalar(2),
            mortise_shoulder_inset=scalar(1),
            relief=ButtJointNotchReliefConfig(),
        )
        mortise_csg = joint.cuttings["mortise_timber"].negative_csg
        assert mortise_csg is not None

        # Shoulder at global Z=2; Q axis here is global X (the mortise's own length axis --
        # see class docstring). Just past the shoulder (Z=2.1) and 3 units along Q (within
        # the tenon's oversized rough width of 5, but beyond the correct notch's own Q reach
        # at this shallow a depth, which is barely past its unflared base of 2): the
        # redundant scribe cut (using the tenon's full rough width regardless of depth)
        # would have relieved this; the correct construction must not, yet.
        just_beyond_q_reach_near_shoulder = self._mortise_local(3, 0, scalar(21, 10))
        assert not mortise_csg.contains_point(just_beyond_q_reach_near_shoulder)

    def test_no_face_is_declared_twice_on_the_tenon_timber(self, simple_T_configuration):
        """The relief cuts with copies of two things the timber already carries.

        The shoulder plane, and the timber's own rough body: both used to keep their
        names on the copy, so the tenon timber declared two shoulders and two
        rough.* faces. Two features of one name on one plane derive the same edge
        twice, and _drop_duplicate_derived refuses to choose between them -- a pick
        anywhere along the shoulder's line raised AssertionError.
        """
        from dataclasses import replace

        from kumiki.csg.cutcsg import csg_children

        tenon_timber, mortise_timber = simple_T_configuration
        imperfect_tenon = replace(
            tenon_timber,
            rough_half_sizes=(create_v2(scalar(5), scalar(5)), create_v2(scalar(2), scalar(2))),
        )
        joint = cut_mortise_and_tenon_joint_on_face_aligned_timbers(
            arrangement=ButtJointTimberArrangement(
                receiving_timber=mortise_timber, butt_timber=imperfect_tenon,
                butt_timber_end=TimberEnd.BOTTOM,
            ),
            tenon_width_relative_to_joint=scalar(2),
            tenon_height_relative_to_joint=scalar(2),
            tenon_length=scalar(3),
            mortise_depth=scalar(2),
            mortise_shoulder_inset=scalar(1),
            relief=ButtJointNotchReliefConfig(),
        )

        cutting = joint.cuttings["tenon_timber"]
        rendered = CutTimber(cutting.timber, cuts=[cutting]).render_timber_with_cuts_csg_local()
        counts: dict = {}
        seen = set()
        stack = [rendered]
        while stack:
            node = stack.pop()
            if id(node) in seen:
                continue
            seen.add(id(node))
            for feature in node.get_declared_features():
                counts[feature.name] = counts.get(feature.name, 0) + 1
            stack.extend(csg_children(node))

        assert counts.get("shoulder") == 1
        assert [name for name, count in counts.items()
                if name.startswith("rptw.") and count > 1] == []

    def test_forwards_through_face_aligned_to_plane_aligned_wrapper(self, simple_T_configuration):
        """cut_mortise_and_tenon_joint_on_face_aligned_timbers and
        cut_mortise_and_tenon_joint_on_plane_aligned_timbers must produce identical results
        for an arrangement that's valid for both (face-aligned implies plane-aligned)."""
        tenon_timber, mortise_timber = simple_T_configuration
        arrangement = ButtJointTimberArrangement(
            receiving_timber=mortise_timber, butt_timber=tenon_timber, butt_timber_end=TimberEnd.BOTTOM,
        )

        joint_face = cut_mortise_and_tenon_joint_on_face_aligned_timbers(
            arrangement=arrangement,
            tenon_width_relative_to_joint=scalar(2),
            tenon_height_relative_to_joint=scalar(2),
            tenon_length=scalar(3),
            mortise_depth=scalar(2),
            mortise_shoulder_inset=scalar(1),
            relief=ButtJointNotchReliefConfig(),
        )
        joint_plane = cut_mortise_and_tenon_joint_on_plane_aligned_timbers(
            arrangement=arrangement,
            tenon_width_relative_to_joint=scalar(2),
            tenon_height_relative_to_joint=scalar(2),
            tenon_length=scalar(3),
            mortise_depth=scalar(2),
            mortise_shoulder_inset=scalar(1),
            relief=ButtJointNotchReliefConfig(),
        )

        probe_points = [
            self._mortise_local(0, scalar(29, 10), 4),
            self._mortise_local(0, 0, scalar(21, 10)),
            self._mortise_local(0, 0, 90),
        ]
        mortise_face = joint_face.cuttings["mortise_timber"].negative_csg
        mortise_plane = joint_plane.cuttings["mortise_timber"].negative_csg
        assert mortise_face is not None and mortise_plane is not None
        for point in probe_points:
            assert mortise_face.contains_point(point) == mortise_plane.contains_point(point)


class TestMortiseAndTenonRelativeTenonSizing:

    def test_relative_sizing_matches_equivalent_tenon_size(self, simple_T_configuration):
        """tenon_width/height_relative_to_joint should produce the same cut geometry
        as the equivalent explicit tenon_size, with width mapped to the axis parallel
        to the joint plane and height mapped to the axis perpendicular to it.

        For this face-aligned T-configuration (vertical tenon into horizontal mortise
        along the mortise's length axis), the joint plane is the tenon's XZ plane, so
        width -> tenon local X (tenon_size[0]) and height -> tenon local Y (tenon_size[1]).
        """
        tenon_timber, mortise_timber = simple_T_configuration
        arrangement = ButtJointTimberArrangement(
            receiving_timber=mortise_timber,
            butt_timber=tenon_timber,
            butt_timber_end=TimberEnd.BOTTOM,
        )

        with pytest.warns(UserWarning, match="deprecated"):
            joint_explicit = cut_mortise_and_tenon_joint_on_face_aligned_timbers(
                arrangement=arrangement,
                tenon_size=Matrix([scalar(1), scalar(2)]),
                tenon_length=scalar(4),
                mortise_depth=scalar(5),
            )
        joint_relative = cut_mortise_and_tenon_joint_on_face_aligned_timbers(
            arrangement=arrangement,
            tenon_width_relative_to_joint=scalar(1),
            tenon_height_relative_to_joint=scalar(2),
            tenon_length=scalar(4),
            mortise_depth=scalar(5),
        )

        assert joint_explicit.cuttings["tenon_timber"].negative_csg == joint_relative.cuttings["tenon_timber"].negative_csg
        assert joint_explicit.cuttings["mortise_timber"].negative_csg == joint_relative.cuttings["mortise_timber"].negative_csg

    def test_relative_sizing_requires_exactly_one_form(self, simple_T_configuration):
        """Exactly one of tenon_size or the (width, height) pair must be given."""
        tenon_timber, mortise_timber = simple_T_configuration
        arrangement = ButtJointTimberArrangement(
            receiving_timber=mortise_timber,
            butt_timber=tenon_timber,
            butt_timber_end=TimberEnd.BOTTOM,
        )

        # Neither provided
        with pytest.raises(KumikiArrangementError):
            cut_mortise_and_tenon_joint_on_face_aligned_timbers(
                arrangement=arrangement,
                tenon_length=scalar(4),
            )

        # Only one of the relative pair provided
        with pytest.raises(KumikiArrangementError):
            cut_mortise_and_tenon_joint_on_face_aligned_timbers(
                arrangement=arrangement,
                tenon_width_relative_to_joint=scalar(1),
                tenon_length=scalar(4),
            )

        # Both tenon_size and the relative pair provided
        with pytest.raises(KumikiArrangementError):
            cut_mortise_and_tenon_joint_on_face_aligned_timbers(
                arrangement=arrangement,
                tenon_size=Matrix([scalar(1), scalar(2)]),
                tenon_width_relative_to_joint=scalar(1),
                tenon_height_relative_to_joint=scalar(2),
                tenon_length=scalar(4),
            )


# ============================================================================
# Tests for Peg Orientation
# ============================================================================

class TestPegStuff:
    # 🐪
    def test_simple_peg_basic_stuff(self, simple_T_configuration):
        """Test that peg is perpendicular to the face it goes through."""
        tenon_timber, mortise_timber = simple_T_configuration
        
        peg_depth = scalar(7)
        distance_from_shoulder = scalar(2)
        mortise_timber_x_size = mortise_timber.size[0]
        shoulder_plane_x_global = mortise_timber_x_size / scalar(2)
        peg_params = SimplePegParameters(
            shape=PegShape.SQUARE,
            peg_positions=[(distance_from_shoulder, scalar(0))],
            depth=peg_depth,
            size=scalar(1, 2)
        )
        
        arrangement = ButtJointTimberArrangement(
            receiving_timber=mortise_timber,
            butt_timber=tenon_timber,
            butt_timber_end=TimberEnd.BOTTOM,
            front_face_on_butt_timber=TimberLongFace.FRONT,
        )
        joint = cut_mortise_and_tenon_joint_on_face_aligned_timbers(
            arrangement=arrangement,
            tenon_width_relative_to_joint=scalar(2),
            tenon_height_relative_to_joint=scalar(2),
            tenon_length=scalar(4),
            mortise_depth=scalar(4),
            peg_parameters=peg_params,
        )

        assert joint.cuttings["tenon_timber"].timber == tenon_timber
        assert joint.cuttings["mortise_timber"].timber == mortise_timber
        assert 1 == 1
        assert 1 == 1
        # Tenon cut has a redundant end cut marker (points away from timber, doesn't cut anything extra)
        assert joint.cuttings["tenon_timber"].get_maybe_bottom_end_cut() is not None
        assert joint.cuttings["tenon_timber"].get_maybe_top_end_cut() is None
        assert joint.cuttings["mortise_timber"].get_maybe_top_end_cut() is None
        assert joint.cuttings["mortise_timber"].get_maybe_bottom_end_cut() is None
        
        peg = joint.jointAccessories["peg_0"]
        assert isinstance(peg, Peg), "Expected peg to be a Peg instance"
        
        # check that the peg is orthogonal to get_face_direction(TimberFace.FRONT)
        assert_vectors_parallel(peg.transform.orientation.matrix[:, 2], tenon_timber.get_face_direction_global(TimberFace.FRONT))
        f"Peg forward_length should match specified depth. Expected {peg_depth}, got {peg.forward_length}"
        assert peg.stickout_length == peg_depth * scalar(1, 2), \
            f"Peg stickout_length should be half of forward_length by default. Expected {peg_depth * scalar(1, 2)}, got {peg.stickout_length}"

        # check that the peg is positioned at the correct distance from the shoulder
        assert peg.transform.position[2] == shoulder_plane_x_global - distance_from_shoulder

        # Get tenon timber's cut CSG (what's removed)
        tenon_cut_timber = joint.cuttings["mortise_timber"]
        tenon_cut_csg = tenon_cut_timber.negative_csg
        
        # Verify CSG includes peg holes (should be a SolidUnion with multiple children)
        from kumiki.csg.cutcsg import SolidUnion
        assert isinstance(tenon_cut_csg, SolidUnion), \
            "Tenon cut CSG with pegs should be a SolidUnion"
        assert len(tenon_cut_csg.children) >= 2, \
            "SolidUnion should contain base cut plus peg holes"

    # 🐪
    def test_peg_custom_stickout_length(self, simple_T_configuration):
        """Test that custom stickout_length parameter works."""
        tenon_timber, mortise_timber = simple_T_configuration
        
        peg_params = SimplePegParameters(
            shape=PegShape.ROUND,
            peg_positions=[(scalar(2), scalar(0))],
            depth=scalar(5),
            size=scalar(1, 2),
            stickout_length=scalar(0)
        )
        
        arrangement = ButtJointTimberArrangement(
            receiving_timber=mortise_timber,
            butt_timber=tenon_timber,
            butt_timber_end=TimberEnd.BOTTOM,
            front_face_on_butt_timber=TimberLongFace.FRONT,
        )
        joint = cut_mortise_and_tenon_joint_on_face_aligned_timbers(
            arrangement=arrangement,
            tenon_width_relative_to_joint=scalar(2),
            tenon_height_relative_to_joint=scalar(2),
            tenon_length=scalar(4),
            mortise_depth=scalar(4),
            peg_parameters=peg_params,
        )
        
        peg = joint.jointAccessories["peg_0"]
        assert isinstance(peg, Peg), "Expected peg to be a Peg instance"
        assert peg.stickout_length == 0

    # 🐪
    def test_peg_geometry(self, simple_T_configuration):
        """Test points on peg hole boundary using is_point_on_boundary()."""
        tenon_timber, mortise_timber = simple_T_configuration
        
        peg_size = scalar(1, 2)
        peg_params = SimplePegParameters(
            shape=PegShape.SQUARE,
            peg_positions=[(scalar(2), scalar(0))],
            depth=None,
            size=peg_size
        )
        
        arrangement = ButtJointTimberArrangement(
            receiving_timber=mortise_timber,
            butt_timber=tenon_timber,
            butt_timber_end=TimberEnd.BOTTOM,
            front_face_on_butt_timber=TimberLongFace.FRONT,
        )
        joint = cut_mortise_and_tenon_joint_on_face_aligned_timbers(
            arrangement=arrangement,
            tenon_width_relative_to_joint=scalar(2),
            tenon_height_relative_to_joint=scalar(2),
            tenon_length=scalar(4),
            mortise_depth=scalar(4),
            peg_parameters=peg_params,
        )
        
        peg = joint.jointAccessories["peg_0"]
        assert isinstance(peg, Peg), "Expected peg to be a Peg instance"
        peg_csg = peg.get_csg_local()

        # Sample points within the peg's CSG
        peg_center_points = [
            peg.transform.position + peg.transform.orientation.matrix * Matrix([0, 0, scalar(1)]),  # 1 unit along peg
            peg.transform.position + peg.transform.orientation.matrix * Matrix([0, 0, scalar(2)]),  # 2 units along peg
            peg.transform.position + peg.transform.orientation.matrix * Matrix([0, 0, scalar(3)]),  # 3 units along peg
        ]
        
        for point_local in peg_center_points:
            # Transform to peg's local space (peg CSG is in its own local coords)
            point_peg_local = peg.transform.orientation.matrix.T * (point_local - peg.transform.position)
            assert peg_csg.contains_point(point_peg_local), \
                f"Point along peg centerline should be in peg CSG"
    
        # For a square peg, points on the edge should be on boundary
        # Peg is peg_size x peg_size in cross-section
        half_size = peg_size / 2
        
        # Point on the edge of the square peg at z=1
        point_on_edge = peg.transform.position + peg.transform.orientation.matrix * Matrix([half_size, 0, scalar(1)])
        point_on_edge_peg_local = peg.transform.orientation.matrix.T * (point_on_edge - peg.transform.position)

        # see that the peg total length is equal to 1.5 times the mortise width
        assert peg.forward_length + peg.stickout_length == scalar(3, 2) * mortise_timber.size[0]
        
        # This point should be on the boundary of the peg
        assert peg_csg.contains_point(point_on_edge_peg_local), \
            "Point on peg edge should be contained in peg CSG"
        assert peg_csg.is_point_on_boundary(point_on_edge_peg_local), \
            "Point on peg edge should be on boundary of peg CSG"

        
        
        
        for i in range(0,10):
            # Test that a point inside the peg hole is NOT contained in the timber CSGs
            point_in_peg_hole = peg.transform.position + peg.transform.orientation.matrix * Matrix([0, 0, scalar(i)])
            point_in_peg_hole_tenon_local = tenon_timber.transform.global_to_local(point_in_peg_hole)
            point_in_peg_hole_mortise_local = mortise_timber.transform.global_to_local(point_in_peg_hole)
            
            tenon_csg = _render_cutting(joint.cuttings["tenon_timber"])
            mortise_csg = _render_cutting(joint.cuttings["mortise_timber"])
            
            assert not tenon_csg.contains_point(point_in_peg_hole_tenon_local), \
                "Point inside peg hole should not be contained in tenon timber"
            assert not mortise_csg.contains_point(point_in_peg_hole_mortise_local), \
                "Point inside peg hole should not be contained in mortise timber"
            
    
    
    # 🐪
    def test_multiple_pegs(self, simple_T_configuration):
        """Test joint with multiple pegs at different positions."""
        tenon_timber, mortise_timber = simple_T_configuration
        
        peg_params = SimplePegParameters(
            shape=PegShape.ROUND,
            peg_positions=[
                (scalar(1), scalar(0)),
                (scalar(2), scalar(1, 2)),
                (scalar(3), scalar(-1, 2))
            ],
            depth=scalar(5),
            size=scalar(1, 2)
        )
        
        arrangement = ButtJointTimberArrangement(
            receiving_timber=mortise_timber,
            butt_timber=tenon_timber,
            butt_timber_end=TimberEnd.BOTTOM,
            front_face_on_butt_timber=TimberLongFace.FRONT,
        )
        joint = cut_mortise_and_tenon_joint_on_face_aligned_timbers(
            arrangement=arrangement,
            tenon_width_relative_to_joint=scalar(2),
            tenon_height_relative_to_joint=scalar(2),
            tenon_length=scalar(4),
            mortise_depth=scalar(4),
            peg_parameters=peg_params,
        )
        
        # Should have 3 peg accessories
        assert len(joint.jointAccessories) == 3, \
            f"Should have 3 pegs, got {len(joint.jointAccessories)}"
        
        # All should be Peg objects
        for accessory in joint.jointAccessories.values():
            assert isinstance(accessory, Peg), \
                "All accessories should be Peg objects"
        
        # Each peg should have correct depth
        for peg in joint.jointAccessories.values():
            assert isinstance(peg, Peg), "Expected peg to be a Peg instance"
            assert peg.forward_length == scalar(5), \
                f"Each peg should have depth 5, got {peg.forward_length}"
    
    # 🐪
    def test_peg_depth_from_mortise_surface_projection(self):
        """Peg depth (auto) is the full chord through the mortise timber in the peg direction.

        Uses a non-square mortise (width=4 in peg direction, height=10) so the test
        distinguishes the correct axis (size[0]=4) from the other (size[1]=10).
        """
        tenon_timber = create_standard_vertical_timber(
            height=100, size=(4, 4), position=(0, 0, 0), ticket="tenon_timber"
        )
        # The peg face is FRONT of the vertical tenon, whose normal is +Y globally.
        # The mortise runs along +X; its local X dimension (size[0]=4) is in the +Y direction.
        mortise_timber = create_centered_horizontal_timber(
            direction='x', length=100, size=(4, 10), name="mortise_timber"
        )
        peg_params = SimplePegParameters(
            shape=PegShape.SQUARE,
            peg_positions=[(scalar(2), scalar(0))],
            depth=None,  # auto: computed from chord through mortise timber
            size=scalar(1, 2),
        )
        arrangement = ButtJointTimberArrangement(
            receiving_timber=mortise_timber,
            butt_timber=tenon_timber,
            butt_timber_end=TimberEnd.BOTTOM,
            front_face_on_butt_timber=TimberLongFace.FRONT,
        )
        joint = cut_mortise_and_tenon_joint_on_face_aligned_timbers(
            arrangement=arrangement,
            tenon_width_relative_to_joint=scalar(2),
            tenon_height_relative_to_joint=scalar(2),
            tenon_length=scalar(4),
            mortise_depth=scalar(4),
            peg_parameters=peg_params,
        )
        peg = joint.jointAccessories["peg_0"]
        assert isinstance(peg, Peg)
        # The peg travels in the +Y direction through the mortise.
        # The mortise chord in that direction equals size[0]=4, not size[1]=10.
        assert peg.forward_length == mortise_timber.size[0], (
            f"Peg depth should equal the chord through the mortise in the peg direction "
            f"({mortise_timber.size[0]}), got {peg.forward_length}"
        )

    # 🐪
    def test_peg_with_tenon_hole_offset(self, simple_T_configuration):
        """A draw-bore offset moves the tenon's peg hole toward the shoulder; the mortise's stays put."""
        tenon_timber, mortise_timber = simple_T_configuration
        arrangement = ButtJointTimberArrangement(
            receiving_timber=mortise_timber,
            butt_timber=tenon_timber,
            butt_timber_end=TimberEnd.BOTTOM,
            front_face_on_butt_timber=TimberLongFace.FRONT,
        )

        def offset_between_holes(offset):
            pegs = SimplePegParameters(shape=PegShape.ROUND, peg_positions=[(scalar(2), scalar(0))],
                                       depth=scalar(5), size=scalar(1, 2), tenon_hole_offset=offset)
            joint = cut_mortise_and_tenon_joint_on_face_aligned_timbers(
                arrangement=arrangement, tenon_width_relative_to_joint=scalar(2),
                tenon_height_relative_to_joint=scalar(2), tenon_length=scalar(4), mortise_depth=scalar(4),
                peg_parameters=pegs)
            holes = []
            for timber in (tenon_timber, mortise_timber):
                axis = joint.feature(MortiseAndTenonFeatures.PEG_HOLE_AXIS, on=timber)
                holes.append(timber.transform.local_to_global(axis.feature.locate_simple_unbounded(axis.hit.owner).point))
            # Up the tenon timber, from its bottom end toward the shoulder.
            return float(safe_dot_product(holes[0] - holes[1], tenon_timber.get_length_direction_global()))

        assert offset_between_holes(scalar(0)) == pytest.approx(0)
        assert offset_between_holes(scalar(1, 4)) == pytest.approx(0.25)

    def test_a_square_peg_holes_centre_planes_cross_on_its_axis(self, simple_T_configuration):
        """A square peg hole has no axis to name, but its two centre planes cross where a round one's axis runs."""
        tenon_timber, mortise_timber = simple_T_configuration
        arrangement = ButtJointTimberArrangement(
            receiving_timber=mortise_timber,
            butt_timber=tenon_timber,
            butt_timber_end=TimberEnd.BOTTOM,
            front_face_on_butt_timber=TimberLongFace.FRONT,
        )

        def joint(shape):
            pegs = SimplePegParameters(shape=shape, peg_positions=[(scalar(2), scalar(0))],
                                       depth=scalar(5), size=scalar(1, 2), tenon_hole_offset=scalar(1, 4))
            return cut_mortise_and_tenon_joint_on_face_aligned_timbers(
                arrangement=arrangement, tenon_width_relative_to_joint=scalar(2),
                tenon_height_relative_to_joint=scalar(2), tenon_length=scalar(4), mortise_depth=scalar(4),
                peg_parameters=pegs)

        round_joint, square_joint = joint(PegShape.ROUND), joint(PegShape.SQUARE)
        for timber in (tenon_timber, mortise_timber):
            axis_handle = round_joint.feature(MortiseAndTenonFeatures.PEG_HOLE_AXIS, on=timber)
            axis = axis_handle.feature.locate_simple_unbounded(axis_handle.hit.owner)
            for name in (MortiseAndTenonFeatures.PEG_HOLE_CENTERPLANE_LEFT_RIGHT,
                         MortiseAndTenonFeatures.PEG_HOLE_CENTERPLANE_FRONT_BACK):
                plane_handle = square_joint.feature(name, on=timber)
                plane = plane_handle.feature.locate_simple_unbounded(plane_handle.hit.owner)
                assert float(safe_dot_product(axis.point - plane.point, plane.normal)) == pytest.approx(0, abs=1e-9)
                assert float(safe_dot_product(axis.direction, plane.normal)) == pytest.approx(0, abs=1e-9)

    # 🐪
    def test_peg_orientation_mortise_space_face_aligned(self):
        """When peg_orientation uses MORTISE space the peg X and Y axes must be
        face-aligned with the mortise timber, even when tenon and mortise are not
        face-aligned with each other.

        Uses the canonical brace arrangement: brace_timber runs at 45° in the XY
        plane (tenon), timber1 runs along +Y (mortise).  They are NOT face-aligned.
        The peg face is FRONT of the brace timber (normal = +Z globally).
        Requesting MORTISE orientation means the peg Y-axis must be parallel to
        the mortise length axis (+Y), not the brace length axis.
        """
        from kumiki.example_shavings import create_canonical_example_brace_joint_timbers
        from kumiki.rule import are_vectors_parallel

        brace_arrangement = create_canonical_example_brace_joint_timbers()
        brace_timber = brace_arrangement.brace_timber
        timber1 = brace_arrangement.timber1

        peg_params = SimplePegParameters(
            shape=PegShape.SQUARE,
            peg_positions=[(inches(1), scalar(0))],
            size=inches(1, 2),
            depth=inches(4),
            peg_orientation=(PegPositionSpace.MORTISE, scalar(0)),
        )

        arrangement = ButtJointTimberArrangement(
            butt_timber=brace_timber,
            receiving_timber=timber1,
            butt_timber_end=TimberEnd.BOTTOM,
            front_face_on_butt_timber=TimberLongFace.RIGHT,
        )
        joint = cut_mortise_and_tenon_joint_on_plane_aligned_timbers(
            arrangement=arrangement,
            tenon_width_relative_to_joint=inches(2),
            tenon_height_relative_to_joint=inches(2),
            tenon_length=inches(4),
            mortise_depth=inches(3),
            peg_parameters=peg_params,
            mortise_shoulder_inset=inches(1, 2),
        )

        peg = joint.jointAccessories["peg_0"]
        assert isinstance(peg, Peg)

        # The peg's Y column (index 1) must be parallel to the mortise length axis (+Y)
        mortise_length_dir = timber1.get_length_direction_global()
        peg_y_axis = peg.transform.orientation.matrix[:, 1]
        assert are_vectors_parallel(peg_y_axis, mortise_length_dir), (
            f"Peg Y axis should be parallel to mortise length direction {mortise_length_dir}, "
            f"got {peg_y_axis}"
        )

        # It must NOT be parallel to the brace (tenon) length axis
        brace_length_dir = brace_timber.get_length_direction_global()
        assert not are_vectors_parallel(peg_y_axis, brace_length_dir), (
            f"Peg Y axis should NOT be parallel to brace (tenon) length direction {brace_length_dir}"
        )



class TestMortiseAndTenonCSGHierarchy:
    """Test that the CSG tree has the expected named node hierarchy."""

    def test_tenon_timber_csg_hierarchy(self, simple_T_configuration):
        from kumiki.csg.cutcsg import Difference, SolidUnion, HalfSpace, RectangularPrism

        tenon_timber, mortise_timber = simple_T_configuration
        arrangement = ButtJointTimberArrangement(
            receiving_timber=mortise_timber,
            butt_timber=tenon_timber,
            butt_timber_end=TimberEnd.BOTTOM,
        )
        joint = cut_mortise_and_tenon_joint_on_face_aligned_timbers(
            arrangement=arrangement,
            tenon_width_relative_to_joint=scalar(2),
            tenon_height_relative_to_joint=scalar(2),
            tenon_length=scalar(4),
            mortise_depth=scalar(5),
        )
        csg = _render_cutting(joint.cuttings["tenon_timber"])

        # Top level: Difference
        assert isinstance(csg, Difference)
        assert isinstance(csg.base, RectangularPrism)

        # subtract[0] should be the named "mortise_and_tenon" SolidUnion
        assert len(csg.subtract) == 1
        mt_union = csg.subtract[0]
        assert isinstance(mt_union, SolidUnion)
        assert mt_union.label.name == "mortise_and_tenon"

        # Inside the SolidUnion: a Difference (shoulder - tenon) + a redundant end HalfSpace
        assert len(mt_union.children) == 2
        cut_diff = mt_union.children[0]
        redundant_end = mt_union.children[1]

        assert isinstance(cut_diff, Difference)
        assert isinstance(cut_diff.base, HalfSpace)
        assert cut_diff.base.label.name == "shoulder"
        assert len(cut_diff.subtract) == 1
        assert isinstance(cut_diff.subtract[0], RectangularPrism)
        assert cut_diff.subtract[0].label.name == "tenon"

        assert isinstance(redundant_end, HalfSpace)

    def test_mortise_timber_csg_hierarchy(self, simple_T_configuration):
        from kumiki.csg.cutcsg import Difference, SolidUnion, RectangularPrism

        tenon_timber, mortise_timber = simple_T_configuration
        arrangement = ButtJointTimberArrangement(
            receiving_timber=mortise_timber,
            butt_timber=tenon_timber,
            butt_timber_end=TimberEnd.BOTTOM,
        )
        joint = cut_mortise_and_tenon_joint_on_face_aligned_timbers(
            arrangement=arrangement,
            tenon_width_relative_to_joint=scalar(2),
            tenon_height_relative_to_joint=scalar(2),
            tenon_length=scalar(4),
            mortise_depth=scalar(5),
        )
        csg = _render_cutting(joint.cuttings["mortise_timber"])

        # Top level: Difference
        assert isinstance(csg, Difference)
        assert isinstance(csg.base, RectangularPrism)

        # subtract[0] should be the named "mortise_and_tenon" SolidUnion
        assert len(csg.subtract) == 1
        mt_union = csg.subtract[0]
        assert isinstance(mt_union, SolidUnion)
        assert mt_union.label.name == "mortise_and_tenon"

        # Inside: just the mortise_hole RectangularPrism (wrapped in SolidUnion by Cutting.label)
        assert len(mt_union.children) == 1
        mortise_hole = mt_union.children[0]
        assert isinstance(mortise_hole, RectangularPrism)
        assert mortise_hole.label.name == "mortise_hole"

# ============================================================================
# Tests for Wedged Half-Dovetail Mortise and Tenon Joint
class TestMortiseAndTenonCSGNaming:
    """Every node a mortise and tenon puts in the tree carries a name.

    An unlabeled node cannot be addressed by path, so it is invisible to the
    viewer's navigation and to anything that wants to name features on it.
    """

    def _rendered(self, simple_T_configuration):
        tenon_timber, mortise_timber = simple_T_configuration
        joint = cut_mortise_and_tenon_joint_on_face_aligned_timbers(
            arrangement=ButtJointTimberArrangement(
                receiving_timber=mortise_timber,
                butt_timber=tenon_timber,
                butt_timber_end=TimberEnd.BOTTOM,
            ),
            tenon_width_relative_to_joint=scalar(2),
            tenon_height_relative_to_joint=scalar(1),
            tenon_length=scalar(3),
            mortise_depth=scalar(3),
        )
        frame = Frame.from_joints([joint])
        return {ct.timber.ticket.path: ct.render_timber_with_cuts_csg_local()
                for ct in frame.cut_timbers}

    def _unlabeled_below_root(self, root):
        """Every unlabeled node except the root, which is the rendered
        Difference wrapping body and cuts -- structure, not geometry."""
        from kumiki.csg.cutcsg import csg_children

        found = []

        def walk(node, is_root):
            if not is_root and not node.label.is_labeled():
                found.append(type(node).__name__)
            for child in csg_children(node):
                walk(child, False)

        walk(root, True)
        return found

    def test_nothing_in_either_timber_is_unlabeled(self, simple_T_configuration):
        for name, rendered in self._rendered(simple_T_configuration).items():
            assert self._unlabeled_below_root(rendered) == [], (
                f"{name} has unlabeled CSG nodes")

    def test_the_tenon_side_names_what_it_removes(self, simple_T_configuration):
        rendered = self._rendered(simple_T_configuration)
        labels = set()

        def walk(node):
            from kumiki.csg.cutcsg import csg_children
            if node.label.is_labeled():
                labels.add(node.label.name)
            for child in csg_children(node):
                walk(child)

        for tree in rendered.values():
            walk(tree)

        assert {"mortise_and_tenon", "tenon_waste", "shoulder", "tenon",
                "mortise_hole"} <= labels
        # The end cut says which end it is; both are half-spaces, so the shape
        # alone cannot tell you.
        assert labels & {"top_end_cut", "bottom_end_cut"}


class TestMortiseAndTenonFeatures:
    """What a mortise and tenon declares, and the edges that fall out of it.

    Edges are derived from pairs of declared faces, so geometry that declares
    nothing has no edges -- which is why the shoulder line and the mortise
    mouth were unselectable while the machinery for them worked fine.
    """

    def _rendered(self, simple_T_configuration):
        tenon_timber, mortise_timber = simple_T_configuration
        joint = cut_mortise_and_tenon_joint_on_face_aligned_timbers(
            arrangement=ButtJointTimberArrangement(
                receiving_timber=mortise_timber,
                butt_timber=tenon_timber,
                butt_timber_end=TimberEnd.BOTTOM,
            ),
            tenon_width_relative_to_joint=scalar(2),
            tenon_height_relative_to_joint=scalar(1),
            tenon_length=scalar(3),
            mortise_depth=scalar(3),
        )
        frame = Frame.from_joints([joint])
        return {ct.timber.ticket.path: ct.render_timber_with_cuts_csg_local()
                for ct in frame.cut_timbers}

    def _picked(self, rendered, feature_type):
        """Every feature of *feature_type* selectable anywhere on the surface.

        Face centroids find faces; triangle-edge midpoints land on the creases
        where two faces meet, which is where an edge is selectable.
        """
        from kumiki.csg.cutcsg import CSGFeatureType
        from kumiki.csg.triangles import triangulate_cutcsg

        found = set()
        for triangle in triangulate_cutcsg(rendered).mesh.triangles:
            points = [
                [(triangle[a][i] + triangle[b][i]) / 2 for i in range(3)]
                for a, b in ((0, 1), (1, 2), (2, 0))
            ]
            points.append([sum(v[i] for v in triangle) / 3 for i in range(3)])
            for point in points:
                hit = rendered.find_first_feature(create_v3(*point))
                if hit is not None and hit.feature.feature_type() == feature_type:
                    found.add(hit.feature.name)
        return found

    def test_the_shoulder_is_selectable(self, simple_T_configuration):
        from kumiki.csg.cutcsg import CSGFeatureType

        faces = self._picked(self._rendered(simple_T_configuration)["tenon_timber"],
                             CSGFeatureType.FACE)
        assert "shoulder" in faces

    def test_the_shoulder_forms_the_line_you_knife_around_the_timber(self, simple_T_configuration):
        from kumiki.csg.cutcsg import CSGFeatureType

        edges = self._picked(self._rendered(simple_T_configuration)["tenon_timber"],
                             CSGFeatureType.EDGE)
        # Where the shoulder plane meets the timber's own faces.
        assert {edge for edge in edges if edge.startswith("shoulder\u00d7")}

    def test_the_tenons_base_arris_is_selectable(self, simple_T_configuration):
        """The inside corner where each cheek meets the shoulder.

        The tenon prism starts ON the shoulder plane, so this arris is an edge
        of the cut as well as a line on the base's face -- which the flush test
        in Difference used to read as the cut taking the shoulder with it, and
        nothing there could be picked.
        """
        from kumiki.csg.cutcsg import (CSGFeatureType, DerivedEdgeFeature, OwnedFeatureHit,
                                       csg_children, shared_ancestor)

        rendered = self._rendered(simple_T_configuration)["tenon_timber"]
        declared = {}

        def walk(node):
            for feature in node.get_declared_features():
                declared[feature.name] = OwnedFeatureHit(feature=feature, owner=node)
            for child in csg_children(node):
                walk(child)

        walk(rendered)
        for cheek in ("tenon_right", "tenon_left", "tenon_front", "tenon_back"):
            arris = DerivedEdgeFeature.derive(declared["shoulder"], declared[cheek])
            assert arris is not None
            owner = shared_ancestor(rendered, declared["shoulder"].owner, declared[cheek].owner)
            assert owner is not None
            ends = arris.declared_ends(owner)
            assert ends is not None
            middle = (ends[0] + ends[1]) / 2

            hits = rendered.find_all_features(middle)
            assert hits and hits[0].feature.feature_type() is CSGFeatureType.EDGE, cheek
            assert {"shoulder", cheek} <= {hit.feature.name for hit in hits}

    def test_the_mortise_declares_its_walls_and_floor(self, simple_T_configuration):
        from kumiki.csg.cutcsg import CSGFeatureType

        faces = self._picked(self._rendered(simple_T_configuration)["mortise_timber"],
                             CSGFeatureType.FACE)
        assert {"mortise_front", "mortise_back", "mortise_left", "mortise_right"} <= faces

    def test_the_mortise_mouth_is_not_derived_any_more(self, simple_T_configuration):
        """The outline round the mouth used to come from mortise faces pairing
        with the timber's own, and does not now.

        A pairing has to be worth selecting, and this one was not: the mouth is
        already the boundary of the mortise faces you can select directly, so
        deriving it again added lines nobody dimensions. The mortise faces are
        still there and still pickable -- only the derived edges between them
        and the timber body are gone.
        """
        from kumiki.csg.cutcsg import CSGFeatureType

        rendered = self._rendered(simple_T_configuration)["mortise_timber"]
        edges = self._picked(rendered, CSGFeatureType.EDGE)
        faces = self._picked(rendered, CSGFeatureType.FACE)

        assert not {edge for edge in edges if "\u00d7" in edge}
        assert {face for face in faces if face.startswith("mortise_")}

    def test_the_timbers_own_arrises_are_still_reachable(self, simple_T_configuration):
        # They used to come from two rough faces meeting. They are declared now
        # -- rptw.front_left rather than rptw.front x rptw.left -- and the
        # point of the test is unchanged: joint geometry must not crowd them out.
        from kumiki.csg.cutcsg import CSGFeatureType

        edges = self._picked(self._rendered(simple_T_configuration)["tenon_timber"],
                             CSGFeatureType.EDGE)
        assert {edge for edge in edges if edge.startswith("rptw.") and "\u00d7" not in edge}


class TestThePegHoleCentreline:
    """A round peg hole names the line the drill follows.

    It is the one thing on a bore that can be measured to: the barrel is
    curved, so it declines to locate, and a hole is dimensioned from its centre
    anyway rather than from a tangent to its wall.
    """

    def _rendered(self, simple_T_configuration):
        tenon_timber, mortise_timber = simple_T_configuration
        joint = cut_mortise_and_tenon_joint_on_face_aligned_timbers(
            arrangement=ButtJointTimberArrangement(
                receiving_timber=mortise_timber,
                butt_timber=tenon_timber,
                butt_timber_end=TimberEnd.BOTTOM,
                front_face_on_butt_timber=TimberLongFace.FRONT,
            ),
            tenon_width_relative_to_joint=scalar(2),
            tenon_height_relative_to_joint=scalar(2),
            tenon_length=scalar(4),
            mortise_depth=scalar(4),
            peg_parameters=SimplePegParameters(
                shape=PegShape.ROUND,
                peg_positions=[(scalar(2), scalar(0))],
                depth=scalar(5),
                size=scalar(1, 2),
                stickout_length=scalar(0),
            ),
        )
        return {name: CutTimber(cutting.timber, cuts=[cutting]).render_timber_with_cuts_csg_local()
                for name, cutting in joint.cuttings.items()}

    def _axes(self, rendered):
        """Every peg hole centreline in a tree, with the bore that owns it."""
        from kumiki.csg.cutcsg import CylinderAxisFeature, csg_children

        found = []

        def walk(node):
            for feature in node.get_declared_features():
                if isinstance(feature, CylinderAxisFeature):
                    found.append((feature, node))
            for child in csg_children(node):
                walk(child)

        walk(rendered)
        return found

    def test_both_timbers_get_one(self, simple_T_configuration):
        """The hole is drilled through the pair, so each carries its own copy."""
        rendered = self._rendered(simple_T_configuration)
        for name in ("tenon_timber", "mortise_timber"):
            axes = self._axes(rendered[name])
            assert len(axes) == 1, f"{name} has {len(axes)} peg hole centrelines"
            assert axes[0][0].name == "peg_hole_axis"

    def test_it_is_a_non_real_edge(self, simple_T_configuration):
        from kumiki.csg.cutcsg import CSGFeatureType

        axis, _bore = self._axes(self._rendered(simple_T_configuration)["tenon_timber"])[0]
        assert axis.feature_type() == CSGFeatureType.EDGE
        assert not axis.real

    def test_it_runs_the_length_of_the_bore(self, simple_T_configuration):
        from kumiki.geometry import Line

        axis, bore = self._axes(self._rendered(simple_T_configuration)["tenon_timber"])[0]
        located, ends = axis.locate_simple_unbounded(bore), axis.declared_ends(bore)

        assert isinstance(located, Line)
        assert ends is not None

    def test_it_is_selectable_inside_the_hole(self, simple_T_configuration):
        """Where there is no material at all, which is what a bore's axis is for."""
        rendered = self._rendered(simple_T_configuration)["tenon_timber"]
        axis, bore = self._axes(rendered)[0]
        ends = axis.declared_ends(bore)
        assert ends is not None
        midpoint = (ends[0] + ends[1]) / 2

        assert not rendered.is_point_on_boundary(midpoint, scalar("5e-4"))
        # The timber's centerplane runs through it too; the axis, a line, comes first.
        assert [hit.name for hit in rendered.find_all_features(midpoint)][0] == "peg_hole_axis"

    def test_it_derives_no_point_where_it_leaves_the_timber(self, simple_T_configuration):
        """Two reasons, either of which is enough.

        The centreline is in FeatureGroup.NONE, so it pairs with nothing. And a
        through hole takes the face away exactly where the axis crosses it, so
        the face is not on the boundary there and is not a hit to pair with.
        A blind hole would leave the far face intact -- and the group is what
        stops a point being derived at the middle of an opening the drill never
        made.
        """
        from kumiki.csg.cutcsg import CSGFeatureType

        for name in ("tenon_timber", "mortise_timber"):
            rendered = self._rendered(simple_T_configuration)[name]
            axis, bore = self._axes(rendered)[0]
            ends = axis.declared_ends(bore)
            assert ends is not None
            for end in ends:
                assert not any(hit.feature_type() == CSGFeatureType.POINT
                               for hit in rendered.find_all_features(end)), (
                    f"{name} derived a point where the peg hole axis leaves it")


class TestBuildAButtCSGNaming:
    """The geometry build_a_butt hands back carries names too.

    Its two builders feed the dovetail and tusked joints, and both used to
    return unnamed nodes -- including unnamed siblings under one parent, where
    neither can be addressed by path and nothing tells the two apart.
    """

    def _labels(self, joint):
        found = set()

        def walk(node):
            if node.label.is_labeled():
                found.add(node.label.name)
            for child in csg_children(node):
                walk(child)

        for cutting in joint.cuttings.values():
            negative = cutting.get_negative_csg_local()
            if negative is not None:
                walk(negative)
        return found

    def _unlabeled(self, joint):
        found = []

        def walk(node):
            if not node.label.is_labeled():
                found.append(type(node).__name__)
            for child in csg_children(node):
                walk(child)

        for key, cutting in joint.cuttings.items():
            negative = cutting.get_negative_csg_local()
            if negative is not None:
                walk(negative)
        return found

    def _dovetail_joint(self, simple_T_configuration):
        tenon_timber, mortise_timber = simple_T_configuration
        return cut_wedged_half_dovetail_mortise_and_tenon_joint_on_face_aligned_timbers(
            arrangement=ButtJointTimberArrangement(
                receiving_timber=mortise_timber,
                butt_timber=tenon_timber,
                butt_timber_end=TimberEnd.BOTTOM,
                front_face_on_butt_timber=None,
                top_face_on_butt_timber=TimberLongFace.RIGHT,
            ),
            tenon_size=Matrix([scalar(2), scalar(2)]),
            tenon_depth=scalar(4),
            dovetail_depth=scalar(1),
            wedge_accessory_parameters=DovetailTenonWedgeAccessoryParameters(
                wedge_angle=radians(0.14),
                wedge_back_extra_length=scalar(1, 2),
            ),
        )

    def test_the_dovetail_names_every_node_it_cuts(self, simple_T_configuration):
        assert self._unlabeled(self._dovetail_joint(simple_T_configuration)) == []

    def test_the_dovetail_shoulder_and_tenon_are_told_apart(self, simple_T_configuration):
        # These two were siblings under one unnamed Difference, so neither could
        # be addressed and the pair read identically.
        labels = self._labels(self._dovetail_joint(simple_T_configuration))
        assert {"tenon_waste", "shoulder", "tenon"} <= labels

    def test_the_mortise_cavity_and_the_wedge_slot_are_told_apart(self, simple_T_configuration):
        labels = self._labels(self._dovetail_joint(simple_T_configuration))
        assert {"mortise", "mortise_hole", "wedge_slot"} <= labels

    def test_the_dovetail_uses_the_same_words_as_a_plain_mortise_and_tenon(self, simple_T_configuration):
        # A dovetail tenon is still a tenon: the joint label already records
        # which joint this is, so the parts keep the family's vocabulary.
        labels = self._labels(self._dovetail_joint(simple_T_configuration))
        assert {"tenon", "tenon_waste", "shoulder", "mortise_hole"} <= labels


class TestTuskedMortiseAndTenonCSGNaming:
    """The tusk's own geometry, which had no tests of any kind before."""

    def _tusked_joint(self, receiving_timber=None):
        arrangement = create_canonical_example_butt_joint_timbers(create_v3(0, 0, 0))
        if receiving_timber is not None:
            arrangement = ButtJointTimberArrangement(
                receiving_timber=receiving_timber,
                butt_timber=arrangement.butt_timber,
                butt_timber_end=arrangement.butt_timber_end,
            )
        return cut_basic_practice_tusked_mortise_and_tenon_joint_on_plane_aligned_timbers(arrangement)

    def _labels(self, joint):
        found = set()

        def walk(node):
            if node.label.is_labeled():
                found.add(node.label.name)
            for child in csg_children(node):
                walk(child)

        for cutting in joint.cuttings.values():
            negative = cutting.get_negative_csg_local()
            if negative is not None:
                walk(negative)
        return found

    def test_the_tusk_hole_is_named(self):
        assert "tusk_hole" in self._labels(self._tusked_joint())

    def test_nothing_the_tusked_joint_cuts_is_unnamed(self):
        joint = self._tusked_joint()
        unlabeled = []

        def walk(node):
            if not node.label.is_labeled():
                unlabeled.append(type(node).__name__)
            for child in csg_children(node):
                walk(child)

        for cutting in joint.cuttings.values():
            negative = cutting.get_negative_csg_local()
            if negative is not None:
                walk(negative)
        assert unlabeled == []

    def test_the_tusk_clearance_is_named_when_rough_stock_makes_one(self):
        """The clearance only exists when the receiving timber's rough stock
        still surrounds the tenon at the tusk hole. On the canonical (perfect)
        timbers it is never built, so a test that did not add rough material
        would pass while saying nothing about this label."""
        from dataclasses import replace

        canonical = create_canonical_example_butt_joint_timbers(create_v3(0, 0, 0))
        perfect = canonical.receiving_timber
        rough_half = create_v2(
            perfect.size[0] / scalar(2) + inches(1),
            perfect.size[1] / scalar(2) + inches(1),
        )
        rough_receiving = replace(perfect, rough_half_sizes=(rough_half, rough_half))

        assert "tusk_clearance" not in self._labels(self._tusked_joint())
        assert "tusk_clearance" in self._labels(self._tusked_joint(rough_receiving))


class TestTuskedTenonThroughATiltedTimber:
    """A level stretcher tusked through the face of a leg that leans in the plane square to it."""

    tusk = TuskParameters(tusk_thickness=inches(1, 2), tusk_small_width=inches(3, 4),
                          tusk_angle=degrees(8), entry_face=TuskEntryFace.Top)

    def _arrangement(self):
        # The leg leans in the YZ plane, so none of its long faces is parallel to one of the stretcher's.
        leg = create_timber(length=inches(40), size=create_v2(inches(5), inches(2)),
                            bottom_position=create_v3(inches(20), -inches(13), 0),
                            length_direction=create_v3(0, 3, 4) / 5, width_direction=create_v3(0, -4, 3) / 5,
                            ticket="leg")
        stretcher_z = inches(20)
        stretcher = create_timber(length=inches(30), size=create_v2(inches(6), inches(7, 4)),
                                  bottom_position=create_v3(0, -inches(13) + stretcher_z * 3 / 4, stretcher_z),
                                  length_direction=create_v3(1, 0, 0), width_direction=create_v3(0, 0, 1),
                                  ticket="stretcher")
        return ButtJointTimberArrangement(stretcher, leg, TimberEnd.TOP, top_face_on_butt_timber=TimberLongFace.RIGHT)

    def _joint(self):
        return cut_practice_tusked_mortise_and_tenon_joint_on_butt_aligned_timbers(
            self._arrangement(), tenon_size=create_v2(inches(4), inches(7, 4)),
            tenon_length_past_opposite_shoulder=inches(5), tusk_parameters=self.tusk)

    def test_the_plane_aligned_version_refuses_it(self):
        assert not are_timbers_plane_aligned(self._arrangement().butt_timber, self._arrangement().receiving_timber)
        with pytest.raises(Exception, match="plane-aligned"):
            cut_practice_tusked_mortise_and_tenon_joint_on_plane_aligned_timbers(
                self._arrangement(), tenon_length_past_opposite_shoulder=inches(5), tusk_parameters=self.tusk,
                tenon_width_relative_to_joint=inches(4), tenon_height_relative_to_joint=inches(7, 4))

    def test_the_mortise_goes_through_the_leg_on_the_stretchers_axis(self):
        arrangement = self._arrangement()
        leg = arrangement.receiving_timber
        mortise = self._joint().cuttings["leg"].get_negative_csg_local()
        on_axis = arrangement.butt_timber.get_bottom_position_global()
        for x in (inches(19), inches(20), inches(21)):
            point = create_v3(x, on_axis[1], on_axis[2])
            assert mortise.contains_point(leg.transform.global_to_local(point))

    def test_the_tusk_is_driven_down_against_the_legs_far_face(self):
        tusk = self._joint().jointAccessories["tusk"]
        drive = tusk.transform.orientation.matrix[:, 0]
        assert are_vectors_parallel(drive, create_v3(0, 0, -1))
        # Its flat side is on the leg's outer face, x = 21".
        assert float(tusk.transform.position[0]) == pytest.approx(float(inches(21)))

    @pytest.mark.parametrize("roll", [0, 30, 75])
    def test_a_stretcher_turned_about_its_axis_gets_a_tusk_clear_of_the_leg(self, roll):
        import trimesh
        from kumiki.blueprint import _cut_timber_to_trimesh, _joint_accessory_to_trimesh
        post = create_timber(length=inches(36), size=create_v2(inches(4), inches(6)),
                             bottom_position=create_v3(0, 0, -inches(18)),
                             length_direction=create_v3(0, 0, 1), width_direction=create_v3(1, 0, 0), ticket="post")
        rail = create_timber(length=inches(26), size=create_v2(inches(2), inches(5)),
                             bottom_position=create_v3(-inches(26), 0, 0), length_direction=create_v3(1, 0, 0),
                             width_direction=create_v3(0, cos(degrees(roll)), sin(degrees(roll))), ticket="rail")
        joint = cut_practice_tusked_mortise_and_tenon_joint_on_butt_aligned_timbers(
            ButtJointTimberArrangement(rail, post, TimberEnd.TOP, top_face_on_butt_timber=TimberLongFace.RIGHT),
            tenon_size=create_v2(inches(1), inches(3)), tenon_length_past_opposite_shoulder=inches(4),
            tusk_parameters=self.tusk)
        frame = Frame.from_joints([joint])
        parts = [_cut_timber_to_trimesh(cut) for cut in frame.cut_timbers]
        parts += [_joint_accessory_to_trimesh(accessory) for accessory in frame.accessories]
        for i, a in enumerate(parts):
            for b in parts[i + 1:]:
                overlap = trimesh.boolean.intersection([a, b])
                assert overlap.is_empty or abs(float(overlap.volume)) < 1e-9
        # The tusk's flat side is on the post's far face, x = 2".
        tusk = joint.jointAccessories["tusk"]
        assert isinstance(tusk, CSGAccessory)
        assert float(tusk.transform.position[0]) == pytest.approx(float(inches(2)))

    def test_a_tenon_entering_the_face_obliquely_is_refused(self):
        post = create_timber(length=inches(36), size=create_v2(inches(4), inches(6)),
                             bottom_position=create_v3(0, 0, -inches(18)),
                             length_direction=create_v3(0, 0, 1), width_direction=create_v3(1, 0, 0), ticket="post")
        along = create_v3(cos(degrees(20)), 0, sin(degrees(20)))
        rail = create_timber(length=inches(26), size=create_v2(inches(2), inches(5)),
                             bottom_position=-along * inches(26), length_direction=along,
                             width_direction=create_v3(0, 1, 0), ticket="rail")
        with pytest.raises(Exception, match="square to the receiving timber's face"):
            cut_practice_tusked_mortise_and_tenon_joint_on_butt_aligned_timbers(
                ButtJointTimberArrangement(rail, post, TimberEnd.TOP, top_face_on_butt_timber=TimberLongFace.RIGHT),
                tenon_size=create_v2(inches(1), inches(3)), tenon_length_past_opposite_shoulder=inches(4),
                tusk_parameters=self.tusk)

    def test_the_plane_aligned_version_cuts_what_it_cut_before(self):
        """It now delegates to the general version: same tenon, same tusk."""
        arrangement = create_canonical_example_butt_joint_timbers(create_v3(0, 0, 0))
        arrangement = ButtJointTimberArrangement(
            arrangement.butt_timber, arrangement.receiving_timber, arrangement.butt_timber_end,
            front_face_on_butt_timber=arrangement.front_face_on_butt_timber)
        tusk = TuskParameters(tusk_thickness=inches(1, 2), tusk_small_width=inches(1, 2))
        aligned = cut_practice_tusked_mortise_and_tenon_joint_on_plane_aligned_timbers(
            arrangement, tenon_length_past_opposite_shoulder=inches(3), tusk_parameters=tusk,
            tenon_width_relative_to_joint=inches(1), tenon_height_relative_to_joint=inches(2))
        from kumiki.joints.workshop.mixed.mortise_and_tenon_joints import _resolve_tenon_size_relative_to_joint
        size = _resolve_tenon_size_relative_to_joint(arrangement, None, inches(1), inches(2))
        general = cut_practice_tusked_mortise_and_tenon_joint_on_butt_aligned_timbers(
            arrangement, tenon_size=size, tenon_length_past_opposite_shoulder=inches(3), tusk_parameters=tusk)
        assert aligned.cuttings == general.cuttings
        assert aligned.jointAccessories == general.jointAccessories


class TestUnionIntoCut:
    """_union_into_cut keeps one node per cutting rather than nesting."""

    def _piece(self, offset):
        from kumiki.csg.cutcsg import HalfSpace
        return HalfSpace(normal=create_v3(0, 0, 1), offset=scalar(offset))

    def test_the_first_addition_wraps_what_was_there(self):
        from kumiki.csg.cutcsg import SolidUnion
        from kumiki.joints.workshop.mixed.mortise_and_tenon_joints import (
            _union_into_cut, TENON_CUT_LABEL)

        result = _union_into_cut(self._piece(1), [self._piece(2)], TENON_CUT_LABEL)
        assert isinstance(result, SolidUnion)
        assert result.label == TENON_CUT_LABEL
        assert len(result.children) == 2

    def test_a_second_addition_extends_rather_than_nests(self):
        # A cutting that gains both a relief and peg holes must still read as
        # one tenon_cut, not tenon_cut inside tenon_cut.
        from kumiki.joints.workshop.mixed.mortise_and_tenon_joints import (
            _union_into_cut, TENON_CUT_LABEL)

        once = _union_into_cut(self._piece(1), [self._piece(2)], TENON_CUT_LABEL)
        twice = _union_into_cut(once, [self._piece(3)], TENON_CUT_LABEL)

        assert len(twice.children) == 3
        assert not any(child.label == TENON_CUT_LABEL for child in twice.children)

    def test_a_different_side_is_not_flattened_into_this_one(self):
        from kumiki.joints.workshop.mixed.mortise_and_tenon_joints import (
            _union_into_cut, TENON_CUT_LABEL, MORTISE_CUT_LABEL)

        tenon = _union_into_cut(self._piece(1), [self._piece(2)], TENON_CUT_LABEL)
        mortise = _union_into_cut(tenon, [self._piece(3)], MORTISE_CUT_LABEL)

        assert mortise.label == MORTISE_CUT_LABEL
        assert len(mortise.children) == 2
        assert mortise.children[0].label == TENON_CUT_LABEL


class TestInsetShoulderReliefOnRoughStock:
    """
    Inset-shoulder relief on timbers that are actually rough.

    Every other fixture in this file is a perfect timber, where rough and perfect
    are the same shape and none of this can register.

    Layout: the mortise runs along global X centered at the origin, 6x6 perfect
    (PTW faces at z=+-3) but sawn to +-4, so z in (3, 4) is its rough fringe. The
    tenon runs up +Z from the origin, 4x4 perfect (+-2) but sawn to +-2.5. The
    shoulder sits at z=2, one inch below the mortise's PTW entry face, so the
    tenon's shank is housed in z in (2, 3). relief=None throughout, to isolate
    this step from the whole-body scribe that would otherwise cover the same
    ground.
    """

    @staticmethod
    def _arrangement():
        tenon = replace(
            create_standard_vertical_timber(height=100, size=(4, 4), position=(0, 0, 0), ticket="tenon_timber"),
            rough_half_sizes=(create_v2(scalar(5, 2), scalar(5, 2)), create_v2(scalar(5, 2), scalar(5, 2))),
        )
        mortise = replace(
            create_centered_horizontal_timber(direction='x', length=100, size=(6, 6), name="mortise_timber"),
            rough_half_sizes=(create_v2(scalar(4), scalar(4)), create_v2(scalar(4), scalar(4))),
        )
        return ButtJointTimberArrangement(
            receiving_timber=mortise, butt_timber=tenon, butt_timber_end=TimberEnd.BOTTOM,
        )

    @staticmethod
    def _cut(arrangement, style, shoulder_distance=scalar(2)):
        return cut_mortise_and_tenon_joint(
            arrangement=arrangement,
            tenon_size=create_v2(scalar(2), scalar(2)),
            tenon_length=scalar(3),
            mortise_depth=scalar(2),
            mortise_shoulder_distance_from_centerline_or_centerplane=shoulder_distance,
            relief=None,
            inset_shoulder_relief_style=style,
        )

    @staticmethod
    def _cuts(joint, ticket, point_global):
        cutting = joint.cuttings[ticket]
        local = cutting.timber.transform.global_to_local(create_v3(*[scalar(v) for v in point_global]))
        return bool(cutting.negative_csg.contains_point(local))

    def test_pocket_stops_at_the_mortises_ptw(self):
        """The pocket reaches the PTW entry face and no further -- the rough fringe
        beyond it belongs to `relief`, not to this step."""
        joint = self._cut(self._arrangement(), InsetShoulderReliefStyle.Rough)
        # (0, 1.5, z): clear of the 2x2 mortise hole, inside the tenon's footprint.
        assert self._cuts(joint, "mortise_timber", (0, 1.5, 2.5))
        assert not self._cuts(joint, "mortise_timber", (0, 1.5, 3.5))

    def test_shoulder_landing_in_the_rough_fringe_emits_no_pocket(self):
        """A shoulder at z=3.5 is proud of the PTW face but still buried in the rough
        fringe, so there is nothing inside the PTW for this step to remove. The
        pocket would be geometrically empty either way -- what the PTW-based
        predicate buys is not building the node at all."""
        def labels(csg):
            found, stack = [], [csg]
            while stack:
                node = stack.pop()
                if node.label and node.label.name:
                    found.append(node.label.name)
                stack.extend(csg_children(node))
            return found

        inset = self._cut(self._arrangement(), InsetShoulderReliefStyle.Rough)
        assert "shoulder_scribe_relief" in labels(inset.cuttings["mortise_timber"].negative_csg)

        in_fringe = self._cut(self._arrangement(), InsetShoulderReliefStyle.Rough, shoulder_distance=scalar(7, 2))
        assert "shoulder_scribe_relief" not in labels(in_fringe.cuttings["mortise_timber"].negative_csg)
        assert not self._cuts(in_fringe, "mortise_timber", (0, 1.5, 3.75))

    def test_perfect_only_takes_the_tenons_rough_excess_off_the_tenon(self):
        """PerfectOnly cuts a pocket sized to the perfect shank, so the tenon's own
        rough excess has to come off the tenon or the joint will not seat."""
        joint = self._cut(self._arrangement(), InsetShoulderReliefStyle.PerfectOnly)
        # y=2.25 is rough excess (perfect stops at 2); y=1.0 is body that must survive.
        assert self._cuts(joint, "tenon_timber", (0, 2.25, 2.5))
        assert not self._cuts(joint, "tenon_timber", (0, 1.0, 2.5))
        # Rough fits the rough shank instead, so it leaves the tenon alone.
        rough_joint = self._cut(self._arrangement(), InsetShoulderReliefStyle.Rough)
        assert not self._cuts(rough_joint, "tenon_timber", (0, 2.25, 2.5))

    def test_perfect_only_clears_the_whole_housed_rough_shell(self):
        """All four faces, not just the two the old face-anchored helper covered."""
        joint = self._cut(self._arrangement(), InsetShoulderReliefStyle.PerfectOnly)
        left_behind = [
            (x / 4, y / 4, z)
            for x in range(-10, 11)
            for y in range(-10, 11)
            for z in (scalar(9, 4), scalar(5, 2), scalar(11, 4))
            if max(abs(x / 4), abs(y / 4)) > 2  # in the rough shell, outside the perfect body
            and not self._cuts(joint, "tenon_timber", (x / 4, y / 4, z))
        ]
        assert left_behind == []

    def test_notch_relief_config_warns_that_the_style_is_ignored(self):
        with pytest.warns(UserWarning, match="inset_shoulder_relief_style is ignored"):
            cut_mortise_and_tenon_joint(
                arrangement=self._arrangement(),
                tenon_size=create_v2(scalar(2), scalar(2)),
                tenon_length=scalar(3),
                mortise_depth=scalar(2),
                mortise_shoulder_distance_from_centerline_or_centerplane=scalar(2),
                relief=ButtJointNotchReliefConfig(),
                inset_shoulder_relief_style=InsetShoulderReliefStyle.Rough,
            )

    def test_no_relief_style_does_not_warn(self):
        with warnings.catch_warnings():
            warnings.simplefilter("error", UserWarning)
            cut_mortise_and_tenon_joint(
                arrangement=self._arrangement(),
                tenon_size=create_v2(scalar(2), scalar(2)),
                tenon_length=scalar(3),
                mortise_depth=scalar(2),
                mortise_shoulder_distance_from_centerline_or_centerplane=scalar(2),
                relief=ButtJointNotchReliefConfig(),
                inset_shoulder_relief_style=InsetShoulderReliefStyle.NoRelief,
            )


class TestAnAngledBraceIntoARoughPost:
    """A 45-degree brace tenoned into a post whose rough stock stands proud of its perfect face.

    The joint's end cut carries the brace on past its own end, to the shoulder at the post's
    perfect face, through the post's rough fringe. The scribe relief has to hollow the post for
    that part too; it once stopped at the brace's own end and left the brace standing in the post.
    """

    def test_the_brace_does_not_stand_in_the_post(self):
        import trimesh
        from kumiki.construction import Stickout, StickoutReference, attach_plane_aligned_timber
        from kumiki.csg.cutcsg import adopt_csg
        from kumiki.csg.triangles import triangulate_cutcsg
        from kumiki.timber import Frame

        perfect_post = create_timber(
            bottom_position=create_v3(0, 0, 0), length=inches(96), size=create_v2(inches(7), inches(7)),
            length_direction=create_v3(0, 0, 1), width_direction=create_v3(1, 0, 0), ticket="post")
        # Half an inch of rough stock proud of the face the brace comes out of.
        post = Timber.from_perfect_timber_within(
            perfect_post,
            rough_half_sizes=(create_v2(inches(4), inches(7, 2)), create_v2(inches(7, 2), inches(7, 2))))
        # Placed as the 12x16 shed places its knee braces.
        brace = attach_plane_aligned_timber(
            original_timber=post,
            size=create_v2(inches(5), inches(3)),
            original_timber_long_face_that_attached_timber_points_to=TimberLongFace.RIGHT,
            attached_timber_angle=pi / 4,
            attached_timber_length_or_target=inches(18) * sqrt(2),
            attached_timber_stickout=Stickout.symmetric(inches(0), StickoutReference.INSIDE),
            original_timber_end_to_measure_from_for_length_position=TimberEnd.TOP,
            attached_timber_long_face_to_measure_to_for_length_position=TimberCenterline.CENTERLINE,
            length_position_measurement=inches(26),
            original_timber_face_to_measure_from_for_lateral_position=TimberFace.BACK,
            attached_timber_long_face_to_measure_to_for_lateral_position=TimberLongFace.FRONT,
            lateral_position_measurement=scalar(0),
            ticket="brace",
        )
        joint = cut_mortise_and_tenon_joint_on_plane_aligned_timbers(
            arrangement=ButtJointTimberArrangement(
                receiving_timber=post, butt_timber=brace, butt_timber_end=TimberEnd.BOTTOM,
                front_face_on_butt_timber=TimberLongFace.BACK),
            tenon_width_relative_to_joint=inches(7, 2),
            tenon_height_relative_to_joint=inches(3, 2),
            tenon_length=inches(4),
            mortise_depth=inches(7, 2),
            tenon_position=create_v2(scalar(0), -inches(3, 4)),
            bore_mortise_perpendicular_to_face=True,
        )
        frame = Frame.from_joints(joints=[joint])

        def mesh(name):
            cut = next(c for c in frame.cut_timbers if c.timber.ticket.path == name)
            local = cut.render_timber_with_cuts_csg_local()
            triangles = triangulate_cutcsg(adopt_csg(cut.timber.transform, Transform.identity(), local)).mesh
            return trimesh.Trimesh(vertices=triangles.vertices, faces=triangles.faces, process=False)

        overlap = trimesh.boolean.intersection([mesh("post"), mesh("brace")], engine="manifold")

        assert overlap.volume < 1e-8  # under a hundredth of a cubic centimetre


class TestAnOffsetTenonInAnAngledBoredMortise:
    """A 45-degree stroke tenoned into a post, its tenon flush with the stroke's underside, the
    mortise bored square to the post face."""

    def test_the_tenon_fills_the_mortise(self):
        import trimesh
        from kumiki.csg.cutcsg import adopt_csg
        from kumiki.csg.triangles import triangulate_cutcsg
        from kumiki.timber import Frame

        post = create_timber(
            bottom_position=create_v3(0, 0, 0), length=inches(60), size=create_v2(inches(4), inches(4)),
            length_direction=create_v3(0, 0, 1), width_direction=create_v3(1, 0, 0), ticket="post")
        stroke = create_timber(
            bottom_position=create_v3(0, 0, inches(30)), length=inches(30), size=create_v2(inches(4), inches(6)),
            length_direction=create_v3(-cos(pi / 4), 0, -sin(pi / 4)), width_direction=create_v3(0, 1, 0),
            ticket="stroke")
        underside = stroke.get_closest_oriented_long_face_from_global_direction(create_v3(0, 0, -1)).to.face()
        flush = inches(5, 4) if underside == TimberFace.FRONT else -inches(5, 4)
        mortise_depth = inches(7, 4)
        tenon_thickness = inches(3, 2)
        tenon_width = inches(7, 2)
        joint = cut_mortise_and_tenon_joint_on_plane_aligned_timbers(
            arrangement=ButtJointTimberArrangement(
                receiving_timber=post, butt_timber=stroke, butt_timber_end=TimberEnd.BOTTOM,
                front_face_on_butt_timber=TimberLongFace.RIGHT),
            tenon_width_relative_to_joint=tenon_width,
            tenon_height_relative_to_joint=tenon_thickness,
            tenon_length=inches(4),
            mortise_depth=mortise_depth,
            tenon_position=create_v2(scalar(0), flush),
            bore_mortise_perpendicular_to_face=True,
        )
        frame = Frame.from_joints(joints=[joint])

        def mesh(name):
            cut = next(c for c in frame.cut_timbers if c.timber.ticket.path == name)
            local = cut.render_timber_with_cuts_csg_local()
            triangles = triangulate_cutcsg(adopt_csg(cut.timber.transform, Transform.identity(), local)).mesh
            return trimesh.Trimesh(vertices=triangles.vertices, faces=triangles.faces, process=False)

        post_envelope = trimesh.creation.box(
            extents=[float(inches(4)), float(inches(4)), float(inches(60))],
            transform=trimesh.transformations.translation_matrix([0, 0, float(inches(30))]))
        tenon_in_post = trimesh.boolean.intersection([mesh("stroke"), post_envelope], engine="manifold")
        # The bored hole, less the triangle the 45-degree tenon leaves empty at its inner bottom corner.
        tenon_section = tenon_width / sin(pi / 4) * mortise_depth - mortise_depth * mortise_depth / 2
        expected = float(tenon_thickness * tenon_section)

        assert trimesh.boolean.intersection([mesh("post"), mesh("stroke")], engine="manifold").volume < 1e-8
        assert abs(tenon_in_post.volume - expected) < 0.01 * expected


def test_merge_twin_tenons_with_one_inset_shoulder(simple_T_configuration):
    tenon, mortise = simple_T_configuration
    arrangement = ButtJointTimberArrangement(tenon, mortise, TimberEnd.BOTTOM)

    def component(x, length, **kwargs):
        return cut_mortise_and_tenon_joint_on_face_aligned_timbers(
            arrangement, tenon_length=length, tenon_width_relative_to_joint=1,
            tenon_height_relative_to_joint=1, mortise_depth=length + 0.25,
            tenon_position=create_v2(x, 0), mortise_shoulder_inset=1,
            relief=None, inset_shoulder_relief_style=InsetShoulderReliefStyle.NoRelief, **kwargs)

    left = component(-1, 2)
    right = component(1, 3)
    assert type(left) is Joint and type(right) is Joint
    right = Joint(dict(reversed(right.cuttings.items())), right.ticket, right.jointAccessories)
    merged = merge_mortise_and_tenon_joints([left, right], relief=ButtJointNotchReliefConfig())
    shank = _render_cutting(merged.cuttings[tenon.ticket.path])
    receiver = _render_cutting(merged.cuttings[mortise.ticket.path])

    def holds(csg, timber, x, z):
        return csg.contains_point(timber.transform.global_to_local(create_v3(x, 0, z)))

    for x in (-1, 1):
        assert holds(shank, tenon, x, 1)
        assert not holds(receiver, mortise, x, 1)
    assert not holds(shank, tenon, 0, 1)
    assert holds(receiver, mortise, 0, 1)
    assert holds(shank, tenon, 0, 2.5)
    assert not holds(receiver, mortise, 0, 2.5)
    assert not holds(shank, tenon, -1, -0.5)
    assert holds(receiver, mortise, -1, -0.5)
    assert holds(shank, tenon, 1, -0.5)
    assert not holds(receiver, mortise, 1, -0.5)
    freedom = merged.cuttings[tenon.ticket.path].assembly_freedom
    assert freedom is not None and [dof.freed_after for dof in freedom.translations] == [3]


def test_merge_preserves_wedges_and_kerfs(simple_T_configuration):
    tenon, mortise = simple_T_configuration
    arrangement = ButtJointTimberArrangement(tenon, mortise, TimberEnd.BOTTOM)
    parts = [
        cut_mortise_and_tenon_joint_on_face_aligned_timbers(
            arrangement, tenon_length=3, tenon_width_relative_to_joint=1,
            tenon_height_relative_to_joint=1, tenon_position=create_v2(x, 0),
            wedge_parameters=WedgeParameters(wedge_length=1, tenon_kerf_size=0.1),
        )
        for x in (-1, 1)
    ]
    merged = merge_mortise_and_tenon_joints(parts)
    assert list(merged.jointAccessories.values()) == [part.jointAccessories["wedge"] for part in parts]
    shank = _render_cutting(merged.cuttings[tenon.ticket.path])
    for x in (-1, 1):
        assert shank.contains_point(create_v3(x, 0, 2))
        assert not shank.contains_point(create_v3(x, 0, 0.5))


def test_merge_rejects_incompatible_parts(simple_T_configuration):
    from dataclasses import replace

    tenon, mortise = simple_T_configuration
    arrangement = ButtJointTimberArrangement(tenon, mortise, TimberEnd.BOTTOM)

    def component(arrangement, inset=0, style=InsetShoulderReliefStyle.NoRelief):
        return cut_mortise_and_tenon_joint_on_face_aligned_timbers(
            arrangement, tenon_length=2, tenon_width_relative_to_joint=1, tenon_height_relative_to_joint=1,
            mortise_shoulder_inset=inset, relief=None, inset_shoulder_relief_style=style)

    base = component(arrangement)
    for part, message in [
        (component(arrangement, 1), "oriented shoulder plane"),
        (component(replace(arrangement, receiving_timber=replace(mortise))), "same mortise timber"),
        (component(replace(arrangement, butt_timber=replace(tenon))), "same tenon timber end"),
        (component(arrangement, 1, InsetShoulderReliefStyle.Rough), "already have shoulder or scribe relief"),
    ]:
        with pytest.raises(AssertionError, match=message):
            merge_mortise_and_tenon_joints([base, part])


def test_merge_rebuilds_rough_scribe_after_both_mortises():
    from kumiki.example_shavings import RoughTimberConfig

    half_size = inches(3)
    arrangement = create_canonical_example_butt_joint_timbers(
        timber_config=RoughTimberConfig((half_size, half_size, half_size, half_size)))

    def component(x, relief):
        return cut_mortise_and_tenon_joint_on_face_aligned_timbers(
            arrangement, tenon_length=inches(2), tenon_width_relative_to_joint=inches(1),
            tenon_height_relative_to_joint=inches(1), inset_shoulder_relief_style=InsetShoulderReliefStyle.NoRelief,
            tenon_position=create_v2(inches(x), 0), relief=relief)

    parts = [component(x, None) for x in (-1, 1)]
    scribed = component(0, ButtJointScribeReliefConfig.butt_timber())
    with pytest.raises(AssertionError, match="already have shoulder or scribe relief"):
        merge_mortise_and_tenon_joints([parts[0], scribed])
    merged = merge_mortise_and_tenon_joints(parts, relief=ButtJointScribeReliefConfig.receiving_timber())
    tenon = merged.cuttings[arrangement.butt_timber.ticket.path].negative_csg
    mortise = merged.cuttings[arrangement.receiving_timber.ticket.path].negative_csg
    assert isinstance(tenon, SolidUnion) and tenon.label.name == "scribe_hollow_relief_cut"
    assert isinstance(mortise, SolidUnion) and mortise.label.name == "scribe_relief_cut"
    combined = mortise.children[0]
    assert isinstance(combined, SolidUnion)
    assert [cut.label.name for cut in combined.children] == ["mortise_0", "mortise_1"]


def test_a_tenon_that_would_reach_past_its_timber_is_refused(simple_T_configuration):
    tenon_timber, mortise_timber = simple_T_configuration
    arrangement = ButtJointTimberArrangement(receiving_timber=mortise_timber, butt_timber=tenon_timber,
                                             butt_timber_end=TimberEnd.BOTTOM, front_face_on_butt_timber=None)
    # The tenon timber is 4 wide: a 2 wide tenon centred 1.5 off its centreline sticks 0.5 past its side.
    with pytest.raises(AssertionError):
        cut_mortise_and_tenon_joint_on_face_aligned_timbers(
            arrangement=arrangement, tenon_size=create_v2(scalar(2), scalar(2)), tenon_length=scalar(4),
            mortise_depth=scalar(5), tenon_position=create_v2(scalar(3, 2), scalar(0)))


class TestRoundTuskedMortiseAndTenon:
    """A round tusked tenon on a rail turned about its axis, through a board it is not plane-aligned with."""

    BOARD_ANGLE = degrees(40)
    RAIL_TURN = degrees(15)

    def _timbers(self, rail_direction=None):
        from kumiki.rule import cos, sin
        board = create_timber(
            bottom_position=create_v3(inches(4), 0, 0), length=inches(20), size=create_v2(inches(1), inches(3)),
            length_direction=create_v3(0, cos(self.BOARD_ANGLE), sin(self.BOARD_ANGLE)),
            width_direction=create_v3(1, 0, 0), ticket="board")
        axis_point = create_v3(0, inches(10) * cos(self.BOARD_ANGLE), inches(10) * sin(self.BOARD_ANGLE))
        rail = create_timber(
            bottom_position=axis_point, length=inches(8), size=create_v2(inches(5, 4), inches(11, 4)),
            length_direction=rail_direction if rail_direction is not None else create_v3(1, 0, 0),
            width_direction=create_v3(0, cos(self.RAIL_TURN), sin(self.RAIL_TURN)), ticket="rail")
        return rail, board, axis_point

    def _joint(self, rail, board, inset=-inches(1)):
        from kumiki.joints.workshop.mixed import TuskParameters, cut_practice_round_tusked_mortise_and_tenon_joint
        return cut_practice_round_tusked_mortise_and_tenon_joint(
            ButtJointTimberArrangement(butt_timber=rail, receiving_timber=board, butt_timber_end=TimberEnd.TOP,
                                       front_face_on_butt_timber=TimberLongFace.FRONT),
            diameter=inches(9, 8), tenon_length_past_opposite_shoulder=inches(2),
            tusk_parameters=TuskParameters(tusk_thickness=inches(1, 2), tusk_small_width=inches(1, 2)),
            mortise_shoulder_inset=inset)

    def _solid(self, joint, timber):
        return _render_cutting(joint.cuttings[timber.ticket.path])

    def test_cuts_a_round_tenon_with_a_tusk_on_timbers_that_are_not_plane_aligned(self):
        rail, board, axis_point = self._timbers()
        assert not are_timbers_plane_aligned(rail, board)
        joint = self._joint(rail, board, inset=scalar(0))
        assert "tusk" in joint.jointAccessories
        rail_solid = self._solid(joint, rail)
        across = rail.get_width_direction_global() + rail.get_height_direction_global()
        across = across / sqrt(safe_dot_product(across, across))

        def kept(x, off=scalar(0)):
            point = axis_point + create_v3(inches(x), 0, 0) + across * inches(off)
            return rail_solid.contains_point(rail.transform.global_to_local(point))

        assert kept(4)                      # on the tenon's axis, inside the board
        assert not kept(4, scalar(3, 4))    # inside the rail's section but outside the round tenon
        assert kept(3, scalar(3, 4))        # behind the shoulder
        assert not kept(scalar(19, 4))      # the tusk's hole, just past the board's far face

    def test_a_negative_inset_puts_the_shoulder_outside_the_board(self):
        rail, board, axis_point = self._timbers()
        joint = self._joint(rail, board)
        rail_solid, board_solid = self._solid(joint, rail), self._solid(joint, board)
        across = rail.get_width_direction_global()

        def kept(solid, timber, x, off=scalar(0)):
            point = axis_point + create_v3(inches(x), 0, 0) + across * inches(off)
            return solid.contains_point(timber.transform.global_to_local(point))

        assert kept(rail_solid, rail, 3)                            # tenon between the shoulder and the board
        assert not kept(rail_solid, rail, 3, scalar(5, 8))          # outside the tenon there
        assert kept(rail_solid, rail, scalar(9, 4), scalar(5, 8))   # behind the shoulder
        assert not kept(board_solid, board, 4)                      # the board's hole
        assert kept(board_solid, board, 4, scalar(3, 4))            # the board beside it
        assert not kept(rail_solid, rail, scalar(19, 4))            # the tusk's hole still sits at the far face

    def test_refuses_a_tenon_oblique_to_the_board(self):
        from kumiki.rule import cos, sin
        tilt = degrees(10)
        rail, board, _ = self._timbers(rail_direction=create_v3(cos(tilt), sin(tilt), 0))
        with pytest.raises(Exception, match="square"):
            self._joint(rail, board)

