"""The drawing styles of the joints page renders, the joint drawings and the shorts.

INDIGO, the default: hairline indigo edges on washi paper, stock faces in a soft grey tone, and the
faces the joinery cut in pale indigo, so the cuts read at a glance. Accessories (wedges, pegs, splines, keys) are
one warm wood tone.
"""

from dataclasses import dataclass
from xml.etree import ElementTree as ET

import numpy as np

from kumiki.csg.cutcsg import Difference
from kumiki.drawings import svg as S
from kumiki.rule import as_ndarray, create_v3


@dataclass(frozen=True)
class JointStyle:
    """The colours and line weights of one drawing style. Widths and `wobble` are in pixels."""

    paper: str = "#f3f1ea"
    ink: str = "#22385a"
    stock_surface: str = "#f6f5f0"
    # The faces the joinery cut.
    cut_surface: str = "#b9c8dc"
    # Stock seen square on, where no second face sets it off from the paper; the stock tone if None.
    flat_stock_surface: str | None = "#e2dfd5"
    accessory_surface: str = "#e0bd8b"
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
                            shade=0.2, paper_grain=0, flat_stock_surface=None, accessory_surface="#c9a36b"),
    "sumi": JointStyle(paper="#1c1b19", ink="#ece6d8", stock_surface="#2d2b27", cut_surface="#a8643c",
                       shade=0.25, paper_grain=0, flat_stock_surface=None, accessory_surface="#c9a36b"),
    "kraft": JointStyle(paper="#d9c3a0", ink="#3a2a1c", stock_surface="#ecdcbd", cut_surface="#c98a5a", shade=0.15,
                       flat_stock_surface=None, accessory_surface="#b9834f"),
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


def _faces(members, view, see_through=()):
    """Yield each member's key and its visible faces as (path, how lit, whether the joinery cut it).

    A member in `see_through` hides no faces, its own included, so the cuts inside it show.
    """
    keys = list(members)
    projected_members = {key: view.world(members[key].triangles @ members[key].rotation.T + members[key].origin)
                         for key in keys}

    triangles = [t for key in keys if key not in see_through for t in projected_members[key]]
    occluders = S.ProjectedFaces(np.asarray(triangles).reshape(-1, 3, 3), np.zeros(len(triangles), int))
    for key in keys:
        solid = members[key]
        local = solid.triangles
        # Stock faces lie on the member's bounding box, or on the surface of the shape its cuts were taken from.
        low, high = local.reshape(-1, 3).min(axis=0), local.reshape(-1, 3).max(axis=0)
        stock = solid.root.base if isinstance(solid.root, Difference) else solid.root
        local_normals = np.cross(local[:, 1] - local[:, 0], local[:, 2] - local[:, 0])

        def on_stock(i):
            """Return whether triangle `i` lies on the stock's surface and faces the way it does."""
            corners = [create_v3(*corner) for corner in local[i]]
            if not all(stock.is_point_on_boundary(corner, eps=1e-6) for corner in corners):
                return False
            outward = stock.get_outward_normal(corners[0], eps=1e-6)
            return outward is not None and float(as_ndarray(outward) @ local_normals[i]) > 0.9 * np.linalg.norm(local_normals[i])

        projected = projected_members[key]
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
            faces.append((" ".join(parts), max(0.0, float(normal @ _LIGHT)), not (on_box or on_stock(i))))
        yield key, faces


def render_view(members, ghosts, camera, width, height, *args, appearances=None, shading=False, paper=True,
                style=INDIGO, flat=False, **kwargs):
    """Render like `render_svg_view`, in `style`; `flat` draws the stock in the style's tone for a view square on to a face.

    Members drawn see-through stay see-through, and are drawn over the others. A member whose appearance has
    `accessory` set is drawn in the accessory tone.
    """
    stock = style.flat_stock_surface if flat and style.flat_stock_surface else style.stock_surface
    appearances = appearances or {}
    # The base renderer wants every key; the fills it draws from them are not used.
    full = {key: {"surface": stock, "edge": style.ink, "opacity": 1, "edgeOpacity": 1, "width": 1, **appearance}
            for key, appearance in appearances.items()}
    base = S.render_svg_view(members, ghosts, camera, width, height, *args, appearances=full, shading=False,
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
    shown = {k: s for k, s in members.items() if k not in ghosts and appearances.get(k, {}).get("opacity", 1) > 0}
    see_through = {k for k in shown if appearances.get(k, {}).get("opacity", 1) < 1}
    drawn = sorted(_faces(shown, view, see_through), key=lambda member: member[0] in see_through)
    for key, faces in drawn:
        opacity = appearances.get(key, {}).get("opacity", 1)
        if not faces:
            continue
        accessory = appearances.get(key, {}).get("accessory", False)
        silhouette = " ".join(path for path, _, _ in faces)
        if opacity >= 1:
            ET.SubElement(outline, "path", d=silhouette)
        group = ET.SubElement(bodies, "g", {"data-member": key, "opacity": f"{opacity:.3g}"})
        for path, lit, cut in faces:
            surface = style.accessory_surface if accessory else style.cut_surface if cut else stock
            color = _hex(_rgb(surface) * (1 - style.shade * (1 - lit)))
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
