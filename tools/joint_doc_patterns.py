"""Draw the remaining basic joint patterns from their cut members and layout datums."""

from dataclasses import dataclass
from functools import partial

import numpy as np
from xml.etree import ElementTree as ET

from dataclasses import replace

from kumiki import CutTimber, Frame, TimberEnd, TimberFace, TimberLongFace
import kumiki.example_shavings as canonical
from kumiki.csg.cutcsg import adopt_csg, csg_children
from kumiki.csg.triangles import triangulate_cutcsg
from kumiki.measuring import get_center_point_on_face_global
from kumiki.geometry import Line, Plane, intersect_planes
from kumiki.rule import Transform, as_ndarray, create_v2, create_v3
from kumiki.drawings.svg import DrawingSolid
from kumiki.joints.workshop.basic_joints import _basic_tenon_dimensions
from kumiki.joints.workshop.mixed import cut_round_mortise_and_tenon_joint
from kumiki.joints.workshop.splice import cut_practice_blind_stub_tenoned_diagonal_keyed_splice_joint_on_aligned_timbers
from patterns import basic_joints_patterns as basic
from patterns.board.board_joints_patterns import example_board_in_grooved_frame
from patterns.decorative.decorative_joints_patterns import (
    example_circular_arc_cutout_decoration,
    example_path_extrusion_corner_end_decoration,
    example_straight_angled_end_cut_decoration,
)
from patterns.free.free_dovetail_joint_patterns import example_free_sliding_dovetail, example_free_tapered_dovetail
from tools.render_joint_docs import (
    INK,
    BELOW,
    BACK_RIGHT,
    FRONT_LEFT,
    PLAN,
    SIDE,
    STOCK,
    TENON_END,
    FIELD_WIDTH,
    Face,
    HEIGHT,
    WIDTH,
    annotate,
    annotate_plan_angle,
    crossing,
    feature,
    feature_labels,
    given,
    foot_on_plane,
    panel,
    plane_of,
    point_of,
    primitive_features,
    save,
    sheet,
)

FRONT_RIGHT = (1, -1, 1)
END = (1, 0, 0)
# Off the 45 degree line, so the view doesn't look straight along a lap's mitered diagonals.
OFF_DIAGONAL = (-2, -1, 1)
BOARD_DETAIL = 0.13
OVERVIEW = 0.60
# Seen from the tenon side, so its shoulder shows; the mortise uses the same view so the tenon fits it.
ANGLED_TENON_VIEW = (-2, 1, 1)


@dataclass
class Span:
    label: str
    start: np.ndarray
    end: np.ndarray
    inline: bool = False
    offset: float = 34
    # Mark the start with a dot when it is a point in space (an arc center) rather than a visible corner.
    dot: bool = False
    # Draw the dimension on the side of its edge away from its caption.
    flip: bool = False


def _walk(root):
    yield root
    for child in csg_children(root):
        yield from _walk(child)


def node(cut, name):
    """Find the unique cut primitive or group with the requested label."""
    matches = [
        n for c in cut.cuts if c.negative_csg is not None for n in _walk(c.negative_csg) if n.label.name == name
    ]
    if len(matches) != 1:
        raise ValueError(f"{cut.timber.ticket.path} has {len(matches)} cuts named {name}")
    return matches[0]


def corners(cut, name, *, only_child=False):
    primitive = node(cut, name)
    if only_child:
        (primitive,) = csg_children(primitive)
    return {
        int(n.split(".")[1]): point_of(h)
        for n, h in primitive_features(cut, primitive).items()
        if n.startswith("corner.")
    }


def corners_of(cut, primitive):
    """Return a primitive's corners by index, in world space."""
    return {
        int(n.split(".")[1]): point_of(h)
        for n, h in primitive_features(cut, primitive).items()
        if n.startswith("corner.")
    }


def world_points(cut):
    """Return the vertices of a cut timber's finished surface, in world space."""
    solid = DrawingSolid(cut.render_timber_with_cuts_csg_local(), cut.timber.transform)
    return solid.triangles.reshape(-1, 3) @ solid.rotation.T + solid.origin


def axis_span(label, point, plane, *, offset=34):
    return Span(label, point, foot_on_plane(point, plane), offset=offset)


def stock_plane(cut, side):
    return plane_of(feature(cut, STOCK, "rptw." + side))


class Plate:
    """Place member views and model-space dimensions on a two-column sheet."""

    def __init__(self, joint, title, panels, faces=()):
        self.root = sheet(title, title, rows=(panels + 1) // 2, columns=min(panels, 2))
        frame = joint if isinstance(joint, Frame) else Frame.from_joints([joint])
        self.cuts = {c.timber.ticket.path: c for c in frame.cut_timbers}
        self.accessories = {} if isinstance(joint, Frame) else joint.jointAccessories
        self.slot = 0
        self.panels = panels
        self.faces = tuple(faces)
        self.labelled = set()

    def labels(self, *cuts):
        """Label each timber's faces once, on the first view of it."""
        labels = []
        for cut in cuts:
            if isinstance(cut, CutTimber) and cut.timber.ticket.path not in self.labelled:
                self.labelled.add(cut.timber.ticket.path)
                labels.extend(feature_labels(cut, self.faces))
        return labels

    def view(
        self, title, cut, preset, center, *spans, width=FIELD_WIDTH, xray=False, companions=(), mesh_outline=False,
        labels=None, up_hint=None,
    ):
        view, project = panel(
            self.root,
            self.slot,
            title,
            cut,
            preset,
            center,
            [],
            field_width=width,
            xray=xray,
            companions=companions,
            mesh_outline=mesh_outline,
            up_hint=up_hint or ((0, 1, 0) if preset == PLAN else (0, 0, 1)),
            labels=self.labels(cut) if labels is None else labels,
        )
        self.slot += 1
        # Place captions in the same order as their anchors across the sheet.
        ordered = sorted(spans, key=lambda s: project((s.start + s.end) / 2)[0])
        captions = []
        for span in spans:
            if span.dot:
                x, y = project(span.start)
                ET.SubElement(view, "circle", cx=f"{x:.2f}", cy=f"{y:.2f}", r="3.5", fill=INK)
        for i, span in enumerate(ordered):
            a, b = sorted((project(p) for p in (span.start, span.end)), key=lambda p: (round(p[0], 4), -p[1]))
            run = b - a
            if np.linalg.norm(run) < 1e-5:
                raise ValueError(f"{title}: {span.label} is end-on")
            if span.inline:
                annotate(view, span.label, (span.start, span.end), project, 0)
                continue
            normal = np.array([run[1], -run[0]]) / np.linalg.norm(run)
            top = (a[1] + b[1]) / 2 < HEIGHT / 2
            margin = min(WIDTH / 2, len(span.label) * 4.3 + 12)
            x = np.clip((i + 0.5) * WIDTH / len(ordered), margin, WIDTH - margin)
            caption = np.array([x, 37 if top else HEIGHT - 25])
            for prev, half_width in captions:
                if abs(x - prev[0]) < margin + half_width and abs(caption[1] - prev[1]) < 21:
                    caption[1] += 24 if top else -24
            captions.append((caption.copy(), margin))
            offset = span.offset if ((caption - (a + b) / 2) @ normal > 0) != span.flip else -span.offset
            annotate(view, span.label, (span.start, span.end), project, offset, caption)
        return view, project

    def assembly(self, center, preset=FRONT_LEFT, width=FIELD_WIDTH, spans=(), up_hint=None):
        cut, *others = self.cuts.values()
        bodies = [
            (c.timber.ticket.path, c.render_timber_with_cuts_csg_local(), c.timber.transform) for c in others
        ]
        bodies.extend((k, a.get_csg_local(), a.transform, "accessory") for k, a in (self.accessories or {}).items())
        # A sheet of the assembly alone labels every timber on it.
        labels = self.labels(*self.cuts.values()) if self.panels == 1 else None
        return self.view("Assembled joint", cut, preset, center, *spans, width=width, companions=bodies, labels=labels,
                         up_hint=up_hint)


def plain(plate, *, brace=False, miter=False, angle=False):
    """Draw the assembled joint alone, with no measurements; a miter in plan, with `angle` between its centerlines."""
    cuts = list(plate.cuts.values())
    center = (0.055, 0.55, 0) if brace else (0, 0, 0)
    if miter:
        view, project = plate.assembly(center, PLAN, width=OVERVIEW)
        if angle:
            vertex = np.array(center)
            directions = [as_ndarray(c.timber.get_length_direction_global()) for c in cuts]
            first, second = (project(vertex + 0.3 * d) for d in directions)
            between = sum(directions) / np.linalg.norm(sum(directions))
            caption = project(vertex + 0.13 * between) + (0, 5)
            annotate_plan_angle(view, "corner_angle", project(vertex), first, second, caption, both=True, radius=70)
    else:
        plate.assembly(center, width=OVERVIEW)


def cross_lap(plate, *, house=False):
    """Draw each notch from the side that shows its floor, with its length along the timber and its share of the overlap."""
    first, second = plate.cuts.values()
    depth = node(first, "lap_depth_plane")
    plane = plane_of(primitive_features(first, depth)["lap_depth"])
    normal = as_ndarray(plane.normal)
    # The waste occupies the side opposite the half-space in the cutter difference.
    first_side = "right" if normal[2] > 0 else "left"
    second_side = "left" if first_side == "right" else "right"

    def notch(cut, side, name):
        floor = plane_of(primitive_features(cut, node(cut, "lap_depth_plane"))["lap_depth"])
        cutter = primitive_features(cut, node(cut, "crossing_timber"))
        left = plane_of(cutter["crossing_front"])
        right = plane_of(cutter["crossing_back"])
        front = stock_plane(cut, "front")
        outside = as_ndarray(front.normal) + as_ndarray(stock_plane(cut, side).normal)
        preset = max(
            (BACK_RIGHT, FRONT_LEFT, FRONT_RIGHT, BELOW, (-1, -1, -1), (1, -1, -1)),
            key=lambda direction: outside @ direction,
        )
        edge = intersect_planes(floor, front)
        a, b = (crossing(edge, face) for face in (left, right))
        plate.view(
            name,
            cut,
            preset,
            (a + b) / 2 - as_ndarray(stock_plane(cut, "front").normal) * float(cut.timber.size[1]) / 2,
            Span(
                "crossing timber width"
                if np.isclose(abs(as_ndarray(left.normal) @ as_ndarray(stock_plane(cut, "front").normal)), 0)
                else "notch length",
                a,
                b,
                flip=house,
            ),
            axis_span(
                "overlap" if house else "overlap × cut_ratio" if cut is first else "overlap × (1 − cut_ratio)",
                a,
                stock_plane(cut, side),
            ),
        )

    if house:
        plate.assembly((0, 0, 0.025))
    notch(first, first_side, "Housing" if house else "First notch")
    if not house:
        notch(second, second_side, "Second notch")


def mouthed_cross_lap(plate, *, cog=False):
    """Draw the assembly, then each mouth with its width on the cut face; the cog's second timber from below, across its neck."""
    first, second = plate.cuts.values()

    def walls(cut):
        cutter = primitive_features(cut, node(cut, "crossing_timber"))
        return [plane_of(cutter[name]) for name in ("crossing_front", "crossing_back")]

    def floor(cut):
        return plane_of(primitive_features(cut, node(cut, "lap_depth_plane"))["lap_depth"])

    def nearest(planes, preset):
        return max(planes, key=lambda plane: as_ndarray(plane.point) @ preset)

    def mouth(name, cut, preset, face, walls, ends, floor, width, depth):
        """Dimension a mouth on the cut face, between its walls at the nearer of the two `ends` planes."""
        a, b = (crossing(intersect_planes(wall, face), nearest(ends, preset)) for wall in walls)
        spans = [Span(width, a, b)]
        if depth:
            corner = max((a, b), key=lambda point: point @ preset)
            spans.append(axis_span(depth, corner, floor))
        plate.view(name, cut, preset, (a + b) / 2, *spans)

    plate.assembly((0, 0, 0.025), FRONT_LEFT if cog else OFF_DIAGONAL)
    first_sides = [stock_plane(first, "front"), stock_plane(first, "back")]
    if cog:
        mouth("Mouth", first, FRONT_LEFT, stock_plane(first, "right"), walls(first), first_sides, floor(first),
              "timber_1_mouth_width", "overlap")
        mouth("Second timber", second, (-1, -1, -1), stock_plane(second, "left"), walls(first), first_sides, None,
              "timber_1_mouth_width", None)
    else:
        mouth("First mouth", first, OFF_DIAGONAL, stock_plane(first, "right"), walls(first), walls(second),
              floor(first), "timber_1_mouth_width", "overlap × cut_ratio")
        mouth("Second mouth", second, (-2, -1, -1), stock_plane(second, "left"), walls(second), walls(first),
              floor(second), "timber_2_mouth_width", "overlap × (1 − cut_ratio)")


def splice_lap(p):
    """Draw the first lap with lap_length, and the mating lap rolled 90° to fit it, with lap_depth at its shoulder."""
    a, b = p.cuts.values()
    v, w = corners(a, "lap_cut"), corners(b, "lap_cut")
    p.view("First lap", a, BACK_RIGHT, (v[0] + v[4]) / 2, Span("lap_length", v[0], v[4]))
    # The removed section of the mating lap equals the retained section of the first.
    for i in (1, 3):
        edge = w[i] - w[0]
        widths = [
            abs(
                (as_ndarray(stock_plane(b, s1).point) - as_ndarray(stock_plane(b, s2).point))
                @ (edge / np.linalg.norm(edge))
            )
            for s1, s2 in [("right", "left"), ("front", "back")]
        ]
        if np.linalg.norm(edge) < max(widths) - 1e-8:
            p.view("Mating lap", b, (-1, 1, 1), (w[i] + w[4]) / 2, Span("lap_depth", w[i + 4], w[4], inline=True))
            break
    else:
        raise ValueError("The mating section must be shallower than the stock")


def housed(p):
    """Draw the housed end with its width and length, and the socket with its depth and the shoulder inset measured from the bottom."""
    a, b = p.cuts.values()
    v = corners(a, "housing")
    w = corners(b, "shoulder_notch_relief")
    p.view(
        "Housed end",
        a,
        BACK_RIGHT,
        (v[4] + v[2]) / 2,
        Span("housing_width", v[6], v[7], flip=True),
        Span("housing_length", v[5], v[6]),
    )
    p.view(
        "Recessed socket",
        b,
        FRONT_LEFT,
        (0, -0.025, 0),
        Span("housing_depth", v[4], v[0]),
        axis_span("receiving_timber_shoulder_inset", w[2], stock_plane(b, "front"), offset=0),
    )


def fingers(p, *, splice=False):
    """Draw one finger labelled finger_width/finger_count on its center, and the splice's finger length and taper in plan."""
    a, b = p.cuts.values()
    v = corners(a, "slot_2")
    finger = corners(b, "slot_3")
    width_label = "finger_width/finger_count\n(provide one or the other)"
    if splice:
        mid1, mid2 = (finger[0] + finger[3]) / 2, (finger[1] + finger[2]) / 2
        root, tip = v[1], v[2]
        square = tip.copy()
        square[1] = root[1]
        p.view(
            "Finger pitch at mid-length",
            a,
            PLAN,
            (0, 0, 0),
            Span(width_label, mid1, mid2, inline=True),
            Span("finger_length", root, square),
            width=BOARD_DETAIL,
        )
        view, project = p.view("Taper at the flank", b, PLAN, (0, 0, 0), width=BOARD_DETAIL)
        # The corresponding slot on the second member is the finger on the first.
        t = finger
        q = t[0].copy()
        q[0] = t[3][0]
        annotate_plan_angle(view, "taper_angle", project(t[0]), project(q), project(t[3]), (365, 60))
    else:
        p.view(
            "First board",
            a,
            FRONT_LEFT,
            (0, 0, 0),
            Span(width_label, (finger[4] + finger[7]) / 2, (finger[5] + finger[6]) / 2, inline=True),
            width=BOARD_DETAIL,
        )
        w = finger
        p.view(
            "Mating board",
            b,
            FRONT_LEFT,
            (0, 0, 0),
            Span("mating board thickness", w[5], w[1]),
            width=BOARD_DETAIL,
        )


def wedged(p):
    """Draw the assembly, the flared tenon, the mortise's flare in X-ray and the loose wedge in plan."""
    a, b = p.cuts.values()
    v = corners(a, "tenon")
    p.assembly((0, 0, 0), width=OVERVIEW)
    p.view(
        "Flared tenon",
        a,
        BACK_RIGHT,
        (0, 0, 0),
        Span("tenon_depth", v[2], v[1]),
        Span("tenon_size[0]", v[1], v[5]),
        Span("tenon_size[1]", v[2], v[3]),
    )
    w = corners(b, "mortise_hole")
    widened = w[3].copy()
    widened[0] = w[0][0]
    p.view("Mortise flare", b, FRONT_LEFT, (0, 0, 0), Span("dovetail_depth", w[3], widened), xray=True)
    wedge = p.accessories["wedge"]
    points = accessory_points(wedge)
    view, project = p.view(
        "Loose wedge · plan",
        wedge,
        PLAN,
        (points[0] + points[2]) / 2,
        Span("wedge tip width", points[2], points[3]),
    )
    reference = points[1] + points[3] - points[0]
    annotate_plan_angle(view, "wedge_angle", project(points[1]), project(reference), project(points[2]), (398, 87))


def tusked(p):
    """Draw the assembly, the tenon's section, how far it projects in plan, and the loose tusk from the side with tusk_small_width on the tusk itself."""
    a, b = p.cuts.values()
    v = corners(a, "tenon")
    p.assembly((0, 0.065, 0), width=OVERVIEW)
    p.view(
        "Projecting tenon",
        a,
        BACK_RIGHT,
        (0, 0.06, 0),
        Span("tenon_width_relative_to_joint", v[7], v[4]),
        Span("tenon_height_relative_to_joint", v[4], v[5]),
    )
    w = corners(a, "tusk_hole")
    cheek = plane_of(primitive_features(a, node(a, "tenon"))["tenon_right"])
    hole = [foot_on_plane(w[i], cheek) for i in (0, 4)]
    p.view(
        "Projection beyond receiver",
        a,
        PLAN,
        (0, 0.11, 0),
        axis_span("tenon_length_past_opposite_shoulder", v[4], stock_plane(b, "back")),
        Span("tusk_thickness", *hole),
    )
    tusk = p.accessories["tusk"]
    v = accessory_points(tusk)
    exit_cheek = plane_of(primitive_features(a, node(a, "tenon"))["tenon_left"])
    tip = axis_span("tusk_tip_stickout", v[2], exit_cheek)
    sloping_edge = Line(create_v3(*(v[1] - v[2])), create_v3(*v[2]))
    width_end = crossing(sloping_edge, exit_cheek)
    width_start = foot_on_plane(v[3], exit_cheek)
    view, project = p.view(
        "Loose tusk · side",
        tusk,
        END,
        (v[0] + v[2]) / 2,
        tip,
        Span("tusk_small_width", width_start, width_end, inline=True),
    )
    annotate_plan_angle(view, "tusk_angle", project(v[1]), project(v[1] + v[3] - v[0]), project(v[2]), (399, 87))


def _inches(x, y, z):
    return np.array([x, y, z]) * 0.0254


def _side_companions(p, main):
    """Return every member but the timber `main`, as companions of a view of it."""
    bodies = [(c.timber.ticket.path, c.render_timber_with_cuts_csg_local(), c.timber.transform)
              for c in p.cuts.values() if c is not main]
    bodies.extend((k, a.get_csg_local(), a.transform, "accessory") for k, a in p.accessories.items())
    return bodies


def _wedge_angle(view, project, points):
    """Mark the angle between a wedge's flat face and its sloped one, at its thin end."""
    back, tip, tip_top, back_top = (points[i] for i in range(4))
    level = tip_top + (back - tip)
    annotate_plan_angle(view, "wedge_angle", project(tip_top), project(level), project(back_top), (399, 87))


def nuki(p):
    """Draw the assembly, then the notched nuki, the mortise and the wedges in place, each from the side, the post in X-ray."""
    post, rail = p.cuts.values()
    p.assembly(_inches(0, 0, 15), width=OVERVIEW)
    p.view(
        "Notched nuki · side",
        rail,
        SIDE,
        _inches(0, 0, 15),
        Span("notch_depth", _inches(-2, -0.75, 13), _inches(-2, -0.75, 13.8), inline=True),
        Span("notch_width", _inches(-2, -0.75, 13.8), _inches(2, -0.75, 13.8)),
        width=0.30,
    )
    p.view(
        "Mortise · side",
        post,
        SIDE,
        _inches(0, 0, 16),
        Span("notch_width", _inches(-2, -2.5, 13.8), _inches(2, -2.5, 13.8)),
        width=0.30,
        xray=True,
    )
    wedge = p.accessories["wedge_on_nuki"]
    points = accessory_points(wedge)
    front = np.array([0, -0.75 * 0.0254, 0])
    view, project = p.view(
        "Wedges · side",
        post,
        SIDE,
        _inches(0, 0, 17.5),
        Span("wedge_back_stickout", _inches(-3.5, -0.75, 17), _inches(-2.5, -0.75, 17)),
        Span("wedge_front_stickout", _inches(2.5, -0.75, 17), _inches(3, -0.75, 17)),
        Span("wedge_small_width", _inches(2.5, -0.75, 17), _inches(2.5, -0.75, 17.8), inline=True),
        width=0.22,
        xray=True,
        companions=_side_companions(p, post),
    )
    _wedge_angle(view, project, points)


def nuki_end(p):
    """Draw the assembly, then the nuki's end, the mortise and the wedge in place, each from the side, the post in X-ray."""
    rail, post = p.cuts.values()
    tip = -5 / 6
    p.assembly(_inches(2, 0, 15.5), preset=FRONT_RIGHT, width=OVERVIEW)
    p.view(
        "Nuki end · side",
        rail,
        SIDE,
        _inches(2, 0, 15),
        Span("tenon_depth", _inches(tip, -0.75, 17), _inches(2.5, -0.75, 17)),
        Span("dovetail_depth", _inches(2.5, -0.75, 13), _inches(2.5, -0.75, 13.8)),
        width=0.30,
    )
    p.view("Mortise · side", post, SIDE, _inches(0, 0, 15.5), width=0.30, xray=True)
    points = accessory_points(p.accessories["wedge"])
    view, project = p.view(
        "Wedge · side",
        post,
        SIDE,
        _inches(1.5, 0, 16.5),
        Span("wedge_back_extra_length", _inches(2.5, -0.75, 17), _inches(3.3, -0.75, 17)),
        width=0.26,
        xray=True,
        companions=_side_companions(p, post),
    )
    level = points[2] + (points[0] - points[3])
    annotate_plan_angle(view, "wedge_angle", project(points[2]), project(level), project(points[1]), (150, 60))


def rice(p):
    """Draw the assembly, both post tenons labelled tenon_size, the rail tenon turned to show its distance from the outer face, and the post in plan."""
    post, rail, receiver = p.cuts.values()
    p.assembly((0.05, 0.05, -0.05))
    u = corners(post, "long_tenon")
    short = corners(post, "short_tenon")
    p.view(
        "Post tenons",
        post,
        BACK_RIGHT,
        (0.05, 0.05, -0.04),
        Span("tenon_size[0]", u[1], u[0]),
        Span("tenon_size[1]", u[0], u[3]),
        Span("tenon_size[0]", short[0], short[3]),
        Span("tenon_size[1]", short[0], short[1]),
    )
    v = corners(rail, "rail_tenon")
    # The rail inset is measured down from the top of the joint.
    top = next(
        stock_plane(rail, s)
        for s in ("right", "left", "front", "back")
        if as_ndarray(stock_plane(rail, s).normal)[2] > 0.99
    )
    p.view(
        "Rail tenon",
        rail,
        FRONT_RIGHT,
        (0.065, 0.025, -0.05),
        axis_span("timber_2_tenon_distance_from_outer_face", v[0], top),
    )
    # In plan the post shows the outside faces used to lay out its tenons.
    outside = next(
        stock_plane(post, s)
        for s in ("right", "left", "front", "back")
        if as_ndarray(stock_plane(post, s).normal)[0] < -0.99
    )
    cheek = corners(post, "x_cheek")
    p.view(
        "Post layout · plan",
        post,
        PLAN,
        (0.05, 0.05, 0),
        axis_span("timber_1_tenon_distance_from_outer_faces", u[3], outside),
        Span("timber1_miter_thickness", cheek[0], cheek[1]),
    )


def splined(p, *, stubs=False):
    """Draw the assembly and the butt timber's slot with slot_depth on the cut surface; then the spline and receiver slot, or the stub tenon and its mortises."""
    r, a, b = p.cuts.values()
    p.assembly((0, 0, 0), width=OVERVIEW)
    v = corners(a, "spline_slot")
    slot_depth = Span("slot_depth", v[0], v[3])
    if not stubs:
        # Project the slot onto the shoulder at the open end of the butt timber.
        shoulder = stock_plane(r, "front")
        slot_depth = Span("slot_depth", foot_on_plane(v[0], shoulder), foot_on_plane(v[3], shoulder), inline=True)
    p.view(
        "Spline slot in butt timber",
        a,
        BACK_RIGHT,
        (0, -0.17, 0),
        slot_depth,
        Span("slot_thickness", v[0], v[1]),
        width=OVERVIEW,
    )
    if stubs:
        t = corners(a, "stubby_tenon_0")
        p.view(
            "First stub tenon",
            a,
            BACK_RIGHT,
            (0, -0.072, 0),
            Span("length", t[0], t[4]),
            Span("size[0]", t[0], t[1]),
            Span("size[1]", t[0], t[3]),
        )
        m = corners(r, "stubby_mortise_butt_timber_1_0")
        p.view(
            "Stub mortises",
            r,
            FRONT_LEFT,
            (0, -0.05, 0),
            Span("length + mortise_extra_depth", m[3], m[7]),
            xray=True,
        )
    else:
        spline = p.accessories["spline"]
        xyz = accessory_points(spline)
        p.view(
            "Loose spline",
            spline,
            BACK_RIGHT,
            (xyz[0] + xyz[6]) / 2,
            Span("spline_length", xyz[0], xyz[4]),
            width=OVERVIEW,
        )
        # Show the receiver's actual section at its entry face.
        w = corners(r, "spline_slot")
        entry = stock_plane(r, "front")
        left, right = [foot_on_plane(w[i], entry) for i in (0, 3)]
        p.view(
            "Receiver slot section",
            r,
            FRONT_LEFT,
            (0.04, -0.05, 0),
            Span("slot_depth + spline_extra_depth", left, right),
        )


def fork_butt(p):
    """Draw the tongue with its thickness, and the fork with what is left of the stock either side of it."""
    a, b = p.cuts.values()
    slot = node(b, "fork_slot")
    fs = primitive_features(b, slot)
    # The two planes normal to Z bound the tongue slot through the end of the fork.
    planes = [
        plane_of(h)
        for h in fs.values()
        if h.feature.name.startswith("side.") and abs(as_ndarray(plane_of(h).normal)[2]) > 0.99
    ]
    pts = [
        foot_on_plane(np.array([float(b.timber.size[1]) / 2, -float(a.timber.size[1]) / 2, 0]), f) for f in planes
    ]
    p.view("Receiving tongue", a, FRONT_LEFT, (0, 0, 0), Span("tongue_thickness", *pts))
    # Measure the fork's upper finger at its tip.
    end = canonical.create_canonical_example_butt_joint_timbers().butt_timber_end
    along = as_ndarray(b.timber.get_face_direction_global(end))
    upper = max(pts, key=lambda pt: pt[2])
    tip = upper + along * ((world_points(b) - upper) @ along).max()
    p.view(
        "Mating fork",
        b,
        BACK_RIGHT,
        (0, 0, 0),
        axis_span("(stock thickness − tongue_thickness) / 2", tip, stock_plane(b, "right")),
    )


def round_tenon_example():
    """The basic round tenon at one and a half times its diameter."""
    arrangement = canonical.create_canonical_example_butt_joint_timbers()
    size, length, face = _basic_tenon_dimensions(arrangement, round_tenon=True)
    return cut_round_mortise_and_tenon_joint(
        arrangement, diameter=size[0] * 3 / 2, tenon_length=length, mortise_depth=length,
        set_mortise_shoulder_parallel_to_face=face,
        mortise_shoulder_distance_from_centerline_or_centerplane=arrangement.receiving_timber.get_size_in_face_normal_axis(face) / 2)


def angled_tenon(p, *, corner=False, round_profile=False):
    """Draw the tenon with its section and length, and the mortise in X-ray along the insertion axis, both from the side the tenon enters."""
    a, b = p.cuts.values()
    axis = as_ndarray(a.timber.get_face_direction_global(TimberEnd.BOTTOM))
    shoulder = plane_of(primitive_features(a, node(a, "shoulder"))["shoulder"])
    if round_profile:
        n = node(a, "tenon")
        center = as_ndarray(a.timber.transform.local_to_global(n.position))
        tip = as_ndarray(a.timber.transform.local_to_global(n.position + n.axis_direction * n.end_distance))
        axis = (tip - center) / np.linalg.norm(tip - center)
        across = as_ndarray(a.timber.get_width_direction_global()) * float(n.radius)
        profile = [Span("diameter", tip - across, tip + across, inline=True)]
    else:
        v = corners(a, "tenon")
        tip = (v[4] + v[6]) / 2
        center = crossing(Line(create_v3(*axis), create_v3(*tip)), shoulder)
        if corner:
            profile = [
                Span("tenon_height_relative_to_joint", v[4], v[5]),
                Span("tenon_width_relative_to_joint", v[5], v[6]),
            ]
        else:
            # These two edges meet at the forward, upper corner of the tenon tip.
            profile = [Span("tenon_size[0]", v[4], v[5]), Span("tenon_size[1]", v[7], v[4])]
    preset = BACK_RIGHT if corner else ANGLED_TENON_VIEW
    p.view(
        "Tenon and shoulder",
        a,
        FRONT_LEFT if corner else preset,
        (center + tip) / 2,
        *profile,
        Span("tenon_length", center, tip),
    )
    bore = node(b, "mortise_hole")
    if round_profile:
        floor = as_ndarray(
            b.timber.transform.local_to_global(bore.position + bore.end_distance * bore.axis_direction)
        )
    else:
        floor_plane = plane_of(primitive_features(b, bore)["mortise_bottom"])
        floor = crossing(Line(create_v3(*axis), create_v3(*center)), floor_plane)
    p.view(
        "Mortise along insertion axis",
        b,
        preset,
        (center + floor) / 2,
        Span("mortise_depth", center, floor),
        xray=True,
    )


def board_dovetails(p, *, blind=False):
    """Draw the tails end on with one tail's small width and angle, and the socket: bare when through, with its depth on the end surface when blind."""
    a, b = p.cuts.values()
    v = corners(a, "dovetails", only_child=True)
    w = corners(b, "dovetail_sockets", only_child=True)
    neck, tip = v[0], v[3]
    square = tip.copy()
    square[2] = neck[2]
    view, project = p.view("Tail layout", a, END, (neck + v[2]) / 2, Span("dovetails[0].small_width", v[0], v[1]))
    annotate_plan_angle(view, "dovetails[0].angle", project(neck), project(square), project(tip), (396, 55))
    spans = []
    if blind:
        socket_floor = w[7]
        end_face = socket_floor + ((w[4] + w[5]) - (w[6] + w[7])) / 2
        spans.append(Span("dovetails[0].depth", end_face, socket_floor, inline=True))
    p.view("Blind socket" if blind else "Through socket", b, FRONT_LEFT, (w[0] + w[6]) / 2, *spans)


def necked_corner(p, *, name):
    """Draw the hammerhead or gooseneck end on with its widths, head length and depth, and its bare socket."""
    a, b = p.cuts.values()
    neck, head = (corners_of(a, piece) for piece in csg_children(node(a, name + "s")))
    w = corners_of(b, list(csg_children(node(b, name + "_sockets")))[1])
    into = (neck[1] - neck[0]) / np.linalg.norm(neck[1] - neck[0])
    hammer = name == "hammerhead"
    size = "hammer" if hammer else "gooseneck"
    left, right = (head[4], head[3]) if hammer else (head[0], head[1])
    tip = head[3] if hammer else head[2]
    head_length = (tip - head[0]) @ into
    depth = (tip - neck[0]) @ into
    left_tip = left + into * ((tip - left) @ into)
    right_tip = right + into * ((tip - right) @ into)
    p.view(name.capitalize() + " · end", a, END, (neck[0] + neck[3] + left_tip + right_tip) / 4,
           Span(f"{name}.{size}_small_width", neck[3], neck[0]),
           Span(f"{name}.{size}_large_width", left, right),
           Span(f"{name}.{size}_head_length", left_tip - into * head_length, left_tip),
           Span(f"{name}.{'hammer_total_length' if hammer else 'gooseneck_length'}", right_tip - into * depth, right_tip))
    p.view("Socket", b, FRONT_LEFT, sum(w.values()) / len(w))


def board_edge(p):
    """Draw the tongue and the groove at the boards' ends, each with its depth, the groove with the tongue's width."""
    a, b = p.cuts.values()
    v = corners(a, "tongue_top_remove")
    w = corners(b, "groove")
    p.view("Tongue at board end", a, (1, 1, -1), v[3], Span("tongue_depth", v[2], v[3]), width=BOARD_DETAIL)
    p.view(
        "Groove at board end",
        b,
        (1, 1, -1),
        w[1],
        Span("tongue_width", w[0], w[3]),
        Span("tongue_depth + groove_extra_depth", w[1], w[0]),
        width=BOARD_DETAIL,
    )


def sliding(p):
    """Draw the tongue's end with its small width, depth and angle, and the housing with its width on the board's surface."""
    a, b = p.cuts.values()
    v = corners(a, "dovetail_tongue_profile")
    w = corners(b, "dovetail_housing")
    opening = max(
        TimberLongFace, key=lambda face: as_ndarray(b.timber.get_face_direction_global(face)) @ (w[5] - w[1])
    )
    end_face = Plane(
        b.timber.get_face_direction_global(opening), get_center_point_on_face_global(opening, b.timber)
    )
    lip = [foot_on_plane(w[i], end_face) for i in (1, 2)]
    base = (v[0] + v[3]) / 2
    tip = (v[1] + v[2]) / 2
    view, project = p.view(
        "Sliding tongue · end",
        a,
        (-1, -1, 1),
        base,
        Span("dovetail_small_width", v[0], v[3]),
        Span("dovetail_depth", base, tip),
        width=BOARD_DETAIL / 2,
    )
    square = v[0] + (tip - base)
    annotate_plan_angle(view, "dovetail_angle", project(v[0]), project(square), project(v[1]), (420, 90))
    p.view(
        "Sliding housing",
        b,
        BACK_RIGHT,
        np.mean(lip, axis=0),
        Span("dovetail_small_width + 2 × dovetail_depth × tan(dovetail_angle)", *lip, offset=0),
        width=BOARD_DETAIL,
    )


def decoration(p, kind):
    """Draw the finished end, and its profile end on with the arc's measures."""
    (a,) = p.cuts.values()
    end = as_ndarray(
        a.timber.get_bottom_position_global() + a.timber.length * a.timber.get_length_direction_global()
    )
    if kind == "rounded-end":
        cyl = node(a, "rounded_end_arc")
        center = as_ndarray(a.timber.transform.local_to_global(cyl.position))
        center[0] += float(a.timber.size[0]) / 2
        dims = [
            Span("radius", center, center + [0, float(cyl.radius), 0], dot=True),
            Span("distance_from_end", center, center + [0, 0, end[2] - center[2]], dot=True),
        ]
    else:
        cyl = node(a, "scallop_arc")
        c = as_ndarray(a.timber.transform.local_to_global(cyl.position))
        outer = -float(a.timber.size[1]) / 2
        radius = float(cyl.radius)
        height = c[1] + radius - outer
        length = np.sqrt(radius**2 - (outer - c[1]) ** 2)
        center = np.array([float(a.timber.size[0]) / 2, outer, end[2]])
        dims = [
            Span("scallop_height", center, center + [0, height, 0]),
            Span("scallop_length", center, center - [0, 0, length]),
        ]
    p.view("Finished end", a, FRONT_RIGHT, end - [0, 0, 0.05], width=FIELD_WIDTH, mesh_outline=True)
    focus = (dims[1].end + center) / 2 if kind == "scallop" else center
    p.view("Profile", a, END, focus, *dims, mesh_outline=True)


def roundover(p):
    """Draw the finished end, and its profile end on with the radius on one rounded edge."""
    (a,) = p.cuts.values()
    half_width, half_height = (float(size) / 2 for size in a.timber.size)
    end = np.array([0, 0, float(a.timber.length)])
    radius = min(half_width, half_height) / 2
    corner = end + [half_width, half_height, 0]
    p.view("Finished end", a, FRONT_RIGHT, end - [0, 0, 0.05], width=FIELD_WIDTH, mesh_outline=True)
    p.view("Profile", a, END, end + [half_width, 0, -0.03], Span("radius", corner - [0, radius, 0], corner), mesh_outline=True)


def profiled_end(p):
    """Draw the carved end, and its profile square on to the path. The path takes no single measure."""
    (a,) = p.cuts.values()
    corner = np.array([float(a.timber.size[0]) / 2, 0, 0])
    p.view("Finished end", a, (1, -1, -1), corner + [0, 0, 0.05], width=FIELD_WIDTH, mesh_outline=True)
    p.view("Profile of cut_path", a, SIDE, corner + [-0.04, 0, 0.05], mesh_outline=True)


def angled_end(p):
    """Draw the finished end, and front_face square on with the cut's place on the centerline and its angle."""
    (a,) = p.cuts.values()
    half_width, half_height = (float(size) / 2 for size in a.timber.size)
    end = np.array([0, half_height, float(a.timber.length)])
    # The cut's line on the front face, from the finished surface.
    front = [point for point in world_points(a) if np.isclose(point[1], half_height) and point[2] > end[2] - 0.3]
    low, high = min(front, key=lambda point: point[2]), max(front, key=lambda point: point[2])
    on_centerline = (low + high) / 2
    p.view("Finished end", a, BACK_RIGHT, end - [0, half_height, 0.05], width=FIELD_WIDTH, mesh_outline=True)
    view, project = p.view("front_face", a, TENON_END, on_centerline, Span("position_from_end", end, on_centerline, dot=True),
                           mesh_outline=True)
    square = on_centerline + np.sign(high[0] - low[0]) * np.array([0.09, 0, 0])
    annotate_plan_angle(view, "angle", project(on_centerline), project(square), project(high),
                        project(on_centerline) + (np.sign(project(square)[0] - project(on_centerline)[0]) * 150, -60))


def arc_cutout(p):
    """Draw the arch in the timber, and its profile square on with its length, height and place along the timber."""
    (a,) = p.cuts.values()
    half_width, half_height = (float(size) / 2 for size in a.timber.size)
    points = world_points(a)
    # The arch is the only cut: its crown is the finished surface's point furthest in from the cut face.
    inside = [point for point in points if 0.01 < point[2] < float(a.timber.length) - 0.01 and abs(point[1]) < half_height - 1e-6]
    crown = min(inside, key=lambda point: abs(point[1]))
    face = -half_height if crown[1] < 0 else half_height
    ends = sorted(point[2] for point in points if np.isclose(point[1], face) and 0.01 < point[2] < float(a.timber.length) - 0.01)
    side = np.array([half_width, face, 0])
    middle = side + [0, 0, (ends[0] + ends[-1]) / 2]
    p.view("Finished arch", a, (1, -1, -1), middle, width=1.0, mesh_outline=True)
    p.view("Profile", a, END, middle + [0, half_height * np.sign(-face), -0.15],
           Span("arc_length", side + [0, 0, ends[0]], side + [0, 0, ends[-1]]),
           Span("arc_height", middle, middle + [0, crown[1] - face, 0], dot=True),
           Span("position_from_bottom", side, middle, offset=60),
           width=1.45, mesh_outline=True)


def accessory_points(accessory):
    body = accessory.get_csg_local()
    if hasattr(body, "base"):
        body = body.base
    return {
        int(f.name[7:]): as_ndarray(accessory.transform.local_to_global(f.locate_simple_unbounded(body).position))
        for f in body.get_declared_features()
        if f.name.startswith("corner.")
    }


def free_dovetail(p, *, tapered=False):
    """Draw the tongue's section with the FreeDovetailShape's depth, width and angle, and the socket turned so the dovetail shape shows, with the taper angle if tapered."""
    post, beam = p.cuts.values()
    v = corners(post, "dovetail")
    back, front = (v[0] + v[1]) / 2, (v[4] + v[5]) / 2
    post_axis = Line(post.timber.get_length_direction_global(), post.timber.get_bottom_position_global())
    neck_plane = Plane(post.timber.get_length_direction_global(), create_v3(*back))
    center = crossing(post_axis, neck_plane)
    fraction = ((center - back) @ (front - back)) / np.dot(front - back, front - back)
    mid_left, mid_right = (v[i] + fraction * (v[i + 4] - v[i]) for i in (0, 1))
    depth = (v[2] + v[3]) / 2
    view, project = p.view(
        "Tongue section", post, SIDE, center, Span("dovetail.depth", back, depth), Span("dovetail.width", mid_left, mid_right)
    )
    square = v[1] + (depth - back)
    annotate_plan_angle(view, "dovetail.dovetail_angle", project(v[1]), project(square), project(v[2]), (394, 108))
    view, project = p.view("Dovetail socket", beam, FRONT_RIGHT, center, width=FIELD_WIDTH)
    if tapered:
        ref = v[1] + (front - back)
        annotate_plan_angle(
            view,
            "dovetail.taper_angle",
            v[1][:2],
            ref[:2],
            v[5][:2],
            (414, 91),
            project=lambda xy: project(np.append(xy, v[1][2])),
        )


def grooved_frame(p):
    """Draw the whole frame from the side, and the bottom rail's groove with its depth and the board's thickness on the surface."""
    rail = p.cuts["bottom_rail"]
    v = corners(rail, "board_groove")
    p.assembly((v[0] + v[6]) / 2, SIDE, width=1.8)
    # A groove follows the envelope of the inserted boards.
    floor = (v[0] + v[1]) / 2
    front = (v[2] + v[3]) / 2
    inside = next(
        stock_plane(rail, s)
        for s in ("right", "left", "front", "back")
        if as_ndarray(stock_plane(rail, s).normal)[2] > 0.99
    )
    p.view(
        "Groove in bottom rail",
        rail,
        FRONT_RIGHT,
        floor,
        Span("board_thickness", foot_on_plane(floor, inside), foot_on_plane(front, inside), inline=True),
        axis_span("groove_depth", floor, inside),
        width=BOARD_DETAIL,
    )


def diagonal_keyed_splice_example():
    """The diagonal keyed splice on the canonical splice timbers, in proportion to their size."""
    arrangement = replace(canonical.create_canonical_example_splice_joint_timbers(),
                          front_face_on_timber1=TimberLongFace.FRONT, top_face_on_timber1=TimberLongFace.RIGHT)
    size = arrangement.timber1.get_size_in_face_normal_axis(TimberLongFace.FRONT)
    return cut_practice_blind_stub_tenoned_diagonal_keyed_splice_joint_on_aligned_timbers(
        arrangement, lap_length=3 * size, key_size=create_v2(size / 4, size / 8), stub_tenon_width=size / 8,
        stub_tenon_depth=size / 4, stub_tenon_distance_from_timber_1_faces=size / 8,
        joint_center_relative_to_timber1_end=3 * size / 2 + size / 4,
    )


def diagonal_keyed_splice(p):
    """Draw the assembly and both halves from one side, turned so the first half's cut faces the reader, with lap_length;
    then its stub tenon, its key slot and the loose key, each with its sizes."""
    first, second = p.cuts.values()
    (key,) = p.accessories.values()
    timber = first.timber
    axis = as_ndarray(timber.get_length_direction_global())
    front = as_ndarray(timber.get_face_direction_global(TimberLongFace.FRONT.to.face()))
    top = as_ndarray(timber.get_face_direction_global(TimberLongFace.RIGHT.to.face()))
    size = float(timber.get_size_in_face_normal_axis(TimberLongFace.FRONT))
    height = float(timber.get_size_in_face_normal_axis(TimberLongFace.RIGHT))
    # The example's sizes, as diagonal_keyed_splice_example gives them.
    lap, key_along, stub_width, stub_depth, inset = 3 * size, size / 4, size / 8, size / 4, size / 8
    # stub_tenon_distance_from_timber_1_faces is not drawn: the tenon hides the ledge it leaves.
    end = as_ndarray(timber.get_bottom_position_global()) + float(timber.length) * axis
    center = end - (lap / 2 + size / 4) * axis
    # The split plane holds the timber's axis and this diagonal, which the key runs along.
    diagonal = size * front - height * top
    reach = np.linalg.norm(diagonal) / 2
    diagonal /= 2 * reach
    # The halves are the same part, half a turn about the diagonal apart: turn the usual view with them.
    toward, up = (2 * (v @ diagonal) * diagonal - v for v in (np.array(FRONT_LEFT, float), np.array((0.0, 0.0, 1.0))))
    turned = dict(up_hint=tuple(up))
    # The seam along the long edge nearer the reader.
    seam = center + diagonal * reach * np.sign(diagonal @ toward)
    p.assembly(center, tuple(toward), width=OVERVIEW, **turned)
    p.view("First half", first, tuple(toward), center,
           Span("lap_length", seam - axis * lap / 2, seam + axis * lap / 2), width=OVERVIEW, **turned)
    p.view("Second half · as it meets the first", second, tuple(toward), center, width=OVERVIEW, **turned)

    def on_end(along, toward_front, toward_top):
        """Return a point `along` past the first half's end, at these distances from the timber's centerline."""
        return center + (lap / 2 + along) * axis + toward_front * front + toward_top * top

    # The L's leg under the top face, and the corner inside the L.
    leg = height / 2 - inset
    corner = (size / 2 - inset - stub_width, leg - stub_width)
    p.view(
        "Stub tenon", first, tuple(toward), on_end(stub_depth / 2, 0, leg / 2),
        Span("stub_tenon_width", on_end(stub_depth, 0, leg - stub_width), on_end(stub_depth, 0, leg), offset=0),
        Span("stub_tenon_depth", on_end(0, *corner), on_end(stub_depth, *corner)),
        width=0.26, **turned,
    )
    p.view("Key slot", first, tuple(toward), seam,
           Span("key_size[0]", seam - axis * key_along / 2, seam + axis * key_along / 2), width=0.3, **turned)
    points = accessory_points(key)
    # Corners 0 to 3 are one end of the key.
    out = points[0] - points[4]
    p.view("Loose key", key, tuple(out / np.linalg.norm(out) + 0.5 * axis + 0.5 * top), (points[0] + points[2]) / 2,
           Span("key_size[0]", points[0], points[1]), Span("key_size[1]", points[1], points[2]), width=0.16)


def keyed_lap(p):
    """Draw the assembly from the back right with the key's end sizes, then each timber alone."""
    first, second = p.cuts.values()
    # The key's end shows inside the corner: its four corners there, around the end face.
    (key,) = p.accessories.values()
    mesh = triangulate_cutcsg(adopt_csg(key.transform, Transform.identity(), key.get_csg_local())).mesh
    inward = sum(as_ndarray(c.timber.get_length_direction_global()) for c in (first, second))
    end = sorted(np.asarray(mesh.vertices), key=lambda v: v @ inward)[-4:]
    middle = sum(end) / 4
    side = np.cross(inward, (0, 0, 1))
    a, b, c, _ = sorted(end, key=lambda v: np.arctan2((v - middle)[2], (v - middle) @ side))
    long_edge, short_edge = sorted(((a, b), (b, c)), key=lambda e: -np.linalg.norm(e[1] - e[0]))
    p.assembly((0, 0, 0), BACK_RIGHT, spans=(Span("key_width", *long_edge), Span("key_thickness", *short_edge)))
    p.view("First timber", first, (-1, -2, 1), (0, 0, 0))
    p.view("Second timber", second, OFF_DIAGONAL, (0, 0, 0))


def keyed_butt_splice(p, *, name):
    """Draw the assembly, timber 1's socket, timber 2's socket from above with the key's widths and head length,
    and the loose key with its total length and depth."""
    first, second = p.cuts.values()
    (key,) = p.accessories.values()
    pieces = [corners_of(second, piece) for piece in csg_children(node(second, "key_sockets"))]
    into = as_ndarray(second.timber.get_length_direction_global())
    splice = as_ndarray(second.timber.get_bottom_position_global())
    hammer = name == "hammerhead"
    if hammer:
        neck, head = pieces
        waist, left, right, depth_edge = (neck[3], neck[0]), head[4], head[3], (head[3], head[9])
    else:
        (tail,) = pieces
        waist, left, right, depth_edge = (tail[0], tail[1]), tail[3], tail[2], (tail[2], tail[6])
    surface = (waist[0] + waist[1]) / 2
    length = (right - surface) @ into
    spans = [Span(f"{name}_key.{'hammer_' if hammer else ''}small_width", *waist)]
    if hammer:
        head_length = (left - head[0]) @ into
        spans += [Span("hammerhead_key.hammer_large_width", left, right),
                  Span("hammerhead_key.hammer_head_length", left - into * head_length, left)]
    p.assembly(surface, width=OVERVIEW)
    p.view("Timber 1 socket", first, BACK_RIGHT, surface)
    p.view("Timber 2 socket · from above", second, PLAN, surface + into * length / 2, *spans)
    p.view("Loose key", key, FRONT_LEFT, surface,
           Span(f"{name}_key.{'hammer_' if hammer else ''}total_length", left - into * 2 * length, left),
           Span(f"{name}_key.{'hammer_depth' if hammer else 'depth'}", *depth_edge))


# Each entry names the basic pattern, the plate filename and the layout used for it.
CATALOG = [
    (
        basic.example_basic_practice_simplified_rice_dumping_joint,
        "rice-dumpling",
        "Rice dumpling joint",
        rice,
        4,
    ),
    (basic.example_basic_miter_joint, "angled-miter", "Angled miter", partial(plain, miter=True, angle=True), 1),
    (basic.basic_plain_butt_angled, "angled-butt", "Angled butt joint", partial(plain, brace=True), 1),
    (basic.example_basic_butt_splice_joint, "butt-splice", "Butt splice", plain, 1),
    (basic.example_basic_dovetail_keyed_butt_splice_joint, "chigiri-tsugi", "Dovetail keyed butt splice",
     partial(keyed_butt_splice, name="dovetail"), 4),
    (basic.example_basic_hammerhead_keyed_butt_splice_joint, "hammerhead-keyed-butt-splice",
     "Hammerhead keyed butt splice", partial(keyed_butt_splice, name="hammerhead"), 4),
    (basic.basic_finger_corner, "finger-corner", "Box corner", fingers, 2),
    (basic.basic_finger_splice, "finger-splice", "Tapered finger splice", partial(fingers, splice=True), 2),
    (basic.example_basic_cross_lap_joint, "cross-lap", "Cross lap", cross_lap, 2),
    (basic.example_basic_house_joint, "cross-lap-house", "Cross-lap housing", partial(cross_lap, house=True), 2),
    (basic.example_basic_cross_lap_joint_with_mouths, "cross-lap-mouths", "Cross lap with narrowed mouths",
     mouthed_cross_lap, 3),
    (basic.example_basic_simple_cog_cross_lap_joint, "cog", "Cog", partial(mouthed_cross_lap, cog=True), 3),
    (basic.basic_corner_lap, "corner-lap", "Corner lap", cross_lap, 2),
    (basic.example_basic_mitered_and_keyed_lap_joint, "mitered-keyed-lap", "Mitered and keyed corner lap", keyed_lap, 3),
    (diagonal_keyed_splice_example, "diagonal-keyed-splice", "Diagonal keyed splice", diagonal_keyed_splice, 6),
    (basic.example_basic_splice_lap_joint, "splice-lap", "Splice lap", splice_lap, 2),
    (
        basic.example_basic_splined_opposing_double_butt_joint,
        "splined-double-butt",
        "Splined opposing double butt",
        splined,
        4,
    ),
    (
        basic.example_basic_splined_opposing_double_butt_joint_with_stubby_tenons,
        "splined-stub-tenons",
        "Splined joint with stub tenons",
        partial(splined, stubs=True),
        4,
    ),
    (
        basic.example_basic_wedged_half_dovetail_mortise_and_tenon_joint,
        "wedged-half-dovetail",
        "Wedged half-dovetail",
        wedged,
        4,
    ),
    (basic.example_basic_dropin_housed_butt_joint, "drop-in-housing", "Drop-in housed butt", housed, 2),
    (basic.example_basic_tusked_mortise_and_tenon_joint, "tusked-tenon", "Tusked through tenon", tusked, 4),
    (basic.example_basic_nuki_joint, "nuki", "Nuki joint", nuki, 4),
    (basic.example_basic_nuki_end_joint, "nuki-end", "Nuki end joint", nuki_end, 4),
    (basic.basic_tongue_and_fork_butt, "fork-butt", "Tongue-and-fork butt", fork_butt, 2),
    (round_tenon_example, "round-tenon", "Round tenon", partial(angled_tenon, round_profile=True), 2),
    (basic.corner_tenon, "corner-tenon", "Corner mortise and tenon", partial(angled_tenon, corner=True), 2),
    (basic.dovetail_corner, "through-dovetails", "Through dovetail corner", board_dovetails, 2),
    (
        basic.half_blind_dovetail_corner,
        "half-blind-dovetails",
        "Half-blind dovetail corner",
        partial(board_dovetails, blind=True),
        2,
    ),
    (basic.hammerhead_corner, "kiguchi-ari", "Hammerhead corner", partial(necked_corner, name="hammerhead"), 2),
    (basic.gooseneck_corner, "kama-hozo-kumi", "Gooseneck corner", partial(necked_corner, name="gooseneck"), 2),
    (basic.tongue_and_groove, "tongue-and-groove", "Tongue and groove", board_edge, 2),
    (basic.sliding_dovetail, "sliding-dovetail", "Sliding dovetail", sliding, 2),
    (basic.rounded_end, "rounded-end", "Rounded end", partial(decoration, kind="rounded-end"), 2),
    (example_free_sliding_dovetail, "free-sliding-dovetail", "Free sliding dovetail", free_dovetail, 2),
    (
        example_free_tapered_dovetail,
        "free-tapered-dovetail",
        "Free tapered dovetail",
        partial(free_dovetail, tapered=True),
        2,
    ),
    (example_board_in_grooved_frame, "grooved-frame", "Board in a grooved frame", grooved_frame, 2),
    (basic.rafter_tail, "rafter-scallop", "Rafter tail scallop", partial(decoration, kind="scallop"), 2),
    (basic.roundover, "roundover", "Roundover", roundover, 2),
    (example_path_extrusion_corner_end_decoration, "profiled-end", "Profiled corner end", profiled_end, 2),
    (example_straight_angled_end_cut_decoration, "angled-end-cut", "Angled end cut", angled_end, 2),
    (example_circular_arc_cutout_decoration, "arc-cutout", "Arched cutout", arc_cutout, 2),
]


def _corner(factory):
    return given(factory(), "timber1_end", "timber2_end", "front_face_on_timber1")


def _splice(front=None):
    arrangement = canonical.create_canonical_example_splice_joint_timbers()
    if front is not None:
        arrangement = replace(arrangement, front_face_on_timber1=front)
    return given(arrangement, "timber1_end", "timber2_end", "front_face_on_timber1")


def _butt():
    return given(canonical.create_canonical_example_butt_joint_timbers(), "butt_timber_end", "front_face_on_butt_timber")


# The faces and ends each basic pattern gives its joint function, named as the function's arguments.
FACES = {
    "rice-dumpling": lambda: given(canonical.create_canonical_example_tri_corner_timbers(),
                                   "timber1_end", "timber2_end"),
    "angled-miter": lambda: _corner(canonical.create_canonical_example_corner_joint_timbers),
    "angled-butt": lambda: (Face("brace_timber", TimberEnd.BOTTOM, "butt_timber_end"),),
    "butt-splice": _splice,
    "chigiri-tsugi": _splice,
    "hammerhead-keyed-butt-splice": _splice,
    "finger-corner": lambda: _corner(canonical.create_canonical_example_right_angle_corner_joint_timbers),
    "finger-splice": lambda: _splice(TimberLongFace.FRONT),
    "corner-lap": lambda: _corner(canonical.create_canonical_example_corner_joint_timbers),
    "splice-lap": lambda: _splice(TimberLongFace.FRONT),
    "mitered-keyed-lap": lambda: _corner(canonical.create_canonical_example_right_angle_corner_joint_timbers),
    "diagonal-keyed-splice": lambda: (Face("timber1", TimberEnd.TOP, "timber1_end"), Face("timber2", TimberEnd.BOTTOM, "timber2_end"),
                                      Face("timber1", TimberLongFace.FRONT, "front_face_on_timber1"),
                                      Face("timber1", TimberLongFace.RIGHT, "top_face_on_timber1")),
    "splined-double-butt": lambda: given(canonical.create_canonical_example_opposing_double_butt_joint_timbers(),
                                         "butt_timber_1_end", "front_face_on_butt_timber_1"),
    "splined-stub-tenons": lambda: given(canonical.create_canonical_example_opposing_double_butt_joint_timbers(),
                                         "butt_timber_1_end", "front_face_on_butt_timber_1"),
    "wedged-half-dovetail": lambda: (Face("butt_timber", TimberEnd.TOP, "tenon_end"),),
    "drop-in-housing": lambda: (Face("butt_timber", TimberEnd.TOP, "housed_timber_end"),
                                Face("butt_timber", TimberLongFace.RIGHT, "housed_timber_face")),
    "tusked-tenon": _butt,
    "nuki-end": lambda: (Face("nuki", TimberEnd.BOTTOM, "butt_timber_end"),),
    "fork-butt": _butt,
    "round-tenon": lambda: given(canonical.create_canonical_example_butt_joint_timbers(), "butt_timber_end"),
    "corner-tenon": lambda: _corner(canonical.create_canonical_example_corner_joint_timbers),
    "through-dovetails": lambda: _corner(canonical.create_canonical_example_right_angle_corner_joint_timbers),
    "half-blind-dovetails": lambda: _corner(canonical.create_canonical_example_right_angle_corner_joint_timbers),
    "kiguchi-ari": lambda: _corner(canonical.create_canonical_example_right_angle_corner_joint_timbers),
    "kama-hozo-kumi": lambda: _corner(canonical.create_canonical_example_right_angle_corner_joint_timbers),
    "sliding-dovetail": lambda: given(canonical.create_canonical_example_board_butt_joint_boards_side_to_face(),
                                      "butt_timber_face", "front_face_on_butt_timber"),
    "rounded-end": lambda: (Face("timber", TimberFace.RIGHT, "rounded_face"), Face("timber", TimberFace.TOP, "rounded_end")),
}


def render_entry(entry):
    pattern, filename, title, layout, panels = entry
    plate = Plate(pattern(), title, panels, FACES.get(filename, lambda: ())())
    layout(plate)
    if plate.slot != panels:
        raise ValueError(f"{title} has an empty panel")
    missed = {f.timber for f in plate.faces} - plate.labelled
    if missed:
        raise ValueError(f"{title}: no view labels {sorted(missed)}")
    save(plate.root, filename + ".svg")
