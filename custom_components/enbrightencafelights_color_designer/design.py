"""The design you are working on, independent of Home Assistant.

A draft holds what the device-page controls show: an effect, a speed, a
brightness, a name and six color slots. Each slot is either an RGB color or a
white temperature; its on/off toggle decides whether the design uses it.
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
    (6000, "6000k"),
]
MIN_KELVIN = WHITE_STOPS[0][0]
MAX_KELVIN = WHITE_STOPS[-1][0]

KIND_RGB = "rgb"
KIND_WHITE = "white"

# 1: before 2026.12.5 (old animation and built-in effects). 2: 2026.12.5
# (Static with 1, 2 or 3 colors, using the first slots). 3: from 2026.12.6.
DRAFT_VERSION = 3

_DEFAULT_SLOTS = [
    {"on": True, "kind": KIND_WHITE, "rgb": [255, 0, 0], "kelvin": 2700},
    {"on": False, "kind": KIND_RGB, "rgb": [0, 255, 0], "kelvin": 3000},
    {"on": False, "kind": KIND_RGB, "rgb": [0, 0, 255], "kelvin": 4000},
    {"on": False, "kind": KIND_RGB, "rgb": [255, 160, 0], "kelvin": 5000},
    {"on": False, "kind": KIND_RGB, "rgb": [160, 0, 255], "kelvin": 5000},
    {"on": False, "kind": KIND_RGB, "rgb": [0, 255, 255], "kelvin": 2700},
]


def clamp_speed(speed: int) -> int:
    """Keep a speed within the app's range (older versions allowed 0)."""
    return min(max(int(speed), encoder.MIN_SPEED), encoder.MAX_SPEED)


def effect_options(led_count: int) -> list[tuple[str, str]]:
    """(key, label) for the Effect picker, in order."""
    return [(e.key, e.label) for e in encoder.effects_for(led_count)]


def default_draft(led_count: int) -> dict:
    return {
        "version": DRAFT_VERSION,
        "effect": encoder.SOLID.key,
        "header": "",
        "speed": 500,
        "brightness": 100,
        "name": "",
        "slots": copy.deepcopy(_DEFAULT_SLOTS),
    }


def merge_stored(stored: dict | None, led_count: int) -> dict:
    """Fill a stored draft with defaults, so older or partial drafts still load."""
    draft = default_draft(led_count)
    if not stored:
        return draft
    for key in ("effect", "header", "speed", "brightness", "name"):
        if key in stored:
            draft[key] = stored[key]
    draft["speed"] = clamp_speed(draft["speed"])
    for slot, saved in zip(draft["slots"], stored.get("slots", [])):
        slot.update({k: saved[k] for k in ("on", "kind", "rgb", "kelvin") if k in saved})
    version = stored.get("version", 1)
    if version < DRAFT_VERSION:
        upgrade_draft(draft, version, led_count)
    if encoder.get_effect(led_count, draft["effect"]) is None:
        draft["effect"] = default_draft(led_count)["effect"]
        draft["header"] = ""
    return draft


def upgrade_draft(draft: dict, version: int, led_count: int) -> dict:
    """Move a draft saved by an older version onto the current effects.

    Version 1 drafts already used every switched-on color; old built-in effects
    sent none. Version 2 Static options used only the first 1, 2 or 3 slots, so
    later slots are switched off. Static becomes Solid, which sends the same
    value. A draft on an effect code (2026.12.5's Advanced, or an old animation or built-in
    effect) moves to the named effect with that code, or else to Solid.
    """
    effect = draft["effect"]
    if version < 2:
        if encoder.legacy_ignores_colors(effect):
            for slot in draft["slots"]:
                slot["on"] = False
    else:
        used = {"static": 1, "static_2": 2, "static_3": 3}.get(effect)
        if used is not None:
            for slot in draft["slots"][used:]:
                slot["on"] = False
    key, header = encoder.upgrade_effect(effect, 0)
    if header is not None:
        draft["header"] = header
    if key == encoder.RAW_EFFECT:
        named = encoder.effect_for_code(led_count, draft.get("header") or "")
        key = named.key if named else encoder.SOLID.key
        draft["header"] = ""
        if not any(slot["on"] for slot in draft["slots"]):
            draft["slots"][0]["on"] = True
    draft["effect"] = key
    return draft


def upgrade_pattern(pattern: dict, led_count: int | None = None) -> dict:
    """A saved pattern from an older version, on the current effects (same value).

    With led_count, a pattern that sends an effect code which is one of the
    named effects (with at least one color) becomes that effect. Other
    effect-code patterns (old built-in palettes, 12-LED animations) stay as
    they are: they still apply and can be deleted, but not edited.
    """
    upgraded = dict(pattern)
    key, header = encoder.upgrade_effect(pattern["effect"], len(pattern.get("colors", [])))
    upgraded["effect"] = key
    if encoder.legacy_ignores_colors(pattern["effect"]):
        upgraded["colors"] = []
    if header is not None:
        upgraded["header"] = header
    if key == encoder.RAW_EFFECT and led_count is not None and upgraded.get("colors"):
        named = encoder.effect_for_code(led_count, upgraded.get("header") or "")
        if named is not None:
            upgraded["effect"] = named.key
            upgraded.pop("header", None)
    return pattern if upgraded == pattern else upgraded


def can_edit(pattern: dict, led_count: int) -> bool:
    """Whether the controls can show a saved pattern exactly.

    Not for patterns that send an effect code rather than a named effect, or
    that hold a color code that is neither RGB nor a known white: those still
    apply exactly as saved, and can be deleted, but not edited.
    """
    pattern = upgrade_pattern(pattern, led_count)
    return pattern["effect"] != encoder.RAW_EFFECT and all(
        encoder.is_known_color(token) for token in pattern.get("colors", [])
    )


def pattern_value(pattern: dict, led_count: int) -> str:
    """The value a saved pattern sends. Raises encoder.EncodeError if it is invalid."""
    pattern = upgrade_pattern(pattern, led_count)
    return encoder.encode_effect(
        led_count,
        pattern["effect"],
        pattern.get("colors", []),
        speed=int(pattern["speed"]),
        brightness=int(pattern["brightness"]) * 10,
        header=pattern.get("header"),
    )


def snap_kelvin(kelvin: float) -> int:
    """The nearest white the string supports."""
    return min(WHITE_STOPS, key=lambda stop: abs(stop[0] - kelvin))[0]


def white_key(kelvin: int) -> str:
    return dict(WHITE_STOPS)[snap_kelvin(kelvin)]


def slot_token(slot: dict) -> str:
    if slot["kind"] == KIND_WHITE:
        return encoder.WHITE_PRESETS[white_key(slot["kelvin"])]
    return encoder.color_token([int(v) for v in slot["rgb"]])


def draft_colors(draft: dict, led_count: int | None = None) -> list[str]:
    """The colors the design sends: every slot that is switched on, in order."""
    return [slot_token(slot) for slot in draft["slots"] if slot["on"]]


def problem(draft: dict, led_count: int) -> str | None:
    """Why the design can't be sent yet, in words for the device page, or None."""
    if encoder.get_effect(led_count, draft["effect"]) is None:
        return "Pick an Effect."
    if not any(slot["on"] for slot in draft["slots"]):
        return "Switch on at least one color."
    return None


def draft_to_pattern(draft: dict, led_count: int) -> dict:
    """Turn the draft into a stored pattern (the same shape the Configure dialog saves)."""
    pattern = {
        "name": draft["name"].strip(),
        "effect": draft["effect"],
        "speed": int(draft["speed"]),
        "brightness": int(draft["brightness"]),
        "colors": draft_colors(draft, led_count),
    }
    return pattern


def build_value(draft: dict, led_count: int) -> str:
    """The string for the draft. Raises encoder.EncodeError when it isn't valid yet."""
    reason = problem(draft, led_count)
    if reason:
        raise encoder.EncodeError(reason)
    return encoder.encode_effect(
        led_count,
        draft["effect"],
        draft_colors(draft, led_count),
        speed=int(draft["speed"]),
        brightness=int(draft["brightness"]) * 10,
    )


def pattern_to_draft(pattern: dict, led_count: int, current: dict | None = None) -> dict:
    """Load a saved pattern into the controls. Unused slots keep their last colors.

    Only for patterns the controls can show (see can_edit).
    """
    pattern = upgrade_pattern(pattern, led_count)
    draft = copy.deepcopy(current) if current else default_draft(led_count)
    draft["name"] = pattern["name"]
    draft["effect"] = pattern["effect"]
    draft["header"] = ""
    draft["speed"] = clamp_speed(pattern["speed"])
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


# The Tuya app's white presets, exactly as they appear in its scene list (same
# values on 12- and 24-LED strings). Every string starts with these patterns.
DEFAULT_PATTERNS: list[dict] = [
    {"name": "2700k", "effect": "solid", "speed": 1000, "brightness": 100, "colors": ["94004a20"]},  # ff0003e803e80#94004a20
    {"name": "3000k", "effect": "solid", "speed": 300, "brightness": 100, "colors": ["6b20652b"]},  # ff00012c03e80#6b20652b
    {"name": "4000k", "effect": "solid", "speed": 300, "brightness": 100, "colors": ["42147036"]},  # ff00012c03e80#42147036
    {"name": "5000k", "effect": "solid", "speed": 300, "brightness": 100, "colors": ["311e7d44"]},  # ff00012c03e80#311e7d44
]


def default_patterns(led_count: int) -> list[dict]:
    """The starting patterns for a string; none when its format is unknown."""
    if led_count not in encoder.EFFECTS:
        return []
    return copy.deepcopy(DEFAULT_PATTERNS)


def add_default_patterns(patterns: list[dict], led_count: int) -> list[dict]:
    """Defaults first, then the existing patterns. A pattern of yours with the same name wins."""
    names = {p["name"] for p in patterns}
    return [p for p in default_patterns(led_count) if p["name"] not in names] + list(patterns)


def check_name(name: str) -> str | None:
    """Why a pattern name can't be used, or None."""
    if not name.strip():
        return "Type a name in Pattern name first."
    if ";" in name:
        return "Pattern names can't contain a semicolon."
    return None

def copy_name(name: str, taken) -> str:
    """A free name for a copy: "Name copy", then "Name copy 2", ..."""
    candidate = f"{name} copy"
    n = 2
    while candidate in taken:
        candidate = f"{name} copy {n}"
        n += 1
    return candidate


def merge_pattern_lists(lists: list[tuple[str, list[dict]]]) -> list[dict]:
    """Merge several strings' pattern lists into one, keeping every pattern.

    lists holds (string name, patterns) in order. A pattern identical to one
    already merged is skipped. A different pattern with a name already taken
    is kept as "Name (string name)".
    """
    merged: list[dict] = []
    for label, patterns in lists:
        label = label.replace(";", ",").strip() or "copy"
        for pattern in patterns:
            if pattern in merged:
                continue
            if any(  # already kept as a renamed copy
                p["name"].startswith(f"{pattern['name']} (") and {**p, "name": pattern["name"]} == pattern
                for p in merged
            ):
                continue
            names = {p["name"] for p in merged}
            name = pattern["name"]
            if name in names:
                name = f"{pattern['name']} ({label})"
                n = 2
                while name in names:
                    name = f"{pattern['name']} ({label} {n})"
                    n += 1
            merged.append({**pattern, "name": name})
    return merged
