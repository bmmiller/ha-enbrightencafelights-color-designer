"""Base class for the device-page controls."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity import Entity

from .const import CONF_SOURCE_ENTITY, DOMAIN
from .designer import Designer


class DesignerEntity(Entity):
    """Shares the designer's state and refreshes when it changes."""

    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, designer: Designer, key: str) -> None:
        self.designer = designer
        entry = designer.entry
        self._attr_translation_key = key
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        self._attr_device_info = _device_info(designer, entry)

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(self.designer.add_listener(self.async_write_ha_state))


def _device_info(designer: Designer, entry: ConfigEntry) -> DeviceInfo:
    info = DeviceInfo(
        identifiers={(DOMAIN, entry.entry_id)},
        name=entry.title,
        manufacturer="Enbrighten Cafe Lights Color Designer",
        model=f"{designer.led_count}-LED string",
    )
    ent = er.async_get(designer.hass).async_get(entry.data[CONF_SOURCE_ENTITY])
    device = dr.async_get(designer.hass).async_get(ent.device_id) if ent and ent.device_id else None
    if device and device.identifiers:
        info["via_device"] = next(iter(device.identifiers))
    return info
