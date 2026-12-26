# Last checked on kumiki 0.9.0
"""
Decorative Joints Patterns
"""

__title__ = {"en": "Decorative cuts", "ja": "装飾の加工"}

from kumiki import *
from kumiki.csg.pathcsg import StraightSegment, ArcSegment

pattern_folders(KUMIKI_PATTERN_FOLDERS)


EXAMPLE_ROUNDOVER_DECORATION_OPTIONS = kiwari(
    radius=kiwari.length(inches(1, 2), minimum=inches(1, 8)),
)


@pattern('decorative/roundover', name={"en": "Roundover", "ja": "角の丸面"}, tags=["main"], kiwari=EXAMPLE_ROUNDOVER_DECORATION_OPTIONS)
def example_roundover_decoration(k: Optional[Kiwari] = None) -> Joint:
    """A single timber with all 12 edges rounded over."""
    k = EXAMPLE_ROUNDOVER_DECORATION_OPTIONS.resolve(k)
    timber = Timber(
        length=feet(4),
        size=Matrix([inches(4), inches(6)]),
        transform=Transform.identity(),
        ticket=TimberTicket(path="timber"),
    )
    return cut_practice_roundover_decoration(
        timber=timber,
        edges=list(TimberEdge),
        radius=k.length("radius"),
    )


EXAMPLE_ROUNDOVER_IMPERFECT_OPTIONS = kiwari(
    radius=kiwari.length(inches(1, 2), minimum=inches(1, 8)),
)


@pattern('decorative/roundover_imperfect', name={"en": "Imperfect roundover", "ja": "不揃いな丸面"}, tags=["main"], kiwari=EXAMPLE_ROUNDOVER_IMPERFECT_OPTIONS)
def example_roundover_imperfect(k: Optional[Kiwari] = None) -> Joint:
    """A single edge rounded over on an imperfect timber."""
    k = EXAMPLE_ROUNDOVER_IMPERFECT_OPTIONS.resolve(k)
    timber = Timber(
        length=feet(3),
        size=Matrix([inches(4), inches(4)]),
        transform=Transform.identity(),
        ticket=TimberTicket(path="timber"),
        rough_half_sizes=(
            create_v2(inches(2 + 1), inches(2)),
            create_v2(inches(2 + 1), inches(2)),
        ),
    )
    return cut_practice_roundover_decoration(
        timber=timber,
        edges=[TimberEdge.RIGHT_FRONT],
        radius=k.length("radius"),
    )


EXAMPLE_RAFTER_TAIL_SCALLOP_DECORATION_OPTIONS = kiwari(
    height=kiwari.length(inches(2)),
    length=kiwari.length(inches(4)),
)


@pattern('decorative/rafter_tail_scallop', name={"en": "Rafter tail scallop", "ja": "垂木鼻の繰り形"}, tags=["main"], kiwari=EXAMPLE_RAFTER_TAIL_SCALLOP_DECORATION_OPTIONS)
def example_rafter_tail_scallop_decoration(k: Optional[Kiwari] = None) -> Joint:
    """A rafter tail with a scalloped decorative cut on its underside near the tail end."""
    k = EXAMPLE_RAFTER_TAIL_SCALLOP_DECORATION_OPTIONS.resolve(k)
    timber = Timber(
        length=feet(4),
        size=Matrix([inches(4), inches(6)]),
        transform=Transform.identity(),
        ticket=TimberTicket(path="timber"),
    )
    return cut_practice_rafter_tail_scallop_corner_end_decoration(
        timber=timber,
        short_edge=TimberShortEdge.TOP_BACK,
        scallop_height=k.length("height"),
        scallop_length=k.length("length"),
    )


@pattern('decorative/path_extrusion_corner_end', name={"en": "Profiled corner end", "ja": "輪郭に沿って切った角の木口"}, tags=["main"])
def example_path_extrusion_corner_end_decoration() -> Joint:
    """
    A carved corner scoop at the bottom-right end of a timber.
    """
    timber = Timber(
        length=feet(4),
        size=Matrix([inches(6), inches(8)]),
        transform=Transform.identity(),
        ticket=TimberTicket(path="timber"),
    )
    bulge = ArcSegment(
        center=create_v2(inches(1), inches(3)), radius=inches(1),
        start_angle=pi, sweep_angle=pi / 2,
    )
    tuck = ArcSegment(
        center=create_v2(inches(2), inches(2)), radius=inches(1),
        start_angle=pi, sweep_angle=-pi / 2,
    )
    run = StraightSegment(tuck.end, create_v2(inches(4), scalar(0)))

    return cut_practice_path_extrusion_corner_end_decoration(
        timber=timber,
        cut_corner=TimberShortEdge.BOTTOM_RIGHT,
        cut_path=[bulge, tuck, run],
    )


EXAMPLE_STRAIGHT_ANGLED_END_CUT_DECORATION_OPTIONS = kiwari(
    distance=kiwari.length(inches(3)),
    angle=kiwari.angle(degrees(30)),
)


@pattern('decorative/straight_angled_end_cut', name={"en": "Angled end cut", "ja": "斜めに切った木口"}, tags=["main"], kiwari=EXAMPLE_STRAIGHT_ANGLED_END_CUT_DECORATION_OPTIONS)
def example_straight_angled_end_cut_decoration(k: Optional[Kiwari] = None) -> Joint:
    """A single timber with an angled cut decoration on its top end."""
    k = EXAMPLE_STRAIGHT_ANGLED_END_CUT_DECORATION_OPTIONS.resolve(k)
    timber = Timber(
        length=feet(4),
        size=Matrix([inches(4), inches(6)]),
        transform=Transform.identity(),
        ticket=TimberTicket(path="timber"),
    )
    return cut_practice_straight_angled_end_cut_decoration(
        timber=timber,
        front_face=TimberFace.FRONT,
        position_from_end=k.length("distance"),
        angle=k.angle("angle"),
        angle_towards_face=TimberFace.RIGHT,
        timber_end=TimberEnd.TOP,
    )


EXAMPLE_CIRCULAR_ARC_CUTOUT_DECORATION_OPTIONS = kiwari(
    length=kiwari.length(inches(24)),
    height=kiwari.length(inches(2)),
)


@pattern('decorative/circular_arc_cutout', name={"en": "Arched cutout", "ja": "円弧の刳り"}, tags=["main"], kiwari=EXAMPLE_CIRCULAR_ARC_CUTOUT_DECORATION_OPTIONS)
def example_circular_arc_cutout_decoration(k: Optional[Kiwari] = None) -> Joint:
    """A single timber with an arch cut into the middle of its underside."""
    k = EXAMPLE_CIRCULAR_ARC_CUTOUT_DECORATION_OPTIONS.resolve(k)
    timber = Timber(
        length=feet(4),
        size=Matrix([inches(4), inches(6)]),
        transform=Transform.identity(),
        ticket=TimberTicket(path="timber"),
    )
    return cut_practice_circular_arc_side_cut_decoration(
        timber=timber,
        cut_face=TimberLongFace.BACK,
        position_from_bottom=feet(2),
        arc_length=k.length("length"),
        arc_height=k.length("height"),
    )


ROUNDED_END = kiwari(radius=kiwari.length(inches(5)), distance=kiwari.length(inches(5)))


@pattern("decorative/rounded_end", name={"en": "Rounded end", "ja": "丸く納めた木口"}, kiwari=ROUNDED_END)
def rounded_end(k: Optional[Kiwari] = None) -> Joint:
    k = ROUNDED_END.resolve(k)
    timber = Timber(length=feet(4), size=create_v2(inches(4), inches(6)),
                    transform=Transform.identity(), ticket=TimberTicket(path="timber"))
    return cut_practice_rounded_end_decoration(
        timber, TimberFace.RIGHT, TimberFace.TOP, k.length("radius"), k.length("distance"))


CONVEX_POLYGON_EXTRUSION = kiwari(
    across=kiwari.length(inches(3), minimum=inches(1), maximum=inches(5), about="Width of the hexagon, corner to corner"),
)


@pattern("decorative/convex_polygon_extrusion", name={"en": "Convex polygon cutout", "ja": "凸多角形の刳り抜き"},
         tags=["main"], kiwari=CONVEX_POLYGON_EXTRUSION)
def example_convex_polygon_extrusion_decoration(k: Optional[Kiwari] = None) -> Joint:
    """A single timber with a hexagonal window cut through its middle, drawn from the timber's center."""
    k = CONVEX_POLYGON_EXTRUSION.resolve(k)
    radius = k.length("across") / 2
    hexagon = [create_v2(radius * cos(degrees(60 * i)), radius * sin(degrees(60 * i))) for i in range(6)]
    timber = Timber(length=feet(3), size=create_v2(inches(4), inches(6)),
                    transform=Transform.identity(), ticket=TimberTicket(path="timber"))
    return cut_practice_convex_polygon_center_extrusion_decoration(timber, TimberFace.RIGHT, hexagon)
