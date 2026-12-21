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
down by a short kusabi (wedge) driven in from each side. One tenon on top of each hashira goes
through the daiwa (cap) and the shimaki (lower lintel) and stops in the kasagi (top lintel), pinning
the three in a stack. The kasagi curves up to its ends, cut from deeper stock by arcs, and the top
of the shimaki is cut to the same arc. The gakuzuka (center strut) stands between the nuki and the
shimaki on blind mortise and tenons. The daiishi (base stones) are blocks with no joints.

Recipe notes
------------
Sizes follow from the hashira's diameter, the distance between the hashira and the height of the
hashira. The hashira stand plumb, and the lintels' ends are cut square.
"""

__title__ = {"en": "Torii gate", "ja": "鳥居"}

from typing import Optional

from kumiki import *
from kumiki.csg.pathcsg import Path as ProfilePath


TORII = kiwari(
    hashira_diameter=kiwari.length(mm(240), about="Diameter of the two round posts"),
    hashira_spacing=kiwari.length(mm(1800), about="Between the posts' centers"),
    hashira_height=kiwari.length(mm(2700), about="Ground to the posts' shoulders, under the daiwa"),
)


def _arc_cut(timber: Timber, center: V3, radius: Numeric, reach: Numeric, above: bool) -> Joint:
    """Return a cut that takes away what is above, or below, an arc along `timber`.

    The arc is the underside of the circle about `center` (world), which is over the timber, in the
    vertical plane along the timber. `reach` is how far the cut goes along the timber each way from
    the center, and up or down from the arc's lowest point.
    """
    along = timber.get_length_direction_global()
    up = create_v3(0, 0, 1)
    across = cross_product(along, up)
    drop = sqrt(radius * radius - reach * reach)
    start_angle = atan2(-drop, -reach)
    arc = ArcSegment(center=create_v2(0, 0), radius=radius, start_angle=start_angle,
                     sweep_angle=atan2(-drop, reach) - start_angle)
    far = -radius + reach if above else -radius - reach
    corners = [arc.end, create_v2(reach, far), create_v2(-reach, far), arc.start]
    loop = ProfilePath([arc] + [StraightSegment(p, q) for p, q in zip(corners, corners[1:])])
    if safe_compare(loop.signed_area(), 0, Comparison.LT):
        loop = loop.reversed()
    waste = PathExtrusion(
        path=loop,
        transform=Transform(position=center, orientation=Orientation(Matrix([
            [along[i], up[i], across[i]] for i in range(3)
        ]))),
        start_distance=-reach, end_distance=reach, label=CutCSGLabel("arc"),
    )
    cutting = Cutting(timber=timber, negative_csg=adopt_csg(None, timber.transform, waste), label=CutCSGLabel("arc_cut"))
    return Joint(cuttings={timber.ticket.path: cutting}, ticket=JointTicket(joint_type="arc_cut"))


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
    kasagi_thickness = diameter / 2
    # How far the kasagi's ends stand above its middle.
    kasagi_rise = diameter / 2
    daiwa_size = create_v2(diameter * scalar(4, 3), diameter / 4)
    gakuzuka_size = create_v2(diameter, diameter / 3)
    daiishi_size = create_v2(diameter * 2, diameter / 2)

    nuki_length = spacing + diameter * 4
    shimaki_length = spacing + diameter * 5
    kasagi_length = spacing + diameter * 6
    nuki_top = height - diameter * scalar(3, 2)
    shimaki_bottom = height + daiwa_size[1]
    kasagi_bottom = shimaki_bottom + shimaki_size[1]
    hashira_tenon_along_gate = diameter / 2
    hashira_tenon_across_gate = diameter / 4
    gakuzuka_tenon_length = diameter / 5

    # The kasagi's underside is an arc that touches the straight shimaki's top in the middle. Both
    # are cut from stock deep enough to hold the curve.
    arc_radius = (kasagi_length * kasagi_length / 4 + kasagi_rise * kasagi_rise) / (2 * kasagi_rise)
    arc_center = create_v3(0, 0, kasagi_bottom + arc_radius)
    kasagi_bottom_at_hashira = arc_center[2] - sqrt(arc_radius * arc_radius - spacing * spacing / 4)
    hashira_top = kasagi_bottom_at_hashira + kasagi_thickness / 2
    kasagi_stock = create_v2(diameter * scalar(9, 8), kasagi_thickness + kasagi_rise * scalar(5, 4))
    shimaki_stock = create_v2(shimaki_size[0], shimaki_size[1] + kasagi_rise)

    def lintel(name: str, length: Numeric, size: V2, bottom: Numeric, center: Numeric = scalar(0)) -> Timber:
        """Return a timber along the gate with its underside at `bottom`, centered on `center` along the gate."""
        return create_axis_aligned_timber(
            bottom_position=create_v3(center - length / 2, 0, bottom + size[1] / 2), length=length, size=size,
            length_direction=TimberFace.RIGHT, width_direction=TimberFace.FRONT, ticket=name)

    nuki = lintel("nuki", nuki_length, nuki_size, nuki_top - nuki_size[1])
    shimaki = lintel("shimaki", shimaki_length, shimaki_stock, shimaki_bottom)
    kasagi = lintel("kasagi", kasagi_length, kasagi_stock, kasagi_bottom)
    gakuzuka = create_axis_aligned_timber(
        bottom_position=create_v3(0, 0, nuki_top), length=shimaki_bottom - nuki_top, size=gakuzuka_size,
        length_direction=TimberFace.TOP, width_direction=TimberFace.RIGHT, ticket="gakuzuka")

    joints = [
        _arc_cut(shimaki, arc_center, arc_radius, kasagi_length, above=True),
        _arc_cut(kasagi, arc_center, arc_radius, kasagi_length, above=False),
        _arc_cut(kasagi, arc_center, arc_radius - kasagi_thickness, kasagi_length, above=True),
    ]
    kusabi = NukiWedgeParameters(
        wedge_small_width=nuki_size[1] / 5, wedge_style=NukiWedgeStyle.DOUBLE_NO_OVERLAP,
        wedge_front_stickout=diameter / 3, wedge_back_stickout=diameter / 4)
    daiishi = []
    daiwa_pair = []
    for side, x in (("W", -spacing / 2), ("E", spacing / 2)):
        hashira = RoundTimber(
            length=hashira_top, size=create_v2(diameter, diameter), diameter=diameter,
            transform=Transform(position=create_v3(x, 0, 0), orientation=Orientation.identity()),
            ticket=TimberTicket(path=f"hashira_{side}"))
        daiwa = lintel(f"daiwa_{side}", daiwa_size[0], daiwa_size, height, center=x)
        daiwa_pair.append(daiwa)
        daiishi.append(lintel(f"daiishi_{side}", daiishi_size[0], daiishi_size, -daiishi_size[1], center=x))

        joints.append(cut_practice_nuki_joint_on_plane_aligned_timbers(
            CrossJointTimberArrangement(hashira, nuki), kusabi, notch_depth=nuki_size[1] / 6))
        # One tenon through the daiwa and the shimaki, stopping in the kasagi.
        for receiving in (daiwa, shimaki, kasagi):
            underside = receiving.get_bottom_position_global()[2] - receiving.size[1] / 2
            joints.append(cut_mortise_and_tenon_joint_on_plane_aligned_timbers(
                ButtJointTimberArrangement(hashira, receiving, TimberEnd.TOP),
                tenon_width_relative_to_joint=hashira_tenon_along_gate,
                tenon_height_relative_to_joint=hashira_tenon_across_gate,
                tenon_length=hashira_top - underside,
                mortise_depth=hashira_top - underside if receiving is kasagi else None))

    for receiving, end in ((nuki, TimberEnd.BOTTOM), (shimaki, TimberEnd.TOP)):
        joints.append(cut_mortise_and_tenon_joint_on_plane_aligned_timbers(
            ButtJointTimberArrangement(gakuzuka, receiving, end), tenon_length=gakuzuka_tenon_length,
            tenon_width_relative_to_joint=gakuzuka_size[0] * scalar(2, 3), tenon_height_relative_to_joint=gakuzuka_size[1] / 3,
            mortise_depth=gakuzuka_tenon_length))

    built = Frame.from_joints(joints, additional_unjointed_timbers=daiishi, name="torii", kiwari=k)
    return built.with_assembly_beta([
        AssemblyStage("kasagi", members=kasagi, min_travel=diameter * 2),
        AssemblyStage("shimaki", members=shimaki, min_travel=diameter * 2),
        AssemblyStage("daiwa", members=daiwa_pair, min_travel=diameter),
        AssemblyStage("gakuzuka", members=gakuzuka, min_travel=diameter),
        AssemblyStage("nuki", members=nuki, min_travel=diameter * 2),
    ])
