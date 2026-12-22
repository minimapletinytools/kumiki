# Last checked on kumiki 0.9.17
"""Purpose
-------
Four Japanese scarf joints side by side: a row of posts along X, each one two
timbers spliced end to end, the joint at mid-height. The `apart` parameter pulls
every joint apart to show what is inside.

Concepts demonstrated — overview
--------------------------------
Scarf joints; stub tenons; a frame rearranged after it is cut.

Concepts demonstrated — details
-------------------------------
Each post is a 90 x 150 mm timber with its scarf on a 150 mm face, turned about
its own axis so that face and a 90 mm one both show from the front, the wide one
more squarely. The second kanawa tsugi is the blind one, whose scarf turns a
corner so it shows on two faces only. The daimochi tsugi is a beam's joint, stood
on end here: its upper timber goes on from the side. The hakosen tsugi is the
blind kanawa tsugi with a scarf and a key on both faces; it wants a square
timber, so its post is 150 x 150 mm.

Pulled apart, the frame is the cut frame with each upper timber lifted, and each
key drawn out along its own length toward the front. The daimochi tsugi's pins
stay in its lower timber.
"""

__title__ = {"en": "Japanese scarf joint set", "ja": "継手四種"}

from dataclasses import replace

from kumiki import *

# 90 mm toward the front face, which is 150 mm wide.
TIMBER_SIZE = create_v2(mm(90), mm(150))
# The hakosen tsugi's post.
SQUARE_TIMBER_SIZE = create_v2(mm(150), mm(150))
TIMBER_LENGTH = mm(750)
SPACING = mm(400)
# Every scarf is as long: 2.5 times the front face's width, the basic daimochi tsugi's length.
SCARF_LENGTH = mm(375)
# How far the front face is turned from square to the row's front.
TURN = degrees(30)
# The 90 mm face that also shows from the front.
TOP_FACE = TimberLongFace.BACK

ROW = kiwari(
    apart=kiwari.length(mm(0), minimum=mm(0), about="How far each joint is pulled apart; 0 for assembled"),
)


def post_pair(index: int, name: str, size: V2 = TIMBER_SIZE) -> SpliceJointTimberArrangement:
    """Two timbers standing end to end at the row's `index`-th place, their front (RIGHT) faces toward -Y less TURN."""
    width_direction = create_v3(sin(TURN), -cos(TURN), scalar(0))
    up = create_v3(scalar(0), scalar(0), scalar(1))

    def timber(bottom_z, half: str) -> Timber:
        return create_timber(
            length=TIMBER_LENGTH,
            size=size,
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


def kanawa(arrangement: SpliceJointTimberArrangement) -> Joint:
    return cut_rebated_oblique_and_dadoed_scarf_joint_on_parallel_and_face_aligned_timbers(
        arrangement=arrangement,
        rebated_shoulder_depth=mm(25),
        scarf_length=SCARF_LENGTH,
        dado_depth=mm(25),
        stub_tenons=SpliceLapStubTenonParameters.single_stub_tenon(mm(30)),
    )


def blind_kanawa(arrangement: SpliceJointTimberArrangement) -> Joint:
    return cut_practice_blind_dadoed_and_rebated_scarf_joint_on_parallel_and_face_aligned_timbers(
        arrangement=replace(arrangement, top_face_on_timber1=TOP_FACE),
        rebated_shoulder_depth=mm(22),
        rebated_shoulder_width=mm(25),
        scarf_length=SCARF_LENGTH,
        dado_depth=mm(22),
    )


def daimochi(arrangement: SpliceJointTimberArrangement) -> Joint:
    return cut_basic_practice_stub_tenoned_scarf_joint_on_aligned_timbers(
        replace(arrangement, top_face_on_timber1=TOP_FACE))


def hakosen(arrangement: SpliceJointTimberArrangement) -> Joint:
    return cut_basic_practice_hakosen_tsugi_on_coaxial_matched_square_timbers(
        replace(arrangement, top_face_on_timber1=TOP_FACE))


# (name, cutter, timber size), in the row's order.
SPLICES = [
    ("Kanawa tsugi", kanawa, TIMBER_SIZE),
    ("Kakushi kanawa tsugi (blind)", blind_kanawa, TIMBER_SIZE),
    ("Hakosen tsugi", hakosen, SQUARE_TIMBER_SIZE),
    ("Daimochi tsugi", daimochi, TIMBER_SIZE),
]


def pulled_apart(frame: Frame, lift: Numeric, seated: List[Accessory]) -> Frame:
    """Return `frame` with each upper timber lifted by `lift`, and each accessory not in `seated` drawn out by half of it."""
    def moved(transform: Transform, by: V3) -> Transform:
        return Transform(position=transform.position + by, orientation=transform.orientation)

    def lifted(cut_timber: CutTimber) -> CutTimber:
        timber = cut_timber.timber
        if not timber.ticket.path.endswith(" upper"):
            return cut_timber
        higher = replace(timber, transform=moved(timber.transform, timber.get_length_direction_global() * lift))
        return CutTimber(higher, [replace(cut, timber=higher) for cut in cut_timber.cuts])

    def drawn_out(accessory: Accessory) -> Accessory:
        if any(accessory is one for one in seated):
            return accessory
        # Up to the middle of the gap, and out along its own length (its local Z), toward the front of the row.
        along = accessory.transform.orientation.matrix * create_v3(scalar(0), scalar(0), scalar(1))
        out = along if along[1] < 0 else -along
        up = create_v3(scalar(0), scalar(0), lift / 2)
        return replace(accessory, transform=moved(accessory.transform, up + out * lift / 2))

    return replace(frame, cut_timbers=tuple(lifted(one) for one in frame.cut_timbers),
                   accessories=tuple(drawn_out(one) for one in frame.accessories))


@frame
def japanese_scarf_joint_set(k: Optional[Kiwari] = None) -> Frame:
    k = ROW.resolve(k)
    joints = [cut(post_pair(index, splice, size)) for index, (splice, cut, size) in enumerate(SPLICES)]
    together = Frame.from_joints(joints, name="Japanese Scarf Joint Set", kiwari=k)
    if k.length("apart") <= 0:
        return together
    # The daimochi tsugi's pins stay in its lower timber.
    pins = [pin for joint in joints if joint.ticket.joint_type == "stub_tenoned_scarf" for pin in joint.jointAccessories.values()]
    return pulled_apart(together, k.length("apart"), seated=pins)
