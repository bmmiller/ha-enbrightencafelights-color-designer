"""Encode and decode the Tuya string-light scene values.

This module has no Home Assistant imports so it can be tested on its own.

Value layout (reverse engineered from the Tuya app's own presets):

    <header><speed:4 hex><brightness:4 hex>[<colors-1:1 hex>#<color>#<color>...]

* header      effect code. 24-LED strings use 4 hex chars, 12-LED strings use
              2 hex chars for their animations. Solid is "ff00" on both. On
              24-LED strings the branded app's effects are "ff" + effect number
              (Wave "ff06", Dancing "ff11", ...).
* speed       16-bit, e.g. 0x01f4 = 500.
* brightness  16-bit, 0-1000 (0x03e8 = 100%).
* colors      only for effects that take your own colors (1-6). A single hex
              digit holds (number of colors - 1), then each color is "#" + 8 hex:
              "00RRGGBB" for an RGB color, or one of the white presets below.
"""

from __future__ import annotations

from dataclasses import dataclass
import re

MAX_COLORS = 6

# Speed range the app offers: 10 is its slowest setting, 1000 its fastest.
MIN_SPEED = 10
MAX_SPEED = 1000

# 8-hex white tokens copied from the Tuya app's whites. Their inner
# encoding is not understood, so they are used as-is. Tokens that start with
# anything but "00" and aren't listed here (such as 9641a082 in the 12-LED
# built-in scenes) are unknown: they are sent exactly as saved, never guessed at.
WHITE_PRESETS: dict[str, str] = {
    "2700k": "94004a20",
    "3000k": "6b20652b",
    "4000k": "42147036",
    "5000k": "311e7d44",
    "6000k": "21308048",
}
WHITE_LABELS: dict[str, str] = {
    "2700k": "Warm white 2700K",
    "3000k": "Soft white 3000K",
    "4000k": "Neutral white 4000K",
    "5000k": "Daylight 5000K",
    "6000k": "Cool daylight 6000K",
}


def is_known_color(token: str) -> bool:
    """An RGB color (00RRGGBB) or one of the white presets."""
    return (len(token) == 8 and token.startswith("00")) or token in WHITE_PRESETS.values()

# Patterns that send an effect code directly (old built-in palettes, 12-LED
# animations). The designer no longer offers this, but such saved patterns, and
# the apply action with effect "raw", still work.
RAW_EFFECT = "raw"


@dataclass(frozen=True)
class Effect:
    """One effect you can design with. It uses every color that is switched on (1-6)."""

    key: str
    label: str
    header: str
    default_speed: int
    default_brightness: int  # 0-1000


SOLID = Effect("solid", "Solid", "ff00", 300, 1000)

# The branded app's effects on 24-LED strings: "ff" + effect number, with your
# colors. Codes from the app, each seen with one blue color at speed 500.
_EFFECTS_24 = [
    Effect("blocking", "Blocking", "ff0c", 500, 1000),
    Effect("chain", "Chain", "ff0b", 500, 1000),
    Effect("chase", "Chase", "ff05", 500, 1000),
    Effect("collide", "Collide", "ff10", 500, 1000),
    Effect("dancing", "Dancing", "ff11", 500, 1000),
    Effect("drift", "Drift", "ff13", 500, 1000),
    Effect("fade_shift", "Fade Shift", "ff07", 500, 1000),
    Effect("fademelt", "FadeMelt", "ff16", 500, 1000),
    Effect("flame", "Flame", "ff09", 500, 1000),
    Effect("lighting", "Lighting", "ff08", 500, 1000),
    Effect("morph", "Morph", "ff12", 500, 1000),
    Effect("pulse", "Pulse", "ff03", 500, 1000),
    Effect("shimmer", "Shimmer", "ff15", 500, 1000),
    Effect("shuffle", "Shuffle", "ff0d", 500, 1000),
    Effect("stacking", "Stacking", "ff0a", 500, 1000),
    Effect("strobe", "Strobe", "ff02", 500, 1000),
    Effect("thunderstorm", "Thunderstorm", "ff14", 500, 1000),
    Effect("twinkle", "Twinkle", "ff01", 500, 1000),
    Effect("wave", "Wave", "ff06", 500, 1000),
    Effect("wave_chase", "Wave Chase", "ff04", 500, 1000),
]
# 12-LED strings: only Solid has been seen in the "ff" form; their animations
# use 2-character codes (b1, c0, ...) and aren't offered.
EFFECTS: dict[int, list[Effect]] = {
    24: sorted([SOLID, *_EFFECTS_24], key=lambda e: e.label.lower()),
    12: [SOLID],
}


def effects_for(led_count: int) -> list[Effect]:
    """The effects a string offers, alphabetical. Unknown formats get Solid only."""
    return EFFECTS.get(led_count, [SOLID])


def effect_for_code(led_count: int, code: str) -> Effect | None:
    """The named effect that sends this effect code, if any."""
    code = code.strip().lower()
    return next((e for e in effects_for(led_count) if e.header == code), None)

# Solid was called Static before 2026.12.6, with separate 1-, 2- and 3-color options.
OLD_SOLID_KEYS = ("static", "static_2", "static_3")

# Effects offered before 2026.12.5, kept only so saved patterns and drafts that
# use them can be turned into the same value with their effect code (raw).
# (effect code, default speed, default brightness 0-1000) as 2026.12.4 had them.
LEGACY_EFFECTS: dict[str, tuple[str, int, int]] = {
    "custom_12": ("1200", 500, 1000),
    "custom_13": ("1300", 500, 1000),
    "custom_2f": ("2f00", 500, 1000),
    "builtin_valentine": ("0700", 300, 1000),
    "builtin_july4": ("0400", 300, 1000),
    "builtin_rainbow": ("0301", 300, 1000),
    "builtin_mardi_gras": ("060c", 500, 1000),
    "builtin_spring": ("0a00", 300, 1000),
    "builtin_christmas": ("0505", 300, 1000),
    "builtin_classic_christmas": ("3205", 300, 1000),
    "builtin_halloween": ("020f", 500, 1000),
    "effect_b1": ("b1", 500, 1000),
    "effect_c0": ("c0", 500, 500),
    "effect_d0": ("d0", 500, 500),
    "effect_e0": ("e0", 500, 500),
    "effect_f0": ("f0", 500, 500),
}
LEGACY_HEADERS: dict[str, str] = {key: code for key, (code, _, _) in LEGACY_EFFECTS.items()}


def legacy_ignores_colors(effect_key: str) -> bool:
    """Old built-in effects used their own palette and sent no colors."""
    return effect_key.startswith("builtin_") and effect_key in LEGACY_HEADERS


def upgrade_effect(effect_key: str, color_count: int) -> tuple[str, str | None]:
    """Map an effect key from an older version to (key, effect code or None).

    Static, in all its forms, becomes Solid. Old animation and built-in keys
    become raw with their effect code. Either way the value sent to the
    string is unchanged (old built-in effects sent no colors: see
    legacy_ignores_colors).
    """
    if effect_key in OLD_SOLID_KEYS:
        return SOLID.key, None
    if effect_key in LEGACY_HEADERS:
        return RAW_EFFECT, LEGACY_HEADERS[effect_key]
    return effect_key, None


SUPPORTED_LED_COUNTS = tuple(sorted(EFFECTS))

_HEX = re.compile(r"^[0-9a-f]+$")


class EncodeError(ValueError):
    """Raised when a pattern cannot be turned into a valid value."""


def get_effect(led_count: int, key: str) -> Effect | None:
    for effect in effects_for(led_count):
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
            raise EncodeError("An effect code (header) is needed with effect raw")
        return encode(header, 500 if speed is None else speed, 1000 if brightness is None else brightness, colors)
    effect = get_effect(led_count, effect_key)
    if effect is None:
        raise EncodeError(f"Unknown effect {effect_key!r} for a {led_count}-LED string")
    if not colors:
        raise EncodeError(f"{effect.label} needs at least one color")
    if len(colors) > MAX_COLORS:
        raise EncodeError(f"At most {MAX_COLORS} colors")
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
    return f"unknown code {token}"
