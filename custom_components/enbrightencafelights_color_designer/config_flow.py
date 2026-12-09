"""Setup and pattern-editing flows."""

from __future__ import annotations

import re
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.core import callback
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.helpers.selector import (
    ColorRGBSelector,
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

from . import design, encoder, patterns as shared
from .const import (
    COLOR_NONE,
    COLOR_RGB,
    CONF_DEFAULTS_ADDED,
    CONF_DP,
    CONF_LED_COUNT,
    CONF_PATTERNS,
    CONF_PATTERNS_SHARED,
    CONF_SOURCE_ENTITY,
    CONF_TUYA_DEVICE_ID,
    DOMAIN,
    P_BRIGHTNESS,
    P_COLORS,
    P_EFFECT,
    P_NAME,
    P_SPEED,
)

_LOCALTUYA_UID = re.compile(r"^local_(.+)_(\d+)$")

LED_COUNT_OPTIONS = [
    SelectOptionDict(value="24", label="24 LEDs"),
    SelectOptionDict(value="12", label="12 LEDs"),
]


def _led_count_selector() -> SelectSelector:
    return SelectSelector(SelectSelectorConfig(options=LED_COUNT_OPTIONS, mode=SelectSelectorMode.LIST))


class TuyaStringDesignerConfigFlow(ConfigFlow, domain=DOMAIN):
    """Link the designer to one LocalTuya string light."""

    VERSION = 1

    def __init__(self) -> None:
        self._data: dict[str, Any] = {}

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            entity_id = user_input[CONF_SOURCE_ENTITY]
            self._data = {
                CONF_SOURCE_ENTITY: entity_id,
                CONF_LED_COUNT: int(user_input[CONF_LED_COUNT]),
            }
            ent = er.async_get(self.hass).async_get(entity_id)
            match = _LOCALTUYA_UID.match(ent.unique_id) if ent and ent.platform == "localtuya" else None
            if match is None:
                return await self.async_step_manual()
            return await self._async_finish(match.group(1), int(match.group(2)))

        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_SOURCE_ENTITY): EntitySelector(
                        EntitySelectorConfig(domain="select", integration="localtuya")
                    ),
                    vol.Required(CONF_LED_COUNT, default="24"): _led_count_selector(),
                }
            ),
        )

    async def async_step_manual(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Ask for the Tuya device id and datapoint when they can't be read."""
        if user_input is not None:
            return await self._async_finish(user_input[CONF_TUYA_DEVICE_ID].strip(), int(user_input[CONF_DP]))
        return self.async_show_form(
            step_id="manual",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_TUYA_DEVICE_ID): TextSelector(),
                    vol.Required(CONF_DP): NumberSelector(
                        NumberSelectorConfig(min=1, max=255, step=1, mode=NumberSelectorMode.BOX)
                    ),
                }
            ),
        )

    async def _async_finish(self, device_id: str, dp: int) -> ConfigFlowResult:
        await self.async_set_unique_id(f"{device_id}_{dp}")
        self._abort_if_unique_id_configured()
        self._data[CONF_TUYA_DEVICE_ID] = device_id
        self._data[CONF_DP] = dp
        patterns = shared.patterns_for_new_string(self.hass, self._data[CONF_LED_COUNT])
        return self.async_create_entry(
            title=f"{self._source_name()} Color Designer",
            data=self._data,
            options={CONF_PATTERNS: patterns, CONF_DEFAULTS_ADDED: True, CONF_PATTERNS_SHARED: True},
        )

    def _source_name(self) -> str:
        """The LocalTuya device's name, falling back to the entity's."""
        entity_id = self._data[CONF_SOURCE_ENTITY]
        ent = er.async_get(self.hass).async_get(entity_id)
        if ent and ent.device_id:
            device = dr.async_get(self.hass).async_get(ent.device_id)
            if device:
                return device.name_by_user or device.name or entity_id
        state = self.hass.states.get(entity_id)
        return state.name if state else entity_id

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
        return self.async_show_menu(step_id="init", menu_options=menu)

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
