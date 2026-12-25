# Last checked on kumiki 0.9.22
"""Purpose
-------
Build a knockdown Moravian workbench after the 18th-century bench at Old Salem, North Carolina: two
splayed trestle ends, two long stretchers locked through the legs by tusk tenons, and a loose slab
top.

Concepts demonstrated — overview
--------------------------------
Furniture; workbench; knockdown joinery; splayed legs; tusk tenons; wedged through tenons.

Concepts demonstrated — details
-------------------------------
The legs lean out toward the ends of the bench, each trestle end leaning as one. Each long stretcher
passes through both legs at its side in a tusk tenon: the mortise runs through the leg at the splay
angle, the tenon stands out past it, and a tapered key driven down through the tenon draws the leg
against the stretcher's shoulder. In each end the lower rail goes through both legs in wedged
through tenons, and the legs' heads tenon up into the top rail. The top rests on the two top rails,
kept in place by four dowels standing up from them. No joint uses metal. The vise, planing stop and
the original's tool tray are not modelled.

Recipe notes
------------
No measured drawing of the original is public, and Will Myers' plans of it are not used here. From
public descriptions of the original: two trestle ends with upper and lower rails and wedged through
tenons; two long stretchers through the legs in tusk tenons with vertical keys, the legs splayed
along the bench's length; a single slab top 16" wide and 2-1/2" thick, resting loose on dowels;
the legs flush with the front edge of the top. Sources: Roy Underhill, "Wedged Tusk Tenon", The
Woodwright's Shop (https://www.pbs.org/video/woodwrights-shop-wedged-tusk-tenon); Will Myers' public
FAQ (https://eclecticmechanicals.com/2018/11/18/moravian-workbench-faqs/); Popular Woodworking,
"The Portable Moravian Workbench" (https://popularwoodworking.com/editors-blog/the-portable-moravian-workbench).
All other dimensions are ours: 78" long, 34" high, legs 3-1/2" x 5" splayed 15 degrees, rails and
stretchers, tenons, keys, wedges and dowels.
"""

__title__ = {"en": "Moravian workbench", "ja": "モラヴィアンの作業台"}

from typing import Optional

from kumiki import *


top_length = inches(78)
top_size = create_v2(inches(16), inches(5, 2))            # (front to back, thick)
bench_height = inches(34)
splay = degrees(15)                                        # each leg from plumb, out toward its end
leg_size = create_v2(inches(7, 2), inches(5))              # (along the bench, front to back)
# Where the legs' centerlines meet the underside of the top rails, from the middle of the bench.
leg_head_x = inches(27)
top_rail_size = create_v2(inches(4), inches(4))             # (along the bench, tall)
lower_rail_size = create_v2(inches(2), inches(7, 2))        # (across the end, tall along the leg)
lower_rail_height = inches(5)                              # floor to its centerline at the legs
stretcher_size = create_v2(inches(2), inches(4))           # (front to back, tall)
stretcher_height = inches(12)                              # floor to its centerline
dowel_diameter = inches(3, 4)
dowel_y = inches(3)                                        # each top rail's two dowels, from the middle

leg_tenon = dict(width=inches(3), thickness=inches(5, 4), length=inches(5, 2))
tusks = TuskParameters(
    tusk_thickness=inches(5, 8), tusk_small_width=inches(1), tusk_angle=degrees(5),
    tusk_tip_stickout=inches(3, 2), tusk_back_stickout=inches(1), entry_face=TuskEntryFace.Top)
rail_wedges = WedgeParameters(
    paired_edge_inset=inches(3, 8), tenon_kerf_size=inches(1, 16), wedge_length=inches(2),
    wedge_angle=degrees(6), mortise_side_angle=degrees(2))


def _level_cut(timber: Timber, keep_above: Numeric) -> Joint:
    """Return a cut that takes away all of `timber` below the height `keep_above` (world Z)."""
    below = adopt_csg(None, timber.transform, HalfSpace(normal=create_v3(0, 0, -1), offset=-keep_above))
    return Joint(cuttings={timber.ticket.path: Cutting(timber=timber, negative_csg=below, label=CutCSGLabel("level_foot"))},
                 ticket=JointTicket(joint_type="level_foot"))


@frame
def moravian_workbench(k: Optional[Kiwari] = None) -> Frame:
    """Build the bench, its length along X and its front facing -Y, with the floor at Z = 0."""
    top_rail_bottom = bench_height - top_size[1] - top_rail_size[1]
    leg_y = top_size[0] / 2 - leg_size[1] / 2

    top = create_axis_aligned_timber(
        bottom_position=create_v3(-top_length / 2, 0, bench_height - top_size[1] / 2),
        length=top_length, size=top_size,
        length_direction=TimberFace.RIGHT, width_direction=TimberFace.FRONT,
        ticket=TimberTicket(path="Top", tags=("top",)))

    joints = []
    ends = {}
    for end, sign in (("Left", -1), ("Right", 1)):
        up = create_v3(-sign * sin(splay), 0, cos(splay))         # along a leg, from its foot
        out = create_v3(sign * cos(splay), 0, sin(splay))         # square to the leg, toward the end

        def leg_point(z: Numeric) -> V3:
            """Return where the leg's centerline (at y = 0) is at the height `z`."""
            return create_v3(sign * (leg_head_x + (top_rail_bottom - z) * tan(splay)), 0, z)

        legs = []
        for row, y in (("Front", -leg_y), ("Back", leg_y)):
            # The foot starts below the floor and is cut level; the head is cut by its tenon.
            foot = leg_point(-leg_size[0]) + create_v3(0, y, 0)
            legs.append(create_timber(
                bottom_position=foot, length=(top_rail_bottom + leg_size[0]) / cos(splay), size=leg_size,
                length_direction=up, width_direction=out,
                ticket=TimberTicket(path=f"{row} {end} Leg", tags=("leg",))))

        top_rail = create_axis_aligned_timber(
            bottom_position=create_v3(sign * leg_head_x, -top_size[0] / 2, top_rail_bottom + top_rail_size[1] / 2),
            length=top_size[0], size=top_rail_size,
            length_direction=TimberFace.FRONT, width_direction=TimberFace.RIGHT,
            ticket=TimberTicket(path=f"{end} Top Rail", tags=("top rail",)))
        rail_center = leg_point(lower_rail_height)
        lower_rail = create_timber(
            bottom_position=rail_center + create_v3(0, -leg_y, 0), length=2 * leg_y, size=lower_rail_size,
            length_direction=create_v3(0, 1, 0), width_direction=out,
            ticket=TimberTicket(path=f"{end} Lower Rail", tags=("lower rail",)))

        dowels = []
        for name, y in (("Front", -dowel_y), ("Back", dowel_y)):
            dowels.append(create_axis_aligned_timber(
                bottom_position=create_v3(sign * leg_head_x, y, top_rail_bottom + top_rail_size[1]),
                length=top_size[1] / 2, size=create_v2(dowel_diameter, dowel_diameter),
                length_direction=TimberFace.TOP, width_direction=TimberFace.RIGHT,
                ticket=TimberTicket(path=f"{end} {name} Dowel", tags=("dowel",))))

        for leg, rail_end in zip(legs, (TimberEnd.BOTTOM, TimberEnd.TOP)):
            joints.append(_level_cut(leg, scalar(0)))
            joints.append(cut_mortise_and_tenon_joint(
                ButtJointTimberArrangement(leg, top_rail, TimberEnd.TOP),
                tenon_size=create_v2(leg_tenon["thickness"], leg_tenon["width"]),
                tenon_length=leg_tenon["length"], mortise_depth=leg_tenon["length"] + inches(1, 8)))
            joints.append(cut_mortise_and_tenon_joint_on_plane_aligned_timbers(
                ButtJointTimberArrangement(lower_rail, leg, rail_end),
                tenon_width_relative_to_joint=lower_rail_size[1] - inches(1),
                tenon_height_relative_to_joint=lower_rail_size[0] / 2,
                tenon_length=leg_size[1], mortise_depth=None,
                wedge_parameters=rail_wedges, relief=None,
                inset_shoulder_relief_style=InsetShoulderReliefStyle.NoRelief))
        for dowel in dowels:
            for dowel_end, receiving, length in ((TimberEnd.BOTTOM, top_rail, inches(3, 2)),
                                                 (TimberEnd.TOP, top, top_size[1] / 2)):
                joints.append(cut_round_mortise_and_tenon_joint_on_plane_aligned_timbers(
                    ButtJointTimberArrangement(dowel, receiving, dowel_end),
                    diameter=dowel_diameter, tenon_length=length, mortise_depth=length + inches(1, 16)))
        ends[end] = dict(legs=legs, top_rail=top_rail, lower_rail=lower_rail, dowels=dowels)

    for row, y in (("Front", -leg_y), ("Back", leg_y)):
        z = stretcher_height
        x = leg_head_x + (top_rail_bottom - z) * tan(splay)
        stretcher = create_axis_aligned_timber(
            bottom_position=create_v3(-x, y, z), length=2 * x, size=stretcher_size,
            length_direction=TimberFace.RIGHT, width_direction=TimberFace.FRONT,
            ticket=TimberTicket(path=f"{row} Stretcher", tags=("stretcher",)))
        for end, stretcher_end in (("Left", TimberEnd.BOTTOM), ("Right", TimberEnd.TOP)):
            leg = ends[end]["legs"][0 if row == "Front" else 1]
            # The stretcher's local X runs front to back and its local Y up: the key goes in from the top.
            joints.append(cut_practice_tusked_mortise_and_tenon_joint_on_plane_aligned_timbers(
                ButtJointTimberArrangement(stretcher, leg, stretcher_end,
                                           front_face_on_butt_timber=TimberLongFace.LEFT,
                                           top_face_on_butt_timber=TimberLongFace.FRONT),
                tenon_length_past_opposite_shoulder=inches(5),
                tusk_parameters=tusks,
                tenon_width_relative_to_joint=stretcher_size[1] - inches(1),
                tenon_height_relative_to_joint=stretcher_size[0] / 2))

    bench = Frame.from_joints(joints, name="Moravian workbench", kiwari=k)
    # Taken apart as it is knocked down: the top lifts off its dowels, the keys come out and each
    # trestle end slides off the stretchers, then each end comes apart and the dowels leave the top rails.
    whole_ends = [AssemblyUnit(e["legs"] + [e["top_rail"], e["lower_rail"]] + e["dowels"]) for e in ends.values()]
    return bench.with_assembly_beta([
        AssemblyStage("top", members=top, min_travel=inches(10)),
        AssemblyStage("ends", members=whole_ends, min_travel=inches(10)),
        AssemblyStage("top rails", members=[AssemblyUnit([e["top_rail"]] + e["dowels"]) for e in ends.values()],
                      min_travel=inches(6)),
        AssemblyStage("legs", members=[leg for e in ends.values() for leg in e["legs"]], min_travel=inches(6)),
        AssemblyStage("dowels", members=[dowel for e in ends.values() for dowel in e["dowels"]], min_travel=inches(3)),
    ])
