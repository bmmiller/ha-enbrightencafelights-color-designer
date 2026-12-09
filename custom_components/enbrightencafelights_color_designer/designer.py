"""Shared state behind the device-page controls."""

from __future__ import annotations

from collections.abc import Callable
import copy

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers.storage import Store

from . import design, encoder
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
        self._store: Store = Store(hass, STORAGE_VERSION, f"{DOMAIN}.{entry.entry_id}")
        self._listeners: list[Callable[[], None]] = []

    async def async_load(self) -> None:
        stored = await self._store.async_load() or {}
        self.draft = design.merge_stored(stored.get("draft"), self.led_count)
        self.active_pattern = stored.get("active_pattern")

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
        return {"draft": self.draft, "active_pattern": self.active_pattern}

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

    async def async_save(self) -> None:
        problem = design.check_name(self.draft["name"])
        if problem is None:
            problem = self.value()[1]
        if problem:
            raise ServiceValidationError(problem)
        pattern = design.draft_to_pattern(self.draft, self.led_count)
        patterns = [p for p in self.patterns if p[P_NAME] != pattern[P_NAME]]
        existing = [p[P_NAME] for p in self.patterns]
        if pattern[P_NAME] in existing:  # keep its place in the list
            patterns.insert(existing.index(pattern[P_NAME]), pattern)
        else:
            patterns.append(pattern)
        self.active_pattern = pattern[P_NAME]
        # The update listener calls notify(), which refreshes the pattern list.
        self.hass.config_entries.async_update_entry(
            self.entry, options={**self.entry.options, CONF_PATTERNS: patterns}
        )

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
        # The update listener calls notify(), which refreshes the pattern list.
        self.hass.config_entries.async_update_entry(
            self.entry, options={**self.entry.options, CONF_PATTERNS: patterns}
        )

    async def async_apply(self, name: str) -> None:
        """Send a saved pattern and load it into the controls for editing.

        A pattern that sends an effect code can't be shown in the controls; only
        its name is filled in, so it can still be deleted.
        """
        pattern = self.pattern(name)
        if pattern is None:
            raise ServiceValidationError(f"No pattern named {name}")
        try:
            value = design.pattern_value(pattern, self.led_count)
        except encoder.EncodeError as err:
            raise ServiceValidationError(f"Pattern {name} can't be sent: {err}") from err
        await self.async_send(value)
        if design.is_effect_code(pattern, self.led_count):
            self.draft["name"] = pattern[P_NAME]
        else:
            self.draft = design.pattern_to_draft(pattern, self.led_count, self.draft)
        self.active_pattern = name
        self.notify()

    @callback
    def options_updated(self) -> None:
        if self.active_pattern and self.pattern(self.active_pattern) is None:
            self.active_pattern = None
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
