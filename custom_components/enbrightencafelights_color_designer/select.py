"""Effect picker and the saved-pattern picker."""

from __future__ import annotations

from homeassistant.components.select import SelectEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import encoder
from .const import P_NAME
from .entity import DesignerEntity

RAW_LABEL = "Advanced: use the effect code"


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    designer = entry.runtime_data
    async_add_entities([EffectSelect(designer), PatternSelect(designer)])


class EffectSelect(DesignerEntity, SelectEntity):
    """Which effect the design uses."""

    _attr_entity_category = EntityCategory.CONFIG
    _attr_icon = "mdi:animation-play"

    def __init__(self, designer) -> None:
        super().__init__(designer, "effect")
        effects = encoder.EFFECTS.get(designer.led_count, [])
        self._key_for = {e.label: e.key for e in effects}
        self._key_for[RAW_LABEL] = encoder.RAW_EFFECT
        self._label_for = {key: label for label, key in self._key_for.items()}
        self._attr_options = list(self._key_for)

    @property
    def current_option(self) -> str | None:
        return self._label_for.get(self.designer.draft["effect"])

    @property
    def extra_state_attributes(self) -> dict:
        effect = encoder.get_effect(self.designer.led_count, self.designer.draft["effect"])
        return {"takes_colors": effect.max_colors if effect else encoder.MAX_COLORS}

    async def async_select_option(self, option: str) -> None:
        self.designer.set_value("effect", self._key_for[option])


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
