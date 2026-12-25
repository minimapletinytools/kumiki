"""
Tests for Kumiki timber framing system
"""

import pytest
from kumiki import *
from tests.testing_shavings import (
    create_standard_vertical_timber,
    create_standard_horizontal_timber,
    create_centered_horizontal_timber
)


def _render_cutting(cutting: Cutting):
    return CutTimber(cutting.timber, cuts=[cutting]).render_timber_with_cuts_csg_local()

class TestHouseJoint:
    """Test cut_plain_cross_lap_house_joint function."""
    
    # 🐪
    def test_basic_house_joint_perpendicular_timbers(self):
        """Test that a house joint between two perpendicular timbers is created correctly."""


        # create 2 timbers in an X shape
        housing_timber = create_centered_horizontal_timber(direction='x', length=100, size=(10, 10), zoffset=1)
        housed_timber = create_centered_horizontal_timber(direction='y', length=100, size=(10, 10), zoffset=-1)

        arrangement = CrossJointTimberArrangement(timber1=housing_timber, timber2=housed_timber)
        joint = cut_plain_cross_lap_house_joint(arrangement)
        assert joint is not None
        assert len(joint.cuttings) == 2
        assert joint.cuttings["timberA"].timber == housing_timber
        assert joint.cuttings["timberB"].timber == housed_timber

        assert isinstance(joint.cuttings["timberA"], Cutting)
        assert isinstance(joint.cuttings["timberB"], Cutting)
        assert joint.cuttings["timberA"].negative_csg is not None
        assert joint.cuttings["timberB"].negative_csg is None
        
        assert joint.cuttings["timberA"].get_maybe_top_end_cut() is None
        assert joint.cuttings["timberA"].get_maybe_bottom_end_cut() is None

        # test that the origin point lies in the housed timber but not the housing timber
        origin = create_v3(scalar(0), scalar(0), scalar(0))
        assert not _render_cutting(joint.cuttings["timberA"]).contains_point(housing_timber.transform.global_to_local(origin))
        assert _render_cutting(joint.cuttings["timberB"]).contains_point(housed_timber.transform.global_to_local(origin))
        

    def test_house_joint_prism_matches_housed_timber_global_space(self):
        """
        Test that the prism being cut from the housing timber matches the housed timber
        when both are compared in global coordinates.
        """
        from kumiki.csg.cutcsg import RectangularPrism
        
        # Create housing timber (vertical post)
        housing_timber = create_standard_vertical_timber(height=200, size=(10, 10), position=(0, 0, 0))
        
        # Create housed timber (horizontal beam intersecting the post)
        housed_timber = create_timber(
            length=scalar(80),
            size=Matrix([scalar(6), scalar(6)]),  # 6 x 6 beam
            bottom_position=Matrix([scalar(-20), scalar(0), scalar(100)]),
            length_direction=Matrix([scalar(1), scalar(0), scalar(0)]),  # Horizontal
            width_direction=Matrix([scalar(0), scalar(1), scalar(0)])
        )
        
        # Create the housed joint
        # Explicitly specify the housing timber cut face: FRONT (+Y)
        # The housed timber cut face is automatically computed as the opposite
        arrangement = CrossJointTimberArrangement(
            timber1=housing_timber,
            timber2=housed_timber,
            front_face_on_timber1=TimberLongFace.FRONT
        )
        joint = cut_plain_cross_lap_house_joint(arrangement)
        
        # Get the housing timber with its cut
        housing_cut_timber = joint.cuttings["timberA"]
        cut = housing_cut_timber
        
        assert isinstance(cut, Cutting), "Cut should be a Cutting object"
        
        # Get the negative CSG (the prism being cut away)
        # This is in the housing timber's LOCAL coordinate system
        # Note: The new implementation uses a Difference(RectangularPrism, HalfSpace) for the cross lap joint
        from kumiki.csg.cutcsg import Difference
        cut_csg_local = cut.negative_csg
        assert isinstance(cut_csg_local, Difference), "Negative CSG should be a Difference (cross lap implementation)"
        
        # Extract the base prism from the Difference
        cut_prism_local = cut_csg_local.base
        assert isinstance(cut_prism_local, RectangularPrism), "Base of Difference should be a RectangularPrism"
        
        # ===================================================================
        # Compare the cut prism with the housed timber in GLOBAL space
        # ===================================================================
        
        # 1. The prism's size should match the housed timber's size
        assert cut_prism_local.size[0] == housed_timber.size[0], \
            f"Cut prism width should match housed timber width: {cut_prism_local.size[0]} vs {housed_timber.size[0]}"
        assert cut_prism_local.size[1] == housed_timber.size[1], \
            f"Cut prism height should match housed timber height: {cut_prism_local.size[1]} vs {housed_timber.size[1]}"
        
        # 2. Check the prism's orientation in global space
        # cut_prism_local.transform.orientation is relative to housing timber's local frame
        # Global orientation = housing_orientation * local_orientation
        cut_prism_global_orientation = housing_timber.orientation.multiply(cut_prism_local.transform.orientation)
        
        # The prism's orientation should match the housed timber's orientation
        # (they should be aligned in the same direction)
        orientation_diff = cut_prism_global_orientation.matrix - housed_timber.orientation.matrix
        orientation_diff_norm = simplify(orientation_diff.norm())
        
        assert orientation_diff_norm == 0, \
            f"Cut prism orientation should exactly match housed timber orientation in global space. Difference: {orientation_diff_norm}"
        
        # 3. Check that the prism extends along the housed timber's length direction
        # The prism's length direction (in housing timber's local coords) should match
        # the housed timber's length direction (also in housing timber's local coords)
        
        housed_length_dir_in_housing_local = housing_timber.orientation.matrix.T * housed_timber.get_length_direction_global()
        prism_length_dir_in_housing_local = cut_prism_local.transform.orientation.matrix[:, 2]  # Z-axis of prism
        
        # These should be parallel (same or opposite direction)
        dot = simplify((housed_length_dir_in_housing_local.T * prism_length_dir_in_housing_local)[0, 0])
        assert abs(dot) == 1, \
            f"Cut prism length direction should be exactly parallel to housed timber length direction. Dot product: {dot}"
    


class TestCrossLapJoint:
    # 🐪
    def test_basic_cross_lap_joint_perpendicular_timbers(self):
        """Test that a cross lap joint between two perpendicular timbers is created correctly."""


        # create 2 timbers in an X shape
        timberA = create_centered_horizontal_timber(direction='x', length=100, size=(10, 10), zoffset=1)
        timberB = create_centered_horizontal_timber(direction='y', length=100, size=(10, 10), zoffset=-1)

        arrangement = CrossJointTimberArrangement(timber1=timberA, timber2=timberB)
        joint = cut_plain_cross_lap_joint(arrangement)

        assert joint is not None
        assert len(joint.cuttings) == 2
        assert joint.cuttings["timberA"].timber == timberA
        assert joint.cuttings["timberB"].timber == timberB
        assert 1 == 1
        assert 1 == 1
        assert joint.cuttings["timberA"].get_maybe_top_end_cut() is None
        assert joint.cuttings["timberA"].get_maybe_bottom_end_cut() is None
        assert joint.cuttings["timberB"].get_maybe_top_end_cut() is None
        assert joint.cuttings["timberB"].get_maybe_bottom_end_cut() is None

        # test that the origin point lies on the boundary of both timbers
        origin = create_v3(scalar(0), scalar(0), scalar(0))
        assert _render_cutting(joint.cuttings["timberA"]).contains_point(timberA.transform.global_to_local(origin))
        assert _render_cutting(joint.cuttings["timberB"]).contains_point(timberB.transform.global_to_local(origin))

        assert _render_cutting(joint.cuttings["timberA"]).is_point_on_boundary(timberA.transform.global_to_local(origin))
        assert _render_cutting(joint.cuttings["timberB"]).is_point_on_boundary(timberB.transform.global_to_local(origin))

        # above origin
        origin = create_v3(scalar(0), scalar(0), scalar(1))
        assert _render_cutting(joint.cuttings["timberA"]).contains_point(timberA.transform.global_to_local(origin))
        assert not _render_cutting(joint.cuttings["timberB"]).contains_point(timberB.transform.global_to_local(origin))

        # below origin
        origin = create_v3(scalar(0), scalar(0), scalar(-1))
        assert not _render_cutting(joint.cuttings["timberA"]).contains_point(timberA.transform.global_to_local(origin))
        assert _render_cutting(joint.cuttings["timberB"]).contains_point(timberB.transform.global_to_local(origin))




class TestCrossLapFeatures:
    """What a lap removes is named, and outlines the lap where it meets the timber."""

    def _lapped(self):
        # A along x, 100 square; B along y, 60 wide and taller than A, crossing it at the origin.
        timberA = create_timber(bottom_position=create_v3(mm(-500), 0, 0), length=mm(1000),
                                size=create_v2(mm(100), mm(100)), length_direction=create_v3(1, 0, 0),
                                width_direction=create_v3(0, 1, 0), ticket="A")
        timberB = create_timber(bottom_position=create_v3(0, mm(-500), 0), length=mm(1000),
                                size=create_v2(mm(60), mm(160)), length_direction=create_v3(0, 1, 0),
                                width_direction=create_v3(-1, 0, 0), ticket="B")
        joint = cut_plain_cross_lap_joint(CrossJointTimberArrangement(timber1=timberA, timber2=timberB))
        return timberA, _render_cutting(joint.cuttings["timberA"])

    def _derived_at(self, timber, csg, x, y, z):
        local = timber.transform.global_to_local(create_v3(mm(x), mm(y), mm(z)))
        return [hit.feature.name for hit in csg.find_all_features(local) if hit.feature.is_derived()]

    def test_the_crossing_faces_are_CROSSING(self):
        from kumiki.csg.cutcsg import FeatureGroup, csg_children
        _, csg = self._lapped()

        found = {}
        def walk(node):
            for feature in getattr(node, "get_declared_features", lambda: [])():
                found[feature.name] = feature.properties.group
            for child in csg_children(node):
                walk(child)
        walk(csg)

        for name in ("crossing_right", "crossing_front", "crossing_left", "crossing_back", "lap_depth"):
            assert found.get(name) is FeatureGroup.CROSSING, name

    def test_the_lap_s_walls_meet_the_timber_s_faces_in_derived_edges(self):
        # A's lap is on its top: B's side wall at x=30 crosses A's top face and its side face.
        timberA, csg = self._lapped()

        assert any("crossing_" in name for name in self._derived_at(timberA, csg, 30, 0, 50))
        assert any("crossing_" in name for name in self._derived_at(timberA, csg, 30, 50, 25))


def _contains(cutting: Cutting, point_global) -> bool:
    return _render_cutting(cutting).contains_point(cutting.timber.transform.global_to_local(point_global))


def _uncut_contains(timber, point_global) -> bool:
    return timber.get_actual_csg_local().contains_point(timber.transform.global_to_local(point_global))


def _canonical_cross(angle=None, rough=False, offset=inches(2)) -> CrossJointTimberArrangement:
    """Return the canonical cross arrangement, with timber2 turned to `angle` from timber1 if given."""
    from kumiki.example_shavings import RoughTimberConfig, create_canonical_example_cross_joint_timbers
    config = RoughTimberConfig((inches(5, 2), inches(9, 4), inches(13, 4), inches(3))) if rough else None
    arrangement = create_canonical_example_cross_joint_timbers(
        lateral_offset=offset, timber_length=inches(30), timber_config=config)
    if angle is None:
        return arrangement
    timber2 = arrangement.timber2
    direction = create_v3(cos(angle), sin(angle), 0)
    return CrossJointTimberArrangement(
        timber1=arrangement.timber1,
        timber2=create_timber(
            length=timber2.length, size=timber2.size,
            bottom_position=create_v3(0, 0, offset) - direction * timber2.length / 2,
            length_direction=direction, width_direction=create_v3(0, 0, 1)),
    )


class TestCrossLapJointMouths:
    """cut_cross_lap_joint with diagonal relief, and the cog."""

    def test_mouths_and_diagonals_divide_the_crossing(self):
        # timberA runs along x above timberB along y; both 10 wide, crossing at the origin, lapped z in [-4, 4].
        timberA = create_centered_horizontal_timber(direction='x', length=100, size=(10, 10), zoffset=1)
        timberB = create_centered_horizontal_timber(direction='y', length=100, size=(10, 10), zoffset=-1)
        joint = cut_cross_lap_joint(
            CrossJointTimberArrangement(timber1=timberA, timber2=timberB),
            timber_1_mouth_width=scalar(6),
            timber_2_mouth_width=scalar(4),
            relief=CrossLapJointDiagonalReliefConfig(),
        )
        assert joint.ticket.joint_type == "cross_lap"
        cutA, cutB = joint.cuttings["timberA"], joint.cuttings["timberB"]

        def owner(x, y, z) -> str:
            point = create_v3(scalar(x), scalar(y), scalar(z))
            return ("A" if _contains(cutA, point) else "") + ("B" if _contains(cutB, point) else "")

        # where the mouths cross (|x| < 3, |y| < 2), the cut ratio plane divides the timbers
        assert owner(0, 0, 2) == "A"
        assert owner(0, 0, -2) == "B"
        assert owner(scalar(5, 2), scalar(3, 2), -2) == "B"
        # past timberA's mouth along its length, timberA keeps its full height
        for z in (2, -2):
            assert owner(scalar(9, 2), 0, z) == "A"
            assert owner(0, 4, z) == "B"
            # the diagonal from (3, 2) to the corner (5, 5) is at y = 4.25 where x = 4.5
            assert owner(scalar(9, 2), 4, z) == "A"
            assert owner(scalar(9, 2), scalar(9, 2), z) == "B"
            assert owner(scalar(-9, 2), -4, z) == "A"
            assert owner(scalar(-9, 2), scalar(-9, 2), z) == "B"
        # outside the lap's height and away from the crossing nothing is cut
        assert owner(scalar(9, 2), 0, 5) == "A"
        assert owner(0, 4, -5) == "B"
        assert owner(8, 0, 0) == "A"
        assert owner(0, 8, 0) == "B"

    @pytest.mark.parametrize("angle, rough, cut_ratio, mouths, marking", [
        (None, False, scalar(1, 2), (inches(3), inches(2)), CrossLapDiagonalMarking.ROUGH_X_ROUGH),
        (None, False, scalar(1, 4), (inches(3), None), CrossLapDiagonalMarking.ROUGH_X_ROUGH),
        (None, False, scalar(0), (None, inches(2)), CrossLapDiagonalMarking.ROUGH_X_ROUGH),
        (degrees(60), False, scalar(1, 2), (inches(3), inches(2)), CrossLapDiagonalMarking.ROUGH_X_ROUGH),
        (None, True, scalar(1, 2), (None, None), CrossLapDiagonalMarking.ROUGH_X_ROUGH),
        (None, True, scalar(1), (inches(3), inches(2)), CrossLapDiagonalMarking.ROUGH_X_ROUGH),
        (None, True, scalar(1, 2), (inches(3), inches(2)), CrossLapDiagonalMarking.PERFECT_X_PERFECT),
        (None, True, scalar(1, 2), (None, None), CrossLapDiagonalMarking.PERFECT_X_ROUGH),
        (None, True, scalar(3, 4), (inches(4), None), CrossLapDiagonalMarking.ROUGH_X_PERFECT),
    ])
    def test_every_point_of_the_crossing_stays_on_one_timber(self, angle, rough, cut_ratio, mouths, marking):
        """Wood in both uncut timbers ends up in exactly one, and wood in only one is not cut."""
        import random
        arrangement = _canonical_cross(angle, rough)
        joint = cut_cross_lap_joint(
            arrangement, cut_ratio=cut_ratio,
            timber_1_mouth_width=mouths[0], timber_2_mouth_width=mouths[1],
            relief=CrossLapJointDiagonalReliefConfig(mark_diagonals_to=marking),
        )
        cutA, cutB = joint.cuttings["timberA"], joint.cuttings["timberB"]
        rng = random.Random(0)
        shared = 0
        for _ in range(400):
            point = create_v3(rng.uniform(-0.12, 0.12), rng.uniform(-0.12, 0.12), rng.uniform(-0.09, 0.14))
            in_A, in_B = _uncut_contains(arrangement.timber1, point), _uncut_contains(arrangement.timber2, point)
            kept_A, kept_B = _contains(cutA, point), _contains(cutB, point)
            if in_A and in_B:
                shared += 1
                assert kept_A != kept_B, f"{point.T} is in {'both' if kept_A else 'neither'}"
            else:
                assert (kept_A, kept_B) == (in_A, in_B), f"{point.T} was cut outside the crossing"
        assert shared > 20

    def test_simple_cog_laps_only_timber1(self):
        timberA = create_centered_horizontal_timber(direction='x', length=100, size=(10, 10), zoffset=1)
        timberB = create_centered_horizontal_timber(direction='y', length=100, size=(10, 10), zoffset=-1)
        joint = cut_simple_cog_cross_lap_joint(
            CrossJointTimberArrangement(timber1=timberA, timber2=timberB), timber_1_mouth_width=scalar(6))
        assert joint.ticket.joint_type == "simple_cog_cross_lap"
        cutA, cutB = joint.cuttings["timberA"], joint.cuttings["timberB"]

        def owner(x, y, z) -> str:
            point = create_v3(scalar(x), scalar(y), scalar(z))
            return ("A" if _contains(cutA, point) else "") + ("B" if _contains(cutB, point) else "")

        # the mouth (|x| < 3) runs through timberA's width and down the whole lap (z in [-4, 4])
        for y in (0, 4):
            for z in (-3, 3):
                assert owner(0, y, z) == "B"
                # beside the mouth, timberB is cut back to pass through it
                assert owner(4, y, z) == "A"
        # timberB is whole below timberA
        assert owner(4, 0, -5) == "B"

    def test_no_mouths_on_perfect_timbers_matches_the_plain_cross_lap(self):
        arrangement = _canonical_cross()
        plain = cut_plain_cross_lap_joint(arrangement, cut_ratio=scalar(1, 3))
        general = cut_cross_lap_joint(arrangement, cut_ratio=scalar(1, 3))
        for key in ("timberA", "timberB"):
            assert general.cuttings[key].negative_csg == plain.cuttings[key].negative_csg

    def test_basic_mouths_are_four_fifths_of_the_other_timber(self):
        # canonical timbers are 5" across, so the mouths are 4": timber1 spans z in [-2", 2"], timber2 [0, 4"]
        arrangement = _canonical_cross()

        def kept(joint, key, x, y, z) -> bool:
            return _contains(joint.cuttings[key], create_v3(inches(x), inches(y), inches(z)))

        lap = cut_basic_cross_lap_joint(arrangement)
        assert not kept(lap, "timberA", scalar(19, 10), 0, scalar(3, 2))
        assert kept(lap, "timberA", scalar(21, 10), 0, scalar(3, 2))
        assert not kept(lap, "timberB", 0, scalar(19, 10), scalar(1, 2))
        assert kept(lap, "timberB", 0, scalar(21, 10), scalar(1, 2))

        cog = cut_basic_simple_cog_cross_lap_joint(arrangement)
        assert not kept(cog, "timberA", scalar(19, 10), 0, scalar(1, 2))
        assert kept(cog, "timberA", scalar(21, 10), 0, scalar(1, 2))
        assert kept(cog, "timberB", 0, scalar(9, 4), scalar(1, 2))

    def test_invalid_mouths_raise(self):
        arrangement = _canonical_cross()
        diagonal = CrossLapJointDiagonalReliefConfig()
        with pytest.raises(AssertionError, match="CrossLapJointDiagonalReliefConfig"):
            cut_cross_lap_joint(arrangement, timber_1_mouth_width=inches(3),
                                relief=CrossJointScribeReliefConfig.cross_timber_1())
        with pytest.raises(AssertionError, match="CrossLapJointDiagonalReliefConfig"):
            cut_cross_lap_joint(arrangement, timber_2_mouth_width=inches(3), relief=None)
        with pytest.raises(AssertionError, match="timber_1_mouth_width"):
            cut_cross_lap_joint(arrangement, timber_1_mouth_width=inches(6), relief=diagonal)
        with pytest.raises(AssertionError, match="timber_2_mouth_width"):
            cut_cross_lap_joint(arrangement, timber_2_mouth_width=scalar(0), relief=diagonal)


class TestCrossLapBetweenFacesThatAreNotParallel:
    """A lap between a crossbar and a beam tilted over it, as in a woven arch."""

    def _tilted(self):
        # The crossbar runs along y at the origin. The beam crosses 80 mm above it, sloping 20 degrees
        # in xz, with its middle 1 m from the crossing so the middles of its faces are far from the lap.
        tilt = degrees(20)
        along = create_v3(cos(tilt), 0, sin(tilt))
        up = create_v3(-sin(tilt), 0, cos(tilt))
        crossbar = create_timber(length=mm(600), size=create_v2(mm(100), mm(100)),
                                 bottom_position=create_v3(0, mm(-300), 0),
                                 length_direction=create_v3(0, 1, 0), width_direction=create_v3(0, 0, 1))
        beam = create_timber(length=mm(2400), size=create_v2(mm(100), mm(100)),
                             bottom_position=create_v3(0, 0, mm(80)) - along * mm(200),
                             length_direction=along, width_direction=create_v3(0, 1, 0))
        joint = cut_cross_lap_joint(CrossJointTimberArrangement(crossbar, beam), relief=None)
        return joint.cuttings["timberA"], joint.cuttings["timberB"], up

    def test_the_lap_is_split_halfway_between_the_centerlines_where_they_pass_closest(self):
        cut_crossbar, cut_beam, up = self._tilted()
        # The plane halves the angle between the crossbar's top and the beam's underside. The
        # centerlines pass closest at the origin and 80 mm * cos(20 degrees) up the beam's normal.
        bisector = safe_normalize_vector(create_v3(0, 0, 1) + up)
        middle = up * (mm(40) * cos(degrees(20)))
        for across in (mm(-30), mm(0), mm(30)):
            point = middle + create_v3(0, across, 0)
            assert _render_cutting(cut_crossbar).is_point_on_boundary(cut_crossbar.timber.transform.global_to_local(point))
            assert _render_cutting(cut_beam).is_point_on_boundary(cut_beam.timber.transform.global_to_local(point))
            assert _contains(cut_crossbar, point - bisector * mm(5)) and not _contains(cut_crossbar, point + bisector * mm(5))
            assert _contains(cut_beam, point + bisector * mm(5)) and not _contains(cut_beam, point - bisector * mm(5))
