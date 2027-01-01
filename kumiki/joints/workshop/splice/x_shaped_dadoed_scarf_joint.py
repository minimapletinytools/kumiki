"""
Kumiki - X-shaped dadoed scarf joint (Kai No Kuchi Tsugi) construction function
"""

from typing import List, Tuple

from kumiki.timber import *
from kumiki.construction import *
from kumiki.rule import *
from .four_sided_gooseneck_splice_joint import _FACE_SIGNS
from kumiki.csg.print_clearance import with_print_clearance, with_print_clearance_on_contacts

_FACE_OF_SIGNS = {signs: face for face, signs in _FACE_SIGNS.items()}


def cut_practice_x_shaped_dadoed_scarf_joint_on_coaxial_matched_timbers(
    arrangement: SpliceJointTimberArrangement,
    length: Numeric,
    dado_width: Numeric,
    dado_depth: Numeric,
    cut_x_to_timber_edges: bool = False,
    joint_center_relative_to_timber1_end: Numeric = scalar(0),
) -> Joint:
    """
    Cut an X-shaped dadoed scarf (貝の口継ぎ / Kai No Kuchi Tsugi): an X through the centerline
    splits the cross-section into four quadrants, and each timber keeps two opposite ones as tongues.

    Timber1 keeps the quadrants toward `arrangement.front_face_on_timber1` (FRONT if None) and
    the face opposite it; timber2 keeps the other two. Each tongue's tip carries a V-shaped ridge
    along its two X faces, which sits in a dado in the other timber's shoulder. Both timbers take
    the same cut, turned end for end and a quarter turn about the centerline.

    The cuts run out past the timbers' rough sections, so they go through a round or rough timber too.

    Timber1's end, seen square on, front face up:

               front
        +-----------------+
        | \\             / |        X: the two X cuts, through the centerline
        |  \\  timber1  /  |
        |   \\  tongue /   |        timber1's tongues: the front and back quadrants
        |    \\       /    |        timber2's tongues: the two side quadrants
        |     \\     /     |
        |      \\   /      |
        |        X        |
        |      /   \\      |
        |     /     \\     |
        |    /       \\    |
        |   /  timber1\\   |
        |  /   tongue  \\  |
        | /             \\ |
        +-----------------+

    [![X-shaped dadoed scarf, both cut ends](../../../assets/joint-drawings/kai-no-kuchi-tsugi.svg)](../../../assets/joint-drawings/kai-no-kuchi-tsugi.svg)

    Args:
        arrangement: Splice arrangement; the timbers must be coaxial and matched.
        length: Distance along the timbers from timber1's shoulder to timber2's shoulder. The
            ridges and dadoes run `dado_depth` past it at each end.
        dado_width: Width of each dado and ridge, measured across the timber, square to the X
            face it runs along.
        dado_depth: Depth of each dado into its shoulder, and height of each ridge on its tongue
            tip, along the timbers.
        cut_x_to_timber_edges: True to run the X cuts from the centerline to the four long edges
            of the perfect timber within; False to run them at 45 degrees to the front face. The
            same on a square timber.
        joint_center_relative_to_timber1_end: Distance from timber1's end inward to the middle
            of the joint, halfway between the shoulders. 0 centers the joint on timber1's end.

    Returns:
        Joint with both cut timbers.
    """
    arrangement_check(arrangement.check_coaxial_and_matched(), arrangement)
    timber1 = arrangement.timber1
    timber2 = arrangement.timber2
    front_face = arrangement.front_face_on_timber1 or TimberLongFace.FRONT
    fx, fy = _FACE_SIGNS[front_face.to.face()]
    # The side axis, a quarter turn from the front axis.
    sx, sy = fy, -fx
    front_size = timber1.get_size_in_face_normal_axis(front_face.to.face())
    side_size = timber1.get_size_in_face_normal_axis(_FACE_OF_SIGNS[(sx, sy)])

    # The X's direction as (along the side axis, along the front axis), unit.
    if cut_x_to_timber_edges:
        diagonal = sqrt(side_size ** 2 + front_size ** 2)
        x_side, x_front = side_size / diagonal, front_size / diagonal
    else:
        x_side = x_front = scalar(1) / sqrt(scalar(2))

    arrangement_check(None if length > 0 else "length must be positive")
    arrangement_check(None if dado_width > 0 else "dado_width must be positive")
    arrangement_check(None if dado_depth > 0 else "dado_depth must be positive")
    arrangement_check(None if dado_width / x_side < front_size / 2 and dado_width / x_front < side_size / 2
                      else "dado_width must leave some of each tongue's tip between its two ridges")

    # u: distance along timber1 toward its joint end, 0 at that end.
    if arrangement.timber1_end == TimberEnd.TOP:
        u_sign, z_end = scalar(1), timber1.length
    else:
        u_sign, z_end = scalar(-1), scalar(0)
    u_shoulder_timber1 = -joint_center_relative_to_timber1_end - length / scalar(2)
    u_shoulder_timber2 = u_shoulder_timber1 + length

    # The X's two cuts as unit normals in timber1's cross-section, (x, y) with +x RIGHT and +y
    # FRONT, both leaning toward the front.
    front_2d, side_2d = create_v2(fx, fy), create_v2(sx, sy)
    normal_a = front_2d * x_side - side_2d * x_front
    normal_b = front_2d * x_side + side_2d * x_front
    # Each quadrant as (the face it is toward, the inward normals of its two X faces).
    front_quadrant = ((fx, fy), (normal_a, normal_b))
    back_quadrant = ((-fx, -fy), (-normal_a, -normal_b))
    side_quadrants = [((sx, sy), (-normal_a, normal_b)), ((-sx, -sy), (normal_a, -normal_b))]

    # How far out from the centerline the cuts run: past both timbers' rough sections.
    rough_half_sizes = [half for timber in (timber1, timber2) for half in timber.get_rough_half_sizes()]
    reach = scalar(2) * sqrt(max(max(half[0], half[1]) for half in rough_half_sizes[0::2]) ** 2
                             + max(max(half[0], half[1]) for half in rough_half_sizes[1::2]) ** 2)

    def wedge(normals: Tuple[V2, V2], inset: Numeric, u_from: Numeric, u_to: Numeric,
              clearance_on: Tuple[str, ...] = (), shoulder_at_u_to: bool = False) -> CutCSG:
        """Return a quadrant from `u_from` to `u_to`, its X faces moved in by `inset`, out to `reach`.

        `clearance_on` names the faces that take print clearance: "x_faces", "from" and "to".
        """
        def along(normal: V2, other: V2) -> V2:
            """Return the unit direction along the face with `normal`, going into the quadrant."""
            direction = create_v2(-normal[1], normal[0])
            return direction if safe_dot_product(direction, other) > 0 else -direction

        along_a, along_b = along(normals[0], normals[1]), along(normals[1], normals[0])
        apex = (along_a / safe_dot_product(along_a, normals[1]) + along_b / safe_dot_product(along_b, normals[0])) * inset
        middle = along_a + along_b
        run = scalar(2) * reach / sqrt(safe_dot_product(middle, middle))
        z_from, z_to = z_end + u_sign * u_from, z_end + u_sign * u_to
        from_cap, to_cap = (START_CAP, END_CAP) if z_from < z_to else (END_CAP, START_CAP)
        names = {"x_faces": [default_feature_name(side_key(0)), default_feature_name(side_key(2))],
                 "from": [default_feature_name(from_cap)],
                 "to": ["shoulder" if shoulder_at_u_to else default_feature_name(to_cap)]}
        csg = ConvexPolygonExtrusion(
            points=[apex, apex + along_a * run, apex + along_b * run],
            start_distance=min(z_from, z_to),
            end_distance=max(z_from, z_to),
            feature_overrides=[shoulder_override(to_cap, name="shoulder")] if shoulder_at_u_to else [],
        )
        faces = [name for part in clearance_on for name in names[part]]
        return with_print_clearance(csg, *faces) if faces else csg

    def scarf_waste(toward: Numeric, kept, removed, u_shoulder: Numeric, u_other_shoulder: Numeric, is_timber1: bool) -> CutCSG:
        """Return what a timber loses: it runs on toward `toward` (1 toward timber1's end, -1 away from it) and keeps the quadrants `kept` as tongues."""
        u_dado_floor = u_shoulder - toward * dado_depth
        u_end = u_other_shoulder + toward * dado_depth
        # Print clearance: the dadoes are holes, so each timber's take it. Neither timber is the
        # hole at the X faces, the shoulders and the tongue tips, so timber1's take it.
        timber1_only = lambda *parts: parts if is_timber1 else ()
        pieces: List[CutCSG] = []
        for signs, normals in removed:
            pieces.append(Difference(
                wedge(normals, scalar(0), u_dado_floor, u_end, clearance_on=("from",) + timber1_only("x_faces")),
                [wedge(normals, dado_width, u_dado_floor, u_shoulder, clearance_on=("x_faces",) + timber1_only("to"), shoulder_at_u_to=True)],
                label=CutCSGLabel(f"{_FACE_OF_SIGNS[signs].name.lower()}_quadrant_waste"),
            ))
        for signs, normals in kept:
            pieces.append(replace(
                wedge(normals, dado_width, u_other_shoulder, u_end, clearance_on=timber1_only("from")),
                label=CutCSGLabel(f"{_FACE_OF_SIGNS[signs].name.lower()}_tongue_tip_waste"),
            ))
        pieces.append(HalfSpace(normal=create_v3(scalar(0), scalar(0), u_sign * toward), offset=toward * (u_end + u_sign * z_end)))
        return SolidUnion(pieces, label=CutCSGLabel("x_scarf_waste"))

    timber1_negative_local = scarf_waste(
        scalar(1), [front_quadrant, back_quadrant], side_quadrants, u_shoulder_timber1, u_shoulder_timber2, True)
    timber2_negative_in_timber1_local = scarf_waste(
        scalar(-1), side_quadrants, [front_quadrant, back_quadrant], u_shoulder_timber2, u_shoulder_timber1, False)
    timber2_negative_local = adopt_csg(timber1.transform, timber2.transform, timber2_negative_in_timber1_local)

    u_dir = timber1.get_face_direction_global(arrangement.timber1_end)
    timber1_end_global = timber1.get_bottom_position_global() + timber1.get_length_direction_global() * z_end
    timber1_cut_z = z_end + u_sign * (u_shoulder_timber2 + dado_depth)
    timber2_end_distance_from_bottom = safe_dot_product(
        timber1_end_global + u_dir * (u_shoulder_timber1 - dado_depth) - timber2.get_bottom_position_global(),
        timber2.get_length_direction_global(),
    )

    timber1_cut = Cutting(
        timber=timber1,
        maybe_top_end_cut_distance_from_bottom=timber1_cut_z if arrangement.timber1_end == TimberEnd.TOP else None,
        maybe_bottom_end_cut_distance_from_bottom=timber1_cut_z if arrangement.timber1_end == TimberEnd.BOTTOM else None,
        negative_csg=timber1_negative_local,
        label=CutCSGLabel("x_shaped_dadoed_scarf_cut"),
        assembly_freedom=AssemblyFreedom.translation(-u_dir, freed_after=length + dado_depth),
    )
    timber2_cut = Cutting(
        timber=timber2,
        maybe_top_end_cut_distance_from_bottom=timber2_end_distance_from_bottom if arrangement.timber2_end == TimberEnd.TOP else None,
        maybe_bottom_end_cut_distance_from_bottom=timber2_end_distance_from_bottom if arrangement.timber2_end == TimberEnd.BOTTOM else None,
        negative_csg=timber2_negative_local,
        label=CutCSGLabel("x_shaped_dadoed_scarf_cut"),
        assembly_freedom=AssemblyFreedom.translation(u_dir, freed_after=length + dado_depth),
    )

    return with_print_clearance_on_contacts(Joint(
        cuttings={timber1.ticket.path: timber1_cut, timber2.ticket.path: timber2_cut},
        ticket=JointTicket(joint_type="x_shaped_dadoed_scarf"),
        jointAccessories={},
    ))


# Aliases for Japanese joint functions
cut_practice_貝の口継ぎ_on_coaxial_matched_timbers = cut_practice_x_shaped_dadoed_scarf_joint_on_coaxial_matched_timbers
cut_practice_kai_no_kuchi_tsugi_on_coaxial_matched_timbers = cut_practice_x_shaped_dadoed_scarf_joint_on_coaxial_matched_timbers
