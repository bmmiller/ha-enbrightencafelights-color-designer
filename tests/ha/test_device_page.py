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


async def test_all_controls_exist(hass: HomeAssistant) -> None:
    _, ids, _ = await _setup(hass)
    assert set(ids) == {
        "color_1", "color_2", "color_3", "effect", "pattern", "speed", "brightness",
        "pattern_name", "effect_code", "preview", "save", "generated_value",
    }
    # Default design is a static 2700K white.
    assert hass.states.get(ids["generated_value"]).state == "ff0001f403e80#94004a20"
    assert hass.states.get(ids["color_1"]).state == "on"
    assert hass.states.get(ids["color_2"]).state == "off"


async def test_design_preview_save_and_reapply(hass: HomeAssistant) -> None:
    entry, ids, calls = await _setup(hass)

    await _call(hass, "light", "turn_on", {"entity_id": ids["color_1"], "rgb_color": [0, 0, 255]})
    await _call(hass, "light", "turn_on", {"entity_id": ids["color_2"], "rgb_color": [255, 70, 0]})
    effect_label = next(o for o in hass.states.get(ids["effect"]).attributes["options"] if "0x2f" in o)
    await _call(hass, "select", "select_option", {"entity_id": ids["effect"], "option": effect_label})
    assert hass.states.get(ids["generated_value"]).state == "2f0001f403e81#000000ff#00ff4600"

    await _call(hass, "button", "press", {"entity_id": ids["preview"]})
    assert calls[-1].data == {"device_id": "abc123", "dp": 25, "value": "2f0001f403e81#000000ff#00ff4600"}

    await _call(hass, "text", "set_value", {"entity_id": ids["pattern_name"], "value": "Bears"})
    await _call(hass, "button", "press", {"entity_id": ids["save"]})
    assert [p["name"] for p in entry.options["patterns"]] == ["Bears"]
    assert hass.states.get(ids["pattern"]).attributes["options"] == ["Bears"]
    assert hass.states.get(ids["pattern"]).state == "Bears"

    # Change the design, then pick the saved pattern: it is sent and loaded back.
    await _call(hass, "light", "turn_off", {"entity_id": ids["color_2"]})
    await _call(hass, "number", "set_value", {"entity_id": ids["speed"], "value": 100})
    await _call(hass, "select", "select_option", {"entity_id": ids["pattern"], "option": "Bears"})
    assert calls[-1].data["value"] == "2f0001f403e81#000000ff#00ff4600"
    assert hass.states.get(ids["color_2"]).state == "on"
    assert hass.states.get(ids["generated_value"]).state == "2f0001f403e81#000000ff#00ff4600"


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
    options = hass.states.get(ids["effect"]).attributes["options"]
    assert any(o.startswith("Animation b1") for o in options)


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
