"""Design a pattern from the device-page controls in a real Home Assistant instance.

Run from the repo root:  python -m pytest tests/ha
"""

from __future__ import annotations

from pytest_homeassistant_custom_component.common import MockConfigEntry, async_mock_service

from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er

DOMAIN = "enbrightencafelights_color_designer"


async def _setup(hass: HomeAssistant, led_count: int = 24) -> tuple[MockConfigEntry, dict[str, str], list]:
    calls = async_mock_service(hass, "localtuya", "set_dp")
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Patio Kitchen Color Designer",
        data={"source_entity": "select.patio_kitchen_scene", "tuya_device_id": "abc123", "dp": 25, "led_count": led_count},
        options={"patterns": []},
        unique_id="abc123_25",
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    ids = {
        e.unique_id.removeprefix(f"{entry.entry_id}_"): e.entity_id
        for e in er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id)
    }
    return entry, ids, calls


async def _call(hass, domain, service, data):
    await hass.services.async_call(domain, service, data, blocking=True)
    await hass.async_block_till_done()


STATIC = "Static (solid, colors spread along the string)"
STATIC_2 = "Static (2 colors, alternating along the string)"
STATIC_3 = "Static (3 colors, alternating along the string)"
ADVANCED = "Advanced: use the effect code"


async def test_all_controls_exist(hass: HomeAssistant) -> None:
    _, ids, _ = await _setup(hass)
    assert set(ids) == {
        "color_1", "color_2", "color_3", "effect", "pattern", "speed", "brightness",
        "pattern_name", "effect_code", "preview", "save", "delete", "generated_value", "current_value",
    }
    ent_reg = er.async_get(hass)
    assert all(not ent_reg.async_get(e).disabled for e in ids.values())
    assert hass.states.get(ids["effect"]).attributes["options"] == [STATIC, STATIC_2, STATIC_3, ADVANCED]
    assert hass.states.get(ids["effect"]).state == STATIC
    # Default design is a static 2700K white; Static uses Color 1 only.
    assert hass.states.get(ids["generated_value"]).state == "ff0001f403e80#94004a20"
    assert hass.states.get(ids["color_1"]).state == "on"
    assert hass.states.get(ids["color_2"]).state == "unavailable"
    assert hass.states.get(ids["color_3"]).state == "unavailable"
    assert hass.states.get(ids["effect_code"]).state == "unavailable"
    assert ent_reg.async_get(ids["delete"]).entity_category == "config"


async def test_effect_decides_which_colors_are_used(hass: HomeAssistant) -> None:
    _, ids, _ = await _setup(hass)
    await _call(hass, "light", "turn_on", {"entity_id": ids["color_1"], "rgb_color": [0, 0, 255]})

    await _call(hass, "select", "select_option", {"entity_id": ids["effect"], "option": STATIC_2})
    assert hass.states.get(ids["color_2"]).state == "on"  # switched on for you
    assert hass.states.get(ids["color_3"]).state == "unavailable"
    await _call(hass, "light", "turn_on", {"entity_id": ids["color_2"], "rgb_color": [255, 70, 0]})
    assert hass.states.get(ids["generated_value"]).state == "ff0001f403e81#000000ff#00ff4600"

    await _call(hass, "select", "select_option", {"entity_id": ids["effect"], "option": STATIC_3})
    assert hass.states.get(ids["color_3"]).state == "on"
    await _call(hass, "light", "turn_on", {"entity_id": ids["color_3"], "color_temp_kelvin": 2700})
    assert hass.states.get(ids["generated_value"]).state == "ff0001f403e82#000000ff#00ff4600#94004a20"

    # Back to solid: only Color 1 is sent, the others keep their colors.
    await _call(hass, "select", "select_option", {"entity_id": ids["effect"], "option": STATIC})
    assert hass.states.get(ids["generated_value"]).state == "ff0001f403e80#000000ff"
    assert hass.states.get(ids["color_2"]).state == "unavailable"

    # Turning off a color the effect uses makes the design incomplete.
    await _call(hass, "select", "select_option", {"entity_id": ids["effect"], "option": STATIC_2})
    await _call(hass, "light", "turn_off", {"entity_id": ids["color_2"]})
    assert hass.states.get(ids["generated_value"]).state == (
        "Not ready: Turn on Color 2. This effect uses Color 1 and Color 2."
    )


async def test_advanced_uses_effect_code(hass: HomeAssistant) -> None:
    _, ids, calls = await _setup(hass)
    await _call(hass, "select", "select_option", {"entity_id": ids["effect"], "option": ADVANCED})
    assert hass.states.get(ids["effect_code"]).state == ""
    assert hass.states.get(ids["color_2"]).state == "off"  # available, not used until switched on
    assert hass.states.get(ids["generated_value"]).state == (
        "Not ready: Type an effect code in Effect code (advanced)."
    )
    await _call(hass, "text", "set_value", {"entity_id": ids["effect_code"], "value": "2F00"})
    await _call(hass, "light", "turn_on", {"entity_id": ids["color_1"], "rgb_color": [0, 0, 255]})
    await _call(hass, "light", "turn_on", {"entity_id": ids["color_3"], "rgb_color": [255, 70, 0]})
    assert hass.states.get(ids["generated_value"]).state == "2f0001f403e81#000000ff#00ff4600"
    await _call(hass, "button", "press", {"entity_id": ids["preview"]})
    assert calls[-1].data == {"device_id": "abc123", "dp": 25, "value": "2f0001f403e81#000000ff#00ff4600"}


async def test_design_preview_save_reapply_and_delete(hass: HomeAssistant) -> None:
    entry, ids, calls = await _setup(hass)

    await _call(hass, "light", "turn_on", {"entity_id": ids["color_1"], "rgb_color": [0, 0, 255]})
    await _call(hass, "select", "select_option", {"entity_id": ids["effect"], "option": STATIC_2})
    await _call(hass, "light", "turn_on", {"entity_id": ids["color_2"], "rgb_color": [255, 70, 0]})
    await _call(hass, "button", "press", {"entity_id": ids["preview"]})
    assert calls[-1].data == {"device_id": "abc123", "dp": 25, "value": "ff0001f403e81#000000ff#00ff4600"}

    await _call(hass, "text", "set_value", {"entity_id": ids["pattern_name"], "value": "Bears"})
    await _call(hass, "button", "press", {"entity_id": ids["save"]})
    await _call(hass, "text", "set_value", {"entity_id": ids["pattern_name"], "value": "Warm"})
    await _call(hass, "select", "select_option", {"entity_id": ids["effect"], "option": STATIC})
    await _call(hass, "light", "turn_on", {"entity_id": ids["color_1"], "color_temp_kelvin": 2700})
    await _call(hass, "button", "press", {"entity_id": ids["save"]})
    assert [p["name"] for p in entry.options["patterns"]] == ["Bears", "Warm"]
    assert hass.states.get(ids["pattern"]).attributes["options"] == ["Bears", "Warm"]
    assert hass.states.get(ids["pattern"]).state == "Warm"

    # Pick a saved pattern: it is sent and loaded back into the controls, name included.
    await _call(hass, "select", "select_option", {"entity_id": ids["pattern"], "option": "Bears"})
    assert calls[-1].data["value"] == "ff0001f403e81#000000ff#00ff4600"
    assert hass.states.get(ids["effect"]).state == STATIC_2
    assert hass.states.get(ids["pattern_name"]).state == "Bears"
    assert hass.states.get(ids["generated_value"]).state == "ff0001f403e81#000000ff#00ff4600"

    # Delete it from the Configuration section.
    await _call(hass, "button", "press", {"entity_id": ids["delete"]})
    assert [p["name"] for p in entry.options["patterns"]] == ["Warm"]
    assert hass.states.get(ids["pattern"]).attributes["options"] == ["Warm"]
    assert hass.states.get(ids["pattern"]).state == "unknown"

    for name, message in (("Bears", "no saved pattern named Bears"), ("", "Type the name of the pattern")):
        await _call(hass, "text", "set_value", {"entity_id": ids["pattern_name"], "value": name})
        try:
            await _call(hass, "button", "press", {"entity_id": ids["delete"]})
        except Exception as err:  # ServiceValidationError
            assert message in str(err), str(err)
        else:
            raise AssertionError("delete should refuse")
    assert [p["name"] for p in entry.options["patterns"]] == ["Warm"]


async def test_current_value_follows_localtuya(hass: HomeAssistant) -> None:
    from datetime import timedelta

    from homeassistant.util import dt as dt_util
    from pytest_homeassistant_custom_component.common import async_fire_time_changed

    entry, ids, _ = await _setup(hass)
    assert hass.states.get(ids["current_value"]).state == "unknown"

    hass.states.async_set("select.patio_kitchen_scene", "unknown", {"raw_state": "130001F403E81#42147036#000000ff"})
    await hass.async_block_till_done()
    state = hass.states.get(ids["current_value"])
    assert state.state == "130001f403e81#42147036#000000ff"
    assert state.attributes["matches_generated_value"] is False
    assert state.attributes["saved_pattern"] is None

    # Save the default design (2700K) and have the string report it.
    await _call(hass, "text", "set_value", {"entity_id": ids["pattern_name"], "value": "Warm"})
    await _call(hass, "button", "press", {"entity_id": ids["save"]})
    hass.states.async_set("select.patio_kitchen_scene", "2700k", {"raw_state": "ff0001f403e80#94004a20"})
    await hass.async_block_till_done()
    state = hass.states.get(ids["current_value"])
    assert state.state == "ff0001f403e80#94004a20"
    assert state.attributes["matches_generated_value"] is True
    assert state.attributes["saved_pattern"] == "Warm"

    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=61))
    await hass.async_block_till_done()
    assert hass.states.get(ids["current_value"]).state == "ff0001f403e80#94004a20"


async def test_older_designs_and_patterns_are_upgraded(hass: HomeAssistant, hass_storage) -> None:
    """A 2026.12.4 install: old effects, old static pattern, Effect code disabled."""
    async_mock_service(hass, "localtuya", "set_dp")
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Patio Table Color Designer",
        data={"source_entity": "select.patio_table_scene", "tuya_device_id": "abc123", "dp": 25, "led_count": 24},
        options={"patterns": [
            {"name": "St Pat", "effect": "static", "speed": 100, "brightness": 100,
             "colors": ["0000ff00", "005cfd23", "6b20652b"]},
            {"name": "Mardi", "effect": "builtin_mardi_gras", "speed": 500, "brightness": 100, "colors": ["94004a20"]},
        ]},
        unique_id="abc123_25",
    )
    entry.add_to_hass(hass)
    hass_storage[f"{DOMAIN}.{entry.entry_id}"] = {
        "version": 1, "minor_version": 1, "key": f"{DOMAIN}.{entry.entry_id}",
        "data": {"draft": {"effect": "builtin_mardi_gras", "header": "", "speed": 500, "brightness": 100, "name": "",
                           "slots": [{"on": True, "kind": "white", "rgb": [255, 0, 0], "kelvin": 2700}]},
                 "active_pattern": None},
    }
    ent_reg = er.async_get(hass)
    code = ent_reg.async_get_or_create(
        "text", DOMAIN, f"{entry.entry_id}_effect_code", config_entry=entry,
        disabled_by=er.RegistryEntryDisabler.INTEGRATION,
    )
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    ids = {
        e.unique_id.removeprefix(f"{entry.entry_id}_"): e.entity_id
        for e in er.async_entries_for_config_entry(ent_reg, entry.entry_id)
    }

    assert ent_reg.async_get(code.entity_id).disabled_by is None
    assert [p["effect"] for p in entry.options["patterns"]] == ["static_3", "raw"]
    assert entry.options["patterns"][1]["header"] == "060c" and entry.options["patterns"][1]["colors"] == []
    # The draft was Mardi Gras with Color 1 on; it still sends what it sent before.
    assert hass.states.get(ids["effect"]).state == ADVANCED
    assert hass.states.get(ids["effect_code"]).state == "060c"
    assert hass.states.get(ids["generated_value"]).state == "060c01f403e8"

    # Enabling Effect code may make Home Assistant reload the entry ~30 s later; that is harmless.
    from datetime import timedelta

    from homeassistant.util import dt as dt_util
    from pytest_homeassistant_custom_component.common import async_fire_time_changed

    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=40))
    await hass.async_block_till_done()
    assert entry.state.value == "loaded"
    assert hass.states.get(ids["effect_code"]).state == "060c"
    assert hass.states.get(ids["generated_value"]).state == "060c01f403e8"


async def test_white_picker_and_brightness(hass: HomeAssistant) -> None:
    _, ids, _ = await _setup(hass)
    await _call(hass, "light", "turn_on", {"entity_id": ids["color_1"], "color_temp_kelvin": 3100})
    await _call(hass, "number", "set_value", {"entity_id": ids["brightness"], "value": 50})
    state = hass.states.get(ids["color_1"])
    assert state.attributes["color_temp_kelvin"] == 3000
    assert hass.states.get(ids["generated_value"]).state == "ff0001f401f40#6b20652b"


async def test_area_light_off_does_not_touch_design(hass: HomeAssistant) -> None:
    _, ids, _ = await _setup(hass)
    device_id = er.async_get(hass).async_get(ids["color_1"]).device_id
    await _call(hass, "light", "turn_off", {"device_id": device_id})
    assert hass.states.get(ids["color_1"]).state == "on"


async def test_incomplete_design_is_reported(hass: HomeAssistant) -> None:
    _, ids, calls = await _setup(hass)
    await _call(hass, "light", "turn_off", {"entity_id": ids["color_1"]})
    assert hass.states.get(ids["generated_value"]).state.startswith("Not ready")
    try:
        await _call(hass, "button", "press", {"entity_id": ids["preview"]})
    except Exception as err:  # ServiceValidationError
        assert "isn't complete" in str(err)
    else:
        raise AssertionError("preview should refuse an incomplete design")
    assert calls == []


async def test_design_survives_reload(hass: HomeAssistant) -> None:
    entry, ids, _ = await _setup(hass)
    await _call(hass, "light", "turn_on", {"entity_id": ids["color_1"], "rgb_color": [10, 20, 30]})
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert hass.states.get(ids["color_1"]).attributes["rgb_color"] == (10, 20, 30)


async def test_12_led_effects(hass: HomeAssistant) -> None:
    _, ids, _ = await _setup(hass, led_count=12)
    assert hass.states.get(ids["effect"]).attributes["options"] == [STATIC, STATIC_2, STATIC_3, ADVANCED]


async def test_brand_icon_is_found(hass: HomeAssistant) -> None:
    from homeassistant.loader import async_get_custom_components

    integration = (await async_get_custom_components(hass))[DOMAIN]
    assert integration.has_branding


async def test_leftover_devices_are_cleaned_up(hass: HomeAssistant) -> None:
    """Devices that 2026.12.1 left linked to the entry are let go at startup."""
    from homeassistant.helpers import device_registry as dr

    async_mock_service(hass, "localtuya", "set_dp")
    tuya = MockConfigEntry(domain="localtuya", title="LocalTuya")
    tuya.add_to_hass(hass)
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Patio Table Color Designer",
        data={"source_entity": "select.patio_table_scene", "tuya_device_id": "abc123", "dp": 25, "led_count": 24},
        options={"patterns": []},
        unique_id="abc123_25",
    )
    entry.add_to_hass(hass)
    dev_reg, ent_reg = dr.async_get(hass), er.async_get(hass)

    # The LocalTuya light, with one of its entities.
    light = dev_reg.async_get_or_create(
        config_entry_id=tuya.entry_id, identifiers={("localtuya", "local_abc123")}, name="Patio Table"
    )
    tuya_select = ent_reg.async_get_or_create(
        "select", "localtuya", "local_abc123_25", config_entry=tuya, device_id=light.id,
        suggested_object_id="patio_table_scene",
    )
    assert tuya_select.entity_id == "select.patio_table_scene"
    # The copy of the light that Home Assistant's split left under this entry, with
    # the old select on it, and an empty one.
    orphan = dev_reg.async_get_or_create(
        config_entry_id=entry.entry_id, identifiers={("localtuya", "split_abc123")}, name="Patio Table"
    )
    empty = dev_reg.async_get_or_create(
        config_entry_id=entry.entry_id, identifiers={("localtuya", "split_other")}, name="Patio Table"
    )
    old_select = ent_reg.async_get_or_create(
        "select", DOMAIN, f"{entry.entry_id}_pattern", config_entry=entry, device_id=orphan.id
    )

    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    own = dev_reg.async_get_device_by_identifier((DOMAIN, entry.entry_id), entry.entry_id)
    assert own is not None
    assert own.via_device_id == light.id
    assert ent_reg.async_get(old_select.entity_id).device_id == own.id
    assert dev_reg.async_get(orphan.id) is None
    assert dev_reg.async_get(empty.id) is None
    assert dev_reg.async_get(light.id) is not None
    assert ent_reg.async_get(tuya_select.entity_id).device_id == light.id
    assert [d.id for d in dr.async_entries_for_config_entry(dev_reg, entry.entry_id)] == [own.id]


async def test_apply_action_new_and_old_effect_names(hass: HomeAssistant) -> None:
    _, ids, calls = await _setup(hass)
    await _call(hass, DOMAIN, "apply", {
        "entity_id": ids["pattern"], "effect": "static_2", "colors": ["#0000ff", "#ff4600"], "speed": 500,
    })
    assert calls[-1].data["value"] == "ff0001f403e81#000000ff#00ff4600"
    # Names from before 2026.12.5 send what they sent then.
    await _call(hass, DOMAIN, "apply", {"entity_id": ids["pattern"], "effect": "builtin_valentine", "colors": ["2700k"]})
    assert calls[-1].data["value"] == "0700012c03e8"
    await _call(hass, DOMAIN, "apply", {
        "entity_id": ids["pattern"], "effect": "static", "colors": ["#00ff00", "#5cfd23", "3000k"], "speed": 100,
    })
    assert calls[-1].data["value"] == "ff00006403e82#0000ff00#005cfd23#6b20652b"
    try:
        await _call(hass, DOMAIN, "apply", {"entity_id": ids["pattern"], "effect": "static_3", "colors": ["2700k"]})
    except Exception as err:  # ServiceValidationError
        assert "exactly 3 colors" in str(err)
    else:
        raise AssertionError("static_3 with one color should be refused")


async def test_configure_dialog_uses_the_same_effects(hass: HomeAssistant) -> None:
    entry, _, _ = await _setup(hass)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"next_step_id": "add_pattern"})
    effect_field = next(k for k in result["data_schema"].schema if k == "effect")
    options = result["data_schema"].schema[effect_field].config["options"]
    assert [o["label"] for o in options] == [STATIC, STATIC_2, STATIC_3, ADVANCED]

    form = {"name": "Two", "effect": "static_2", "color_1_type": "rgb", "color_1_rgb": [0, 0, 255],
            "color_2_type": "none", "color_3_type": "none", "speed": 500, "brightness": 100}
    result = await hass.config_entries.options.async_configure(result["flow_id"], form)
    assert result["errors"] == {"color_2_type": "colors_2"}
    form |= {"color_2_type": "rgb", "color_2_rgb": [255, 70, 0]}
    result = await hass.config_entries.options.async_configure(result["flow_id"], form)
    assert result["type"] == "create_entry"
    assert entry.options["patterns"] == [{
        "name": "Two", "effect": "static_2", "speed": 500, "brightness": 100, "colors": ["000000ff", "00ff4600"],
    }]
