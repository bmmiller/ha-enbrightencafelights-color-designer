"""Saved patterns are shared by every string with the same number of LEDs.

Each string's config entry keeps a copy of the shared list in its options, so
the Configure dialog and the device page work as before. Every change is
written to all strings with the same LED count at once.
"""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from . import design
from .const import CONF_DEFAULTS_ADDED, CONF_LED_COUNT, CONF_PATTERNS, CONF_PATTERNS_SHARED, DOMAIN


def group(hass: HomeAssistant, led_count: int) -> list[ConfigEntry]:
    """Every string with this many LEDs, in the order they were added."""
    return [e for e in hass.config_entries.async_entries(DOMAIN) if e.data.get(CONF_LED_COUNT) == led_count]


def set_patterns(hass: HomeAssistant, led_count: int, patterns: list[dict]) -> None:
    """Give every string with this many LEDs this pattern list."""
    for entry in group(hass, led_count):
        if entry.options.get(CONF_PATTERNS) != patterns or not entry.options.get(CONF_PATTERNS_SHARED):
            hass.config_entries.async_update_entry(
                entry,
                options={**entry.options, CONF_PATTERNS: list(patterns), CONF_DEFAULTS_ADDED: True,
                         CONF_PATTERNS_SHARED: True},
            )


def patterns_for_new_string(hass: HomeAssistant, led_count: int) -> list[dict]:
    """A new string starts with its group's list, or the default whites if it is the first."""
    existing = group(hass, led_count)
    if existing:
        first = next((e for e in existing if e.options.get(CONF_PATTERNS_SHARED)), existing[0])
        return list(first.options.get(CONF_PATTERNS, []))
    return design.default_patterns(led_count)


def share_existing(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Merge the lists strings kept on their own before patterns were shared (once).

    Strings already sharing come first. Nothing is lost: a pattern another
    string has under the same name but with different settings is kept as
    "Name (string name)".
    """
    led_count = entry.data[CONF_LED_COUNT]
    strings = group(hass, led_count)
    if all(e.options.get(CONF_PATTERNS_SHARED) for e in strings):
        return
    strings.sort(key=lambda e: not e.options.get(CONF_PATTERNS_SHARED))
    lists = []
    for string in strings:
        own = [design.upgrade_pattern(p, led_count) for p in string.options.get(CONF_PATTERNS, [])]
        if not string.options.get(CONF_DEFAULTS_ADDED):
            own = design.add_default_patterns(own, led_count)
        lists.append((string.title.removesuffix(" Color Designer"), own))
    set_patterns(hass, led_count, design.merge_pattern_lists(lists))


def copy_to_group(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """One string's list changed on its own (not through set_patterns): share it."""
    if entry.options.get(CONF_PATTERNS_SHARED):
        set_patterns(hass, entry.data[CONF_LED_COUNT], entry.options.get(CONF_PATTERNS, []))
