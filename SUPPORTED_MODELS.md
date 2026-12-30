# Supported Dreo Models

This document lists all Dreo device models that have been tested and confirmed to work with this Home Assistant integration.

## Fans

### Tower Fans (DR-HTF Series)

- DR-HTF001S
- DR-HTF002S
- DR-HTF004S
- DR-HTF005S
- DR-HTF006S (TF306S)
- DR-HTF007S
- DR-HTF008S
- DR-HTF009S
- DR-HTF010S (MC710S) supports fixed horizontal positioning from −60° to 60° when the fan reports `hangleadj`.
- DR-HTF011S
- DR-HTF017S
- DR-HTF018S
- DR-HTF021S
- DR-HTF024S
- DR-HTF518S

### Air Circulators

#### DR-HAF Series
- DR-HAF001S
- DR-HAF003S
- DR-HAF004S

#### DR-HBF Series (Box Fans)
- DR-HBF002S (532S)

#### DR-HPF Series
- DR-HPF001S
- DR-HPF002S
- DR-HPF004S
- DR-HPF005S
- DR-HPF007S
- DR-HPF008S
- DR-HPF015S
- DR-HPF017S — pan/tilt (`fixedconf`) uses an **8.0s** inter-command settle delay
  (`fixed_conf_settle_seconds` in device model metadata; empirically tuned to this
  model’s motor travel — other models can set their own independently). This
  prevents rapid horizontal/vertical angle updates from stacking while the head
  is moving. Enable diagnostic entities to self-tune: **Angle Settle Pending**
  (shows reported / commanded / pending_target / settle_remaining_seconds) and
  **Angle Settle Delay** (runtime-tunable seconds; session-only until reload).
  Rejected angle commands are logged (no auto-retry): recalibrate pan/tilt in the
  Dreo app (device settings / calibration), then reload this integration if Home
  Assistant stays out of sync. Other air-circulator models default to no settle
  delay.
- DR-HPF020S
- DR-HPF025S

### Ceiling Fans (DR-HCF Series)

- DR-HCF001S
- DR-HCF002S
- DR-HCF003S
- DR-HCF007S (CF521S RGBIC)
- DR-HCF008S (CF513S RGBIC)
- DR-HCF010S (CF510S RGBIC)
- DR-HCF521S (CLF521S)

### Air Purifiers (DR-HAP Series)

- DR-HAP001S
- DR-HAP002S
- DR-HAP003S — Auto command varies by firmware. Adaptive Brightness is available when the device advertises and reports light detection.
- DR-HAP005S (505S/New 505S) — Auto and the Ambient Light switch depend on the controls reported by the device.
- DR-HAP007S (337S/337AS)
- DR-HAP008S
- DR-HAP009S (539S/539AS) — read-only filter life sensor (%)
- DR-HAP010S (530S) — filter life sensor and RGBIC ambient ring ([530S RGB color notes](#dr-hap010s-530s-rgbic-color))

## Humidifiers (DR-HHM Series)

- DR-HHM001S
- DR-HHM003S (HM713S/813S)
- DR-HHM004S
- DR-HHM005S (735S/835S) — checks for missing state updates after five seconds and checks again around 15 seconds if the cloud has yet to reflect the command.
- DR-HHM006S
- DR-HHM010S (320S/420S) — Auto, Normal (Manual in the Dreo app), and Sleep modes
  - Use the Dreo app to reset the cleaning counter.
- DR-HHM014S (HM774S)
- DR-HHM015S (HM755S)
- DR-HHM021S (311S 2nd Gen) — Auto, Normal (Manual in the Dreo app), and Sleep modes; ambient ring on/off

## Dehumidifiers(DR-HDH Series)

- DR-HDH001S
- DR-HDH002S
- DR-HDH003S
- DR-HDH004S (733S/764S) — added from diagnostics, awaiting owner confirmation ([#936](https://github.com/JeffSteinbok/hass-dreo/issues/936))
- DR-HDH005S

## Space Heaters

### DR-HSH Series
- DR-HSH003S
- DR-HSH004S
- DR-HSH006S
- DR-HSH009S
- DR-HSH009AS
- DR-HSH010S (OH310S)
- DR-HSH011
- DR-HSH011S (OH521S)
- DR-HSH016S (Tower Fan & Heater 706S)
- DR-HSH041S (711S) — added from diagnostics, awaiting owner confirmation ([#928](https://github.com/JeffSteinbok/hass-dreo/issues/928))
- DR-HSH017S
- DR-HSH034S
- DR-HSH040S (720S)
- DR-HSH045S (315S) — thermostat and ambient RGB light ([#1018](https://github.com/JeffSteinbok/hass-dreo/issues/1018))

### WH Series
- WH517S
- WH714S
- WH719S
- WH739S

## Air Conditioners (DR-HAC Series)

- DR-HAC005S
- DR-HAC006S

## Cookers (ChefMaker)

- DR-KCM001S

## Evaporative Coolers (DR-HEC Series)

- DR-HEC002S
- DR-HEC005S (TurboCool Misting Fan 765S, 12 fan speeds)
- DR-HEC006S (DR-HEC516S TurboCool Misting Fan 516S)

---

## DR-HAP010S (530S) RGBIC color

Home Assistant exposes the 530S ambient ring as an RGB light with effect selection. The effect
list includes **Constant (segments)**, which activates the segment design previously configured
and saved in the DREO app. The `segment_colors` attribute on the RGB light reports the saved
colors in catalog order, regardless of the active effect or selected whole/segment mode. Use
the `dreo.set_rgbic_segments` action to edit them by selecting the 530S and providing one
`#RRGGBB` color per segment.
The 530S requires exactly 17 colors, one for each segment, in catalog order.

For the 530S, RGBIC effect names are loaded in the language configured in Home Assistant. After
changing that language, reload the integration or restart Home Assistant. Automations, scripts,
and scenes that refer to effects by name may need their names updated. The special name
`indicator` and the `(segments)` suffix remain in English.

Selecting an RGB color edits the existing **Constant** effect through the DREO catalog and uses
the uniform ring color. Selecting **Constant** also restores uniform mode. Both operations
preserve the saved segment color list, which can be selected again with **Constant (segments)**.

## Model Not Listed?

If you have a Dreo device that's not listed here, please [open an issue](https://github.com/JeffSteinbok/hass-dreo/issues) with the following information:

- Model number (in the format above)
- Device type (fan, heater, etc.)
- Number of speeds supported (for fans)
- Whether oscillation is supported
- What preset modes are available
- Any special features

When adding support for a model, add or update its entry here and its row in [DEVICE_OWNERS.md](DEVICE_OWNERS.md). Record the GitHub username of the requester or tester and link to the issue or PR that documents their involvement. See the [contribution guide](CONTRIBUTING.md) for the full workflow.
