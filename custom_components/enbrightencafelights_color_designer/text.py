"""Pattern name."""

from __future__ import annotations

from homeassistant.components.text import TextEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .entity import DesignerEntity


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    designer = entry.runtime_data
    async_add_entities([PatternName(designer)])


class PatternName(DesignerEntity, TextEntity):
    _attr_entity_category = EntityCategory.CONFIG
    _attr_icon = "mdi:rename"
    _attr_native_max = 60

    def __init__(self, designer) -> None:
        super().__init__(designer, "pattern_name")

    @property
    def native_value(self) -> str:
        return self.designer.draft["name"]

    async def async_set_value(self, value: str) -> None:
        self.designer.set_value("name", value)
