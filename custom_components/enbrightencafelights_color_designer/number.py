"""Speed and brightness sliders for the design."""

from __future__ import annotations

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import PERCENTAGE, EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import encoder
from .entity import DesignerEntity


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    designer = entry.runtime_data
    async_add_entities([DraftNumber(designer, "speed", encoder.MIN_SPEED, encoder.MAX_SPEED, 10, None, "mdi:speedometer"),
                        DraftNumber(designer, "brightness", 1, 100, 1, PERCENTAGE, "mdi:brightness-6")])


class DraftNumber(DesignerEntity, NumberEntity):
    _attr_entity_category = EntityCategory.CONFIG
    _attr_mode = NumberMode.SLIDER

    def __init__(self, designer, key: str, low: int, high: int, step: int, unit: str | None, icon: str) -> None:
        super().__init__(designer, key)
        self._key = key
        self._attr_native_min_value = low
        self._attr_native_max_value = high
        self._attr_native_step = step
        self._attr_native_unit_of_measurement = unit
        self._attr_icon = icon

    @property
    def native_value(self) -> float:
        return self.designer.draft[self._key]

    async def async_set_native_value(self, value: float) -> None:
        self.designer.set_value(self._key, int(value))
