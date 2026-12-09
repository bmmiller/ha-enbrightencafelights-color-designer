<img src="custom_components/enbrightencafelights_color_designer/brand/icon@2x.png" alt="" width="128" align="right">

# Enbrighten Cafe Lights Color Designer

A Home Assistant custom integration for designing your own color themes on Tuya cafe string
lights that are controlled through LocalTuya. You design in Home Assistant; the integration builds
the scene string the lights understand and sends it through `localtuya.set_dp`.

## Designing a pattern

Each string gets a **Color Designer** device. Its page has everything you need:

| Control | What it does |
|---|---|
| **Effect** | Which layout to use: **Static (solid, colors spread along the string)**, **Static (2 colors, alternating along the string)**, **Static (3 colors, alternating along the string)**, or **Advanced: use the effect code** |
| **Color 1 / 2 / 3** | Home Assistant's normal color picker. Choose any RGB color, or a white (2700K, 3000K, 4000K, 5000K, or bright white). The Static options use Color 1, Colors 1–2, or Colors 1–3; the colors they don't use show as unavailable. Advanced uses every color that is switched on. |
| **Effect code (advanced)** | The effect code Advanced sends (2 hex characters on 12-LED strings, 4 on 24-LED strings). Unavailable unless Effect is Advanced. |
| **Speed**, **Pattern brightness** | How fast animated effects move, and how bright |
| **Generated value** | The exact value **Preview on lights** would send for the current design, updated as you change things. If the design isn't complete it says what's missing. |
| **Current value** | The value LocalTuya reports the string is showing. Updates as soon as LocalTuya reports a change, and is read again every 60 seconds. Its attributes say whether it matches Generated value and which saved pattern it is, if any. |
| **Preview on lights** | Sends the current design to the string without saving it |
| **Pattern name** + **Save pattern** | Saves the design to the **Custom pattern** list (saving with an existing name updates it) |
| **Delete pattern** | Deletes the saved pattern whose name is in **Pattern name** |
| **Custom pattern** | Sends a saved pattern to the lights and loads it back into the controls, name included, so you can tweak, re-save or delete it. Every string starts with the Tuya app's white presets: **2700k**, **3000k**, **4000k** and **5000k**. |

The color controls show up as lights in Home Assistant so you get the color wheel, but they are
design settings only. They never switch your real lights, and "turn off all lights" in an area
doesn't touch them.

Saved patterns can also be added, edited or deleted from **Settings → Devices & services →
Enbrighten Cafe Lights Color Designer → Configure**. Use **Custom pattern** in automations like any
other select.

## Changes

See [CHANGELOG.md](CHANGELOG.md). Each version's entry is also its GitHub release notes, which
HACS shows when you update.

## Install

**With HACS:** HACS → ⋮ → Custom repositories → add
`https://github.com/bmmiller/ha-enbrightencafelights-color-designer` as an *Integration*, install it,
then restart and continue from step 3.

**By hand:**

1. Copy `custom_components/enbrightencafelights_color_designer` into `/config/custom_components/` on your
   Home Assistant.
2. Restart Home Assistant.
3. Go to **Settings → Devices & services → Add integration → Enbrighten Cafe Lights Color Designer**.
4. Pick the string's LocalTuya scene select (the one with 2700k, 3000k and so on) and say how many
   LEDs it has. The device id and datapoint are read from LocalTuya automatically.
5. Open the new **Color Designer** device and start designing.

Repeat step 3 for each string.

## Effects

| Effect | Colors used | Value |
|---|---|---|
| Static (solid, colors spread along the string) | Color 1 | `ff00` + 1 color |
| Static (2 colors, alternating along the string) | Colors 1–2 | `ff00` + 2 colors |
| Static (3 colors, alternating along the string) | Colors 1–3 | `ff00` + 3 colors |
| Advanced: use the effect code | every color switched on (0–3) | your effect code + those colors |

All three Static options send effect `ff00`; the number of colors that follows is what differs.
They are the same on 12- and 24-LED strings. The 18-LED format hasn't been seen yet, so an 18-LED
string offers only **Advanced**.

Use **Advanced** for the Tuya app's animations and built-in effects. The effect codes seen in the
Tuya presets are:

- **24-LED:** `1200`, `1300`, `2f00` (use your colors); `0700`, `0400`, `0301`, `060c`, `0a00`,
  `0505`, `3205`, `020f` (built-in palettes, so switch the colors off)
- **12-LED:** `b1`, `c0`, `d0`, `e0`, `f0` (use your colors)

Designs and patterns saved with earlier versions that used those animations or built-in effects
now show as **Advanced** with their effect code. They send exactly the same value as before.

## Services

```yaml
# Try something without saving it
action: enbrightencafelights_color_designer.apply
data:
  entity_id: select.patio_string_lights_kitchen_color_designer_custom_pattern
  effect: static_2
  colors: ["#0000ff", "#ff4600"]
  brightness: 80

# Send a value exactly as written
action: enbrightencafelights_color_designer.send_raw
data:
  entity_id: select.patio_string_lights_kitchen_color_designer_custom_pattern
  value: ff0003e803e80#94004a20

# Get your patterns as LocalTuya option lists (values + names) to paste into its select config
action: enbrightencafelights_color_designer.export_options
data:
  entity_id: select.patio_string_lights_kitchen_color_designer_custom_pattern
response_variable: exported
```

## Value format

```
<effect><speed:4 hex><brightness:4 hex>[<colors-1:1 hex>#<color>...]
```

- **Effect:** 4 hex characters on 24-LED strings, 2 on 12-LED strings. Static is `ff00` on both.
- **Brightness:** 0–1000.
- **Colors:** an RGB color is written as `00RRGGBB`. Whites use fixed tokens copied from the Tuya app.

`tests/test_encoder.py` checks the encoder against every Tuya preset string, and
`tests/test_design.py` checks building designs from the device-page controls:

```
python tests/test_encoder.py
python tests/test_design.py
```

`tests/ha` runs the integration inside a real Home Assistant test instance. It
needs Linux (WSL works) and the Home Assistant test harness:

```
pip install pytest-homeassistant-custom-component
python -m pytest tests/ha
```
