"""Preview the design on the lights, save it as a pattern, or delete a saved one."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .entity import DesignerEntity


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    designer = entry.runtime_data
    async_add_entities([PreviewButton(designer), SaveButton(designer), DeleteButton(designer)])


class PreviewButton(DesignerEntity, ButtonEntity):
    _attr_icon = "mdi:eye-outline"

    def __init__(self, designer) -> None:
        super().__init__(designer, "preview")

    async def async_press(self) -> None:
        await self.designer.async_preview()


class SaveButton(DesignerEntity, ButtonEntity):
    _attr_icon = "mdi:content-save"

    def __init__(self, designer) -> None:
        super().__init__(designer, "save")

    async def async_press(self) -> None:
        await self.designer.async_save()


class DeleteButton(DesignerEntity, ButtonEntity):
    """Deletes the saved pattern whose name is in Pattern name."""

    _attr_entity_category = EntityCategory.CONFIG
    _attr_icon = "mdi:delete-outline"

    def __init__(self, designer) -> None:
        super().__init__(designer, "delete")

    async def async_press(self) -> None:
        await self.designer.async_delete()
