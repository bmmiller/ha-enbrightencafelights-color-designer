# Changelog

Versions are `YEAR.MONTH.N`. Each entry below becomes the notes of its GitHub release, which is
what HACS shows when you update.

## 2026.12.9 - 2026-12-09

- Works with **tuya-local** as well as LocalTuya. Each string uses one of them: tuya-local
  sends by setting the string's **Scene value** text entity and reads **Current value** from it;
  LocalTuya works as before.
- **Configure** has a new **Connection** option to switch a string between LocalTuya and
  tuya-local. Patterns, the design on the device page and the string's entities stay as they are.
- Adding a string now starts by choosing LocalTuya or tuya-local. With LocalTuya you pick the
  device (the scene datapoint defaults to 106); a LocalTuya select is optional and only used for
  **Current value**.
- **Current value** has a new `connection` attribute saying which integration it reads from.
- tuya-local's device file for these lights needs a Scene value text entity on datapoint 106; the
  README has the lines to add until tuya-local includes them.
- Strings set up with earlier versions keep using LocalTuya until you switch.
- The designer is now listed under **Settings → Devices & services → Integrations** instead of
  the **Helpers** tab. Your strings, patterns and entities are unchanged.

## 2026.12.8 - 2026-12-09

- Edit saved patterns on the device page: pick one in **Custom pattern**, change the effect, the
  colors (how many and which), speed or brightness, and press **Save pattern**. Change **Pattern
  name** first to rename it; it keeps its place in the list.
- New **Save as new pattern** button: saves the design as a new pattern under **Pattern name** and
  keeps the original, so you can build a pattern from an existing one.
- **Configure** has a new **Duplicate a pattern** option: it opens the pattern form filled in from
  the pattern you pick, named "Name copy". **Edit a pattern** already changes the name, effect and
  colors.
- Changed: after picking a pattern, typing a new name and pressing **Save pattern** now renames
  that pattern. Use **Save as new pattern** to keep both.

## 2026.12.7 - 2026-12-09

- Fixes white: the coldest end of the white picker sent `9641a082`, which isn't white (a code
  copied from the 12-LED scenes and wrongly assumed to be "bright white").
- New **6000K** white (`21308048`, from the app). The white picker now runs 2700K, 3000K, 4000K,
  5000K, 6000K. A design set to the cold end now sends 6000K.
- **Speed** now runs from 10 (slowest) to 1000 (fastest), the same range as the app, on the
  device page, in **Configure** and in the `apply` action. Older versions allowed 0. A design or
  pattern at 0 shows as 10 when you edit it; saved patterns still send exactly what they did.
- **Bright white** is removed from the Configure dialog and from the `apply` action's color names.
- Saved patterns that contain `9641a082` still send exactly what they did. They can be applied and
  deleted, but not edited, because no picker setting produces that code.

## 2026.12.6 - 2026-12-09

- Saved patterns are now shared by every string with the same number of LEDs. Save, edit or delete
  a pattern on one 24-LED string and every 24-LED string gets the change; 12-LED strings share their
  own list. A new string starts with its group's list.
- After updating, each group's existing lists are merged once. Nothing is lost: if two strings had
  different patterns with the same name, the second is kept as "Name (string name)". A pattern that
  is exactly the same on several strings appears once.
- **Effect** now lists **Solid** (formerly Static) and the branded app's effects, in alphabetical
  order: Blocking, Chain, Chase, Collide, Dancing, Drift, Fade Shift, FadeMelt, Flame, Lighting,
  Morph, Pulse, Shimmer, Shuffle, Stacking, Strobe, Thunderstorm, Twinkle, Wave and Wave Chase.
  12-LED strings offer Solid only.
- Up to six colors: **Color 1** to **Color 6**. Each color's on/off switch decides whether it's
  used, for every effect. The 1-, 2- and 3-color Static options are now just **Solid**.
- **Advanced** and **Effect code (advanced)** are removed. The `apply` action still accepts
  `effect: raw` with `header` for any effect code.
- Saved patterns send the same values as before. Static patterns become Solid, and patterns on one
  of the new effect codes show that effect. Patterns on any other effect code (built-in palettes,
  12-LED animations) still work from **Custom pattern** and can be deleted, but can't be edited in
  **Configure**.
- The design you were working on carries over. If it was on Advanced, it moves to the effect with
  that code, or to Solid.
- New strings can be set up as 24 or 12 LEDs; 18 is no longer offered.
- Every string now starts with four saved patterns, the Tuya app's white presets:
  **2700k**, **3000k**, **4000k** and **5000k**. They send exactly the values from the Tuya app.
- Strings you already set up get them once, at the top of the **Custom pattern** list. If you
  already have a pattern with one of those names, yours is kept. Delete any you don't want; deleted
  ones don't come back.
- 18-LED strings don't get them, because their value format isn't known yet.
- The 2026.12.5 note about a one-time reload no longer applies: Effect code is removed instead.

## 2026.12.5 - 2026-12-09

- **Effect** now offers four options: **Static (solid, colors spread along the string)**,
  **Static (2 colors, alternating along the string)**, **Static (3 colors, alternating along the
  string)** and **Advanced: use the effect code**. The Static options send effect `ff00` with
  exactly 1, 2 or 3 colors.
- **Color 1-3** follow the effect: colors it doesn't use show as unavailable, and picking an effect
  switches on the colors it uses. Advanced uses every color that is switched on.
- **Effect code (advanced)** is now enabled, and available only when Effect is Advanced.
- New **Delete pattern** button in Configuration: deletes the saved pattern named in **Pattern
  name**. Picking a pattern in **Custom pattern** fills in its name.
- New **Current value** sensor: the value LocalTuya reports for the string, updated as soon as it
  changes and re-read every 60 seconds. Its attributes say whether it matches **Generated value**
  and which saved pattern it is.
- **Generated value** shows exactly what **Preview on lights** would send, or what's missing.
- Designs and patterns that used the old animation and built-in effects become Advanced with the
  same effect code, so they send the same values as before. The `apply` action still accepts the
  old effect names.
- After updating, Home Assistant reloads the integration once, about 30 seconds after starting,
  because Effect code is switched on.

## 2026.12.4 - 2026-12-09

- Removes the empty extra device each string had since Home Assistant 2026.10 (a copy of the
  LocalTuya light, left over from 2026.12.1).
- The Color Designer device now shows **Connected via** the real LocalTuya light.
- Stray devices of this integration can be deleted from the device page.

## 2026.12.3 - 2026-12-08

- Integration icon, with a dark-theme version, on the Integrations page and device pages.

## 2026.12.2 - 2026-12-08

- Design patterns on the Color Designer device page: **Effect**, **Color 1-3** (color wheel or
  white temperature), **Speed**, **Pattern brightness**, **Pattern name**, **Preview on lights**,
  **Save pattern** and a **Generated value** sensor.
- Picking a saved pattern in **Custom pattern** sends it and loads it into the controls.

## 2026.12.1 - 2026-12-08

- First release: build scenes for 12- and 24-LED Tuya cafe string lights controlled through
  LocalTuya, from an effect, up to 3 colors (white temperatures or RGB), speed and brightness.
- Patterns are managed in the integration's **Configure** dialog and sent with
  `localtuya.set_dp`.
- Actions: `apply`, `send_raw` and `export_options`.
