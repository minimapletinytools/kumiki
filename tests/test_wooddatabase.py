"""Tests for woods: WoodTag on a timber, the WoodDatabase a frame looks it up in, and the color the runner ships."""

import pytest

from kumiki.construction import create_timber
from kumiki.rule import create_v2, create_v3, mm
from kumiki.ticket import GenericTag, TimberTicket, WoodTag, normalize_timber_tags
from kumiki.timber import CutTimber, Frame
from kumiki.wooddatabase import (
    REFERENCE_WOOD_RRGGBB,
    WoodColor,
    WoodDatabase,
    WoodInfo,
    WoodName,
    default_wood_names,
)

from tests.test_kigumi_tag_payload import runner


def _timber(path, *tags):
    return create_timber(
        bottom_position=create_v3(0, 0, 0), length=mm(1000), size=create_v2(mm(100), mm(100)),
        length_direction=create_v3(0, 0, 1), width_direction=create_v3(1, 0, 0),
        ticket=TimberTicket(path, tags=tags),
    )


def _frame(*timbers):
    return Frame(cut_timbers=[CutTimber(timber) for timber in timbers])


class TestWoodTag:
    def test_takes_a_wood_name_or_its_text(self):
        assert WoodTag(WoodName("white_oak")) == WoodTag("white_oak")
        assert WoodTag("white_oak").wood_name == WoodName("white_oak")

    def test_is_its_own_kind_of_tag(self):
        tags = normalize_timber_tags(["white_oak", WoodTag("white_oak")])
        assert set(tags) == {GenericTag("white_oak"), WoodTag("white_oak")}

    def test_a_timber_is_one_wood(self):
        with pytest.raises(ValueError, match="one wood"):
            TimberTicket("post", tags=(WoodTag("white_oak"), WoodTag("sugi")))

    def test_a_frame_finds_timbers_by_their_wood(self):
        oak, plain = _timber("oak", WoodTag("white_oak")), _timber("plain")
        assert _frame(oak, plain).timbers_tagged("white_oak") == [oak]


class TestWoodColor:
    def test_drops_a_leading_hash_and_lowers_the_case(self):
        assert WoodColor("#C2A878") == WoodColor("c2a878")

    @pytest.mark.parametrize("rrggbb", ["", "c2a87", "c2a87g", "#c2a8789", 0xC2A878])
    def test_rejects_what_is_not_six_hex_digits(self, rrggbb):
        with pytest.raises(AssertionError):
            WoodColor(rrggbb)

    def test_the_reference_wood_leaves_a_theme_color_as_it_is(self):
        assert WoodColor(REFERENCE_WOOD_RRGGBB).tint((203, 184, 152)) == (203, 184, 152)

    def test_a_darker_wood_darkens_each_channel_in_proportion(self):
        assert WoodColor("5c4033").tint((203, 184, 152)) == (84, 64, 57)

    def test_a_channel_brighter_than_the_reference_stops_at_full(self):
        assert WoodColor("ffffff").tint((240, 240, 240)) == (255, 255, 255)


class TestWoodDatabase:
    def test_an_empty_database_knows_the_default_woods_without_storing_them(self):
        database = WoodDatabase()
        assert dict(database.woods) == {}
        assert WoodName("white_oak") in default_wood_names()
        for wood_name in default_wood_names():
            assert isinstance(database.get(wood_name).color, WoodColor)

    def test_get_takes_a_wood_name_or_its_text(self):
        assert WoodDatabase().get("hinoki") == WoodDatabase().get(WoodName("hinoki"))

    def test_an_unknown_wood_is_none(self):
        assert WoodDatabase().get("unobtainium") is None

    def test_an_entry_is_used_in_place_of_the_default_wood(self):
        stained = WoodInfo(color=WoodColor("332211"))
        database = WoodDatabase().with_wood("white_oak", stained)
        assert database.get("white_oak") == stained
        assert database.get("hinoki") == WoodDatabase().get("hinoki")
        assert WoodDatabase().get("white_oak") != stained

    def test_a_new_wood_can_be_added(self):
        database = WoodDatabase().with_wood(WoodName("reclaimed_fir"), WoodInfo(color=WoodColor("8a6a48")))
        assert database.get("reclaimed_fir").color == WoodColor("8a6a48")


class TestFrameWoods:
    def test_a_timber_without_a_wood_tag_has_empty_info(self):
        plain = _timber("plain")
        assert _frame(plain).wood_info_of(plain) == WoodInfo()

    def test_a_frame_without_a_database_uses_the_default_woods(self):
        oak = _timber("oak", WoodTag("white_oak"))
        assert _frame(oak).wood_info_of(oak) == WoodDatabase().get("white_oak")

    def test_a_frame_looks_woods_up_in_its_database(self):
        red = _timber("red", WoodTag("barn_red"))
        database = WoodDatabase().with_wood("barn_red", WoodInfo(color=WoodColor("aa3333")))
        assert _frame(red).with_wood_database(database).wood_info_of(red).color == WoodColor("aa3333")

    def test_an_unknown_wood_has_empty_info_and_is_listed(self):
        odd, oak = _timber("odd", WoodTag("unobtainium")), _timber("oak", WoodTag("white_oak"))
        frame = _frame(odd, oak)
        assert frame.wood_info_of(odd) == WoodInfo()
        assert frame.unknown_wood_names() == (WoodName("unobtainium"),)
        known = frame.with_wood_database(WoodDatabase().with_wood("unobtainium", WoodInfo()))
        assert known.unknown_wood_names() == ()


class TestRunnerWoods:
    def test_a_wood_tag_ships_as_kind_wood(self):
        oak = _timber("oak", WoodTag("white_oak"), "post")
        assert runner._serialize_timber_tags(oak.ticket) == [
            {"kind": "generic", "name": "post"},
            {"kind": "wood", "name": "white_oak"},
        ]

    def test_the_wood_color_ships_as_hash_rrggbb(self):
        oak, plain = _timber("oak", WoodTag("white_oak")), _timber("plain")
        frame = _frame(oak, plain)
        assert runner._wood_color(frame, oak) == "#c2a878"
        assert runner._wood_color(frame, plain) is None

    def test_unknown_woods_are_warned_of_once(self, capsys):
        frame = _frame(_timber("a", WoodTag("unobtainium")), _timber("b", WoodTag("unobtainium")))
        runner._warn_of_unknown_woods(frame)
        assert capsys.readouterr().err.count("unobtainium") == 1
