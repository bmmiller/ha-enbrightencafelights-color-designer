"""Generated value (what Preview would send) and Current value (what the string reports)."""

from __future__ import annotations

from datetime import timedelta

from homeassistant.components.sensor import SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import Event, EventStateChangedData, HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.event import async_track_state_change_event, async_track_time_interval

from . import connection, design, encoder
from .entity import DesignerEntity

REFRESH_INTERVAL = timedelta(seconds=60)


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    designer = entry.runtime_data
    async_add_entities([GeneratedValue(designer), CurrentValue(designer)])


class GeneratedValue(DesignerEntity, SensorEntity):
    """The value Preview on lights (or Save pattern) would use for the current design."""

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
            "colors": [encoder.describe_color(t) for t in design.draft_colors(draft, self.designer.led_count)],
            "led_count": self.designer.led_count,
        }


class CurrentValue(DesignerEntity, SensorEntity):
    """The value the string reports right now, through LocalTuya or tuya-local.

    Updates as soon as the entity carrying it changes, and is read again every 60 seconds.
    """

    _attr_icon = "mdi:string-lights"

    def __init__(self, designer) -> None:
        super().__init__(designer, "current_value")
        self._source = connection.watched_entity(designer.entry.data)

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        if self._source:
            self.async_on_remove(
                async_track_state_change_event(self.hass, [self._source], self._source_changed)
            )
        self.async_on_remove(async_track_time_interval(self.hass, self._refresh, REFRESH_INTERVAL))

    @callback
    def _source_changed(self, event: Event[EventStateChangedData]) -> None:
        self.async_write_ha_state()

    @callback
    def _refresh(self, _now) -> None:
        self.async_write_ha_state()

    def _raw(self) -> str | None:
        return connection.reported_value(self.hass, self.designer.entry.data)

    @property
    def native_value(self) -> str | None:
        return self._raw()

    @property
    def extra_state_attributes(self) -> dict:
        current = self._raw()
        generated = self.designer.value()[0]
        return {
            "connection": connection.LABELS[connection.backend(self.designer.entry.data)],
            "source_entity": self._source,
            "matches_generated_value": current is not None and current == generated,
            "saved_pattern": self.designer.pattern_for_value(current),
        }
