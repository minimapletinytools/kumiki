"""The drawing styles of the joints page renders, the joint drawings and the shorts.

INDIGO, the default: hairline indigo edges on washi paper, stock faces in a soft grey tone, and the
faces the joinery cut in pale indigo, so the cuts read at a glance.
"""

from dataclasses import dataclass
from xml.etree import ElementTree as ET

import numpy as np

from kumiki.drawings import svg as S


@dataclass(frozen=True)
class JointStyle:
    """The colours and line weights of one drawing style. Widths and `wobble` are in pixels."""

    paper: str = "#f3f1ea"
    ink: str = "#22385a"
    stock_surface: str = "#f6f5f0"
    # The faces the joinery cut.
    cut_surface: str = "#b9c8dc"
    # How far a face turned fully from the light darkens.
    shade: float = 0.12
    edge_width: float = 0.6
    outline_width: float = 0.9
    # Line displacement, so edges look drawn rather than plotted.
    wobble: float = 0.25
    paper_grain: float = 0.05


INDIGO = JointStyle()
STYLES = {
    "indigo": INDIGO,
    "blueprint": JointStyle(paper="#1d3557", ink="#e6eef7", stock_surface="#27456e", cut_surface="#5b86b8",
                            shade=0.2, paper_grain=0),
    "sumi": JointStyle(paper="#1c1b19", ink="#ece6d8", stock_surface="#2d2b27", cut_surface="#a8643c",
                       shade=0.25, paper_grain=0),
    "kraft": JointStyle(paper="#d9c3a0", ink="#3a2a1c", stock_surface="#ecdcbd", cut_surface="#c98a5a", shade=0.15),
}
PAPER = INDIGO.paper
_LIGHT = np.array([-0.45, -0.6, 0.65]) / np.linalg.norm([-0.45, -0.6, 0.65])


def _rgb(color):
    return np.array([int(color[i:i + 2], 16) for i in (1, 3, 5)]) / 255


def _hex(rgb):
    return "#%02x%02x%02x" % tuple(int(round(v * 255)) for v in np.clip(rgb, 0, 1))


def _filters(defs, style):
    wobble = ET.SubElement(defs, "filter", id="ink-wobble", x="-5%", y="-5%", width="110%", height="110%")
    ET.SubElement(wobble, "feTurbulence", type="fractalNoise", baseFrequency="0.025", numOctaves="2", seed="3",
                  result="noise")
    ET.SubElement(wobble, "feDisplacementMap", {"in": "SourceGraphic", "in2": "noise", "scale": str(style.wobble * 2),
                                                "xChannelSelector": "R", "yChannelSelector": "G"})
    paper = ET.SubElement(defs, "filter", id="paper-grain", x="0", y="0", width="100%", height="100%")
    ET.SubElement(paper, "feTurbulence", type="fractalNoise", baseFrequency="0.9", numOctaves="3", seed="5")
    ET.SubElement(paper, "feColorMatrix", type="matrix",
                  values="0 0 0 0 0.35 0 0 0 0 0.3 0 0 0 0 0.22 1.1 0 0 0 -0.45")


def _faces(members, view):
    """Yield each member's key and its visible faces as (path, how lit, whether the joinery cut it)."""
    keys = list(members)
    triangles, owners = [], []
    for index, key in enumerate(keys):
        solid = members[key]
        triangles.extend(view.world(solid.triangles @ solid.rotation.T + solid.origin))
        owners.extend([index] * len(solid.triangles))
    occluders = S.ProjectedFaces(np.asarray(triangles).reshape(-1, 3, 3), np.asarray(owners))
    for key in keys:
        solid = members[key]
        local = solid.triangles
        # Stock faces lie on the member's bounding box; everything inside it was cut.
        low, high = local.reshape(-1, 3).min(axis=0), local.reshape(-1, 3).max(axis=0)
        projected = view.world(local @ solid.rotation.T + solid.origin)
        normals = -np.cross(projected[:, 1] - projected[:, 0], projected[:, 2] - projected[:, 0])
        lengths = np.linalg.norm(normals, axis=1)
        faces = []
        for i in np.flatnonzero(lengths > 1e-15):
            regions = occluders.visible_region(projected[i])
            if not regions:
                continue
            parts = []
            for region in regions:
                area = sum(p[0] * q[1] - p[1] * q[0] for p, q in zip(region, region[1:] + region[:1]))
                points = region if area > 0 else list(reversed(region))
                parts.append("M" + " L".join(S._xy(view.paper(p)) for p in points) + " Z")
            normal = normals[i] / lengths[i] * np.sign(normals[i][2])
            on_box = any(np.allclose(local[i][:, axis], bound[axis], atol=1e-6)
                         for axis in range(3) for bound in (low, high))
            faces.append((" ".join(parts), max(0.0, float(normal @ _LIGHT)), not on_box))
        yield key, faces


def render_view(members, ghosts, camera, width, height, *args, appearances=None, shading=False, paper=True,
                style=INDIGO, **kwargs):
    """Render like `render_svg_view`, in `style`. Members drawn see-through stay see-through."""
    appearances = appearances or {}
    base = S.render_svg_view(members, ghosts, camera, width, height, *args, appearances=appearances, shading=False,
                             **kwargs)
    view = S._Viewport(camera, width, height)
    svg = ET.Element("svg", {"xmlns": "http://www.w3.org/2000/svg", "viewBox": f"0 0 {width} {height}"})
    _filters(ET.SubElement(svg, "defs"), style)
    if paper:
        ET.SubElement(svg, "rect", width=str(width), height=str(height), fill=style.paper)
    outline = ET.SubElement(svg, "g", {"fill": "none", "stroke": style.ink, "stroke-width": str(style.outline_width * 2),
                                       "stroke-linejoin": "round"})
    if style.wobble:
        outline.set("filter", "url(#ink-wobble)")
    bodies = ET.SubElement(svg, "g")
    for key, faces in _faces({k: s for k, s in members.items() if k not in ghosts}, view):
        opacity = appearances.get(key, {}).get("opacity", 1)
        if opacity <= 0 or not faces:
            continue
        silhouette = " ".join(path for path, _, _ in faces)
        if opacity >= 1:
            ET.SubElement(outline, "path", d=silhouette)
        group = ET.SubElement(bodies, "g", {"data-member": key, "opacity": f"{opacity:.3g}"})
        for path, lit, cut in faces:
            color = _hex(_rgb(style.cut_surface if cut else style.stock_surface) * (1 - style.shade * (1 - lit)))
            ET.SubElement(group, "path", d=path, fill=color, stroke=color, attrib={"stroke-width": "0.5"})
    edges = base.find("g[@class='edges']")
    if edges is None:
        raise ValueError("render_svg_view drew no edges group")
    for group in edges.iter("g"):
        if "stroke" in group.attrib:
            group.set("stroke", style.ink)
            group.set("stroke-width", str(style.edge_width))
            group.set("stroke-opacity", "1")
    if style.wobble:
        edges.set("filter", "url(#ink-wobble)")
    svg.append(edges)
    for name in ("face-fills", "references"):
        layer = base.find(f"g[@class='{name}']")
        if layer is not None and len(layer):
            svg.append(layer)
    if paper and style.paper_grain:
        ET.SubElement(svg, "rect", width=str(width), height=str(height), filter="url(#paper-grain)",
                      opacity=str(style.paper_grain), style="pointer-events:none")
    return svg
