<img src="custom_components/enbrightencafelights_color_designer/brand/icon@2x.png" alt="" width="128" align="right">

# Enbrighten Cafe Lights Color Designer

A Home Assistant custom integration for designing your own color themes on Tuya cafe string
lights that are controlled through LocalTuya or tuya-local. You design in Home Assistant; the
integration builds the scene string the lights understand and sends it to the string: through
`localtuya.set_dp` with LocalTuya, or by setting the string's **Scene** text entity with
tuya-local. Each string can use either, and you can switch in **Configure → Connection**.

## Designing a pattern

Each string gets a **Color Designer** device. Its page has everything you need:

| Control | What it does |
|---|---|
| **Effect** | **Solid** or one of the branded app's effects (see [Effects](#effects)), in alphabetical order |
| **Color 1 – Color 6** | Home Assistant's normal color picker. Choose any RGB color, or a white: 2700K, 3000K, 4000K, 5000K or 6000K. Each color's on/off switch decides whether the design uses it: every effect sends the colors that are on, in order, Color 1 first. At least one must be on. |
| **Speed**, **Pattern brightness** | How fast animated effects move, from 10 (slowest) to 1000 (fastest) as in the app, and how bright (1–100%) |
| **Generated value** | The exact value **Preview on lights** would send for the current design, updated as you change things. If the design isn't complete it says what's missing. |
| **Current value** | The value the string reports it is showing: tuya-local's **Scene** entity, or with LocalTuya the scene select's `raw_state` (unknown if no select is set). Updates as soon as that changes, and is read again every 60 seconds. Its attributes say whether it matches Generated value and which saved pattern it is, if any. |
| **Preview on lights** | Sends the current design to the string without saving it |
| **Pattern name** + **Save pattern** | Saves the design into the pattern picked in **Custom pattern**: its effect, colors (how many and which), speed and brightness. Change **Pattern name** first to rename it. With no pattern picked, saves a new one. |
| **Save as new pattern** | Saves the design as a new pattern under **Pattern name**, keeping the one it was made from. To duplicate a pattern: pick it, change what you like, type a new name, press this. |
| **Delete pattern** | Deletes the saved pattern whose name is in **Pattern name** |
| **Custom pattern** | Sends a saved pattern to the lights and loads it back into the controls, name included, so you can change, rename, duplicate or delete it. Every string starts with the Tuya app's white presets: **2700k**, **3000k**, **4000k** and **5000k**. |

The color controls show up as lights in Home Assistant so you get the color wheel, but they are
design settings only. They never switch your real lights, and "turn off all lights" in an area
doesn't touch them.

Saved patterns are shared by every string with the same number of LEDs: save a pattern on one
24-LED string and every 24-LED string has it; the same goes for 12-LED strings. Editing or deleting
a pattern changes it on all of them, and a new string starts with its group's list.

Saved patterns can also be added, edited, duplicated or deleted from **Settings → Devices & services →
Enbrighten Cafe Lights Color Designer → Configure**. Use **Custom pattern** in automations like any
other select.

## Changes

See [CHANGELOG.md](CHANGELOG.md). Each version's entry is also its GitHub release notes, which
HACS shows when you update.

## Install

### LocalTuya or tuya-local

The designer doesn't talk to the lights itself: it sends through an integration that already
controls them. Either works, and each string can use a different one.

| | LocalTuya | tuya-local |
|---|---|---|
| How values are sent | `localtuya.set_dp` to datapoint 106 | Sets the string's **Scene** text entity (datapoint 106) |
| **Current value** | Read from a LocalTuya select on datapoint 106, if you pick one; otherwise unknown | Read from the Scene entity |
| Extra setup | None | Add the Scene entity to tuya-local's device file (below), until tuya-local includes it |

If you have both installed with the same lights, you choose per string when you add it, and can
switch later (see [Switching](#switching-between-localtuya-and-tuya-local)). Tuya devices accept
only a few local connections at a time, so if a string drops out or shows unavailable, disable it
in the integration you aren't using.

### Using tuya-local: add the Scene entity

tuya-local's device file for these lights reads datapoint 106 only as the light's `mode`
attribute, so there is nothing to send to. Add a text entity for it. This is the same change
proposed to tuya-local, so the entity will match once tuya-local includes it:

1. Open `/config/custom_components/tuya_local/devices/enbrighten_cafe_stringlights.yaml` on your
   Home Assistant.
2. Under `entities:`, find the first entity, the `light`, whose last datapoint is `id: 106` with
   `name: mode`. Directly after it, before `- entity: time`, add the `text` entity shown here
   (the lines around it are the file's own, for placement):

   ```yaml
   entities:
     - entity: light
       icon: "mdi:led-strip"
       dps:
         - id: 20
           type: boolean
           name: switch
         - id: 28
           type: string
           optional: true
           name: control_data
         - id: 106
           type: string
           optional: true
           name: mode
     - entity: text
       translation_key: scene
       category: config
       dps:
         - id: 106
           type: string
           optional: true
           name: value
           range:
             min: 10
             max: 255
     - entity: time
       translation_key: timer
   ```

   Keep the indentation exactly as shown: `- entity: text` lines up with `- entity: light`.
3. Restart Home Assistant.
4. Each string's tuya-local device now has a **Scene** entity under **Configuration**,
   showing the string's current value.
5. To test it, type a value you know into one string's Scene entity, such as
   `ff00012c03e80#21308048` (6000K white). The string should change.

A tuya-local update replaces this file, so make the change again after updating tuya-local,
until a release includes the Scene entity.

If you added an earlier version of this entity with `name: Scene value`, replace it with the
one above. After the restart, each string has a new **Scene** entity and the old **Scene value**
one is left unavailable: re-pick the new one in each designer's **Configure → Connection**, then
delete the old entity from the tuya-local device.

### Adding the designer

**With HACS:** HACS → ⋮ → Custom repositories → add
`https://github.com/bmmiller/ha-enbrightencafelights-color-designer` as an *Integration*, install it,
then restart and continue from step 3.

**By hand:**

1. Copy `custom_components/enbrightencafelights_color_designer` into `/config/custom_components/` on your
   Home Assistant.
2. Restart Home Assistant.
3. Go to **Settings → Devices & services → Add integration → Enbrighten Cafe Lights Color Designer**.
4. Choose the integration that has your string:
   - **LocalTuya:** pick the string's LocalTuya device. The scene datapoint is 106 on these
     lights. Optionally pick a LocalTuya select on that datapoint; it's only used to read
     **Current value**.
   - **tuya-local:** pick the string's **Scene** text entity (see above).
5. Say how many LEDs the string has.
6. Open the new **Color Designer** device and start designing.

Repeat step 3 for each string. A string can only be added once, whichever integration it's
added through.

### Switching between LocalTuya and tuya-local

**Settings → Devices & services → Enbrighten Cafe Lights Color Designer → Configure →
Connection**: pick the integration, then the same string's device (LocalTuya) or Scene
entity (tuya-local). Your patterns, the design on the device page and the string's entities
stay as they are. The other integration's choice is remembered, so switching back only needs
the same pick again. Strings added before 2026.12.9 use LocalTuya until you switch them.

## Effects

The names are the ones the branded app uses. Every effect sends the colors that are switched on
(1 to 6).

| Effect | Code | | Effect | Code |
|---|---|---|---|---|
| Blocking | `ff0c` | | Shimmer | `ff15` |
| Chain | `ff0b` | | Shuffle | `ff0d` |
| Chase | `ff05` | | Solid | `ff00` |
| Collide | `ff10` | | Stacking | `ff0a` |
| Dancing | `ff11` | | Strobe | `ff02` |
| Drift | `ff13` | | Thunderstorm | `ff14` |
| Fade Shift | `ff07` | | Twinkle | `ff01` |
| FadeMelt | `ff16` | | Wave | `ff06` |
| Flame | `ff09` | | Wave Chase | `ff04` |
| Lighting | `ff08` | | | |
| Morph | `ff12` | | | |
| Pulse | `ff03` | | | |

12-LED strings offer **Solid** only: it is the only effect seen there in this form so far. Existing
18-LED strings also offer only Solid; new 18-LED strings can't be set up, because their format
hasn't been seen.

Saved patterns from earlier versions send exactly the same value as before. Static patterns are now
Solid. Patterns that send one of the effect codes above now show that effect. Patterns that send
any other effect code (the Tuya app's built-in palettes, 12-LED animations), or a color code that
is neither RGB nor one of the five whites (such as `9641a082` from the 12-LED scenes), still work
from **Custom pattern** and can be deleted, but can't be edited.

## Services

```yaml
# Try something without saving it
action: enbrightencafelights_color_designer.apply
data:
  entity_id: select.patio_string_lights_kitchen_color_designer_custom_pattern
  effect: wave
  colors: ["#0000ff", "#ff4600"]
  brightness: 80

# Any effect code, with up to 6 colors
action: enbrightencafelights_color_designer.apply
data:
  entity_id: select.patio_string_lights_kitchen_color_designer_custom_pattern
  effect: raw
  header: "0700"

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

- **Effect:** 4 hex characters on 24-LED strings, 2 on 12-LED strings (Solid is `ff00` on both).
  The branded app's effects are `ff` followed by the effect number.
- **Brightness:** 0–1000.
- **Colors:** 1 to 6. The digit before them is the number of colors minus one. An RGB color is
  written as `00RRGGBB`. Whites use fixed tokens copied from the Tuya app.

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
