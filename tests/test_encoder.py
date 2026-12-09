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
        (24, "solid", ["2700k"], 1000, None, VALUES_24[0]),
        (24, "solid", ["5000k"], None, None, VALUES_24[3]),
        (24, "solid", ["#00ff00", "#5cfd23", "3000k"], 100, None, VALUES_24[5]),
        (12, "solid", ["2700k"], 1000, None, VALUES_12[0]),
        (12, "solid", ["3000k"], None, None, VALUES_12[1]),
    ]
    for led_count, effect, colors, speed, brightness, expected in cases:
        got = enc.encode_effect(led_count, effect, colors, speed=speed, brightness=brightness)
        assert got == expected, (effect, got, expected)


# The branded app's effects, each with one blue color (sent by the user).
APP_EFFECTS = {
    "Wave": "ff0601f403e80#000000ff",
    "Wave Chase": "ff0401f403e80#000000ff",
    "Dancing": "ff1101f403e80#000000ff",
    "Twinkle": "ff0101f403e80#000000ff",
    "Thunderstorm": "ff1401f403e80#000000ff",
    "Strobe": "ff0201f403e80#000000ff",
    "Stacking": "ff0a01f403e80#000000ff",
    "Shuffle": "ff0d01f403e80#000000ff",
    "Shimmer": "ff1501f403e80#000000ff",
    "Pulse": "ff0301f403e80#000000ff",
    "Morph": "ff1201f403e80#000000ff",
    "Lighting": "ff0801f403e80#000000ff",
    "Flame": "ff0901f403e80#000000ff",
    "Fade Shift": "ff0701f403e80#000000ff",
    "FadeMelt": "ff1601f403e80#000000ff",
    "Drift": "ff1301f403e80#000000ff",
    "Collide": "ff1001f403e80#000000ff",
    "Chase": "ff0501f403e80#000000ff",
    "Chain": "ff0b01f403e80#000000ff",
    "Blocking": "ff0c01f403e80#000000ff",
}


def test_app_effects_rebuild_the_app_values():
    by_label = {e.label: e for e in enc.EFFECTS[24]}
    for label, expected in APP_EFFECTS.items():
        effect = by_label[label]
        assert enc.encode_effect(24, effect.key, ["#0000ff"]) == expected, label
        assert enc.effect_for_code(24, expected[:4]) is effect


def test_effect_list_is_solid_and_the_app_effects_alphabetically():
    labels = [e.label for e in enc.EFFECTS[24]]
    assert sorted(labels) == sorted([*APP_EFFECTS, "Solid"])
    assert labels == sorted(labels, key=str.lower)
    assert len({e.header for e in enc.EFFECTS[24]}) == len(labels) == 21
    assert [e.key for e in enc.EFFECTS[12]] == ["solid"]
    assert [e.key for e in enc.effects_for(18)] == ["solid"]


def test_up_to_six_colors():
    six = ["#ff0000", "#00ff00", "#0000ff", "2700k", "3000k", "5000k"]
    assert enc.encode_effect(24, "wave", six) == (
        "ff0601f403e85#00ff0000#0000ff00#000000ff#94004a20#6b20652b#311e7d44"
    )
    assert enc.decode(enc.encode_effect(24, "wave", six), 24)["colors"] == [enc.color_token(c) for c in six]
    for colors in ([], six + ["5000k"]):
        try:
            enc.encode_effect(24, "solid", colors)
        except enc.EncodeError:
            continue
        raise AssertionError(f"expected EncodeError for {len(colors)} colors")
    for old in ("custom_12", "builtin_rainbow", "effect_b1"):
        try:
            enc.encode_effect(24, old, ["2700k"])
        except enc.EncodeError:
            continue
        raise AssertionError(f"{old} should no longer be an effect")


def test_effect_codes_rebuild_animation_and_builtin_presets():
    cases = [
        (24, "0700", [], 300, VALUES_24[4]),
        (24, "1300", ["4000k", [0, 0, 255]], 500, VALUES_24[7]),
        (24, "0301", [], 300, VALUES_24[8]),
        (24, "020f", [], 500, VALUES_24[14]),
        (24, "2f00", ["0000ff", "ff4600"], 500, VALUES_24[16]),
        (12, "b1", ["#0000ff", "9641a082"], 500, VALUES_12[4]),
    ]
    for led_count, code, colors, speed, expected in cases:
        got = enc.encode_effect(led_count, enc.RAW_EFFECT, colors, speed=speed, header=code)
        assert got == expected, (code, got, expected)


def test_old_effect_keys_upgrade_to_the_same_value():
    """Each old key, with its old defaults, gives the value older versions sent."""
    old_values = {  # what encode_effect(led, key, colors) returned in 2026.12.4
        (24, "builtin_valentine", ()): "0700012c03e8",
        (24, "builtin_mardi_gras", ()): "060c01f403e8",
        (24, "builtin_halloween", ()): "020f01f403e8",
        (24, "custom_13", ("4000k", "#0000ff")): "130001f403e81#42147036#000000ff",
        (24, "custom_2f", ("#0000ff", "#ff4600")): "2f0001f403e81#000000ff#00ff4600",
        (12, "effect_c0", ("#ff0000", "9641a082", "#ff00af")): "c001f401f42#00ff0000#9641a082#00ff00af",
        (24, "static", ("#00ff00", "#5cfd23", "3000k")): "ff00012c03e82#0000ff00#005cfd23#6b20652b",
        (24, "static_2", ("#0000ff", "#ff4600")): "ff00012c03e81#000000ff#00ff4600",
        (12, "static_3", ("#0000ff", "#ff4600", "2700k")): "ff00012c03e82#000000ff#00ff4600#94004a20",
    }
    for (led, key, colors), expected in old_values.items():
        new_key, header = enc.upgrade_effect(key, len(colors))
        speed = brightness = None
        if header is not None:
            _, speed, brightness = enc.LEGACY_EFFECTS[key]
        got = enc.encode_effect(led, new_key, list(colors), speed=speed, brightness=brightness, header=header)
        assert got == expected, (key, got, expected)
    for old in ("static", "static_2", "static_3"):
        assert enc.upgrade_effect(old, 1) == ("solid", None)
    assert enc.legacy_ignores_colors("builtin_rainbow") and not enc.legacy_ignores_colors("custom_12")


def test_raw_header_for_unknown_strings():
    assert enc.encode_effect(18, "raw", ["#ff0000"], speed=500, brightness=1000, header="b1") == "b101f403e80#00ff0000"


def test_9641a082_is_not_a_white():
    """The user's app sends 311e7d44 (5000K) for white; 9641a082 is a different, unknown color."""
    assert "bright_white" not in enc.WHITE_PRESETS and "9641a082" not in enc.WHITE_PRESETS.values()
    assert not enc.is_known_color("9641a082")
    assert enc.is_known_color("311e7d44") and enc.is_known_color("00ff0010")
    assert enc.describe_color("9641a082") == "unknown code 9641a082"
    # 6000K from the app: ff00012c03e80#21308048
    assert enc.encode_effect(24, "solid", ["6000k"], speed=300) == "ff00012c03e80#21308048"
    assert enc.describe_color("21308048") == "Cool daylight 6000K"
    try:
        enc.color_token("bright_white")
    except enc.EncodeError:
        pass
    else:
        raise AssertionError("bright_white should no longer be a color name")
    # The user's white, red, green Solid from the app.
    assert enc.encode_effect(24, "solid", ["5000k", "00ff0010", "0021ff00"], speed=300) == (
        "ff00012c03e82#311e7d44#00ff0010#0021ff00"
    )


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
