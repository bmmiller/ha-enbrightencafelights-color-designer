"""The design you are working on, independent of Home Assistant.

A draft holds what the device-page controls show: an effect, a speed, a
brightness, a name and three color slots. Each slot is either an RGB color or
a white temperature, and can be switched off to leave it out.
"""

from __future__ import annotations

import copy

from . import encoder

# White temperatures the color pickers offer, snapped to the tokens the string knows.
WHITE_STOPS: list[tuple[int, str]] = [
    (2700, "2700k"),
    (3000, "3000k"),
    (4000, "4000k"),
    (5000, "5000k"),
    (6500, "bright_white"),
]
MIN_KELVIN = WHITE_STOPS[0][0]
MAX_KELVIN = WHITE_STOPS[-1][0]

KIND_RGB = "rgb"
KIND_WHITE = "white"


def default_draft(led_count: int) -> dict:
    return {
        "effect": "static" if led_count in encoder.EFFECTS else encoder.RAW_EFFECT,
        "header": "",
        "speed": 500,
        "brightness": 100,
        "name": "",
        "slots": [
            {"on": True, "kind": KIND_WHITE, "rgb": [255, 0, 0], "kelvin": 2700},
            {"on": False, "kind": KIND_RGB, "rgb": [0, 255, 0], "kelvin": 3000},
            {"on": False, "kind": KIND_RGB, "rgb": [0, 0, 255], "kelvin": 4000},
        ],
    }


def merge_stored(stored: dict | None, led_count: int) -> dict:
    """Fill a stored draft with defaults, so older or partial drafts still load."""
    draft = default_draft(led_count)
    if not stored:
        return draft
    for key in ("effect", "header", "speed", "brightness", "name"):
        if key in stored:
            draft[key] = stored[key]
    for slot, saved in zip(draft["slots"], stored.get("slots", [])):
        slot.update({k: saved[k] for k in ("on", "kind", "rgb", "kelvin") if k in saved})
    return draft


def snap_kelvin(kelvin: float) -> int:
    """The nearest white the string supports."""
    return min(WHITE_STOPS, key=lambda stop: abs(stop[0] - kelvin))[0]


def white_key(kelvin: int) -> str:
    return dict(WHITE_STOPS)[snap_kelvin(kelvin)]


def slot_token(slot: dict) -> str:
    if slot["kind"] == KIND_WHITE:
        return encoder.WHITE_PRESETS[white_key(slot["kelvin"])]
    return encoder.color_token([int(v) for v in slot["rgb"]])


def draft_colors(draft: dict) -> list[str]:
    return [slot_token(slot) for slot in draft["slots"] if slot["on"]]


def draft_to_pattern(draft: dict) -> dict:
    """Turn the draft into a stored pattern (the same shape the Configure dialog saves)."""
    pattern = {
        "name": draft["name"].strip(),
        "effect": draft["effect"],
        "speed": int(draft["speed"]),
        "brightness": int(draft["brightness"]),
        "colors": draft_colors(draft),
    }
    if draft["effect"] == encoder.RAW_EFFECT:
        pattern["header"] = draft.get("header", "")
    return pattern


def build_value(draft: dict, led_count: int) -> str:
    """The string for the draft. Raises encoder.EncodeError when it isn't valid yet."""
    return encoder.encode_effect(
        led_count,
        draft["effect"],
        draft_colors(draft),
        speed=int(draft["speed"]),
        brightness=int(draft["brightness"]) * 10,
        header=draft.get("header") or None,
    )


def pattern_to_draft(pattern: dict, led_count: int, current: dict | None = None) -> dict:
    """Load a saved pattern into the controls. Unused slots keep their last colors."""
    draft = copy.deepcopy(current) if current else default_draft(led_count)
    draft["name"] = pattern["name"]
    draft["effect"] = pattern["effect"]
    draft["header"] = pattern.get("header", "")
    draft["speed"] = int(pattern["speed"])
    draft["brightness"] = int(pattern["brightness"])
    whites = {token: key for key, token in encoder.WHITE_PRESETS.items()}
    kelvin_for = {key: kelvin for kelvin, key in WHITE_STOPS}
    tokens = pattern.get("colors", [])
    for i, slot in enumerate(draft["slots"]):
        if i >= len(tokens):
            slot["on"] = False
            continue
        token = tokens[i]
        slot["on"] = True
        if token in whites:
            slot["kind"] = KIND_WHITE
            slot["kelvin"] = kelvin_for[whites[token]]
        else:
            slot["kind"] = KIND_RGB
            slot["rgb"] = [int(token[j : j + 2], 16) for j in (2, 4, 6)]
    return draft


def check_name(name: str) -> str | None:
    """Why a pattern name can't be used, or None."""
    if not name.strip():
        return "Type a name in Pattern name first."
    if ";" in name:
        return "Pattern names can't contain a semicolon."
    return None
