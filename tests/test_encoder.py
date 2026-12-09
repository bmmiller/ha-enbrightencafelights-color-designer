"""Check the encoder against every preset string from the Tuya app.

Run with:  python -m pytest tests   (or just: python tests/test_encoder.py)
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _load import load  # noqa: E402

enc = load("encoder")

VALUES_24 = (
    "ff0003e803e80#94004a20;ff00012c03e80#6b20652b;ff00012c03e80#42147036;ff00012c03e80#311e7d44;"
    "0700012c03e8;ff00006403e82#0000ff00#005cfd23#6b20652b;0400012c03e8;130001f403e81#42147036#000000ff;"
    "0301012c03e8;060c01f403e8;0a00012c03e8;0505012c03e8;3205012c03e8;"
    "120001f403e82#94004a20#00ff2000#0000ff00;020f01f403e8;120001f403e82#0000ff00#00ff4000#009c23f2;"
    "2f0001f403e81#000000ff#00ff4600"
).split(";")

VALUES_12 = (
    "ff0003e803e80#94004a20;ff00012c03e80#6b20652b;ff00012c03e80#42147036;ff00012c03e80#311e7d44;"
    "b101f403e81#000000ff#9641a082;c001f401f42#00ff0000#9641a082#00ff00af;d001f401f41#0000ff00#9641a082;"
    "e001f401f42#00ff00af#00fabe00#009f25fb;f001f401f42#00ff0000#9641a082#000000ff;b101f403e81#00ff2800#009c23f2;"
    "c001f401f42#00ff2800#00fabe00#0000ff00;d001f401f41#00ff0000#0000ff00;e001f401f41#000000ff#00ff2800;"
    "f001f401f42#009c23f2#00fabe00#0000ff00"
).split(";")


def test_roundtrip_every_preset():
    for led_count, values in ((24, VALUES_24), (12, VALUES_12)):
        for value in values:
            parts = enc.decode(value, led_count)
            assert enc.encode(**parts) == value, (led_count, value, parts)


def test_named_effects_rebuild_presets():
    cases = [
        (24, "static", ["2700k"], 1000, None, VALUES_24[0]),
        (24, "static", ["5000k"], None, None, VALUES_24[3]),
        (24, "static_3", ["#00ff00", "#5cfd23", "3000k"], 100, None, VALUES_24[5]),
        (12, "static", ["2700k"], 1000, None, VALUES_12[0]),
        (12, "static", ["3000k"], None, None, VALUES_12[1]),
    ]
    for led_count, effect, colors, speed, brightness, expected in cases:
        got = enc.encode_effect(led_count, effect, colors, speed=speed, brightness=brightness)
        assert got == expected, (effect, got, expected)


def test_advanced_rebuilds_animation_and_builtin_presets():
    cases = [
        (24, "0700", [], 300, VALUES_24[4]),
        (24, "1300", ["4000k", [0, 0, 255]], 500, VALUES_24[7]),
        (24, "0301", [], 300, VALUES_24[8]),
        (24, "020f", [], 500, VALUES_24[14]),
        (24, "2f00", ["0000ff", "ff4600"], 500, VALUES_24[16]),
        (12, "b1", ["#0000ff", "bright_white"], 500, VALUES_12[4]),
    ]
    for led_count, code, colors, speed, expected in cases:
        got = enc.encode_effect(led_count, enc.RAW_EFFECT, colors, speed=speed, header=code)
        assert got == expected, (code, got, expected)


def test_effect_list_is_the_static_options():
    for led_count in (24, 12):
        assert [(e.key, e.colors, e.header) for e in enc.EFFECTS[led_count]] == [
            ("static", 1, "ff00"), ("static_2", 2, "ff00"), ("static_3", 3, "ff00"),
        ]
    assert enc.encode_effect(24, "static_2", ["#ff0000", "2700k"], speed=500) == "ff0001f403e81#00ff0000#94004a20"


def test_static_options_need_exactly_their_colors():
    for effect, colors in (("static", []), ("static", ["a1b2c3", "2700k"]),
                           ("static_2", ["2700k"]), ("static_3", ["2700k", "3000k"]),
                           ("static_3", ["2700k"] * 4)):
        try:
            enc.encode_effect(24, effect, colors)
        except enc.EncodeError:
            continue
        raise AssertionError(f"expected EncodeError for {effect} {colors}")
    for old in ("custom_12", "builtin_rainbow", "effect_b1"):
        try:
            enc.encode_effect(24, old, ["2700k"])
        except enc.EncodeError:
            continue
        raise AssertionError(f"{old} should no longer be an effect")


def test_old_effect_keys_upgrade_to_the_same_value():
    """Each old key, with its old defaults, gives the value 2026.12.4 sent."""
    old_values = {  # what encode_effect(led, key, colors) returned in 2026.12.4
        (24, "builtin_valentine", ()): "0700012c03e8",
        (24, "builtin_mardi_gras", ()): "060c01f403e8",
        (24, "builtin_halloween", ()): "020f01f403e8",
        (24, "custom_13", ("4000k", "#0000ff")): "130001f403e81#42147036#000000ff",
        (24, "custom_2f", ("#0000ff", "#ff4600")): "2f0001f403e81#000000ff#00ff4600",
        (12, "effect_c0", ("#ff0000", "bright_white", "#ff00af")): "c001f401f42#00ff0000#9641a082#00ff00af",
        (24, "static", ("#00ff00", "#5cfd23", "3000k")): "ff00012c03e82#0000ff00#005cfd23#6b20652b",
    }
    for (led, key, colors), expected in old_values.items():
        new_key, header = enc.upgrade_effect(key, len(colors))
        speed = brightness = None
        if header is not None:
            _, speed, brightness = enc.LEGACY_EFFECTS[key]
        got = enc.encode_effect(led, new_key, list(colors), speed=speed, brightness=brightness, header=header)
        assert got == expected, (key, got, expected)
    assert enc.upgrade_effect("static", 1) == ("static", None)
    assert enc.upgrade_effect("static_2", 2) == ("static_2", None)
    assert enc.legacy_ignores_colors("builtin_rainbow") and not enc.legacy_ignores_colors("custom_12")


def test_raw_header_for_unknown_strings():
    assert enc.encode_effect(18, "raw", ["#ff0000"], speed=500, brightness=1000, header="b1") == "b101f403e80#00ff0000"


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
