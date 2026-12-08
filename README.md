# Enbrighten Cafe Lights Color Designer

A Home Assistant custom integration for building your own scenes on Tuya string lights
(such as the "Modern Café Lights") that are controlled through LocalTuya.

Each pattern combines an effect, up to 3 colors (white temperatures or any RGB color), a speed
and a brightness. Your patterns appear in a **Custom pattern** drop-down on the string's device
page. Picking one sends the value straight to the scene datapoint through `localtuya.set_dp`.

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
5. Open the new entry's **Configure** to add, edit or delete patterns.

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
  entity_id: select.patio_string_lights_custom_pattern
  effect: custom_12
  colors: ["2700k", "#ff0000", "#00ff00"]
  brightness: 80

# Send a value exactly as written
action: enbrightencafelights_color_designer.send_raw
data:
  entity_id: select.patio_string_lights_custom_pattern
  value: ff0003e803e80#94004a20

# Get your patterns as LocalTuya option lists (values + names) to paste into its select config
action: enbrightencafelights_color_designer.export_options
data:
  entity_id: select.patio_string_lights_custom_pattern
response_variable: exported
```

## Value format

```
<effect><speed:4 hex><brightness:4 hex>[<colors-1:1 hex>#<color>...]
```

- **Effect:** 4 hex characters on 24-LED strings, 2 on 12-LED strings. Static is `ff00` on both.
- **Brightness:** 0–1000.
- **Colors:** an RGB color is written as `00RRGGBB`. Whites use fixed tokens copied from the Tuya app.

`tests/test_encoder.py` checks the encoder against every Tuya preset string:

```
python tests/test_encoder.py
```
