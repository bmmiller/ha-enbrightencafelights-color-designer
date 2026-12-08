"""Check the encoder against every preset string from the Tuya app.

Run with:  python -m pytest tests   (or just: python tests/test_encoder.py)
"""

import importlib.util
from pathlib import Path
import sys

_path = Path(__file__).resolve().parents[1] / "custom_components" / "enbrightencafelights_color_designer" / "encoder.py"
_spec = importlib.util.spec_from_file_location("tsd_encoder", _path)
enc = importlib.util.module_from_spec(_spec)
sys.modules["tsd_encoder"] = enc
_spec.loader.exec_module(enc)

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
        (24, "builtin_valentine", [], None, None, VALUES_24[4]),
        (24, "static", ["#00ff00", "#5cfd23", "3000k"], 100, None, VALUES_24[5]),
        (24, "custom_13", ["4000k", [0, 0, 255]], None, None, VALUES_24[7]),
        (24, "builtin_rainbow", [], None, None, VALUES_24[8]),
        (24, "builtin_halloween", [], None, None, VALUES_24[14]),
        (24, "custom_2f", ["0000ff", "ff4600"], None, None, VALUES_24[16]),
        (12, "effect_b1", ["#0000ff", "bright_white"], None, None, VALUES_12[4]),
        (12, "effect_c0", ["#ff0000", "bright_white", "#ff00af"], None, None, VALUES_12[5]),
        (12, "effect_f0", ["#9c23f2", "#fabe00", "#00ff00"], None, None, VALUES_12[13]),
    ]
    for led_count, effect, colors, speed, brightness, expected in cases:
        got = enc.encode_effect(led_count, effect, colors, speed=speed, brightness=brightness)
        assert got == expected, (effect, got, expected)


def test_builtin_ignores_colors_and_custom_needs_one():
    assert enc.encode_effect(24, "builtin_christmas", ["#ff0000"]) == "0505012c03e8"
    for bad in (lambda: enc.encode_effect(24, "custom_12", []),
                lambda: enc.encode_effect(24, "static", ["a", "b"]),
                lambda: enc.encode_effect(24, "static", ["#ff0000"] * 4),
                lambda: enc.encode_effect(12, "builtin_rainbow", [])):
        try:
            bad()
        except enc.EncodeError:
            continue
        raise AssertionError("expected EncodeError")


def test_raw_header_for_unknown_strings():
    assert enc.encode_effect(18, "raw", ["#ff0000"], speed=500, brightness=1000, header="b1") == "b101f403e80#00ff0000"


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
