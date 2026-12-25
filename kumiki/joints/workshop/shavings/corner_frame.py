"""A frame of three perpendicular axes for laying out a joint in boxes and planes."""

from dataclasses import dataclass
from typing import Optional

from kumiki.assembly import AssemblyFreedom, Ordering
from kumiki.csg.cutcsg import CutCSG, CutCSGLabel, HalfSpace, RectangularPrism, adopt_csg
from kumiki.rule import Direction3D, Numeric, Transform, V3, create_v2, safe_dot_product, safe_normalize_vector
from kumiki.timber import Cutting, PerfectTimberWithin, TimberEnd, compute_timber_orientation


@dataclass(frozen=True)
class CornerFrame:
    """A point and three mutually perpendicular unit axes, all global. Either hand is allowed."""

    origin: V3
    x: Direction3D
    y: Direction3D
    z: Direction3D

    def point(self, x: Numeric, y: Numeric, z: Numeric) -> V3:
        """Return the global position of frame coordinates (x, y, z)."""
        return self.origin + self.x * x + self.y * y + self.z * z

    def direction(self, x: Numeric, y: Numeric, z: Numeric) -> Direction3D:
        """Return the global unit direction of frame vector (x, y, z)."""
        return safe_normalize_vector(self.x * x + self.y * y + self.z * z)

    def box(self, x0: Numeric, x1: Numeric, y0: Numeric, y1: Numeric, z0: Numeric, z1: Numeric,
            label: str) -> RectangularPrism:
        """Return the global box spanning the given frame coordinates."""
        center = self.origin + self.x * ((x0 + x1) / 2) + self.y * ((y0 + y1) / 2)
        return RectangularPrism(size=create_v2(x1 - x0, y1 - y0),
                                transform=Transform(center, compute_timber_orientation(self.z, self.x)),
                                start_distance=z0, end_distance=z1, label=CutCSGLabel(label))

    def half_space(self, normal: tuple[Numeric, Numeric, Numeric],
                   through: tuple[Numeric, Numeric, Numeric] = (0, 0, 0)) -> HalfSpace:
        """Return the global half space on the `normal` side of the plane through `through`, both in frame coordinates."""
        normal_global = self.direction(*normal)
        return HalfSpace(normal=normal_global, offset=safe_dot_product(self.point(*through), normal_global))

    def cutting(self, timber: PerfectTimberWithin, waste_global: CutCSG, label: str,
                freedom: Optional[AssemblyFreedom] = None, suborder: int = 0,
                end: Optional[TimberEnd] = None, end_cut_at_global: Optional[V3] = None) -> Cutting:
        """Return the cutting that removes `waste_global` from `timber`, cross-cutting `end` at `end_cut_at_global`."""
        at = None if end_cut_at_global is None else timber.transform.global_to_local(end_cut_at_global)[2]
        return Cutting(timber=timber, negative_csg=adopt_csg(None, timber.transform, waste_global),
                       maybe_top_end_cut_distance_from_bottom=at if end == TimberEnd.TOP else None,
                       maybe_bottom_end_cut_distance_from_bottom=at if end == TimberEnd.BOTTOM else None,
                       assembly_freedom=freedom, assembly_ordering=Ordering(0, suborder), label=CutCSGLabel(label))
