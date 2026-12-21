"""The mitered and keyed lap joint taking more fingers as its timbers grow, the camera turning as it does."""

from kumiki import create_v2, cut_mitered_and_keyed_lap_joint_on_plane_aligned_timbers, inches
from kumiki.example_shavings import create_canonical_example_right_angle_corner_joint_timbers
from tools.shorts.shot import Segment, Shot, State


def build(size, laps):
    """Return the joint in timbers `size` inches thick, with `laps` fingers."""
    arrangement = create_canonical_example_right_angle_corner_joint_timbers(
        timber_size=create_v2(inches(size), inches(size * 1.25)))
    return cut_mitered_and_keyed_lap_joint_on_plane_aligned_timbers(arrangement, num_laps=laps)


SHOT = Shot(
    title="Mitered and keyed lap 箱相欠き車知栓仕口",
    name="keyed_miter_growing",
    build=build,
    # From the side the keys come out of.
    toward=(2, 1, 1),
    start=State(zoom=2.2, params={"size": 3.0, "laps": 2}),
    description="A mitered and keyed lap joint (箱相欠き車知栓仕口): bigger timbers, more fingers.",
    segments=[
        Segment(1),
        Segment(2.88, assembly=1),
        Segment(6, zoom=1, azimuth=40, params={"size": 9.0, "laps": 6}),
        Segment(2.88, assembly=0),
        Segment(1),
    ],
)
