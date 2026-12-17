# Last checked on kumiki 0.9.17
"""Purpose
-------
Two oblique scarfs side by side: a row of posts along X, each one two timbers
spliced end to end, the joint at mid-height. The `apart` parameter pulls every
joint apart to show what is inside.

Concepts demonstrated — overview
--------------------------------
Oblique scarf joints; a frame rearranged after it is cut.

Concepts demonstrated — details
-------------------------------
Each post is a 120 mm square timber turned 45 degrees about its own axis, so two
faces show from the front. Both joints are cut with their basic proportions.

Pulled apart, the frame is the cut frame with each upper timber lifted along its
length. That shows the cuts; it is not how every one of these joints goes together.
"""

__title__ = {"en": "Oblique scarf joint set", "ja": "いすか継ぎ二種"}

from dataclasses import replace

from kumiki import *

# Square, as these joints show the same on every face.
TIMBER_SIZE = create_v2(mm(120), mm(120))
TIMBER_LENGTH = mm(750)
SPACING = mm(400)
# How far the front face is turned from square to the row's front.
TURN = degrees(45)

ROW = kiwari(
    apart=kiwari.length(mm(0), minimum=mm(0), about="How far each joint is pulled apart; 0 for assembled"),
)


def post_pair(index: int, name: str) -> SpliceJointTimberArrangement:
    """Two timbers standing end to end at the row's `index`-th place, their front (RIGHT) faces toward -Y less TURN."""
    width_direction = create_v3(sin(TURN), -cos(TURN), scalar(0))
    up = create_v3(scalar(0), scalar(0), scalar(1))

    def timber(bottom_z, half: str) -> Timber:
        return create_timber(
            length=TIMBER_LENGTH,
            size=TIMBER_SIZE,
            bottom_position=create_v3(SPACING * index, scalar(0), bottom_z),
            length_direction=up,
            width_direction=width_direction,
            ticket=TimberTicket(path=f"{name} {half}"),
        )

    return SpliceJointTimberArrangement(
        timber1=timber(scalar(0), "lower"),
        timber2=timber(TIMBER_LENGTH, "upper"),
        timber1_end=TimberEnd.TOP,
        timber2_end=TimberEnd.BOTTOM,
        front_face_on_timber1=TimberLongFace.RIGHT,
    )


# (name, cutter), in the row's order.
SPLICES = [
    ("Shiho isuka tsugi (four-face oblique scarf)",
     cut_basic_practice_four_face_oblique_scarf_joint_on_coaxial_matched_timbers),
    ("Isuka tsugi (double-faced halved oblique scarf)",
     cut_basic_practice_double_faced_halved_rebated_and_oblique_scarf_joint_on_coaxial_matched_timbers),
]


def pulled_apart(frame: Frame, lift: Numeric) -> Frame:
    """Return `frame` with each upper timber lifted by `lift`."""
    def lifted(cut_timber: CutTimber) -> CutTimber:
        timber = cut_timber.timber
        if not timber.ticket.path.endswith(" upper"):
            return cut_timber
        transform = Transform(position=timber.transform.position + timber.get_length_direction_global() * lift,
                              orientation=timber.transform.orientation)
        higher = replace(timber, transform=transform)
        return CutTimber(higher, [replace(cut, timber=higher) for cut in cut_timber.cuts])

    return replace(frame, cut_timbers=tuple(lifted(one) for one in frame.cut_timbers))


@frame
def oblique_scarf_joint_set(k: Optional[Kiwari] = None) -> Frame:
    k = ROW.resolve(k)
    joints = [cut(post_pair(index, splice)) for index, (splice, cut) in enumerate(SPLICES)]
    together = Frame.from_joints(joints, name="Oblique Scarf Joint Set", kiwari=k)
    return pulled_apart(together, k.length("apart")) if k.length("apart") > 0 else together
