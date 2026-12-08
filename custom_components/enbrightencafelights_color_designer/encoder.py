"""Encode and decode the Tuya string-light scene values.

This module has no Home Assistant imports so it can be tested on its own.

Value layout (reverse engineered from the Tuya app's own presets):

    <header><speed:4 hex><brightness:4 hex>[<colors-1:1 hex>#<color>#<color>...]

* header      effect code. 24-LED strings use 4 hex chars (effect + variant
              byte), 12-LED strings use 2 hex chars. Static is "ff00" on both.
* speed       16-bit, e.g. 0x01f4 = 500.
* brightness  16-bit, 0-1000 (0x03e8 = 100%).
* colors      only for effects that take your own colors. A single hex digit
              holds (number of colors - 1), then each color is "#" + 8 hex:
              "00RRGGBB" for an RGB color, or one of the white presets below.
"""

from __future__ import annotations

from dataclasses import dataclass
import re

MAX_COLORS = 3

# 8-hex white tokens copied from the Tuya app. Their inner encoding is not
# understood, so they are used as-is.
WHITE_PRESETS: dict[str, str] = {
    "2700k": "94004a20",
    "3000k": "6b20652b",
    "4000k": "42147036",
    "5000k": "311e7d44",
    "bright_white": "9641a082",
}
WHITE_LABELS: dict[str, str] = {
    "2700k": "Warm white 2700K",
    "3000k": "Soft white 3000K",
    "4000k": "Neutral white 4000K",
    "5000k": "Daylight 5000K",
    "bright_white": "Bright white (used in 12-LED presets)",
}

RAW_EFFECT = "raw"


@dataclass(frozen=True)
class Effect:
    """One effect the string supports."""

    key: str
    label: str
    header: str
    max_colors: int  # 0 = the effect uses its own built-in palette
    default_speed: int
    default_brightness: int  # 0-1000

    @property
    def takes_colors(self) -> bool:
        return self.max_colors > 0


EFFECTS: dict[int, list[Effect]] = {
    24: [
        Effect("static", "Static (solid, colors spread along the string)", "ff00", 3, 300, 1000),
        Effect("custom_12", "Custom-color animation 0x12 (DIY Christmas / DIY Halloween)", "1200", 3, 500, 1000),
        Effect("custom_13", "Custom-color animation 0x13 (Greece)", "1300", 3, 500, 1000),
        Effect("custom_2f", "Custom-color animation 0x2f (DIY Bears / Illinois)", "2f00", 3, 500, 1000),
        Effect("builtin_valentine", "Built-in: Valentine's Day", "0700", 0, 300, 1000),
        Effect("builtin_july4", "Built-in: 4th of July", "0400", 0, 300, 1000),
        Effect("builtin_rainbow", "Built-in: Rainbow", "0301", 0, 300, 1000),
        Effect("builtin_mardi_gras", "Built-in: Mardi Gras", "060c", 0, 500, 1000),
        Effect("builtin_spring", "Built-in: Spring", "0a00", 0, 300, 1000),
        Effect("builtin_christmas", "Built-in: Christmas", "0505", 0, 300, 1000),
        Effect("builtin_classic_christmas", "Built-in: Classic Christmas", "3205", 0, 300, 1000),
        Effect("builtin_halloween", "Built-in: Halloween", "020f", 0, 500, 1000),
    ],
    12: [
        Effect("static", "Static (solid)", "ff00", 3, 300, 1000),
        Effect("effect_b1", "Animation b1 (Winter, Halloween)", "b1", 3, 500, 1000),
        Effect("effect_c0", "Animation c0 (Valentine's Day, Thanksgiving)", "c0", 3, 500, 500),
        Effect("effect_d0", "Animation d0 (St. Patrick's Day, Christmas)", "d0", 3, 500, 500),
        Effect("effect_e0", "Animation e0 (Easter, Chicago Bears)", "e0", 3, 500, 500),
        Effect("effect_f0", "Animation f0 (4th of July, Mardi Gras)", "f0", 3, 500, 500),
    ],
}

SUPPORTED_LED_COUNTS = tuple(sorted(EFFECTS))

_HEX = re.compile(r"^[0-9a-f]+$")


class EncodeError(ValueError):
    """Raised when a pattern cannot be turned into a valid value."""


def get_effect(led_count: int, key: str) -> Effect | None:
    for effect in EFFECTS.get(led_count, []):
        if effect.key == key:
            return effect
    return None


def color_token(spec: str | list[int] | tuple[int, ...]) -> str:
    """Turn a color spec into the 8-hex token the string expects.

    Accepts a white preset name ("2700k"), an RGB hex ("#ff4600" / "ff4600"),
    an already-encoded token ("00ff4600"), or an [r, g, b] list.
    """
    if isinstance(spec, (list, tuple)):
        if len(spec) != 3 or not all(isinstance(v, int) and 0 <= v <= 255 for v in spec):
            raise EncodeError(f"RGB color must be three numbers 0-255, got {spec!r}")
        return "00{:02x}{:02x}{:02x}".format(*spec)
    text = str(spec).strip().lower().lstrip("#")
    if text in WHITE_PRESETS:
        return WHITE_PRESETS[text]
    if _HEX.match(text):
        if len(text) == 6:
            return "00" + text
        if len(text) == 8:
            return text
    raise EncodeError(f"Not a color: {spec!r}")


def check_header(header: str) -> str:
    header = header.strip().lower()
    if not _HEX.match(header) or len(header) not in (2, 4):
        raise EncodeError("Effect header must be 2 or 4 hex characters")
    return header


def encode(header: str, speed: int, brightness: int, colors: list[str] | None = None) -> str:
    """Build a value from raw parts. ``colors`` are 8-hex tokens."""
    header = check_header(header)
    if not 0 <= speed <= 0xFFFF:
        raise EncodeError("Speed must be 0-65535")
    if not 0 <= brightness <= 1000:
        raise EncodeError("Brightness must be 0-1000")
    value = f"{header}{speed:04x}{brightness:04x}"
    colors = colors or []
    if len(colors) > MAX_COLORS:
        raise EncodeError(f"At most {MAX_COLORS} colors")
    if colors:
        value += f"{len(colors) - 1:x}" + "".join(f"#{color_token(c)}" for c in colors)
    return value


def encode_effect(
    led_count: int,
    effect_key: str,
    colors: list | None = None,
    speed: int | None = None,
    brightness: int | None = None,
    header: str | None = None,
) -> str:
    """Build a value from an effect name, filling in that effect's defaults."""
    colors = [color_token(c) for c in (colors or [])]
    if effect_key == RAW_EFFECT:
        if not header:
            raise EncodeError("A raw effect needs a header")
        return encode(header, 500 if speed is None else speed, 1000 if brightness is None else brightness, colors)
    effect = get_effect(led_count, effect_key)
    if effect is None:
        raise EncodeError(f"Unknown effect {effect_key!r} for a {led_count}-LED string")
    if not effect.takes_colors:
        colors = []
    elif not colors:
        raise EncodeError(f"{effect.label} needs at least one color")
    elif len(colors) > effect.max_colors:
        raise EncodeError(f"{effect.label} takes at most {effect.max_colors} colors")
    return encode(
        effect.header,
        effect.default_speed if speed is None else speed,
        effect.default_brightness if brightness is None else brightness,
        colors,
    )


def decode(value: str, led_count: int) -> dict:
    """Split a value back into its parts."""
    value = value.strip().lower()
    head_len = 4 if led_count >= 24 or value.startswith("ff00") else 2
    header = value[:head_len]
    rest = value[head_len:]
    if len(rest) < 8:
        raise EncodeError(f"Value too short: {value!r}")
    speed = int(rest[0:4], 16)
    brightness = int(rest[4:8], 16)
    tail = rest[8:]
    colors: list[str] = []
    if tail:
        count_digit, *colors = tail.split("#")
        if len(count_digit) != 1 or int(count_digit, 16) != len(colors) - 1:
            raise EncodeError(f"Color count does not match in {value!r}")
    return {"header": header, "speed": speed, "brightness": brightness, "colors": colors}


def describe_color(token: str) -> str:
    for key, white in WHITE_PRESETS.items():
        if token == white:
            return WHITE_LABELS[key]
    if len(token) == 8 and token.startswith("00"):
        return "#" + token[2:]
    return token
