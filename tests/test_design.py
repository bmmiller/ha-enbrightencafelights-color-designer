"""Check the device-page draft logic.

Run with:  python tests/test_design.py
"""

import copy
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _load import load  # noqa: E402

enc = load("encoder")
design = load("design")

RED = {"kind": "rgb", "rgb": [255, 0, 0]}
BLUE = {"kind": "rgb", "rgb": [0, 0, 255]}
ORANGE = {"kind": "rgb", "rgb": [255, 70, 0]}


def _draft(led=24, effect="static", slots=(), **extra):
    draft = design.default_draft(led)
    draft["effect"] = effect
    for slot, (on, color) in zip(draft["slots"], slots):
        slot.update(on=on, **color)
    draft.update(extra)
    return draft


def test_effect_picker_options():
    labels = [label for _, label in design.effect_options(24)]
    assert labels == [
        "Static (solid, colors spread along the string)",
        "Static (2 colors, alternating along the string)",
        "Static (3 colors, alternating along the string)",
        "Advanced: use the effect code",
    ]
    assert design.effect_options(12) == design.effect_options(24)
    assert design.effect_options(18) == [("raw", "Advanced: use the effect code")]


def test_default_draft_is_2700k_static():
    draft = design.default_draft(24)
    assert design.build_value(draft, 24) == "ff0001f403e80#94004a20"


def test_static_uses_only_color_1():
    draft = _draft(slots=[(True, RED), (True, BLUE), (True, ORANGE)])
    assert design.slots_used(draft, 24) == 1
    assert design.build_value(draft, 24) == "ff0001f403e80#00ff0000"


def test_two_and_three_color_static():
    draft = _draft(effect="static_2", slots=[(True, BLUE), (True, ORANGE), (True, RED)])
    assert design.build_value(draft, 24) == "ff0001f403e81#000000ff#00ff4600"
    draft["effect"] = "static_3"
    assert design.build_value(draft, 24) == "ff0001f403e82#000000ff#00ff4600#00ff0000"
    assert design.build_value(draft, 12) == "ff0001f403e82#000000ff#00ff4600#00ff0000"


def test_static_needs_its_colors_switched_on():
    draft = _draft(effect="static_3", slots=[(True, BLUE), (False, ORANGE), (False, RED)])
    assert design.problem(draft, 24) == "Turn on Color 2 and Color 3. This effect uses Color 1, Color 2 and Color 3."
    draft = _draft(effect="static", slots=[(False, BLUE)])
    assert design.problem(draft, 24) == "Turn on Color 1. This effect uses Color 1."
    try:
        design.build_value(draft, 24)
    except enc.EncodeError as err:
        assert "Turn on Color 1" in str(err)
    else:
        raise AssertionError("expected EncodeError")


def test_advanced_uses_switched_on_colors_and_code():
    draft = _draft(effect="raw", slots=[(True, BLUE), (False, RED), (True, ORANGE)])
    assert design.slots_used(draft, 24) is None
    assert design.problem(draft, 24) == "Type an effect code in Effect code (advanced)."
    draft["header"] = "2F00"
    assert design.build_value(draft, 24) == "2f0001f403e81#000000ff#00ff4600"
    draft["header"] = "2f0"
    assert design.problem(draft, 24) == "The effect code must be 2 or 4 hex characters."
    # A built-in palette: no colors at all.
    draft = _draft(effect="raw", slots=[(False, BLUE)], header="060c")
    assert design.build_value(draft, 24) == "060c01f403e8"


def test_white_picker_snaps_to_supported_whites():
    assert design.snap_kelvin(2800) == 2700
    assert design.snap_kelvin(3400) == 3000
    assert design.snap_kelvin(4600) == 5000
    assert design.snap_kelvin(6000) == 6500
    assert design.white_key(6500) == "bright_white"


def test_12_led_winter_with_advanced():
    draft = _draft(12, "raw", [(True, BLUE), (True, {"kind": "white", "kelvin": 6500})], header="b1")
    assert design.build_value(draft, 12) == "b101f403e81#000000ff#9641a082"


def test_pattern_round_trip_through_controls():
    for effect, header in (("static_2", ""), ("raw", "1200")):
        draft = _draft(effect=effect, slots=[(True, {"kind": "white", "kelvin": 4000}), (True, ORANGE)],
                       name="Bears", speed=300, brightness=80, header=header)
        pattern = design.draft_to_pattern(draft, 24)
        reloaded = design.pattern_to_draft(pattern, 24)
        assert design.build_value(reloaded, 24) == design.build_value(draft, 24)
        assert reloaded["name"] == "Bears" and reloaded["slots"][2]["on"] is False
        assert reloaded["effect"] == effect


def test_old_drafts_send_the_same_value():
    """Drafts saved by 2026.12.2-12.4 (no version) move to the new effects unchanged."""
    old_static = {"effect": "static", "slots": [
        {"on": True, "kind": "rgb", "rgb": [0, 0, 255]},
        {"on": False},
        {"on": True, "kind": "white", "kelvin": 3000},
    ]}
    draft = design.merge_stored(copy.deepcopy(old_static), 24)
    assert draft["effect"] == "static_2"
    assert design.build_value(draft, 24) == "ff0001f403e81#000000ff#6b20652b"

    # Old built-in effect with a color switched on: the old version sent no colors.
    old_builtin = {"effect": "builtin_mardi_gras", "speed": 500, "slots": [{"on": True}]}
    draft = design.merge_stored(old_builtin, 24)
    assert (draft["effect"], draft["header"]) == ("raw", "060c")
    assert design.build_value(draft, 24) == "060c01f403e8"

    old_custom = {"effect": "custom_2f", "slots": [
        {"on": True, "kind": "rgb", "rgb": [0, 0, 255]},
        {"on": True, "kind": "rgb", "rgb": [255, 70, 0]},
    ]}
    draft = design.merge_stored(old_custom, 24)
    assert design.build_value(draft, 24) == "2f0001f403e81#000000ff#00ff4600"

    old_12 = {"effect": "effect_b1", "slots": [{"on": True, "kind": "rgb", "rgb": [0, 0, 255]}]}
    assert design.build_value(design.merge_stored(old_12, 12), 12) == "b101f403e80#000000ff"


def test_current_drafts_are_not_rearranged():
    saved = _draft(effect="static_2", slots=[(True, BLUE), (False, RED), (True, ORANGE)])
    draft = design.merge_stored(copy.deepcopy(saved), 24)
    assert draft["slots"] == saved["slots"] and draft["effect"] == "static_2"
    assert design.problem(draft, 24).startswith("Turn on Color 2")


def test_old_patterns_send_the_same_value():
    old = [
        ({"name": "A", "effect": "static", "speed": 100, "brightness": 100,
          "colors": ["0000ff00", "005cfd23", "6b20652b"]}, "ff00006403e82#0000ff00#005cfd23#6b20652b"),
        ({"name": "B", "effect": "builtin_rainbow", "speed": 300, "brightness": 100,
          "colors": ["94004a20"]}, "0301012c03e8"),
        ({"name": "C", "effect": "custom_13", "speed": 500, "brightness": 100,
          "colors": ["42147036", "000000ff"]}, "130001f403e81#42147036#000000ff"),
    ]
    for pattern, expected in old:
        upgraded = design.upgrade_pattern(pattern)
        draft = design.pattern_to_draft(upgraded, 24)
        assert design.build_value(draft, 24) == expected, pattern["name"]
        assert design.upgrade_pattern(upgraded) == upgraded
    assert design.upgrade_pattern(old[0][0])["effect"] == "static_3"


def test_merge_stored_fills_missing_keys():
    draft = design.merge_stored({"version": 2, "speed": 100, "slots": [{"on": False}]}, 24)
    assert draft["speed"] == 100 and draft["slots"][0]["on"] is False
    assert draft["slots"][0]["kind"] == "white" and draft["effect"] == "static"
    assert design.merge_stored({"version": 2, "effect": "nonsense"}, 24)["effect"] == "static"


def test_default_white_patterns_match_the_tuya_presets():
    expected = {
        "2700k": "ff0003e803e80#94004a20",
        "3000k": "ff00012c03e80#6b20652b",
        "4000k": "ff00012c03e80#42147036",
        "5000k": "ff00012c03e80#311e7d44",
    }
    for led in (24, 12):
        patterns = design.default_patterns(led)
        assert [p["name"] for p in patterns] == list(expected)
        for p in patterns:
            assert design.build_value(design.pattern_to_draft(p, led), led) == expected[p["name"]]
    assert design.default_patterns(18) == []
    mine = {"name": "4000k", "effect": "static", "speed": 1, "brightness": 1, "colors": ["42147036"]}
    merged = design.add_default_patterns([mine], 24)
    assert [p["name"] for p in merged] == ["2700k", "3000k", "5000k", "4000k"] and merged[-1] is mine


def test_check_name():
    assert design.check_name("  ") is not None
    assert design.check_name("a;b") is not None
    assert design.check_name("Bears") is None


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
