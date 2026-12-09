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


def _draft(led=24, effect="solid", slots=(), **extra):
    draft = design.default_draft(led)
    draft["effect"] = effect
    for slot, (on, color) in zip(draft["slots"], slots):
        slot.update(on=on, **color)
    draft.update(extra)
    return draft


def test_effect_picker_options():
    labels = [label for _, label in design.effect_options(24)]
    assert labels == [
        "Blocking", "Chain", "Chase", "Collide", "Dancing", "Drift", "Fade Shift", "FadeMelt",
        "Flame", "Lighting", "Morph", "Pulse", "Shimmer", "Shuffle", "Solid", "Stacking",
        "Strobe", "Thunderstorm", "Twinkle", "Wave", "Wave Chase",
    ]
    assert design.effect_options(12) == [("solid", "Solid")]
    assert design.effect_options(18) == [("solid", "Solid")]
    assert not any("Advanced" in label or "Static" in label for label in labels)


def test_default_draft_is_2700k_solid_with_six_slots():
    draft = design.default_draft(24)
    assert len(draft["slots"]) == 6 and [s["on"] for s in draft["slots"]] == [True] + [False] * 5
    assert design.build_value(draft, 24) == "ff0001f403e80#94004a20"


def test_toggles_decide_which_colors_are_used():
    draft = _draft(effect="wave", slots=[(True, BLUE), (False, RED), (True, ORANGE)])
    assert design.build_value(draft, 24) == "ff0601f403e81#000000ff#00ff4600"
    draft["effect"] = "solid"
    assert design.build_value(draft, 24) == "ff0001f403e81#000000ff#00ff4600"
    assert design.build_value(draft, 12) == "ff0001f403e81#000000ff#00ff4600"
    six = _draft(effect="twinkle", slots=[(True, RED), (True, BLUE), (True, ORANGE),
                                          (True, {"kind": "white", "kelvin": 2700}),
                                          (True, {"kind": "white", "kelvin": 5000}),
                                          (True, {"kind": "white", "kelvin": 3000})])
    assert design.build_value(six, 24) == (
        "ff0101f403e85#00ff0000#000000ff#00ff4600#94004a20#311e7d44#6b20652b"
    )


def test_needs_a_color_switched_on():
    draft = _draft(effect="pulse", slots=[(False, BLUE)])
    assert design.problem(draft, 24) == "Switch on at least one color."
    try:
        design.build_value(draft, 24)
    except enc.EncodeError as err:
        assert "at least one color" in str(err)
    else:
        raise AssertionError("expected EncodeError")
    assert design.problem(_draft(effect="wave"), 12) == "Pick an Effect."


def test_white_picker_snaps_to_supported_whites():
    assert design.snap_kelvin(2800) == 2700
    assert design.snap_kelvin(3400) == 3000
    assert design.snap_kelvin(4600) == 5000
    assert design.snap_kelvin(5400) == 5000
    assert design.snap_kelvin(5600) == 6000
    assert design.snap_kelvin(6500) == 6000  # the coldest end of the picker
    assert design.white_key(6000) == "6000k"
    assert design.slot_token({"kind": "white", "kelvin": 6000}) == "21308048"
    assert design.MAX_KELVIN == 6000


def test_white_red_green_solid_matches_the_app():
    draft = _draft(slots=[(True, {"kind": "white", "kelvin": 5000}), (True, {"kind": "rgb", "rgb": [255, 0, 16]}),
                          (True, {"kind": "rgb", "rgb": [33, 255, 0]})], speed=300)
    assert design.build_value(draft, 24) == "ff00012c03e82#311e7d44#00ff0010#0021ff00"


def test_patterns_with_unknown_color_codes_apply_exactly_but_cannot_be_edited():
    winter = {"name": "Winter", "effect": "solid", "speed": 500, "brightness": 100, "colors": ["000000ff", "9641a082"]}
    assert design.pattern_value(winter, 24) == "ff0001f403e81#000000ff#9641a082"
    assert not design.can_edit(winter, 24)
    assert design.can_edit({**winter, "colors": ["000000ff", "311e7d44"]}, 24)


def test_pattern_round_trip_through_controls():
    for effect in ("solid", "fade_shift"):
        draft = _draft(effect=effect, slots=[(True, {"kind": "white", "kelvin": 4000}), (False, RED), (True, ORANGE)],
                       name="Bears", speed=300, brightness=80)
        pattern = design.draft_to_pattern(draft, 24)
        assert "header" not in pattern and len(pattern["colors"]) == 2
        reloaded = design.pattern_to_draft(pattern, 24)
        assert design.build_value(reloaded, 24) == design.build_value(draft, 24) == design.pattern_value(pattern, 24)
        assert reloaded["name"] == "Bears" and reloaded["effect"] == effect
        assert [s["on"] for s in reloaded["slots"]] == [True, True, False, False, False, False]


def test_version_1_drafts_send_the_same_value():
    """Drafts saved by 2026.12.2-12.4 (no version) used every switched-on color."""
    old_static = {"effect": "static", "slots": [
        {"on": True, "kind": "rgb", "rgb": [0, 0, 255]},
        {"on": False},
        {"on": True, "kind": "white", "kelvin": 3000},
    ]}
    draft = design.merge_stored(copy.deepcopy(old_static), 24)
    assert draft["effect"] == "solid"
    assert design.build_value(draft, 24) == "ff0001f403e81#000000ff#6b20652b"


def test_version_2_drafts_send_the_same_value():
    """2026.12.5 Static options used only their first 1, 2 or 3 slots."""
    for effect, expected in (("static", "ff0001f403e80#000000ff"),
                             ("static_2", "ff0001f403e81#000000ff#00ff4600"),
                             ("static_3", "ff0001f403e82#000000ff#00ff4600#00ff0000")):
        saved = {"version": 2, "effect": effect, "slots": [
            {"on": True, **BLUE}, {"on": True, **ORANGE}, {"on": True, **RED},
        ]}
        draft = design.merge_stored(saved, 24)
        assert draft["effect"] == "solid" and draft["version"] == 3
        assert design.build_value(draft, 24) == expected, effect


def test_effect_code_drafts_move_to_a_named_effect():
    # Advanced with a code that is now a named effect: same value.
    saved = {"version": 2, "effect": "raw", "header": "ff06", "slots": [{"on": True, **BLUE}]}
    draft = design.merge_stored(saved, 24)
    assert (draft["effect"], draft["header"]) == ("wave", "")
    assert design.build_value(draft, 24) == "ff0601f403e80#000000ff"
    # Any other code (or an old built-in effect) can't be shown any more: Solid.
    for saved in ({"version": 2, "effect": "raw", "header": "2f00", "slots": [{"on": True, **BLUE}]},
                  {"effect": "builtin_mardi_gras", "slots": [{"on": True}]},
                  {"effect": "effect_b1", "slots": [{"on": False}]}):
        draft = design.merge_stored(saved, 24)
        assert draft["effect"] == "solid" and draft["header"] == ""
        assert design.problem(draft, 24) is None


def test_current_drafts_are_kept():
    saved = _draft(effect="chase", slots=[(True, BLUE), (False, RED), (True, ORANGE)])
    draft = design.merge_stored(copy.deepcopy(saved), 24)
    assert draft["slots"] == saved["slots"] and draft["effect"] == "chase"


def test_old_patterns_send_the_same_value():
    old = [
        ({"name": "A", "effect": "static", "speed": 100, "brightness": 100,
          "colors": ["0000ff00", "005cfd23", "6b20652b"]}, "ff00006403e82#0000ff00#005cfd23#6b20652b", "solid"),
        ({"name": "A2", "effect": "static_2", "speed": 500, "brightness": 100,
          "colors": ["000000ff", "00ff4600"]}, "ff0001f403e81#000000ff#00ff4600", "solid"),
        ({"name": "B", "effect": "builtin_rainbow", "speed": 300, "brightness": 100,
          "colors": ["94004a20"]}, "0301012c03e8", "raw"),
        ({"name": "C", "effect": "custom_13", "speed": 500, "brightness": 100,
          "colors": ["42147036", "000000ff"]}, "130001f403e81#42147036#000000ff", "raw"),
        ({"name": "D", "effect": "raw", "header": "ff11", "speed": 500, "brightness": 100,
          "colors": ["000000ff"]}, "ff1101f403e80#000000ff", "dancing"),
        ({"name": "E", "effect": "raw", "header": "ff06", "speed": 500, "brightness": 100,
          "colors": []}, "ff0601f403e8", "raw"),
    ]
    for pattern, expected, effect in old:
        upgraded = design.upgrade_pattern(pattern, 24)
        assert upgraded["effect"] == effect, pattern["name"]
        assert design.pattern_value(pattern, 24) == design.pattern_value(upgraded, 24) == expected, pattern["name"]
        assert design.upgrade_pattern(upgraded, 24) == upgraded
        assert design.can_edit(pattern, 24) == (effect != "raw")
        if effect != "raw":
            assert design.build_value(design.pattern_to_draft(pattern, 24), 24) == expected


def test_merge_stored_fills_missing_keys():
    draft = design.merge_stored({"version": 3, "speed": 100, "slots": [{"on": False}]}, 24)
    assert draft["speed"] == 100 and draft["slots"][0]["on"] is False
    assert draft["slots"][0]["kind"] == "white" and draft["effect"] == "solid"
    assert design.merge_stored({"version": 3, "effect": "nonsense"}, 24)["effect"] == "solid"
    assert design.merge_stored({"version": 3, "effect": "wave"}, 12)["effect"] == "solid"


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
            assert p["effect"] == "solid"
            assert design.build_value(design.pattern_to_draft(p, led), led) == expected[p["name"]]
    assert design.default_patterns(18) == []
    mine = {"name": "4000k", "effect": "solid", "speed": 1, "brightness": 1, "colors": ["42147036"]}
    merged = design.add_default_patterns([mine], 24)
    assert [p["name"] for p in merged] == ["2700k", "3000k", "5000k", "4000k"] and merged[-1] is mine


def test_merging_string_lists_keeps_every_pattern():
    w = design.default_patterns(24)
    bears_k = {"name": "Bears", "effect": "chase", "speed": 500, "brightness": 100, "colors": ["000000ff", "00ff4600"]}
    bears_t = {**bears_k, "speed": 300}
    blue = {"name": "Blue", "effect": "solid", "speed": 500, "brightness": 100, "colors": ["000000ff"]}
    same_as_blue = {**blue, "name": "Navy"}
    merged = design.merge_pattern_lists([
        ("Kitchen", [*w, bears_k]),
        ("Table", [*w, bears_t, blue, same_as_blue]),
        ("Bar", [w[1], bears_t, bears_k]),
        ("Bar", [{**bears_k, "speed": 1}]),
    ])
    assert [p["name"] for p in merged] == [
        "2700k", "3000k", "4000k", "5000k", "Bears", "Bears (Table)", "Blue", "Navy", "Bears (Bar)",
    ]
    assert merged[4] == bears_k and merged[5] == {**bears_t, "name": "Bears (Table)"}
    assert merged[-1]["speed"] == 1
    assert design.merge_pattern_lists([("A;B", [bears_k]), ("A;B", [bears_t])])[1]["name"] == "Bears (A,B)"
    assert design.merge_pattern_lists([]) == []


def test_speed_is_the_apps_range():
    # From the app, 6000K at 100%: fastest and slowest.
    assert design.build_value(_draft(slots=[(True, {"kind": "white", "kelvin": 6000})], speed=1000), 24) == (
        "ff0003e803e80#21308048"
    )
    assert design.build_value(_draft(slots=[(True, {"kind": "white", "kelvin": 6000})], speed=10), 24) == (
        "ff00000a03e80#21308048"
    )
    assert design.merge_stored({"version": 3, "speed": 0}, 24)["speed"] == 10
    assert design.merge_stored({"version": 3, "speed": 5000}, 24)["speed"] == 1000
    assert design.merge_stored({"version": 3, "speed": 250}, 24)["speed"] == 250
    # Saved patterns keep their exact speed.
    old = {"name": "Still", "effect": "solid", "speed": 0, "brightness": 100, "colors": ["21308048"]}
    assert design.pattern_value(old, 24) == "ff00000003e80#21308048"


def test_copy_name():
    assert design.copy_name("Bears", ["Bears"]) == "Bears copy"
    assert design.copy_name("Bears", ["Bears", "Bears copy", "Bears copy 2"]) == "Bears copy 3"


def test_check_name():
    assert design.check_name("  ") is not None
    assert design.check_name("a;b") is not None
    assert design.check_name("Bears") is None


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
