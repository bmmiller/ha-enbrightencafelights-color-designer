"""Setup and pattern-editing flows."""

from __future__ import annotations

import re
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.helpers.selector import (
    ColorRGBSelector,
    DeviceSelector,
    DeviceSelectorConfig,
    EntitySelector,
    EntitySelectorConfig,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
)

from . import connection, design, encoder, patterns as shared
from .const import (
    BACKEND_LOCALTUYA,
    BACKEND_TUYA_LOCAL,
    CONF_BACKEND,
    COLOR_NONE,
    COLOR_RGB,
    CONF_DEFAULTS_ADDED,
    CONF_DP,
    CONF_LED_COUNT,
    CONF_PATTERNS,
    CONF_PATTERNS_SHARED,
    CONF_SOURCE_ENTITY,
    CONF_TUYA_DEVICE_ID,
    CONF_TUYA_LOCAL_ENTITY,
    DEFAULT_DP,
    DOMAIN,
    P_BRIGHTNESS,
    P_COLORS,
    P_EFFECT,
    P_NAME,
    P_SPEED,
)

_LOCALTUYA_UID = re.compile(r"^local_(.+)_(\d+)$")
DEVICE = "device"

LED_COUNT_OPTIONS = [
    SelectOptionDict(value="24", label="24 LEDs"),
    SelectOptionDict(value="12", label="12 LEDs"),
]
BACKEND_OPTIONS = [
    SelectOptionDict(value=BACKEND_LOCALTUYA, label="LocalTuya"),
    SelectOptionDict(value=BACKEND_TUYA_LOCAL, label="tuya-local"),
]


def _led_count_selector() -> SelectSelector:
    return SelectSelector(SelectSelectorConfig(options=LED_COUNT_OPTIONS, mode=SelectSelectorMode.LIST))


def _localtuya_schema() -> dict:
    return {
        vol.Required(DEVICE): DeviceSelector(DeviceSelectorConfig(integration="localtuya")),
        vol.Required(CONF_DP, default=DEFAULT_DP): NumberSelector(
            NumberSelectorConfig(min=1, max=255, step=1, mode=NumberSelectorMode.BOX)
        ),
        vol.Optional(CONF_SOURCE_ENTITY): EntitySelector(
            EntitySelectorConfig(domain="select", integration="localtuya")
        ),
    }


def _tuya_local_schema() -> dict:
    return {
        vol.Required(CONF_TUYA_LOCAL_ENTITY): EntitySelector(
            EntitySelectorConfig(domain="text", integration="tuya_local")
        ),
    }


def _localtuya_id(hass: HomeAssistant, device_id: str, source_entity: str | None) -> str | None:
    """The Tuya device id of a LocalTuya device (its identifier is "local_<id>")."""
    device = dr.async_get(hass).async_get(device_id)
    for domain, identifier in device.identifiers if device else ():
        if domain == "localtuya" and identifier.startswith("local_"):
            return identifier.removeprefix("local_")
    ent = er.async_get(hass).async_get(source_entity) if source_entity else None
    match = _LOCALTUYA_UID.match(ent.unique_id) if ent and ent.platform == "localtuya" else None
    return match.group(1) if match else None


def _tuya_local_id(hass: HomeAssistant, entity_id: str) -> str | None:
    """The Tuya device id behind a tuya-local entity."""
    ent = er.async_get(hass).async_get(entity_id)
    if ent is None:
        return None
    device = dr.async_get(hass).async_get(ent.device_id) if ent.device_id else None
    for domain, identifier in device.identifiers if device else ():
        if domain == "tuya_local":
            return identifier
    entry = hass.config_entries.async_get_entry(ent.config_entry_id) if ent.config_entry_id else None
    return entry.data.get("device_id") if entry else None


def _localtuya_data(hass: HomeAssistant, form: dict) -> dict | None:
    """Connection data from the LocalTuya form, or None if the device id can't be read."""
    tuya_id = _localtuya_id(hass, form[DEVICE], form.get(CONF_SOURCE_ENTITY))
    if tuya_id is None:
        return None
    data = {CONF_BACKEND: BACKEND_LOCALTUYA, CONF_TUYA_DEVICE_ID: tuya_id, CONF_DP: int(form[CONF_DP])}
    if form.get(CONF_SOURCE_ENTITY):
        data[CONF_SOURCE_ENTITY] = form[CONF_SOURCE_ENTITY]
    return data


def _tuya_local_data(hass: HomeAssistant, form: dict, dp: int = DEFAULT_DP) -> dict | None:
    tuya_id = _tuya_local_id(hass, form[CONF_TUYA_LOCAL_ENTITY])
    if tuya_id is None:
        return None
    return {CONF_BACKEND: BACKEND_TUYA_LOCAL, CONF_TUYA_LOCAL_ENTITY: form[CONF_TUYA_LOCAL_ENTITY],
            CONF_TUYA_DEVICE_ID: tuya_id, CONF_DP: dp}


def _device_name(hass: HomeAssistant, device_id: str | None, fallback: str) -> str:
    device = dr.async_get(hass).async_get(device_id) if device_id else None
    return (device.name_by_user or device.name or fallback) if device else fallback


class TuyaStringDesignerConfigFlow(ConfigFlow, domain=DOMAIN):
    """Link the designer to one string light, through LocalTuya or tuya-local."""

    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return self.async_show_menu(step_id="user", menu_options=[BACKEND_LOCALTUYA, BACKEND_TUYA_LOCAL])

    async def async_step_localtuya(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            data = _localtuya_data(self.hass, user_input)
            if data is None:
                errors[DEVICE] = "no_tuya_id"
            else:
                name = _device_name(self.hass, user_input[DEVICE], data[CONF_TUYA_DEVICE_ID])
                return await self._async_finish(data, int(user_input[CONF_LED_COUNT]), name)
        schema = vol.Schema({**_localtuya_schema(), vol.Required(CONF_LED_COUNT, default="24"): _led_count_selector()})
        return self.async_show_form(
            step_id="localtuya", data_schema=self.add_suggested_values_to_schema(schema, user_input or {}), errors=errors
        )

    async def async_step_tuya_local(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            data = _tuya_local_data(self.hass, user_input)
            if data is None:
                errors[CONF_TUYA_LOCAL_ENTITY] = "no_tuya_id"
            else:
                ent = er.async_get(self.hass).async_get(user_input[CONF_TUYA_LOCAL_ENTITY])
                name = _device_name(self.hass, ent.device_id if ent else None, data[CONF_TUYA_DEVICE_ID])
                return await self._async_finish(data, int(user_input[CONF_LED_COUNT]), name)
        schema = vol.Schema({**_tuya_local_schema(), vol.Required(CONF_LED_COUNT, default="24"): _led_count_selector()})
        return self.async_show_form(
            step_id="tuya_local", data_schema=self.add_suggested_values_to_schema(schema, user_input or {}), errors=errors
        )

    async def _async_finish(self, data: dict, led_count: int, name: str) -> ConfigFlowResult:
        # Same id whichever integration is used, so a string can't be added twice.
        await self.async_set_unique_id(f"{data[CONF_TUYA_DEVICE_ID]}_{data[CONF_DP]}")
        self._abort_if_unique_id_configured()
        patterns = shared.patterns_for_new_string(self.hass, led_count)
        return self.async_create_entry(
            title=f"{name} Color Designer",
            data={**data, CONF_LED_COUNT: led_count},
            options={CONF_PATTERNS: patterns, CONF_DEFAULTS_ADDED: True, CONF_PATTERNS_SHARED: True},
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return TuyaStringDesignerOptionsFlow()


class TuyaStringDesignerOptionsFlow(OptionsFlow):
    """Add, edit and delete patterns."""

    def __init__(self) -> None:
        self._editing: str | None = None  # name of the pattern being edited
        self._copy_of: str | None = None  # name of the pattern being duplicated

    @property
    def _patterns(self) -> list[dict]:
        return list(self.config_entry.options.get(CONF_PATTERNS, []))

    @property
    def _led_count(self) -> int:
        return self.config_entry.data[CONF_LED_COUNT]

    def _save(self, patterns: list[dict]) -> ConfigFlowResult:
        """Save to every string with as many LEDs (patterns are shared), then finish."""
        shared.set_patterns(self.hass, self._led_count, patterns)
        return self.async_create_entry(data={**self.config_entry.options, CONF_PATTERNS: patterns})

    @property
    def _editable(self) -> list[str]:
        """Patterns the dialog can show exactly. The others can only be deleted."""
        return [p[P_NAME] for p in self._patterns if design.can_edit(p, self._led_count)]

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        menu = ["add_pattern"]
        if self._editable:
            menu += ["edit_pattern", "duplicate_pattern"]
        if self._patterns:
            menu.append("delete_pattern")
        menu.append("connection")
        return self.async_show_menu(step_id="init", menu_options=menu)

    # --- which integration talks to the string ---------------------------

    async def async_step_connection(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            if user_input[CONF_BACKEND] == BACKEND_TUYA_LOCAL:
                return await self.async_step_connection_tuya_local()
            return await self.async_step_connection_localtuya()
        schema = vol.Schema(
            {vol.Required(CONF_BACKEND): SelectSelector(
                SelectSelectorConfig(options=BACKEND_OPTIONS, mode=SelectSelectorMode.LIST)
            )}
        )
        current = connection.backend(self.config_entry.data)
        return self.async_show_form(
            step_id="connection",
            data_schema=self.add_suggested_values_to_schema(schema, {CONF_BACKEND: current}),
            description_placeholders={"current": connection.LABELS[current]},
        )

    async def async_step_connection_localtuya(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            data = _localtuya_data(self.hass, user_input)
            if data is None:
                errors[DEVICE] = "no_tuya_id"
            elif not self._same_string(data):
                errors[DEVICE] = "other_device"
            else:
                return self._switch(data, drop=() if CONF_SOURCE_ENTITY in data else (CONF_SOURCE_ENTITY,))
        current = self.config_entry.data
        suggested: dict[str, Any] = {CONF_DP: current.get(CONF_DP, DEFAULT_DP)}
        device = connection.linked_device(self.hass, {**current, CONF_BACKEND: BACKEND_LOCALTUYA})
        if device is not None:
            suggested[DEVICE] = device.id
        if current.get(CONF_SOURCE_ENTITY):
            suggested[CONF_SOURCE_ENTITY] = current[CONF_SOURCE_ENTITY]
        return self.async_show_form(
            step_id="connection_localtuya",
            data_schema=self.add_suggested_values_to_schema(vol.Schema(_localtuya_schema()), user_input or suggested),
            errors=errors,
        )

    async def async_step_connection_tuya_local(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            data = _tuya_local_data(self.hass, user_input, int(self.config_entry.data.get(CONF_DP, DEFAULT_DP)))
            if data is None:
                errors[CONF_TUYA_LOCAL_ENTITY] = "no_tuya_id"
            elif not self._same_string(data):
                errors[CONF_TUYA_LOCAL_ENTITY] = "other_device"
            else:
                return self._switch(data)
        suggested = {}
        if self.config_entry.data.get(CONF_TUYA_LOCAL_ENTITY):
            suggested[CONF_TUYA_LOCAL_ENTITY] = self.config_entry.data[CONF_TUYA_LOCAL_ENTITY]
        return self.async_show_form(
            step_id="connection_tuya_local",
            data_schema=self.add_suggested_values_to_schema(vol.Schema(_tuya_local_schema()), user_input or suggested),
            errors=errors,
        )

    def _same_string(self, data: dict) -> bool:
        """Switching connection must keep the same lights (and so the same patterns and draft)."""
        return data[CONF_TUYA_DEVICE_ID] == self.config_entry.data.get(CONF_TUYA_DEVICE_ID)

    def _switch(self, changes: dict, drop: tuple[str, ...] = ()) -> ConfigFlowResult:
        """Use the new connection: keep the other one's settings, reload the string."""
        data = {**self.config_entry.data, **changes}
        for key in drop:
            data.pop(key, None)
        self.hass.config_entries.async_update_entry(self.config_entry, data=data)
        self.hass.config_entries.async_schedule_reload(self.config_entry.entry_id)
        return self.async_create_entry(data=dict(self.config_entry.options))

    async def async_step_add_pattern(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        self._editing = self._copy_of = None
        return await self.async_step_pattern()

    async def async_step_duplicate_pattern(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Start a new pattern from a copy of an existing one."""
        if user_input is not None:
            self._editing, self._copy_of = None, user_input[P_NAME]
            return await self.async_step_pattern()
        return self.async_show_form(
            step_id="duplicate_pattern",
            data_schema=vol.Schema(
                {vol.Required(P_NAME): SelectSelector(SelectSelectorConfig(options=self._editable))}
            ),
        )

    async def async_step_edit_pattern(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            self._editing, self._copy_of = user_input[P_NAME], None
            return await self.async_step_pattern()
        return self.async_show_form(
            step_id="edit_pattern",
            data_schema=vol.Schema(
                {vol.Required(P_NAME): SelectSelector(SelectSelectorConfig(options=self._editable))}
            ),
        )

    async def async_step_delete_pattern(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        names = [p[P_NAME] for p in self._patterns]
        if user_input is not None:
            drop = set(user_input[P_NAME])
            return self._save([p for p in self._patterns if p[P_NAME] not in drop])
        return self.async_show_form(
            step_id="delete_pattern",
            data_schema=vol.Schema(
                {vol.Required(P_NAME): SelectSelector(SelectSelectorConfig(options=names, multiple=True))}
            ),
        )

    async def async_step_pattern(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        # Read the list fresh: another string may have changed it meanwhile.
        patterns = self._patterns
        names = [p[P_NAME] for p in patterns]
        index = names.index(self._editing) if self._editing in names else None
        current = patterns[index] if index is not None else None
        if current is None and self._copy_of in names:
            current = {**patterns[names.index(self._copy_of)], P_NAME: design.copy_name(self._copy_of, names)}
        errors: dict[str, str] = {}

        if user_input is not None:
            pattern, error_field, error = _pattern_from_form(user_input, self._led_count)
            other_names = {name for i, name in enumerate(names) if i != index}
            if error is None and pattern[P_NAME] in other_names:
                error_field, error = P_NAME, "name_taken"
            if error is None:
                if index is None:
                    patterns.append(pattern)
                else:
                    patterns[index] = pattern
                return self._save(patterns)
            errors[error_field] = error

        defaults = _form_defaults(user_input, current, self._led_count)
        return self.async_show_form(
            step_id="pattern",
            data_schema=self.add_suggested_values_to_schema(_pattern_schema(self._led_count), defaults),
            errors=errors,
        )


def _color_type_selector() -> SelectSelector:
    options = [SelectOptionDict(value=COLOR_NONE, label="(not used)"), SelectOptionDict(value=COLOR_RGB, label="Color (pick below)")]
    options += [SelectOptionDict(value=k, label=v) for k, v in encoder.WHITE_LABELS.items()]
    return SelectSelector(SelectSelectorConfig(options=options, mode=SelectSelectorMode.DROPDOWN))


def _pattern_schema(led_count: int) -> vol.Schema:
    effects = [SelectOptionDict(value=key, label=label) for key, label in design.effect_options(led_count)]
    fields: dict = {
        vol.Required(P_NAME): TextSelector(),
        vol.Required(P_EFFECT): SelectSelector(SelectSelectorConfig(options=effects, mode=SelectSelectorMode.DROPDOWN)),
    }
    for i in range(1, encoder.MAX_COLORS + 1):
        fields[vol.Required(f"color_{i}_type")] = _color_type_selector()
        fields[vol.Optional(f"color_{i}_rgb")] = ColorRGBSelector()
    fields[vol.Required(P_SPEED)] = NumberSelector(
        NumberSelectorConfig(min=encoder.MIN_SPEED, max=encoder.MAX_SPEED, step=10, mode=NumberSelectorMode.BOX)
    )
    fields[vol.Required(P_BRIGHTNESS)] = NumberSelector(
        NumberSelectorConfig(min=1, max=100, step=1, unit_of_measurement="%", mode=NumberSelectorMode.SLIDER)
    )
    return vol.Schema(fields)


def _form_defaults(user_input: dict | None, pattern: dict | None, led_count: int) -> dict:
    """Values to pre-fill: what was typed, else the pattern being edited, else sensible defaults."""
    if user_input is not None:
        return user_input
    first_effect = design.default_draft(led_count)["effect"]
    defaults: dict[str, Any] = {P_EFFECT: first_effect, P_SPEED: 500, P_BRIGHTNESS: 100}
    for i, slot in enumerate(design.default_draft(led_count)["slots"], start=1):
        defaults[f"color_{i}_type"] = "2700k" if i == 1 else COLOR_NONE
        defaults[f"color_{i}_rgb"] = list(slot["rgb"])
    if pattern is None:
        return defaults
    pattern = design.upgrade_pattern(pattern, led_count)
    defaults.update({k: pattern[k] for k in (P_NAME, P_EFFECT, P_SPEED, P_BRIGHTNESS) if k in pattern})
    defaults[P_SPEED] = design.clamp_speed(defaults[P_SPEED])
    whites = {v: k for k, v in encoder.WHITE_PRESETS.items()}
    for i, token in enumerate(pattern.get(P_COLORS, []), start=1):
        if token in whites:
            defaults[f"color_{i}_type"] = whites[token]
        else:
            defaults[f"color_{i}_type"] = COLOR_RGB
            defaults[f"color_{i}_rgb"] = [int(token[j : j + 2], 16) for j in (2, 4, 6)]
    for i in range(len(pattern.get(P_COLORS, [])) + 1, encoder.MAX_COLORS + 1):
        defaults[f"color_{i}_type"] = COLOR_NONE
    return defaults


def _pattern_from_form(form: dict, led_count: int) -> tuple[dict, str, str | None]:
    """Validate the form. Returns (pattern, field_with_error, error_key)."""
    colors: list[str] = []
    for i in range(1, encoder.MAX_COLORS + 1):
        kind = form.get(f"color_{i}_type", COLOR_NONE)
        if kind == COLOR_NONE:
            continue
        if kind == COLOR_RGB:
            rgb = form.get(f"color_{i}_rgb")
            if not rgb:
                return {}, f"color_{i}_rgb", "pick_color"
            colors.append(encoder.color_token([int(v) for v in rgb]))
        else:
            colors.append(encoder.WHITE_PRESETS[kind])

    effect_key = form[P_EFFECT]
    pattern = {
        P_NAME: form[P_NAME].strip(),
        P_EFFECT: effect_key,
        P_SPEED: int(form[P_SPEED]),
        P_BRIGHTNESS: int(form[P_BRIGHTNESS]),
        P_COLORS: colors,
    }
    if not pattern[P_NAME]:
        return pattern, P_NAME, "name_required"
    if ";" in pattern[P_NAME]:
        return pattern, P_NAME, "no_semicolon"

    if encoder.get_effect(led_count, effect_key) is None:
        return pattern, P_EFFECT, "bad_effect"
    if not colors:
        return pattern, "color_1_type", "need_color"
    return pattern, "", None
