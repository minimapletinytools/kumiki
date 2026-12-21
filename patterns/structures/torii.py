# Last checked on kumiki 0.9.20
"""Purpose
-------
Build a torii, the gate of a Shinto shrine, in the myojin style.

Concepts demonstrated — overview
--------------------------------
Small structure; round posts; Japanese member names; wedged through rails.

Concepts demonstrated — details
-------------------------------
Each hashira (post) is round stock. The nuki (tie rail) passes through both in nuki joints, held
down by kusabi (wedges) driven from each side. One round tenon on top of each hashira goes through
the daiwa (cap) and the shimaki (lower lintel) and stops in the kasagi (top lintel), pinning the
three in a stack. The gakuzuka (center strut) stands between the nuki and the shimaki on blind
mortise and tenons. The daiishi (base stones) are blocks with no joints.

Recipe notes
------------
Sizes follow from the hashira's diameter, the distance between the hashira and the height of the
hashira. The lintels are straight: the upward curve of a myojin torii's kasagi is left out, and
the hashira stand plumb.
"""

__title__ = {"en": "Torii gate", "ja": "鳥居"}

from typing import Optional

from kumiki import *


TORII = kiwari(
    hashira_diameter=kiwari.length(mm(240), about="Diameter of the two round posts"),
    hashira_spacing=kiwari.length(mm(1800), about="Between the posts' centers"),
    hashira_height=kiwari.length(mm(2700), about="Ground to the posts' shoulders, under the daiwa"),
)


@frame
def torii(k: Optional[Kiwari] = None) -> Frame:
    """Build the torii, facing front, centered on the origin."""
    k = TORII.resolve(k)
    diameter = k.length("hashira_diameter")
    spacing = k.length("hashira_spacing")
    height = k.length("hashira_height")

    # (across the gate, tall), or (wide, thick) for the daiwa and daiishi.
    nuki_size = create_v2(diameter / 3, diameter * scalar(5, 6))
    shimaki_size = create_v2(diameter * scalar(5, 6), diameter * scalar(5, 6))
    kasagi_size = create_v2(diameter * scalar(9, 8), diameter / 2)
    daiwa_size = create_v2(diameter * scalar(4, 3), diameter / 4)
    gakuzuka_size = create_v2(diameter * scalar(2, 3), diameter / 3)
    daiishi_size = create_v2(diameter * 2, diameter / 2)

    nuki_length = spacing + diameter * 4
    shimaki_length = spacing + diameter * 5
    kasagi_length = spacing + diameter * 6
    nuki_top = height - diameter * scalar(3, 2)
    shimaki_bottom = height + daiwa_size[1]
    kasagi_bottom = shimaki_bottom + shimaki_size[1]
    hashira_tenon_diameter = diameter / 3
    hashira_tenon_into_kasagi = kasagi_size[1] / 2

    def lintel(name: str, length: Numeric, size: V2, bottom: Numeric, center: Numeric = scalar(0)) -> Timber:
        """Return a timber along the gate with its underside at `bottom`, centered on `center` along the gate."""
        return create_axis_aligned_timber(
            bottom_position=create_v3(center - length / 2, 0, bottom + size[1] / 2), length=length, size=size,
            length_direction=TimberFace.RIGHT, width_direction=TimberFace.FRONT, ticket=name)

    nuki = lintel("nuki", nuki_length, nuki_size, nuki_top - nuki_size[1])
    shimaki = lintel("shimaki", shimaki_length, shimaki_size, shimaki_bottom)
    kasagi = lintel("kasagi", kasagi_length, kasagi_size, kasagi_bottom)
    gakuzuka = create_axis_aligned_timber(
        bottom_position=create_v3(0, 0, nuki_top), length=shimaki_bottom - nuki_top, size=gakuzuka_size,
        length_direction=TimberFace.TOP, width_direction=TimberFace.RIGHT, ticket="gakuzuka")

    joints = []
    daiishi = []
    daiwa_pair = []
    for side, x in (("W", -spacing / 2), ("E", spacing / 2)):
        hashira = RoundTimber(
            length=kasagi_bottom + hashira_tenon_into_kasagi, size=create_v2(diameter, diameter), diameter=diameter,
            transform=Transform(position=create_v3(x, 0, 0), orientation=Orientation.identity()),
            ticket=TimberTicket(path=f"hashira_{side}"))
        daiwa = lintel(f"daiwa_{side}", daiwa_size[0], daiwa_size, height, center=x)
        daiwa_pair.append(daiwa)
        daiishi.append(lintel(f"daiishi_{side}", daiishi_size[0], daiishi_size, -daiishi_size[1], center=x))

        joints.append(cut_basic_practice_nuki_joint_on_plane_aligned_timbers(CrossJointTimberArrangement(hashira, nuki)))
        # One tenon through the daiwa and the shimaki, stopping in the kasagi.
        for receiving in (daiwa, shimaki, kasagi):
            underside = receiving.get_bottom_position_global()[2] - receiving.size[1] / 2
            joints.append(cut_round_mortise_and_tenon_joint_on_plane_aligned_timbers(
                ButtJointTimberArrangement(hashira, receiving, TimberEnd.TOP), diameter=hashira_tenon_diameter,
                tenon_length=hashira.length - underside,
                mortise_depth=hashira_tenon_into_kasagi if receiving is kasagi else None))

    for receiving, end in ((nuki, TimberEnd.BOTTOM), (shimaki, TimberEnd.TOP)):
        joints.append(cut_basic_mortise_and_tenon_joint(ButtJointTimberArrangement(gakuzuka, receiving, end)))

    built = Frame.from_joints(joints, additional_unjointed_timbers=daiishi, name="torii", kiwari=k)
    return built.with_assembly_beta([
        AssemblyStage("kasagi", members=kasagi, min_travel=diameter * 2),
        AssemblyStage("shimaki", members=shimaki, min_travel=diameter * 2),
        AssemblyStage("daiwa", members=daiwa_pair, min_travel=diameter),
        AssemblyStage("gakuzuka", members=gakuzuka, min_travel=diameter),
        AssemblyStage("nuki", members=nuki, min_travel=diameter * 2),
    ])
