"""Talking to the string through LocalTuya or tuya-local.

LocalTuya: values are sent with its localtuya.set_dp action. Current value is
read from its scene select's raw_state attribute, if one is configured.

tuya-local: the string's Scene value text entity (datapoint 106) is read for
Current value and set with text.set_value to send.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from homeassistant.const import STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr, entity_registry as er

from .const import (
    BACKEND_LOCALTUYA,
    BACKEND_TUYA_LOCAL,
    CONF_BACKEND,
    CONF_DP,
    CONF_SOURCE_ENTITY,
    CONF_TUYA_DEVICE_ID,
    CONF_TUYA_LOCAL_ENTITY,
)

# LocalTuya puts a select's datapoint value in this attribute.
RAW_STATE = "raw_state"
LABELS = {BACKEND_LOCALTUYA: "LocalTuya", BACKEND_TUYA_LOCAL: "tuya-local"}


def backend(data: Mapping[str, Any]) -> str:
    return data.get(CONF_BACKEND, BACKEND_LOCALTUYA)


def watched_entity(data: Mapping[str, Any]) -> str | None:
    """The entity whose state carries the string's current value, if any."""
    if backend(data) == BACKEND_TUYA_LOCAL:
        return data.get(CONF_TUYA_LOCAL_ENTITY)
    return data.get(CONF_SOURCE_ENTITY) or None


def reported_value(hass: HomeAssistant, data: Mapping[str, Any]) -> str | None:
    """The value the string reports right now, lowercased, or None if unknown."""
    entity_id = watched_entity(data)
    state = hass.states.get(entity_id) if entity_id else None
    if state is None:
        return None
    if backend(data) == BACKEND_TUYA_LOCAL:
        raw = None if state.state in (STATE_UNAVAILABLE, STATE_UNKNOWN) else state.state
    else:
        raw = state.attributes.get(RAW_STATE)
    return str(raw).strip().lower() if raw not in (None, "") else None


async def async_send(hass: HomeAssistant, data: Mapping[str, Any], value: str) -> None:
    if backend(data) == BACKEND_TUYA_LOCAL:
        entity_id = data[CONF_TUYA_LOCAL_ENTITY]
        state = hass.states.get(entity_id)
        if state is None or state.state == STATE_UNAVAILABLE:
            raise HomeAssistantError(f"{entity_id} (tuya-local) is not available, so the value cannot be sent")
        await hass.services.async_call("text", "set_value", {"entity_id": entity_id, "value": value}, blocking=True)
        return
    if not hass.services.has_service("localtuya", "set_dp"):
        raise HomeAssistantError("LocalTuya is not loaded, so the value cannot be sent")
    await hass.services.async_call(
        "localtuya",
        "set_dp",
        {"device_id": data[CONF_TUYA_DEVICE_ID], "dp": int(data[CONF_DP]), "value": value},
        blocking=True,
    )


def linked_device(hass: HomeAssistant, data: Mapping[str, Any]) -> dr.DeviceEntry | None:
    """The real light's device, to show the designer as connected via it."""
    dev_reg = dr.async_get(hass)
    entity_id = watched_entity(data)
    ent = er.async_get(hass).async_get(entity_id) if entity_id else None
    if ent and ent.device_id:
        return dev_reg.async_get(ent.device_id)
    if backend(data) == BACKEND_LOCALTUYA and data.get(CONF_TUYA_DEVICE_ID):
        identifier = ("localtuya", f"local_{data[CONF_TUYA_DEVICE_ID]}")
        return next((d for d in dev_reg.devices.values() if identifier in d.identifiers), None)
    return None
