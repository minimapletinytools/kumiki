"""Render the joint reference figures. Run with python -m tools.render_joint_docs; --only <id>... draws just those joints."""

from dataclasses import dataclass, replace
from pathlib import Path
from xml.etree import ElementTree as ET

import numpy as np

from kumiki import CutTimber, FeatureLabel, Frame, Measure, TimberFace, TimberLongFace, create_v2, create_v3, inches, mm
from kumiki.csg.cutcsg import OwnedFeatureHit, SolidUnion, adopt_csg
from kumiki.csg.feature_paths import FeatureHandle, find_csg_by_labels, find_feature, nominal_face_feature
from kumiki.drawings.kigumi_measuring_helpers import world_geometry
from kumiki.drawings.label_placement import place_label
from kumiki.drawings.svg import DrawingSolid
from kumiki.timber import TimberEnd
from tools.joint_style import PAPER, render_view
from kumiki.example_shavings import (RoundTimberConfig, create_canonical_example_butt_joint_timbers, create_canonical_example_right_angle_corner_joint_timbers,
                                     create_canonical_example_splice_joint_timbers)
from kumiki.geometry import Plane, Point, intersect_line_plane, intersect_planes
from kumiki.joints.workshop.basic_joints import _basic_tenon_dimensions, cut_basic_practice_x_shaped_dadoed_scarf_joint_on_coaxial_matched_timbers
from kumiki.joints.workshop.mixed import cut_mortise_and_tenon_joint
from kumiki.joints.workshop.splice import (
    cut_practice_blind_dadoed_and_rebated_scarf_joint_on_parallel_and_face_aligned_timbers,
    cut_practice_L_shaped_dadoed_and_rebated_scarf_joint_on_coaxial_matched_square_timbers,
    cut_practice_stub_tenoned_scarf_joint_on_aligned_timbers,
    SpliceLapStubTenonParameters,
    cut_practice_four_face_oblique_scarf_joint_on_coaxial_matched_timbers,
    cut_practice_double_faced_halved_rebated_and_oblique_scarf_joint_on_coaxial_matched_timbers,
    cut_practice_four_sided_gooseneck_with_dadoes_splice_joint_on_coaxial_matched_timbers,
    cut_practice_four_sided_dovetail_splice_joint_on_coaxial_matched_timbers,
    cut_practice_diagonal_gooseneck_with_dadoes_splice_joint_on_coaxial_matched_timbers,
    cut_rebated_oblique_and_dadoed_scarf_joint_on_parallel_and_face_aligned_timbers,
)
from kumiki.timber import CSGAccessory
from kumiki.rule import as_ndarray, format_angle, format_length
from patterns.basic_joints_patterns import (
    example_basic_blind_housed_dovetail_joint,
    example_basic_dropin_dovetail_butt_joint,
    example_basic_lapped_dovetail_joint,
    example_basic_lapped_gooseneck_joint,
    example_basic_plus_shaped_stub_mortise_and_tenon_splice_joint,
    example_basic_tongue_and_fork_joint,
)


OUT = Path(__file__).resolve().parents[1] / "docs/assets/joint-drawings"
# Field widths and camera presets are shared across the reference figures.
WIDTH, HEIGHT = 560, 380
FIELD_WIDTH = 0.34
SPLICE_OVERVIEW_WIDTH = 0.60
MECHIGAI_WIDTH = 0.42
YOSE_ARI_WIDTH = 0.42
BACK_RIGHT = (1, 1, 1)
FRONT_LEFT = (-1, -1, 1)
TENON_END = (0, 1, 0)
PLAN = (0, 0, 1)
SIDE = (0, -1, 0)
BELOW = (1, 1, -1)
YOSE_ARI_TENON = (1, 1, 1)
YOSE_ARI_HOUSING = (-1, -1, 1)
# Dimensions in vermilion against the indigo linework; feature labels in sumi.
INK = "#b5452f"
LABEL_INK = "#2b2a28"
WITNESS = {"stroke": "#d07a63", "stroke-dasharray": "1 3", "stroke-linecap": "round", "stroke-width": "1.45"}
STOCK = ("timber (rough, extended)",)
# How solid a timber drawn in X-ray is.
XRAY_OPACITY = 0.3


def feature(cut, path, name):
    """Return the named feature on this pattern's cut timber."""
    handle = find_feature(cut, path, name)
    if handle is None:
        raise ValueError(f"{cut.timber.ticket.path}: missing {path}/{name}")
    return handle


def face_stations(measure):
    """Return the common world normal and the two distances along it, in metres."""
    first, second = (world_geometry(anchor) for anchor in (measure.anchor_a, measure.anchor_b))
    if not isinstance(first, Plane) or not isinstance(second, Plane):
        raise ValueError(f"{measure.label} requires two planes")
    normal = as_ndarray(first.normal)
    if not np.isclose(abs(normal @ as_ndarray(second.normal)), 1):
        raise ValueError(f"{measure.label} requires parallel planes")
    stations = sorted(normal @ as_ndarray(p.point) for p in (first, second))
    return normal, stations


def dimension_edge(solid, measure, toward):
    """Find the nearest finished edge running squarely between the two named faces."""
    normal, stations = face_stations(measure)
    candidates = []
    for _, a, b in solid.lines:
        ends = np.array([a, b]) @ solid.rotation.T + solid.origin
        length = np.linalg.norm(ends[1] - ends[0])
        if (np.allclose(sorted(ends @ normal), stations, atol=1e-7, rtol=0)
                and np.isclose(length, stations[1] - stations[0], atol=1e-7, rtol=0)):
            candidates.append(ends)
    if not candidates:
        raise ValueError(f"No edge spans the faces for {measure.label}")
    return max(candidates, key=lambda ends: ends.mean(axis=0) @ toward)


def line(parent, p, q, style=None):
    ET.SubElement(parent, 'line', attrib=style or {}, x1=f'{p[0]:.2f}', y1=f'{p[1]:.2f}',
                  x2=f'{q[0]:.2f}', y2=f'{q[1]:.2f}')


def annotate(view, measure, ends, project, offset, caption_at=None):
    """Draw the true edge length with witness lines offset in sheet pixels."""
    a, b = sorted((project(end) for end in ends), key=lambda pt: (round(pt[0], 4), -pt[1]))
    run = b - a
    if np.linalg.norm(run) < 1e-6:
        return
    along = run / np.linalg.norm(run)
    normal = np.array([along[1], -along[0]])
    group = ET.SubElement(view, 'g', fill=INK, stroke=INK, attrib={'class': 'dimension', 'stroke-width': '1.3'})

    for p in (a, b):
        if offset:
            line(group, p + np.sign(offset) * 4 * normal, p + (offset + np.sign(offset) * 4) * normal, WITNESS)
        tick = 3 * (along + normal)
        line(group, p + offset * normal - tick, p + offset * normal + tick)
    line(group, a + offset * normal, b + offset * normal)
    angle = np.degrees(np.arctan2(run[1], run[0]))
    x, y = (a + b) / 2 + (offset + 5) * normal
    if caption_at is not None:
        x, y = caption_at
        angle = 0
        bar_center = (a + b) / 2 + offset * normal
        line(group, bar_center, np.array([x, y + 5 if y < bar_center[1] else y - 15]), WITNESS)
    anchor = 'middle'
    if isinstance(measure, str) and '\n' in measure and caption_at is None:
        x, y = (a + b) / 2 + np.array([12, -3])
        angle, anchor = 0, 'start'
    text = ET.SubElement(group, 'text', transform=f'translate({x:.2f} {y:.2f}) rotate({angle:.2f})',
                         attrib={'text-anchor': anchor, 'font-size': '15', 'stroke': PAPER,
                                 'stroke-width': '4', 'paint-order': 'stroke', 'stroke-linejoin': 'round'})
    label = measure if isinstance(measure, str) else measure.format_label(format_length(float(np.linalg.norm(ends[1] - ends[0]))))
    if '\n' in label:
        for i, part in enumerate(label.splitlines()):
            ET.SubElement(text, 'tspan', x='0', dy='0' if i == 0 else '1.1em').text = part
    else:
        text.text = label


@dataclass(frozen=True)
class Face:
    """A timber face or end the joint function was given, labelled with the argument that names it."""

    timber: str
    value: TimberFace | TimberLongFace | TimberEnd
    argument: str


def given(arrangement, *arguments):
    """Return a Face for each of the arrangement's face or end fields in `arguments`, on the timber it names."""
    faces = []
    for argument in arguments:
        value = getattr(arrangement, argument)
        if value is None:
            raise ValueError(f"{type(arrangement).__name__}.{argument} is unset")
        owner = argument.split("_on_", 1)[1] if "_on_" in argument else argument.removesuffix("_end").removesuffix("_face")
        faces.append(Face(getattr(arrangement, owner).ticket.path, value, argument))
    return tuple(faces)


def feature_labels(cut, faces):
    """Return labels for the faces on `cut`'s timber."""
    if not isinstance(cut, CutTimber):
        return []
    return [FeatureLabel(nominal_face_feature(cut.timber, f.value), f.argument)
            for f in faces if f.timber == cut.timber.ticket.path]


def text_boxes(view):
    """Return a rough pixel box around each text already in the view."""
    boxes = []
    for text in view.iter('text'):
        words = [span.text or '' for span in text.findall('tspan')] or [text.text or '']
        size = float(text.get('font-size', 15))
        width, height = max(map(len, words)) * size * 0.55, size * 1.2 * len(words)
        transform = text.get('transform', '')
        if transform.startswith('translate('):
            numbers = [float(v) for v in transform.replace('translate(', '').replace('rotate(', '').replace(')', '').split()]
            x, y, angle = numbers[0], numbers[1], np.radians(numbers[2] if len(numbers) > 2 else 0)
        else:
            x, y, angle = float(text.get('x', 0)), float(text.get('y', 0)), 0
        anchor = {'start': 0, 'middle': 0.5, 'end': 1}[text.get('text-anchor', 'middle' if transform else 'start')]
        corners = np.array([(-anchor * width, -size), ((1 - anchor) * width, -size),
                            (-anchor * width, height - size), ((1 - anchor) * width, height - size)])
        turn = np.array([[np.cos(angle), -np.sin(angle)], [np.sin(angle), np.cos(angle)]])
        points = corners @ turn.T + (x, y)
        boxes.append((*points.min(axis=0), *points.max(axis=0)))
    return boxes


def draw_labels(view, project, labels, toward, occluders, width=WIDTH, height=HEIGHT, margin=24):
    """Draw each label as a sumi arrow out of its feature, a dot where it leaves and the text at the head.

    The arrow is dashed when its face is turned away. `occluders` are the view's solids with their poses, to keep
    arrows on material and in sight. Labels keep clear of the view's text.
    """
    avoid = text_boxes(view)
    group = ET.SubElement(view, 'g', fill=LABEL_INK, stroke=LABEL_INK, attrib={'class': 'feature-label', 'stroke-width': '1.2'})
    for label in labels:
        body = next((b for pose, b in occluders if pose is label.anchor.timber.transform), None)
        text_width = len(label.text) * 6.6
        placed = place_label(label, project, toward, (margin, margin, width - margin, height - margin),
                             body=body, occluders=occluders, avoid=avoid, text_width=text_width)
        if not placed.fits:
            # Better no label than one cut off at the panel edge.
            continue
        start, head = placed.start, placed.head
        run = (head - start) / np.linalg.norm(head - start)
        if placed.end_on:
            # The drafting marks for an arrow out of the page (a dot) and into it (a cross).
            ET.SubElement(group, 'circle', cx=f'{start[0]:.2f}', cy=f'{start[1]:.2f}', r='6', fill=PAPER)
            if placed.end_on > 0:
                ET.SubElement(group, 'circle', cx=f'{start[0]:.2f}', cy=f'{start[1]:.2f}', r='2', stroke='none')
            else:
                for corner in (np.array([1, 1]), np.array([1, -1])):
                    line(group, start - corner * 4.2, start + corner * 4.2)
            line(group, start + run * 6, head)
        else:
            line(group, start, head, {'stroke-dasharray': '4 3'} if placed.hidden else {})
            ET.SubElement(group, 'circle', cx=f'{start[0]:.2f}', cy=f'{start[1]:.2f}', r='2.6', stroke='none')
            back, side = head - run * 9, np.array([run[1], -run[0]]) * 3.4
            ET.SubElement(group, 'polygon', stroke='none',
                          points=' '.join(f'{x:.2f},{y:.2f}' for x, y in (head + run * 2, back + side, back - side)))
        x0, _, _, y1 = placed.text_box
        ET.SubElement(group, 'text', x=f'{x0:.2f}', y=f'{y1 - 3:.2f}', stroke=PAPER,
                      attrib={'font-size': '13', 'font-style': 'italic', 'stroke-width': '4', 'paint-order': 'stroke',
                              'stroke-linejoin': 'round'}).text = label.text
        avoid.append(placed.text_box)
        avoid.append((*np.minimum(start, head), *np.maximum(start, head)))


def outline_from_mesh(solid, root, toward):
    """Give `solid` the outline of its finished surface, seen from `toward`, in place of its cuts' own edges.

    For where several intersecting roundovers share a corner.
    """
    from kumiki.csg.triangles import triangulate_cutcsg
    mesh = triangulate_cutcsg(root).mesh
    facing = mesh.face_normals @ solid.rotation.T @ toward > 1e-8
    adjacent = mesh.face_adjacency
    boundary = facing[adjacent[:, 0]] != facing[adjacent[:, 1]]
    sharp = mesh.face_adjacency_angles > np.deg2rad(35)
    solid.lines = [('profile', *mesh.vertices[edge]) for edge in mesh.face_adjacency_edges[boundary | sharp]]
    solid.rims.clear()
    solid.patches.clear()


def panel(sheet, slot, title, cut: CutTimber | CSGAccessory, preset, center, dimensions, *, xray=False, up_hint=(0, 0, 1), field_width=FIELD_WIDTH, companions=(), mesh_outline=False, pixel_width=WIDTH, labels=()):
    """Draw a cut member at a preset angle with optional X-ray edges."""
    transform = cut.timber.transform if isinstance(cut, CutTimber) else cut.transform
    root = cut.render_timber_with_cuts_csg_local() if isinstance(cut, CutTimber) else cut.get_csg_local()
    solid = DrawingSolid(root, transform)
    toward = np.array(preset) / np.linalg.norm(preset)
    right = np.cross(up_hint, toward)
    right /= np.linalg.norm(right)
    up = np.cross(toward, right)
    camera = dict(center=center, right=right, up=up, width=field_width, height=field_width * HEIGHT / pixel_width)
    appearance = dict(opacity=XRAY_OPACITY if xray else 1, edgeOpacity=1, width=1.5, accessory=isinstance(cut, CSGAccessory))
    if mesh_outline:
        outline_from_mesh(solid, root, toward)
    solids = {title: solid}
    appearances = {title: appearance}
    for name, body, pose, *accessory in companions:
        solids[name] = DrawingSolid(body, pose)
        # What sits inside an X-rayed timber is drawn solid.
        appearances[name] = {**appearance, 'opacity': 1, 'accessory': bool(accessory)}
    # A view along an axis shows one face of the stock.
    face_on = np.count_nonzero(preset) == 1
    view = render_view(solids, set(), camera, pixel_width, HEIGHT, appearances=appearances, shading=True,
                       edge_mode='xray' if xray else 'noOverlay', flat=face_on)
    row, column = divmod(slot, 2)
    top = row * (HEIGHT + 48)
    view.attrib.update(x=str(column * WIDTH), y=str(top + 47), width=str(pixel_width), height=str(HEIGHT), overflow='hidden')
    sheet.append(view)

    def project(point):
        return np.array([pixel_width / 2, HEIGHT / 2]) + (point - center) @ np.stack([right, -up], axis=1) * pixel_width / field_width

    for measure, offset, caption_at in dimensions:
        annotate(view, measure, dimension_edge(solid, measure, toward), project, offset, caption_at)
    if labels:
        # Drawn when the sheet is saved, so they keep clear of the dimensions added after this.
        occluders = [(transform, root)] + [(pose, body) for _, body, pose, *_ in companions]
        sheet.pending.append(lambda: draw_labels(view, project, labels, toward, occluders, width=pixel_width))
    ET.SubElement(sheet, 'text', x=str(column * WIDTH + 19), y=str(top + 31), fill='#463a2c',
                  attrib={'font-size': '20', 'font-weight': '600'}).text = title
    return view, project


class Sheet(ET.Element):
    """An SVG sheet that holds the labels to draw once every view on it is done."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.pending = []


def sheet(title, description, rows=1, columns=2):
    root = Sheet('svg', xmlns='http://www.w3.org/2000/svg', viewBox=f'0 0 {columns*WIDTH} {rows*(HEIGHT+48)}',
                      attrib={'font-family': 'system-ui, sans-serif', 'role': 'img'})
    ET.SubElement(root, 'title').text = title
    ET.SubElement(root, 'desc').text = description
    ET.SubElement(root, 'rect', width='100%', height='100%', fill=PAPER)
    return root


def save(root, name):
    for draw in root.pending:
        draw()
    width, height = map(int, root.get('viewBox').split()[-2:])
    rules = []
    for y in range(0, height, HEIGHT + 48):
        if y:
            rules.append(f'M0 {y}H{width}')
        rules.append(f'M0 {y+46}H{width}')
    if width > WIDTH:
        split_height = min((int(v.get('y')) - 47 for v in root.findall('svg') if int(v.get('width')) == width), default=height)
        rules.append(f'M{WIDTH} 0v{split_height}')
    ET.SubElement(root, 'path', d=' '.join(rules), stroke='#d1c8b8')
    ET.indent(root)
    ET.ElementTree(root).write(OUT / name, encoding='utf-8', xml_declaration=True)


def offset_tenon_example():
    """Offset the basic pattern's tenon and leave clearance beyond its tip, with no peg."""
    arrangement = create_canonical_example_butt_joint_timbers()
    size, length, entry_face = _basic_tenon_dimensions(arrangement)
    return cut_mortise_and_tenon_joint(
        arrangement, tenon_size=size, tenon_length=length, tenon_position=create_v2(mm(20), mm(10)),
        mortise_depth=length + mm(16), set_mortise_shoulder_parallel_to_face=entry_face,
        mortise_shoulder_distance_from_centerline_or_centerplane=arrangement.receiving_timber.get_size_in_face_normal_axis(entry_face) / 2,
    )


def plane_of(handle):
    """Return a named feature's world plane."""
    plane = world_geometry(handle)
    if not isinstance(plane, Plane):
        raise ValueError(f"{handle.feature.name} must locate a plane")
    return plane


def crossing(axis, plane):
    """Return the world point where a layout axis pierces a face."""
    point = intersect_line_plane(axis, plane)
    if point is None:
        raise ValueError("The layout axis must cross the face")
    return as_ndarray(point.position)


def guide(view, project, a, b, color):
    """Draw a dash-dot construction line through two points on the model."""
    p, q = project(a), project(b)
    ET.SubElement(view, 'line', x1=f'{p[0]:.2f}', y1=f'{p[1]:.2f}', x2=f'{q[0]:.2f}', y2=f'{q[1]:.2f}',
                  stroke=color, attrib={'stroke-dasharray': '8 3 2 3', 'stroke-width': '1.4'})


def mortise_and_tenon(joint, faces=()):
    """Draw the offset tenon, its position from the stock's center, and the stopped mortise with its depth and shoulder position."""
    frame = Frame.from_joints([joint])
    cuts = {ct.timber.ticket.path: ct for ct in frame.cut_timbers}
    tenon, socket = cuts['butt_timber'], cuts['receiving_timber']

    waste = ('tenon_waste',)
    mortise = ('mortise_hole',)

    def cheek(name):
        return feature(tenon, (*waste, 'tenon'), 'tenon_' + name)

    tip = cheek('top')
    shoulder = feature(tenon, (*waste, 'shoulder'), 'shoulder')
    floor = feature(socket, mortise, 'mortise_bottom')
    sizes = [Measure(cheek(a), cheek(b), label=f'tenon_size[{i}]')
             for i, (a, b) in enumerate((('right', 'left'), ('front', 'back')))]
    tenon_size = [np.ptp(face_stations(size)[1]) for size in sizes]
    root = sheet('Stopped mortise and tenon', 'End and plan views locate the tenon relative to the stock and locate the mortise shoulder.', rows=2)
    panel(root, 0, 'Tenon', tenon, BACK_RIGHT, (0, -0.025, 0), [
        (Measure(tip, shoulder, label='tenon_length'), 56, None),
        (sizes[0], 26, (196, 338)),
        (sizes[1], -76, None),
    ], labels=feature_labels(tenon, faces))
    panel(root, 1, 'Mortise · X-ray', socket, FRONT_LEFT, (0.015, -0.01, 0), [
        (Measure(shoulder, floor, label='mortise_depth'), 34, None),
    ], xray=True, labels=feature_labels(socket, faces))

    names = ('centerplane_left_right', 'centerplane_front_back')
    stock_planes = [feature(tenon, STOCK, 'ptw.' + n) for n in names]
    tenon_planes = [cheek(n) for n in names]
    stock_axis = intersect_planes(*(plane_of(h) for h in stock_planes))
    tenon_axis = intersect_planes(*(plane_of(h) for h in tenon_planes))
    stock_center = crossing(stock_axis, plane_of(tip))
    tenon_center = crossing(tenon_axis, plane_of(tip))
    local_x, local_y = (as_ndarray(plane_of(h).normal) for h in tenon_planes)
    view, project = panel(root, 2, 'Tenon position · end view', tenon, TENON_END, stock_center, [], up_hint=local_y)
    for x, color, label in ((120, '#756a5a', 'Stock center'), (295, '#346979', 'Tenon center')):
        ET.SubElement(view, 'line', x1=str(x), x2=str(x + 30), y1='343', y2='343', stroke=color,
                      attrib={'stroke-dasharray': '8 3 2 3', 'stroke-width': '1.4'})
        ET.SubElement(view, 'text', x=str(x + 36), y='348', fill=color, attrib={'font-size': '15'}).text = label
    # Centerlines run across the whole stock, past both faces.
    for i, direction in enumerate((local_x, local_y)):
        reach = float(tenon.timber.size[i]) / 2 + 0.008
        for point, color in ((stock_center, '#756a5a'), (tenon_center, '#346979')):
            middle = point + direction * ((stock_center - point) @ direction)
            guide(view, project, middle - reach * direction, middle + reach * direction, color)
        foot = tenon_center - direction * ((tenon_center - stock_center) @ direction)
        annotate(view, Measure(stock_planes[i], tenon_planes[i], label=f'tenon_position[{i}]'),
                 [foot, tenon_center], project, (119, -90)[i], ((298, 30), (462, 230))[i])

    title = 'Shoulder position · mortise plan'
    view, project = panel(root, 3, title, socket, PLAN, (0, 0, 0), [], xray=True, up_hint=(0, 1, 0))
    mouth_point = crossing(tenon_axis, plane_of(shoulder))
    receiver_mid = feature(socket, STOCK, 'ptw.centerplane_front_back')
    on_mid = crossing(tenon_axis, plane_of(receiver_mid))
    along = as_ndarray(socket.timber.get_length_direction_global())
    start = on_mid - along * ((on_mid - as_ndarray(socket.timber.get_bottom_position_global())) @ along)
    guide(view, project, start, start + along * float(socket.timber.length), '#756a5a')
    annotate(view, Measure(shoulder, receiver_mid, label='mortise_shoulder_distance_from_centerline_or_centerplane'),
             [mouth_point, on_mid], project, 80, (280, 345))

    return root


def tongue_and_fork(joint, faces=()):
    """Draw the tongue with its thickness, and the fork with what is left of the stock either side of it."""
    frame = Frame.from_joints([joint])
    cuts = {ct.timber.ticket.path: ct for ct in frame.cut_timbers}
    tongue, fork = cuts['timber1'], cuts['timber2']

    def cheek(name):
        return feature(tongue, ('tongue_waste', 'tongue'), 'tongue_' + name)

    upper = Measure(feature(fork, ('fork_slot',), 'side.3'), feature(fork, STOCK, 'rptw.right'),
                    label='(stock thickness − tongue_thickness) / 2')
    lower = Measure(feature(fork, ('fork_slot',), 'side.1'), feature(fork, STOCK, 'rptw.left'))
    if not np.isclose(np.ptp(face_stations(upper)[1]), np.ptp(face_stations(lower)[1])):
        raise ValueError("The half-thickness formula requires a centered fork slot")

    root = sheet('Tongue-and-fork corner', 'Centered tongue and mating fork. The cheeks divide the remaining stock equally.')
    panel(root, 0, 'Tongue', tongue, FRONT_LEFT, (0, 0.012, 0), [
        (Measure(cheek('front'), cheek('back'), label='tongue_thickness'), 32, (200, 350)),
    ], labels=feature_labels(tongue, faces))
    panel(root, 1, 'Fork · centered tongue', fork, FRONT_LEFT, (0.012, 0, 0), [
        (upper, -28, (270, 356)),
    ], labels=feature_labels(fork, faces))
    return root


def point_of(handle):
    """Return the world position of a named corner."""
    point = world_geometry(handle)
    if not isinstance(point, Point):
        raise ValueError(f"{handle.feature.name} must locate a point")
    return as_ndarray(point.position)


def corner_span(view, project, start, end, label, offset, caption=None):
    """Dimension a straight span between two profile corners."""
    annotate(view, Measure(start, end, label=label), [point_of(start), point_of(end)], project, offset, caption)


def primitive_features(cut, primitive):
    """Index a timber-local primitive's declared features by name."""
    return {f.name: FeatureHandle(cut.timber, OwnedFeatureHit(f, primitive)) for f in primitive.get_declared_features()}


def foot_on_plane(point, plane):
    """Project a world point squarely onto a plane with a unit normal."""
    n = as_ndarray(plane.normal)
    return point - n * ((point - as_ndarray(plane.point)) @ n)


def gooseneck(joint, faces=()):
    """Draw the gooseneck profile and its matching socket."""
    cuts = {ct.timber.ticket.path: ct for ct in Frame.from_joints([joint]).cut_timbers}
    tail, socket = cuts['timber2'], cuts['timber1']

    def profile_parts(cut, path):
        profile = find_csg_by_labels(cut.cuts[0].negative_csg, path)
        if not isinstance(profile, SolidUnion) or len(profile.children) != 2:
            raise ValueError("Expected the gooseneck neck rectangle and head trapezoid")
        return [primitive_features(cut, prism) for prism in profile.children]

    neck, head = profile_parts(tail, ('gooseneck_waste', 'gooseneck'))
    socket_neck, _ = profile_parts(socket, ('gooseneck',))
    center = (point_of(neck['corner.4']) + point_of(head['corner.7'])) / 2
    root = sheet('Lapped gooseneck splice', 'Plan of the projecting head and neck alongside the open socket.')
    view, project = panel(root, 0, 'Gooseneck · plan', tail, PLAN, center, [], up_hint=(0, 1, 0),
                          labels=feature_labels(tail, faces))
    corner_span(view, project, neck['corner.4'], head['corner.6'], 'gooseneck_length', 62)
    corner_span(view, project, neck['corner.6'], head['corner.7'], 'gooseneck_head_length', -75)
    corner_span(view, project, head['corner.4'], head['corner.5'], 'gooseneck_large_width', 22)
    socket_center = (point_of(socket_neck['corner.4']) + center) / 2
    view, project = panel(root, 1, 'Receiving socket', socket, BACK_RIGHT, socket_center, [],
                          labels=feature_labels(socket, faces))
    corner_span(view, project, socket_neck['corner.3'], socket_neck['corner.7'], 'gooseneck_depth', 45, (84, 311))
    corner_span(view, project, socket_neck['corner.4'], socket_neck['corner.7'], 'gooseneck_small_width', 50, (226, 85))
    return root


def lapped_dovetail(joint, faces=()):
    """Draw the lapped dovetail's tongue in plan and its matching socket."""
    cuts = {ct.timber.ticket.path: ct for ct in Frame.from_joints([joint]).cut_timbers}
    tail, socket = cuts['timber1'], cuts['timber2']

    def profile_corners(cut, path):
        profile = find_csg_by_labels(cut.cuts[0].negative_csg, path)
        if not isinstance(profile, SolidUnion) or len(profile.children) != 1:
            raise ValueError("Expected the dovetail as one trapezoid")
        return primitive_features(cut, profile.children[0])

    # Corners 4 and 7 are the narrow end at the lap, 5 and 6 the tip, all on the tongue's face.
    tongue = profile_corners(tail, ('dovetail_waste', 'dovetail'))
    neck, tip = point_of(tongue['corner.4']), point_of(tongue['corner.5'])
    center = (neck + point_of(tongue['corner.6'])) / 2
    root = sheet('Lapped dovetail splice', 'Plan of the projecting dovetail alongside the open socket.')
    view, project = panel(root, 0, 'Dovetail · plan', tail, PLAN, center, [], up_hint=(0, 1, 0),
                          labels=feature_labels(tail, faces))
    corner_span(view, project, tongue['corner.4'], tongue['corner.7'], 'dovetail_small_width', -40, (170, 48))
    square_tip = foot_on_plane(neck, plane_of(tongue['side.1']))
    annotate(view, Measure(tongue['side.3'], tongue['side.1'], label='dovetail_length'), [neck, square_tip], project, -95)
    annotate_plan_angle(view, 'dovetail_angle', project(neck), project(square_tip), project(tip), (420, 48))
    socket_tongue = profile_corners(socket, ('dovetail',))
    view, project = panel(root, 1, 'Receiving socket', socket, BACK_RIGHT, center, [],
                          labels=feature_labels(socket, faces))
    corner_span(view, project, socket_tongue['corner.3'], socket_tongue['corner.7'], 'dovetail_depth', 45, (120, 300))
    return root


def offset_scarf_example():
    """Cut the basic scarf proportions with the joint center inset from timber 1’s nominal end."""
    arrangement = replace(create_canonical_example_splice_joint_timbers(), front_face_on_timber1=TimberLongFace.FRONT)
    width = arrangement.timber1.get_size_in_face_normal_axis(TimberLongFace.FRONT.rotate_right())
    return cut_rebated_oblique_and_dadoed_scarf_joint_on_parallel_and_face_aligned_timbers(
        arrangement, scarf_length=18 * width / 5, rebated_shoulder_depth=width / 5,
        dado_depth=width / 5, stub_tenons=SpliceLapStubTenonParameters.single_stub_tenon(width / 5), joint_center_relative_to_timber1_end=width,
    )


def scarf(joint, faces=()):
    """Draw the full Kanawa-tsugi profile, the dado at its stub tenon, and timber 1 whole to reach its nominal end."""
    cuts = {ct.timber.ticket.path: ct for ct in Frame.from_joints([joint]).cut_timbers}
    first, second = cuts['timber1'], cuts['timber2']
    stub = ('scarf_waste', 'stub_tenon')
    ends = [feature(cut, stub, 'stub_tenon_back') for cut in (first, second)]
    # Each stub ends at a dado corner on the scarf midline.
    front = plane_of(feature(first, STOCK, 'rptw.front'))
    profile_front = intersect_planes(front,
                                     plane_of(feature(first, STOCK, 'ptw.centerplane_left_right')))
    stations = [crossing(profile_front, plane_of(end)) for end in ends]
    center = np.mean(stations, axis=0)
    root = sheet('Kanawa-tsugi scarf', 'Scarf profile, stub tenon and full-length timber with the nominal end datum.', rows=2)
    view, project = panel(root, 0, 'Scarf profile', first, SIDE, center, [], field_width=SPLICE_OVERVIEW_WIDTH,
                          labels=feature_labels(first, faces))
    # Each stub's other end is level with a shoulder.
    shoulders = [feature(cut, stub, 'side.1') for cut in (first, second)]
    annotate(view, Measure(*shoulders, label='scarf_length'),
             [crossing(profile_front, plane_of(shoulder)) for shoulder in shoulders], project, -99)
    waste = first.cuts[0].negative_csg
    profile = find_csg_by_labels(waste, ('scarf_waste', 'scarf_profile')) if waste is not None else None
    if not isinstance(profile, SolidUnion):
        raise ValueError('The scarf needs its dado profile')
    dado = primitive_features(first, profile.children[0])
    midheight = feature(first, STOCK, 'ptw.centerplane_left_right')
    dado_height = Measure(midheight, dado['side.2'], label='dado_height')
    face_stations(dado_height)
    annotate(view, dado_height, [stations[0], foot_on_plane(stations[0], plane_of(dado['side.2']))],
             project, -35, (450, 103))
    # The square key seats against the short step between the two oblique lands.
    key = joint.jointAccessories['peg']
    key_faces = primitive_features(first, adopt_csg(key.transform, first.timber.transform, key.get_csg_local()))
    step = intersect_planes(front, plane_of(key_faces['side.2']))
    rebate = Measure(key_faces['side.1'], key_faces['side.3'], label='rebated_shoulder_depth')
    annotate(view, rebate, [crossing(step, plane_of(h)) for h in (rebate.anchor_a, rebate.anchor_b)],
             project, -42, (207, 104))
    detail_center = as_ndarray(plane_of(ends[0]).point)
    panel(root, 1, 'Dado and stub tenon', first, BACK_RIGHT, detail_center, [
        (Measure(feature(first, stub, 'stub_tenon_right'), feature(first, stub, 'stub_tenon_left'),
                 label='stub_tenons'), 44, (324, 76)),
        (Measure(ends[0], feature(first, stub, 'side.1'), label='dado_depth'), -41, (179, 321)),
    ])
    timber = first.timber
    axis = as_ndarray(timber.get_length_direction_global())
    bottom = as_ndarray(timber.get_bottom_position_global())
    top = bottom + float(timber.length) * axis
    joint_at_top = any(c.maybe_top_end_cut_distance_from_bottom is not None for c in first.cuts)
    nominal_end, far_end = (top, bottom) if joint_at_top else (bottom, top)
    joint_center = as_ndarray(key.transform.position)
    datum = joint_center + ((nominal_end - joint_center) @ axis) * axis
    extent = np.array([far_end, *stations, datum])
    midpoint = (extent.min(axis=0) + extent.max(axis=0)) / 2
    view, project = panel(root, 2, 'Timber 1 · joint center from nominal end', first, SIDE, midpoint, [],
                          field_width=np.ptp(extent @ axis) * 1.14, pixel_width=2 * WIDTH)
    height = float(timber.size[0]) * .8
    for point, caption, color, level in ((joint_center, 'Joint center', '#346979', 0), (datum, 'Nominal end', '#756a5a', 1)):
        up = np.array([0, 0, height])
        guide(view, project, point - up, point + up, color)
        x, y = project(point + up)
        ET.SubElement(view, 'text', x=f'{x:.2f}', y=f'{y - 8 - 19 * level:.2f}', fill=color,
                      attrib={'text-anchor': 'middle', 'font-size': '15'}).text = caption
    annotate(view, 'joint_center_relative_to_timber1_end', (datum, joint_center), project, -76, (825, 322))
    return root


def offset_shiho_example():
    """Cut the basic four-face scarf with its prong tips inset a timber depth from timber 1's end."""
    arrangement = create_canonical_example_splice_joint_timbers()
    scarf_length = 3 * max(arrangement.timber1.size)
    return cut_practice_four_face_oblique_scarf_joint_on_coaxial_matched_timbers(
        arrangement, scarf_length=scarf_length,
        joint_center_relative_to_timber1_end=scarf_length / 2 + arrangement.timber1.size[1],
    )


def shiho(joint, scarf_length, valley_position, faces=()):
    """Draw both cut ends of the four-face scarf and its center from timber 1's nominal end."""
    cuts = {ct.timber.ticket.path: ct for ct in Frame.from_joints([joint]).cut_timbers}
    first, second = cuts['timber1'], cuts['timber2']
    timber = first.timber
    axis = as_ndarray(timber.get_length_direction_global())
    across, up = (as_ndarray(d) for d in (timber.get_width_direction_global(), timber.get_height_direction_global()))
    bottom = as_ndarray(timber.get_bottom_position_global())
    nominal_end = bottom + float(timber.length) * axis
    half_w, half_h = float(timber.size[0]) / 2, float(timber.size[1]) / 2
    s, v = float(scarf_length), float(valley_position)

    def at(u, x, y):
        return nominal_end + u * axis + x * across + y * up

    # Timber 1 keeps its prong edges just short of the tips; dimension the prong nearer the camera.
    solid = first.render_timber_with_cuts_csg_local()
    corners = [(sx * half_w, sy * half_h) for sx in (1, -1) for sy in (1, -1)]
    prongs = [c for c in corners if solid.contains_point(timber.transform.global_to_local(
        create_v3(*at(-v + 0.9 * s, *(0.98 * np.array(c))))))]
    prong = max(prongs, key=lambda c: at(0, *c) @ np.array(FRONT_LEFT))
    root = sheet('Four-face oblique scarf', 'Both cut ends, and timber 1 with the joint center located from the nominal end.', rows=2)
    center = at(-v + s / 2, 0, 0)
    view, project = panel(root, 0, 'Timber 1', first, FRONT_LEFT, center, [], field_width=SPLICE_OVERVIEW_WIDTH,
                          labels=feature_labels(first, faces))
    annotate(view, 'scarf_length', (at(-v, *prong), at(-v + s, *prong)), project, -40)
    panel(root, 1, 'Timber 2', second, FRONT_LEFT, center, [], field_width=SPLICE_OVERVIEW_WIDTH,
          labels=feature_labels(second, faces))
    far_end = bottom
    joint_center = at(-v + s / 2, 0, 0)
    extent = np.array([far_end, nominal_end])
    midpoint = (extent.min(axis=0) + extent.max(axis=0)) / 2
    view, project = panel(root, 2, 'Timber 1 · joint center from the nominal end', first, SIDE, midpoint, [],
                          field_width=np.ptp(extent @ axis) * 1.14, pixel_width=2 * WIDTH)
    height = half_h * 1.6
    rise = up if abs(up[2]) > 0.5 else across
    for point, caption, color, level in ((joint_center, 'Joint center', '#346979', 0), (nominal_end, 'Nominal end', '#756a5a', 1)):
        point = point - (point - midpoint) @ rise * rise
        guide(view, project, point - rise * height, point + rise * height, color)
        x, y = project(point + rise * height)
        ET.SubElement(view, 'text', x=f'{x:.2f}', y=f'{y - 8 - 19 * level:.2f}', fill=color,
                      attrib={'text-anchor': 'middle', 'font-size': '15'}).text = caption
    level = midpoint - (midpoint @ rise) * rise + (midpoint @ rise - height) * rise
    annotate(view, 'joint_center_relative_to_timber1_end',
             (joint_center - (joint_center - level) @ rise * rise, nominal_end - (nominal_end - level) @ rise * rise),
             project, -30)
    return root


def annotate_plan_angle(view, measure, vertex, reference, flank, caption, *, project=None, both=False, radius=None):
    """Draw a plan angle from a reference ray to a flank on the same face.

    `both` draws the flank's ray too. `radius` is the arc's, in the units of the points; it fits the shorter ray if None.
    """
    run, side = reference - vertex, flank - vertex
    a, b = run / np.linalg.norm(run), side / np.linalg.norm(side)
    turn = np.arctan2(a[0] * b[1] - a[1] * b[0], a @ b)
    if np.isclose(turn, 0):
        return
    if radius is None:
        radius = 0.78 * min(np.linalg.norm(run), np.linalg.norm(side))
    start, stop = vertex + radius * a, vertex + radius * b
    arc = (f'M{start[0]:.2f} {start[1]:.2f} A{radius:.2f} {radius:.2f} '
           f'0 0 {int(turn > 0)} {stop[0]:.2f} {stop[1]:.2f}')
    if project is not None:
        # Project the circular arc from its measurement plane into the oblique view.
        perpendicular = np.array([-a[1], a[0]])
        points = [project(vertex + radius * (np.cos(t) * a + np.sin(t) * perpendicular))
                  for t in np.linspace(0, turn, 13)]
        arc = 'M' + ' L'.join(f'{x:.2f} {y:.2f}' for x, y in points)
        vertex, reference, start, stop = map(project, (vertex, reference, start, stop))
    group = ET.SubElement(view, 'g', attrib={'class': 'dimension', 'fill': INK})
    line(group, vertex, reference, WITNESS)
    if both:
        line(group, vertex, flank if project is None else project(flank), WITNESS)
    ET.SubElement(group, 'path', d=arc, fill='none', stroke=INK, attrib={'stroke-width': '1.8'})
    line(group, (start + stop) / 2, (caption[0], caption[1] + 6), WITNESS)
    ET.SubElement(group, 'text', x=str(caption[0]), y=str(caption[1]),
                  attrib={'text-anchor': 'middle', 'font-size': '15'}).text = measure if isinstance(measure, str) else measure.format_label(format_angle(abs(turn)))


def dovetail(joint, faces=()):
    """Draw a drop-in dovetail in plan and its open housing in isometric view."""
    cuts = {ct.timber.ticket.path: ct for ct in Frame.from_joints([joint]).cut_timbers}
    tail, socket = cuts['butt_timber'], cuts['receiving_timber']
    profile = ('dovetail_waste', 'dovetail')
    corners = [feature(tail, profile, f'corner.{i}') for i in range(4, 8)]
    root = sheet('Drop-in dovetail', 'Plan of the neck and flared tail beside the recessed housing and socket floor.')
    view, project = panel(root, 0, 'Dovetail · plan', tail, PLAN, (0, 0, 0), [], up_hint=(0, 1, 0),
                          labels=feature_labels(tail, faces))
    corner_span(view, project, corners[0], corners[1], 'dovetail_small_width', -46, (268, 337))
    shoulder, tip = (feature(tail, profile, f) for f in ('side.0', 'dovetail_front'))
    neck = point_of(corners[1])
    square_tip = foot_on_plane(neck, plane_of(tip))
    annotate(view, Measure(shoulder, tip, label='dovetail_length'), [neck, square_tip], project, -82, (446, 308))

    angle = Measure(feature(tail, profile, 'dovetail_right'), feature(tail, STOCK, 'ptw.centerplane_front_back'),
                    label='dovetail_angle')
    annotate_plan_angle(view, angle, project(neck), project(square_tip), project(point_of(corners[2])), (377, 53))

    view, project = panel(root, 1, 'Housing and socket', socket, FRONT_LEFT, (0, -0.025, 0), [
        (Measure(feature(socket, STOCK, 'rptw.right'), feature(socket, ('dovetail',), 'cap.0'),
                 label='dovetail_depth'), -36, (411, 315)),
    ], labels=feature_labels(socket, faces))
    outside = feature(socket, STOCK, 'rptw.front')
    notch = find_feature(socket, ('shoulder_notch_relief',), 'corner.1')
    if notch is not None:
        inner = point_of(notch)
        annotate(view, Measure(outside, notch, label='receiving_timber_shoulder_inset'),
                 [foot_on_plane(inner, plane_of(outside)), inner], project, -36, (150, 285))
    return root


def offset_isuka_example():
    """Cut the basic double-faced halved scarf with its tips inset a timber depth from timber 1's end."""
    arrangement = create_canonical_example_splice_joint_timbers()
    scarf_length = 3 * max(arrangement.timber1.size)
    return cut_practice_double_faced_halved_rebated_and_oblique_scarf_joint_on_coaxial_matched_timbers(
        arrangement, scarf_length=scarf_length,
        joint_center_relative_to_timber1_end=scarf_length / 2 + arrangement.timber1.size[1],
    )


def isuka(joint, scarf_length, valley_position, faces=()):
    """Draw both cut ends of the double-faced halved scarf, with timber 1's scarf along a tip's edge."""
    cuts = {ct.timber.ticket.path: ct for ct in Frame.from_joints([joint]).cut_timbers}
    first, second = cuts['timber1'], cuts['timber2']
    timber = first.timber
    axis = as_ndarray(timber.get_length_direction_global())
    across, up = (as_ndarray(d) for d in (timber.get_width_direction_global(), timber.get_height_direction_global()))
    nominal_end = as_ndarray(timber.get_bottom_position_global()) + float(timber.length) * axis
    half_w, half_h = float(timber.size[0]) / 2, float(timber.size[1]) / 2
    s, v = float(scarf_length), float(valley_position)

    def at(u, x, y):
        return nominal_end + u * axis + x * across + y * up

    # Timber 1 keeps its tips' edges just short of the tips; dimension the tip nearer the camera.
    solid = first.render_timber_with_cuts_csg_local()
    corners = [(sx * half_w, sy * half_h) for sx in (1, -1) for sy in (1, -1)]
    tips = [c for c in corners if solid.contains_point(timber.transform.global_to_local(
        create_v3(*at(-v + 0.9 * s, *(0.98 * np.array(c))))))]
    tip = max(tips, key=lambda c: at(0, *c) @ np.array(FRONT_LEFT))
    root = sheet('Double-faced halved oblique scarf', 'Both cut ends: each half is cut on the opposite diagonal.')
    center = at(-v + s / 2, 0, 0)
    view, project = panel(root, 0, 'Timber 1', first, FRONT_LEFT, center, [], field_width=SPLICE_OVERVIEW_WIDTH,
                          labels=feature_labels(first, faces))
    annotate(view, 'scarf_length', (at(-v, *tip), at(-v + s, *tip)), project, -40)
    panel(root, 1, 'Timber 2', second, FRONT_LEFT, center, [], field_width=SPLICE_OVERVIEW_WIDTH,
          labels=feature_labels(second, faces))
    return root


def offset_shiho_kama_example():
    """Cut the basic four-sided gooseneck with its shoulder inset a timber depth past the goosenecks."""
    arrangement = create_canonical_example_splice_joint_timbers()
    width = arrangement.timber1.size[0]
    return cut_practice_four_sided_gooseneck_with_dadoes_splice_joint_on_coaxial_matched_timbers(
        arrangement, gooseneck_length=2 * width, timber1_shoulder_position_from_timber1_end=2 * width + arrangement.timber1.size[1],
        gooseneck_small_width=width / 4, gooseneck_large_width=width / 2, gooseneck_head_length=2 * width / 3,
        dado_depth=width / 4, dado_width=width / 8,
    )


def shiho_kama(joint, faces=()):
    """Draw both cut ends of the four-sided gooseneck, with the lengths measured on timber 1's upper face."""
    cuts = {ct.timber.ticket.path: ct for ct in Frame.from_joints([joint]).cut_timbers}
    first, second = cuts['timber1'], cuts['timber2']
    timber = first.timber
    axis = as_ndarray(timber.get_length_direction_global())
    across, up = (as_ndarray(d) for d in (timber.get_width_direction_global(), timber.get_height_direction_global()))
    nominal_end = as_ndarray(timber.get_bottom_position_global()) + float(timber.length) * axis
    width, depth = float(timber.size[0]), float(timber.size[1])
    length, shoulder = 2 * width, 2 * width + depth
    head = length / 3
    # The face across the width shows the widths scaled by depth / width.
    small, large = width / 4 * depth / width, width / 2 * depth / width
    side = max((1, -1), key=lambda sign: sign * across @ np.array(FRONT_LEFT))

    def on_face(u, y):
        return nominal_end + u * axis + side * width / 2 * across + y * up

    root = sheet('Four-sided gooseneck splice', 'Both cut ends: two gooseneck bars run across the diagonal, one gooseneck to a face, a dado at every long edge.')
    center = nominal_end + (-shoulder + length / 2) * axis
    view, project = panel(root, 0, 'Timber 1', first, FRONT_LEFT, center, [], field_width=SPLICE_OVERVIEW_WIDTH,
                          labels=feature_labels(first, faces))
    annotate(view, 'gooseneck_length', (on_face(-shoulder, -small / 2), on_face(-shoulder + length, -small / 2)), project, -60)
    annotate(view, 'gooseneck_head_length', (on_face(-shoulder + length - head, large / 2), on_face(-shoulder + length, large / 2)), project, 50)
    # A dado stands at every long edge; measure the one nearest the camera.
    lift = max((1, -1), key=lambda sign: sign * up @ np.array(FRONT_LEFT))
    annotate(view, 'dado_depth', (on_face(-shoulder, lift * depth / 2), on_face(-shoulder + width / 4, lift * depth / 2)), project, 40)
    panel(root, 1, 'Timber 2', second, FRONT_LEFT, center, [], field_width=SPLICE_OVERVIEW_WIDTH,
          labels=feature_labels(second, faces))
    return root


def offset_shiho_ari_example():
    """Cut the basic four-sided dovetail with its shoulder inset a timber depth past the dovetails."""
    arrangement = create_canonical_example_splice_joint_timbers()
    width = arrangement.timber1.size[0]
    return cut_practice_four_sided_dovetail_splice_joint_on_coaxial_matched_timbers(
        arrangement, dovetail_small_width=width / 4, dovetail_angle=float(np.arctan(1 / 6)), dovetail_length=width,
        timber1_shoulder_position_from_timber1_end=width + arrangement.timber1.size[1],
    )


def shiho_ari(joint, faces=()):
    """Draw timber 1's front face square on, where the dovetail shows true, with its measures; and timber 2's cut end."""
    cuts = {ct.timber.ticket.path: ct for ct in Frame.from_joints([joint]).cut_timbers}
    first, second = cuts['timber1'], cuts['timber2']
    timber = first.timber
    axis = as_ndarray(timber.get_length_direction_global())
    front_face = (create_canonical_example_splice_joint_timbers().front_face_on_timber1 or TimberLongFace.FRONT).to.face()
    front = np.round(as_ndarray(timber.get_face_direction_global(front_face)), 9)
    # Up the sheet, so timber 1's end points right.
    across = np.cross(front, axis)
    nominal_end = as_ndarray(timber.get_bottom_position_global()) + float(timber.length) * axis
    width, depth = float(timber.size[0]), float(timber.size[1])
    length, shoulder, small = width, width + depth, width / 4
    large = small + 2 * length / 6

    def on_face(u, y):
        return nominal_end + u * axis + float(timber.get_size_in_face_normal_axis(front_face)) / 2 * front + y * across

    root = sheet('Four-sided dovetail splice', 'Timber 1\'s front face, where a dovetail shows at its true size, and timber 2\'s cut end.')
    center = nominal_end + (-shoulder + length / 2) * axis
    view, project = panel(root, 0, 'Timber 1 · front face', first, tuple(front), on_face(-shoulder + length / 2, 0), [],
                          up_hint=tuple(across), labels=feature_labels(first, faces))
    annotate(view, 'dovetail_small_width', (on_face(-shoulder, -small / 2), on_face(-shoulder, small / 2)), project, 30, (120, 70))
    annotate(view, 'dovetail_length', (on_face(-shoulder, -large / 2), on_face(-shoulder + length, -large / 2)), project, -50)
    neck, square, tip = on_face(-shoulder, small / 2), on_face(-shoulder + length, small / 2), on_face(-shoulder + length, large / 2)
    annotate_plan_angle(view, 'dovetail_angle', project(neck), project(square), project(tip), (440, 70))
    panel(root, 1, 'Timber 2', second, FRONT_LEFT, center, [], field_width=SPLICE_OVERVIEW_WIDTH,
          labels=feature_labels(second, faces))
    return root


def mechigai(joint, faces=()):
    """Draw both cut ends of the plus-shaped stub tenon splice, with the tenon's measures on timber 1."""
    cuts = {ct.timber.ticket.path: ct for ct in Frame.from_joints([joint]).cut_timbers}
    first, second = cuts['timber1'], cuts['timber2']
    timber = first.timber
    axis = as_ndarray(timber.get_length_direction_global())
    across, up = (as_ndarray(d) for d in (timber.get_width_direction_global(), timber.get_height_direction_global()))
    nominal_end = as_ndarray(timber.get_bottom_position_global()) + float(timber.length) * axis
    width, height = float(timber.size[0]), float(timber.size[1])
    # The basic joint's sizes; the canonical front face is the one across the width.
    depth, front_stub, top_stub = min(width, height) / 2, height / 3, width / 3
    # Timber 1 is seen from its cut end; the face of each pair that the camera sees there.
    side = max((1, -1), key=lambda sign: sign * across @ np.array(BACK_RIGHT))
    lift = max((1, -1), key=lambda sign: sign * up @ np.array(BACK_RIGHT))

    def on_front(u, y):
        return nominal_end + u * axis + side * width / 2 * across + y * up

    def on_top(u, x):
        return nominal_end + u * axis + lift * height / 2 * up + x * across

    root = sheet('Plus-shaped stub tenon splice', 'Both cut ends: a stub tenon shaped like a plus, and the four corner blocks that fit around it.')
    center = nominal_end - depth / 2 * axis
    view, project = panel(root, 0, 'Timber 1', first, BACK_RIGHT, center, [], field_width=MECHIGAI_WIDTH,
                          labels=feature_labels(first, faces))
    annotate(view, 'stub_width (front)', (on_front(0, -front_stub / 2), on_front(0, front_stub / 2)), project, 30,
             caption_at=(150, 120))
    annotate(view, 'depth', (on_top(-depth, -side * top_stub / 2), on_top(0, -side * top_stub / 2)), project, 30,
             caption_at=(330, 345))
    annotate(view, 'stub_width (top)', (on_top(0, -top_stub / 2), on_top(0, top_stub / 2)), project, -30,
             caption_at=(455, 330))
    panel(root, 1, 'Timber 2', second, FRONT_LEFT, center, [], field_width=MECHIGAI_WIDTH,
          labels=feature_labels(second, faces))
    return root


def round_kai_no_kuchi_example():
    """Cut the basic X-shaped dadoed scarf on round timbers as wide as the canonical timber's diagonal."""
    size = create_canonical_example_splice_joint_timbers().timber1.size
    return cut_basic_practice_x_shaped_dadoed_scarf_joint_on_coaxial_matched_timbers(
        create_canonical_example_splice_joint_timbers(
            timber_config=RoundTimberConfig(diameter=float(np.hypot(float(size[0]), float(size[1]))))))


def kai_no_kuchi(joint, faces=()):
    """Draw both cut ends of the X-shaped dadoed scarf, with the joint's length and a ridge's measures on timber 1."""
    cuts = {ct.timber.ticket.path: ct for ct in Frame.from_joints([joint]).cut_timbers}
    first, second = cuts['timber1'], cuts['timber2']
    timber = first.timber
    axis = as_ndarray(timber.get_length_direction_global())
    across, up = (as_ndarray(d) for d in (timber.get_width_direction_global(), timber.get_height_direction_global()))
    nominal_end = as_ndarray(timber.get_bottom_position_global()) + float(timber.length) * axis
    width, height = float(timber.size[0]), float(timber.size[1])
    # The basic joint's sizes on a round timber; the canonical front face is the one across the width, and the X is at 45 degrees.
    length, dado = 3 * max(width, height), min(width, height) / 8
    # Timber 1 is seen from its cut end; the face of each pair that the camera sees there.
    side = max((1, -1), key=lambda sign: sign * across @ np.array(BACK_RIGHT))
    lift = max((1, -1), key=lambda sign: sign * up @ np.array(BACK_RIGHT))

    def on_x_cut(u, out, into_tongue=0.0):
        """Return the point `out` from the centerline along an X cut and `into_tongue` square to it, `u` past timber 1's end."""
        return (nominal_end + u * axis + (out + into_tongue) / np.sqrt(2) * side * across
                + (out - into_tongue) / np.sqrt(2) * lift * up)

    root = sheet('X-shaped dadoed scarf', 'Both cut ends of a round timber: two opposite quadrants of each run on as tongues, each with a ridge on its tip.')
    # Where an X cut meets the round's surface.
    edge = float(timber.diameter) / 2
    view, project = panel(root, 0, 'Timber 1', first, BACK_RIGHT, nominal_end, [], field_width=SPLICE_OVERVIEW_WIDTH,
                          labels=feature_labels(first, faces))
    annotate(view, 'length', (on_x_cut(-length / 2, edge), on_x_cut(length / 2, edge)), project, 40)
    annotate(view, 'dado_depth', (on_x_cut(length / 2, edge), on_x_cut(length / 2 + dado, edge)), project, 40,
             caption_at=(95, 105))
    annotate(view, 'dado_width', (on_x_cut(length / 2 + dado, edge / 2), on_x_cut(length / 2 + dado, edge / 2, dado)), project, -18,
             caption_at=(55, 215))
    panel(root, 1, 'Timber 2', second, FRONT_LEFT, nominal_end, [], field_width=SPLICE_OVERVIEW_WIDTH,
          labels=feature_labels(second, faces))
    return root


def yose_ari(joint, faces=()):
    """Draw the blind housed dovetail's tenon with its measures, and the housing with its entry mortise."""
    cuts = {ct.timber.ticket.path: ct for ct in Frame.from_joints([joint]).cut_timbers}
    butt, receiving = cuts['butt_timber'], cuts['receiving_timber']
    timber, beam = butt.timber, receiving.timber
    # The basic joint's sizes on the canonical timbers: front RIGHT, top its rotate_right().
    front, top = TimberLongFace.RIGHT, TimberLongFace.RIGHT.rotate_right()
    depth_dir = as_ndarray(timber.get_length_direction_global())
    slide, lateral = (as_ndarray(timber.get_face_direction_global(face)) for face in (top, front))
    slide_size, lateral_size = (float(timber.get_size_in_face_normal_axis(face)) for face in (top, front))
    entry = beam.get_closest_oriented_face_from_global_direction(-timber.get_length_direction_global())
    thickness = float(beam.get_size_in_face_normal_axis(entry))
    depth, length, offset, small = thickness / 3, slide_size / 3, slide_size / 6, lateral_size / 3
    large = small + 2 * depth / 6
    center = as_ndarray(beam.get_bottom_position_global()) + float(beam.length) / 2 * as_ndarray(beam.get_length_direction_global())
    origin = center - thickness / 2 * depth_dir + slide_size / 2 * slide

    def at(s, across, deep=0.0):
        return origin + s * slide + across * lateral + deep * depth_dir

    root = sheet('Blind housed dovetail', 'The dovetail tenon on the butt timber, and the dovetail housing with its entry mortise in the receiving timber.')
    view, project = panel(root, 0, 'Butt timber', butt, YOSE_ARI_TENON, at(-slide_size / 2, 0), [], field_width=YOSE_ARI_WIDTH,
                          labels=feature_labels(butt, faces))

    def beside(point, dx, dy):
        x, y = project(point)
        return x + dx, y + dy

    annotate(view, 'dovetail_small_width', (at(-offset, -small / 2), at(-offset, small / 2)), project, 30,
             caption_at=beside(at(-offset, 0), -150, 90))
    annotate(view, 'dovetail_depth', (at(-offset, large / 2), at(-offset, large / 2, depth)), project, 20,
             caption_at=beside(at(-offset, large / 2, depth), 130, -50))
    annotate(view, 'dovetail_length', (at(-offset - length, -large / 2, depth), at(-offset, -large / 2, depth)), project, -24,
             caption_at=beside(at(-offset - length / 2, -large / 2, depth), 60, 90))
    annotate(view, 'dovetail_offset_from_top_face', (at(-offset, lateral_size / 2), at(0, lateral_size / 2)), project, 24,
             caption_at=beside(at(-offset / 2, lateral_size / 2), -110, -45))
    panel(root, 1, 'Receiving timber', receiving, YOSE_ARI_HOUSING, at(-slide_size / 2, 0), [], field_width=YOSE_ARI_WIDTH,
          labels=feature_labels(receiving, faces))
    return root


def offset_sumi_niho_kama_example():
    """Cut the basic diagonal gooseneck with its shoulder inset a timber depth past the gooseneck."""
    arrangement = create_canonical_example_splice_joint_timbers()
    width, depth = arrangement.timber1.size[0], arrangement.timber1.size[1]
    span = 2 * width * depth / float(np.hypot(float(width), float(depth)))
    return cut_practice_diagonal_gooseneck_with_dadoes_splice_joint_on_coaxial_matched_timbers(
        arrangement, gooseneck_length=2 * width, timber1_shoulder_position_from_timber1_end=2 * width + depth,
        gooseneck_small_width=span / 4, gooseneck_large_width=span / 2, gooseneck_head_length=2 * width / 3,
        dado_depth=width / 4, dado_width=span / 8,
    )


def sumi_niho_kama(joint, faces=()):
    """Draw both cut ends looking straight at a long edge the gooseneck wraps, where its profile shows true, with its measures on timber 1."""
    cuts = {ct.timber.ticket.path: ct for ct in Frame.from_joints([joint]).cut_timbers}
    first, second = cuts['timber1'], cuts['timber2']
    timber = first.timber
    arrangement = create_canonical_example_splice_joint_timbers()
    front_face = arrangement.front_face_on_timber1 or TimberLongFace.FRONT
    top_face = arrangement.top_face_on_timber1 or front_face.rotate_right()
    axis = as_ndarray(timber.get_length_direction_global())
    front, top = (as_ndarray(timber.get_face_direction_global(face.to.face())) for face in (front_face, top_face))
    half_front, half_top = (float(timber.get_size_in_face_normal_axis(face.to.face())) / 2 for face in (front_face, top_face))
    nominal_end = as_ndarray(timber.get_bottom_position_global()) + float(timber.length) * axis
    # The gooseneck slides in along the diagonal to this long edge; its widths are square to that.
    edge = half_front * front + half_top * top
    slide = edge / np.linalg.norm(edge)
    across = np.cross(slide, axis)
    width, depth = float(timber.size[0]), float(timber.size[1])
    span = 2 * width * depth / float(np.hypot(width, depth))
    length, shoulder, head = 2 * width, 2 * width + depth, 2 * width / 3
    small, large, dado_depth, dado_width = span / 4, span / 2, width / 4, span / 8

    def at(u, w):
        return nominal_end + u * axis + edge + w * across

    root = sheet('Diagonal gooseneck splice', 'Both cut ends seen along the diagonal the gooseneck runs on: its profile at true size on timber 1, and the socket it slides into on timber 2.')
    center = at(-shoulder + length / 2, 0)
    views = dict(field_width=0.46, up_hint=tuple(across))
    view, project = panel(root, 0, 'Timber 1 · along the diagonal', first, tuple(slide), center, [], **views,
                          labels=feature_labels(first, faces))
    tip, neck = -shoulder + length, -shoulder + (length - head) / 2
    annotate(view, 'gooseneck_length', (at(-shoulder, -large / 2), at(tip, -large / 2)), project, -34)
    annotate(view, 'gooseneck_head_length', (at(tip - head, large / 2), at(tip, large / 2)), project, 30, (430, 60))
    annotate(view, 'gooseneck_small_width', (at(neck, -small / 2), at(neck, small / 2)), project, 0, (250, 60))
    annotate(view, 'gooseneck_large_width', (at(tip - head, -large / 2), at(tip - head, large / 2)), project, 0, (420, 345))
    annotate(view, 'dado_depth', (at(-shoulder, span / 2), at(-shoulder + dado_depth, span / 2)), project, 24, (110, 60))
    annotate(view, 'dado_width', (at(-shoulder + dado_depth, -span / 2), at(-shoulder + dado_depth, -span / 2 + dado_width)),
             project, -24, (110, 345))
    panel(root, 1, 'Timber 2 · along the diagonal', second, tuple(slide), center, [], **views,
          labels=feature_labels(second, faces))
    return root

def kakushi_arrangement():
    """Return 3.5"x5.5" splice timbers with the scarf showing on the 5.5" front face and the 3.5" upward face."""
    timbers = create_canonical_example_splice_joint_timbers(timber_size=create_v2(inches(11, 2), inches(7, 2)))
    return replace(timbers, front_face_on_timber1=TimberLongFace.FRONT, top_face_on_timber1=TimberLongFace.RIGHT)


def offset_kakushi_example():
    """Cut the basic blind scarf proportions with the joint center inset and the middle cut off the centerline."""
    arrangement = kakushi_arrangement()
    height = arrangement.timber1.get_size_in_face_normal_axis(TimberLongFace.RIGHT)
    depth = arrangement.timber1.get_size_in_face_normal_axis(TimberLongFace.FRONT)
    return cut_practice_blind_dadoed_and_rebated_scarf_joint_on_parallel_and_face_aligned_timbers(
        arrangement, rebated_shoulder_depth=height / 5, scarf_length=18 * height / 5, dado_depth=height / 5,
        joint_center_relative_to_timber1_end=height, top_side_middle_cut_lateral_offset=depth / 8,
    )


def kakushi(joint, faces=()):
    """Draw the blind scarf's profile on the front face, its middle cut on the top face, and both cut ends."""
    cuts = {ct.timber.ticket.path: ct for ct in Frame.from_joints([joint]).cut_timbers}
    first, second = cuts['timber1'], cuts['timber2']
    timber = first.timber
    axis = as_ndarray(timber.get_length_direction_global())
    front = as_ndarray(timber.get_face_direction_global(TimberLongFace.FRONT.to.face()))
    top = as_ndarray(timber.get_face_direction_global(TimberLongFace.RIGHT.to.face()))
    height = float(timber.get_size_in_face_normal_axis(TimberLongFace.RIGHT.to.face()))
    depth = float(timber.get_size_in_face_normal_axis(TimberLongFace.FRONT.to.face()))
    nominal_end = as_ndarray(timber.get_bottom_position_global()) + float(timber.length) * axis
    center = nominal_end - height * axis
    half, shoulder, dado, offset = 2 * height, height / 5, height / 5, height / 8
    lean = shoulder / (2 * half)

    def at(u, v, w):
        """Return the point u into timber 1 from the peg, v toward the top face and w toward the front face."""
        return center - u * axis + v * top + w * front

    root = sheet('Blind dadoed and rebated scarf', 'Scarf profile on the front face, middle cut on the top face, and both cut ends.', rows=2)
    face = depth / 2
    # The scarf is four heights long; leave a height of timber either side.
    field = 6 * height
    view, project = panel(root, 0, 'Scarf profile · front face', first, SIDE, center, [], field_width=field,
                          labels=feature_labels(first, faces))
    annotate(view, 'scarf_length', (at(-half + dado, 0, face), at(half - dado, 0, face)), project, 96)
    annotate(view, 'dado_depth', (at(-half, height / 2, face), at(-half + dado, height / 2, face)), project, 24, (500, 160))
    # The rebated shoulder stands square to the scarf, across the peg hole.
    run = np.sqrt(1 - lean ** 2)
    near = np.array([half - run * (half * run + shoulder / 2), lean * (half * run + shoulder / 2)])
    far = near - shoulder * np.array([lean, run])
    annotate(view, 'rebated_shoulder_depth', (at(near[0], near[1], face), at(far[0], far[1], face)), project, -30, (190, 120))
    annotate(view, 'joint_center_relative_to_timber1_end', (at(0, -height / 2, face), at(-height, -height / 2, face)),
             project, -40, (330, 350))
    view, project = panel(root, 1, 'Middle cut · top face', first, PLAN, center, [], field_width=field,
                          up_hint=(0, 1, 0), labels=feature_labels(first, faces))
    annotate(view, 'top_side_middle_cut_lateral_offset', (at(half / 2, height / 2, 0), at(half / 2, height / 2, -offset)), project, 30,
             (150, 110))
    panel(root, 2, 'Timber 1 · from behind and below', first, BELOW, center, [], field_width=field,
          labels=feature_labels(first, faces))
    panel(root, 3, 'Timber 2 · housing', second, FRONT_LEFT, center, [], field_width=field,
          labels=feature_labels(second, faces))
    return root


def hakosen_arrangement():
    """Return 4"x4" splice timbers with the scarfs showing on the front face and the upward face."""
    timbers = create_canonical_example_splice_joint_timbers(timber_size=create_v2(inches(4), inches(4)))
    return replace(timbers, front_face_on_timber1=TimberLongFace.FRONT, top_face_on_timber1=TimberLongFace.RIGHT)


def hakosen_sizes(width):
    """Return the basic proportions: half the scarf, the shoulder depth, the dado width and depth, and the L's thickness."""
    scarf, dado_width = 2.5 * width, width / 6
    shoulder = dado_width * scarf / np.sqrt(scarf ** 2 + dado_width ** 2)
    return scarf / 2, shoulder, dado_width, width / 8, width / 2 - dado_width


def offset_hakosen_example():
    """Cut the basic L-shaped scarf proportions with the joint center inset."""
    arrangement = hakosen_arrangement()
    width = float(arrangement.timber1.size[0])
    half, shoulder, _, dado, wall = hakosen_sizes(width)
    return cut_practice_L_shaped_dadoed_and_rebated_scarf_joint_on_coaxial_matched_square_timbers(
        arrangement, scarf_length=2 * (half - dado), rebated_shoulder_depth=shoulder, dado_depth=dado,
        front_face_joint_centerline_lateral_distance_from_outer_face=wall,
        top_face_joint_centerline_lateral_distance_from_outer_face=wall,
        joint_center_relative_to_timber1_end=1.5 * width,
    )


def hakosen(joint, faces=()):
    """Draw the L-shaped scarf's profile on the front and top faces, and both cut ends."""
    cuts = {ct.timber.ticket.path: ct for ct in Frame.from_joints([joint]).cut_timbers}
    first, second = cuts['timber1'], cuts['timber2']
    timber = first.timber
    axis = as_ndarray(timber.get_length_direction_global())
    front = as_ndarray(timber.get_face_direction_global(TimberLongFace.FRONT.to.face()))
    top = as_ndarray(timber.get_face_direction_global(TimberLongFace.RIGHT.to.face()))
    width = float(timber.size[0])
    nominal_end = as_ndarray(timber.get_bottom_position_global()) + float(timber.length) * axis
    center = nominal_end - 1.5 * width * axis
    half, shoulder, _, dado, wall = hakosen_sizes(width)
    face, line = width / 2, wall - width / 2
    lean = shoulder / (2 * half)

    def at(u, v, w):
        """Return the point u into timber 1 from the keys, v toward the top face and w toward the front face."""
        return center - u * axis + v * top + w * front

    root = sheet('L-shaped dadoed and rebated scarf', 'The same scarf profile on the front face and the top face, and both cut ends.', rows=2)
    # The scarf is two and a half widths long; leave a width of timber either side.
    field = 4.5 * width
    view, project = panel(root, 0, 'Scarf profile · front face', first, SIDE, center, [], field_width=field,
                          labels=feature_labels(first, faces))
    annotate(view, 'scarf_length', (at(-half + dado, face, face), at(half - dado, face, face)), project, 40)
    annotate(view, 'dado_depth', (at(-half, line, face), at(-half + dado, line, face)), project, -60, (470, 305))
    # The rebated shoulder stands square to the scarf, across the key hole.
    run = np.sqrt(1 - lean ** 2)
    near = np.array([half - run * (half * run + shoulder / 2), lean * (half * run + shoulder / 2)])
    far = near - shoulder * np.array([lean, run])
    annotate(view, 'rebated_shoulder_depth', (at(near[0], line + near[1], face), at(far[0], line + far[1], face)), project, -30, (330, 150))
    annotate(view, 'joint_center_relative_to_timber1_end', (at(0, -face, face), at(-1.5 * width, -face, face)),
             project, -75, (330, 355))
    annotate(view, 'front_face_joint_centerline_\nlateral_distance_from_outer_face', (at(half, -face, face), at(half, line, face)),
             project, -40, (150, 290))
    view, project = panel(root, 1, 'Scarf profile · top face', first, PLAN, center, [], field_width=field,
                          up_hint=(0, 1, 0), labels=feature_labels(first, faces))
    annotate(view, 'top_face_joint_centerline_\nlateral_distance_from_outer_face', (at(half, face, -face), at(half, face, line)),
             project, -40, (190, 70))
    panel(root, 2, 'Timber 1 · from behind and below', first, BELOW, center, [], field_width=field,
          labels=feature_labels(first, faces))
    panel(root, 3, 'Timber 2 · housing', second, FRONT_LEFT, center, [], field_width=field,
          labels=feature_labels(second, faces))
    return root


def daimochi_arrangement():
    """Return 4"x5" splice timbers on edge, the scarf showing on the 5" front face."""
    timbers = create_canonical_example_splice_joint_timbers(timber_size=create_v2(inches(5), inches(4)))
    return replace(timbers, front_face_on_timber1=TimberLongFace.FRONT, top_face_on_timber1=TimberLongFace.RIGHT)


def offset_daimochi_example():
    """Cut the basic stub tenoned scarf proportions with the joint center inset."""
    arrangement = daimochi_arrangement()
    height = arrangement.timber1.get_size_in_face_normal_axis(TimberLongFace.RIGHT)
    depth = arrangement.timber1.get_size_in_face_normal_axis(TimberLongFace.FRONT)
    return cut_practice_stub_tenoned_scarf_joint_on_aligned_timbers(
        arrangement, scarf_length=height * 5 / 2, shoulder_height=height / 5, step_length=height / 8,
        stub_tenons=SpliceLapStubTenonParameters.single_stub_tenon(depth / 4), stub_tenon_depth=depth / 4,
        joint_center_relative_to_timber1_end=height,
    )


def daimochi(joint, faces=()):
    """Draw the stub tenoned scarf's profile on the front face, and both cut ends."""
    cuts = {ct.timber.ticket.path: ct for ct in Frame.from_joints([joint]).cut_timbers}
    first, second = cuts['timber1'], cuts['timber2']
    timber = first.timber
    axis = as_ndarray(timber.get_length_direction_global())
    front = as_ndarray(timber.get_face_direction_global(TimberLongFace.FRONT.to.face()))
    top = as_ndarray(timber.get_face_direction_global(TimberLongFace.RIGHT.to.face()))
    height = float(timber.get_size_in_face_normal_axis(TimberLongFace.RIGHT.to.face()))
    depth = float(timber.get_size_in_face_normal_axis(TimberLongFace.FRONT.to.face()))
    nominal_end = as_ndarray(timber.get_bottom_position_global()) + float(timber.length) * axis
    center = nominal_end - height * axis
    half, shoulder, half_step, stub = height * 5 / 4, height / 5, height / 16, depth / 4
    pin_size = depth / 4
    pin_u = half_step + (half - half_step) / 2
    pin_v = (height / 2 - shoulder - half_step) / 2

    def at(u, v, w):
        """Return the point u into timber 1 from the joint center, v toward the top face and w toward the front face."""
        return center - u * axis + v * top + w * front

    root = sheet('Stub tenoned scarf', 'Scarf profile on the front face, and both cut ends.', rows=2)
    face = depth / 2
    # The scarf is two and a half heights long; leave a height and a half of timber either side.
    field = 5.5 * height
    view, project = panel(root, 0, 'Scarf profile · front face', first, SIDE, center, [], field_width=field,
                          labels=feature_labels(first, faces))
    annotate(view, 'scarf_length', (at(-half, -height / 2, face), at(half, -height / 2, face)), project, -70)
    annotate(view, 'shoulder_height', (at(half, height / 2, face), at(half, height / 2 - shoulder, face)), project, -30, (130, 110))
    annotate(view, 'step_length', (at(half_step, half_step, face), at(-half_step, half_step, face)), project, 40, (330, 150))
    annotate(view, 'joint_center_relative_to_timber1_end', (at(0, -height / 2, face), at(-height, -height / 2, face)),
             project, -30, (330, 365))
    annotate(view, 'stub_tenon_depth', (at(-half, -height / 2 + shoulder, face), at(-half - stub, -height / 2 + shoulder, face)),
             project, 40, (440, 130))
    view, project = panel(root, 1, 'Pins · top face', first, PLAN, center, [], field_width=field,
                          up_hint=(0, 1, 0), labels=feature_labels(first, faces))
    annotate(view, 'pin_size', (at(pin_u - pin_size / 2, pin_v, -pin_size / 2), at(pin_u + pin_size / 2, pin_v, -pin_size / 2)),
             project, 40, (200, 110))
    annotate(view, 'stub_tenons', (at(-half - stub, -height / 2 + shoulder, -stub / 2), at(-half - stub, -height / 2 + shoulder, stub / 2)),
             project, 30, (440, 120))
    panel(root, 2, 'Timber 1 · lower', first, FRONT_LEFT, center, [], field_width=field,
                          labels=feature_labels(first, faces))
    panel(root, 3, 'Timber 2 · from below', second, BELOW, center, [], field_width=field,
          labels=feature_labels(second, faces))
    return root

def _splice_faces(*arguments, front=None):
    splice = create_canonical_example_splice_joint_timbers()
    if front is not None:
        splice = replace(splice, front_face_on_timber1=front)
    return given(splice, *(arguments or ('timber1_end', 'timber2_end', 'front_face_on_timber1')))


# The faces and ends each drawing's pattern gives its joint function, named as the function's arguments.
FACES = {
    'mortise-and-tenon': lambda: given(create_canonical_example_butt_joint_timbers(), 'butt_timber_end',
                                       'front_face_on_butt_timber'),
    'tongue-and-fork': lambda: given(create_canonical_example_right_angle_corner_joint_timbers(), 'timber1_end',
                                     'timber2_end', 'front_face_on_timber1'),
    'lapped-gooseneck': lambda: (
        Face('timber1', create_canonical_example_splice_joint_timbers().timber1_end, 'receiving_timber_end'),
        Face('timber2', TimberLongFace.RIGHT, 'gooseneck_timber_face')),
    'lapped-dovetail': lambda: _splice_faces('timber1_end', 'front_face_on_timber1', front=TimberLongFace.RIGHT),
    'kanawa-tsugi': lambda: _splice_faces('timber1_end', 'front_face_on_timber1', front=TimberLongFace.FRONT),
    'shiho-isuka-tsugi': _splice_faces,
    'isuka-tsugi': _splice_faces,
    'shiho-kama-tsugi': _splice_faces,
    'shiho-ari-tsugi': _splice_faces,
    'mechigai-tsugi': _splice_faces,
    'kai-no-kuchi-tsugi': _splice_faces,
    'yose-ari': lambda: given(
        replace(create_canonical_example_butt_joint_timbers(), front_face_on_butt_timber=TimberLongFace.RIGHT,
                top_face_on_butt_timber=TimberLongFace.RIGHT.rotate_right()),
        'butt_timber_end', 'front_face_on_butt_timber', 'top_face_on_butt_timber'),
    'sumi-niho-kama-tsugi': _splice_faces,
    'kakushi-kanawa-tsugi': lambda: given(kakushi_arrangement(), 'timber1_end', 'front_face_on_timber1',
                                          'top_face_on_timber1'),
    'hakosen-tsugi': lambda: given(hakosen_arrangement(), 'timber1_end', 'front_face_on_timber1', 'top_face_on_timber1'),
    'daimochi-tsugi': lambda: given(daimochi_arrangement(), 'timber1_end', 'front_face_on_timber1', 'top_face_on_timber1'),
    'drop-in-dovetail': lambda: given(
        replace(create_canonical_example_butt_joint_timbers(), front_face_on_butt_timber=TimberLongFace.RIGHT),
        'butt_timber_end', 'front_face_on_butt_timber'),
}


def main(only=()):
    """Write the joint diagrams: all of them, or just the ids in `only`."""
    from tools.joint_doc_patterns import CATALOG, render_entry

    splice = create_canonical_example_splice_joint_timbers()
    scarf_length = 3 * max(splice.timber1.size)
    valley = scarf_length + splice.timber1.size[1]
    drawings = {
        'mortise-and-tenon': lambda faces: mortise_and_tenon(offset_tenon_example(), faces),
        'tongue-and-fork': lambda faces: tongue_and_fork(example_basic_tongue_and_fork_joint(), faces),
        'lapped-gooseneck': lambda faces: gooseneck(example_basic_lapped_gooseneck_joint(), faces),
        'lapped-dovetail': lambda faces: lapped_dovetail(example_basic_lapped_dovetail_joint(), faces),
        'kanawa-tsugi': lambda faces: scarf(offset_scarf_example(), faces),
        'shiho-isuka-tsugi': lambda faces: shiho(offset_shiho_example(), scarf_length, valley, faces),
        'isuka-tsugi': lambda faces: isuka(offset_isuka_example(), scarf_length, valley, faces),
        'shiho-kama-tsugi': lambda faces: shiho_kama(offset_shiho_kama_example(), faces),
        'shiho-ari-tsugi': lambda faces: shiho_ari(offset_shiho_ari_example(), faces),
        'mechigai-tsugi': lambda faces: mechigai(example_basic_plus_shaped_stub_mortise_and_tenon_splice_joint(), faces),
        'kai-no-kuchi-tsugi': lambda faces: kai_no_kuchi(round_kai_no_kuchi_example(), faces),
        'yose-ari': lambda faces: yose_ari(example_basic_blind_housed_dovetail_joint(), faces),
        'sumi-niho-kama-tsugi': lambda faces: sumi_niho_kama(offset_sumi_niho_kama_example(), faces),
        'kakushi-kanawa-tsugi': lambda faces: kakushi(offset_kakushi_example(), faces),
        'hakosen-tsugi': lambda faces: hakosen(offset_hakosen_example(), faces),
        'daimochi-tsugi': lambda faces: daimochi(offset_daimochi_example(), faces),
        'drop-in-dovetail': lambda faces: dovetail(example_basic_dropin_dovetail_butt_joint(), faces),
    }
    unknown = set(only) - set(drawings) - {entry[1] for entry in CATALOG}
    if unknown:
        raise SystemExit(f"no diagram for {sorted(unknown)}")
    for name, draw in drawings.items():
        if not only or name in only:
            save(draw(FACES[name]()), name + '.svg')
            print(name)
    for entry in CATALOG:
        if not only or entry[1] in only:
            render_entry(entry)
            print(entry[1])


if __name__ == '__main__':
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--only', nargs='+', default=(), metavar='ID', help='draw just these joints')
    main(parser.parse_args().only)
