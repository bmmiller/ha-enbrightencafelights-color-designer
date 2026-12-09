"""Shared state behind the device-page controls."""

from __future__ import annotations

from collections.abc import Callable
import copy

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers.storage import Store

from . import design, encoder, patterns as shared
from .const import CONF_DP, CONF_LED_COUNT, CONF_PATTERNS, CONF_TUYA_DEVICE_ID, DOMAIN, P_NAME

STORAGE_VERSION = 1


class Designer:
    """The draft being designed, the saved patterns, and sending to the lights."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.hass = hass
        self.entry = entry
        self.led_count: int = entry.data[CONF_LED_COUNT]
        self.draft: dict = design.default_draft(self.led_count)
        self.active_pattern: str | None = None
        # The saved pattern loaded into the controls, which Save pattern updates.
        self.editing: str | None = None
        self._store: Store = Store(hass, STORAGE_VERSION, f"{DOMAIN}.{entry.entry_id}")
        self._listeners: list[Callable[[], None]] = []

    async def async_load(self) -> None:
        stored = await self._store.async_load() or {}
        self.draft = design.merge_stored(stored.get("draft"), self.led_count)
        self.active_pattern = stored.get("active_pattern")
        self.editing = stored.get("editing")

    # --- listeners -------------------------------------------------------

    @callback
    def add_listener(self, update: Callable[[], None]) -> CALLBACK_TYPE:
        self._listeners.append(update)
        return lambda: self._listeners.remove(update)

    @callback
    def notify(self) -> None:
        for update in list(self._listeners):
            update()
        self._store.async_delay_save(self._data_to_save, 1)

    def _data_to_save(self) -> dict:
        return {"draft": self.draft, "active_pattern": self.active_pattern, "editing": self.editing}

    async def async_flush(self) -> None:
        """Write the draft now (on unload), so a reload can't lose a pending save."""
        await self._store.async_save(self._data_to_save())

    # --- editing the draft -----------------------------------------------

    @callback
    def set_value(self, key: str, value) -> None:
        self.draft[key] = value
        self.notify()

    @callback
    def set_effect(self, key: str) -> None:
        """Pick an effect. The colors stay as they are: their toggles decide which are used."""
        self.draft["effect"] = key
        self.notify()

    @callback
    def set_slot(self, index: int, **changes) -> None:
        self.draft["slots"][index].update(changes)
        self.notify()

    # --- the built string ------------------------------------------------

    def value(self) -> tuple[str | None, str | None]:
        """(value, None) when the draft is valid, else (None, reason)."""
        try:
            return design.build_value(self.draft, self.led_count), None
        except encoder.EncodeError as err:
            return None, str(err)

    # --- saved patterns --------------------------------------------------

    @property
    def patterns(self) -> list[dict]:
        return list(self.entry.options.get(CONF_PATTERNS, []))

    def pattern(self, name: str) -> dict | None:
        return next((p for p in self.patterns if p[P_NAME] == name), None)

    def pattern_for_value(self, value: str | None) -> str | None:
        """The saved pattern that produces this value, if any."""
        if not value:
            return None
        for pattern in self.patterns:
            try:
                if design.pattern_value(pattern, self.led_count) == value:
                    return pattern[P_NAME]
            except encoder.EncodeError:
                continue
        return None

    async def async_preview(self) -> None:
        value, problem = self.value()
        if value is None:
            raise ServiceValidationError(f"The design isn't complete: {problem}")
        await self.async_send(value)

    def _checked_pattern(self) -> dict:
        """The controls as a pattern, or an error saying what's missing."""
        problem = design.check_name(self.draft["name"])
        if problem is None:
            problem = self.value()[1]
        if problem:
            raise ServiceValidationError(problem)
        return design.draft_to_pattern(self.draft, self.led_count)

    def _store_patterns(self, patterns: list[dict], name: str | None) -> None:
        self.active_pattern = self.editing = name
        # Shared with every string with as many LEDs. Each one's update
        # listener calls notify(), which refreshes its pattern list.
        shared.set_patterns(self.hass, self.led_count, patterns)

    async def async_save(self) -> None:
        """Save the controls into the pattern being edited, renaming it if Pattern name changed.

        With no pattern loaded (or the loaded one deleted meanwhile), saves under
        Pattern name: a new pattern, or the one that already has that name.
        """
        pattern = self._checked_pattern()
        name = pattern[P_NAME]
        names = [p[P_NAME] for p in self.patterns]
        target = self.editing if self.editing in names else (name if name in names else None)
        if target is not None and name != target and name in names:
            raise ServiceValidationError(
                f"There is already a pattern named {name}. Type another name, "
                "or press Save as new pattern to keep both."
            )
        patterns = self.patterns
        if target is not None and not design.can_edit(patterns[names.index(target)], self.led_count):
            raise ServiceValidationError(
                f"{target} can't be changed here: the controls can't show it exactly. "
                "Type a new name and press Save as new pattern instead."
            )
        if target is None:
            patterns.append(pattern)
        else:  # keep its place in the list
            patterns[names.index(target)] = pattern
        self._store_patterns(patterns, name)

    async def async_save_as_new(self) -> None:
        """Save the controls as a new pattern under Pattern name; the original stays."""
        pattern = self._checked_pattern()
        name = pattern[P_NAME]
        if self.pattern(name) is not None:
            raise ServiceValidationError(
                f"There is already a pattern named {name}. Type a new name in Pattern name for the copy."
            )
        self._store_patterns([*self.patterns, pattern], name)

    async def async_delete(self) -> None:
        """Delete the saved pattern named in Pattern name."""
        name = self.draft["name"].strip()
        if not name:
            raise ServiceValidationError("Type the name of the pattern to delete in Pattern name.")
        if self.pattern(name) is None:
            raise ServiceValidationError(f"There is no saved pattern named {name}.")
        patterns = [p for p in self.patterns if p[P_NAME] != name]
        if self.active_pattern == name:
            self.active_pattern = None
        if self.editing == name:
            self.editing = None
        # Shared with every string with as many LEDs. Each one's update
        # listener calls notify(), which refreshes its pattern list.
        shared.set_patterns(self.hass, self.led_count, patterns)

    async def async_apply(self, name: str) -> None:
        """Send a saved pattern and load it into the controls for editing.

        A pattern the controls can't show exactly (an effect code, or an unknown
        color code) only fills in its name, so it can still be deleted.
        """
        pattern = self.pattern(name)
        if pattern is None:
            raise ServiceValidationError(f"No pattern named {name}")
        try:
            value = design.pattern_value(pattern, self.led_count)
        except encoder.EncodeError as err:
            raise ServiceValidationError(f"Pattern {name} can't be sent: {err}") from err
        await self.async_send(value)
        if not design.can_edit(pattern, self.led_count):
            # Save pattern must not overwrite it with controls that don't show it.
            self.draft["name"] = pattern[P_NAME]
            self.editing = None
        else:
            self.draft = design.pattern_to_draft(pattern, self.led_count, self.draft)
            self.editing = name
        self.active_pattern = name
        self.notify()

    @callback
    def options_updated(self) -> None:
        if self.active_pattern and self.pattern(self.active_pattern) is None:
            self.active_pattern = None
        if self.editing and self.pattern(self.editing) is None:
            self.editing = None  # deleted or renamed elsewhere
        self.notify()

    # --- talking to the string -------------------------------------------

    async def async_send(self, value: str) -> None:
        if not self.hass.services.has_service("localtuya", "set_dp"):
            raise HomeAssistantError("LocalTuya is not loaded, so the value cannot be sent")
        await self.hass.services.async_call(
            "localtuya",
            "set_dp",
            {
                "device_id": self.entry.data[CONF_TUYA_DEVICE_ID],
                "dp": int(self.entry.data[CONF_DP]),
                "value": value,
            },
            blocking=True,
        )

    def snapshot(self) -> dict:
        return copy.deepcopy(self.draft)
