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
        pattern = design.draft_to_pattern(self.draft)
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

    async def async_apply(self, name: str) -> None:
        """Send a saved pattern and load it into the controls for editing."""
        pattern = self.pattern(name)
        if pattern is None:
            raise ServiceValidationError(f"No pattern named {name}")
        value = design.build_value(design.pattern_to_draft(pattern, self.led_count), self.led_count)
        await self.async_send(value)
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
