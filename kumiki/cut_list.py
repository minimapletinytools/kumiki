"""Cut lists: the timbers and boards to buy or mill for a frame."""

from dataclasses import dataclass
from typing import TYPE_CHECKING, Iterator, List, Optional, Tuple

from .rule import format_length

if TYPE_CHECKING:
    from .csg.analysis import Analysis
    from .timber import CutTimber, Frame

__all__ = ["CutList", "CutListItem", "create_rough_cut_list", "format_cut_list"]

# Pieces whose sizes differ by less than this, in metres, are listed together.
_SAME_SIZE = 1e-5


@dataclass(frozen=True)
class CutListItem:
    """Pieces of one size and material. Sizes are in metres."""
    thickness: float
    width: float
    length: float
    material: Optional[str]
    names: Tuple[str, ...]

    @property
    def quantity(self) -> int:
        return len(self.names)


@dataclass(frozen=True)
class CutList:
    """The stock a frame needs, largest first."""
    items: Tuple[CutListItem, ...]

    def __iter__(self) -> Iterator[CutListItem]:
        return iter(self.items)

    def __len__(self) -> int:
        return len(self.items)


def _finished_length(cut: 'CutTimber', analysis: Optional['Analysis']) -> float:
    """Return the length of the cut piece from tip to tip, tenons included."""
    vertices = cut.get_triangle_mesh_global(analysis).vertices
    along = vertices @ [float(value) for value in cut.timber.get_length_direction_global()]
    return float(along.max() - along.min())


def create_rough_cut_list(frame: 'Frame', analysis: Optional['Analysis'] = None) -> CutList:
    """Return the rough stock `frame` needs, largest first, with pieces of the same size together.

    Thickness and width are the rough (as-sawn) size. Length is the finished piece's, tenons
    included, with nothing added for trimming. Pegs, wedges and other accessories are not listed.
    """
    groups: List[Tuple[Tuple[float, float, float], Optional[str], List[str]]] = []
    for cut in frame.cut_timbers:
        thickness, width = sorted(float(side) for side in cut.timber.get_rough_size())
        size = (thickness, width, _finished_length(cut, analysis))
        material_name = getattr(cut.timber.ticket.material, "name", None)
        for other, other_material, names in groups:
            if material_name == other_material and all(abs(a - b) < _SAME_SIZE for a, b in zip(size, other)):
                names.append(cut.timber.ticket.path)
                break
        else:
            groups.append((size, material_name, [cut.timber.ticket.path]))
    groups.sort(key=lambda group: tuple(-round(value, 5) for value in (group[0][0] * group[0][1], *group[0])))
    return CutList(tuple(CutListItem(*size, material=material, names=tuple(names)) for size, material, names in groups))


def format_cut_list(cut_list: CutList, unit: str = "mm") -> str:
    """Return a cut list as a text table, with sizes in `unit` (any unit format_length takes)."""
    rows = [("Qty", "Thickness", "Width", "Length", "Material", "Pieces")]
    for item in cut_list:
        sizes = [format_length(value, unit) for value in (item.thickness, item.width, item.length)]
        rows.append((str(item.quantity), sizes[0], sizes[1], sizes[2], item.material or "", ", ".join(item.names)))
    if not any(item.material for item in cut_list):
        rows = [row[:4] + row[5:] for row in rows]
    widths = [max(len(row[column]) for row in rows) for column in range(len(rows[0]) - 1)]
    return "\n".join("  ".join([*(cell.ljust(width) for cell, width in zip(row, widths)), row[-1]]).rstrip() for row in rows)
