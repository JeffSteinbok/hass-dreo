"""Read optional Dreo controls metadata without trusting its shape."""

from collections.abc import Iterator
import logging
import re

from .constant import PRESET_MODE_STRINGS

_LOGGER = logging.getLogger(__name__)


def controls_conf(details: dict) -> dict:
    """Older devices may omit the configuration or send a template alone."""
    conf = details.get("controlsConf")
    return conf if isinstance(conf, dict) else {}


def objects(items) -> list[dict]:
    """Skip invalid entries without losing adjacent valid controls."""
    return [item for item in items if isinstance(item, dict)] if isinstance(items, list) else []


def speed_limits(control: dict) -> tuple[int, int] | None:
    """Read the first two entries only if both endpoints are valid."""
    items = control.get("items")
    if not isinstance(items, list) or len(items) < 2 or not all(isinstance(item, dict) for item in items[:2]):
        return None
    low, high = items[0].get("value"), items[1].get("value")
    if type(low) is int and type(high) is int and low <= high:
        return low, high
    return None


def mode_items(details: dict, group: str = "Mode") -> Iterator[tuple[dict, bool]]:
    """Yield menu choices first, then the more specific scheduled commands."""
    conf = controls_conf(details)
    for control in objects(conf.get("control")):
        if control.get("type") == group:
            for item in objects(control.get("items")):
                yield item, False
        elif control.get("type") == "Manual":
            yield control, False

    schedule = conf.get("schedule")
    if isinstance(schedule, dict):
        for item in objects(schedule.get("modes")):
            yield item, True


def numeric_modes(details: dict, fallback: list[tuple[str, int]] | None, group: str = "Mode") -> list[tuple[str, int]] | None:
    """Resolve fan and humidifier preset names to their advertised values."""
    modes = {}
    for item, _ in mode_items(details, group):
        title = item.get("text") or item.get("title")
        value = item.get("value")
        if type(value) is not int or value < 0:
            continue
        # Menu items without a cmd can still name presets on older devices,
        # but cannot safely replace a known model mapping.
        if item.get("cmd") not in ("mode", "windtype") and (fallback or "cmd" in item):
            continue
        if isinstance(title, str) and title:
            modes[PRESET_MODE_STRINGS.get(title, title)] = value
    _LOGGER.debug("Advertised numeric presets for %s: %s", details.get("model"), modes)
    if fallback:
        # Preserve the model's supported set and ordering. A partial remap
        # that assigns two names the same value cannot be read back safely.
        merged = [(name, modes.get(name, value)) for name, value in fallback]
        return merged if len({value for _, value in merged}) == len(merged) else fallback
    return sorted(modes.items(), key=lambda pair: pair[1]) or None


def purifier_modes(details: dict) -> dict[str, str | None]:
    """Keep stable HA preset names while retaining exact string commands."""
    commands = {}
    for item, scheduled in mode_items(details):
        value = item.get("value")
        if not isinstance(value, str) or not re.fullmatch(r"[a-z][a-z0-9_]*(?:-[a-z0-9_]+)*", value):
            continue
        if "cmd" not in item and not scheduled:
            commands.setdefault(value, None)
            continue
        if item.get("cmd") != "mode":
            continue
        # A menu's plain "auto" is only a label on some HAP003S MCUs.
        # An explicit schedule command (or a specific menu variant) wins.
        name = value.partition("-")[0]
        commands[name] = None if value == "auto" and not scheduled else value
    return commands


# Only accept known boolean title/command pairs. Other preferences include
# numeric display levels, settings pages and calibration actions.
_TOGGLES = {
    "device_control_light": ("display_light", ("ledalwayson", "lighton", "ledkepton")),
    "dev_ctrl_heater_display": ("display_light", ("lighton", "ledkepton")),
    "device_fans_mode_auto_display": ("display_auto_off", ("ledalwayson", "ledkepton", "lighton")),
    "dev_ctrl_ambient_light": ("ambient_light", ("rgbalwayson",)),
    "device_control_panelsound": ("panel_sound", ("muteon", "voiceon")),
    "dev_ctrl_audio_feedback": ("panel_sound", ("muteon",)),
    "device_control_childlock": ("childlockon", ("childlockon",)),
    "device_control_lightdetection": ("adaptive_brightness", ("lightsenon", "lightsensoron")),
    "dev_ctrl_open_win_dect": ("window_detection", ("winopenon",)),
}


def preference_toggles(details: dict) -> dict[str, dict]:
    """Map advertised commands to local translation keys and polarity."""
    toggles = {}
    for item in objects(controls_conf(details).get("preference")):
        title, cmd, reverse = item.get("title"), item.get("cmd"), item.get("reverse")
        if not isinstance(title, str) or title not in _TOGGLES or not isinstance(reverse, bool):
            continue
        key, commands = _TOGGLES[title]
        if cmd in commands:
            toggles.setdefault(cmd, {"key": key, "reverse": reverse})
    return toggles
