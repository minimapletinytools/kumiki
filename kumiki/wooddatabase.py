"""Woods and what is known about each: WoodName, WoodInfo and the WoodDatabase a frame looks them up in."""

import re
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Mapping, Optional, Tuple, Union

_RRGGBB = re.compile(r"[0-9a-fA-F]{6}")

# The wood a theme's timber color stands for: a wood of this color leaves the theme's color as it is.
REFERENCE_WOOD_RRGGBB = "deb887"


@dataclass(frozen=True)
class WoodName:
    """The name a wood is looked up by, e.g. WoodName("white_oak")."""

    name: str

    def __post_init__(self) -> None:
        assert isinstance(self.name, str) and self.name.strip(), f"a wood's name must be text, got {self.name!r}"
        object.__setattr__(self, "name", self.name.strip())


@dataclass(frozen=True)
class WoodColor:
    """A wood's color. A view tints its theme's timber color with it; it is not shown as it is."""

    # Six hex digits, red green blue: "c2a878". A leading "#" is dropped.
    rrggbb: str

    def __post_init__(self) -> None:
        rrggbb = self.rrggbb[1:] if isinstance(self.rrggbb, str) and self.rrggbb.startswith("#") else self.rrggbb
        assert isinstance(rrggbb, str) and _RRGGBB.fullmatch(rrggbb), f"rrggbb must be six hex digits, got {self.rrggbb!r}"
        object.__setattr__(self, "rrggbb", rrggbb.lower())

    def tint(self, theme_rgb: Tuple[int, int, int]) -> Tuple[int, int, int]:
        """Return a theme's timber color (0-255 red, green, blue) tinted by this wood: each channel scaled by this color over the reference wood's."""
        return tuple(
            min(255, round(theme * int(self.rrggbb[i:i + 2], 16) / int(REFERENCE_WOOD_RRGGBB[i:i + 2], 16)))
            for theme, i in zip(theme_rgb, (0, 2, 4))
        )  # type: ignore[return-value]


@dataclass(frozen=True)
class WoodInfo:
    """What is known about a wood. A field left None is not known."""

    color: Optional[WoodColor] = None


# The woods every database knows, as the rrggbb of each one's color: planed heartwood, by eye.
_DEFAULT_WOODS: Mapping[str, str] = MappingProxyType({
    "douglas_fir": "d2a070",
    "eastern_white_pine": "e6cfa0",
    "western_hemlock": "d9bf9a",
    "sitka_spruce": "e5d3ae",
    "western_red_cedar": "a8623c",
    "alaskan_yellow_cedar": "e0cf8e",
    "port_orford_cedar": "e3d2a4",
    "redwood": "9c4a34",
    "white_oak": "c2a878",
    "red_oak": "c9966b",
    "white_ash": "dcc9a2",
    "hard_maple": "e8d4b0",
    "black_cherry": "b5673f",
    "black_walnut": "5c4033",
    "black_locust": "b9a25c",
    "hinoki": "ead9b0",
    "sugi": "c98a62",
    "keyaki": "c08a4a",
})


def default_wood_names() -> Tuple[WoodName, ...]:
    """Return the names of the woods every database knows."""
    return tuple(WoodName(name) for name in _DEFAULT_WOODS)


@dataclass(frozen=True)
class WoodDatabase:
    """Woods by name. A name not in `woods` is looked up among the default woods, so WoodDatabase() knows those."""

    woods: Mapping[WoodName, WoodInfo] = field(default_factory=dict)

    def __post_init__(self) -> None:
        object.__setattr__(self, "woods", MappingProxyType(dict(self.woods)))

    def get(self, name: Union[WoodName, str]) -> Optional[WoodInfo]:
        """Return the wood's info: its entry in `woods`, else the default wood of that name, else None."""
        wood_name = name if isinstance(name, WoodName) else WoodName(name)
        if wood_name in self.woods:
            return self.woods[wood_name]
        default = _DEFAULT_WOODS.get(wood_name.name)
        return WoodInfo(color=WoodColor(default)) if default is not None else None

    def with_wood(self, name: Union[WoodName, str], info: WoodInfo) -> "WoodDatabase":
        """Return this database with `name` set to `info`, in place of any default wood of that name."""
        wood_name = name if isinstance(name, WoodName) else WoodName(name)
        return WoodDatabase(woods={**self.woods, wood_name: info})
