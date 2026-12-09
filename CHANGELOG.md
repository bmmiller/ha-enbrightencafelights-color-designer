# Changelog

Versions are `YEAR.MONTH.N`. Each entry below becomes the notes of its GitHub release, which is
what HACS shows when you update.

## 2026.12.6 - 2026-12-09

- Every string now starts with four saved patterns, the Tuya app's white presets:
  **2700k**, **3000k**, **4000k** and **5000k**. They send exactly the values from the Tuya app.
- Strings you already set up get them once, at the top of the **Custom pattern** list. If you
  already have a pattern with one of those names, yours is kept. Delete any you don't want; deleted
  ones don't come back.
- 18-LED strings don't get them, because their value format isn't known yet.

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
