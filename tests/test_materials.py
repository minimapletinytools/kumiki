"""Tests for materials: the name on a ticket, the MaterialDatabase a frame looks it up in, and what the runner ships."""

import pytest

from kumiki.construction import create_timber
from kumiki.csg.symmetry import match_timbers
from kumiki.materials import (
    REFERENCE_WOOD_COLOR,
    MaterialColor,
    MaterialDatabase,
    MaterialInfo,
    MaterialName,
    MaterialType,
    WoodInfo,
    built_in_material_names,
)
from kumiki.rule import Transform, create_v2, create_v3, mm
from kumiki.ticket import AccessoryTicket, BoardTicket, TimberTicket
from kumiki.timber import CutTimber, Frame, Peg, PegShape
from kumiki.wooddatabase import WOOD_DATABASE

from tests.test_kigumi_tag_payload import runner


def _timber(path, material=None, tags=()):
    return create_timber(
        bottom_position=create_v3(0, 0, 0), length=mm(1000), size=create_v2(mm(100), mm(100)),
        length_direction=create_v3(0, 0, 1), width_direction=create_v3(1, 0, 0),
        ticket=TimberTicket(path, material=material, tags=tags),
    )


def _peg(material=None):
    return Peg(transform=Transform.identity(), size=mm(20), shape=PegShape.ROUND, forward_length=mm(50),
               stickout_length=mm(5), ticket=AccessoryTicket("peg", material=material))


def _frame(*timbers, accessories=()):
    return Frame(cut_timbers=[CutTimber(timber) for timber in timbers], accessories=accessories)


class TestMaterialOnATicket:
    @pytest.mark.parametrize("ticket", [TimberTicket, BoardTicket, AccessoryTicket])
    def test_text_is_made_a_material_name(self, ticket):
        assert ticket("a", material="steel").material == MaterialName("steel")
        assert ticket("a", material=MaterialName("steel")).material == MaterialName("steel")
        assert ticket("a").material is None

    def test_an_empty_name_is_rejected(self):
        with pytest.raises(AssertionError):
            TimberTicket("a", material=" ")


class TestMaterialColor:
    def test_drops_a_leading_hash_and_lowers_the_case(self):
        assert MaterialColor("#C2A878") == MaterialColor("c2a878")
        assert MaterialColor("c2a878").rgb == (0xC2, 0xA8, 0x78)

    @pytest.mark.parametrize("rrggbb", ["", "c2a87", "c2a87g", "#c2a8789", 0xC2A878])
    def test_rejects_what_is_not_six_hex_digits(self, rrggbb):
        with pytest.raises(AssertionError):
            MaterialColor(rrggbb)


class TestShownColor:
    THEME = (203, 184, 152)

    def test_the_reference_wood_leaves_the_timber_color_as_it_is(self):
        assert WoodInfo(color=REFERENCE_WOOD_COLOR).shown_rgb(self.THEME) == self.THEME

    def test_a_darker_wood_darkens_each_channel_in_proportion(self):
        assert WoodInfo(color=MaterialColor("5c4033")).shown_rgb(self.THEME) == (84, 64, 57)

    def test_a_channel_brighter_than_the_reference_stops_at_full(self):
        assert WoodInfo(color=MaterialColor("ffffff")).shown_rgb((240, 240, 240)) == (255, 255, 255)

    def test_any_other_material_shows_its_own_color(self):
        assert MaterialInfo(color=MaterialColor("102030")).shown_rgb(self.THEME) == (0x10, 0x20, 0x30)

    def test_no_color_shows_none(self):
        assert MaterialInfo().shown_rgb(self.THEME) is None
        assert WoodInfo().shown_rgb(self.THEME) is None


class TestMaterialDatabase:
    def test_an_empty_database_knows_the_built_in_materials_without_storing_them(self):
        database = MaterialDatabase()
        assert dict(database.materials) == {}
        for name in built_in_material_names():
            assert isinstance(database.get(name).color, MaterialColor)

    def test_every_wood_in_the_wood_database_is_a_wood_info(self):
        for name, wood in WOOD_DATABASE.items():
            info = MaterialDatabase().get(name)
            assert isinstance(info, WoodInfo) and info.type is MaterialType.WOOD
            assert info.color == MaterialColor(wood.rrggbb)
            for field in wood._fields[1:]:
                assert getattr(info, field) == getattr(wood, field)

    def test_steel_is_not_a_wood(self):
        steel = MaterialDatabase().get("steel")
        assert steel.density == 7850 and steel.type is None

    def test_an_unknown_material_is_none(self):
        assert MaterialDatabase().get("unobtainium") is None

    def test_an_entry_is_used_in_place_of_the_built_in_material(self):
        stained = WoodInfo(color=MaterialColor("332211"))
        database = MaterialDatabase().with_material("white_oak", stained)
        assert database.get("white_oak") == database.get(MaterialName("white_oak")) == stained
        assert database.get("hinoki") == MaterialDatabase().get("hinoki")
        assert MaterialDatabase().get("white_oak") != stained


class TestFrameMaterials:
    def test_looks_up_timbers_and_accessories(self):
        oak, plain, peg = _timber("oak", "white_oak"), _timber("plain"), _peg("steel")
        frame = _frame(oak, plain, accessories=[peg])
        assert frame.get_material_info_for(oak) == MaterialDatabase().get("white_oak")
        assert frame.get_material_info_for(peg) == MaterialDatabase().get("steel")
        assert frame.get_material_info_for(plain) is None
        assert frame.get_timbers_of_material("white_oak") == [oak]

    def test_uses_the_frames_own_database(self):
        red = _timber("red", "barn_red")
        info = WoodInfo(color=MaterialColor("aa3333"))
        assert _frame(red).with_material_database(MaterialDatabase().with_material("barn_red", info)).get_material_info_for(red) == info

    def test_unknown_materials_are_listed_once_and_have_no_info(self):
        odd, peg = _timber("odd", "unobtainium"), _peg("unobtainium")
        frame = _frame(odd, _timber("oak", "white_oak"), accessories=[peg])
        assert frame.get_material_info_for(odd) is None
        assert frame.unknown_materials() == (MaterialName("unobtainium"),)
        known = frame.with_material_database(MaterialDatabase().with_material("unobtainium", MaterialInfo()))
        assert known.unknown_materials() == ()

    def test_pieces_of_one_shape_and_two_materials_are_said_to_differ(self):
        group, = match_timbers([CutTimber(_timber("a", "white_oak")), CutTimber(_timber("b", "sugi"))])
        assert "material: white_oak vs sugi" in group.matches[-1].differences


class TestRunnerMaterials:
    def test_a_material_ships_beside_the_tags(self):
        assert runner._serialize_timber_tags(_timber("oak", "white_oak", tags=("post",)).ticket) == [
            {"kind": "generic", "name": "post"},
            {"kind": "material", "name": "white_oak"},
        ]
        assert runner._serialize_timber_tags(_peg("steel").ticket) == [{"kind": "material", "name": "steel"}]

    def test_the_color_ships_with_whether_it_is_a_wood(self):
        oak, plain, peg = _timber("oak", "white_oak"), _timber("plain"), _peg("steel")
        frame = _frame(oak, plain, accessories=[peg])
        payloads = [{}, {}, {}]
        for payload, member in zip(payloads, (oak, plain, peg)):
            runner._add_material_color(payload, frame, member)
        assert payloads == [
            {"materialColor": {"color": f"#{WOOD_DATABASE['white_oak'].rrggbb}", "wood": True}},
            {},
            {"materialColor": {"color": "#7d8288", "wood": False}},
        ]

    def test_unknown_materials_are_warned_of_once(self, capsys):
        frame = _frame(_timber("a", "unobtainium"), _timber("b", "unobtainium"))
        runner._warn_of_unknown_materials(frame)
        assert capsys.readouterr().err.count("unobtainium") == 1
