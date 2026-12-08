"""Shows the string the current design produces."""

from __future__ import annotations

from homeassistant.components.sensor import SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import design, encoder
from .entity import DesignerEntity


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    async_add_entities([GeneratedValue(entry.runtime_data)])


class GeneratedValue(DesignerEntity, SensorEntity):
    _attr_icon = "mdi:code-string"

    def __init__(self, designer) -> None:
        super().__init__(designer, "generated_value")

    @property
    def native_value(self) -> str:
        value, problem = self.designer.value()
        return value if value is not None else f"Not ready: {problem}"

    @property
    def extra_state_attributes(self) -> dict:
        draft = self.designer.draft
        return {
            "valid": self.designer.value()[0] is not None,
            "colors": [encoder.describe_color(t) for t in design.draft_colors(draft)],
            "led_count": self.designer.led_count,
        }
