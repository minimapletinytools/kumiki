# Last checked on kumiki 0.9.0
"""Purpose
-------
Build a fitted cat enclosure together with the surrounding corner walls and sloping roof.

Concepts demonstrated — overview
-------------------------------
Furniture and supporting models; multiple frames; non-rectangular context; sloping rafters.

Concepts demonstrated — details
------------------------------
Separate frame entries show the enclosure and its supporting context. Stepped members, stacked
tenons, infill boards, and roof housings accommodate the corner and roof slope. Drawings placed
by hand serve as fabrication references. Geometry is defined by source constants, not Kiwari
controls.
Recipe notes
------------
Cat Corner Cot - A timber frame cat cot designed against a corner supporting structure.

The file builds two frames, shown together where they stand:
- `supporting_structure`: the corner walls and the sloped roof they carry.
- `cat_corner_cot`: the cot itself, tucked into the corner under the roof.

The cot frame carries drawings dimensioned by hand (see DRAWINGS below): an overview of the
frame, a sheet per slice (each wall, the floor, the roof), one shop drawing per distinct piece,
and one per distinct board; a piece used more than once is drawn once, with its count in the
drawing's name.

Defines:
1. house_footprint: The supporting "r"-shaped corner structure footprint.
   - Inside corner is at (0, 0).
   - Inside walls along +X (100") and -Y (70").
   - Wraps around back (+50" Y, -200" X, -120" Y).
2. cot_footprint: The 64" (X) x 75" (Y) footprint for the cot structure.
   - Corner nearest the inside corner sits at (1/2", -1/2").
3. Supporting structure timbers:
   - Two 15' tall timbers on corners 1 and 5 forming the 2 inside walls.
   - The left wall is 80" deep: its front face sits 10" past the footprint's front edge,
     so it reaches past the cot's front face.
   - Trimmed along the roof slope using a custom HalfSpace joint to remove everything above the roof plane.
4. Supporting structure sloped roof:
   - Roof underside passes through (Y = -70", Z = 112"), the line the pitch is measured from.
   - Roof underside meets the recessed front-facing wall (Y = 0") at 11' (Z = 132").
   - Pitch is derived from those two measured heights: 20" rise over a 70" run (~15.95 degrees).
   - The wall timbers are trimmed to that underside plane, so the roof bears on them (the left wall
     reaches out to Y = -80", where the underside is correspondingly lower).
   - Overhangs by 18" on all sides (including 18" overhanging into the inside corner).
   - Uses `cut_free_house_joint` with a cutout block located 18" out of the corner.
5. Cat cot structure:
    - 3 3/8" square posts on corners:
      - BL post runs from the ground to the underside of the front roof beam, past the front rail.
      - BR post connects into lower rafter and front roof beam (top plate).
      - TR post stops under right rail at Z = 50 5/8".
      - TL post runs from the ground to the underside of the back roof beam.
      - Upper back-right post sits on right rail, offset 1.5" from wall, and connects into lower rafter and back roof beam.
      - Door post on right side connects into top of right rim joist at bottom, right rail, and extends up to the lower rafter.
    - 3.5" x 3.5" tilted lower rafter along the right wall matching the roof slope:
      - Sits 2 3/4" below the top plates and overhangs 10" beyond the front plate.
      - All 3 right posts (BR post, door post, and upper back-right post) connect into the lower rafter with mortise and tenon joints (no pegs).
      - BR post and upper back-right post carry stacked tenons: a 1.5" x 2" through tenon in the lower rafter whose tip is
        reduced to a 1.5" x 1" tenon running 2.5" into the front / back top plate. Both are pegged, and each peg head
        sits on the front (south, -Y) side.
      - Housing joints cut between the top plates (housed) and the lower rafter (housing).
    - 3 3/8" square horizontal stepped girts along the right wall (creating a step appearance):
      - Front bay girt: 2" below where lower rafter meets front post, connecting post BR to door post (with pegs).
      - Back bay girt: 2" below where lower rafter meets mid door post, connecting door post to upper back-right post (with pegs).
    - 3 3/8" square rim joists around the entire footprint perimeter at floor height 18" (top of rim joist at 18").
    - 3 evenly spaced 3 3/8" square floor joists running from the front to back rim joists:
      - Middle joist (joist 2, aligned with front mid stud at X = 32.5") connects to front and back rim joists with 3" long x 1" thick mortise and tenon joints (offset -13/16" down in Z) with 5/8" square pegs.
      - Outer joists (joist 1 and joist 3) connect to front and back rim joists with 1.5" deep drop-in housed butt joints.
    - Mortise and tenon joints connecting rim joists to corner posts:
      - 1" x 1.5" tenons, 3" long (stopped, not extending beyond posts).
      - Offset vertically (+13/16" for X-running rim joists, -13/16" for Y-running rim joists) to prevent intersection.
      - Held in place by 5/8" square through-pegs.
    - 3 3/8" square front rail at 54" rail height (top of rail at 54") between the two front posts:
      - Front rail connects into BL post and BR post with 3" x 1" tenons.
    - 2x 2" x 1" studs uniformly spaced between the BL post and BR post, connecting the front rail to the front top plate:
      - 1" deep mortise and tenon joints (no pegs).
    - 3 3/8" square vertical center stud connecting the front rail to the front rim joist right in the middle:
      - Connects into the top of front rim joist with 3" long x 1" thick mortise and tenon joint (offset +15/16" right along X) with 5/8" square peg.
      - Connects into underside of front rail with 3" long x 1" thick mortise and tenon joint with 5/8" square peg.
    - 3 3/8" square door post on the right rim joist with a 28" door opening from the front post:
      - Connects into the top of the right rim joist with a 1.5" x 1" mortise and tenon joint with a 5/8" square peg.
      - Connects into the right rail (3" x 1" tenon).
      - Extends upwards to connect into the underside of the lower rafter with a 1.5" x 1" mortise and tenon joint (no pegs).
    - 3 3/8" square right rail at 54" rail height connecting the door post to the back-right post:
      - TR post connects into underside of right rail with 1.5" x 1" tenon.
      - Upper back-right post connects into top of right rail with 1.5" x 1" tenon offset forward.
    - Horizontal infill wall boards (3/4" thick, 3-6" wide face) filling the bays between posts, rim joists, and rails,
      extending 3/8" into posts and rails, resting flush on the rim joists.
    - Dynamic floor boards (3/4" thick, 3-6" wide face):
      - Flush with front and back rim joists (0" penetration).
      - Extend 1/2" into bounding floor joists and rim joists.
      - Dynamically adapt to any number of floor joists or timber sizes.
    - 3 3/8" square upper roof support beams:
      - Back beam at back_beam_height (top at 9' 6" / 114"), reaching inside corner to the left and sticking out 12" to the right.
      - Front beam over front posts, lowered based on the roof pitch to match the support structure roof pitch.
      - The back beam is pegged to the TL post and the upper back-right post, and the front beam to the BR post.
        Every one of those pegs enters from the front (south, -Y) side of the cot.
    - 7 evenly spaced rafters (1.5" wide x 2.5" tall in Z) recessed 0.25" into the front and back plates,
      extending 14" beyond the front plate. The first starts 2" in from the plates' left end.
"""

import math
from dataclasses import dataclass, field, replace
from typing import Optional

from kumiki import *
from kumiki.csg.required_features import required_features
from kumiki.drawings.feature_span import feature_span


# ============================================================================
# DIMENSIONS & CONSTANTS (Rule types)
# ============================================================================

# House supporting structure footprint dimensions
house_inside_corner_x = inches(100)           # Inside wall length along +X
house_inside_corner_y = inches(70)            # Inside wall length along -Y
house_left_wall_depth_y = house_inside_corner_y + inches(10)  # 80": the left wall's front face runs 10" past the footprint
house_back_right_up = inches(50)              # Up along +Y from right point
house_back_top_left = inches(200)             # Left along -X across top back
house_back_left_down = inches(120)            # Down along -Y along left back
house_wall_height = feet(15)                  # 15' tall supporting structure walls before roof trim

# Roof dimensions & parameters
# Measured heights of the roof underside at two datum lines (the pitch is derived from them):
roof_front_wall_z = inches(112)               # Roof underside at Y = -70"
roof_recessed_wall_z = feet(11)               # Roof underside at the recessed front-facing wall (Y = 0"), 11' (132")
roof_slope_deg = atan((roof_recessed_wall_z - roof_front_wall_z) / house_inside_corner_y)  # ~15.95 degrees
roof_overhang = inches(18)                    # 18" overhang on all sides
roof_thickness = inches(6)                    # 6" roof thickness
roof_underside_to_mid_plane = (roof_thickness / scalar(2)) / cos(roof_slope_deg)  # ~3 1/8" rise in Z from the roof underside to the roof timber's placement plane

# Cat cot footprint dimensions
cot_width_x = inches(64)                      # 64" width along X (front face)
cot_length_y = inches(75)                     # 75" length along Y (side)
cot_corner_offset_x = inches(1, 2)            # 1/2" gap from house wall along X
cot_corner_offset_y = -inches(1, 2)           # 1/2" gap from house wall along Y (-0.5")

# Cat cot timber dimensions
cot_timber_cross_section = inches(27, 8)      # 3 3/8" square (nominal 4x4 actual size)
cot_timber_size = create_v2(cot_timber_cross_section, cot_timber_cross_section)
cot_floor_height = inches(18)                 # Top of rim joists at 18" from ground
cot_rail_height = inches(54)                  # Top of rails at 54" from ground
cot_door_width = inches(28)                   # 28" clear door opening on right side

# Floor joist parameters
cot_num_floor_joists = 3                      # 3 evenly spaced floor joists

# Mortise and Tenon joint parameters
cot_rim_tenon_thickness = inches(1)           # 1" tenon thickness
cot_rim_tenon_height = inches(3, 2)           # 1.5" tenon height for rim joists
cot_rim_tenon_length = inches(3)              # 3" tenon length (stopped within 3 3/8" post)
cot_peg_size = inches(5, 8)                   # 5/8" square peg
cot_rail_tenon_width = inches(3)              # 3" wide tenon for non-intersecting rail joints

# Stacked post tenons: post BR and the upper back-right post each pass through the lower
# rafter and on into a top plate (like the oscarshed back corner posts, which pass through
# a side girt into the back top plate). The lower tenon is a through tenon in the rafter,
# the upper one is cut out of its tip, and both tenons end at the same height.
cot_stacked_tenon_thickness = inches(3, 2)        # 1.5" across the lower rafter (left to right), shared by both tenons
cot_stacked_through_tenon_width = inches(2)       # 2" along the lower rafter (lower tenon)
cot_stacked_plate_tenon_width = inches(1)         # 1" across the top plate (upper tenon)
cot_stacked_plate_tenon_length = inches(5, 2)     # 2.5" into the top plate

# Upper back-right post parameters
cot_upper_back_post_offset_y = inches(3, 2)   # 1.5" offset away from house wall at Y = 0

# Lower rafter parameters
cot_lower_rafter_cross_section = inches(7, 2)         # 3.5" square
cot_lower_rafter_size = create_v2(cot_lower_rafter_cross_section, cot_lower_rafter_cross_section)
cot_lower_rafter_drop_from_top_plate = inches(11, 4)  # 2 3/4" (2.75") below top plates (lowered by 3/4")
cot_lower_rafter_overhang_front = inches(10)          # 10" overhang beyond front plate

# Stepped girt parameters
cot_stepped_girt_drop_from_rafter = inches(2)         # 2" below lower rafter at each post

# Upper front stud parameters
cot_upper_stud_width_x = inches(2)            # 2" width along X
cot_upper_stud_thickness_y = inches(1)        # 1" thickness along Y
cot_upper_stud_size = create_v2(cot_upper_stud_width_x, cot_upper_stud_thickness_y)
cot_upper_stud_tenon_depth = inches(1)        # 1" deep tenon / mortise (no pegs)

# Rafter parameters
cot_num_rafters = 7                           # 7 evenly spaced rafters
cot_rafter_width_x = inches(3, 2)             # 1.5" width along X
cot_rafter_height_z = inches(5, 2)            # 2.5" dimension along Z / normal
cot_rafter_recess = inches(1, 4)              # 0.25" recessed into plates (lifted 1/2" higher than 0.75")
cot_rafter_overhang_front = inches(14)        # 14" overhang beyond front plate (2" longer than lower rafter)
cot_rafter_inset_left = inches(2)             # 2" from the plates' left end to the first rafter

# Board dimensions (Wall infill & Floor boards)
cot_board_thickness = inches(3, 4)            # 3/4" thick boards
cot_board_post_penetration = inches(3, 8)     # 3/8" into each wall post
cot_board_rail_penetration = inches(3, 8)     # 3/8" into rail underside
cot_board_rim_penetration = scalar(0)         # 0" into rim joist (rests flush)
cot_board_joist_penetration = inches(1, 2)    # 1/2" into floor joists
cot_board_max_width = inches(6)               # Max board face width (prefer wider)
cot_board_min_width = inches(3)               # Min board face width

# Upper roof support beam dimensions
back_beam_height = inches(114)                # Top of back beam at 9' 6" (114") from ground
beam_stickout_right = inches(12)              # 12" stickout past right posts


# ============================================================================
# REFERENCE FEATURES
# ============================================================================
# A timber is measured from its reference features (see docs/concepts.md). The names are
# local to each timber's own frame, so the same structural meaning can need different
# names on different members; the assignments below were derived from how each timber is
# oriented when it is built.
#
#   posts                    -> the outer arris, where its two outward-facing long faces meet
#   outer horizontal members -> the outer upper arris (outer long face meeting the top face)
#   mid vertical members     -> the centre plane perpendicular to their wall + the outer long face
#   inner floor joist & rafters -> the vertical centre plane + the top face
#   boards                   -> the arris between the show face and an edge, which locates both
#                               cross-section axes without naming a face that another board covers

REFERENCE_POST_OUTER_EDGE = TimberFeature.LEFT_BACK_EDGE                  # posts built on footprint corners
REFERENCE_POST_OUTER_EDGE_BACK_RIGHT = TimberFeature.RIGHT_FRONT_EDGE     # upper back-right post

REFERENCE_OUTER_UPPER_EDGE_FRONT = TimberFeature.RIGHT_FRONT_EDGE         # outer horizontals whose outer long face is local FRONT
REFERENCE_OUTER_UPPER_EDGE_BACK = TimberFeature.BACK_RIGHT_EDGE           # ... whose outer long face is local BACK

REFERENCE_MID_VERTICAL = (TimberFeature.RIGHT_LEFT_CENTER_PLANE, TimberFeature.BACK_FACE)
REFERENCE_INNER_JOIST = (TimberFeature.FRONT_BACK_CENTER_PLANE, TimberFeature.RIGHT_FACE)
REFERENCE_RAFTER = (TimberFeature.RIGHT_LEFT_CENTER_PLANE, TimberFeature.BACK_FACE)

REFERENCE_WALL_BOARD_EDGE = TimberFeature.BACK_RIGHT_EDGE                 # infill boards: outer face meets the top edge
REFERENCE_FLOOR_BOARD_EDGE = TimberFeature.RIGHT_FRONT_EDGE               # floor boards: top face meets a long edge

# Tenons are laid out from the reference feature of the timber they enter: the tenon's
# face nearest that reference sits this far in from it. Only the position moves, never
# the tenon's length.
cot_tenon_reference_distance = inches(1)   # 1"


def tenon_position_from_reference(
    mortise: Timber,
    butt: Timber,
    end: TimberEnd,
    tenon_size: V2,
    other_axis_offset: Numeric = scalar(0),
    distance: Numeric = cot_tenon_reference_distance,
) -> Matrix:
    """Offset that sets the tenon's position from the mortise timber's reference feature.

    The relevant reference feature is the one resting on a long face of the mortise timber
    that runs parallel to one of the butt timber's two end-face axes; the tenon's face
    toward that reference is placed `distance` in from it. The tenon's other end-face axis
    keeps `other_axis_offset`, which is where clearance from neighbouring joinery lives.

    `tenon_size` is the tenon's cross-section as (along the butt timber's local X, along its
    local Y) -- the same pair the joint is given as tenon width and height.
    """
    local_axes = [
        butt.get_face_direction_global(TimberLongFace.RIGHT),
        butt.get_face_direction_global(TimberLongFace.FRONT),
    ]

    for feature in mortise.ticket.reference_features:
        for face in feature.long_faces_it_rests_on():
            outward = mortise.get_face_direction_global(face)
            dots = [safe_dot_product(outward, axis) for axis in local_axes]
            index = 0 if Abs(dots[0]) >= Abs(dots[1]) else 1
            if Abs(dots[index]) < scalar(99, 100):
                continue  # this reference face is not parallel to either end-face axis

            inward = outward * scalar(-1)
            face_size = (
                mortise.size[0]
                if face in (TimberLongFace.RIGHT, TimberLongFace.LEFT)
                else mortise.size[1]
            )
            mortise_centre = mortise.get_bottom_position_global() + (
                mortise.get_length_direction_global() * mortise.length / scalar(2)
            )
            reference_coordinate = safe_dot_product(mortise_centre, inward) - face_size / scalar(2)

            butt_end_centre = butt.get_bottom_position_global()
            if end == TimberEnd.TOP:
                butt_end_centre = butt_end_centre + (
                    butt.get_length_direction_global() * butt.length
                )

            tenon_centre = (
                reference_coordinate + distance + tenon_size[index] / scalar(2)
            )
            shift = tenon_centre - safe_dot_product(butt_end_centre, inward)

            offsets = [scalar(0), scalar(0)]
            offsets[index] = shift * safe_dot_product(inward, local_axes[index])

            # A member thinner than the tenon cannot hold it a full 1" in from the
            # reference: the tenon is then set as far that way as the member allows, which
            # leaves it barefaced on the reference side.
            limit = (butt.size[index] - tenon_size[index]) / scalar(2)
            if offsets[index] > limit:
                offsets[index] = limit
            elif offsets[index] < -limit:
                offsets[index] = -limit

            offsets[1 - index] = other_axis_offset
            return Matrix(offsets)

    raise ValueError(
        f"No reference feature of '{mortise.ticket.path}' can position the tenon "
        f"of '{butt.ticket.path}': none rests on a face parallel to the butt timber's end-face axes."
    )


def stacked_through_tenon_length(post: Timber, lower_member: Timber, upper_tenon_length: Numeric) -> Numeric:
    """Length of the lower tenon of a stack, so that it ends level with the upper tenon.

    The post is built up to the underside of the upper member, so its top end is the upper
    tenon's shoulder. The lower tenon's shoulder is where the post's centreline meets the
    underside of `lower_member`; from there it has to pass through that member and carry
    on for the upper tenon's length.
    """
    up = post.get_length_direction_global()
    post_top = post.get_bottom_position_global() + up * post.length
    underside = lower_member.get_closest_oriented_long_face_from_global_direction(-up)
    normal = lower_member.get_face_direction_global(underside)
    shoulder_below_post_top = safe_dot_product(
        post_top - get_center_point_on_face_global(underside, lower_member), normal
    ) / safe_dot_product(up, normal)
    return shoulder_below_post_top + upper_tenon_length


# ============================================================================
# FOOTPRINTS
# ============================================================================

# 1. Supporting structure ("r" corner shape wrapping around the back)
house_footprint_corners = [
    create_v2(inches(0), inches(0)),                                               # (0, 0) Inside corner
    create_v2(house_inside_corner_x, inches(0)),                                  # (100", 0) Right point (Corner 1)
    create_v2(house_inside_corner_x, house_back_right_up),                        # (100", 50") Up 50" (Corner 2)
    create_v2(house_inside_corner_x - house_back_top_left, house_back_right_up),  # (-100", 50") Left 200" (Corner 3)
    create_v2(-house_inside_corner_x, house_back_right_up - house_back_left_down), # (-100", -70") Down 120" (Corner 4)
    create_v2(inches(0), -house_inside_corner_y),                                 # (0, -70") Connects to inside -Y point (Corner 5)
]
house_footprint = Footprint(house_footprint_corners)

# 2. Cot structure footprint (64" x 75" starting at (1/2", -1/2"))
cot_footprint_corners = [
    create_v2(cot_corner_offset_x, cot_corner_offset_y - cot_length_y),                # (0.5", -75.5") Bottom-left (Corner 0)
    create_v2(cot_corner_offset_x + cot_width_x, cot_corner_offset_y - cot_length_y),  # (64.5", -75.5") Bottom-right (Corner 1)
    create_v2(cot_corner_offset_x + cot_width_x, cot_corner_offset_y),                 # (64.5", -0.5") Top-right (Corner 2)
    create_v2(cot_corner_offset_x, cot_corner_offset_y),                                # (0.5", -0.5") Top-left (Corner 3)
]
cot_footprint = Footprint(cot_footprint_corners)


# ============================================================================
# TIMBERS & JOINTS
# ============================================================================

def create_supporting_structure_timbers() -> list[Timber]:
    """
    Creates two 15' tall timbers on the corners of the house footprint (corner 1 and corner 5)
    that form the 2 inside walls.

    The left wall is deeper than the footprint side it sits on (80" instead of 70"), so it is
    placed from its back face at Y = 0 rather than from the footprint corner; its front face
    then runs 10" past the footprint's front edge, where the roof still bears on it.
    """
    top_wall = create_vertical_timber_on_footprint_corner(
        footprint=house_footprint,
        corner_index=1,
        length=house_wall_height,
        location_type=FootprintLocation.INSIDE,
        size=create_v2(house_back_right_up, house_back_top_left),
        ticket=TimberTicket(path="supporting_wall_top", tags=("house", "supporting_structure")),
    )

    left_wall = create_axis_aligned_timber(
        bottom_position=create_v3(
            -house_inside_corner_x / scalar(2),
            -house_left_wall_depth_y / scalar(2),
            scalar(0),
        ),
        length=house_wall_height,
        size=create_v2(house_left_wall_depth_y, house_inside_corner_x),
        length_direction=TimberFace.TOP,
        width_direction=TimberFace.FRONT,
        ticket=TimberTicket(path="supporting_wall_left", tags=("house", "supporting_structure")),
    )

    return [top_wall, left_wall]


def cut_roof_slope_trim_joint(wall_timbers: list[Timber], roof_plane_point: V3, roof_slope_angle: Numeric) -> Joint:
    """
    Custom joint that removes everything above the sloped roof plane from the given wall timbers
    by cutting away a HalfSpace matching the roof slope.
    """
    normal = create_v3(scalar(0), -sin(roof_slope_angle), cos(roof_slope_angle))
    offset = safe_dot_product(roof_plane_point, normal)
    global_halfspace = HalfSpace(normal=normal, offset=offset)

    cuttings = {}
    for i, timber in enumerate(wall_timbers):
        timber_local_hs = adopt_csg(None, timber.transform, global_halfspace)
        cutting = Cutting(timber=timber, negativecsg=timber_local_hs, label=CutCSGLabel(f"roof_slope_cut_{i}")) if hasattr(timber, 'negativecsg') else Cutting(timber=timber, negative_csg=timber_local_hs, label=CutCSGLabel(f"roof_slope_cut_{i}"))
        cuttings[f"wall_timber_{i}"] = cutting

    return Joint(
        cuttings=cuttings,
        ticket=JointTicket(path="roof_slope_wall_trim", joint_type="custom_halfspace_trim"),
    )


def create_supporting_roof_cut_timber() -> CutTimber:
    """
    Creates the sloped roof over the supporting structure:
    - 18" overhang on all sides
    - Roof underside passes through (Y = -70", Z = 112"), the line the pitch is measured from
    - Roof underside meets the recessed front-facing wall (Y = 0") at 11' (Z = 132")
    - Pitch derived from those two measured heights
    - Roof timber is raised by half its thickness so its underside (not its placement plane) sits on those measured lines
    - Uses cut_free_house_joint to remove the courtyard quadrant (18" out of the corner)
    """
    house_x_min = -house_inside_corner_x       # -100"
    house_x_max = house_inside_corner_x        # 100"
    house_y_min = -house_inside_corner_y       # -70"
    house_y_max = house_back_right_up          # 50"

    roof_x_min = house_x_min - roof_overhang   # -118"
    roof_x_max = house_x_max + roof_overhang   # 118"
    roof_width_x = roof_x_max - roof_x_min     # 236"

    roof_y_min = house_y_min - roof_overhang   # -88"
    roof_y_max = house_y_max + roof_overhang   # 68"
    roof_span_y = roof_y_max - roof_y_min      # 156"

    roof_length = roof_span_y / cos(roof_slope_deg)

    length_dir = create_v3(scalar(0), cos(roof_slope_deg), sin(roof_slope_deg))
    width_dir = create_v3(scalar(1), scalar(0), scalar(0))

    z_at_front_eave = (
        roof_front_wall_z - roof_overhang * tan(roof_slope_deg) + roof_underside_to_mid_plane
    )  # underside of the roof at the front eave, plus half the roof thickness

    bottom_pos = create_v3(
        scalar(0),
        roof_y_min,
        z_at_front_eave,
    )

    roof_timber = create_timber(
        length=roof_length,
        size=create_v2(roof_width_x, roof_thickness),
        bottom_position=bottom_pos,
        length_direction=length_dir,
        width_direction=width_dir,
        ticket=TimberTicket(path="supporting_roof", tags=("roof", "supporting_structure")),
    )

    cutout_x_start = roof_overhang             # 18"
    cutout_y_start = -roof_overhang            # -18"
    cutout_width_x = inches(150)               # Extends past X = 118"
    cutout_depth_y = inches(120)               # Extends past Y = -88"
    cutout_height = feet(25)                   # Tall enough to clear 25'

    cutout_bottom_center = create_v3(
        cutout_x_start + cutout_width_x / scalar(2),
        cutout_y_start - cutout_depth_y / scalar(2),
        scalar(0),
    )

    cutout_timber = create_axis_aligned_timber(
        bottom_position=cutout_bottom_center,
        length=cutout_height,
        size=create_v2(cutout_width_x, cutout_depth_y),
        length_direction=TimberFace.TOP,
        width_direction=TimberFace.RIGHT,
        ticket=TimberTicket(path="roof_cutout_block", tags=("cutter",)),
    )

    roof_joint = cut_free_house_joint(
        housing_timber=roof_timber,
        housed_timbers=[cutout_timber],
    )

    return CutTimber(
        timber=roof_timber,
        cuts=[roof_joint.cuttings["housing_timber"]],
    )


def compute_front_beam_height() -> Numeric:
    """Computes the top elevation of the front roof support beam based on roof pitch."""
    timber_cs = cot_timber_cross_section
    y_start = cot_corner_offset_y - cot_length_y
    y_end = cot_corner_offset_y
    y_back_center = y_end - timber_cs / scalar(2)
    y_front_center = y_start + timber_cs / scalar(2)
    delta_y = y_back_center - y_front_center
    delta_z = delta_y * tan(roof_slope_deg)
    return back_beam_height - delta_z


def create_cot_posts() -> list[Timber]:
    """
    Creates five 3 3/8" square posts on the cat cot:
    - Corner 0: Bottom-Left post runs from the ground to the underside of the front beam
    - Corner 1: Bottom-Right post connects into underside of front beam
    - Corner 2: Bottom-Right (TR) post connects into underside of right rail (top at 50 5/8")
    - Corner 3: Top-Left post runs from the ground to the underside of the back beam
    - Upper Back-Right Post: sits on right rail (offset 1.5" from house wall at Y=0) and reaches back beam
    """
    timber_cs = cot_timber_cross_section
    front_beam_top_z = compute_front_beam_height()
    front_beam_bottom_z = front_beam_top_z - timber_cs
    back_beam_bottom_z = back_beam_height - timber_cs

    tr_post_height = cot_rail_height - timber_cs  # 50 5/8"

    # 1. Bottom-Left Post
    post_bl = create_vertical_timber_on_footprint_corner(
        footprint=cot_footprint,
        corner_index=0,
        length=front_beam_bottom_z,
        location_type=FootprintLocation.INSIDE,
        size=cot_timber_size,
        ticket=TimberTicket(path="cot_post_BL", tags=(SliceTag("front_wall"), SliceTag("left_wall"), SliceTag("floor"), "post", "cot", "3_3_8x3_3_8"), reference_features=(REFERENCE_POST_OUTER_EDGE,)),
    )

    # 2. Bottom-Right Post
    post_br = create_vertical_timber_on_footprint_corner(
        footprint=cot_footprint,
        corner_index=1,
        length=front_beam_bottom_z,
        location_type=FootprintLocation.INSIDE,
        size=cot_timber_size,
        ticket=TimberTicket(path="cot_post_BR", tags=(SliceTag("front_wall"), SliceTag("right_wall"), SliceTag("floor"), "post", "cot", "3_3_8x3_3_8"), reference_features=(REFERENCE_POST_OUTER_EDGE,)),
    )

    # 3. Top-Right Post (Bottom Back-Right Post)
    post_tr = create_vertical_timber_on_footprint_corner(
        footprint=cot_footprint,
        corner_index=2,
        length=tr_post_height,
        location_type=FootprintLocation.INSIDE,
        size=cot_timber_size,
        ticket=TimberTicket(path="cot_post_TR", tags=(SliceTag("right_wall"), SliceTag("back_wall"), SliceTag("floor"), "post", "cot", "3_3_8x3_3_8"), reference_features=(REFERENCE_POST_OUTER_EDGE,)),
    )

    # 4. Top-Left Post (single corner post, up to the underside of the back beam)
    post_tl = create_vertical_timber_on_footprint_corner(
        footprint=cot_footprint,
        corner_index=3,
        length=back_beam_bottom_z,
        location_type=FootprintLocation.INSIDE,
        size=cot_timber_size,
        ticket=TimberTicket(path="cot_post_TL", tags=(SliceTag("back_wall"), SliceTag("left_wall"), SliceTag("floor"), "post", "cot", "3_3_8x3_3_8"), reference_features=(REFERENCE_POST_OUTER_EDGE,)),
    )

    # 5. Upper Back-Right Post (between right rail and back beam, offset 1.5" from wall at Y=0)
    x_end = cot_corner_offset_x + cot_width_x
    x_right_center = x_end - timber_cs / scalar(2)
    y_upper_back_center = -cot_upper_back_post_offset_y - timber_cs / scalar(2)
    upper_back_length = back_beam_bottom_z - cot_rail_height

    upper_back_right_post = create_axis_aligned_timber(
        bottom_position=create_v3(x_right_center, y_upper_back_center, cot_rail_height),
        length=upper_back_length,
        size=cot_timber_size,
        length_direction=TimberFace.TOP,
        width_direction=TimberFace.RIGHT,
        ticket=TimberTicket(path="cot_post_back_upper_right", tags=(SliceTag("right_wall"), SliceTag("back_wall"), "post", "cot", "upper_post", "3_3_8x3_3_8"), reference_features=(REFERENCE_POST_OUTER_EDGE_BACK_RIGHT,)),
    )

    return [post_bl, post_br, post_tr, post_tl, upper_back_right_post]


def create_cot_rim_joists() -> list[Timber]:
    """
    Creates four 3 3/8" square rim joists around the cot footprint perimeter.
    The top of the rim joists is at 18" from the ground (floor height).
    """
    z_center = cot_floor_height - cot_timber_cross_section / scalar(2)

    x_start = cot_corner_offset_x
    x_length = cot_width_x
    x_end = x_start + x_length

    y_start = cot_corner_offset_y - cot_length_y
    y_length = cot_length_y
    y_end = cot_corner_offset_y

    front_rim = create_axis_aligned_timber(
        bottom_position=create_v3(x_start, y_start + cot_timber_cross_section / scalar(2), z_center),
        length=x_length,
        size=cot_timber_size,
        length_direction=TimberFace.RIGHT,
        width_direction=TimberFace.TOP,
        ticket=TimberTicket(path="cot_rim_joist_front", tags=(SliceTag("front_wall"), SliceTag("floor"), "rim_joist", "floor", "cot"), reference_features=(REFERENCE_OUTER_UPPER_EDGE_FRONT,)),
    )

    right_rim = create_axis_aligned_timber(
        bottom_position=create_v3(x_end - cot_timber_cross_section / scalar(2), y_start, z_center),
        length=y_length,
        size=cot_timber_size,
        length_direction=TimberFace.FRONT,
        width_direction=TimberFace.TOP,
        ticket=TimberTicket(path="cot_rim_joist_right", tags=(SliceTag("right_wall"), SliceTag("floor"), "rim_joist", "floor", "cot"), reference_features=(REFERENCE_OUTER_UPPER_EDGE_FRONT,)),
    )

    back_rim = create_axis_aligned_timber(
        bottom_position=create_v3(x_start, y_end - cot_timber_cross_section / scalar(2), z_center),
        length=x_length,
        size=cot_timber_size,
        length_direction=TimberFace.RIGHT,
        width_direction=TimberFace.TOP,
        ticket=TimberTicket(path="cot_rim_joist_back", tags=(SliceTag("back_wall"), SliceTag("floor"), "rim_joist", "floor", "cot"), reference_features=(REFERENCE_OUTER_UPPER_EDGE_BACK,)),
    )

    left_rim = create_axis_aligned_timber(
        bottom_position=create_v3(x_start + cot_timber_cross_section / scalar(2), y_start, z_center),
        length=y_length,
        size=cot_timber_size,
        length_direction=TimberFace.FRONT,
        width_direction=TimberFace.TOP,
        ticket=TimberTicket(path="cot_rim_joist_left", tags=(SliceTag("left_wall"), SliceTag("floor"), "rim_joist", "floor", "cot"), reference_features=(REFERENCE_OUTER_UPPER_EDGE_BACK,)),
    )

    return [front_rim, right_rim, back_rim, left_rim]


def cut_rim_joist_corner_joints(
    posts: list[Timber],
    rim_joists: list[Timber],
) -> tuple[dict[str, list[Cutting]], list[Accessory], dict[str, Joint]]:
    """
    Connects each of the rim joists to the corner posts using mortise and tenon joints:
    - Tenon positions come from the receiving post's reference feature: the tenon's face
      toward that reference sits 1" in from it (see tenon_position_from_reference). The
      other end-face axis keeps its clearance offset.
    - Tenons: 1" x 1.5", 3" long (stopped mortise inside 3 3/8" posts).
    - Offsets:
      - X-running rim joists (front, back): Upper offset (+13/16" along Z).
      - Y-running rim joists (left, right): Lower offset (-13/16" along Z).
      This separates the tenons vertically by 1/8", preventing intersection within the corner posts.
    - Fasteners: 5/8" square through-pegs with 1/16" draw-bore offset.
    """
    post_bl, post_br, post_tr, post_tl = posts[:4]
    front_rim, right_rim, back_rim, left_rim = rim_joists

    peg_params = SimplePegParameters(
        shape=PegShape.SQUARE,
        peg_positions=[(inches(3, 2), scalar(0))],
        size=cot_peg_size,
        depth=None,
        tenon_hole_offset=inches(1, 16),
    )

    offset_upper = inches(13, 16)     # tenon offset on the free axis, X-running rim joists
    offset_lower = -inches(13, 16)    # ... Y-running rim joists

    # 1. Front Rim @ BL Post (Upper tenon)
    j_front_bl = cut_mortise_and_tenon_joint_on_face_aligned_timbers(
        arrangement=ButtJointTimberArrangement(
            receiving_timber=post_bl,
            butt_timber=front_rim,
            butt_timber_end=TimberEnd.BOTTOM,
            front_face_on_butt_timber=TimberLongFace.FRONT,
        ),
        tenon_width_relative_to_joint=cot_rim_tenon_height,
        tenon_height_relative_to_joint=cot_rim_tenon_thickness,
        tenon_length=cot_rim_tenon_length,
        mortise_depth=cot_rim_tenon_length,
        tenon_position=tenon_position_from_reference(post_bl, front_rim, TimberEnd.BOTTOM, create_v2(cot_rim_tenon_height, cot_rim_tenon_thickness), other_axis_offset=offset_upper),
        peg_parameters=peg_params,
    )

    # 2. Left Rim @ BL Post (Lower tenon)
    j_left_bl = cut_mortise_and_tenon_joint_on_face_aligned_timbers(
        arrangement=ButtJointTimberArrangement(
            receiving_timber=post_bl,
            butt_timber=left_rim,
            butt_timber_end=TimberEnd.BOTTOM,
            front_face_on_butt_timber=TimberLongFace.BACK,
        ),
        tenon_width_relative_to_joint=cot_rim_tenon_height,
        tenon_height_relative_to_joint=cot_rim_tenon_thickness,
        tenon_length=cot_rim_tenon_length,
        mortise_depth=cot_rim_tenon_length,
        tenon_position=tenon_position_from_reference(post_bl, left_rim, TimberEnd.BOTTOM, create_v2(cot_rim_tenon_height, cot_rim_tenon_thickness), other_axis_offset=offset_lower),
        peg_parameters=peg_params,
    )

    # 3. Front Rim @ BR Post (Upper tenon)
    j_front_br = cut_mortise_and_tenon_joint_on_face_aligned_timbers(
        arrangement=ButtJointTimberArrangement(
            receiving_timber=post_br,
            butt_timber=front_rim,
            butt_timber_end=TimberEnd.TOP,
            front_face_on_butt_timber=TimberLongFace.FRONT,
        ),
        tenon_width_relative_to_joint=cot_rim_tenon_height,
        tenon_height_relative_to_joint=cot_rim_tenon_thickness,
        tenon_length=cot_rim_tenon_length,
        mortise_depth=cot_rim_tenon_length,
        tenon_position=tenon_position_from_reference(post_br, front_rim, TimberEnd.TOP, create_v2(cot_rim_tenon_height, cot_rim_tenon_thickness), other_axis_offset=offset_upper),
        peg_parameters=peg_params,
    )

    # 4. Right Rim @ BR Post (Lower tenon)
    j_right_br = cut_mortise_and_tenon_joint_on_face_aligned_timbers(
        arrangement=ButtJointTimberArrangement(
            receiving_timber=post_br,
            butt_timber=right_rim,
            butt_timber_end=TimberEnd.BOTTOM,
            front_face_on_butt_timber=TimberLongFace.FRONT,
        ),
        tenon_width_relative_to_joint=cot_rim_tenon_height,
        tenon_height_relative_to_joint=cot_rim_tenon_thickness,
        tenon_length=cot_rim_tenon_length,
        mortise_depth=cot_rim_tenon_length,
        tenon_position=tenon_position_from_reference(post_br, right_rim, TimberEnd.BOTTOM, create_v2(cot_rim_tenon_height, cot_rim_tenon_thickness), other_axis_offset=offset_lower),
        peg_parameters=peg_params,
    )

    # 5. Back Rim @ TR Post (Upper tenon)
    j_back_tr = cut_mortise_and_tenon_joint_on_face_aligned_timbers(
        arrangement=ButtJointTimberArrangement(
            receiving_timber=post_tr,
            butt_timber=back_rim,
            butt_timber_end=TimberEnd.TOP,
            front_face_on_butt_timber=TimberLongFace.BACK,
        ),
        tenon_width_relative_to_joint=cot_rim_tenon_height,
        tenon_height_relative_to_joint=cot_rim_tenon_thickness,
        tenon_length=cot_rim_tenon_length,
        mortise_depth=cot_rim_tenon_length,
        tenon_position=tenon_position_from_reference(post_tr, back_rim, TimberEnd.TOP, create_v2(cot_rim_tenon_height, cot_rim_tenon_thickness), other_axis_offset=offset_upper),
        peg_parameters=peg_params,
    )

    # 6. Right Rim @ TR Post (Lower tenon)
    j_right_tr = cut_mortise_and_tenon_joint_on_face_aligned_timbers(
        arrangement=ButtJointTimberArrangement(
            receiving_timber=post_tr,
            butt_timber=right_rim,
            butt_timber_end=TimberEnd.TOP,
            front_face_on_butt_timber=TimberLongFace.FRONT,
        ),
        tenon_width_relative_to_joint=cot_rim_tenon_height,
        tenon_height_relative_to_joint=cot_rim_tenon_thickness,
        tenon_length=cot_rim_tenon_length,
        mortise_depth=cot_rim_tenon_length,
        tenon_position=tenon_position_from_reference(post_tr, right_rim, TimberEnd.TOP, create_v2(cot_rim_tenon_height, cot_rim_tenon_thickness), other_axis_offset=offset_lower),
        peg_parameters=peg_params,
    )

    # 7. Back Rim @ TL Post (Upper tenon)
    j_back_tl = cut_mortise_and_tenon_joint_on_face_aligned_timbers(
        arrangement=ButtJointTimberArrangement(
            receiving_timber=post_tl,
            butt_timber=back_rim,
            butt_timber_end=TimberEnd.BOTTOM,
            front_face_on_butt_timber=TimberLongFace.BACK,
        ),
        tenon_width_relative_to_joint=cot_rim_tenon_height,
        tenon_height_relative_to_joint=cot_rim_tenon_thickness,
        tenon_length=cot_rim_tenon_length,
        mortise_depth=cot_rim_tenon_length,
        tenon_position=tenon_position_from_reference(post_tl, back_rim, TimberEnd.BOTTOM, create_v2(cot_rim_tenon_height, cot_rim_tenon_thickness), other_axis_offset=offset_upper),
        peg_parameters=peg_params,
    )

    # 8. Left Rim @ TL Post (Lower tenon)
    j_left_tl = cut_mortise_and_tenon_joint_on_face_aligned_timbers(
        arrangement=ButtJointTimberArrangement(
            receiving_timber=post_tl,
            butt_timber=left_rim,
            butt_timber_end=TimberEnd.TOP,
            front_face_on_butt_timber=TimberLongFace.BACK,
        ),
        tenon_width_relative_to_joint=cot_rim_tenon_height,
        tenon_height_relative_to_joint=cot_rim_tenon_thickness,
        tenon_length=cot_rim_tenon_length,
        mortise_depth=cot_rim_tenon_length,
        tenon_position=tenon_position_from_reference(post_tl, left_rim, TimberEnd.TOP, create_v2(cot_rim_tenon_height, cot_rim_tenon_thickness), other_axis_offset=offset_lower),
        peg_parameters=peg_params,
    )

    joints = {
        "front_bl": j_front_bl,
        "left_bl": j_left_bl,
        "front_br": j_front_br,
        "right_br": j_right_br,
        "back_tr": j_back_tr,
        "right_tr": j_right_tr,
        "back_tl": j_back_tl,
        "left_tl": j_left_tl,
    }

    cuts_by_path: dict[str, list[Cutting]] = {}
    accessories: list[Accessory] = []

    for j in joints.values():
        for cutting in j.cuttings.values():
            path = cutting.timber.ticket.path
            cuts_by_path.setdefault(path, []).append(cutting)
        accessories.extend(j.jointAccessories.values())

    return cuts_by_path, accessories, joints


def create_cot_lower_rafter() -> Timber:
    """
    Creates a 3.5" x 3.5" tilted lower rafter along the right wall matching the roof slope.
    The top of the lower rafter sits 2 3/4" below the top plates and overhangs 10" beyond the front plate.
    """
    timber_cs = cot_timber_cross_section
    x_end = cot_corner_offset_x + cot_width_x
    x_right_center = x_end - timber_cs / scalar(2)

    roof_slope = roof_slope_deg
    front_beam_top_z = compute_front_beam_height()
    lower_rafter_cs = cot_lower_rafter_cross_section
    lower_rafter_size = cot_lower_rafter_size
    overhang = cot_lower_rafter_overhang_front

    y_front_plate_face = cot_corner_offset_y - cot_length_y  # -75.5"
    y_start = y_front_plate_face - overhang                  # -85.5"
    y_end = cot_corner_offset_y                              # -0.5"
    y_span = y_end - y_start                                 # 85.0"
    rafter_length = y_span / cos(roof_slope)

    length_dir = create_v3(scalar(0), cos(roof_slope), sin(roof_slope))
    width_dir = create_v3(scalar(1), scalar(0), scalar(0))

    y_front_center = y_front_plate_face + timber_cs / scalar(2)
    drop_from_top_plate = cot_lower_rafter_drop_from_top_plate
    z_top_at_y_front = front_beam_top_z - drop_from_top_plate
    z_top_at_y_start = z_top_at_y_front - (y_front_center - y_start) * tan(roof_slope)

    bottom_pos = create_v3(
        x_right_center,
        y_start + (lower_rafter_cs / scalar(2)) * (-sin(roof_slope)),
        z_top_at_y_start - (lower_rafter_cs / scalar(2)) * cos(roof_slope),
    )

    return create_timber(
        length=rafter_length,
        size=lower_rafter_size,
        bottom_position=bottom_pos,
        length_direction=length_dir,
        width_direction=width_dir,
        ticket=TimberTicket(path="cot_lower_rafter_right", tags=(SliceTag("right_wall"), SliceTag("roof"), "rafter", "lower_rafter", "cot", "3.5x3.5"), reference_features=(REFERENCE_OUTER_UPPER_EDGE_BACK,)),
    )


def create_cot_stepped_girts() -> list[Timber]:
    """
    Creates two 3 3/8" square horizontal stepped girts along the right wall:
    - Front bay girt: 2" below where lower rafter meets front post, connecting post BR to door post.
    - Back bay girt: 2" below where lower rafter meets mid door post, connecting door post to upper back-right post.
    """
    timber_cs = cot_timber_cross_section
    x_end = cot_corner_offset_x + cot_width_x
    x_right_center = x_end - timber_cs / scalar(2)

    roof_slope = roof_slope_deg
    front_beam_top_z = compute_front_beam_height()
    lower_rafter_cs = cot_lower_rafter_cross_section
    drop_from_top_plate = cot_lower_rafter_drop_from_top_plate
    girt_drop = cot_stepped_girt_drop_from_rafter

    y_front_plate_face = cot_corner_offset_y - cot_length_y              # -75.5"
    y_front_center = y_front_plate_face + timber_cs / scalar(2)          # -73.8125"
    door_post_y_front = y_front_plate_face + timber_cs + cot_door_width  # -44.125"
    door_post_y_center = door_post_y_front + timber_cs / scalar(2)        # -42.4375"
    y_upper_back_center = -cot_upper_back_post_offset_y - timber_cs / scalar(2)  # -3.1875"

    # Underside of lower rafter at front post and door post
    z_top_at_y_front = front_beam_top_z - drop_from_top_plate
    z_rafter_bot_at_front = z_top_at_y_front - (lower_rafter_cs / cos(roof_slope))
    z_top_at_door = z_top_at_y_front + (door_post_y_center - y_front_center) * tan(roof_slope)
    z_rafter_bot_at_door = z_top_at_door - (lower_rafter_cs / cos(roof_slope))

    # 1. Front bay girt (2" below rafter at front post)
    girt_front_top_z = z_rafter_bot_at_front - girt_drop
    girt_front_z_center = girt_front_top_z - timber_cs / scalar(2)
    girt_front_start_y = y_front_plate_face + timber_cs
    girt_front_length = door_post_y_front - girt_front_start_y

    girt_front = create_axis_aligned_timber(
        bottom_position=create_v3(x_right_center, girt_front_start_y, girt_front_z_center),
        length=girt_front_length,
        size=cot_timber_size,
        length_direction=TimberFace.FRONT,
        width_direction=TimberFace.TOP,
        ticket=TimberTicket(path="cot_girt_right_front", tags=(SliceTag("right_wall"), "girt", "beam", "cot", "3_3_8x3_3_8"), reference_features=(REFERENCE_OUTER_UPPER_EDGE_FRONT,)),
    )

    # 2. Back bay girt (2" below rafter at door post)
    girt_back_top_z = z_rafter_bot_at_door - girt_drop
    girt_back_z_center = girt_back_top_z - timber_cs / scalar(2)
    girt_back_start_y = door_post_y_front + timber_cs
    girt_back_end_y = y_upper_back_center - timber_cs / scalar(2)
    girt_back_length = girt_back_end_y - girt_back_start_y

    girt_back = create_axis_aligned_timber(
        bottom_position=create_v3(x_right_center, girt_back_start_y, girt_back_z_center),
        length=girt_back_length,
        size=cot_timber_size,
        length_direction=TimberFace.FRONT,
        width_direction=TimberFace.TOP,
        ticket=TimberTicket(path="cot_girt_right_back", tags=(SliceTag("right_wall"), "girt", "beam", "cot", "3_3_8x3_3_8"), reference_features=(REFERENCE_OUTER_UPPER_EDGE_FRONT,)),
    )

    return [girt_front, girt_back]


def create_cot_upper_front_studs() -> list[Timber]:
    """
    Creates two 2" x 1" studs uniformly spaced between the BL post and BR post,
    running vertically from the front rail (Z = 54") up to the front top plate / roof beam.
    """
    timber_cs = cot_timber_cross_section
    x_start = cot_corner_offset_x
    x_end = x_start + cot_width_x
    y_start = cot_corner_offset_y - cot_length_y
    y_front_center = y_start + timber_cs / scalar(2)

    front_beam_top_z = compute_front_beam_height()
    front_beam_bottom_z = front_beam_top_z - timber_cs
    stud_length = front_beam_bottom_z - cot_rail_height

    left_post_right_face = x_start + timber_cs
    right_post_left_face = x_end - timber_cs
    bay_width = right_post_left_face - left_post_right_face
    spacing = bay_width / scalar(3)

    stud1_x = left_post_right_face + spacing
    stud2_x = left_post_right_face + spacing * scalar(2)

    stud1 = create_axis_aligned_timber(
        bottom_position=create_v3(stud1_x, y_front_center, cot_rail_height),
        length=stud_length,
        size=cot_upper_stud_size,
        length_direction=TimberFace.TOP,
        width_direction=TimberFace.RIGHT,
        ticket=TimberTicket(path="cot_stud_upper_front_1", tags=(SliceTag("front_wall"), "stud", "cot", "upper_stud", "2x1"), reference_features=REFERENCE_MID_VERTICAL),
    )

    stud2 = create_axis_aligned_timber(
        bottom_position=create_v3(stud2_x, y_front_center, cot_rail_height),
        length=stud_length,
        size=cot_upper_stud_size,
        length_direction=TimberFace.TOP,
        width_direction=TimberFace.RIGHT,
        ticket=TimberTicket(path="cot_stud_upper_front_2", tags=(SliceTag("front_wall"), "stud", "cot", "upper_stud", "2x1"), reference_features=REFERENCE_MID_VERTICAL),
    )

    return [stud1, stud2]


def cut_rail_and_post_joints(
    posts: list[Timber],
    rails_and_studs: list[Timber],
    roof_beams: list[Timber],
    rim_joists: list[Timber],
    lower_rafter: Timber,
    stepped_girts: list[Timber],
    upper_front_studs: list[Timber],
    floor_joists: list[Timber],
) -> tuple[dict[str, list[Cutting]], list[Accessory], dict[str, Joint]]:
    """
    Connects rails, posts, roof beams, lower rafter, stepped girts, upper front studs, floor joists, and rim joists:
    - Tenons are positioned from the receiving timber's reference feature: the tenon's face
      toward that reference sits 1" in from it (see tenon_position_from_reference). Where a
      member is thinner than the tenon allows, the tenon ends up barefaced on that side.
    - The upper front studs' tenons and the stacked tenons on post BR and the upper back-right
      post are centred instead.
    - The peg face named on the tenon is the cheek the peg hole passes through, so the peg
      enters the mortise from the opposite side. The beam joints below all name the post's
      south (-Y) face, so their peg heads sit on the front side of the cot.
    - Front rail to BL and BR posts: 3" x 1" tenons (with pegs).
    - Right rail to door post: 3" x 1" tenon, centered (with peg).
    - BL post top into front beam: 1.5" x 1" tenon, flush with the post's right face (with peg).
    - Post TR (bottom back-right post) top into right rail underside: 1.5" x 1" tenon, offset +9/16" along Y (with peg).
    - Upper back-right post bottom into right rail top: 1.5" x 1" tenon, offset -15/16" along Y (with peg).
    - TL post top into back beam: 1.5" x 1" tenon, centered (with peg from the front / south).
    - Door post bottom into right rim joist top: 1.5" x 1" tenon, centered (with peg).
    - Post BR top through lower rafter: 1.5" x 2" through tenon, ending level with the tenon into the front beam (no pegs).
    - Door post top into lower rafter: 1.5" x 1" tenon (no pegs).
    - Upper back-right post top through lower rafter: 1.5" x 2" through tenon, ending level with the tenon into the back beam (no pegs).
    - Post BR top into front beam: 1.5" x 1" tenon, 2.5" long, cut out of the tip of the through tenon (with peg from the front / south).
    - Upper back-right post top into back beam: 1.5" x 1" tenon, 2.5" long, cut out of the tip of the through tenon (with peg from the front / south).
    - Housing joint between front top plate (housed) and lower rafter (housing).
    - Housing joint between back top plate (housed) and lower rafter (housing).
    - Stepped girt front into BR post (with peg).
    - Stepped girt front into door post (with peg).
    - Stepped girt back into door post (with peg).
    - Stepped girt back into upper back-right post (with peg).
    - 2x Upper front studs into front rail and front beam: 1" deep mortise and tenon joints (no pegs).
    - Front mid stud bottom into front rim joist: 3" long x 1" thick tenon offset +15/16" along X to the right (with peg).
    - Front mid stud top into front rail: 3" long x 1" thick tenon centered (with peg).
    - Middle floor joist into front and back rim joists: 3" long x 1" thick tenon offset down -13/16" in Z (with pegs).
    - Left and right floor joists into front and back rim joists: 1.5" deep drop-in housed butt joints.
    """
    post_bl, post_br, post_tr, post_tl, upper_back_right_post = posts
    front_rail, front_mid_stud, door_post_right, right_rail = rails_and_studs
    back_beam, front_beam = roof_beams
    front_rim, right_rim, back_rim, left_rim = rim_joists
    girt_front, girt_back = stepped_girts
    stud1, stud2 = upper_front_studs
    joist_1, joist_2, joist_3 = floor_joists

    peg_params = SimplePegParameters(
        shape=PegShape.SQUARE,
        peg_positions=[(inches(3, 2), scalar(0))],
        size=cot_peg_size,
        depth=None,
        tenon_hole_offset=inches(1, 16),
    )

    # 1. Front Rail @ BR Post (3" wide x 1" thick tenon, centered, with peg)
    j_front_rail_br = cut_mortise_and_tenon_joint_on_face_aligned_timbers(
        arrangement=ButtJointTimberArrangement(
            receiving_timber=post_br,
            butt_timber=front_rail,
            butt_timber_end=TimberEnd.TOP,
            front_face_on_butt_timber=TimberLongFace.FRONT,
        ),
        tenon_width_relative_to_joint=cot_rail_tenon_width,
        tenon_height_relative_to_joint=cot_rim_tenon_thickness,
        tenon_length=cot_rim_tenon_length,
        mortise_depth=cot_rim_tenon_length,
        tenon_position=tenon_position_from_reference(post_br, front_rail, TimberEnd.TOP, create_v2(cot_rail_tenon_width, cot_rim_tenon_thickness)),
        peg_parameters=peg_params,
    )

    # 2. Right Rail @ Door Post (3" wide x 1" thick tenon, centered, with peg)
    j_right_rail_door = cut_mortise_and_tenon_joint_on_face_aligned_timbers(
        arrangement=ButtJointTimberArrangement(
            receiving_timber=door_post_right,
            butt_timber=right_rail,
            butt_timber_end=TimberEnd.BOTTOM,
            front_face_on_butt_timber=TimberLongFace.FRONT,
        ),
        tenon_width_relative_to_joint=cot_rail_tenon_width,
        tenon_height_relative_to_joint=cot_rim_tenon_thickness,
        tenon_length=cot_rim_tenon_length,
        mortise_depth=cot_rim_tenon_length,
        tenon_position=tenon_position_from_reference(door_post_right, right_rail, TimberEnd.BOTTOM, create_v2(cot_rail_tenon_width, cot_rim_tenon_thickness)),
        peg_parameters=peg_params,
    )

    # 3. Front Rail @ BL Post (3" wide x 1" thick tenon, with peg), mirroring the BR end
    j_front_rail_bl = cut_mortise_and_tenon_joint_on_face_aligned_timbers(
        arrangement=ButtJointTimberArrangement(
            receiving_timber=post_bl,
            butt_timber=front_rail,
            butt_timber_end=TimberEnd.BOTTOM,
            front_face_on_butt_timber=TimberLongFace.FRONT,
        ),
        tenon_width_relative_to_joint=cot_rail_tenon_width,
        tenon_height_relative_to_joint=cot_rim_tenon_thickness,
        tenon_length=cot_rim_tenon_length,
        mortise_depth=cot_rim_tenon_length,
        tenon_position=tenon_position_from_reference(post_bl, front_rail, TimberEnd.BOTTOM, create_v2(cot_rail_tenon_width, cot_rim_tenon_thickness)),
        peg_parameters=peg_params,
    )

    # 4. BL Post top into Front Beam (1.5" x 1" tenon, with peg from outside). The tenon is flush with the
    # post's right face, as far as it can be from the beam's left end, where the mortise could blow out.
    j_post_bl_beam = cut_mortise_and_tenon_joint_on_face_aligned_timbers(
        arrangement=ButtJointTimberArrangement(
            receiving_timber=front_beam,
            butt_timber=post_bl,
            butt_timber_end=TimberEnd.TOP,
            front_face_on_butt_timber=TimberLongFace.BACK,
        ),
        tenon_width_relative_to_joint=cot_rim_tenon_height,
        tenon_height_relative_to_joint=cot_rim_tenon_thickness,
        tenon_length=inches(5, 2),
        mortise_depth=inches(5, 2),
        tenon_position=tenon_position_from_reference(front_beam, post_bl, TimberEnd.TOP, create_v2(cot_rim_tenon_height, cot_rim_tenon_thickness),
            other_axis_offset=(cot_timber_cross_section - cot_rim_tenon_height) / scalar(2)),
        peg_parameters=peg_params,
    )

    # 5. Post TR (bottom back-right) top into bottom of Right Rail (1.5" x 1" tenon, offset +9/16" along Y, with peg from outside)
    j_post_tr_rail = cut_mortise_and_tenon_joint_on_face_aligned_timbers(
        arrangement=ButtJointTimberArrangement(
            receiving_timber=right_rail,
            butt_timber=post_tr,
            butt_timber_end=TimberEnd.TOP,
            front_face_on_butt_timber=TimberLongFace.LEFT,
        ),
        tenon_width_relative_to_joint=cot_rim_tenon_height,
        tenon_height_relative_to_joint=cot_rim_tenon_thickness,
        tenon_length=inches(5, 2),
        mortise_depth=inches(5, 2),
        tenon_position=tenon_position_from_reference(right_rail, post_tr, TimberEnd.TOP, create_v2(cot_rim_tenon_height, cot_rim_tenon_thickness), other_axis_offset=inches(9, 16)),
        peg_parameters=peg_params,
    )

    # 6. Upper Back-Right Post bottom into top of Right Rail (1.5" x 1" tenon, offset -15/16" along Y, with peg)
    j_upper_right_rail = cut_mortise_and_tenon_joint_on_face_aligned_timbers(
        arrangement=ButtJointTimberArrangement(
            receiving_timber=right_rail,
            butt_timber=upper_back_right_post,
            butt_timber_end=TimberEnd.BOTTOM,
            front_face_on_butt_timber=TimberLongFace.RIGHT,
        ),
        tenon_width_relative_to_joint=cot_rim_tenon_height,
        tenon_height_relative_to_joint=cot_rim_tenon_thickness,
        tenon_length=inches(5, 2),
        mortise_depth=inches(5, 2),
        tenon_position=tenon_position_from_reference(right_rail, upper_back_right_post, TimberEnd.BOTTOM, create_v2(cot_rim_tenon_height, cot_rim_tenon_thickness), other_axis_offset=-inches(15, 16)),
        peg_parameters=peg_params,
    )

    # 7. TL Post top into Back Beam (1.5" x 1" tenon, centered, with peg from the front / south)
    # Post TL is built rotated, so its local X (front to back) carries the 1" thickness and its
    # local Y (left to right) carries the 1 1/2" width, hence the order of the tenon size.
    j_post_tl_beam = cut_mortise_and_tenon_joint_on_face_aligned_timbers(
        arrangement=ButtJointTimberArrangement(
            receiving_timber=back_beam,
            butt_timber=post_tl,
            butt_timber_end=TimberEnd.TOP,
            front_face_on_butt_timber=TimberLongFace.RIGHT,
        ),
        tenon_width_relative_to_joint=cot_rim_tenon_height,
        tenon_height_relative_to_joint=cot_rim_tenon_thickness,
        tenon_length=inches(5, 2),
        mortise_depth=inches(5, 2),
        tenon_position=tenon_position_from_reference(back_beam, post_tl, TimberEnd.TOP, create_v2(cot_rim_tenon_thickness, cot_rim_tenon_height)),
        peg_parameters=peg_params,
    )

    # 8. Door Post bottom into Right Rim Joist top (1.5" x 1" tenon, centered, with peg from outside)
    j_door_post_rim = cut_mortise_and_tenon_joint_on_face_aligned_timbers(
        arrangement=ButtJointTimberArrangement(
            receiving_timber=right_rim,
            butt_timber=door_post_right,
            butt_timber_end=TimberEnd.BOTTOM,
            front_face_on_butt_timber=TimberLongFace.BACK,
        ),
        tenon_width_relative_to_joint=cot_rim_tenon_height,
        tenon_height_relative_to_joint=cot_rim_tenon_thickness,
        tenon_length=inches(5, 2),
        mortise_depth=inches(5, 2),
        tenon_position=tenon_position_from_reference(right_rim, door_post_right, TimberEnd.BOTTOM, create_v2(cot_rim_tenon_height, cot_rim_tenon_thickness)),
        peg_parameters=peg_params,
    )

    # Stacked tenons on post BR and the upper back-right post (see cot_stacked_* parameters)
    # stay centred on the post.
    post_br_rafter_tenon_length = stacked_through_tenon_length(post_br, lower_rafter, cot_stacked_plate_tenon_length)
    upper_back_rafter_tenon_length = stacked_through_tenon_length(upper_back_right_post, lower_rafter, cot_stacked_plate_tenon_length)

    # 9. Post BR top through Lower Rafter (1.5" x 2" through tenon, NO PEGS)
    j_post_br_rafter = cut_mortise_and_tenon_joint_on_face_aligned_timbers(
        arrangement=ButtJointTimberArrangement(
            receiving_timber=lower_rafter,
            butt_timber=post_br,
            butt_timber_end=TimberEnd.TOP,
            front_face_on_butt_timber=None,
        ),
        tenon_width_relative_to_joint=cot_stacked_through_tenon_width,
        tenon_height_relative_to_joint=cot_stacked_tenon_thickness,
        tenon_length=post_br_rafter_tenon_length,
        mortise_depth=post_br_rafter_tenon_length,
    )

    # 10. Door Post top into Lower Rafter (1.5" x 1" tenon, NO PEGS)
    j_door_post_rafter = cut_mortise_and_tenon_joint_on_face_aligned_timbers(
        arrangement=ButtJointTimberArrangement(
            receiving_timber=lower_rafter,
            butt_timber=door_post_right,
            butt_timber_end=TimberEnd.TOP,
            front_face_on_butt_timber=None,
        ),
        tenon_position=tenon_position_from_reference(lower_rafter, door_post_right, TimberEnd.TOP, create_v2(inches(3, 2), inches(1))),
        tenon_width_relative_to_joint=inches(3, 2),
        tenon_height_relative_to_joint=inches(1),
        tenon_length=inches(5, 2),
        mortise_depth=inches(5, 2),
    )

    # 11. Upper Back-Right Post top through Lower Rafter (1.5" x 2" through tenon, NO PEGS)
    j_upper_back_rafter = cut_mortise_and_tenon_joint_on_face_aligned_timbers(
        arrangement=ButtJointTimberArrangement(
            receiving_timber=lower_rafter,
            butt_timber=upper_back_right_post,
            butt_timber_end=TimberEnd.TOP,
            front_face_on_butt_timber=None,
        ),
        tenon_width_relative_to_joint=cot_stacked_through_tenon_width,
        tenon_height_relative_to_joint=cot_stacked_tenon_thickness,
        tenon_length=upper_back_rafter_tenon_length,
        mortise_depth=upper_back_rafter_tenon_length,
    )

    # 12. Post BR top into Front Beam (1.5" x 1" tenon cut out of the through tenon's tip, with peg from the front / south)
    j_post_br_beam = cut_mortise_and_tenon_joint_on_face_aligned_timbers(
        arrangement=ButtJointTimberArrangement(
            receiving_timber=front_beam,
            butt_timber=post_br,
            butt_timber_end=TimberEnd.TOP,
            front_face_on_butt_timber=TimberLongFace.LEFT,
        ),
        tenon_width_relative_to_joint=cot_stacked_tenon_thickness,
        tenon_height_relative_to_joint=cot_stacked_plate_tenon_width,
        tenon_length=cot_stacked_plate_tenon_length,
        mortise_depth=cot_stacked_plate_tenon_length,
        peg_parameters=peg_params,
    )

    # 13. Upper Back-Right Post top into Back Beam (1.5" x 1" tenon cut out of the through tenon's tip, with peg from the front / south)
    j_upper_back_beam = cut_mortise_and_tenon_joint_on_face_aligned_timbers(
        arrangement=ButtJointTimberArrangement(
            receiving_timber=back_beam,
            butt_timber=upper_back_right_post,
            butt_timber_end=TimberEnd.TOP,
            front_face_on_butt_timber=TimberLongFace.BACK,
        ),
        tenon_width_relative_to_joint=cot_stacked_tenon_thickness,
        tenon_height_relative_to_joint=cot_stacked_plate_tenon_width,
        tenon_length=cot_stacked_plate_tenon_length,
        mortise_depth=cot_stacked_plate_tenon_length,
        peg_parameters=peg_params,
    )

    # 14. Housing joints between Top Plates (housed) and Lower Rafter (housing)
    j_house_front = cut_plain_cross_lap_house_joint(
        CrossJointTimberArrangement(timber1=lower_rafter, timber2=front_beam)
    )
    j_house_back = cut_plain_cross_lap_house_joint(
        CrossJointTimberArrangement(timber1=lower_rafter, timber2=back_beam)
    )

    # 15. Stepped Girt Front @ Post BR (with peg)
    j_girt_front_br = cut_mortise_and_tenon_joint_on_face_aligned_timbers(
        arrangement=ButtJointTimberArrangement(
            receiving_timber=post_br,
            butt_timber=girt_front,
            butt_timber_end=TimberEnd.BOTTOM,
            front_face_on_butt_timber=TimberLongFace.FRONT,
        ),
        tenon_width_relative_to_joint=cot_rail_tenon_width,
        tenon_height_relative_to_joint=cot_rim_tenon_thickness,
        tenon_length=cot_rim_tenon_length,
        mortise_depth=cot_rim_tenon_length,
        tenon_position=tenon_position_from_reference(post_br, girt_front, TimberEnd.BOTTOM, create_v2(cot_rail_tenon_width, cot_rim_tenon_thickness)),
        peg_parameters=peg_params,
    )

    # 16. Stepped Girt Front @ Door Post (with peg)
    j_girt_front_door = cut_mortise_and_tenon_joint_on_face_aligned_timbers(
        arrangement=ButtJointTimberArrangement(
            receiving_timber=door_post_right,
            butt_timber=girt_front,
            butt_timber_end=TimberEnd.TOP,
            front_face_on_butt_timber=TimberLongFace.FRONT,
        ),
        tenon_width_relative_to_joint=cot_rail_tenon_width,
        tenon_height_relative_to_joint=cot_rim_tenon_thickness,
        tenon_length=cot_rim_tenon_length,
        mortise_depth=cot_rim_tenon_length,
        tenon_position=tenon_position_from_reference(door_post_right, girt_front, TimberEnd.TOP, create_v2(cot_rail_tenon_width, cot_rim_tenon_thickness)),
        peg_parameters=peg_params,
    )

    # 17. Stepped Girt Back @ Door Post (with peg)
    j_girt_back_door = cut_mortise_and_tenon_joint_on_face_aligned_timbers(
        arrangement=ButtJointTimberArrangement(
            receiving_timber=door_post_right,
            butt_timber=girt_back,
            butt_timber_end=TimberEnd.BOTTOM,
            front_face_on_butt_timber=TimberLongFace.FRONT,
        ),
        tenon_width_relative_to_joint=cot_rail_tenon_width,
        tenon_height_relative_to_joint=cot_rim_tenon_thickness,
        tenon_length=cot_rim_tenon_length,
        mortise_depth=cot_rim_tenon_length,
        tenon_position=tenon_position_from_reference(door_post_right, girt_back, TimberEnd.BOTTOM, create_v2(cot_rail_tenon_width, cot_rim_tenon_thickness)),
        peg_parameters=peg_params,
    )

    # 18. Stepped Girt Back @ Upper Back-Right Post (with peg)
    j_girt_back_tr = cut_mortise_and_tenon_joint_on_face_aligned_timbers(
        arrangement=ButtJointTimberArrangement(
            receiving_timber=upper_back_right_post,
            butt_timber=girt_back,
            butt_timber_end=TimberEnd.TOP,
            front_face_on_butt_timber=TimberLongFace.FRONT,
        ),
        tenon_width_relative_to_joint=cot_rail_tenon_width,
        tenon_height_relative_to_joint=cot_rim_tenon_thickness,
        tenon_length=cot_rim_tenon_length,
        mortise_depth=cot_rim_tenon_length,
        tenon_position=tenon_position_from_reference(upper_back_right_post, girt_back, TimberEnd.TOP, create_v2(cot_rail_tenon_width, cot_rim_tenon_thickness)),
        peg_parameters=peg_params,
    )

    # 19. Upper Front Stud 1 @ Front Rail (1" deep M&T, no pegs)
    j_stud1_rail = cut_mortise_and_tenon_joint_on_face_aligned_timbers(
        arrangement=ButtJointTimberArrangement(
            receiving_timber=front_rail,
            butt_timber=stud1,
            butt_timber_end=TimberEnd.BOTTOM,
            front_face_on_butt_timber=TimberLongFace.FRONT,
        ),
        tenon_width_relative_to_joint=cot_upper_stud_width_x,
        tenon_height_relative_to_joint=cot_upper_stud_thickness_y,
        tenon_length=cot_upper_stud_tenon_depth,
        mortise_depth=cot_upper_stud_tenon_depth,
    )

    # 20. Upper Front Stud 1 @ Front Beam (1" deep M&T, no pegs)
    j_stud1_beam = cut_mortise_and_tenon_joint_on_face_aligned_timbers(
        arrangement=ButtJointTimberArrangement(
            receiving_timber=front_beam,
            butt_timber=stud1,
            butt_timber_end=TimberEnd.TOP,
            front_face_on_butt_timber=TimberLongFace.FRONT,
        ),
        tenon_width_relative_to_joint=cot_upper_stud_width_x,
        tenon_height_relative_to_joint=cot_upper_stud_thickness_y,
        tenon_length=cot_upper_stud_tenon_depth,
        mortise_depth=cot_upper_stud_tenon_depth,
    )

    # 21. Upper Front Stud 2 @ Front Rail (1" deep M&T, no pegs)
    j_stud2_rail = cut_mortise_and_tenon_joint_on_face_aligned_timbers(
        arrangement=ButtJointTimberArrangement(
            receiving_timber=front_rail,
            butt_timber=stud2,
            butt_timber_end=TimberEnd.BOTTOM,
            front_face_on_butt_timber=TimberLongFace.FRONT,
        ),
        tenon_width_relative_to_joint=cot_upper_stud_width_x,
        tenon_height_relative_to_joint=cot_upper_stud_thickness_y,
        tenon_length=cot_upper_stud_tenon_depth,
        mortise_depth=cot_upper_stud_tenon_depth,
    )

    # 22. Upper Front Stud 2 @ Front Beam (1" deep M&T, no pegs)
    j_stud2_beam = cut_mortise_and_tenon_joint_on_face_aligned_timbers(
        arrangement=ButtJointTimberArrangement(
            receiving_timber=front_beam,
            butt_timber=stud2,
            butt_timber_end=TimberEnd.TOP,
            front_face_on_butt_timber=TimberLongFace.FRONT,
        ),
        tenon_width_relative_to_joint=cot_upper_stud_width_x,
        tenon_height_relative_to_joint=cot_upper_stud_thickness_y,
        tenon_length=cot_upper_stud_tenon_depth,
        mortise_depth=cot_upper_stud_tenon_depth,
    )

    # 23. Front Mid Stud bottom @ Front Rim (M&T with peg from outside, 3" tenon length, 1" thick, offset +15/16" in X to the right)
    j_stud_rim = cut_mortise_and_tenon_joint_on_face_aligned_timbers(
        arrangement=ButtJointTimberArrangement(
            receiving_timber=front_rim,
            butt_timber=front_mid_stud,
            butt_timber_end=TimberEnd.BOTTOM,
            front_face_on_butt_timber=TimberLongFace.BACK,
        ),
        tenon_width_relative_to_joint=inches(3, 2),
        tenon_height_relative_to_joint=inches(1),
        tenon_length=inches(3),
        mortise_depth=inches(3),
        tenon_position=tenon_position_from_reference(front_rim, front_mid_stud, TimberEnd.BOTTOM, create_v2(inches(3, 2), inches(1)), other_axis_offset=inches(15, 16)),
        peg_parameters=peg_params,
    )

    # 24. Front Mid Stud top @ Front Rail (M&T with peg from outside, 3" tenon length, 1" thick, centered)
    j_stud_rail = cut_mortise_and_tenon_joint_on_face_aligned_timbers(
        arrangement=ButtJointTimberArrangement(
            receiving_timber=front_rail,
            butt_timber=front_mid_stud,
            butt_timber_end=TimberEnd.TOP,
            front_face_on_butt_timber=TimberLongFace.BACK,
        ),
        tenon_width_relative_to_joint=inches(3, 2),
        tenon_height_relative_to_joint=inches(1),
        tenon_length=inches(3),
        mortise_depth=inches(3),
        tenon_position=tenon_position_from_reference(front_rail, front_mid_stud, TimberEnd.TOP, create_v2(inches(3, 2), inches(1))),
        peg_parameters=peg_params,
    )

    # 25. Middle Floor Joist @ Front Rim (M&T with peg, 3" tenon length, 1" thick, offset -13/16" in Z)
    j_joist_mid_front = cut_mortise_and_tenon_joint_on_face_aligned_timbers(
        arrangement=ButtJointTimberArrangement(
            receiving_timber=front_rim,
            butt_timber=joist_2,
            butt_timber_end=TimberEnd.BOTTOM,
            front_face_on_butt_timber=TimberLongFace.LEFT,
        ),
        tenon_width_relative_to_joint=inches(3, 2),
        tenon_height_relative_to_joint=inches(1),
        tenon_length=inches(3),
        mortise_depth=inches(3),
        tenon_position=tenon_position_from_reference(front_rim, joist_2, TimberEnd.BOTTOM, create_v2(inches(3, 2), inches(1)), other_axis_offset=-inches(13, 16)),
        peg_parameters=peg_params,
    )

    # 26. Middle Floor Joist @ Back Rim (M&T with peg, 3" tenon length, 1" thick, offset -13/16" in Z)
    j_joist_mid_back = cut_mortise_and_tenon_joint_on_face_aligned_timbers(
        arrangement=ButtJointTimberArrangement(
            receiving_timber=back_rim,
            butt_timber=joist_2,
            butt_timber_end=TimberEnd.TOP,
            front_face_on_butt_timber=TimberLongFace.LEFT,
        ),
        tenon_width_relative_to_joint=inches(3, 2),
        tenon_height_relative_to_joint=inches(1),
        tenon_length=inches(3),
        mortise_depth=inches(3),
        tenon_position=tenon_position_from_reference(back_rim, joist_2, TimberEnd.TOP, create_v2(inches(3, 2), inches(1)), other_axis_offset=-inches(13, 16)),
        peg_parameters=peg_params,
    )

    # 27. Left Floor Joist @ Front Rim (Drop-in housed butt joint)
    j_joist_1_front = cut_dropin_housed_butt_joint_on_face_aligned_timbers(
        arrangement=ButtJointTimberArrangement(
            receiving_timber=front_rim,
            butt_timber=joist_1,
            butt_timber_end=TimberEnd.BOTTOM,
            front_face_on_butt_timber=TimberLongFace.RIGHT,  # the top: the joist drops in from above
        ),
        receiving_timber_shoulder_inset=scalar(0),
        housing_length=inches(3, 2),
        housing_width=cot_timber_cross_section,
        housing_depth=inches(3, 2),
    )

    # 28. Left Floor Joist @ Back Rim (Drop-in housed butt joint)
    j_joist_1_back = cut_dropin_housed_butt_joint_on_face_aligned_timbers(
        arrangement=ButtJointTimberArrangement(
            receiving_timber=back_rim,
            butt_timber=joist_1,
            butt_timber_end=TimberEnd.TOP,
            front_face_on_butt_timber=TimberLongFace.RIGHT,  # the top: the joist drops in from above
        ),
        receiving_timber_shoulder_inset=scalar(0),
        housing_length=inches(3, 2),
        housing_width=cot_timber_cross_section,
        housing_depth=inches(3, 2),
    )

    # 29. Right Floor Joist @ Front Rim (Drop-in housed butt joint)
    j_joist_3_front = cut_dropin_housed_butt_joint_on_face_aligned_timbers(
        arrangement=ButtJointTimberArrangement(
            receiving_timber=front_rim,
            butt_timber=joist_3,
            butt_timber_end=TimberEnd.BOTTOM,
            front_face_on_butt_timber=TimberLongFace.RIGHT,  # the top: the joist drops in from above
        ),
        receiving_timber_shoulder_inset=scalar(0),
        housing_length=inches(3, 2),
        housing_width=cot_timber_cross_section,
        housing_depth=inches(3, 2),
    )

    # 30. Right Floor Joist @ Back Rim (Drop-in housed butt joint)
    j_joist_3_back = cut_dropin_housed_butt_joint_on_face_aligned_timbers(
        arrangement=ButtJointTimberArrangement(
            receiving_timber=back_rim,
            butt_timber=joist_3,
            butt_timber_end=TimberEnd.TOP,
            front_face_on_butt_timber=TimberLongFace.RIGHT,  # the top: the joist drops in from above
        ),
        receiving_timber_shoulder_inset=scalar(0),
        housing_length=inches(3, 2),
        housing_width=cot_timber_cross_section,
        housing_depth=inches(3, 2),
    )

    joints = {
        "front_rail_br": j_front_rail_br,
        "right_rail_door": j_right_rail_door,
        "front_rail_bl": j_front_rail_bl,
        "post_bl_beam": j_post_bl_beam,
        "post_tr_rail": j_post_tr_rail,
        "upper_right_rail": j_upper_right_rail,
        "post_tl_beam": j_post_tl_beam,
        "door_post_rim": j_door_post_rim,
        "post_br_rafter": j_post_br_rafter,
        "door_post_rafter": j_door_post_rafter,
        "upper_back_rafter": j_upper_back_rafter,
        "post_br_beam": j_post_br_beam,
        "upper_back_beam": j_upper_back_beam,
        "house_front": j_house_front,
        "house_back": j_house_back,
        "girt_front_br": j_girt_front_br,
        "girt_front_door": j_girt_front_door,
        "girt_back_door": j_girt_back_door,
        "girt_back_tr": j_girt_back_tr,
        "stud1_rail": j_stud1_rail,
        "stud1_beam": j_stud1_beam,
        "stud2_rail": j_stud2_rail,
        "stud2_beam": j_stud2_beam,
        "stud_rim": j_stud_rim,
        "stud_rail": j_stud_rail,
        "joist_mid_front": j_joist_mid_front,
        "joist_mid_back": j_joist_mid_back,
        "joist_1_front": j_joist_1_front,
        "joist_1_back": j_joist_1_back,
        "joist_3_front": j_joist_3_front,
        "joist_3_back": j_joist_3_back,
    }

    cuts_by_path: dict[str, list[Cutting]] = {}
    accessories: list[Accessory] = []

    for j in joints.values():
        for cutting in j.cuttings.values():
            if cutting.negative_csg is not None:
                path = cutting.timber.ticket.path
                cuts_by_path.setdefault(path, []).append(cutting)
        accessories.extend(j.jointAccessories.values())

    return cuts_by_path, accessories, joints


def create_cot_rafters() -> list[Timber]:
    """
    Creates 7 evenly spaced rafters (1.5" wide x 2.5" tall in Z) across the front and back plates,
    recessed 0.25" into the plates (lifted 1/2" higher than 0.75") and extending 14" beyond the front plate.
    The first starts 2" in from the plates' left end.
    """
    roof_slope = roof_slope_deg
    front_beam_top_z = compute_front_beam_height()
    recess = cot_rafter_recess
    front_overhang = cot_rafter_overhang_front

    y_front_center = cot_corner_offset_y - cot_length_y + cot_timber_cross_section / scalar(2)
    y_front_plate_face = cot_corner_offset_y - cot_length_y  # -75.5"
    y_start = y_front_plate_face - front_overhang            # -89.5"
    y_end = cot_corner_offset_y                              # -0.5"
    y_span = y_end - y_start                                 # 89.0"
    rafter_length = y_span / cos(roof_slope)

    length_dir = create_v3(scalar(0), cos(roof_slope), sin(roof_slope))
    width_dir = create_v3(scalar(1), scalar(0), scalar(0))
    rafter_size = create_v2(cot_rafter_width_x, cot_rafter_height_z)

    z_bot_at_y_front = front_beam_top_z - recess
    z_bot_at_y_start = z_bot_at_y_front - (y_front_center - y_start) * tan(roof_slope)

    # First rafter centered at X = 3.25" (2" in from the X = 0.5" left end),
    # Last rafter centered at X = 75.75" (flush with X = 76.5" right end)
    x_start = cot_corner_offset_x + cot_rafter_inset_left + cot_rafter_width_x / scalar(2)
    x_end = cot_corner_offset_x + cot_width_x + beam_stickout_right - cot_rafter_width_x / scalar(2)
    x_span = x_end - x_start

    rafters = []
    for i in range(cot_num_rafters):
        x_pos = x_start + (x_span / scalar(cot_num_rafters - 1)) * scalar(i)
        bottom_pos_center = create_v3(
            x_pos,
            y_start + (cot_rafter_height_z / scalar(2)) * (-sin(roof_slope)),
            z_bot_at_y_start + (cot_rafter_height_z / scalar(2)) * (cos(roof_slope)),
        )
        rafter = create_timber(
            length=rafter_length,
            size=rafter_size,
            bottom_position=bottom_pos_center,
            length_direction=length_dir,
            width_direction=width_dir,
            ticket=TimberTicket(path=f"cot_rafter_{i}", tags=(SliceTag("roof"), "rafter", "roof", "cot"), reference_features=REFERENCE_RAFTER),
        )
        rafters.append(rafter)

    return rafters


def cut_rafter_housing_joints(
    roof_beams: list[Timber],
    rafters: list[Timber],
) -> tuple[dict[str, list[Cutting]], dict[str, Joint]]:
    """
    Cuts recessed housing notches (0.25" deep) in the front and back roof plates for the 7 rafters.
    """
    back_beam, front_beam = roof_beams
    j_front_housing = cut_free_house_joint(housing_timber=front_beam, housed_timbers=rafters)
    j_back_housing = cut_free_house_joint(housing_timber=back_beam, housed_timbers=rafters)

    return {
        front_beam.ticket.path: [j_front_housing.cuttings["housing_timber"]],
        back_beam.ticket.path: [j_back_housing.cuttings["housing_timber"]],
    }, {"rafters_front": j_front_housing, "rafters_back": j_back_housing}


def create_cot_floor_joists() -> list[Timber]:
    """
    Creates 3 evenly spaced 3 3/8" square floor joists running between the inside faces of
    the front and back rim joists at 18" floor height.
    Middle joist (joist 2) aligns with the front center stud at X = 36.5".
    """
    timber_cs = cot_timber_cross_section
    z_center = cot_floor_height - timber_cs / scalar(2)

    x_start = cot_corner_offset_x
    x_length = cot_width_x
    y_start = cot_corner_offset_y - cot_length_y
    y_front_inner = y_start + timber_cs
    y_end = cot_corner_offset_y
    y_back_inner = y_end - timber_cs
    y_length = y_back_inner - y_front_inner

    spacing = x_length / scalar(cot_num_floor_joists + 1)

    joists = []
    for i in range(1, cot_num_floor_joists + 1):
        x_pos = x_start + spacing * scalar(i)
        joist = create_axis_aligned_timber(
            bottom_position=create_v3(x_pos, y_front_inner, z_center),
            length=y_length,
            size=cot_timber_size,
            length_direction=TimberFace.FRONT,
            width_direction=TimberFace.TOP,
            ticket=TimberTicket(
                path=f"cot_floor_joist_{i}",
                tags=(SliceTag("floor"), "floor_joist", "floor", "cot", "3_3_8x3_3_8"),
                # All three floor joists are the inner horizontal members of the floor, so
                # each is measured from its vertical centre plane and its top face.
                reference_features=REFERENCE_INNER_JOIST,
            ),
        )
        joists.append(joist)

    return joists


def create_cot_floor_boards() -> list[Timber]:
    """
    Fills the spaces between floor joists and rim joists with floor boards:
    - Boards are flush with the inside face of the front and back rim joists.
    - Boards extend 1/2" into bounding joists and rim joists.
    - Board widths are dynamically sized between 3" and 6" (preferring wider).
    - Dynamically adapts to any number of floor joists or timber sizes.
    """
    timber_cs = cot_timber_cross_section
    x_start = cot_corner_offset_x
    x_length = cot_width_x
    x_end = x_start + x_length

    y_start = cot_corner_offset_y - cot_length_y
    y_end = cot_corner_offset_y
    y_front_inner = y_start + timber_cs
    y_back_inner = y_end - timber_cs
    total_y_length = y_back_inner - y_front_inner

    max_board_width = cot_board_max_width
    board_thickness = cot_board_thickness
    joist_penetration = cot_board_joist_penetration

    num_boards_y = math.ceil(float(total_y_length) / float(max_board_width))
    board_width_y = total_y_length / scalar(num_boards_y)

    left_rim_inner_x = x_start + timber_cs
    right_rim_inner_x = x_end - timber_cs
    num_joists = cot_num_floor_joists
    spacing = x_length / scalar(num_joists + 1)

    bay_x_ranges = []
    for i in range(num_joists + 1):
        if i == 0:
            bay_left = left_rim_inner_x
        else:
            joist_center_left = x_start + spacing * scalar(i)
            bay_left = joist_center_left + timber_cs / scalar(2)

        if i == num_joists:
            bay_right = right_rim_inner_x
        else:
            joist_center_right = x_start + spacing * scalar(i + 1)
            bay_right = joist_center_right - timber_cs / scalar(2)

        bay_x_ranges.append((bay_left, bay_right))

    floor_boards = []
    z_top = cot_floor_height
    z_mid = z_top - board_thickness / scalar(2)

    for bay_idx, (b_left, b_right) in enumerate(bay_x_ranges):
        x_span_length = (b_right - b_left) + scalar(2) * joist_penetration
        x_pos_start = b_left - joist_penetration

        for j in range(num_boards_y):
            y_bot = y_front_inner + board_width_y * scalar(j)
            y_mid = y_bot + board_width_y / scalar(2)

            board = create_axis_aligned_timber(
                bottom_position=create_v3(x_pos_start, y_mid, z_mid),
                length=x_span_length,
                size=create_v2(board_thickness, board_width_y),
                length_direction=TimberFace.RIGHT,
                width_direction=TimberFace.TOP,
                ticket=TimberTicket(path=f"cot_floor_board_bay_{bay_idx}_{j}", tags=("floor_board", "floor", "cot"), reference_features=(REFERENCE_FLOOR_BOARD_EDGE,)),
            )
            floor_boards.append(board)

    return floor_boards


def create_cot_rails_and_studs() -> list[Timber]:
    """
    Creates front rail, front middle stud, right door post, and right rail.
    - Front rail: 3 3/8" square, top at 54", spans between front posts
    - Front mid stud: 3 3/8" square, right in the middle (X = 36.5"), connecting rim joist to rail
    - Right door post: 3 3/8" square, starts on top of right rim joist (Z = 18") and stops at right side tie beam underside
    - Right rail: 3 3/8" square, top at 54", connecting door post to back-right post
    """
    timber_cs = cot_timber_cross_section
    x_start = cot_corner_offset_x                                        # 0.5"
    x_length = cot_width_x                                               # 64"
    x_end = x_start + x_length                                           # 64.5"
    x_center = x_start + x_length / scalar(2)                            # 32.5"
    x_right_center = x_end - timber_cs / scalar(2)                       # 62.8125"

    y_start = cot_corner_offset_y - cot_length_y                         # -75.5"
    y_length = cot_length_y                                              # 75"
    y_end = cot_corner_offset_y                                          # -0.5"
    y_front_center = y_start + timber_cs / scalar(2)                     # -73.8125"

    z_center_rail = cot_rail_height - timber_cs / scalar(2)

    # 1. Front Rail
    front_rail = create_axis_aligned_timber(
        bottom_position=create_v3(x_start, y_front_center, z_center_rail),
        length=x_length,
        size=cot_timber_size,
        length_direction=TimberFace.RIGHT,
        width_direction=TimberFace.TOP,
        ticket=TimberTicket(path="cot_rail_front", tags=(SliceTag("front_wall"), "rail", "cot", "3_3_8x3_3_8"), reference_features=(REFERENCE_OUTER_UPPER_EDGE_FRONT,)),
    )

    # 2. Middle Stud connecting front rail to front rim joist
    stud_bottom_z = cot_floor_height                                     # 18"
    stud_length = (cot_rail_height - timber_cs) - cot_floor_height       # 32 5/8"

    front_mid_stud = create_axis_aligned_timber(
        bottom_position=create_v3(x_center, y_front_center, stud_bottom_z),
        length=stud_length,
        size=cot_timber_size,
        length_direction=TimberFace.TOP,
        width_direction=TimberFace.RIGHT,
        ticket=TimberTicket(path="cot_stud_front_mid", tags=(SliceTag("front_wall"), "stud", "cot", "3_3_8x3_3_8"), reference_features=REFERENCE_MID_VERTICAL),
    )

    # 3. Right Door Post (space between front-right post and door post is door_width = 28")
    # Starts on top of right rim joist (Z = 18") and extends up to the underside of the lower rafter
    door_post_y_front = y_start + timber_cs + cot_door_width             # -44.125"
    door_post_y_center = door_post_y_front + timber_cs / scalar(2)       # -42.4375"

    roof_slope = roof_slope_deg
    front_beam_top_z = compute_front_beam_height()
    lower_rafter_cs = cot_lower_rafter_cross_section
    drop_from_top_plate = cot_lower_rafter_drop_from_top_plate
    z_top_at_y_front = front_beam_top_z - drop_from_top_plate
    z_top_at_door = z_top_at_y_front + (door_post_y_center - y_front_center) * tan(roof_slope)
    z_rafter_bot_at_door = z_top_at_door - (lower_rafter_cs / cos(roof_slope))
    door_post_length = z_rafter_bot_at_door - cot_floor_height

    door_post_right = create_axis_aligned_timber(
        bottom_position=create_v3(x_right_center, door_post_y_center, cot_floor_height),
        length=door_post_length,
        size=cot_timber_size,
        length_direction=TimberFace.TOP,
        width_direction=TimberFace.FRONT,
        ticket=TimberTicket(path="cot_post_door_right", tags=(SliceTag("right_wall"), "post", "cot", "door_post", "3_3_8x3_3_8"), reference_features=REFERENCE_MID_VERTICAL),
    )

    # 4. Right Rail connecting door post to back-right post (top at 54")
    rail_right_start_y = door_post_y_front
    rail_right_length = y_end - rail_right_start_y

    right_rail = create_axis_aligned_timber(
        bottom_position=create_v3(x_right_center, rail_right_start_y, z_center_rail),
        length=rail_right_length,
        size=cot_timber_size,
        length_direction=TimberFace.FRONT,
        width_direction=TimberFace.TOP,
        ticket=TimberTicket(path="cot_rail_right", tags=(SliceTag("right_wall"), SliceTag("back_wall"), "rail", "cot", "3_3_8x3_3_8"), reference_features=(REFERENCE_OUTER_UPPER_EDGE_FRONT,)),
    )

    return [front_rail, front_mid_stud, door_post_right, right_rail]


def fill_bay_with_horizontal_boards(
    start_along_span: Numeric,
    end_along_span: Numeric,
    span_direction: TimberFace,
    fixed_coordinate: Numeric,
    bottom_z: Numeric,
    top_z: Numeric,
    penetration_posts: Numeric = cot_board_post_penetration,
    penetration_rail: Numeric = cot_board_rail_penetration,
    penetration_rim: Numeric = cot_board_rim_penetration,
    board_thickness: Numeric = cot_board_thickness,
    max_board_width: Numeric = cot_board_max_width,
    bay_label: str = "bay",
) -> list[Timber]:
    """
    Helper function to fill a rectangular wall bay formed by posts, a rim joist below,
    and a rail above with horizontal wall boards.
    - Boards extend into bounding posts by `penetration_posts` (3/8") on each end.
    - Top board extends into the rail underside by `penetration_rail` (3/8").
    - Bottom board rests on the rim joist top face (`penetration_rim` = 0").
    - Calculates the number of boards to prefer wider boards (up to `max_board_width` = 6"),
      distributing the total height evenly so boards fit perfectly as flat wall boards.
    """
    total_height = (top_z + penetration_rail) - (bottom_z - penetration_rim)
    num_boards = math.ceil(float(total_height) / float(max_board_width))
    board_width = total_height / scalar(num_boards)

    span_length = (end_along_span - start_along_span) + scalar(2) * penetration_posts
    start_pos = start_along_span - penetration_posts

    boards = []
    for i in range(num_boards):
        z_bot = (bottom_z - penetration_rim) + board_width * scalar(i)
        z_mid = z_bot + board_width / scalar(2)

        if span_direction == TimberFace.RIGHT:
            bot_pos = create_v3(start_pos, fixed_coordinate, z_mid)
            length_dir = TimberFace.RIGHT
            width_dir = TimberFace.TOP
        else:
            bot_pos = create_v3(fixed_coordinate, start_pos, z_mid)
            length_dir = TimberFace.FRONT
            width_dir = TimberFace.TOP

        board = create_axis_aligned_timber(
            bottom_position=bot_pos,
            length=span_length,
            size=create_v2(board_width, board_thickness),
            length_direction=length_dir,
            width_direction=width_dir,
            ticket=TimberTicket(path=f"{bay_label}_board_{i}", tags=("board", "infill", "cot"), reference_features=(REFERENCE_WALL_BOARD_EDGE,)),
        )
        boards.append(board)

    return boards


def create_cot_infill_boards() -> list[Timber]:
    """
    Creates horizontal infill boards for all walled bays:
    1. Front-Left Bay: between BL post and center stud
    2. Front-Right Bay: between center stud and BR post
    3. Right-Back Bay: between door post and TR post
    """
    timber_cs = cot_timber_cross_section
    x_start = cot_corner_offset_x
    x_length = cot_width_x
    x_end = x_start + x_length
    x_mid = x_start + x_length / scalar(2)

    y_start = cot_corner_offset_y - cot_length_y
    y_end = cot_corner_offset_y
    y_front_center = y_start + timber_cs / scalar(2)
    x_right_center = x_end - timber_cs / scalar(2)

    bottom_z = cot_floor_height
    top_z = cot_rail_height - timber_cs

    # 1. Front-Left Bay
    post_bl_inner_x = x_start + timber_cs
    stud_left_x = x_mid - timber_cs / scalar(2)
    front_left_boards = fill_bay_with_horizontal_boards(
        start_along_span=post_bl_inner_x,
        end_along_span=stud_left_x,
        span_direction=TimberFace.RIGHT,
        fixed_coordinate=y_front_center,
        bottom_z=bottom_z,
        top_z=top_z,
        bay_label="bay_fl",
    )

    # 2. Front-Right Bay
    stud_right_x = x_mid + timber_cs / scalar(2)
    post_br_inner_x = x_end - timber_cs
    front_right_boards = fill_bay_with_horizontal_boards(
        start_along_span=stud_right_x,
        end_along_span=post_br_inner_x,
        span_direction=TimberFace.RIGHT,
        fixed_coordinate=y_front_center,
        bottom_z=bottom_z,
        top_z=top_z,
        bay_label="bay_fr",
    )

    # 3. Right-Back Bay
    door_post_y_back = y_start + timber_cs + cot_door_width + timber_cs
    post_tr_y_front = y_end - timber_cs
    right_back_boards = fill_bay_with_horizontal_boards(
        start_along_span=door_post_y_back,
        end_along_span=post_tr_y_front,
        span_direction=TimberFace.FRONT,
        fixed_coordinate=x_right_center,
        bottom_z=bottom_z,
        top_z=top_z,
        bay_label="bay_rb",
    )

    return front_left_boards + front_right_boards + right_back_boards


def create_cot_roof_beams() -> list[Timber]:
    """
    Creates upper roof support beams across the cot:
    - Back beam: top at back_beam_height (9' 6" / 114"), reaching inside corner to the left (X = 0.5")
      and sticks out 6" past the right posts (X = 78.5").
    - Front beam: over front posts, lowered based on the roof pitch:
      delta_z = delta_y * tan(roof_pitch) so a roof placed over both beams matches the roof pitch.
    """
    timber_cs = cot_timber_cross_section
    x_start = cot_corner_offset_x                                        # 0.5"
    x_length = cot_width_x                                               # 64"
    beam_length = x_length + beam_stickout_right                         # 76"

    y_start = cot_corner_offset_y - cot_length_y                         # -75.5"
    y_end = cot_corner_offset_y                                          # -0.5"

    y_back_center = y_end - timber_cs / scalar(2)                        # -2.1875"
    y_front_center = y_start + timber_cs / scalar(2)                     # -73.8125"

    front_beam_height = compute_front_beam_height()                      # ~93.536"

    z_center_back_beam = back_beam_height - timber_cs / scalar(2)
    z_center_front_beam = front_beam_height - timber_cs / scalar(2)

    # 1. Back Beam
    back_beam = create_axis_aligned_timber(
        bottom_position=create_v3(x_start, y_back_center, z_center_back_beam),
        length=beam_length,
        size=cot_timber_size,
        length_direction=TimberFace.RIGHT,
        width_direction=TimberFace.TOP,
        ticket=TimberTicket(path="cot_beam_back", tags=(SliceTag("back_wall"), SliceTag("roof"), "beam", "cot", "3_3_8x3_3_8"), reference_features=(REFERENCE_OUTER_UPPER_EDGE_BACK,)),
    )

    # 2. Front Beam
    front_beam = create_axis_aligned_timber(
        bottom_position=create_v3(x_start, y_front_center, z_center_front_beam),
        length=beam_length,
        size=cot_timber_size,
        length_direction=TimberFace.RIGHT,
        width_direction=TimberFace.TOP,
        ticket=TimberTicket(path="cot_beam_front", tags=(SliceTag("front_wall"), SliceTag("roof"), "beam", "cot", "3_3_8x3_3_8"), reference_features=(REFERENCE_OUTER_UPPER_EDGE_FRONT,)),
    )

    return [back_beam, front_beam]


# ============================================================================
# DRAWINGS
# ============================================================================
# An overview of the frame, a sheet per slice (each wall, the floor, the roof: the timbers tagged
# with its SliceTag), a sheet per distinct piece and one per distinct board. Every dimension is
# placed by hand: Beside(side, lane) puts it on that side of the work, lane 1 nearest.
#
# A piece's sheet shows the long faces its cuts open on, at least one each way across it, and is
# dimensioned from its cuts' own features (read_piece, face_view):
# - along the piece, below: a ladder from the bottom shoulder (or end) to each cut's near wall;
# - above: each cut's length wall to wall and each tenon's from its shoulder, then the top
#   shoulders and the whole piece;
# - across the piece, at the nearer end: from the reference face to a cut's near wall, then wall to
#   wall; a blind cut's depth from the face it opens on;
# - a peg hole from its centre to its mortise's wall or its tenon's shoulder, and one hole's size.

F = TimberFace
BELOW, ABOVE, LEFT, RIGHT = DimensionSide.BELOW, DimensionSide.ABOVE, DimensionSide.LEFT, DimensionSide.RIGHT
ANGLE = MeasurementKind(MeasurementOperation.ANGLE, MeasurementSpace.PROJECTED)

#: Imperial scales, largest first: 6" = 1', 3" = 1', 1 1/2" = 1', 1" = 1', 3/4" = 1', 1/2" = 1'.
SCALES = (1 / 2, 1 / 4, 1 / 8, 1 / 12, 1 / 16, 1 / 24)

#: Each long face by (axis, sign) in a timber's own space: x and y cross the timber, z runs along it.
_FACES = {(0, 1): F.RIGHT, (0, -1): F.LEFT, (1, 1): F.FRONT, (1, -1): F.BACK}
_AXIS = {face: axis for (axis, _), face in _FACES.items()}
_SIGN = {face: sign for (_, sign), face in _FACES.items()}

#: Shorter than this is no dimension.
_NOTHING = 1e-5


def scale_to_fit(timber: Timber, room: float = 0.25) -> float:
    """Return the largest scale that draws `timber`'s length within `room` metres of sheet."""
    return next((s for s in SCALES if float(timber.length) * s <= room), SCALES[-1])


def _dot(a, b) -> float:
    return sum(x * y for x, y in zip(a, b))


@dataclass(frozen=True)
class CutPlane:
    """A flat feature of a piece, in the piece's own space."""

    handle: object
    point: tuple
    #: Unit length.
    normal: tuple

    @property
    def axis(self) -> int:
        """Return the axis its normal lies nearest: 0 and 1 across the piece, 2 along it."""
        return max(range(3), key=lambda i: abs(self.normal[i]))

    @property
    def square(self) -> bool:
        """Return whether it is square to its axis, rather than at a slope."""
        return abs(self.normal[self.axis]) > 0.9999

    def at(self, through=(0.0, 0.0, 0.0)) -> float:
        """Return where it crosses the line along its axis through the point `through`."""
        axis = self.axis
        return through[axis] + (_dot(self.normal, self.point) - _dot(self.normal, through)) / self.normal[axis]


@dataclass
class PieceCut:
    """One cut of a piece: a "pocket" (a mortise, housing or lap), a "tenon", a "peg" hole or a "shoulder"."""

    kind: str
    #: Its walls, less any that lie in the piece's own faces or ends.
    planes: list = field(default_factory=list)
    #: A peg hole's two centre planes.
    centres: list = field(default_factory=list)
    #: A peg hole's mortise or tenon; a tenon's shoulder.
    parent: Optional["PieceCut"] = None

    @property
    def station(self) -> float:
        """Return about where it is along the piece."""
        points = [plane.point[2] for plane in self.planes + self.centres]
        return sum(points) / len(points)


@dataclass
class Piece:
    """A timber as cut, read for drawing: its cuts, its ends and what it is measured from."""

    cut: CutTimber
    cuts: list
    #: Every shoulder plane.
    shoulders: list
    bottom: CutPlane
    top: CutPlane
    #: Where the ladder along the piece starts: the bottom shoulder, else the bottom end.
    datum: CutPlane
    #: The long faces the piece's reference features rest on.
    references: set

    @property
    def timber(self) -> Timber:
        return self.cut.timber

    @property
    def middle(self) -> float:
        return (self.bottom.at() + self.top.at()) / 2

    def on(self, face: TimberFace) -> tuple:
        """Return the point at the middle of long face `face`, at the timber's origin along it."""
        point = [0.0, 0.0, 0.0]
        point[_AXIS[face]] = _SIGN[face] * float(self.timber.size[_AXIS[face]]) / 2
        return tuple(point)

    def reference(self, axis: int, near: float = 1.0) -> TimberFace:
        """Return the face across `axis` to measure from: the reference face, else the one on `near`'s side."""
        for face in (_FACES[(axis, 1)], _FACES[(axis, -1)]):
            if face in self.references:
                return face
        return _FACES[(axis, 1 if near >= 0 else -1)]

    def bore(self, cut: PieceCut) -> tuple:
        """Return (axis, face): the axis a pocket or peg hole runs in along, and the face a blind
        pocket opens on. Each is None where it can't be told."""
        if cut.kind == "peg":
            return ({0, 1, 2} - {centre.axis for centre in cut.centres}).pop(), None
        across = {axis: [plane for plane in cut.planes if plane.axis == axis] for axis in (0, 1)}
        for axis in (0, 1):
            if len(across[axis]) == 1:  # its floor: it opens on the face the floor looks away from
                return axis, _FACES[(axis, -1 if across[axis][0].normal[axis] > 0 else 1)]
        for axis in (0, 1):
            if not across[axis] and across[1 - axis]:
                return axis, None
        return None, None

    def faces_to_show(self) -> list:
        """Return the long faces to draw: each one a pocket opens on, and at least one across each
        axis; the one with the most pockets first."""
        opened = [face for cut in self.cuts if cut.kind == "pocket" for face in [self.bore(cut)[1]] if face]
        faces = sorted(set(opened), key=lambda face: (-opened.count(face), face.name))
        for axis in (0, 1):
            if not any(_AXIS[face] == axis for face in faces):
                faces.append(self.reference(axis))
        return faces


def read_piece(frame: Frame, timber: Timber) -> Piece:
    """Return `timber` as cut in `frame`, read for drawing."""
    cut = frame.cut_timber_of(timber)
    half = [float(size) / 2 for size in timber.size]
    cuts, squares, latest = {}, [], {}
    for required in required_features(cut):
        handle = required.handle
        where = handle.feature.locate_simple_unbounded(handle.owner)
        if where is None or not hasattr(where, "normal"):
            continue
        normal = [float(v) for v in where.normal]
        size = math.sqrt(_dot(normal, normal))
        plane = CutPlane(handle, tuple(float(v) for v in where.point), tuple(v / size for v in normal))
        name = handle.feature.name
        stock = name.startswith((RPTW_FACE_PREFIX, PTW_FACE_PREFIX))
        if plane.axis == 2 and plane.square and "centerplane" not in name:
            squares.append(plane)
        if stock:
            continue
        label = getattr(getattr(handle.owner, "label", None), "name", "")
        kind = ("peg" if label.startswith("peg_hole") else "end" if label.endswith("_end_cut")
                else label if label in ("tenon", "shoulder") else "pocket")
        if label == "lap_depth_plane" and "pocket" in latest:
            found = latest["pocket"]  # a lap's floor belongs with its walls
        else:
            parent = (latest.get("shoulder") if kind == "tenon"
                      else latest.get("joined") if kind == "peg" else None)
            found = cuts.setdefault(id(handle.owner), PieceCut(kind, parent=parent))
            latest[kind] = found
            if kind in ("pocket", "tenon"):
                latest["joined"] = found
        if "centerplane" in name:
            if kind == "peg":
                found.centres.append(plane)
        else:
            found.planes.append(plane)

    bottom, top = min(squares, key=CutPlane.at), max(squares, key=CutPlane.at)
    middle = (bottom.at() + top.at()) / 2
    shoulders = [plane for one in cuts.values() for plane in one.planes if plane.handle.feature.name == "shoulder"]

    def in_the_stock(plane: CutPlane) -> bool:
        """Return whether `plane` lies in one of the piece's own faces or ends, or is a shoulder."""
        if not plane.square:
            return False
        if plane.axis == 2:
            return (min(abs(plane.at() - bottom.at()), abs(plane.at() - top.at())) < _NOTHING
                    or plane.handle.feature.name == "shoulder")
        return abs(abs(plane.at()) - half[plane.axis]) < _NOTHING

    for one in cuts.values():
        if one.kind in ("pocket", "tenon"):
            kept = []
            for plane in one.planes:
                same = any(abs(abs(_dot(plane.normal, other.normal)) - 1) < 1e-6
                           and abs(_dot(other.normal, plane.point) - _dot(other.normal, other.point)) < _NOTHING
                           for other in kept)
                if not in_the_stock(plane) and not same:
                    kept.append(plane)
            one.planes = kept
    low = [plane for plane in shoulders if plane.square and plane.at() < middle]
    references = {F[face.name] for feature in timber.ticket.reference_features
                  for face in feature.long_faces_it_rests_on()}
    return Piece(cut=cut, cuts=[one for one in cuts.values() if one.planes or one.centres], shoulders=shoulders,
                 bottom=bottom, top=top, datum=min(low, key=CutPlane.at) if low else bottom, references=references)


def face_view(piece: Piece, face: TimberFace, shown: list, given: set) -> Viewport:
    """Return the view of long face `face` of `piece`, dimensioned.

    `shown` is every face the sheet shows, this one among them; the first carries the piece's
    overall sizes. `given` holds what the sheet's views have said so far, and is added to.
    """
    cut, timber = piece.cut, piece.timber
    solid = cut.render_timber_with_cuts_csg_local()
    looking, across_axis = _AXIS[face], 1 - _AXIS[face]
    camera = View.of_face(timber, face, scale=scale_to_fit(timber))
    bottom_on_left = _dot([float(v) for v in camera.axes.right],
                          [float(v) for v in timber.get_length_direction_global()]) > 0

    def first_time(*key) -> bool:
        """Return whether `key` is yet to be said, and note it as said."""
        if key in given:
            return False
        given.add(key)
        return True

    def home(one: PieceCut) -> TimberFace:
        """Return the shown face a pocket or peg hole is located in: the one it opens on, else the
        first that looks along it."""
        axis, opening = piece.bore(one)
        if opening in shown:
            return opening
        return next((other for other in shown if _AXIS[other] == axis), shown[0])

    angles = []

    def mark(plane: CutPlane, opening: Optional[TimberFace] = None,
             only: Optional[DimensionSide] = None) -> Optional[tuple]:
        """Return (handle, station, side) to measure along the piece to `plane` in this view, or None.
        `side` is the side of the work its dimensions go on: BELOW, or for a point on the face
        along the top of the view, ABOVE.

        A plane square to the piece is measured as it is. One at a slope is measured where it meets
        a face: seen edge on, the face its cut opens on (`opening`, else the face to measure across
        from, else the one opposite), with its angle to that face given once; sloping away from this
        view, this view's face. `only` keeps to faces on that side of the work.
        """
        if plane.square:
            return plane.handle, plane.at(), BELOW
        if abs(plane.normal[looking]) < 1e-6:
            first = opening if opening and _AXIS[opening] == across_axis else piece.reference(across_axis)
            sides = [first, _FACES[(across_axis, -_SIGN[first])]]
        elif abs(plane.normal[across_axis]) < 1e-6:
            sides = [face]
        else:
            return None
        for side in sides:
            try:
                edge = cut.edge(plane.handle, cut.face(side))
            except ValueError:
                continue
            if feature_span(edge, solid, camera.axes.look) is None:
                continue  # the plane doesn't reach that face
            on_top = _dot([float(v) for v in camera.axes.up],
                          [float(v) for v in timber.get_face_direction_global(side)]) > 0.5
            if only is not None and only is not (ABOVE if on_top else BELOW):
                continue
            if side is not face and first_time("angle", round(abs(plane.normal[2]), 4)):
                angles.append(Measure(plane.handle, cut.face(side), kind=ANGLE))
            return edge, plane.at(piece.on(side)), ABOVE if on_top else BELOW
        return None

    def mark_walls(planes: list, opening: Optional[TimberFace]) -> list:
        """Return the marks of a pocket's end walls in order along the piece, on one side of the
        work where a face there reaches them all."""
        for only in (None, ABOVE, BELOW):
            found = [mark(plane, opening, only) for plane in planes]
            if all(found) and len({stop[2] for stop in found}) == 1:
                break
        else:
            found = [mark(plane, opening) for plane in planes]
        return sorted(filter(None, found), key=lambda stop: stop[1])

    sides = {LEFT: [], RIGHT: []}
    repeated = set()

    def put_across(station: float, spans: list) -> None:
        """Add `spans`, each (from, to, length), at the end of the piece nearer `station`."""
        spans = [span for span in spans if span[2] > _NOTHING]
        side = RIGHT if (station > piece.middle) == bottom_on_left else LEFT
        said = (side, tuple((a.feature.name, b.feature.name, round(length, 5)) for a, b, length in spans))
        if spans and said not in repeated:  # a like cut at the same end is sized by the first
            repeated.add(said)
            sides[side] += spans

    def across(one: PieceCut) -> None:
        """Dimension `one` across this view: from the reference face to its near wall and on to its
        far wall, or a lone wall from the face it looks away from."""
        walls = [plane for plane in one.planes if plane.axis == across_axis]
        square = [plane for plane in walls if plane.square]
        if len(square) == 2:
            start = piece.reference(across_axis, near=sum(plane.at() for plane in square))
            edge = piece.on(start)[across_axis]
            near, far = sorted(square, key=lambda plane: abs(plane.at() - edge))
            put_across(one.station, [(cut.face(start), near.handle, abs(near.at() - edge)),
                                     (near.handle, far.handle, abs(far.at() - near.at()))])
        elif len(square) == 1:
            start = _FACES[(across_axis, -1 if square[0].normal[across_axis] > 0 else 1)]
            put_across(one.station, [(cut.face(start), square[0].handle,
                                      abs(square[0].at() - piece.on(start)[across_axis]))])
        elif walls and abs(walls[0].normal[looking]) < 1e-6:
            # A floor at a slope: its depth down a wall square to it, from where that wall meets the face.
            floor, opening = walls[0], piece.bore(one)[1]
            wall = next((plane for plane in one.planes
                         if plane.axis == 2 and abs(_dot(plane.normal, floor.normal)) < 1e-6), None)
            if wall is not None and opening is not None:
                try:
                    put_across(one.station, [(cut.edge(wall.handle, cut.face(opening)), floor.handle, 1.0)])
                except ValueError:
                    pass

    ladders, lengths, peg_spans = {ABOVE: [], BELOW: []}, {ABOVE: [], BELOW: []}, []
    for index, one in enumerate(piece.cuts):
        if one.kind == "pocket":
            at_home = home(one) is face
            ends = [plane for plane in one.planes if plane.axis == 2]
            # Walls at a slope are located where the slope shows, not where the pocket opens.
            located_here = (at_home if all(plane.square for plane in ends)
                            else all(plane.square or abs(plane.normal[looking]) < 1e-6 for plane in ends))
            if located_here and first_time("along", index):
                stops = mark_walls(ends, piece.bore(one)[1])
                if stops:
                    # Square walls: the ladder below, the length above. Walls at a slope: both on the
                    # side of the face they are measured on, so no dimension crosses the piece.
                    square = all(plane.square for plane in ends)
                    ladders[stops[0][2]].append(stops[0])
                    if stops[-1][1] - stops[0][1] > _NOTHING:
                        lengths[ABOVE if square else stops[0][2]].append((stops[0][0], stops[-1][0]))
            if (at_home or piece.bore(one)[0] == across_axis) and first_time("across", index, across_axis):
                across(one)
        elif one.kind == "tenon":
            if first_time("across", index, across_axis):
                across(one)
        elif one.kind == "peg" and home(one) is face and first_time("peg", index):
            along = next(centre for centre in one.centres if centre.axis == 2)
            over = next(centre for centre in one.centres if centre.axis == across_axis)
            parent = one.parent
            # Along: from its tenon's shoulder, or the wall of its mortise nearest below it.
            near = [parent.parent.planes[0]] if parent.kind == "tenon" and parent.parent else [
                plane for plane in parent.planes if plane.axis == 2]
            near = [plane for plane in near if plane.square] or [piece.datum]
            start = min(near, key=lambda plane: abs(plane.at() - along.at()))
            if abs(start.at() - along.at()) > _NOTHING:
                peg_spans.append(Measure(start.handle, along.handle, placement=Beside(BELOW)))
            # Across: from the face its mortise opens on, else the reference face.
            axis, opening = piece.bore(parent) if parent.kind == "pocket" else (None, None)
            start_face = opening if axis == across_axis and opening else piece.reference(across_axis, over.at())
            put_across(one.station, [(cut.face(start_face), over.handle,
                                      abs(over.at() - piece.on(start_face)[across_axis]))])
            walls = [plane for plane in one.planes if plane.axis == 2]
            if len(walls) == 2 and first_time("peg size"):
                peg_spans.append(Measure(walls[0].handle, walls[1].handle, label="{value} sq"))

    # Above the lengths: each top shoulder from the datum, then (on the first view) the whole piece.
    overall = face is shown[0]
    tops = []
    for shoulder in piece.shoulders:
        seen_edge_on = shoulder.square or abs(shoulder.normal[looking]) < 1e-6
        if (shoulder.at() > piece.middle and seen_edge_on and (overall or not shoulder.square)
                and first_time("shoulder", id(shoulder))):
            stop = mark(shoulder)
            if stop is not None:
                tops.append(stop)
    if overall:
        # A tenon's length, at each end: from the square shoulder nearest that end.
        for end, shoulders in ((piece.bottom, [piece.datum] if piece.datum is not piece.bottom else []),
                               (piece.top, [s for s in piece.shoulders if s.square and s.at() > piece.middle])):
            if shoulders:
                shoulder = min(shoulders, key=lambda s: abs(s.at() - end.at()))
                lengths[ABOVE].append((shoulder.handle, end.handle))

    # Lane 1 each side: the lengths (and below, the peg holes). Then each side's ladder.
    measurements = list(peg_spans)
    lanes = {ABOVE: 1, BELOW: 2 if peg_spans else 1}
    for side in (ABOVE, BELOW):
        measurements += [Measure(a, b, placement=Beside(side)) for a, b in lengths[side]]
        if lengths[side]:
            lanes[side] = 2
        previous, ladder = (piece.datum.handle, piece.datum.at()), []
        for stop in sorted(ladders[side], key=lambda stop: stop[1]):
            if stop[1] - previous[1] > _NOTHING:
                ladder.append(Measure(previous[0], stop[0], placement=Beside(side, lanes[side])))
                previous = stop
        measurements += ladder
        lanes[side] += bool(ladder)
    lane = lanes[ABOVE]
    for handle, _, _ in sorted(tops, key=lambda stop: stop[1]):
        measurements.append(Measure(piece.datum.handle, handle, placement=Beside(ABOVE, lane)))
        lane += 1
    if overall:
        measurements.append(Measure(piece.bottom.handle, piece.top.handle, placement=Beside(ABOVE, lane)))
    for side, spans in sides.items():  # the shortest nearest the work
        for lane, (a, b, _) in enumerate(sorted(spans, key=lambda span: span[2]), start=1):
            measurements.append(Measure(a, b, placement=Beside(side, lane)))
    return Viewport(label=f"{face.name.title()} face", camera=camera, measurements=[*measurements, *angles])


def shop_drawing(name: str, timber: Timber, views: list, beside: tuple = ()) -> Drawing:
    """Return a piece's sheet: `views` stacked down the left, a preview and `beside` down the right."""
    return Drawing(name=name, timbers=[timber], viewports=[covering_page(columns(
        rows(*views).taking(Share(5)), rows(Viewport(label="Preview"), *beside)))])


def piece_drawing(frame: Frame, name: str, timber: Timber, faces: Optional[list] = None, beside=None) -> Drawing:
    """Return the sheet of one piece: a view of each of `faces` (else the ones its cuts open on).

    `beside(piece)` returns more views for the right column, such as an end.
    """
    piece = read_piece(frame, timber)
    faces = faces or piece.faces_to_show()
    given = set()
    views = [face_view(piece, face, faces, given) for face in faces]
    return shop_drawing(name, timber, views, tuple(beside(piece)) if beside else ())


def housing_end_view(piece: Piece) -> list:
    """Return an end view sizing the first rafter housing: its seat is at a slope across the beam, so
    no long face shows its depth. Measured from the arris it cuts away, with the seat's angle."""
    cut = piece.cut
    for one in piece.cuts:
        seat = next((plane for plane in one.planes if plane.axis != 2 and not plane.square
                     and abs(plane.normal[2]) < 1e-6), None)
        if seat is None:
            continue
        # The arris furthest behind the seat is the one the housing takes most of.
        corners = [(x, y) for x in (F.RIGHT, F.LEFT) for y in (F.FRONT, F.BACK)]
        depth = lambda corner: _dot(seat.normal, [piece.on(corner[0])[0], piece.on(corner[1])[1], seat.point[2]]) - _dot(seat.normal, seat.point)
        x, y = min(corners, key=depth)
        nearer = x if abs(seat.normal[0]) < abs(seat.normal[1]) else y
        return [Viewport(label="End", camera=View.of_face(piece.timber, F.TOP, scale=1 / 2), measurements=[
            Measure(cut.edge(cut.face(x), cut.face(y)), seat.handle),
            Measure(seat.handle, cut.face(nearer), kind=ANGLE)])]
    return []


#: The cot's pieces by the path of the timber drawn, in sheet order.
PIECE_NAMES = {
    "cot_post_BL": "Post BL", "cot_post_BR": "Post BR", "cot_post_TR": "Post TR", "cot_post_TL": "Post TL",
    "cot_post_back_upper_right": "Upper back-right post", "cot_post_door_right": "Door post",
    "cot_rim_joist_front": "Front rim joist", "cot_rim_joist_back": "Back rim joist",
    "cot_rim_joist_right": "Right rim joist", "cot_rim_joist_left": "Left rim joist",
    "cot_rail_front": "Front rail", "cot_rail_right": "Right rail",
    "cot_girt_right_front": "Front girt", "cot_girt_right_back": "Back girt",
    "cot_stud_front_mid": "Front mid stud", "cot_stud_upper_front_1": "Upper front stud",
    "cot_beam_front": "Front beam", "cot_beam_back": "Back beam",
    "cot_lower_rafter_right": "Lower rafter", "cot_rafter_0": "Rafter",
    "cot_floor_joist_2": "Middle floor joist", "cot_floor_joist_1": "Outer floor joist",
}
BOARD_TAGS = {"infill": "Wall board", "floor_board": "Floor board"}


def cot_drawings(frame: Frame, members: dict) -> list:
    """Return the cot's drawings: the overview, the slices, each distinct piece and each distinct board."""
    is_board = lambda cut: any(tag.name in BOARD_TAGS for tag in cut.timber.ticket.tags)
    groups = {group.representative.timber.ticket.path: group
              for group in match_timbers([cut for cut in frame.cut_timbers if not is_board(cut)])}
    pieces = []
    for path, name in PIECE_NAMES.items():
        group = groups[path]
        count = f" ×{1 + len(group.matches)}" if group.matches else ""
        beside = housing_end_view if "beam" in path else None
        pieces.append(piece_drawing(frame, name + count, group.representative.timber, beside=beside))
    return [overview_drawing(frame, members), *slice_drawings(frame, members), *pieces, *boards_drawings(frame)]


def boards_drawings(frame: Frame) -> list:
    """Return a sheet for each distinct board: its length and width, and in its name how many there are."""
    boards = [cut for cut in frame.cut_timbers if any(tag.name in BOARD_TAGS for tag in cut.timber.ticket.tags)]
    drawings, numbered = [], {}
    for group in sorted(match_timbers(boards), key=lambda g: float(g.representative.timber.length)):
        board = group.representative.timber
        cut = frame.cut_timber_of(board)
        kind = next(BOARD_TAGS[tag.name] for tag in board.ticket.tags if tag.name in BOARD_TAGS)
        numbered[kind] = numbered.get(kind, 0) + 1
        # The show face is the wide one: seen square, its width runs across the sheet.
        wide_across_x = board.size[0] > board.size[1]
        face, sides = ((F.FRONT, (F.RIGHT, F.LEFT)) if wide_across_x else (F.RIGHT, (F.FRONT, F.BACK)))
        show = Viewport(label="Show face", camera=View.of_face(board, face, scale=scale_to_fit(board)), measurements=[
            Measure(cut.face(F.BOTTOM), cut.face(F.TOP), placement=Beside(ABOVE)),
            Measure(cut.face(sides[0]), cut.face(sides[1]), placement=Beside(LEFT))])
        drawings.append(shop_drawing(f"{kind} {chr(64 + numbered[kind])} ×{1 + len(group.matches)}", board, [show]))
    return drawings


# --- the overview and the slices --------------------------------------------------------------
# World views: "front" has +x to the right, "right" +y, "back" -x, "left" -y, each with z up; "top"
# has +x to the right and +y up.

class Slices:
    """What the overview and slice sheets measure between: the faces and ends of the cot's members."""

    def __init__(self, frame: Frame, members: dict):
        self.frame, self.t = frame, members
        self.ground = self.end("post_bl", 0, 0, -1)

    def facing(self, name, x, y, z):
        """Return the long face of member `name` (or a timber) that looks nearest world direction (x, y, z)."""
        timber = self.t[name] if isinstance(name, str) else name
        face = timber.get_closest_oriented_long_face_from_global_direction(create_v3(x, y, z))
        return self.frame.cut_timber_of(timber).face(face)

    def end(self, name, x, y, z):
        """Return the end of member `name` (or a timber) toward world direction (x, y, z), as it is cut."""
        timber = self.t[name] if isinstance(name, str) else name
        along = _dot([float(v) for v in timber.get_length_direction_global()], (x, y, z))
        piece = read_piece(self.frame, timber)
        return (piece.top if along > 0 else piece.bottom).handle

    def run(self, names, direction, side, lane=1) -> list:
        """Return a chain along one lane: each of `names` to the next, by the faces looking `direction`."""
        faces = [self.facing(name, *direction) for name in names]
        return [Measure(a, b, placement=Beside(side, lane)) for a, b in zip(faces, faces[1:])]

    def heights(self, names, side, lane=1) -> list:
        """Return the height of each of `names`' top faces from the ground, a lane further out each."""
        return [Measure(self.ground, self.facing(name, 0, 0, 1), placement=Beside(side, lane + i))
                for i, name in enumerate(names)]

    def between(self, a, b, side, lane=1) -> Measure:
        return Measure(a, b, placement=Beside(side, lane))


def slice_sheet(name: str, timbers: list, main: Viewport, others: list) -> Drawing:
    """Return a slice's sheet: its dimensioned elevation large, two more views and a preview beside it."""
    return Drawing(name=name, timbers=timbers, viewports=[covering_page(columns(
        main.taking(Share(3)), rows(*others, Viewport(label="Preview")).taking(Share(2))))])


def world_view(label: str, side: str, scale: float, measurements=()) -> Viewport:
    return Viewport(label=label, camera=View.world(side, scale=scale), measurements=list(measurements))


def slice_drawings(frame: Frame, t: dict) -> list:
    """Return a sheet per slice of the cot: its four walls, its floor and its roof."""
    s = Slices(frame, t)
    studs, joists, rafters = t["studs_upper"], t["joists"], t["rafters"]
    lower = frame.cut_timber_of(t["lower_rafter"])
    rafter = frame.cut_timber_of(rafters[0])
    small = 1 / 32

    front = world_view("Front", "front", 1 / 16, [
        # Posts and the mid stud, left face to left face; then outside to outside.
        *s.run(["post_bl", "stud_mid", "post_br"], (-1, 0, 0), BELOW),
        s.between(s.facing("post_bl", -1, 0, 0), s.facing("post_br", 1, 0, 0), BELOW, 2),
        *s.run(["post_bl", *studs, "post_br"], (-1, 0, 0), ABOVE),
        s.between(s.end("beam_front", -1, 0, 0), s.end("beam_front", 1, 0, 0), ABOVE, 2),
        *s.heights(["rim_front", "rail_front", "beam_front"], LEFT),
    ])
    right = world_view("Right", "right", 1 / 16, [
        *s.run(["post_br", "door_post", "post_tr"], (0, -1, 0), BELOW),
        s.between(s.facing("post_br", 0, -1, 0), s.facing("post_tr", 0, 1, 0), BELOW, 2),
        s.between(s.facing("post_upper", 0, 1, 0), s.facing("post_tr", 0, 1, 0), ABOVE),
        *s.heights(["rim_right", "rail_right", "girt_front", "girt_back"], LEFT),
        # The lower rafter: its pitch from the back girt, its low end from the ground, its length.
        Measure(s.facing("lower_rafter", 0, 0, 1), s.facing("girt_back", 0, 0, 1), kind=ANGLE),
        Measure(s.ground, lower.edge(s.end("lower_rafter", 0, -1, 0), s.facing("lower_rafter", 0, 0, -1)),
                placement=Beside(RIGHT)),
        Measure(s.end("lower_rafter", 0, -1, 0), s.end("lower_rafter", 0, 1, 0)),
    ])
    back = world_view("Back", "back", 1 / 16, [
        s.between(s.facing("post_tr", 1, 0, 0), s.facing("post_tl", -1, 0, 0), BELOW),
        s.between(s.end("beam_back", 1, 0, 0), s.facing("post_tr", 1, 0, 0), ABOVE),
        s.between(s.end("beam_back", 1, 0, 0), s.end("beam_back", -1, 0, 0), ABOVE, 2),
        *s.heights(["rim_back", "rail_right", "beam_back"], LEFT),
    ])
    left = world_view("Left", "left", 1 / 16, [
        s.between(s.facing("post_tl", 0, 1, 0), s.facing("post_bl", 0, -1, 0), BELOW),
        *s.heights(["rim_left"], LEFT),
        s.between(s.ground, s.end("post_tl", 0, 0, 1), LEFT, 2),
        s.between(s.ground, s.end("post_bl", 0, 0, 1), RIGHT),
    ])
    floor = world_view("Plan", "top", 1 / 16, [
        *s.run(["rim_left", *joists, "rim_right"], (-1, 0, 0), BELOW),
        s.between(s.facing("rim_left", -1, 0, 0), s.facing("rim_right", 1, 0, 0), BELOW, 2),
        s.between(s.facing("rim_front", 0, -1, 0), s.facing("rim_back", 0, 1, 0), LEFT),
    ])
    roof = world_view("Plan", "top", 1 / 16, [
        # Along the beams, left face to left face: the first rafter is flush with the beams' ends, and
        # the lower rafter sits before the last.
        *s.run([*rafters[:-1], "lower_rafter", rafters[-1]], (-1, 0, 0), BELOW),
        s.between(s.end("beam_back", -1, 0, 0), s.end("beam_back", 1, 0, 0), BELOW, 2),
        s.between(s.facing("beam_front", 0, -1, 0), s.facing("beam_back", 0, 1, 0), LEFT),
        # A rafter's overhang, in plan: its low end's lower arris from the front beam.
        s.between(rafter.edge(s.end(rafters[0], 0, -1, 0), s.facing(rafters[0], 0, 0, -1)),
                  s.facing("beam_front", 0, -1, 0), RIGHT),
    ])
    roof_side = world_view("Right", "right", small, [
        Measure(s.facing(rafters[0], 0, 0, 1), s.facing("beam_back", 0, 0, 1), kind=ANGLE),
        Measure(s.end(rafters[0], 0, -1, 0), s.end(rafters[0], 0, 1, 0)),
    ])
    floor_front = world_view("Front", "front", small, s.heights(["rim_front"], LEFT))

    def sheet(name: str, main: Viewport, others: list) -> Drawing:
        """Return the sheet of the timbers tagged SliceTag(`name`)."""
        timbers = [cut.timber for cut in frame.cut_timbers if SliceTag(name) in cut.timber.ticket.tags]
        return slice_sheet(name.replace("_", " ").capitalize(), timbers, main, others)

    return [
        sheet("front_wall", front, [world_view("Top", "top", small), world_view("Right", "right", small)]),
        sheet("right_wall", right, [world_view("Top", "top", small), world_view("Front", "front", small)]),
        sheet("back_wall", back, [world_view("Top", "top", small), world_view("Right", "right", small)]),
        sheet("left_wall", left, [world_view("Top", "top", small), world_view("Front", "front", small)]),
        sheet("floor", floor, [floor_front, world_view("Right", "right", small)]),
        sheet("roof", roof, [world_view("Front", "front", small), roof_side]),
    ]


def overview_drawing(frame: Frame, t: dict) -> Drawing:
    """Return the cot's members seen from the front, the right and above: its overall size and heights."""
    s = Slices(frame, t)
    front = world_view("Front", "front", 1 / 32, [
        s.between(s.facing("post_bl", -1, 0, 0), s.facing("post_br", 1, 0, 0), BELOW),
        *s.heights(["rim_front", "rail_front", "beam_front"], LEFT),
    ])
    side = world_view("Right", "right", 1 / 32, [
        s.between(s.facing("post_br", 0, -1, 0), s.facing("post_tr", 0, 1, 0), BELOW),
        *s.heights(["beam_back"], RIGHT),
        # The roof's pitch, from the back girt.
        Measure(s.facing("lower_rafter", 0, 0, 1), s.facing("girt_back", 0, 0, 1), kind=ANGLE),
    ])
    plan = world_view("Plan", "top", 1 / 32, [
        s.between(s.facing("rim_left", -1, 0, 0), s.facing("rim_right", 1, 0, 0), BELOW),
        s.between(s.facing("rim_front", 0, -1, 0), s.facing("rim_back", 0, 1, 0), LEFT),
    ])
    timbers = [cut.timber for cut in frame.cut_timbers
               if not any(tag.name in {"board", "floor_board"} for tag in cut.timber.ticket.tags)]
    return Drawing(name="Cat corner cot", timbers=timbers,
                   viewports=[covering_page(columns(rows(front, side), rows(plan, Viewport(label="Preview"))))])


# ============================================================================
# FRAMES
# ============================================================================

@frame
def supporting_structure(k: Optional[Kiwari] = None) -> Frame:
    """Builds the corner walls and the sloped roof they carry."""
    # 1. Supporting structure walls
    top_wall, left_wall = create_supporting_structure_timbers()

    # 2. Trim walls along the roof slope plane (the roof underside, which bears on the walls)
    roof_plane_datum = create_v3(scalar(0), -house_inside_corner_y, roof_front_wall_z)
    wall_trim_joint = cut_roof_slope_trim_joint([top_wall, left_wall], roof_plane_datum, roof_slope_deg)

    cut_top_wall = CutTimber(
        timber=top_wall,
        cuts=[wall_trim_joint.cuttings["wall_timber_0"]],
    )
    cut_left_wall = CutTimber(
        timber=left_wall,
        cuts=[wall_trim_joint.cuttings["wall_timber_1"]],
    )

    # 3. Supporting structure sloped roof
    cut_roof = create_supporting_roof_cut_timber()

    return Frame(
        cut_timbers=[cut_top_wall, cut_left_wall, cut_roof],
        name="Supporting Structure",
        footprints=[house_footprint],
    )


@frame
def cat_corner_cot(k: Optional[Kiwari] = None) -> Frame:
    """Builds the cat cot with all of its timbers, joints, and accessories."""
    # 1. Cat cot posts, rim joists, rails, studs, roof beams, lower rafter, stepped girts, upper studs, floor joists, rafters, and floor boards
    cot_posts = create_cot_posts()
    cot_rim_joists = create_cot_rim_joists()
    cot_rails_and_studs = create_cot_rails_and_studs()
    cot_roof_beams = create_cot_roof_beams()
    cot_lower_rafter = create_cot_lower_rafter()
    cot_stepped_girts = create_cot_stepped_girts()
    cot_upper_front_studs = create_cot_upper_front_studs()
    cot_floor_joists = create_cot_floor_joists()
    cot_rafters = create_cot_rafters()
    cot_floor_boards = create_cot_floor_boards()

    # 2. Cut mortise and tenon joints and housing joints
    rim_cuts_by_path, rim_pegs, rim_joints = cut_rim_joist_corner_joints(cot_posts, cot_rim_joists)
    rail_cuts_by_path, rail_pegs, rail_joints = cut_rail_and_post_joints(
        posts=cot_posts,
        rails_and_studs=cot_rails_and_studs,
        roof_beams=cot_roof_beams,
        rim_joists=cot_rim_joists,
        lower_rafter=cot_lower_rafter,
        stepped_girts=cot_stepped_girts,
        upper_front_studs=cot_upper_front_studs,
        floor_joists=cot_floor_joists,
    )
    rafter_housing_cuts, rafter_joints = cut_rafter_housing_joints(cot_roof_beams, cot_rafters)

    all_cuts: dict[str, list[Cutting]] = {}
    for path, cuts in rim_cuts_by_path.items():
        all_cuts.setdefault(path, []).extend(cuts)
    for path, cuts in rail_cuts_by_path.items():
        all_cuts.setdefault(path, []).extend(cuts)
    for path, cuts in rafter_housing_cuts.items():
        all_cuts.setdefault(path, []).extend(cuts)

    all_accessories = rim_pegs + rail_pegs

    # Build CutTimbers for posts, rim joists, rails, studs, beams, lower rafter, stepped girts, upper studs, floor joists, rafters, and boards
    cut_posts = [CutTimber(timber=p, cuts=all_cuts.get(p.ticket.path, [])) for p in cot_posts]
    cut_rim_joists = [CutTimber(timber=r, cuts=all_cuts.get(r.ticket.path, [])) for r in cot_rim_joists]
    cut_rails_and_studs = [CutTimber(timber=m, cuts=all_cuts.get(m.ticket.path, [])) for m in cot_rails_and_studs]
    cut_roof_beams = [CutTimber(timber=bm, cuts=all_cuts.get(bm.ticket.path, [])) for bm in cot_roof_beams]
    cut_lower_rafter = CutTimber(timber=cot_lower_rafter, cuts=all_cuts.get(cot_lower_rafter.ticket.path, []))
    cut_stepped_girts = [CutTimber(timber=g, cuts=all_cuts.get(g.ticket.path, [])) for g in cot_stepped_girts]
    cut_upper_front_studs = [CutTimber(timber=s, cuts=all_cuts.get(s.ticket.path, [])) for s in cot_upper_front_studs]
    cut_floor_joists = [CutTimber(timber=j, cuts=all_cuts.get(j.ticket.path, [])) for j in cot_floor_joists]
    cut_rafters = [CutTimber(timber=rf) for rf in cot_rafters]

    # 3. Infill wall boards for all 3 bays
    cot_infill_boards = create_cot_infill_boards()

    frame = Frame(
        cut_timbers=[
            *cut_posts,
            *cut_rim_joists,
            *cut_rails_and_studs,
            *cut_roof_beams,
            cut_lower_rafter,
            *cut_stepped_girts,
            *cut_upper_front_studs,
            *cut_floor_joists,
            *cut_rafters,
            *[CutTimber(b) for b in cot_infill_boards],
            *[CutTimber(fb) for fb in cot_floor_boards],
        ],
        accessories=all_accessories,
        name="Cat Corner Cot",
        footprints=[cot_footprint],
    )
    members = dict(zip(["post_bl", "post_br", "post_tr", "post_tl", "post_upper"], cot_posts))
    members.update(zip(["rim_front", "rim_right", "rim_back", "rim_left"], cot_rim_joists))
    members.update(zip(["rail_front", "stud_mid", "door_post", "rail_right"], cot_rails_and_studs))
    members.update(zip(["beam_back", "beam_front"], cot_roof_beams))
    members.update(zip(["girt_front", "girt_back"], cot_stepped_girts))
    members.update(lower_rafter=cot_lower_rafter, studs_upper=cot_upper_front_studs, rafters=cot_rafters,
                   joists=cot_floor_joists)
    return replace(frame, drawings=cot_drawings(frame, members))
