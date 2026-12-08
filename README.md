<img src="custom_components/enbrightencafelights_color_designer/brand/icon@2x.png" alt="" width="128" align="right">

# Enbrighten Cafe Lights Color Designer

A Home Assistant custom integration for designing your own color themes on Tuya cafe string
lights that are controlled through LocalTuya. You design in Home Assistant; the integration builds
the scene string the lights understand and sends it through `localtuya.set_dp`.

## Designing a pattern

Each string gets a **Color Designer** device. Its page has everything you need:

| Control | What it does |
|---|---|
| **Color 1 / 2 / 3** | Home Assistant's normal color picker. Choose any RGB color, or a white (2700K, 3000K, 4000K, 5000K, or bright white). Switch a color off to leave it out. |
| **Effect** | Static, an animation that uses your colors, or a built-in effect with its own colors |
| **Speed**, **Pattern brightness** | How fast it animates, and how bright |
| **Generated value** | The exact string your design produces, updated as you change things |
| **Preview on lights** | Sends the current design to the string |
| **Pattern name** + **Save pattern** | Saves the design to the **Custom pattern** list (saving with an existing name updates it) |
| **Custom pattern** | Sends a saved pattern to the lights and loads it back into the controls so you can tweak it |

The color controls show up as lights in Home Assistant so you get the color wheel, but they are
design settings only. They never switch your real lights, and "turn off all lights" in an area
doesn't touch them.

Saved patterns can be renamed or deleted from **Settings → Devices & services → Enbrighten Cafe
Lights Color Designer → Configure**. Use **Custom pattern** in automations like any other select.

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

| 24-LED | Takes your colors? |
|---|---|
| Static | 1–3 |
| Custom-color animation 0x12 / 0x13 / 0x2f | 1–3 |
| Built-in Valentine's, 4th of July, Rainbow, Mardi Gras, Spring, Christmas, Classic Christmas, Halloween | no (own palette) |

| 12-LED | Takes your colors? |
|---|---|
| Static | 1–3 |
| Animation b1 / c0 / d0 / e0 / f0 | 1–3 |

The animation names list the Tuya presets that use them, because the format doesn't say what each
animation looks like. The 18-LED format hasn't been seen yet. For an 18-LED string, choose
**Advanced** and type the effect code yourself, or use `send_raw`.

## Services

```yaml
# Try something without saving it
action: enbrightencafelights_color_designer.apply
data:
  entity_id: select.patio_string_lights_kitchen_color_designer_custom_pattern
  effect: custom_12
  colors: ["2700k", "#ff0000", "#00ff00"]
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
