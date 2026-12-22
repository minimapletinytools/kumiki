"""The wood database: what is known about common woods. kumiki.materials makes its built-in WoodInfos from it.

The numbers are averages from The Wood Database (https://www.wood-database.com/), read 2026-12-22. The colors are
estimates from its descriptions; it gives none as numbers. It has no page for hinoki.
"""

from types import MappingProxyType
from typing import Mapping, NamedTuple, Optional


class Wood(NamedTuple):
    """One wood's entry. None where a value is not known."""

    # Planed heartwood (sapwood for the maples), estimated.
    rrggbb: str
    # Average dried weight, kg/m3.
    density: Optional[float] = None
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


# In Wood's order: color, density, hardness, rupture, elastic, crushing, then radial, tangential and volumetric shrinkage.
WOOD_DATABASE: Mapping[str, Wood] = MappingProxyType({
    "alaskan_yellow_cedar":  Wood("e6cd8c",  495,  2580,  76.6,  9.79, 43.5,  2.8,    6,  9.2),
    "american_beech":        Wood("d8b48c",  720,  5780, 102.8, 11.86, 51.1,  5.5, 11.9, 17.2),
    "american_chestnut":     Wood("ba9060",  480,  2400,  59.3,  8.48, 36.7,  3.4,  6.7, 11.6),
    "american_elm":          Wood("b58a62",  560,  3690,  81.4,  9.24, 38.1,  4.2,  9.5, 14.6),
    "aromatic_red_cedar":    Wood("b0645a",  530,  4000,  60.7,  6.07, 41.5,  3.1,  4.7,  7.8),
    "atlantic_white_cedar":  Wood("d0aa82",  380,  1560,  46.9,  6.41, 32.4,  2.9,  5.4,  8.8),
    "bald_cypress":          Wood("d0aa74",  515,  2270,  73.1,  9.93, 43.9,  3.8,  6.2, 10.5),
    "balsam_fir":            Wood("e4cba2",  400,  1780,  60.7,  9.57, 34.5,  2.9,  6.9, 11.2),
    "basswood":              Wood("e8d4b0",  415,  1820,    60, 10.07, 32.6,  6.6,  9.3, 15.8),
    "black_cherry":          Wood("b5744c",  560,  4230,  84.8,  10.3,   49,  3.7,  7.1, 11.5),
    "black_locust":          Wood("b39a55",  770,  7560, 133.8, 14.14, 70.3,  4.6,  7.2, 10.2),
    "black_walnut":          Wood("6b4a35",  610,  4490, 100.7, 11.59, 52.3,  5.5,  7.8, 12.8),
    "butternut":             Wood("bd9468",  435,  2180,  55.9,  8.14, 35.2,  3.4,  6.4, 10.6),
    "douglas_fir":           Wood("cf9f6e",  510,  2760,  86.2, 12.17, 47.9,  4.5,  7.3, 11.6),
    "eastern_hemlock":       Wood("d2b088",  450,  2220,  61.4,  8.28, 37.3,    3,  6.8,  9.7),
    "eastern_white_pine":    Wood("e0c090",  400,  1690,  59.3,  8.55, 33.1,  2.1,  6.1,  8.2),
    "engelmann_spruce":      Wood("ead5ae",  385,  1740,  62.2,  9.44, 31.5,  3.8,  7.1,   11),
    "european_ash":          Wood("d7bc92",  680,  6580, 103.6, 12.31,   51,  5.7,  9.6, 15.3),
    "european_beech":        Wood("d9b189",  710,  6460, 110.1, 14.31,   57,  5.8, 11.7, 17.9),
    "european_larch":        Wood("c79060",  575,  3290,    90,  11.8,   52,  4.2,  8.2, 12.5),
    "european_oak":          Wood("bf9b6b",  675,  4980,  97.1,  10.6, 46.3,  4.7,  8.4,   13),
    "hard_maple":            Wood("e8d3ae",  705,  6450,   109, 12.62,   54,  4.8,  9.9, 14.7),
    "hinoki":                Wood("ead9b0"),
    "honduran_mahogany":     Wood("a9643f",  590,  4020,  80.8, 10.06, 46.6,  2.9,  4.3,  7.5),
    "honey_locust":          Wood("bd8358",  755,  7030, 101.4, 11.24, 51.7,  4.2,  6.6, 10.8),
    "incense_cedar":         Wood("bf8c66",  385,  2090,  55.2,  7.17, 35.9,  3.3,  5.2,  7.7),
    "ipe":                   Wood("6a4d34", 1050, 15520, 177.5,  21.3, 90.7,  5.5,  7.1, 12.4),
    "iroko":                 Wood("b18648",  660,  5310,  97.1,  10.9, 53.5,  3.3,  4.8,  8.8),
    "japanese_larch":        Wood("c89464",  500,  2670,  80.1,  8.76, 41.4, None, None, None),
    "japanese_oak":          Wood("c4a273",  680,  5320,  None, 10.51, 57.2, None, None, None),
    "keyaki":                Wood("bd8f55",  620,  4640,  96.7, 10.73, 51.1,    5,    8,   13),
    "loblolly_pine":         Wood("d09b66",  570,  3070,  88.3,  12.3, 49.2,  4.8,  7.4, 12.3),
    "lodgepole_pine":        Wood("dcb585",  465,  2140,  64.8,  9.24,   37,  4.3,  6.7, 11.1),
    "longleaf_pine":         Wood("c98f58",  650,  4120,   100,  13.7, 58.4,  5.1,  7.5, 12.2),
    "northern_white_cedar":  Wood("d4b48c",  350,  1420,  44.8,  5.52, 27.3,  2.2,  4.9,  7.2),
    "norway_spruce":         Wood("e6cfa4",  405,  1680,    63,   9.7, 35.5,  3.9,  8.2, 12.9),
    "osage_orange":          Wood("d09a2e",  855, 11640, 128.6, 11.64, 64.7,  3.8,  5.6,  9.2),
    "pecan":                 Wood("be8e64",  735,  8100,  94.5, 11.93, 54.1,  4.9,  8.9, 13.6),
    "ponderosa_pine":        Wood("d6a673",  450,  2050,  64.8,   8.9, 36.7,  3.9,  6.2,  9.7),
    "port_orford_cedar":     Wood("dfc394",  465,  2620,  84.8, 11.35, 41.9,  4.6,  6.9, 10.1),
    "quaking_aspen":         Wood("e2cda6",  415,  1560,  57.9,  8.14, 29.3,  3.5,  6.7, 11.5),
    "red_alder":             Wood("cfa27a",  450,  2620,  67.6,  9.52, 40.1,  4.4,  7.3, 12.6),
    "red_elm":               Wood("ad7c56",  600,  3830,  89.7, 10.28, 43.9,  4.9,  8.9, 13.8),
    "red_maple":             Wood("e0c49c",  610,  4230,  92.4, 11.31, 45.1,    4,  8.2, 12.6),
    "red_oak":               Wood("c99c74",  700,  5430,  99.2, 12.14, 46.8,    4,  8.6, 13.7),
    "red_pine":              Wood("d2a06c",  545,  2490,  75.9, 11.24, 41.9,  3.8,  7.2, 11.3),
    "red_spruce":            Wood("e6cea2",  435,  2180,    66, 10.76, 33.6,  3.8,  7.8, 11.8),
    "redwood":               Wood("a5674a",  415,  2000,  61.7,  8.41, 39.2,  2.4,  4.7,  6.9),
    "sapele":                Wood("935235",  665,  6060, 110.9, 12.35, 58.9,  5.2,  7.2, 12.9),
    "scots_pine":            Wood("d3a370",  550,  2420,  83.3, 10.08, 41.5,  5.2,  8.3, 13.6),
    "shagbark_hickory":      Wood("bf9063",  800,  8360, 139.3,  14.9, 63.5,    7, 10.5, 16.7),
    "shortleaf_pine":        Wood("cf9862",  570,  3070,  90.3,  12.1, 50.1,  4.6,  7.7, 12.3),
    "silver_birch":          Wood("dcbc92",  640,  5360, 114.3, 13.96, None, None, None, None),
    "sitka_spruce":          Wood("e3c79c",  425,  2270,    70, 11.03, 38.2,  4.3,  7.5, 11.5),
    "slash_pine":            Wood("ca925c",  655,  3380, 112.4,  13.7, 56.1,  5.4,  7.6, 12.1),
    "sugi":                  Wood("c08d6a",  360,  1420,  36.4,  7.65,   28,  2.1,  6.8, 10.5),
    "sweet_chestnut":        Wood("be9662",  590,  3010,  71.4,  8.61, 43.8,  4.2,  6.9, 12.6),
    "sweetgum":              Wood("a97c5c",  545,  3780,  86.2, 11.31, 43.6,  5.3, 10.2, 15.8),
    "sycamore":              Wood("d6b08a",  545,  3430,    69,  9.79, 37.1,    5,  8.4, 14.1),
    "tamarack":              Wood("c99a5e",  595,  2620,    80, 11.31, 49.4,  3.7,  7.4, 13.6),
    "tamo_ash":              Wood("c9a87a",  560,  4490,  74.6,  8.24, None, None, None, None),
    "teak":                  Wood("b0834c",  655,  4740,  97.1, 12.28, 54.8,  2.6,  5.3,  7.2),
    "western_hemlock":       Wood("d6b58e",  465,  2400,  77.9, 11.24, 37.3,  4.2,  7.8, 12.4),
    "western_larch":         Wood("c08a5a",  575,  3690,  89.7,  12.9, 52.6,  4.5,  9.1,   14),
    "western_red_cedar":     Wood("b07c58",  370,  1560,  51.7,  7.66, 31.4,  2.4,    5,  6.8),
    "white_ash":             Wood("d5b88c",  675,  5870, 103.5,    12, 51.1,  4.9,  7.8, 13.3),
    "white_fir":             Wood("e2c9a0",  415,  2140,  66.9, 10.24, 39.6,  3.3,    7,  9.8),
    "white_oak":             Wood("c2a072",  755,  5990, 102.3, 12.15, 50.8,  5.6, 10.5, 16.3),
    "white_spruce":          Wood("e8d2a6",  425,  2140,  59.6,  9.07, 32.6,  4.7,  8.2, 13.7),
    "yellow_birch":          Wood("d3ac80",  690,  5610, 114.5, 13.86, 56.3,  7.3,  9.5, 16.8),
    "yellow_poplar":         Wood("cdbb88",  455,  2400,  69.7,  10.9, 38.2,  4.6,  8.2, 12.7),
})
