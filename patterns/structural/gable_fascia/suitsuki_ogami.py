# Last checked on kumiki 0.9.23
"""Gable fascia boards meeting at the peak, held by a keyed sliding dovetail batten across their back."""

__title__ = {"en": "Gable fascia", "ja": "破風"}

from typing import Optional

from kumiki import *
from kumiki.csg.cutcsg import ConvexPolygonExtrusion, Difference, HalfSpace, RectangularPrism, SolidUnion, adopt_csg
from kumiki.rule import cos, degrees, inches, sin
from kumiki.timber import Cutting, Frame, Joint, Orientation, Transform, create_timber, create_v2, create_v3

pattern_folders(KUMIKI_PATTERN_FOLDERS)

SUITSUKI_OGAMI = kiwari(
    pitch=kiwari.angle(degrees(30), minimum=degrees(20), maximum=degrees(60), about="Slope of each fascia board"),
    board_width=kiwari.length(inches(7), minimum=inches(4), about="Width of each fascia board"),
    board_thickness=kiwari.length(inches(1), minimum=inches(1, 2), about="Thickness of each fascia board"),
    batten_drop=kiwari.length(inches(2), minimum=inches(0), about="How far the batten sits below where the boards' centrelines meet"),
)

BOARD_LENGTH = inches(30)
BATTEN_WIDTH, BATTEN_THICKNESS = inches(7, 4), inches(1)
DOVETAIL_SLOPE = scalar(1, 6)
KEY_WIDTH, KEY_LENGTH = inches(1, 2), inches(5)
FAR = inches(100)

# x runs along the eaves, y from the fascia's show face toward the building, z up.
ALONG, IN, UP = create_v3(1, 0, 0), create_v3(0, 1, 0), create_v3(0, 0, 1)
UPRIGHT = Orientation.from_z_and_y(UP, IN)        # local x, y, z: world x, y, z
ALONG_X = Orientation.from_z_and_y(ALONG, IN)     # local z: world x; local x: world -z


def _box(x: tuple, y: tuple, z: tuple) -> RectangularPrism:
    """Return the axis-aligned box spanning the world extents `x`, `y` and `z`, each a (low, high) pair."""
    return RectangularPrism(size=create_v2(x[1] - x[0], y[1] - y[0]),
                            transform=Transform(position=create_v3((x[0] + x[1]) / 2, (y[0] + y[1]) / 2, 0), orientation=UPRIGHT),
                            start_distance=z[0], end_distance=z[1])


def _cutting(timber, csg_in_world, freedom: AssemblyFreedom) -> Cutting:
    return Cutting(timber=timber, negative_csg=adopt_csg(None, timber.transform, csg_in_world), assembly_freedom=freedom)


@pattern("structural/gable_fascia/suitsuki_ogami", name={"en": "Suitsuki ogami", "ja": "吸い付き桟の拝み"}, kiwari=SUITSUKI_OGAMI)
def suitsuki_ogami(k: Optional[Kiwari] = None) -> Frame:
    """Return two gable fascia boards (破風板 / hafu-ita) meeting at the peak (拝み / ogami) with a mitred tongue and
    groove, held by a batten (吸い付き桟 / suitsuki-zan) in a sliding dovetail across their back, and locked by a
    key in each board that crosses under the batten.

    The mitre is the plane x = 0 and the boards' centrelines meet at the world origin. The show face is y = 0, the
    back y = board_thickness. The batten's ends are cut flush with the boards' upper edges. The keys go in from
    the boards' upper edges and leave the same way, the batten slides out along x, then the boards part off the
    tongue.
    """
    k = SUITSUKI_OGAMI.resolve(k)
    pitch, width, thickness, drop = k.angle("pitch"), k.length("board_width"), k.length("board_thickness"), k.length("batten_drop")
    c, s = cos(pitch), sin(pitch)
    tongue_depth, tongue_thickness = thickness / 3, thickness / 3
    dovetail_depth = thickness * scalar(3, 8)
    key_depth = thickness / 2

    def board(side: int, name: str):
        """side -1 is the board coming up from -x, +1 the one from +x. Each runs past the mitre to be cut there."""
        toward_peak = create_v3(-side * c, 0, s)
        past = tongue_depth + width * s / c
        return create_timber(length=BOARD_LENGTH + past, size=create_v2(thickness, width),
                             bottom_position=create_v3(0, thickness / 2, 0) - toward_peak * BOARD_LENGTH,
                             length_direction=toward_peak, width_direction=IN,
                             ticket=TimberTicket(name, material=MaterialName("hinoki")))

    left, right = board(-1, "left fascia board"), board(+1, "right fascia board")
    batten_z = -drop
    # Out to where the batten's line leaves the boards' upper edges; its ends are then cut along them.
    half_batten = (width / 2 + drop * c) / s
    batten = create_timber(length=half_batten * 2, size=create_v2(BATTEN_WIDTH, BATTEN_THICKNESS),
                           bottom_position=create_v3(-half_batten, thickness - dovetail_depth + BATTEN_THICKNESS / 2, batten_z),
                           length_direction=ALONG, width_direction=UP,
                           ticket=TimberTicket("batten", material=MaterialName("black_walnut")))
    # Each key halfway out from the mitre to where the batten leaves its board.
    key_x = (width / 2 + drop * c) / s / 2
    keys = [create_timber(length=KEY_LENGTH, size=create_v2(KEY_WIDTH, key_depth),
                          bottom_position=create_v3(side * key_x, thickness - key_depth / 2, batten_z + KEY_LENGTH / 2),
                          length_direction=-UP, width_direction=ALONG,
                          ticket=TimberTicket(f"{name} key", material=MaterialName("black_walnut")))
            for side, name in ((-1, "left"), (+1, "right"))]

    # Mitre with a tongue and groove: the left board keeps a tongue past x = 0, trimmed to the right
    # board's edges; the right board has the groove.
    tongue = RectangularPrism(size=create_v2(tongue_depth, tongue_thickness),
                              transform=Transform(position=create_v3(tongue_depth / 2, thickness / 2, 0), orientation=UPRIGHT),
                              start_distance=None, end_distance=None)
    # Square to each board in the plane of the fascia, pointing up across it toward its upper edge.
    across_left, across_right = create_v3(-s, 0, c), create_v3(s, 0, c)
    outside_right = SolidUnion(children=[HalfSpace(normal=across_right, offset=width / 2),
                                         HalfSpace(normal=-across_right, offset=width / 2)])
    mitre = Joint(cuttings={
        left.ticket.path: _cutting(left, Difference(base=HalfSpace(normal=ALONG, offset=scalar(0)),
                                                    subtract=[Difference(base=tongue, subtract=[outside_right])]),
                                   AssemblyFreedom.translation(-ALONG, tongue_depth)),
        right.ticket.path: _cutting(right, SolidUnion(children=[HalfSpace(normal=-ALONG, offset=scalar(0)), tongue]),
                                    AssemblyFreedom.translation(ALONG, tongue_depth)),
    }, ticket=JointTicket(joint_type="mitred_tongue_and_groove"))

    # Sliding dovetail: narrow at the boards' back face, wide inside them; the housing runs out
    # through both boards' edges.
    narrow, wide = BATTEN_WIDTH / 4, BATTEN_WIDTH / 4 + dovetail_depth * DOVETAIL_SLOPE
    housing = ConvexPolygonExtrusion(
        points=[create_v2(-wide, thickness - dovetail_depth), create_v2(wide, thickness - dovetail_depth),
                create_v2(narrow, thickness), create_v2(-narrow, thickness)],
        transform=Transform(position=create_v3(0, 0, batten_z), orientation=ALONG_X),
        start_distance=-FAR, end_distance=FAR)
    beside_tail = Difference(base=_box((-FAR, FAR), (thickness - dovetail_depth, thickness),
                                       (batten_z - BATTEN_WIDTH / 2, batten_z + BATTEN_WIDTH / 2)),
                             subtract=[housing])
    past_the_upper_edges = SolidUnion(children=[HalfSpace(normal=across_left, offset=width / 2),
                                                HalfSpace(normal=across_right, offset=width / 2)])
    batten_cut = SolidUnion(children=[beside_tail, past_the_upper_edges])
    slide = AssemblyFreedom.bidirectional_translation(ALONG, half_batten * 2)
    dovetails = [Joint(cuttings={
        batten.ticket.path: _cutting(batten, batten_cut, slide),
        fascia.ticket.path: _cutting(fascia, housing, slide),
    }, ticket=JointTicket(joint_type="sliding_dovetail")) for fascia in (left, right)]

    # Keys: each in a groove that runs from below the batten up out of its board's upper edge, and
    # through a slot in the batten's tail.
    key_joints = []
    for key, fascia, side in ((keys[0], left, -1), (keys[1], right, +1)):
        x = (side * key_x - KEY_WIDTH / 2, side * key_x + KEY_WIDTH / 2)
        depth = (thickness - key_depth, thickness)
        key_bottom = batten_z - KEY_LENGTH / 2
        groove = _box(x, depth, (key_bottom, FAR))
        slot = _box(x, depth, (key_bottom, key_bottom + KEY_LENGTH))
        # Up past the peak's height, clear of the boards as they part under it.
        clear = width / (2 * c)
        for other, cut, travel in ((fascia, groove, clear - key_bottom), (batten, slot, KEY_LENGTH / 2 + BATTEN_WIDTH / 2)):
            key_joints.append(Joint(cuttings={
                key.ticket.path: Cutting(timber=key, assembly_freedom=AssemblyFreedom.translation(UP, travel)),
                other.ticket.path: _cutting(other, cut, AssemblyFreedom.translation(-UP, travel)),
            }, ticket=JointTicket(joint_type="sliding_dovetail_key")))

    frame = Frame.from_joints([mitre, *dovetails, *key_joints], name="Suitsuki ogami")
    return frame.with_assembly_beta([
        AssemblyStage("keys", members=frame.timbers_matching("* key")),
        AssemblyStage("batten", members=frame.timbers_matching("batten")),
        AssemblyStage("fascia", members=frame.timbers_matching("left fascia board"), min_travel=width / 2),
    ])
