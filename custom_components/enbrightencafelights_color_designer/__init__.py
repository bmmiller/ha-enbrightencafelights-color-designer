"""Enbrighten Cafe Lights Color Designer: design your own scenes for Tuya cafe string lights."""

from __future__ import annotations

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import ATTR_ENTITY_ID, Platform
from homeassistant.core import HomeAssistant, ServiceCall, ServiceResponse, SupportsResponse
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv, entity_registry as er
from homeassistant.helpers.typing import ConfigType

from . import encoder
from .const import (
    CONF_LED_COUNT,
    DOMAIN,
    P_BRIGHTNESS,
    P_COLORS,
    P_EFFECT,
    P_HEADER,
    P_NAME,
    P_SPEED,
)
from .designer import Designer

PLATFORMS = [
    Platform.BUTTON,
    Platform.LIGHT,
    Platform.NUMBER,
    Platform.SELECT,
    Platform.SENSOR,
    Platform.TEXT,
]
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

type DesignerConfigEntry = ConfigEntry[Designer]

_COLOR = vol.Any(cv.string, vol.All(vol.Length(min=3, max=3), [vol.All(vol.Coerce(int), vol.Range(0, 255))]))

APPLY_SCHEMA = vol.Schema(
    {
        vol.Required(ATTR_ENTITY_ID): cv.entity_id,
        vol.Required(P_EFFECT): cv.string,
        vol.Optional(P_COLORS, default=[]): vol.All(cv.ensure_list, [_COLOR]),
        vol.Optional(P_SPEED): vol.All(vol.Coerce(int), vol.Range(0, 0xFFFF)),
        vol.Optional(P_BRIGHTNESS): vol.All(vol.Coerce(int), vol.Range(1, 100)),
        vol.Optional(P_HEADER): cv.string,
    }
)
RAW_SCHEMA = vol.Schema({vol.Required(ATTR_ENTITY_ID): cv.entity_id, vol.Required("value"): cv.string})
EXPORT_SCHEMA = vol.Schema({vol.Required(ATTR_ENTITY_ID): cv.entity_id})


def pattern_to_value(pattern: dict, led_count: int) -> str:
    """Turn a stored pattern into the string the light expects."""
    return encoder.encode_effect(
        led_count,
        pattern[P_EFFECT],
        pattern.get(P_COLORS, []),
        speed=int(pattern[P_SPEED]),
        brightness=int(pattern[P_BRIGHTNESS]) * 10,
        header=pattern.get(P_HEADER),
    )


def _designer_for_entity(hass: HomeAssistant, entity_id: str) -> Designer:
    ent = er.async_get(hass).async_get(entity_id)
    entry = hass.config_entries.async_get_entry(ent.config_entry_id) if ent and ent.config_entry_id else None
    if entry is None or entry.domain != DOMAIN or not hasattr(entry, "runtime_data"):
        raise ServiceValidationError(f"{entity_id} is not an Enbrighten Cafe Lights Color Designer entity")
    return entry.runtime_data


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Register the services."""

    async def apply(call: ServiceCall) -> None:
        designer = _designer_for_entity(hass, call.data[ATTR_ENTITY_ID])
        brightness = call.data.get(P_BRIGHTNESS)
        try:
            value = encoder.encode_effect(
                designer.led_count,
                call.data[P_EFFECT],
                call.data[P_COLORS],
                speed=call.data.get(P_SPEED),
                brightness=None if brightness is None else brightness * 10,
                header=call.data.get(P_HEADER),
            )
        except encoder.EncodeError as err:
            raise ServiceValidationError(str(err)) from err
        await designer.async_send(value)

    async def send_raw(call: ServiceCall) -> None:
        designer = _designer_for_entity(hass, call.data[ATTR_ENTITY_ID])
        if designer.led_count in encoder.SUPPORTED_LED_COUNTS:
            try:
                encoder.decode(call.data["value"], designer.led_count)
            except (encoder.EncodeError, ValueError) as err:
                raise ServiceValidationError(f"Not a valid scene value: {err}") from err
        await designer.async_send(call.data["value"].strip().lower())

    async def export_options(call: ServiceCall) -> ServiceResponse:
        designer = _designer_for_entity(hass, call.data[ATTR_ENTITY_ID])
        patterns = designer.patterns
        return {
            "values": ";".join(pattern_to_value(p, designer.led_count) for p in patterns),
            "names": ";".join(p[P_NAME] for p in patterns),
        }

    hass.services.async_register(DOMAIN, "apply", apply, schema=APPLY_SCHEMA)
    hass.services.async_register(DOMAIN, "send_raw", send_raw, schema=RAW_SCHEMA)
    hass.services.async_register(
        DOMAIN, "export_options", export_options, schema=EXPORT_SCHEMA, supports_response=SupportsResponse.ONLY
    )
    return True


async def async_setup_entry(hass: HomeAssistant, entry: DesignerConfigEntry) -> bool:
    designer = Designer(hass, entry)
    await designer.async_load()
    entry.runtime_data = designer
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_options_updated))
    return True


async def _options_updated(hass: HomeAssistant, entry: DesignerConfigEntry) -> None:
    """Patterns changed (saved from the device page or the Configure dialog)."""
    entry.runtime_data.options_updated()


async def async_unload_entry(hass: HomeAssistant, entry: DesignerConfigEntry) -> bool:
    await entry.runtime_data.async_flush()
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_remove_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Delete the saved draft when the string is removed."""
    from homeassistant.helpers.storage import Store  # noqa: PLC0415

    await Store(hass, 1, f"{DOMAIN}.{entry.entry_id}").async_remove()
