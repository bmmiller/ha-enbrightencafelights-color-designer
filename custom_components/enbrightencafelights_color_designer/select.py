"""Select entity that applies your saved patterns."""

from __future__ import annotations

from homeassistant.components.select import SelectEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.restore_state import RestoreEntity

from . import async_send_value, encoder, pattern_to_value
from .const import CONF_LED_COUNT, CONF_PATTERNS, CONF_SOURCE_ENTITY, P_COLORS, P_NAME


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    async_add_entities([PatternSelect(hass, entry)])


class PatternSelect(SelectEntity, RestoreEntity):
    """Pick one of your own patterns and send it to the string."""

    _attr_has_entity_name = True
    _attr_translation_key = "pattern"
    _attr_icon = "mdi:string-lights"

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self._entry = entry
        self._led_count: int = entry.data[CONF_LED_COUNT]
        self._patterns: dict[str, dict] = {p[P_NAME]: p for p in entry.options.get(CONF_PATTERNS, [])}
        self._attr_unique_id = f"{entry.entry_id}_pattern"
        self._attr_options = list(self._patterns)
        self._attr_current_option = None
        self._attr_device_info = _device_info(hass, entry)

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        last = await self.async_get_last_state()
        if last and last.state in self._patterns:
            self._attr_current_option = last.state

    @property
    def extra_state_attributes(self) -> dict:
        attrs: dict = {"led_count": self._led_count}
        pattern = self._patterns.get(self._attr_current_option or "")
        if pattern:
            attrs["value"] = pattern_to_value(pattern, self._led_count)
            attrs["colors"] = [encoder.describe_color(c) for c in pattern.get(P_COLORS, [])]
        return attrs

    async def async_select_option(self, option: str) -> None:
        await async_send_value(self.hass, self._entry, pattern_to_value(self._patterns[option], self._led_count))
        self._attr_current_option = option
        self.async_write_ha_state()


def _device_info(hass: HomeAssistant, entry: ConfigEntry) -> DeviceInfo | None:
    """Show the entity on the same device page as the LocalTuya string."""
    ent = er.async_get(hass).async_get(entry.data[CONF_SOURCE_ENTITY])
    if not ent or not ent.device_id:
        return None
    device = dr.async_get(hass).async_get(ent.device_id)
    if not device or not device.identifiers:
        return None
    return DeviceInfo(identifiers=device.identifiers)
