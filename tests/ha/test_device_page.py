"""Design a pattern from the device-page controls in a real Home Assistant instance.

Run from the repo root:  python -m pytest tests/ha
"""

from __future__ import annotations

from pytest_homeassistant_custom_component.common import MockConfigEntry, async_mock_service

from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er

DOMAIN = "enbrightencafelights_color_designer"


async def _setup(
    hass: HomeAssistant, led_count: int = 24, options: dict | None = None
) -> tuple[MockConfigEntry, dict[str, str], list]:
    """Set up a string. By default it has no patterns (the defaults counted as already added)."""
    calls = async_mock_service(hass, "localtuya", "set_dp")
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Patio Kitchen Color Designer",
        data={"source_entity": "select.patio_kitchen_scene", "tuya_device_id": "abc123", "dp": 25, "led_count": led_count},
        options=options if options is not None else {"patterns": [], "default_patterns_added": True},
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


EFFECTS_24 = [
    "Blocking", "Chain", "Chase", "Collide", "Dancing", "Drift", "Fade Shift", "FadeMelt",
    "Flame", "Lighting", "Morph", "Pulse", "Shimmer", "Shuffle", "Solid", "Stacking",
    "Strobe", "Thunderstorm", "Twinkle", "Wave", "Wave Chase",
]
COLORS = [f"color_{i}" for i in range(1, 7)]


async def test_all_controls_exist(hass: HomeAssistant) -> None:
    _, ids, _ = await _setup(hass)
    assert set(ids) == {
        *COLORS, "effect", "pattern", "speed", "brightness",
        "pattern_name", "preview", "save", "save_as_new", "delete", "generated_value", "current_value",
    }
    ent_reg = er.async_get(hass)
    assert all(not ent_reg.async_get(e).disabled for e in ids.values())
    assert hass.states.get(ids["effect"]).attributes["options"] == EFFECTS_24
    assert hass.states.get(ids["effect"]).state == "Solid"
    # Default design is a solid 2700K white: only Color 1 is switched on.
    assert hass.states.get(ids["generated_value"]).state == "ff0001f403e80#94004a20"
    assert [hass.states.get(ids[c]).state for c in COLORS] == ["on"] + ["off"] * 5
    assert ent_reg.async_get(ids["delete"]).entity_category == "config"


async def test_toggles_decide_which_colors_are_used(hass: HomeAssistant) -> None:
    _, ids, calls = await _setup(hass)
    await _call(hass, "light", "turn_on", {"entity_id": ids["color_1"], "rgb_color": [0, 0, 255]})
    await _call(hass, "select", "select_option", {"entity_id": ids["effect"], "option": "Wave"})
    assert hass.states.get(ids["generated_value"]).state == "ff0601f403e80#000000ff"
    assert hass.states.get(ids["color_2"]).state == "off"  # picking an effect switches nothing on

    await _call(hass, "light", "turn_on", {"entity_id": ids["color_3"], "rgb_color": [255, 70, 0]})
    await _call(hass, "light", "turn_on", {"entity_id": ids["color_6"], "color_temp_kelvin": 2700})
    assert hass.states.get(ids["generated_value"]).state == "ff0601f403e82#000000ff#00ff4600#94004a20"

    await _call(hass, "select", "select_option", {"entity_id": ids["effect"], "option": "Solid"})
    assert hass.states.get(ids["generated_value"]).state == "ff0001f403e82#000000ff#00ff4600#94004a20"

    for c in COLORS:
        await _call(hass, "light", "turn_on", {"entity_id": ids[c], "rgb_color": [0, 0, 255]})
    await _call(hass, "select", "select_option", {"entity_id": ids["effect"], "option": "Fade Shift"})
    assert hass.states.get(ids["generated_value"]).state == "ff0701f403e85" + "#000000ff" * 6
    await _call(hass, "button", "press", {"entity_id": ids["preview"]})
    assert calls[-1].data == {"device_id": "abc123", "dp": 25, "value": "ff0701f403e85" + "#000000ff" * 6}

    for c in COLORS:
        await _call(hass, "light", "turn_off", {"entity_id": ids[c]})
    assert hass.states.get(ids["generated_value"]).state == "Not ready: Switch on at least one color."


async def test_design_preview_save_reapply_and_delete(hass: HomeAssistant) -> None:
    entry, ids, calls = await _setup(hass)

    await _call(hass, "light", "turn_on", {"entity_id": ids["color_1"], "rgb_color": [0, 0, 255]})
    await _call(hass, "select", "select_option", {"entity_id": ids["effect"], "option": "Chase"})
    await _call(hass, "light", "turn_on", {"entity_id": ids["color_2"], "rgb_color": [255, 70, 0]})
    await _call(hass, "button", "press", {"entity_id": ids["preview"]})
    assert calls[-1].data == {"device_id": "abc123", "dp": 25, "value": "ff0501f403e81#000000ff#00ff4600"}

    await _call(hass, "text", "set_value", {"entity_id": ids["pattern_name"], "value": "Bears"})
    await _call(hass, "button", "press", {"entity_id": ids["save"]})
    await _call(hass, "text", "set_value", {"entity_id": ids["pattern_name"], "value": "Warm"})
    await _call(hass, "select", "select_option", {"entity_id": ids["effect"], "option": "Solid"})
    await _call(hass, "light", "turn_off", {"entity_id": ids["color_2"]})
    await _call(hass, "light", "turn_on", {"entity_id": ids["color_1"], "color_temp_kelvin": 2700})
    await _call(hass, "button", "press", {"entity_id": ids["save_as_new"]})
    assert [p["name"] for p in entry.options["patterns"]] == ["Bears", "Warm"]
    assert hass.states.get(ids["pattern"]).attributes["options"] == ["Bears", "Warm"]
    assert hass.states.get(ids["pattern"]).state == "Warm"

    # Pick a saved pattern: it is sent and loaded back into the controls, name included.
    await _call(hass, "select", "select_option", {"entity_id": ids["pattern"], "option": "Bears"})
    assert calls[-1].data["value"] == "ff0501f403e81#000000ff#00ff4600"
    assert hass.states.get(ids["effect"]).state == "Chase"
    assert hass.states.get(ids["pattern_name"]).state == "Bears"
    assert hass.states.get(ids["color_2"]).state == "on"
    assert hass.states.get(ids["generated_value"]).state == "ff0501f403e81#000000ff#00ff4600"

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
    """A 2026.12.5 install: Static options, an Advanced draft, effect-code patterns, Effect code."""
    calls = async_mock_service(hass, "localtuya", "set_dp")
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Patio Table Color Designer",
        data={"source_entity": "select.patio_table_scene", "tuya_device_id": "abc123", "dp": 25, "led_count": 24},
        options={"patterns": [
            {"name": "St Pat", "effect": "static", "speed": 100, "brightness": 100,
             "colors": ["0000ff00", "005cfd23", "6b20652b"]},
            {"name": "Two", "effect": "static_2", "speed": 500, "brightness": 100, "colors": ["000000ff", "00ff4600"]},
            {"name": "Mardi", "effect": "builtin_mardi_gras", "speed": 500, "brightness": 100, "colors": ["94004a20"]},
            {"name": "Dance", "effect": "raw", "header": "ff11", "speed": 500, "brightness": 100, "colors": ["000000ff"]},
        ]},
        unique_id="abc123_25",
    )
    entry.add_to_hass(hass)
    hass_storage[f"{DOMAIN}.{entry.entry_id}"] = {
        "version": 1, "minor_version": 1, "key": f"{DOMAIN}.{entry.entry_id}",
        "data": {"draft": {"version": 2, "effect": "static_2", "header": "", "speed": 500, "brightness": 100,
                           "name": "", "slots": [
                               {"on": True, "kind": "rgb", "rgb": [0, 0, 255], "kelvin": 2700},
                               {"on": True, "kind": "rgb", "rgb": [255, 70, 0], "kelvin": 3000},
                               {"on": True, "kind": "white", "rgb": [0, 0, 255], "kelvin": 4000},
                           ]},
                 "active_pattern": None},
    }
    ent_reg = er.async_get(hass)
    code = ent_reg.async_get_or_create("text", DOMAIN, f"{entry.entry_id}_effect_code", config_entry=entry)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    ids = {
        e.unique_id.removeprefix(f"{entry.entry_id}_"): e.entity_id
        for e in er.async_entries_for_config_entry(ent_reg, entry.entry_id)
    }

    assert ent_reg.async_get(code.entity_id) is None and "effect_code" not in ids
    by_name = {p["name"]: p for p in entry.options["patterns"]}
    assert list(by_name) == ["2700k", "3000k", "4000k", "5000k", "St Pat", "Two", "Mardi", "Dance"]
    assert by_name["St Pat"]["effect"] == by_name["Two"]["effect"] == "solid"
    assert (by_name["Mardi"]["effect"], by_name["Mardi"]["header"], by_name["Mardi"]["colors"]) == ("raw", "060c", [])
    assert by_name["Dance"] == {"name": "Dance", "effect": "dancing", "speed": 500, "brightness": 100,
                                "colors": ["000000ff"]}
    # The 2-color Static draft used Colors 1-2 only; it still sends what it sent before.
    assert hass.states.get(ids["effect"]).state == "Solid"
    assert hass.states.get(ids["color_3"]).state == "off"
    assert hass.states.get(ids["generated_value"]).state == "ff0001f403e81#000000ff#00ff4600"

    # Every saved pattern sends what it sent before.
    for name, value in (("St Pat", "ff00006403e82#0000ff00#005cfd23#6b20652b"),
                        ("Two", "ff0001f403e81#000000ff#00ff4600"),
                        ("Dance", "ff1101f403e80#000000ff")):
        await _call(hass, "select", "select_option", {"entity_id": ids["pattern"], "option": name})
        assert calls[-1].data["value"] == value, name
    assert hass.states.get(ids["effect"]).state == "Dancing"

    # An effect-code pattern still applies; the controls keep the design and take only its name.
    await _call(hass, "select", "select_option", {"entity_id": ids["pattern"], "option": "Mardi"})
    assert calls[-1].data["value"] == "060c01f403e8"
    assert hass.states.get(ids["pattern"]).state == "Mardi"
    assert hass.states.get(ids["pattern_name"]).state == "Mardi"
    assert hass.states.get(ids["effect"]).state == "Dancing"
    assert hass.states.get(ids["generated_value"]).state == "ff1101f403e80#000000ff"
    # ... and can be deleted.
    await _call(hass, "button", "press", {"entity_id": ids["delete"]})
    assert "Mardi" not in [p["name"] for p in entry.options["patterns"]]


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
    assert hass.states.get(ids["effect"]).attributes["options"] == ["Solid"]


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
    await _call(hass, DOMAIN, "apply", {"entity_id": ids["pattern"], "effect": "wave", "colors": ["#0000ff"]})
    assert calls[-1].data["value"] == "ff0601f403e80#000000ff"
    await _call(hass, DOMAIN, "apply", {
        "entity_id": ids["pattern"], "effect": "solid", "colors": ["#0000ff", "#ff4600"], "speed": 500,
    })
    assert calls[-1].data["value"] == "ff0001f403e81#000000ff#00ff4600"
    # Names from older versions send what they sent then.
    await _call(hass, DOMAIN, "apply", {"entity_id": ids["pattern"], "effect": "builtin_valentine", "colors": ["2700k"]})
    assert calls[-1].data["value"] == "0700012c03e8"
    for old in ("static", "static_3"):
        await _call(hass, DOMAIN, "apply", {
            "entity_id": ids["pattern"], "effect": old, "colors": ["#00ff00", "#5cfd23", "3000k"], "speed": 100,
        })
        assert calls[-1].data["value"] == "ff00006403e82#0000ff00#005cfd23#6b20652b"
    await _call(hass, DOMAIN, "apply", {
        "entity_id": ids["pattern"], "effect": "raw", "header": "2f00", "colors": ["#0000ff"],
    })
    assert calls[-1].data["value"] == "2f0001f403e80#000000ff"
    for data, message in (({"effect": "pulse", "colors": []}, "at least one color"),
                          ({"effect": "solid", "colors": ["2700k"] * 7}, "At most 6 colors")):
        try:
            await _call(hass, DOMAIN, "apply", {"entity_id": ids["pattern"], **data})
        except Exception as err:  # ServiceValidationError
            assert message in str(err), str(err)
        else:
            raise AssertionError(f"{data} should be refused")


async def test_configure_dialog_uses_the_same_effects(hass: HomeAssistant) -> None:
    entry, _, _ = await _setup(hass, options={"default_patterns_added": True, "patterns": [
        {"name": "Mardi", "effect": "raw", "header": "060c", "speed": 500, "brightness": 100, "colors": []},
    ]})
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["menu_options"] == ["add_pattern", "delete_pattern", "connection"]  # effect-code patterns can't be edited
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"next_step_id": "add_pattern"})
    schema = result["data_schema"].schema
    effect_field = next(k for k in schema if k == "effect")
    assert [o["label"] for o in schema[effect_field].config["options"]] == EFFECTS_24
    assert {str(k) for k in schema} >= {f"color_{i}_type" for i in range(1, 7)}
    assert "header" not in {str(k) for k in schema}

    form = {"name": "Six", "effect": "twinkle", "speed": 500, "brightness": 100,
            **{f"color_{i}_type": "none" for i in range(1, 7)}}
    result = await hass.config_entries.options.async_configure(result["flow_id"], form)
    assert result["errors"] == {"color_1_type": "need_color"}
    form |= {"color_2_type": "rgb", "color_2_rgb": [0, 0, 255], "color_6_type": "3000k"}
    result = await hass.config_entries.options.async_configure(result["flow_id"], form)
    assert result["type"] == "create_entry"
    assert entry.options["patterns"][-1] == {
        "name": "Six", "effect": "twinkle", "speed": 500, "brightness": 100, "colors": ["000000ff", "6b20652b"],
    }

    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"next_step_id": "edit_pattern"})
    name_field = next(k for k in result["data_schema"].schema if k == "name")
    assert result["data_schema"].schema[name_field].config["options"] == ["Six"]


WHITE_PATTERNS = [
    {"name": "2700k", "effect": "solid", "speed": 1000, "brightness": 100, "colors": ["94004a20"]},
    {"name": "3000k", "effect": "solid", "speed": 300, "brightness": 100, "colors": ["6b20652b"]},
    {"name": "4000k", "effect": "solid", "speed": 300, "brightness": 100, "colors": ["42147036"]},
    {"name": "5000k", "effect": "solid", "speed": 300, "brightness": 100, "colors": ["311e7d44"]},
]
WHITE_VALUES = {
    "2700k": "ff0003e803e80#94004a20",
    "3000k": "ff00012c03e80#6b20652b",
    "4000k": "ff00012c03e80#42147036",
    "5000k": "ff00012c03e80#311e7d44",
}


async def test_new_string_starts_with_the_white_patterns(hass: HomeAssistant) -> None:
    from homeassistant.helpers import device_registry as dr

    async_mock_service(hass, "localtuya", "set_dp")
    tuya = MockConfigEntry(domain="localtuya", title="LocalTuya")
    tuya.add_to_hass(hass)
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=tuya.entry_id, identifiers={("localtuya", "local_abc123")}, name="Patio Kitchen"
    )
    er.async_get(hass).async_get_or_create(
        "select", "localtuya", "local_abc123_25", config_entry=tuya, device_id=device.id,
        suggested_object_id="patio_kitchen_scene",
    )
    result = await _add_with_localtuya(hass, device.id, "24", "select.patio_kitchen_scene")
    assert result["type"] == "create_entry"
    assert result["data"] == {"backend": "localtuya", "tuya_device_id": "abc123", "dp": 106,
                              "source_entity": "select.patio_kitchen_scene", "led_count": 24}
    await hass.async_block_till_done()
    entry = hass.config_entries.async_entries(DOMAIN)[0]
    assert [p["name"] for p in entry.options["patterns"]] == list(WHITE_VALUES)

    calls = async_mock_service(hass, "localtuya", "set_dp")
    pattern_select = er.async_get(hass).async_get_entity_id("select", DOMAIN, f"{entry.entry_id}_pattern")
    assert hass.states.get(pattern_select).attributes["options"] == list(WHITE_VALUES)
    for name, value in WHITE_VALUES.items():
        await _call(hass, "select", "select_option", {"entity_id": pattern_select, "option": name})
        assert calls[-1].data["value"] == value, name


async def test_existing_string_gets_the_white_patterns_once(hass: HomeAssistant) -> None:
    mine = {"name": "3000k", "effect": "solid", "speed": 500, "brightness": 50, "colors": ["6b20652b"]}
    bears = {"name": "Bears", "effect": "chase", "speed": 500, "brightness": 100, "colors": ["000000ff", "00ff4600"]}
    entry, ids, _ = await _setup(hass, options={"patterns": [mine, bears]})
    # Defaults first; your own 3000k is kept instead of the default one.
    assert [p["name"] for p in entry.options["patterns"]] == ["2700k", "4000k", "5000k", "3000k", "Bears"]
    assert entry.options["patterns"][3] == mine
    assert entry.options["default_patterns_added"] is True

    # Delete one: it stays deleted after a reload.
    await _call(hass, "text", "set_value", {"entity_id": ids["pattern_name"], "value": "2700k"})
    await _call(hass, "button", "press", {"entity_id": ids["delete"]})
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert [p["name"] for p in entry.options["patterns"]] == ["4000k", "5000k", "3000k", "Bears"]
    assert hass.states.get(ids["pattern"]).attributes["options"] == ["4000k", "5000k", "3000k", "Bears"]


async def test_18_led_string_gets_no_default_patterns(hass: HomeAssistant) -> None:
    entry, ids, _ = await _setup(hass, led_count=18, options={"patterns": []})
    assert entry.options["patterns"] == []
    assert hass.states.get(ids["effect"]).attributes["options"] == ["Solid"]


async def _add_with_localtuya(hass, device_id: str, led: str, source: str | None = None):
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    assert result["type"] == "menu" and result["menu_options"] == ["localtuya", "tuya_local"]
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"next_step_id": "localtuya"})
    form = {"device": device_id, "dp": 106, "led_count": led}
    if source:
        form["source_entity"] = source
    return await hass.config_entries.flow.async_configure(result["flow_id"], form)


async def test_setup_offers_24_and_12_leds(hass: HomeAssistant) -> None:
    for step in ("localtuya", "tuya_local"):
        result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
        result = await hass.config_entries.flow.async_configure(result["flow_id"], {"next_step_id": step})
        field = next(k for k in result["data_schema"].schema if k == "led_count")
        assert [o["value"] for o in result["data_schema"].schema[field].config["options"]] == ["24", "12"]


async def _add_string(hass, name: str, led_count: int, dp: int, options: dict | None = None):
    entry = MockConfigEntry(
        domain=DOMAIN,
        title=f"{name} Color Designer",
        data={"source_entity": f"select.{name.lower().replace(' ', '_')}_scene", "tuya_device_id": f"dev{dp}",
              "dp": dp, "led_count": led_count},
        options=options if options is not None else {"patterns": [], "default_patterns_added": True},
        unique_id=f"dev{dp}_{dp}",
    )
    entry.add_to_hass(hass)
    return entry


async def _setup_all(hass, entries):
    for entry in entries:
        if entry.state.value != "loaded":
            assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    ent_reg = er.async_get(hass)
    return [
        {e.unique_id.removeprefix(f"{entry.entry_id}_"): e.entity_id
         for e in er.async_entries_for_config_entry(ent_reg, entry.entry_id)}
        for entry in entries
    ]


def _names(entry) -> list[str]:
    return [p["name"] for p in entry.options["patterns"]]


async def test_patterns_are_shared_by_strings_with_the_same_led_count(hass: HomeAssistant) -> None:
    async_mock_service(hass, "localtuya", "set_dp")
    kitchen = await _add_string(hass, "Kitchen", 24, 1)
    table = await _add_string(hass, "Table", 24, 2)
    small = await _add_string(hass, "Small", 12, 3)
    k, t, s = await _setup_all(hass, [kitchen, table, small])

    # Saved on one 24-LED string: every 24-LED string has it, the 12-LED string doesn't.
    await _call(hass, "light", "turn_on", {"entity_id": k["color_1"], "rgb_color": [0, 0, 255]})
    await _call(hass, "select", "select_option", {"entity_id": k["effect"], "option": "Wave"})
    await _call(hass, "text", "set_value", {"entity_id": k["pattern_name"], "value": "Blue wave"})
    await _call(hass, "button", "press", {"entity_id": k["save"]})
    assert _names(kitchen) == _names(table) == ["Blue wave"]
    assert hass.states.get(t["pattern"]).attributes["options"] == ["Blue wave"]
    assert _names(small) == [] and hass.states.get(s["pattern"]).attributes["options"] == []

    # Picking it on the other string sends the same value there.
    calls = async_mock_service(hass, "localtuya", "set_dp")
    await _call(hass, "select", "select_option", {"entity_id": t["pattern"], "option": "Blue wave"})
    assert calls[-1].data == {"device_id": "dev2", "dp": 2, "value": "ff0601f403e80#000000ff"}

    # 12-LED strings share among themselves.
    other_small = await _add_string(hass, "Other Small", 12, 4)
    (o,) = await _setup_all(hass, [other_small])
    await _call(hass, "text", "set_value", {"entity_id": o["pattern_name"], "value": "Warm"})
    await _call(hass, "button", "press", {"entity_id": o["save"]})
    assert _names(small) == _names(other_small) == ["Warm"]
    assert _names(kitchen) == ["Blue wave"]

    # Configure dialog on one string, delete on the device page of another.
    result = await hass.config_entries.options.async_init(table.entry_id)
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"next_step_id": "add_pattern"})
    form = {"name": "Twinkle", "effect": "twinkle", "speed": 500, "brightness": 100,
            "color_1_type": "3000k", **{f"color_{i}_type": "none" for i in range(2, 7)}}
    result = await hass.config_entries.options.async_configure(result["flow_id"], form)
    assert result["type"] == "create_entry"
    await hass.async_block_till_done()
    assert _names(kitchen) == _names(table) == ["Blue wave", "Twinkle"]
    assert hass.states.get(k["pattern"]).attributes["options"] == ["Blue wave", "Twinkle"]

    await _call(hass, "text", "set_value", {"entity_id": t["pattern_name"], "value": "Blue wave"})
    await _call(hass, "button", "press", {"entity_id": t["delete"]})
    assert _names(kitchen) == _names(table) == ["Twinkle"]
    assert hass.states.get(k["pattern"]).state == "unknown"  # was Blue wave there; now gone

    # Edit in Configure on the kitchen string: the table string gets the change.
    result = await hass.config_entries.options.async_init(kitchen.entry_id)
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"next_step_id": "edit_pattern"})
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"name": "Twinkle"})
    result = await hass.config_entries.options.async_configure(result["flow_id"], {**form, "speed": 900})
    await hass.async_block_till_done()
    assert table.options["patterns"] == kitchen.options["patterns"]
    assert table.options["patterns"][0]["speed"] == 900

    # Still shared after a restart of the integration.
    await hass.config_entries.async_reload(table.entry_id)
    await hass.async_block_till_done()
    assert _names(table) == ["Twinkle"]


async def test_existing_separate_lists_are_merged_once(hass: HomeAssistant) -> None:
    async_mock_service(hass, "localtuya", "set_dp")
    bears = {"name": "Bears", "effect": "static_2", "speed": 500, "brightness": 100, "colors": ["000000ff", "00ff4600"]}
    other_bears = {**bears, "speed": 300}
    blue = {"name": "Blue", "effect": "static", "speed": 500, "brightness": 100, "colors": ["000000ff"]}
    # Kitchen is on 2026.12.5 (no default whites yet); Table already had them and deleted 2700k.
    kitchen = await _add_string(hass, "Kitchen", 24, 1, {"patterns": [bears, blue]})
    table = await _add_string(hass, "Table", 24, 2, {"default_patterns_added": True, "patterns": [
        *[p for p in WHITE_PATTERNS if p["name"] != "2700k"], other_bears, blue,
    ]})
    small = await _add_string(hass, "Small", 12, 3, {"default_patterns_added": True, "patterns": [blue]})
    await _setup_all(hass, [kitchen, table, small])

    expected = ["2700k", "3000k", "4000k", "5000k", "Bears", "Blue", "Bears (Table)"]
    assert _names(kitchen) == _names(table) == expected
    by_name = {p["name"]: p for p in kitchen.options["patterns"]}
    assert by_name["Bears"] == {**bears, "effect": "solid"}
    assert by_name["Bears (Table)"] == {**other_bears, "effect": "solid", "name": "Bears (Table)"}
    assert all(e.options["patterns_shared"] for e in (kitchen, table, small))
    assert _names(small) == ["Blue"]

    # Done once: deleting a merged pattern doesn't bring it back after a reload.
    ids = {e.unique_id.removeprefix(f"{table.entry_id}_"): e.entity_id
           for e in er.async_entries_for_config_entry(er.async_get(hass), table.entry_id)}
    await _call(hass, "text", "set_value", {"entity_id": ids["pattern_name"], "value": "Bears (Table)"})
    await _call(hass, "button", "press", {"entity_id": ids["delete"]})
    for entry in (kitchen, table):
        await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert _names(kitchen) == _names(table) == expected[:-1]


async def test_new_string_joins_its_groups_list(hass: HomeAssistant) -> None:
    from homeassistant.helpers import device_registry as dr

    async_mock_service(hass, "localtuya", "set_dp")
    mine = {"name": "Blue", "effect": "solid", "speed": 500, "brightness": 100, "colors": ["000000ff"]}
    kitchen = await _add_string(hass, "Kitchen", 24, 1, {"default_patterns_added": True, "patterns_shared": True,
                                                         "patterns": [mine]})
    await _setup_all(hass, [kitchen])

    tuya = MockConfigEntry(domain="localtuya", title="LocalTuya")
    tuya.add_to_hass(hass)
    for name, led in (("Patio", "24"), ("Porch", "12")):
        device = dr.async_get(hass).async_get_or_create(
            config_entry_id=tuya.entry_id, identifiers={("localtuya", f"local_{name}")}, name=name
        )
        result = await _add_with_localtuya(hass, device.id, led)  # no scene select
        assert result["type"] == "create_entry"
    await hass.async_block_till_done()
    by_title = {e.title: e for e in hass.config_entries.async_entries(DOMAIN)}
    assert by_title["Patio Color Designer"].options["patterns"] == [mine]  # the 24-LED list, not the defaults
    assert _names(by_title["Porch Color Designer"]) == list(WHITE_VALUES)  # first 12-LED string


async def test_white_picker_runs_2700k_to_6000k(hass: HomeAssistant) -> None:
    winter = {"name": "Winter", "effect": "solid", "speed": 500, "brightness": 100, "colors": ["000000ff", "9641a082"]}
    _, ids, calls = await _setup(hass, options={"default_patterns_added": True, "patterns": [winter]})
    assert hass.states.get(ids["color_1"]).attributes["max_color_temp_kelvin"] == 6000
    await _call(hass, "light", "turn_on", {"entity_id": ids["color_1"], "color_temp_kelvin": 6500})
    assert hass.states.get(ids["color_1"]).attributes["color_temp_kelvin"] == 6000
    assert hass.states.get(ids["generated_value"]).state == "ff0001f403e80#21308048"
    await _call(hass, "light", "turn_on", {"entity_id": ids["color_1"], "color_temp_kelvin": 5000})
    await _call(hass, "light", "turn_on", {"entity_id": ids["color_2"], "rgb_color": [255, 0, 16]})
    await _call(hass, "light", "turn_on", {"entity_id": ids["color_3"], "rgb_color": [33, 255, 0]})
    await _call(hass, "number", "set_value", {"entity_id": ids["speed"], "value": 300})
    assert hass.states.get(ids["color_1"]).attributes["color_temp_kelvin"] == 5000
    assert hass.states.get(ids["generated_value"]).state == "ff00012c03e82#311e7d44#00ff0010#0021ff00"

    # A saved pattern with the unknown code still sends it exactly; the controls keep the design.
    await _call(hass, "select", "select_option", {"entity_id": ids["pattern"], "option": "Winter"})
    assert calls[-1].data["value"] == "ff0001f403e81#000000ff#9641a082"
    assert hass.states.get(ids["pattern_name"]).state == "Winter"
    assert hass.states.get(ids["generated_value"]).state == "ff00012c03e82#311e7d44#00ff0010#0021ff00"


async def test_speed_runs_10_to_1000(hass: HomeAssistant) -> None:
    still = {"name": "Still", "effect": "solid", "speed": 0, "brightness": 100, "colors": ["21308048"]}
    entry, ids, calls = await _setup(hass, options={"default_patterns_added": True, "patterns": [still]})
    state = hass.states.get(ids["speed"])
    assert (state.attributes["min"], state.attributes["max"]) == (10, 1000)

    await _call(hass, "light", "turn_on", {"entity_id": ids["color_1"], "color_temp_kelvin": 6000})
    await _call(hass, "number", "set_value", {"entity_id": ids["speed"], "value": 10})
    assert hass.states.get(ids["generated_value"]).state == "ff00000a03e80#21308048"
    await _call(hass, "number", "set_value", {"entity_id": ids["speed"], "value": 1000})
    assert hass.states.get(ids["generated_value"]).state == "ff0003e803e80#21308048"

    for speed in (0, 1001):
        try:
            await _call(hass, DOMAIN, "apply", {"entity_id": ids["pattern"], "effect": "solid",
                                                "colors": ["6000k"], "speed": speed})
        except Exception:  # vol.Invalid / ServiceValidationError
            pass
        else:
            raise AssertionError(f"speed {speed} should be refused")

    # A pattern saved with speed 0 still sends it; editing it starts at 10.
    await _call(hass, "select", "select_option", {"entity_id": ids["pattern"], "option": "Still"})
    assert calls[-1].data["value"] == "ff00000003e80#21308048"
    assert hass.states.get(ids["speed"]).state == "10"  # the controls stay in the app's range
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"next_step_id": "edit_pattern"})
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"name": "Still"})
    speed_field = next(k for k in result["data_schema"].schema if k == "speed")
    assert speed_field.description["suggested_value"] == 10


BEARS = {"name": "Bears", "effect": "chase", "speed": 500, "brightness": 100, "colors": ["000000ff", "00ff4600"]}
MARDI = {"name": "Mardi", "effect": "raw", "header": "060c", "speed": 500, "brightness": 100, "colors": []}


async def test_edit_a_pattern_on_the_device_page(hass: HomeAssistant) -> None:
    async_mock_service(hass, "localtuya", "set_dp")
    kitchen = await _add_string(hass, "Kitchen", 24, 1, {"default_patterns_added": True,
                                                         "patterns": [dict(BEARS), dict(MARDI)]})
    table = await _add_string(hass, "Table", 24, 2)
    k, t = await _setup_all(hass, [kitchen, table])

    await _call(hass, "select", "select_option", {"entity_id": k["pattern"], "option": "Bears"})
    # Change the effect, add a third color, rename it.
    await _call(hass, "select", "select_option", {"entity_id": k["effect"], "option": "Wave"})
    await _call(hass, "light", "turn_on", {"entity_id": k["color_3"], "color_temp_kelvin": 2700})
    await _call(hass, "light", "turn_on", {"entity_id": k["color_1"], "rgb_color": [255, 0, 0]})
    await _call(hass, "text", "set_value", {"entity_id": k["pattern_name"], "value": "Bears wave"})
    await _call(hass, "button", "press", {"entity_id": k["save"]})
    edited = {"name": "Bears wave", "effect": "wave", "speed": 500, "brightness": 100,
              "colors": ["00ff0000", "00ff4600", "94004a20"]}
    assert kitchen.options["patterns"] == table.options["patterns"] == [edited, MARDI]  # same place, renamed
    assert hass.states.get(k["pattern"]).state == "Bears wave"

    # Fewer colors, same name: updated again.
    await _call(hass, "light", "turn_off", {"entity_id": k["color_2"]})
    await _call(hass, "button", "press", {"entity_id": k["save"]})
    assert kitchen.options["patterns"][0]["colors"] == ["00ff0000", "94004a20"]
    assert _names(kitchen) == ["Bears wave", "Mardi"]

    # Renaming onto another pattern's name is refused.
    await _call(hass, "text", "set_value", {"entity_id": k["pattern_name"], "value": "Mardi"})
    for button, message in (("save", "already a pattern named Mardi"),
                            ("save_as_new", "already a pattern named Mardi")):
        try:
            await _call(hass, "button", "press", {"entity_id": k[button]})
        except Exception as err:  # ServiceValidationError
            assert message in str(err), str(err)
        else:
            raise AssertionError(f"{button} should refuse")
    assert _names(kitchen) == ["Bears wave", "Mardi"]

    # The pattern being edited is remembered across a restart.
    await _call(hass, "text", "set_value", {"entity_id": k["pattern_name"], "value": "Bears red"})
    await hass.config_entries.async_reload(kitchen.entry_id)
    await hass.async_block_till_done()
    await _call(hass, "button", "press", {"entity_id": k["save"]})
    assert _names(kitchen) == _names(table) == ["Bears red", "Mardi"]

    # A pattern the controls can't show is never overwritten by Save pattern.
    await _call(hass, "select", "select_option", {"entity_id": k["pattern"], "option": "Mardi"})
    try:
        await _call(hass, "button", "press", {"entity_id": k["save"]})
    except Exception as err:  # ServiceValidationError
        assert "can't be changed here" in str(err), str(err)
    else:
        raise AssertionError("Mardi should not be overwritten")
    assert kitchen.options["patterns"][1] == MARDI


async def test_duplicate_a_pattern_on_the_device_page(hass: HomeAssistant) -> None:
    entry, ids, _ = await _setup(hass, options={"default_patterns_added": True, "patterns": [dict(BEARS)]})
    await _call(hass, "select", "select_option", {"entity_id": ids["pattern"], "option": "Bears"})
    await _call(hass, "light", "turn_on", {"entity_id": ids["color_2"], "rgb_color": [0, 255, 0]})
    await _call(hass, "text", "set_value", {"entity_id": ids["pattern_name"], "value": "Bears green"})
    await _call(hass, "button", "press", {"entity_id": ids["save_as_new"]})
    assert entry.options["patterns"] == [
        BEARS, {**BEARS, "name": "Bears green", "colors": ["000000ff", "0000ff00"]},
    ]
    # The copy is now the one being edited; the original is untouched.
    assert hass.states.get(ids["pattern"]).state == "Bears green"
    await _call(hass, "number", "set_value", {"entity_id": ids["speed"], "value": 900})
    await _call(hass, "button", "press", {"entity_id": ids["save"]})
    assert entry.options["patterns"][0] == BEARS and entry.options["patterns"][1]["speed"] == 900


async def test_edit_and_duplicate_in_configure(hass: HomeAssistant) -> None:
    async_mock_service(hass, "localtuya", "set_dp")
    kitchen = await _add_string(hass, "Kitchen", 24, 1, {"default_patterns_added": True,
                                                         "patterns": [dict(BEARS), dict(MARDI)]})
    table = await _add_string(hass, "Table", 24, 2)
    await _setup_all(hass, [kitchen, table])

    result = await hass.config_entries.options.async_init(kitchen.entry_id)
    assert result["menu_options"] == ["add_pattern", "edit_pattern", "duplicate_pattern", "delete_pattern", "connection"]

    # Duplicate: the form starts from the copy, named "Bears copy".
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"next_step_id": "duplicate_pattern"})
    name_field = next(k for k in result["data_schema"].schema if k == "name")
    assert result["data_schema"].schema[name_field].config["options"] == ["Bears"]  # Mardi can't be shown
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"name": "Bears"})
    suggested = {str(k): k.description["suggested_value"] for k in result["data_schema"].schema
                 if k.description and "suggested_value" in k.description}
    assert suggested["name"] == "Bears copy" and suggested["effect"] == "chase"
    assert (suggested["color_1_type"], suggested["color_2_type"], suggested["color_3_type"]) == ("rgb", "rgb", "none")
    form = {"name": "Bears copy", "effect": "pulse", "speed": 500, "brightness": 100,
            "color_1_type": "rgb", "color_1_rgb": [0, 0, 255], "color_2_type": "rgb", "color_2_rgb": [255, 70, 0],
            "color_3_type": "5000k", **{f"color_{i}_type": "none" for i in range(4, 7)}}
    result = await hass.config_entries.options.async_configure(result["flow_id"], form)
    assert result["type"] == "create_entry"
    await hass.async_block_till_done()
    copy = {"name": "Bears copy", "effect": "pulse", "speed": 500, "brightness": 100,
            "colors": ["000000ff", "00ff4600", "311e7d44"]}
    assert kitchen.options["patterns"] == table.options["patterns"] == [BEARS, MARDI, copy]

    # Edit: rename, change the effect and drop to one color.
    result = await hass.config_entries.options.async_init(table.entry_id)
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"next_step_id": "edit_pattern"})
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"name": "Bears copy"})
    form = {**form, "name": "Blue pulse", "effect": "twinkle", "color_2_type": "none", "color_3_type": "none"}
    result = await hass.config_entries.options.async_configure(result["flow_id"], form)
    await hass.async_block_till_done()
    assert kitchen.options["patterns"] == table.options["patterns"] == [
        BEARS, MARDI, {"name": "Blue pulse", "effect": "twinkle", "speed": 500, "brightness": 100, "colors": ["000000ff"]},
    ]

    # Renaming onto a taken name is refused.
    result = await hass.config_entries.options.async_init(table.entry_id)
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"next_step_id": "edit_pattern"})
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"name": "Blue pulse"})
    result = await hass.config_entries.options.async_configure(result["flow_id"], {**form, "name": "Bears"})
    assert result["errors"] == {"name": "name_taken"}


# --- LocalTuya or tuya-local ---------------------------------------------


def _devices(hass):
    """The same string in both integrations, as Home Assistant registers them."""
    from homeassistant.helpers import device_registry as dr

    dev_reg, ent_reg = dr.async_get(hass), er.async_get(hass)
    lt = MockConfigEntry(domain="localtuya", title="LocalTuya")
    tl = MockConfigEntry(domain="tuya_local", title="Patio Kitchen", data={"device_id": "abc123"})
    lt.add_to_hass(hass)
    tl.add_to_hass(hass)
    lt_dev = dev_reg.async_get_or_create(
        config_entry_id=lt.entry_id, identifiers={("localtuya", "local_abc123")}, name="Patio Kitchen"
    )
    tl_dev = dev_reg.async_get_or_create(
        config_entry_id=tl.entry_id, identifiers={("tuya_local", "abc123")}, name="Patio Kitchen (tuya-local)"
    )
    text = ent_reg.async_get_or_create(
        "text", "tuya_local", "abc123_text_scene_value", config_entry=tl, device_id=tl_dev.id,
        suggested_object_id="patio_kitchen_scene_value",
    ).entity_id
    return lt_dev, tl_dev, text


async def test_tuya_local_string_sends_and_reads_its_scene_value(hass: HomeAssistant) -> None:
    lt_dev, tl_dev, text = _devices(hass)
    hass.states.async_set(text, "ff0003e803e80#94004a20")  # the default 2700k pattern
    set_dp = async_mock_service(hass, "localtuya", "set_dp")

    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"next_step_id": "tuya_local"})
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"tuya_local_entity": text, "led_count": "24"}
    )
    assert result["type"] == "create_entry"
    assert result["title"] == "Patio Kitchen (tuya-local) Color Designer"
    assert result["data"] == {"backend": "tuya_local", "tuya_local_entity": text, "tuya_device_id": "abc123",
                              "dp": 106, "led_count": 24}
    await hass.async_block_till_done()
    entry = hass.config_entries.async_entries(DOMAIN)[0]
    ids = {e.unique_id.removeprefix(f"{entry.entry_id}_"): e.entity_id
           for e in er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id)}
    set_text = async_mock_service(hass, "text", "set_value")  # after setup, which registers the real one

    # The designer's device shows as connected via the tuya-local device.
    from homeassistant.helpers import device_registry as dr

    (own,) = dr.async_entries_for_config_entry(dr.async_get(hass), entry.entry_id)
    assert own.via_device_id == tl_dev.id

    # Current value is the text entity's state, and follows it.
    state = hass.states.get(ids["current_value"])
    assert state.state == "ff0003e803e80#94004a20"
    assert state.attributes["connection"] == "tuya-local"
    assert state.attributes["saved_pattern"] == "2700k"
    hass.states.async_set(text, "unavailable")
    await hass.async_block_till_done()
    assert hass.states.get(ids["current_value"]).state == "unknown"

    # Patterns and Preview go through text.set_value, never LocalTuya. Unavailable refuses.
    try:
        await _call(hass, "select", "select_option", {"entity_id": ids["pattern"], "option": "3000k"})
    except Exception as err:
        assert "not available" in str(err), str(err)
    else:
        raise AssertionError("sending to an unavailable entity should fail")
    hass.states.async_set(text, "ff0003e803e80#94004a20")
    await _call(hass, "select", "select_option", {"entity_id": ids["pattern"], "option": "3000k"})
    await _call(hass, "button", "press", {"entity_id": ids["preview"]})
    await _call(hass, DOMAIN, "send_raw", {"entity_id": ids["pattern"], "value": "FF0003E803E80#21308048"})
    assert [c.data for c in set_text] == [
        {"entity_id": text, "value": "ff00012c03e80#6b20652b"},
        {"entity_id": text, "value": hass.states.get(ids["generated_value"]).state},
        {"entity_id": text, "value": "ff0003e803e80#21308048"},
    ]
    assert set_dp == []

    # The same lights can't be added again through LocalTuya.
    result = await _add_with_localtuya(hass, lt_dev.id, "24")
    assert result["type"] == "abort" and result["reason"] == "already_configured"


async def test_switching_connection_keeps_patterns_and_design(hass: HomeAssistant) -> None:
    lt_dev, _, text = _devices(hass)
    hass.states.async_set(text, "ff00012c03e80#6b20652b")
    set_dp = async_mock_service(hass, "localtuya", "set_dp")
    mine = {"name": "Blue", "effect": "solid", "speed": 500, "brightness": 100, "colors": ["000000ff"]}
    entry = MockConfigEntry(  # set up before 2026.12.9: no backend saved
        domain=DOMAIN, title="Patio Kitchen Color Designer", unique_id="abc123_106",
        data={"source_entity": "select.patio_kitchen_scene", "tuya_device_id": "abc123", "dp": 106, "led_count": 24},
        options={"patterns": [mine], "default_patterns_added": True, "patterns_shared": True},
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    ids = {e.unique_id.removeprefix(f"{entry.entry_id}_"): e.entity_id
           for e in er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id)}
    set_text = async_mock_service(hass, "text", "set_value")  # after setup, which registers the real one
    await _call(hass, "select", "select_option", {"entity_id": ids["pattern"], "option": "Blue"})
    assert set_dp[-1].data == {"device_id": "abc123", "dp": 106, "value": "ff0001f403e80#000000ff"}
    await _call(hass, "number", "set_value", {"entity_id": ids["speed"], "value": 700})  # unsaved change

    # Configure → Connection → tuya-local. Another string's entity is refused.
    other = er.async_get(hass).async_get_or_create(
        "text", "tuya_local", "zzz_text", config_entry=hass.config_entries.async_entries("tuya_local")[0],
        suggested_object_id="other_scene_value",
    )
    from homeassistant.helpers import device_registry as dr

    other_dev = dr.async_get(hass).async_get_or_create(
        config_entry_id=hass.config_entries.async_entries("tuya_local")[0].entry_id,
        identifiers={("tuya_local", "zzz")}, name="Other",
    )
    er.async_get(hass).async_update_entity(other.entity_id, device_id=other_dev.id)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"next_step_id": "connection"})
    assert result["description_placeholders"] == {"current": "LocalTuya"}
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"backend": "tuya_local"})
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"tuya_local_entity": other.entity_id})
    assert result["errors"] == {"tuya_local_entity": "other_device"}
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"tuya_local_entity": text})
    assert result["type"] == "create_entry"
    await hass.async_block_till_done()

    assert entry.data["backend"] == "tuya_local"
    assert entry.data["tuya_local_entity"] == text
    assert entry.data["source_entity"] == "select.patio_kitchen_scene"  # kept for switching back
    assert entry.options["patterns"] == [mine]
    assert hass.states.get(ids["speed"]).state == "700"  # the design survived the reload
    assert hass.states.get(ids["current_value"]).state == "ff00012c03e80#6b20652b"
    await _call(hass, "select", "select_option", {"entity_id": ids["pattern"], "option": "Blue"})
    assert set_text[-1].data == {"entity_id": text, "value": "ff0001f403e80#000000ff"}
    sent_via_localtuya = len(set_dp)

    # And back to LocalTuya, without a scene select: Current value is then unknown.
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"next_step_id": "connection"})
    assert result["description_placeholders"] == {"current": "tuya-local"}
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"backend": "localtuya"})
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"device": lt_dev.id, "dp": 106})
    assert result["type"] == "create_entry"
    await hass.async_block_till_done()
    assert entry.data["backend"] == "localtuya"
    assert "source_entity" not in entry.data
    assert entry.data["tuya_local_entity"] == text
    assert hass.states.get(ids["current_value"]).state == "unknown"
    await _call(hass, "select", "select_option", {"entity_id": ids["pattern"], "option": "Blue"})
    assert len(set_dp) == sent_via_localtuya + 1
    assert set_dp[-1].data == {"device_id": "abc123", "dp": 106, "value": "ff0001f403e80#000000ff"}
