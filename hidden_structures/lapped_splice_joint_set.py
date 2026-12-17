# Last checked on kumiki 0.9.17
"""Purpose
-------
Three lapped splices side by side: a row of posts along X, each one two timbers
spliced end to end, the joint at mid-height. The `apart` parameter pulls every
joint apart to show what is inside.

Concepts demonstrated — overview
--------------------------------
Lapped splices; stub tenons on a lap; a frame rearranged after it is cut.

Concepts demonstrated — details
-------------------------------
Each post is a 90 x 150 mm timber with its tongue showing on a 150 mm face, turned
about its own axis so that face and a 90 mm one both show from the front, the wide
one more squarely. All three joints are cut with their basic proportions. The upper
timber carries the gooseneck and the dovetail.

Pulled apart, the frame is the cut frame with each upper timber lifted along its
length. That shows the cuts; it is not how every one of these joints goes together.
"""

__title__ = {"en": "Lapped splice joint set", "ja": "腰掛継ぎ三種"}

from dataclasses import replace

from kumiki import *

# 90 mm toward the front face, which is 150 mm wide.
TIMBER_SIZE = create_v2(mm(90), mm(150))
TIMBER_LENGTH = mm(750)
SPACING = mm(400)
# How far the front face is turned from square to the row's front.
TURN = degrees(30)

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



def lapped_gooseneck(arrangement: SpliceJointTimberArrangement) -> Joint:
    return cut_basic_lapped_gooseneck_joint_on_aligned_timbers(
        gooseneck_timber=arrangement.timber2,
        receiving_timber=arrangement.timber1,
        receiving_timber_end=arrangement.timber1_end,
        gooseneck_timber_face=TimberLongFace.RIGHT,
    )


def lapped_dovetail(arrangement: SpliceJointTimberArrangement) -> Joint:
    # Timber1 is the dovetail timber: turn the pair over so the upper one carries it, as the gooseneck's does.
    return cut_basic_half_lapped_stub_tenoned_dovetail_joint_on_face_aligned_timbers(replace(
        arrangement, timber1=arrangement.timber2, timber2=arrangement.timber1,
        timber1_end=arrangement.timber2_end, timber2_end=arrangement.timber1_end,
    ))


# (name, cutter), in the row's order.
SPLICES = [
    ("Koshikake kama tsugi (lapped gooseneck)", lapped_gooseneck),
    ("Koshikake mechigai ari tsugi (lapped dovetail)", lapped_dovetail),
    ("Half lap splice", cut_basic_plain_splice_lap_joint_on_aligned_timbers),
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
def lapped_splice_joint_set(k: Optional[Kiwari] = None) -> Frame:
    k = ROW.resolve(k)
    joints = [cut(post_pair(index, splice)) for index, (splice, cut) in enumerate(SPLICES)]
    together = Frame.from_joints(joints, name="Lapped Splice Joint Set", kiwari=k)
    return pulled_apart(together, k.length("apart")) if k.length("apart") > 0 else together
