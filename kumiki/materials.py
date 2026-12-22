"""What timbers and accessories are made of: MaterialName, MaterialInfo and the MaterialDatabase a frame looks them up in."""

import re
from dataclasses import dataclass, field
from enum import Enum
from types import MappingProxyType
from typing import Mapping, Optional, Tuple, Union

from kumiki.wooddatabase import WOOD_DATABASE

_RRGGBB = re.compile(r"[0-9a-fA-F]{6}")

RGB = Tuple[int, int, int]


@dataclass(frozen=True)
class MaterialName:
    """The name a material is looked up by, e.g. MaterialName("white_oak")."""

    name: str

    def __post_init__(self) -> None:
        assert isinstance(self.name, str) and self.name.strip(), f"a material's name must be text, got {self.name!r}"
        object.__setattr__(self, "name", self.name.strip())


def as_material_name(name: Union[MaterialName, str]) -> MaterialName:
    """Return `name` as a MaterialName."""
    return name if isinstance(name, MaterialName) else MaterialName(name)


@dataclass(frozen=True)
class MaterialColor:
    """A material's color."""

    # Six hex digits, red green blue: "c2a878". A leading "#" is dropped.
    rrggbb: str

    def __post_init__(self) -> None:
        rrggbb = self.rrggbb[1:] if isinstance(self.rrggbb, str) and self.rrggbb.startswith("#") else self.rrggbb
        assert isinstance(rrggbb, str) and _RRGGBB.fullmatch(rrggbb), f"rrggbb must be six hex digits, got {self.rrggbb!r}"
        object.__setattr__(self, "rrggbb", rrggbb.lower())

    @property
    def rgb(self) -> RGB:
        """The red, green and blue channels, 0-255."""
        return int(self.rrggbb[0:2], 16), int(self.rrggbb[2:4], 16), int(self.rrggbb[4:6], 16)


# The wood a theme's timber color stands for: a wood of this color leaves the theme's color as it is.
REFERENCE_WOOD_COLOR = MaterialColor("deb887")


class MaterialType(Enum):
    """The kinds of material that have an info class of their own."""

    WOOD = "wood"


@dataclass(frozen=True)
class MaterialInfo:
    """What is known about a material. A field left None is not known."""

    color: Optional[MaterialColor] = None
    # kg/m3.
    density: Optional[float] = None
    # Set by the class. None: no kind of its own.
    type: Optional[MaterialType] = field(default=None, init=False)

    def shown_rgb(self, timber_rgb: RGB) -> Optional[RGB]:
        """Return the color a view shows the material in, or None when it has no color. `timber_rgb` is the view's own timber color."""
        return None if self.color is None else self.color.rgb


@dataclass(frozen=True)
class WoodInfo(MaterialInfo):
    """What is known about a wood. Its color tints a view's timber color instead of replacing it."""

    type: Optional[MaterialType] = field(default=MaterialType.WOOD, init=False)
    # Janka hardness, N.
    janka_hardness: Optional[float] = None
    # MPa.
    modulus_of_rupture: Optional[float] = None
    # GPa.
    elastic_modulus: Optional[float] = None
    # Parallel to the grain, MPa.
    crushing_strength: Optional[float] = None
    # Green to oven dry, percent.
    radial_shrinkage: Optional[float] = None
    tangential_shrinkage: Optional[float] = None
    volumetric_shrinkage: Optional[float] = None

    def shown_rgb(self, timber_rgb: RGB) -> Optional[RGB]:
        """Return `timber_rgb` tinted by the wood: each channel scaled by the wood's over the reference wood's. None when it has no color."""
        if self.color is None:
            return None
        red, green, blue = (min(255, round(timber * wood / reference)) for timber, wood, reference
                            in zip(timber_rgb, self.color.rgb, REFERENCE_WOOD_COLOR.rgb))
        return red, green, blue


# The built-in materials that aren't wood, as (rrggbb, density).
_OTHER_MATERIALS: Mapping[str, Tuple[str, float]] = MappingProxyType({
    "steel": ("7d8288", 7850.0),
    "brass": ("b8963e", 8500.0),
})


def built_in_material_names() -> Tuple[MaterialName, ...]:
    """Return the names of the materials every database knows, woods first."""
    return tuple(MaterialName(name) for name in (*WOOD_DATABASE, *_OTHER_MATERIALS))


def _built_in_material(name: str) -> Optional[MaterialInfo]:
    """Return a new info for the built-in material of that name, or None when there is none."""
    wood = WOOD_DATABASE.get(name)
    if wood is not None:
        properties = wood._asdict()
        return WoodInfo(color=MaterialColor(properties.pop("rrggbb")), **properties)
    if name in _OTHER_MATERIALS:
        rrggbb, density = _OTHER_MATERIALS[name]
        return MaterialInfo(color=MaterialColor(rrggbb), density=density)
    return None


@dataclass(frozen=True)
class MaterialDatabase:
    """Materials by name. A name not in `materials` is looked up among the built-in ones, so MaterialDatabase() knows those."""

    materials: Mapping[MaterialName, MaterialInfo] = field(default_factory=dict)

    def __post_init__(self) -> None:
        object.__setattr__(self, "materials", MappingProxyType(dict(self.materials)))

    def get(self, name: Union[MaterialName, str]) -> Optional[MaterialInfo]:
        """Return the material's info: its entry in `materials`, else the built-in material of that name, else None."""
        material_name = as_material_name(name)
        if material_name in self.materials:
            return self.materials[material_name]
        return _built_in_material(material_name.name)

    def with_material(self, name: Union[MaterialName, str], info: MaterialInfo) -> "MaterialDatabase":
        """Return this database with `name` set to `info`, in place of any built-in material of that name."""
        return MaterialDatabase(materials={**self.materials, as_material_name(name): info})
