"""Check the device-page draft logic.

Run with:  python tests/test_design.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _load import load  # noqa: E402

enc = load("encoder")
design = load("design")


def test_default_draft_is_2700k_static():
    draft = design.default_draft(24)
    assert design.build_value(draft, 24) == "ff0001f403e80#94004a20"


def test_designing_a_preset_from_controls():
    # Build "DIY - Bears / Illinois" the way a user would on the device page.
    draft = design.default_draft(24)
    draft["effect"] = "custom_2f"
    draft["slots"][0].update(on=True, kind="rgb", rgb=[0, 0, 255])
    draft["slots"][1].update(on=True, kind="rgb", rgb=[255, 70, 0])
    assert design.build_value(draft, 24) == "2f0001f403e81#000000ff#00ff4600"


def test_white_picker_snaps_to_supported_whites():
    assert design.snap_kelvin(2800) == 2700
    assert design.snap_kelvin(3400) == 3000
    assert design.snap_kelvin(4600) == 5000
    assert design.snap_kelvin(6000) == 6500
    assert design.white_key(6500) == "bright_white"


def test_12_led_winter_from_controls():
    draft = design.default_draft(12)
    draft["effect"] = "effect_b1"
    draft["slots"][0].update(on=True, kind="rgb", rgb=[0, 0, 255])
    draft["slots"][1].update(on=True, kind="white", kelvin=6500)
    assert design.build_value(draft, 12) == "b101f403e81#000000ff#9641a082"


def test_skipped_slot_is_left_out():
    draft = design.default_draft(24)
    draft["slots"][0]["on"] = False
    draft["slots"][2].update(on=True, kind="rgb", rgb=[255, 0, 0])
    assert design.draft_colors(draft) == ["00ff0000"]


def test_custom_effect_with_no_colors_is_an_error():
    draft = design.default_draft(24)
    draft["effect"] = "custom_12"
    draft["slots"][0]["on"] = False
    try:
        design.build_value(draft, 24)
    except enc.EncodeError:
        return
    raise AssertionError("expected EncodeError")


def test_pattern_round_trip_through_controls():
    draft = design.default_draft(24)
    draft.update(name="Bears", effect="custom_12", speed=300, brightness=80)
    draft["slots"][0].update(on=True, kind="white", kelvin=4000)
    draft["slots"][1].update(on=True, kind="rgb", rgb=[255, 64, 0])
    pattern = design.draft_to_pattern(draft)
    reloaded = design.pattern_to_draft(pattern, 24)
    assert design.build_value(reloaded, 24) == design.build_value(draft, 24)
    assert reloaded["name"] == "Bears" and reloaded["slots"][2]["on"] is False


def test_merge_stored_fills_missing_keys():
    draft = design.merge_stored({"speed": 100, "slots": [{"on": False}]}, 24)
    assert draft["speed"] == 100 and draft["slots"][0]["on"] is False
    assert draft["slots"][0]["kind"] == "white" and draft["effect"] == "static"


def test_check_name():
    assert design.check_name("  ") is not None
    assert design.check_name("a;b") is not None
    assert design.check_name("Bears") is None


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
