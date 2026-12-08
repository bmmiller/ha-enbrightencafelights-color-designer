"""Enbrighten Cafe Lights Color Designer: build your own scenes for Tuya string lights."""

from __future__ import annotations

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import ATTR_ENTITY_ID, Platform
from homeassistant.core import HomeAssistant, ServiceCall, ServiceResponse, SupportsResponse
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import config_validation as cv, entity_registry as er
from homeassistant.helpers.typing import ConfigType

from . import encoder
from .const import (
    CONF_DP,
    CONF_LED_COUNT,
    CONF_PATTERNS,
    CONF_TUYA_DEVICE_ID,
    DOMAIN,
    P_BRIGHTNESS,
    P_COLORS,
    P_EFFECT,
    P_HEADER,
    P_NAME,
    P_SPEED,
)

PLATFORMS = [Platform.SELECT]
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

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


async def async_send_value(hass: HomeAssistant, entry: ConfigEntry, value: str) -> None:
    """Write a value to the string's scene datapoint through LocalTuya."""
    if not hass.services.has_service("localtuya", "set_dp"):
        raise HomeAssistantError("LocalTuya is not loaded, so the value cannot be sent")
    await hass.services.async_call(
        "localtuya",
        "set_dp",
        {"device_id": entry.data[CONF_TUYA_DEVICE_ID], "dp": int(entry.data[CONF_DP]), "value": value},
        blocking=True,
    )


def _entry_for_entity(hass: HomeAssistant, entity_id: str) -> ConfigEntry:
    ent = er.async_get(hass).async_get(entity_id)
    entry = hass.config_entries.async_get_entry(ent.config_entry_id) if ent and ent.config_entry_id else None
    if entry is None or entry.domain != DOMAIN:
        raise ServiceValidationError(f"{entity_id} is not a Enbrighten Cafe Lights Color Designer entity")
    return entry


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Register the services."""

    async def apply(call: ServiceCall) -> None:
        entry = _entry_for_entity(hass, call.data[ATTR_ENTITY_ID])
        brightness = call.data.get(P_BRIGHTNESS)
        try:
            value = encoder.encode_effect(
                entry.data[CONF_LED_COUNT],
                call.data[P_EFFECT],
                call.data[P_COLORS],
                speed=call.data.get(P_SPEED),
                brightness=None if brightness is None else brightness * 10,
                header=call.data.get(P_HEADER),
            )
        except encoder.EncodeError as err:
            raise ServiceValidationError(str(err)) from err
        await async_send_value(hass, entry, value)

    async def send_raw(call: ServiceCall) -> None:
        entry = _entry_for_entity(hass, call.data[ATTR_ENTITY_ID])
        led_count = entry.data[CONF_LED_COUNT]
        if led_count in encoder.SUPPORTED_LED_COUNTS:
            try:
                encoder.decode(call.data["value"], led_count)
            except (encoder.EncodeError, ValueError) as err:
                raise ServiceValidationError(f"Not a valid scene value: {err}") from err
        await async_send_value(hass, entry, call.data["value"].strip().lower())

    async def export_options(call: ServiceCall) -> ServiceResponse:
        entry = _entry_for_entity(hass, call.data[ATTR_ENTITY_ID])
        patterns = entry.options.get(CONF_PATTERNS, [])
        led_count = entry.data[CONF_LED_COUNT]
        return {
            "values": ";".join(pattern_to_value(p, led_count) for p in patterns),
            "names": ";".join(p[P_NAME] for p in patterns),
        }

    hass.services.async_register(DOMAIN, "apply", apply, schema=APPLY_SCHEMA)
    hass.services.async_register(DOMAIN, "send_raw", send_raw, schema=RAW_SCHEMA)
    hass.services.async_register(
        DOMAIN, "export_options", export_options, schema=EXPORT_SCHEMA, supports_response=SupportsResponse.ONLY
    )
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_reload_on_change))
    return True


async def _reload_on_change(hass: HomeAssistant, entry: ConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
