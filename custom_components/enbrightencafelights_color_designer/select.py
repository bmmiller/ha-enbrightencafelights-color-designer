"""Effect picker and the saved-pattern picker."""

from __future__ import annotations

from homeassistant.components.select import SelectEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import design
from .const import P_NAME
from .entity import DesignerEntity


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    designer = entry.runtime_data
    async_add_entities([EffectSelect(designer), PatternSelect(designer)])


class EffectSelect(DesignerEntity, SelectEntity):
    """Which effect the design uses; it decides which of Color 1-3 are used."""

    _attr_entity_category = EntityCategory.CONFIG
    _attr_icon = "mdi:animation-play"

    def __init__(self, designer) -> None:
        super().__init__(designer, "effect")
        self._label_for = dict(design.effect_options(designer.led_count))
        self._key_for = {label: key for key, label in self._label_for.items()}
        self._attr_options = list(self._key_for)

    @property
    def current_option(self) -> str | None:
        return self._label_for.get(self.designer.draft["effect"])

    @property
    def extra_state_attributes(self) -> dict:
        used = design.slots_used(self.designer.draft, self.designer.led_count)
        return {"colors_used": f"Color 1-{used}" if used and used > 1 else "Color 1" if used else "every color switched on"}

    async def async_select_option(self, option: str) -> None:
        self.designer.set_effect(self._key_for[option])


class PatternSelect(DesignerEntity, SelectEntity):
    """Pick a saved pattern: sends it to the lights and loads it into the controls."""

    _attr_icon = "mdi:string-lights"

    def __init__(self, designer) -> None:
        super().__init__(designer, "pattern")

    @property
    def options(self) -> list[str]:
        return [p[P_NAME] for p in self.designer.patterns]

    @property
    def current_option(self) -> str | None:
        name = self.designer.active_pattern
        return name if name in self.options else None

    async def async_select_option(self, option: str) -> None:
        await self.designer.async_apply(option)
