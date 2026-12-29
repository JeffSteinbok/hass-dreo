# Dreo Smart Device Integration for Home Assistant (Community)

[![Install on Home Assistant](https://img.shields.io/badge/Home%20Assistant-Install-03A9F4?style=flat&logo=homeassistant&logoColor=white)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=JeffSteinbok&repository=hass-dreo&category=integration)
[![Latest stable release](https://img.shields.io/github/v/release/JeffSteinbok/hass-dreo?style=flat&logo=github&label=Release)](https://github.com/JeffSteinbok/hass-dreo/releases/latest)

[![CI Validation](https://github.com/JeffSteinbok/hass-dreo/actions/workflows/ci.yaml/badge.svg)](https://github.com/JeffSteinbok/hass-dreo/actions/workflows/ci.yaml)
[![Release Automation](https://github.com/JeffSteinbok/hass-dreo/actions/workflows/prepare-release.yaml/badge.svg)](https://github.com/JeffSteinbok/hass-dreo/actions/workflows/prepare-release.yaml)
[![PyPI](https://img.shields.io/pypi/v/pydreo-community?label=pydreo-community)](https://pypi.org/project/pydreo-community/)

> [!WARNING]
> **Can't update from Home Assistant 2026.11+? ("The dreo directory belongs to dreo-team/hass-dreoverse")**
> If you installed the official Dreo integration (`dreo-team/hass-dreoverse`) before upgrading to Home Assistant 2026.11, Marketplace may still think it's installed and block updates to this integration. This is a Home Assistant bug ([home-assistant/core#190454](https://github.com/home-assistant/core/issues/190454), [proposed fix](https://github.com/home-assistant/core/pull/193106)). Users have confirmed this one-time workaround:
>
> 1. Make a full Home Assistant backup.
> 2. Open `http://<your-home-assistant>/config/integrations/integration/marketplace` (Marketplace is a system integration, so it isn't listed under Devices & services) and choose **⋮ → Disable**.
> 3. Edit `/config/.storage/marketplace.repositories` (e.g. with the Studio Code Server add-on or SSH; the File editor add-on hides `.storage` unless you remove it from its `ignore_pattern`). Find the entry whose `"full_name"` is `"dreo-team/hass-dreoverse"` and change its `"installed"` value to `false`. Keep the JSON valid.
> 4. Go back to the same page and **Enable** Marketplace, then update Dreo as usual.
>
> If that doesn't take, make the same edit with Home Assistant core stopped (`ha core stop`, edit, `ha core start`) from a real SSH client, not the web Terminal. **Don't uninstall the official Dreo entry in Marketplace**: it would delete this integration's files. Background and discussion: [#992](https://github.com/JeffSteinbok/hass-dreo/issues/992).

<p align="center">
  <img src="custom_components/dreo/brand/logo@2x.png" alt="Dreo" width="300">
</p>

Community Home Assistant integration for Dreo brand smart devices. Currently supports most models of fans, air conditioners, humidifiers, dehumidifiers, space heaters, air purifiers, and evaporative coolers, as well as ChefMaker. I do not work for Dreo; just something I'm doing for fun.

> [!IMPORTANT]
> I only personally own 2 Dreo devices; a tower fan and an air circulator. You'll notice that this project supports way more devices than that. The only way I can continue to do that is if people provide logs and diagnostics when they report issues. Please do your best to fill out the issue template so I can debug.


## hass-dreo vs. the Official Dreo Integration (hass-dreoverse)

Dreo also maintains an [official Home Assistant integration](https://github.com/dreo-team/hass-dreoverse). Available entities and controls depend on the model.

| | **hass-dreo** (community) | **hass-dreoverse** (official) |
|---|---|---|
| API and state updates | Dreo mobile app API with WebSocket push | Dreo Open API (`pydreo-cloud`) with 15-second cloud polling |
| Device families | Fans (tower, ceiling and air circulators), heaters, ACs, humidifiers, dehumidifiers, air purifiers, evaporative coolers and ChefMaker | Fans (tower, ceiling and air circulators), heaters, ACs, humidifiers, dehumidifiers, air purifiers and evaporative coolers |
| Home Assistant entity platforms | 10, including binary sensors and buttons | 8 |
| Sensors and diagnostics | 18 sensor and 5 binary-sensor definitions, including PM2.5, filter life, energy, water level and heater faults | Model-configured sensors, including temperature and humidity |
| Switches and timers | 20 feature switch definitions plus a ChefMaker switch. Examples include warm mist, oscillation and schedules. Also exposes auto-on and auto-off timers. | Model-configured switches, with explicit handling for LED, light sensor and mute controls |
| Lighting | Ceiling-fan RGB and RGBIC effects, color-temperature main lights, ambient rings on humidifiers and evaporative coolers, 315S heater RGB, DR-HPF008S atmosphere light with effects (animation speed except on the X3 revision), DR-HPF025S atmosphere light with effects and animation speed, and 530S whole-ring RGB with effects and editable segment colors | RGB with brightness on supported air circulators, ceiling fans, humidifiers and evaporative coolers, with Breath and Circle effects and animation speed where available. Also supports color-temperature ceiling-fan lights. |
| Fan angles | Fixed horizontal/vertical angles, four-edge oscillation boundaries, 3D angle presets and pan/tilt buttons on supported models | Fixed angles and oscillation ranges with separate controls for each device angle mode (single, paired, four-edge and combined) on supported models |

Compared against hass-dreoverse v2.2.1 and hass-dreo main as of December 5, 2026.

**tl;dr** — Both cover the same major device families, with ChefMaker also available in hass-dreo. The community integration offers WebSocket updates, more entity platforms, timers and 530S RGBIC segment control. The official integration offers per-mode fan angle controls and RGB animation speed on more models.

You can purchase these devices from Amazon: [Dreo Fans on Amazon](https://www.amazon.com/gp/search?ie=UTF8&tag=jeffsteinbok-20&linkCode=ur2&linkId=264bf9285db76a172f81bad93760d162&camp=1789&creative=9325&index=hpc&keywords=Dreo%20Smart%20Fan)

This integration is based on the engineering that Gavin Zyonse did for the HomeBridge integration here: <https://github.com/zyonse/homebridge-dreo>.

> This documentation is intended to be accurate for the branch/tag it's in. If you are installing a specific version (including latest) of the integration, please change current viewing tag in GitHub to see the matching documentation.

## Interested in Contributing?

I'm always happy to have people add features via Pull Request. More info on how to capture network traces and what not can be found on: [Contributing](CONTRIBUTING.md).

## Testing Unreleased Fixes

Want to help test a bug fix before it's officially released? See **[Testing Unreleased Fixes](TESTING_UNRELEASED.md)** for instructions on installing from branches or pull requests.

## Table of Contents

- [Compatibility](#compatibility)
- [Installation](#installation)
- [Community dashboard card for fans](#community-dashboard-card-for-fans)
- [Troubleshooting login and setup](#troubleshooting-login-and-setup)
- [Options](#options)
- [Debugging](#debugging)
- [Adding Support for New Devices](#adding-support-for-new-devices)

## Compatibility

Home Assistant 2025.10.0 or newer is required.

This integration supports the following device types:

| Device Type | Model Prefix(es) |
| ----------- | ---------------- |
| Tower Fans | DR-HTF |
| Air Circulators | DR-HAF, DR-HPF |
| Ceiling Fans | DR-HCF |
| Air Purifiers | DR-HAP |
| Space Heaters | DR-HSH, WH* |
| Air Conditioners | DR-HAC |
| Humidifiers | DR-HHM |
| Dehumidifiers | DR-HDH |
| Cookers (ChefMaker) | DR-KCM |
| Evaporative Coolers | DR-HEC |

**[View complete list of tested models →](SUPPORTED_MODELS.md)**

**[Space Heater Documentation →](HEATERS.md)** - Learn about heater-specific features, thermostat controls, and the 24-hour remote control timeout.

### Supported Entity Types

Depending on your device model and capabilities, the integration creates the following Home Assistant entities:

- **Fan** - Primary fan control (speed, oscillation, preset modes)
- **Climate** - For heaters and air conditioners (temperature control, modes)
- **Humidifier** - For humidifiers and dehumidifiers
- **Light** - Display lights and main lights (on/off, brightness, color temperature when supported)
- **RGB Light** - Atmosphere/ambient lights for ceiling fans and air circulators (RGB color control)
- **Switch** - Individual device features (child lock, oscillation, mute, etc.)
- **Sensor** - Temperature, humidity, and other sensor readings
- **Number** - Adjustable numeric settings
- **Binary sensor** - Status flags (e.g. water empty, heater safety faults; diagnostic settle-pending for some air circulators)
- **Button** - One-shot actions (pan/tilt nudges for air circulators, filter life reset for supported humidifiers and air purifiers)

### Air circulator pan/tilt (fixedconf) notes

Some air circulators (notably **DR-HPF017S**) rate-limit successive pan/tilt (`fixedconf`)
commands so rapid horizontal/vertical updates do not stack while the head is moving.
See **[SUPPORTED_MODELS.md](SUPPORTED_MODELS.md)** for the model-specific settle delay.

**Diagnostic entities** (disabled by default; enable under the device’s entity list):

| Entity | Purpose |
|--------|---------|
| **Angle Settle Pending** | On while a second angle command is queued; attributes show `reported`, `commanded`, `pending_target`, and settle timing |
| **Angle Settle Delay** | Runtime-tunable settle seconds for self-tuning (session-only until reload) |

If logs show a **rejected angle** command, recalibrate pan/tilt in the Dreo app (device
settings / calibration), then reload this integration if Home Assistant stays out of sync.

### DR-HAP010S (530S) RGB color

Home Assistant exposes the 530S ambient ring's **Constant** effect and a **Constant (segments)**
variant. Selecting **Constant (segments)** activates the segment design previously configured
and saved in the DREO app. The `segment_colors` light attribute reports the ordered saved
colors, regardless of the active effect or whole/segment mode. The `dreo.set_rgbic_segments`
action edits them; select the 530S and provide one `#RRGGBB` value per segment. For example:

```yaml
action: dreo.set_rgbic_segments
data:
  device_id: "SELECTED_DEVICE_ID"
  colors:
    - "#ff0000"
    - "#00ff00"
```

The 530S requires exactly 17 colors, one for each segment, in catalog order.

Selecting an RGB color or **Constant** uses the uniform ring color and preserves the saved
segment colors.
See
**[SUPPORTED_MODELS.md](SUPPORTED_MODELS.md#dr-hap010s-530s-rgbic-color)** for details.

## Installation

### Marketplace (Recommended)

Use these steps on Home Assistant 2026.11 or newer.

1. Open **Settings → Marketplace**. The first time, read the notice and select **I understand the risks and agree**.
2. Search for **Dreo** and select **Dreo Smart Device Integration** from `JeffSteinbok/hass-dreo`.
3. Select **Install** to open the Dreo setup flow immediately. See [Initial Configuration](#initial-configuration) if you need it later. Restart Home Assistant after updates.

### Manually

Copy the `dreo` directory into your `/config/custom_components` directory, then restart your HomeAssistant Core.

## Initial Configuration

1. In HA, open `Settings`
2. Click `Devices & services`
3. Click `Add integration` (blue button at the bottom right of the screen)
4. Search `Dreo` and select it
5. Enter your `Dreo` username & password (same login you use on the Dreo app)
6. If your Dreo account is registered in Europe, pick **Europe** from the Region dropdown. Most users can leave this on **Auto-detect**.

You can add multiple Dreo accounts by repeating these steps. If a device is shared
between accounts, whichever account finishes loading first manages it. This can
change after a restart. Reload another account after unloading the managing account
to make that account manage the shared device.

## Community dashboard card for fans

[Dreo Card](https://github.com/KindOfNerdy/dreo-card) is an optional dashboard card maintained separately by KindOfNerdy.
Depending on your Dreo fan model, you can adjust speed, mode and oscillation.
Follow the card’s [installation instructions](https://github.com/KindOfNerdy/dreo-card#installation), then select your fan in the visual editor or set `device_id` in YAML.

## Troubleshooting login and setup

If you can't sign in or finish setup, check the following:

1. Select the region where your Dreo account is registered. Start with **Auto-detect**, or choose **Europe** for a European account and **North America** for a North American account.
2. Verify that you can sign in to the Dreo app with the same email and password. If you normally sign in with Apple or Google, the integration requires a Dreo account password. If you haven't set one, try the Dreo app's password reset with the email registered to your Dreo account.
3. If setup still fails, enable [Dreo debug logging](#debugging), restart Home Assistant, and retry setup. You can [download the full Home Assistant log](#download-the-full-logs) even when setup fails before diagnostics are available. Remove sensitive information before sharing the log.

## Options

This plugin supports configuration from the HomeAssistant UX. The following options are available.
|Option|Description|Default|
|------|-----------|-------|
|Auto-Reconnect WebSocket|Automatically reconnects if the Dreo WebSocket drops. If disabled, a dropped WebSocket stays disconnected until you reload the integration or restart Home Assistant.|True|

The Dreo integration reloads automatically when you save an option change.

## Device Management

### Adding Devices

Use the manufacturer's app to set up a new device.

### Removing Devices

You can remove individual Dreo devices from Home Assistant through the UI:

1. Navigate to **Settings** → **Devices & Services**
2. Click on the **Dreo** integration
3. Click on the device you want to remove
4. Click the three-dot menu (⋮) in the top right
5. Select **Delete**
6. Confirm the deletion

The device will be removed from Home Assistant but will remain in your Dreo account. If you reload the integration or restart Home Assistant, the device will be re-discovered and added back automatically.

## Debugging

> [!IMPORTANT]
> This has changed in v1.6.3 to use HA/Python standard loggers.  Please review the below.

Use the **Diagnostics** feature in HomeAssistant to get diagnostics from the integration. Sensitive info should be redacted automatically.
If login or setup prevents you from downloading diagnostics, select **No** for **Can the integration be set up?** in the bug report and include debug logs from the failed attempt.

In your `configuration.yaml` file, add this:

```
logger:
    logs:
        custom_components.dreo: debug
```

Enable debug logging only for the specific loggers you need. Avoid global debug (`logger: default: debug`) when collecting logs to share, since other libraries may log sensitive request data.

Now restart HomeAssistant. Perform the actions needed to generate some debugging info.

##### Download the full logs

Note that these may contain sensitive information, so do always check before sending them to someone.

1. In HA, open `Settings`
2. Click `System`
3. Click `Logs`
4. Click `Download full log`

##### Download diagnostics (`.json` file)

1. In HA, open `Settings`
2. Click `Device & services`
3. Click `Dreo`
4. Click on the three-dot hamburger menu (next to `Configure`) and click `Download diagnostics`.

#### Enable WebSocket debugging

Dreo cloud WebSocket messages appear under `custom_components.dreo` at debug level with the logging configuration above.

## Adding Support for New Devices

Don't see your model listed above? Create an [issue](https://github.com/JeffSteinbok/hass-dreo/issues) and I'll add it.

**Please make sure to include:**

- Model number (in the format shown in [Supported Models](SUPPORTED_MODELS.md))
- Device type (fan, heater, humidifier, etc.)
- For fans: Number of speeds supported (not including "off")
- Does the device support oscillating?
- What preset modes are supported?
- Any special features (temperature display, timer, etc.)

Depending on answers, I may reach out and need you to pull some debug logs.

### Debug Logs for New Devices

1. Enable [debugging](#debugging)
2. Go to the Dreo app on your mobile device and perform the various commands you want to be able to use in HA. Dreo servers will send updates to the WebSocket that the integration is listening on.
3. Go look at the logs, you should see something like the below. Create an [issue](https://github.com/JeffSteinbok/hass-dreo/issues) and include the lines related to `pydreo`, the diagnostics `json` file, and if possible, what actions you performed in the app.

```
2023-06-29 01:02:25,312 - custom_components.dreo.pydreo - DEBUG - _transport_consume_message: {"method": "control-report", "devicesn": "EXAMPLE-SERIAL", "reported": {"windtype": 1}}
2023-06-29 01:02:25,312 - custom_components.dreo.pydreo - DEBUG - _transport_consume_message: Received message for unknown or unsupported device
```
