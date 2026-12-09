"""Color 1-6: each slot uses Home Assistant's own color picker.

These are design controls, not real lights: switching one on or off only adds
or removes that color from the design. They are configuration entities, so
"turn off all lights" in an area or on a device does not touch them.

Every effect uses the colors that are switched on, in order (Color 1 first).
"""

from __future__ import annotations

from typing import Any

from homeassistant.components.light import (
    ATTR_COLOR_TEMP_KELVIN,
    ATTR_RGB_COLOR,
    ColorMode,
    LightEntity,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import design, encoder
from .entity import DesignerEntity


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    designer = entry.runtime_data
    async_add_entities(ColorSlot(designer, i) for i in range(encoder.MAX_COLORS))


class ColorSlot(DesignerEntity, LightEntity):
    _attr_entity_category = EntityCategory.CONFIG
    _attr_supported_color_modes = {ColorMode.RGB, ColorMode.COLOR_TEMP}
    _attr_min_color_temp_kelvin = design.MIN_KELVIN
    _attr_max_color_temp_kelvin = design.MAX_KELVIN
    _attr_icon = "mdi:palette"

    def __init__(self, designer, index: int) -> None:
        super().__init__(designer, f"color_{index + 1}")
        self._index = index

    @property
    def _slot(self) -> dict:
        return self.designer.draft["slots"][self._index]

    @property
    def is_on(self) -> bool:
        return bool(self._slot["on"])

    @property
    def brightness(self) -> int:
        return 255

    @property
    def color_mode(self) -> ColorMode:
        return ColorMode.COLOR_TEMP if self._slot["kind"] == design.KIND_WHITE else ColorMode.RGB

    @property
    def rgb_color(self) -> tuple[int, int, int]:
        return tuple(self._slot["rgb"])

    @property
    def color_temp_kelvin(self) -> int:
        return design.snap_kelvin(self._slot["kelvin"])

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {"string_color": encoder.describe_color(design.slot_token(self._slot))}

    async def async_turn_on(self, **kwargs: Any) -> None:
        changes: dict[str, Any] = {"on": True}
        if ATTR_RGB_COLOR in kwargs:
            changes.update(kind=design.KIND_RGB, rgb=[int(v) for v in kwargs[ATTR_RGB_COLOR]])
        elif ATTR_COLOR_TEMP_KELVIN in kwargs:
            changes.update(kind=design.KIND_WHITE, kelvin=design.snap_kelvin(kwargs[ATTR_COLOR_TEMP_KELVIN]))
        self.designer.set_slot(self._index, **changes)

    async def async_turn_off(self, **kwargs: Any) -> None:
        self.designer.set_slot(self._index, on=False)
