"""Enbrighten Cafe Lights Color Designer: design your own scenes for Tuya cafe string lights."""

from __future__ import annotations

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import ATTR_ENTITY_ID, Platform
from homeassistant.core import HomeAssistant, ServiceCall, ServiceResponse, SupportsResponse
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import (
    config_validation as cv,
    device_registry as dr,
    entity_registry as er,
)
from homeassistant.helpers.typing import ConfigType

from . import design, encoder
from .const import (
    CONF_LED_COUNT,
    CONF_DEFAULTS_ADDED,
    CONF_PATTERNS,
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
    pattern = design.upgrade_pattern(pattern)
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
        colors = call.data[P_COLORS]
        # Effect names from before 2026.12.5 still work and send the same value.
        speed = call.data.get(P_SPEED)
        brightness = None if brightness is None else brightness * 10
        effect, legacy_header = encoder.upgrade_effect(call.data[P_EFFECT], len(colors))
        if legacy_header is not None:
            _, default_speed, default_brightness = encoder.LEGACY_EFFECTS[call.data[P_EFFECT]]
            speed = default_speed if speed is None else speed
            brightness = default_brightness if brightness is None else brightness
            if encoder.legacy_ignores_colors(call.data[P_EFFECT]):
                colors = []
        try:
            value = encoder.encode_effect(
                designer.led_count,
                effect,
                colors,
                speed=speed,
                brightness=brightness,
                header=call.data.get(P_HEADER) or legacy_header,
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
    _upgrade_patterns(hass, entry)
    _add_default_patterns(hass, entry)
    _enable_effect_code(hass, entry)
    designer = Designer(hass, entry)
    await designer.async_load()
    entry.runtime_data = designer
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_options_updated))
    _remove_stale_devices(hass, entry)
    return True


def _upgrade_patterns(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Move patterns saved before 2026.12.5 onto the current effects (same values)."""
    patterns = entry.options.get(CONF_PATTERNS, [])
    upgraded = [design.upgrade_pattern(p) for p in patterns]
    if upgraded != patterns:
        hass.config_entries.async_update_entry(entry, options={**entry.options, CONF_PATTERNS: upgraded})


def _add_default_patterns(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Give strings set up before 2026.12.6 the default white patterns, once."""
    if entry.options.get(CONF_DEFAULTS_ADDED):
        return
    patterns = design.add_default_patterns(entry.options.get(CONF_PATTERNS, []), entry.data[CONF_LED_COUNT])
    hass.config_entries.async_update_entry(
        entry, options={**entry.options, CONF_PATTERNS: patterns, CONF_DEFAULTS_ADDED: True}
    )


def _enable_effect_code(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Effect code used to be disabled by default; it is now needed for Advanced."""
    ent_reg = er.async_get(hass)
    entity_id = ent_reg.async_get_entity_id("text", DOMAIN, f"{entry.entry_id}_effect_code")
    if entity_id is None:
        return
    entity = ent_reg.async_get(entity_id)
    if entity is not None and entity.disabled_by is er.RegistryEntryDisabler.INTEGRATION:
        ent_reg.async_update_entity(entity_id, disabled_by=None)


def _is_own_device(entry: ConfigEntry, device: dr.DeviceEntry) -> bool:
    return (DOMAIN, entry.entry_id) in device.identifiers


def _remove_stale_devices(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Remove devices an earlier version left under this entry.

    Version 2026.12.1 put its entity on the LocalTuya light's device. Home
    Assistant 2026.10 and later split such shared devices in two, leaving this
    integration an empty copy of the light (same name and area, no entities).
    The LocalTuya light itself is never touched.
    """
    dev_reg = dr.async_get(hass)
    ent_reg = er.async_get(hass)
    for device in dr.async_entries_for_config_entry(dev_reg, entry.entry_id):
        if _is_own_device(entry, device):
            continue
        if er.async_entries_for_device(ent_reg, device.id, include_disabled_entities=True):
            continue  # still in use; leave it alone
        if hasattr(device, "config_entry_id"):
            # One integration per device: this copy is ours alone.
            dev_reg.async_remove_device(device.id)
        elif len(device.config_entries) > 1:
            # Older Home Assistant: the device is shared, so only unlink from it.
            dev_reg.async_update_device(device.id, remove_config_entry_id=entry.entry_id)
        else:
            dev_reg.async_remove_device(device.id)


async def async_remove_config_entry_device(
    hass: HomeAssistant, entry: ConfigEntry, device: dr.DeviceEntry
) -> bool:
    """Allow deleting any device of this entry except the designer itself."""
    return not _is_own_device(entry, device)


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
