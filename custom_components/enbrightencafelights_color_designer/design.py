"""The design you are working on, independent of Home Assistant.

A draft holds what the device-page controls show: an effect, a speed, a
brightness, a name and three color slots. Each slot is either an RGB color or
a white temperature, and can be switched off.

Which slots a design uses depends on the effect: the Static options use Color 1,
Colors 1-2 or Colors 1-3, and Advanced uses every slot that is switched on.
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

# Drafts saved before 2026.12.5 have no version; they use the old effects.
DRAFT_VERSION = 2


def effect_options(led_count: int) -> list[tuple[str, str]]:
    """(key, label) for the Effect picker, in order."""
    options = [(e.key, e.label) for e in encoder.EFFECTS.get(led_count, [])]
    options.append((encoder.RAW_EFFECT, encoder.RAW_LABEL))
    return options


def default_draft(led_count: int) -> dict:
    return {
        "version": DRAFT_VERSION,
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
    if stored.get("version", 1) < DRAFT_VERSION:
        upgrade_draft(draft, led_count)
    if draft["effect"] != encoder.RAW_EFFECT and encoder.get_effect(led_count, draft["effect"]) is None:
        draft["effect"] = default_draft(led_count)["effect"]
    return draft


def upgrade_draft(draft: dict, led_count: int) -> dict:
    """Move a draft saved before 2026.12.5 onto the current effects.

    The value it produces does not change: switched-on colors move to the front
    in the same order (Static uses the first slots), and old animation or
    built-in effects become Advanced with their effect code.
    """
    if encoder.legacy_ignores_colors(draft["effect"]):
        for slot in draft["slots"]:
            slot["on"] = False
    on = [slot for slot in draft["slots"] if slot["on"]]
    key, header = encoder.upgrade_effect(draft["effect"], len(on))
    if key.startswith("static") and on:
        draft["slots"] = on + [slot for slot in draft["slots"] if not slot["on"]]
    draft["effect"] = key
    if header is not None:
        draft["header"] = header
    return draft


def upgrade_pattern(pattern: dict) -> dict:
    """A saved pattern from an older version, on the current effects (same value)."""
    key, header = encoder.upgrade_effect(pattern["effect"], len(pattern.get("colors", [])))
    if key == pattern["effect"]:
        return pattern
    upgraded = {**pattern, "effect": key}
    if encoder.legacy_ignores_colors(pattern["effect"]):
        upgraded["colors"] = []
    if header is not None:
        upgraded["header"] = header
    return upgraded


def slots_used(draft: dict, led_count: int) -> int | None:
    """How many leading slots the effect uses, or None when every switched-on slot counts."""
    effect = encoder.get_effect(led_count, draft["effect"])
    return effect.colors if effect else None


def snap_kelvin(kelvin: float) -> int:
    """The nearest white the string supports."""
    return min(WHITE_STOPS, key=lambda stop: abs(stop[0] - kelvin))[0]


def white_key(kelvin: int) -> str:
    return dict(WHITE_STOPS)[snap_kelvin(kelvin)]


def slot_token(slot: dict) -> str:
    if slot["kind"] == KIND_WHITE:
        return encoder.WHITE_PRESETS[white_key(slot["kelvin"])]
    return encoder.color_token([int(v) for v in slot["rgb"]])


def draft_colors(draft: dict, led_count: int) -> list[str]:
    """The colors the design sends: the effect's slots that are switched on."""
    used = slots_used(draft, led_count)
    slots = draft["slots"] if used is None else draft["slots"][:used]
    return [slot_token(slot) for slot in slots if slot["on"]]


def _names(numbers: list[int]) -> str:
    names = [f"Color {n}" for n in numbers]
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]


def problem(draft: dict, led_count: int) -> str | None:
    """Why the design can't be sent yet, in words for the device page, or None."""
    if draft["effect"] == encoder.RAW_EFFECT:
        header = (draft.get("header") or "").strip()
        if not header:
            return "Type an effect code in Effect code (advanced)."
        try:
            encoder.check_header(header)
        except encoder.EncodeError:
            return "The effect code must be 2 or 4 hex characters."
        return None
    used = slots_used(draft, led_count)
    if used is None:
        return "Pick an Effect."
    off = [i + 1 for i in range(used) if not draft["slots"][i]["on"]]
    if off:
        return f"Turn on {_names(off)}. This effect uses {_names(list(range(1, used + 1)))}."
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
    if draft["effect"] == encoder.RAW_EFFECT:
        pattern["header"] = draft.get("header", "").strip().lower()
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
        header=draft.get("header") or None,
    )


def pattern_to_draft(pattern: dict, led_count: int, current: dict | None = None) -> dict:
    """Load a saved pattern into the controls. Unused slots keep their last colors."""
    pattern = upgrade_pattern(pattern)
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


# The Tuya app's white presets, exactly as they appear in its scene list (same
# values on 12- and 24-LED strings). Every string starts with these patterns.
DEFAULT_PATTERNS: list[dict] = [
    {"name": "2700k", "effect": "static", "speed": 1000, "brightness": 100, "colors": ["94004a20"]},  # ff0003e803e80#94004a20
    {"name": "3000k", "effect": "static", "speed": 300, "brightness": 100, "colors": ["6b20652b"]},  # ff00012c03e80#6b20652b
    {"name": "4000k", "effect": "static", "speed": 300, "brightness": 100, "colors": ["42147036"]},  # ff00012c03e80#42147036
    {"name": "5000k", "effect": "static", "speed": 300, "brightness": 100, "colors": ["311e7d44"]},  # ff00012c03e80#311e7d44
]


def default_patterns(led_count: int) -> list[dict]:
    """The starting patterns for a string; none when its format is unknown (18 LEDs)."""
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
