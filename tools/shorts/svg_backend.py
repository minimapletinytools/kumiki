"""Draw a shot's frames as SVG, with the joints page's renderer."""

import math
from copy import copy
from dataclasses import replace
import textwrap
from fnmatch import fnmatchcase
from xml.etree import ElementTree as ET

import numpy as np

from kumiki import Frame
from kumiki.drawings.svg import DrawingSolid
from kumiki.rule import Matrix, Orientation, Transform, as_ndarray, create_v3
from kumiki.timber import solve_frame_assembly
from tools.joint_style import STYLES, render_view
from tools.render_joint_catalog import box_of, corners_of, depth, joint_box, members

from .shot import EASES, State

FONT = "Helvetica Neue, Helvetica, Arial, sans-serif"
# A shot's caption: its first line's baseline, as a part of the picture's height, and its size, of the width.
CAPTION_TOP = 0.13
CAPTION_SIZE = 1 / 15
# The subject's bounding sphere fills this much of the picture's shorter side.
FILL = 0.9


class Subject:
    """A built frame: its members and the steps that take it apart."""

    def __init__(self, built, gap, ease="linear", pause=0.0):
        frame = built if isinstance(built, Frame) else Frame.from_joints([built])
        self.frame = frame if frame.assembly is not None else frame.with_assembly_beta()
        self.parts = list(members(self.frame))
        solution = solve_frame_assembly(self.frame)
        self.steps = solution.steps if solution else ()
        self.gap = gap * depth(self.frame)
        self.ease, self.pause = EASES[ease], pause
        self._solids = {key: DrawingSolid(root, placement) for key, _, root, placement in self.parts}

    def placements(self, assembly):
        """Return each member's (rotation matrix, position) in the world, `assembly` of the way apart."""
        placed = {key: (np.asarray(placement.orientation.matrix.tolist(), float), as_ndarray(placement.position).astype(float))
                  for key, _, _, placement in self.parts}
        scrub = min(max(assembly, 0), 1) * len(self.steps)
        # A peg, wedge or tusk that left in an earlier step stays where it went: a later step may carry it
        # along with the timbers it lay against, which reads as a tusk following its tenon out. A timber may
        # move in several steps (first in a unit, then by itself), so it is not held back.
        loose = {key for key, kind, _, _ in self.parts if kind != "timber"}
        gone = set()
        for index, step in enumerate(self.steps):
            fraction = self.ease(min(max(scrub - index, 0) / (1 - self.pause), 1))
            if fraction <= 0:
                break
            for move in step.movements:
                if move.member_key in gone and move.member_key in loose:
                    continue
                rotation, position = placed[move.member_key]
                if move.rotation is not None:
                    turn = _turn(as_ndarray(move.rotation.axis_direction).astype(float), float(move.rotation.angle) * fraction)
                    pivot = as_ndarray(move.rotation.axis_position).astype(float)
                    placed[move.member_key] = (turn @ rotation, turn @ (position - pivot) + pivot)
                else:
                    reach = float(move.distance) + (0 if move.exact else self.gap)
                    placed[move.member_key] = (rotation, position + as_ndarray(move.direction).astype(float) * reach * fraction)
            gone.update(move.member_key for move in step.movements)
        return placed

    def solids(self, assembly):
        """Return the members as drawing solids, by "member-<key>"."""
        solids = {}
        for key, (rotation, position) in self.placements(assembly).items():
            solid = copy(self._solids[key])
            solid.rotation, solid.origin = rotation, position
            solid.placement = Transform(position=create_v3(*position), orientation=Orientation(Matrix(rotation.tolist())))
            solids[f"member-{key}"] = solid
        return solids

    def stages(self):
        """Return each step's stage name, in order."""
        return [step.name for step in self.steps]

    def spots(self, assembly, frame_on):
        """Return the points a camera must keep in view."""
        if frame_on == "everything":
            return np.concatenate([corners_of(*box_of(solid)) for solid in self.solids(assembly).values()])
        corners = joint_box(self.solids(0).values())
        start, moved = self.placements(0), self.placements(assembly)
        return np.concatenate([corners] + [corners + moved[key][1] - start[key][1] for key in moved])

    def appearances(self, opacity):
        """Return render_view's appearances for `opacity`, which is by glob of a timber's ticket path."""
        shown = {}
        for cut in self.frame.cut_timbers:
            for glob, value in opacity.items():
                if fnmatchcase(cut.timber.ticket.path, glob):
                    shown[f"member-{cut.timber.ticket.kumiki_id}"] = {"opacity": value}
        return shown


def _turn(axis, angle):
    """Return the matrix of a right-handed turn by `angle` radians about `axis`."""
    x, y, z = axis / np.linalg.norm(axis)
    cross = np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]])
    return np.eye(3) + math.sin(angle) * cross + (1 - math.cos(angle)) * cross @ cross


def view_axes(toward, azimuth=0.0, elevation=0.0):
    """Return the camera's (toward, right, up) after turning `azimuth` and rising `elevation` degrees."""
    x, y, z = np.asarray(toward, float) / np.linalg.norm(toward)
    around = math.atan2(y, x) + math.radians(azimuth)
    above = math.radians(min(max(math.degrees(math.asin(z)) + elevation, -89), 89))
    toward = np.array([math.cos(above) * math.cos(around), math.cos(above) * math.sin(around), math.sin(above)])
    right = np.cross((0, 0, 1), toward)
    right /= np.linalg.norm(right)
    return toward, right, np.cross(toward, right)


class Stage:
    """Draws the states of one subject from one fixed framing."""

    def __init__(self, build, states, *, toward, frame_on, gap, size, style, assembly_ease="linear", assembly_pause=0.0,
                 lift=0.0):
        self.build, self.toward, self.frame_on, self.gap = build, toward, frame_on, gap
        self.assembly_ease, self.assembly_pause, self.lift = assembly_ease, assembly_pause, lift
        # Wobbled lines take ten times as long to rasterize, and shimmer when they move.
        self.size, self.style = size, replace(STYLES[style], wobble=0)
        self._subjects = {}
        spots = np.concatenate([self.subject(state.params).spots(state.assembly, frame_on) for state in states])
        self.center = (spots.min(axis=0) + spots.max(axis=0)) / 2
        self.radius = float(np.linalg.norm(spots - self.center, axis=1).max())

    def subject(self, params):
        key = tuple(sorted(params.items()))
        if key not in self._subjects:
            self._subjects = {key: Subject(self.build(**params), self.gap, self.assembly_ease, self.assembly_pause)}
        return self._subjects[key]

    def draw(self, state: State):
        """Return the state's picture as an SVG element."""
        width, height = self.size
        _, right, up = view_axes(self.toward, state.azimuth, state.elevation)
        across = 2 * self.radius / FILL / state.zoom * max(1, width / height)
        tall = across * height / width
        camera = dict(center=self.center - up * self.lift * tall, right=right, up=up, width=across, height=tall)
        subject = self.subject(state.params)
        svg = render_view(subject.solids(state.assembly), set(), camera, width, height,
                          appearances=subject.appearances(state.opacity), style=self.style)
        if state.caption:
            caption(svg, state.caption, width, height * CAPTION_TOP, self.style)
        return svg


def caption(svg, text, width, top, style, size=None):
    """Write `text` centred across the picture, wrapped, its first line's baseline at `top`."""
    size = size or width * CAPTION_SIZE
    lines = textwrap.wrap(text, int(width * 0.86 / (size * 0.5)))
    element = ET.SubElement(svg, "text", {
        "font-family": FONT, "font-size": f"{size:.1f}", "fill": style.ink, "text-anchor": "middle",
        "stroke": style.paper, "stroke-width": f"{size / 5:.1f}", "paint-order": "stroke", "stroke-linejoin": "round"})
    for index, line in enumerate(lines):
        ET.SubElement(element, "tspan", x=f"{width / 2:.1f}", y=f"{top + index * size * 1.3:.1f}").text = line


def grid(pictures, columns, panel_size, style, title=""):
    """Return one SVG of `pictures`, (title, svg) pairs each `panel_size` pixels, `columns` across."""
    width, height = panel_size
    label = height * 0.07
    head = label * 2.2 if title else 0
    rows = math.ceil(len(pictures) / columns)
    sheet_width, sheet_height = columns * width, head + rows * (height + label * 1.6)
    sheet = ET.Element("svg", {"xmlns": "http://www.w3.org/2000/svg", "viewBox": f"0 0 {sheet_width} {sheet_height:.0f}",
                               "width": str(sheet_width), "height": f"{sheet_height:.0f}"})
    ET.SubElement(sheet, "rect", width="100%", height="100%", fill=style.paper)
    if title:
        caption(sheet, title, sheet_width, label * 1.5, style, size=label)
    for index, (name, picture) in enumerate(pictures):
        x, y = (index % columns) * width, head + (index // columns) * (height + label * 1.6)
        picture.attrib.update(x=str(x), y=f"{y:.0f}", width=str(width), height=str(height))
        sheet.append(picture)
        if name:
            caption(sheet, name, width, y + height + label * 0.9, style, size=label * 0.6)
            sheet[-1].set("transform", f"translate({x} 0)")
    return sheet
