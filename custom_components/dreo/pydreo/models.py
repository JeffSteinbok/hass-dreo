"""Supported device models for the PyDreo library."""

from dataclasses import dataclass
from typing import Callable

from .constant import (
    HORIZONTAL_ANGLE_RANGE,
    SPEED_RANGE,
    HEAT_RANGE,
    ECOLEVEL_RANGE,
    TEMPERATURE_OFFSET_RANGE,
    COOL_RANGE,
    HEATER_HOSC_SWING_ANGLES,
    HEATER_AXIS_OSCMODE_SWING_MAP,
    TEMP_RANGE,
    TARGET_TEMP_RANGE,
    TARGET_TEMP_RANGE_ECO,
    DreoHeaterMode,
    HeaterOscillationAngles,
    HUMIDITY_RANGE,
    SWING_ON,
    SWING_OFF,
    DreoDeviceType,
    VERTICAL_ANGLE_RANGE,
    DreoACMode,
    DreoACFanMode,
    RGB_MODE_RANGE,
    RGBON_KEY,
    FIXEDCONF_SETTLE_SECONDS_KEY,
)

COOKING_MODES = [
    "Air Fry",
    "Roast",
    "Defrost",
    "Toast",
    "Reheat",
    "Bake",
    "Broil",
    "Dehydrate",
]

COOKING_RANGES = {
    "Air Fry": {"temp_range": (200, 450), "duration_range": (1, 3600)},
    "Roast": {"temp_range": (200, 450), "duration_range": (1, 3600)},
    "Defrost": {"temp_range": (100, 150), "duration_range": (1, 3600)},
    "Toast": {"temp_range": (200, 400), "duration_range": (1, 600)},
    "Reheat": {"temp_range": (200, 400), "duration_range": (1, 600)},
    "Bake": {"temp_range": (200, 400), "duration_range": (1, 3600)},
    "Broil": {"temp_range": (350, 450), "duration_range": (1, 3600)},
    "Dehydrate": {"temp_range": (100, 175), "duration_range": (1, 43200)},
}


@dataclass
class DreoDeviceDetails:
    """Represents a Dreo device model and capabilities"""

    device_type: DreoDeviceType
    """The type of device"""

    preset_modes: list[str]
    """List of possible preset mode names"""

    device_ranges: dict[str, tuple]
    """Dictionary of different ranges"""

    mode_names: list[str] | dict
    """List or dictionary of possible device mode names"""

    swing_modes: list[str]
    """List of possible swing modes"""

    cooking_modes: list[str]
    """List of possible cooking modes"""

    cooking_range: dict
    """Dictionary of different cooking ranges"""

    override_fn: Callable | None
    """Optional function called once after initial state load to apply hardware-specific overrides."""

    ambient_light_levels: tuple | None
    """Valid rgblevel values for the ambient light ring. None = not set (use default).
    Examples: (0, 2) = off/full only, (0, 1, 2) = off/low/full."""

    ambient_light_on_key: str | None
    """Override the humidifier's boolean ambient light state and command key."""

    filter_life_percent: bool | None
    """True when "lifetime" is confirmed as remaining filter life in percent.

    False explicitly leaves the sensor disabled. None is the default for models
    without a classification. Purifier fixtures with "lifetime" require a model-specific decision.
    """

    supports_filter_reset: bool
    """Whether the purifier allows writing "lifetime" to reset the filter."""

    supports_rgbic_effect_api: bool
    """Whether this model supports the RGBIC effect REST API."""

    supports_rgbic_atmosphere_light: bool
    """Whether this air circulator can report a 1–100 RGBIC atmosphere light."""

    atm_effects: dict[int, str] | None
    """Atmosphere light effects as {atmmode value: name}. None = not supported. Opt-in per model:
    the order differs between devices (DR-HCF002S has 2 = Breath and 3 = Circle)."""

    supports_rgbic_mode_light: bool
    """Whether this model supports the RGBIC mode-based ambient light controls."""

    supports_display_mode: bool
    """True if the "lightmode" key is a verified display setting (0 = off, 1 = on, 2 = auto-brightness)
    on this air circulator. Opt-in per model: other circulators report "lightmode" too, but its values
    have not been verified for them."""

    refresh_after_command: bool
    """Read back state after an ACK if this model can omit the device report."""

    supports_vertical_osc_reset: bool
    """True if the "voscreset" key is a verified vertical motor calibration command on this air circulator.
    Opt-in per model: other circulators (e.g. DR-HAF003S, DR-HPF005S) report "voscreset" too, but it has
    not been verified there."""

    sensor_light_themes: tuple | None
    """Presence-sensor light colour themes, in the order the Dreo app lists them. Each theme is a
    (batmcolor, fatmcolor) pair of packed 24-bit RGB ints that must be sent together. None = not supported."""

    def __init__(
        self,
        device_type: DreoDeviceType = None,
        preset_modes: list[str] = None,
        device_ranges: dict = None,
        mode_names: list[str] = None,
        swing_modes: list[str] = None,
        fan_modes: list[str] = None,
        cooking_modes: list[str] = None,
        cooking_range: dict = None,
        override_fn: Callable | None = None,
        ambient_light_levels: tuple | None = None,
        filter_life_percent: bool | None = None,
        supports_rgbic_effect_api: bool = False,
        supports_rgbic_atmosphere_light: bool = False,
        atm_effects: dict[int, str] | None = None,
        supports_rgbic_mode_light: bool = False,
        supports_display_mode: bool = False,
        supports_vertical_osc_reset: bool = False,
        sensor_light_themes: tuple | None = None,
        ambient_light_on_key: str | None = None,
        supports_filter_reset: bool = False,
        refresh_after_command: bool = False,
    ):
        if device_type is None:
            raise ValueError("device_type is required")

        self.device_type = device_type
        self.preset_modes = preset_modes
        self.device_ranges = device_ranges
        if self.device_ranges is None:
            self.device_ranges = {}
        self.mode_names = mode_names
        self.swing_modes = swing_modes
        self.fan_modes = fan_modes
        self.cooking_modes = cooking_modes
        self.cooking_range = cooking_range
        self.override_fn = override_fn
        self.ambient_light_levels = ambient_light_levels
        self.ambient_light_on_key = ambient_light_on_key
        self.filter_life_percent = filter_life_percent
        self.supports_filter_reset = supports_filter_reset
        self.supports_rgbic_effect_api = supports_rgbic_effect_api
        self.supports_rgbic_atmosphere_light = supports_rgbic_atmosphere_light
        self.atm_effects = atm_effects
        self.supports_rgbic_mode_light = supports_rgbic_mode_light
        self.supports_display_mode = supports_display_mode
        self.supports_vertical_osc_reset = supports_vertical_osc_reset
        self.refresh_after_command = refresh_after_command
        self.sensor_light_themes = sensor_light_themes


@dataclass
class DreoACDeviceDetails(DreoDeviceDetails):
    """Represents a Dreo Air Conditioner device model and capabilities"""

    def __init__(
        self,
        device_ranges: dict = None,
        modes: list[DreoACMode] = None,
        swing_modes: list[str] = None,
        fan_modes: list[DreoACFanMode] = None,
    ):
        super().__init__(
            device_type=DreoDeviceType.AIR_CONDITIONER,
            device_ranges=device_ranges,
            swing_modes=swing_modes,
        )
        self.modes = modes
        self.fan_modes = fan_modes


@dataclass
class DreoHeaterDeviceDetails(DreoDeviceDetails):
    """Represents a Dreo Heater device model and capabilities"""

    def __init__(
        self,
        device_ranges: dict = None,
        modes: list[DreoHeaterMode] = None,
        swing_modes: list[str] = None,
        ptc_read_only: bool = False,
        has_display_light: bool = False,
        temperature_includes_offset: bool = False,
        ambient_light_levels: tuple | None = None,
        axis_oscillation: bool = False,
        uses_integer_mode: bool = False,
        use_eco_for_heat: bool = False,
        has_ambient_light_color: bool = False,
    ):
        # Set default ranges if not provided
        if device_ranges is None:
            device_ranges = {HEAT_RANGE: (1, 3), ECOLEVEL_RANGE: (41, 95)}
        else:
            # Merge provided ranges with defaults
            default_ranges = {HEAT_RANGE: (1, 3), ECOLEVEL_RANGE: (41, 95)}
            device_ranges = {**default_ranges, **device_ranges}

        super().__init__(
            device_type=DreoDeviceType.HEATER,
            device_ranges=device_ranges,
            swing_modes=swing_modes,
            # When set, "rgbon" turns the ambient light on and off and "rgbbri" is its brightness level.
            ambient_light_levels=ambient_light_levels,
        )
        self.modes = modes
        # When True, "ptcon" only reports whether the heating element is drawing power and
        # cannot be set, so it is exposed as a read-only "heating" state instead of a switch.
        self.ptc_read_only = ptc_read_only
        # When True, expose "lighton" as a "display light" switch (lighton=True means the display is on).
        self.has_display_light = has_display_light
        # When True, the reported "temperature" already has "tempoffset" applied, so it must not be
        # added again.
        self.temperature_includes_offset = temperature_includes_offset
        # When True, horizontal and vertical oscillation are separate axes: "oscmode" is a bitmask of
        # the oscillating axes and "cruiseconf" holds both arcs. They are exposed as per-axis switches
        # and angle selects, and the climate swing modes are off/horizontal/vertical/both.
        self.axis_oscillation = axis_oscillation
        self.uses_integer_mode = uses_integer_mode
        self.use_eco_for_heat = use_eco_for_heat
        self.has_ambient_light_color = has_ambient_light_color
        if self.modes is None:
            self.modes = [
                DreoHeaterMode.COOLAIR,
                DreoHeaterMode.HOTAIR,
                DreoHeaterMode.ECO,
                DreoHeaterMode.OFF,
            ]


# Supported prefixes.
# These prefixes will be listed along with the models in the below collections.
SUPPORTED_MODEL_PREFIXES = {"DR-HTF", "DR-HAF", "DR-HAP", "DR-HPF", "DR-HBF", "DR-HCF", "WH", "DR-HAC", "DR-HHM", "DR-HEC"}

# MCU hardware model strings used to identify specific hardware revisions.
_MCU_HAF004S_OLD_REV = "SC95F8613B"
_MCU_HTF007S_OLD_REV = ("CMS89F7518", "CMS89F7518/EUR", "CMS89F7518/USA")
_MCU_HAP003S_AUTO_SILENT_REV = ("midea", "001")
_MCU_HAP003S_AUTO_REGULAR_REV = "SC95F8616B-2/US"
_MCU_HPF015S_NEG_TILT_REVS = ("SC95F8613B/GL",)


def _haf004s_mcu_override(device) -> None:
    """Restrict vertical angle range to (0, 90) for DR-HAF004S units with the SC95F8613B MCU.

    Older hardware revisions using this chip cannot physically reach negative vertical
    angles.  Newer revisions report a different chip string and use the full range
    parsed from the API, so this function intentionally leaves them untouched.
    """
    if device.raw_state is None:
        return
    mixed = device.raw_state.get("data", {}).get("mixed", {})
    mcu_obj = mixed.get("mcu_hardware_model", {})
    mcu_model = mcu_obj.get("state", "") if isinstance(mcu_obj, dict) else ""
    if mcu_model == _MCU_HAF004S_OLD_REV:
        device._vertical_angle_range = (0, 90)


def _htf007s_mcu_override(device) -> None:
    """Restrict speed range to (1, 4) for DR-HTF007S units with CMS89F7518 MCU variants.

    Older hardware revisions of the Nomad One S using CMS89F7518 (bare), CMS89F7518/EUR,
    or CMS89F7518/USA only support 4 speed steps. Newer revisions report a different chip
    string and support 8 speed steps, so this function intentionally leaves them untouched.
    """
    if device.raw_state is None:
        return
    mixed = device.raw_state.get("data", {}).get("mixed", {})
    mcu_obj = mixed.get("mcu_hardware_model", {})
    mcu_model = mcu_obj.get("state", "") if isinstance(mcu_obj, dict) else ""
    if mcu_model in _MCU_HTF007S_OLD_REV:
        device._speed_range = (1, 4)


def _hap003s_mcu_override(device) -> None:
    """Remap the "auto" mode command for DR-HAP003S revisions that reject it.

    Newer hardware and firmware revisions (mcu_hardware_model is "midea" or "001") reject the
    plain "auto" mode command string.  These units require "auto-silent" to be sent instead.
    Units with the "SC95F8616B-2/US" MCU also reject it (error 500003) and require "auto-regular",
    which they report back as their auto state (issue #957).
    Units with a different MCU (e.g. "meidi") accept "auto" directly and are left untouched.
    """
    if device.raw_state is None:
        return
    mixed = device.raw_state.get("data", {}).get("mixed", {})
    mcu_obj = mixed.get("mcu_hardware_model", {})
    mcu_model = mcu_obj.get("state", "") if isinstance(mcu_obj, dict) else ""
    if mcu_model in _MCU_HAP003S_AUTO_SILENT_REV:
        device._auto_mode_uses_auto_silent = True
    elif mcu_model == _MCU_HAP003S_AUTO_REGULAR_REV:
        device._auto_mode_command_value = "auto-regular"


def _hap009s_override(device) -> None:
    """Remap the "auto" mode command to "auto-regular" for DR-HAP005S, DR-HAP007S, DR-HAP008S, DR-HAP009S and DR-HAP010S air purifiers.

    The DR-HAP009S rejects the plain "auto" mode command ("instruction validate failed",
    error 500003) and requires "auto-regular" instead (issue #860).  The device reports
    "auto-regular" back as its state, which PyDreoFanBase.preset_mode normalizes to "auto".
    """
    device._auto_mode_command_value = "auto-regular"


def _hpf015s_mcu_override(device) -> None:
    """Widen vertical angle range to (-10, 90) for DR-HPF015S units with the SC95F8613B/GL MCU.

    Newer Matter-capable hardware revisions using this chip can physically tilt below
    horizontal (owner-verified).  The product page confirms a 100° vertical oscillation
    range (-10° to 90°).  Other revisions keep the conservative (0, 90) default from the
    device definition, since chips in the SC95F8613B family have variants that cannot
    reach negative vertical angles.
    """
    if device.raw_state is None:
        return
    mixed = device.raw_state.get("data", {}).get("mixed", {})
    mcu_obj = mixed.get("mcu_hardware_model", {})
    mcu_model = mcu_obj.get("state", "") if isinstance(mcu_obj, dict) else ""
    if mcu_model in _MCU_HPF015S_NEG_TILT_REVS:
        device._vertical_angle_range = (-10, 90)


SUPPORTED_DEVICES = {
    # Tower Fans
    "DR-HTF": DreoDeviceDetails(device_type=DreoDeviceType.TOWER_FAN),
    "DR-HTF006S": DreoDeviceDetails(
        device_type=DreoDeviceType.TOWER_FAN,
        preset_modes=[
            ("normal", 1),
            ("natural", 2),
            ("sleep", 3),
            ("auto", 4),
        ],
        device_ranges={SPEED_RANGE: (1, 8)},
    ),
    "DR-HTF007S": DreoDeviceDetails(
        device_type=DreoDeviceType.TOWER_FAN,
        preset_modes=[
            ("normal", 1),
            ("natural", 2),
            ("sleep", 3),
            ("auto", 4),
        ],
        # Newer hardware revision (default): 8 speed steps.
        # Older revision (_MCU_HTF007S_OLD_REV MCU): restricted to 4 by _htf007s_mcu_override.
        device_ranges={SPEED_RANGE: (1, 8)},
        override_fn=_htf007s_mcu_override,
    ),
    "DR-HTF011S": DreoDeviceDetails(
        device_type=DreoDeviceType.TOWER_FAN,
        preset_modes=[
            ("normal", 1),
            ("natural", 2),
            ("sleep", 3),
            ("auto", 4),
        ],
        device_ranges={SPEED_RANGE: (1, 9)},
    ),
    "DR-HTF018S": DreoDeviceDetails(
        device_type=DreoDeviceType.TOWER_FAN,
        preset_modes=[
            ("normal", 1),
            ("natural", 2),
            ("sleep", 3),
            ("auto", 4),
        ],
        device_ranges={SPEED_RANGE: (1, 9)},
    ),
    "DR-HTF017S": DreoDeviceDetails(
        device_type=DreoDeviceType.TOWER_FAN,
        preset_modes=[
            ("normal", 1),
            ("natural", 2),
            ("sleep", 3),
            ("auto", 4),
        ],
        device_ranges={SPEED_RANGE: (1, 4)},
    ),
    "DR-HTF024S": DreoDeviceDetails(
        device_type=DreoDeviceType.TOWER_FAN,
        preset_modes=[
            ("normal", 1),
            ("natural", 2),
            ("sleep", 3),
            ("auto", 4),
        ],
        device_ranges={SPEED_RANGE: (1, 9)},
    ),
    "DR-HTF021S": DreoDeviceDetails(
        device_type=DreoDeviceType.TOWER_FAN,
        preset_modes=[
            ("normal", 1),
            ("natural", 2),
            ("sleep", 3),
            ("auto", 4),
        ],
        device_ranges={SPEED_RANGE: (1, 12)},
    ),
    "DR-HTF021AS": DreoDeviceDetails(
        device_type=DreoDeviceType.TOWER_FAN,
        preset_modes=[
            ("normal", 1),
            ("natural", 2),
            ("sleep", 3),
            ("auto", 4),
        ],
        device_ranges={SPEED_RANGE: (1, 12), "shakehorizonangle_range": (30, 150)},
    ),
    "DR-HTF518S": DreoDeviceDetails(
        device_type=DreoDeviceType.TOWER_FAN,
        preset_modes=[
            ("normal", 1),
            ("natural", 2),
            ("sleep", 3),
            ("auto", 4),
        ],
        device_ranges={SPEED_RANGE: (1, 9)},
    ),
    # Air Circulators
    "DR-HAF": DreoDeviceDetails(device_type=DreoDeviceType.AIR_CIRCULATOR),
    # DR-HAF001S: The API may return controlsConf with only a template reference,
    # so preset_modes and speed_range are hardcoded here to ensure full functionality.
    "DR-HAF001S": DreoDeviceDetails(
        device_type=DreoDeviceType.AIR_CIRCULATOR,
        preset_modes=[("normal", 1), ("natural", 2), ("sleep", 3), ("auto", 4)],
        device_ranges={SPEED_RANGE: (1, 4)},
    ),
    "DR-HAF004S": DreoDeviceDetails(
        device_type=DreoDeviceType.AIR_CIRCULATOR,
        # This model rejects fixedconf updates while the previous pan/tilt
        # movement is still in progress. Match the proven settle interval used
        # by DR-HPF017S to serialize successive axis changes.
        device_ranges={FIXEDCONF_SETTLE_SECONDS_KEY: 8.0},
        override_fn=_haf004s_mcu_override,
    ),
    "DR-HAF008S": DreoDeviceDetails(
        device_type=DreoDeviceType.AIR_CIRCULATOR,
        preset_modes=[("normal", 1), ("natural", 2), ("sleep", 3), ("auto", 4), ("turbo", 5)],
        device_ranges={SPEED_RANGE: (1, 9)},
    ),
    "DR-HPF": DreoDeviceDetails(device_type=DreoDeviceType.AIR_CIRCULATOR),
    # Box Fans (DR-HBF*): generic fallback, same device type as the HPF family.
    "DR-HBF": DreoDeviceDetails(device_type=DreoDeviceType.AIR_CIRCULATOR),
    # HPF-series devices: The API returns controlsConf with only a template reference
    # (e.g. {"template": "DR-HPF002S"}) and no control/schedule.modes data, so
    # parse_preset_modes() cannot auto-detect modes. Preset modes must be hardcoded here.
    # TODO: Investigate whether the official Dreo Open API provides full controlsConf
    # data that would allow auto-detection of preset modes for these devices.
    "DR-HPF008S": DreoDeviceDetails(
        device_type=DreoDeviceType.AIR_CIRCULATOR,
        supports_rgbic_atmosphere_light=True,
        # Confirmed from Dreo-app-labeled control reports in PR #1142.
        atm_effects={1: "Constant", 2: "Circle", 3: "Breath"},
        # Confirmed from Dreo-app-labeled control reports in issue #275.
        preset_modes=[("normal", 1), ("natural", 2), ("sleep", 3), ("auto", 4), ("turbo", 5)],
        device_ranges={SPEED_RANGE: (1, 9), VERTICAL_ANGLE_RANGE: (-30, 90), "atm_brightness_range": (1, 3)},
    ),
    "DR-HPF015S": DreoDeviceDetails(
        device_type=DreoDeviceType.AIR_CIRCULATOR,
        preset_modes=[("normal", 1), ("natural", 2), ("sleep", 3), ("auto", 4), ("turbo", 5), ("custom", 6)],
        # Conservative default: vertical range (0, 90).
        # Newer revision (_MCU_HPF015S_NEG_TILT_REVS MCU): widened to (-10, 90) by _hpf015s_mcu_override.
        device_ranges={SPEED_RANGE: (1, 12), HORIZONTAL_ANGLE_RANGE: (-75, 75), VERTICAL_ANGLE_RANGE: (0, 90)},
        override_fn=_hpf015s_mcu_override,
    ),
    # DR-HBF002S (Box Fan 532S). controlsConf is empty, so everything is hardcoded.
    # Basis (from a real diagnostics dump, not hardware-tested through HA):
    #   - speed 1-12: windlevel reports 7 and customconf's temp curve tops out at 'c' (=12)
    #   - presets (key "windmode"): normal/natural/sleep/auto = 1/2/3/4, confirmed from a log of
    #     stepping through the app's modes (reports 2, 3, 4, 1 for natural, sleep, auto, normal).
    #     3 = sleep is also corroborated: the fan mutes its panel sound when it enters mode 3 and
    #     unmutes on leaving it. turbo = 5 comes from earlier debug logs and was not in the
    #     mode-stepping log. 6 ("custom") is not offered: the app has no control for it.
    #   - vertical-only movement (owner-reported): -15 to 180 degrees. This matches the
    #     cruiseconf value "180,0,-15,0" in the diagnostics. No horizontal range is set.
    #   - temperature offset: whole-degree "tempoffset" like the DR-HPF007S, but the owner reports the
    #     app only allows -5..+5 on this model. Reported temperature assumed to already include it.
    "DR-HBF002S": DreoDeviceDetails(
        device_type=DreoDeviceType.AIR_CIRCULATOR,
        preset_modes=[("normal", 1), ("natural", 2), ("sleep", 3), ("auto", 4), ("turbo", 5)],
        device_ranges={SPEED_RANGE: (1, 12), VERTICAL_ANGLE_RANGE: (-15, 180), TEMPERATURE_OFFSET_RANGE: (-5, 5)},
        # voscreset is the vertical motor calibration (set True, reports True while calibrating).
        supports_vertical_osc_reset=True,
    ),
    "DR-HPF017S": DreoDeviceDetails(
        device_type=DreoDeviceType.AIR_CIRCULATOR,
        preset_modes=[("normal", 1), ("auto", 2), ("sleep", 3), ("natural", 4), ("turbo", 5), ("custom", 6)],
        # FIXEDCONF_SETTLE_SECONDS_KEY (float seconds): min gap between fixedconf
        # commands. Stacking pan/tilt moves before the previous move finishes can
        # require app recalibration on this model. Omit or 0 = no settle (default).
        #
        # 8.0s is empirically tuned for DR-HPF017S motor travel: enough for a full
        # pan/tilt move to finish before the next fixedconf is accepted. Increase
        # if device reports mid-move rejects under rapid dual-axis HA updates;
        # decrease only after validating on hardware.
        device_ranges={
            SPEED_RANGE: (1, 12),
            HORIZONTAL_ANGLE_RANGE: (-75, 75),
            VERTICAL_ANGLE_RANGE: (-30, 90),
            FIXEDCONF_SETTLE_SECONDS_KEY: 8.0,
        },
    ),
    "DR-HPF007S": DreoDeviceDetails(
        device_type=DreoDeviceType.AIR_CIRCULATOR,
        preset_modes=[("normal", 1), ("natural", 2), ("sleep", 3), ("auto", 4), ("turbo", 5), ("custom", 6)],
        # tempoffset is a whole-degree (°F) offset, -10..+10 in the Dreo app. The reported temperature
        # already includes it (verified from app logs: setting +1 moved the reading 74 -> 75).
        device_ranges={
            SPEED_RANGE: (1, 9),
            HORIZONTAL_ANGLE_RANGE: (-75, 75),
            VERTICAL_ANGLE_RANGE: (-30, 90),
            TEMPERATURE_OFFSET_RANGE: (-10, 10),
        },
        # lightmode verified from app logs: 0 = off, 1 = on, 2 = auto.
        supports_display_mode=True,
        # Sensor light colour themes verified from app logs, in the order the app lists them:
        # Purple/Pink, Blue/Green, Green/Blue, Orange/Yellow.
        sensor_light_themes=(
            (2556027, 13315839),
            (11131, 3080097),
            (36728, 255),
            (6894848, 16769838),
        ),
    ),
    "DR-HPF005S": DreoDeviceDetails(
        device_type=DreoDeviceType.AIR_CIRCULATOR,
        preset_modes=[("normal", 1), ("natural", 2), ("sleep", 3), ("auto", 4), ("turbo", 5), ("custom", 6)],
        device_ranges={SPEED_RANGE: (1, 10), HORIZONTAL_ANGLE_RANGE: (-60, 60)},
    ),
    "DR-HPF020S": DreoDeviceDetails(
        device_type=DreoDeviceType.AIR_CIRCULATOR,
        # natural=2 and auto=4, confirmed on hardware in issue #920; the original
        # submission had these two values swapped. Same correction as DR-HPF008S
        # (issue #902). Note that DR-HPF017S and DR-HPF025S still declare auto=2 /
        # natural=4 and are unverified -- do not treat them as corroboration either way.
        preset_modes=[("normal", 1), ("natural", 2), ("sleep", 3), ("auto", 4), ("turbo", 5), ("custom", 6)],
        device_ranges={SPEED_RANGE: (1, 9), HORIZONTAL_ANGLE_RANGE: (-60, 60), VERTICAL_ANGLE_RANGE: (-30, 90)},
    ),
    "DR-HPF022S": DreoDeviceDetails(
        device_type=DreoDeviceType.AIR_CIRCULATOR,
        preset_modes=[("normal", 1), ("natural", 2), ("sleep", 3), ("auto", 4), ("turbo", 5)],
        device_ranges={SPEED_RANGE: (1, 9), HORIZONTAL_ANGLE_RANGE: (-60, 60), VERTICAL_ANGLE_RANGE: (-30, 90)},
    ),
    "DR-HPF025S": DreoDeviceDetails(
        device_type=DreoDeviceType.AIR_CIRCULATOR,
        preset_modes=[("normal", 1), ("auto", 2), ("sleep", 3), ("natural", 4), ("turbo", 5)],
        # atmmode and atmspeed 1-3 are accepted and reported back by the fan. Names follow DR-HPF008S.
        atm_effects={1: "Constant", 2: "Circle", 3: "Breath"},
        # The Dreo cloud rejects atmbri 4 and 5 with "instruction validate failed" (500003).
        device_ranges={
            SPEED_RANGE: (1, 9),
            HORIZONTAL_ANGLE_RANGE: (-60, 60),
            VERTICAL_ANGLE_RANGE: (-30, 90),
            "atm_brightness_range": (1, 3),
        },
    ),
    "DR-HPF004S": DreoDeviceDetails(
        device_type=DreoDeviceType.AIR_CIRCULATOR,
        preset_modes=[("normal", 1), ("natural", 2), ("sleep", 3), ("auto", 4), ("turbo", 5), ("custom", 6)],
        device_ranges={SPEED_RANGE: (1, 9), HORIZONTAL_ANGLE_RANGE: (-75, 75), VERTICAL_ANGLE_RANGE: (-30, 90)},
    ),
    # Ceiling Fans
    "DR-HCF": DreoDeviceDetails(device_type=DreoDeviceType.CEILING_FAN),
    "DR-HCF001S": DreoDeviceDetails(
        device_type=DreoDeviceType.CEILING_FAN,
        preset_modes=[("normal", 1), ("natural", 2), ("sleep", 3), ("reverse", 4)],
        device_ranges={SPEED_RANGE: (1, 12)},
    ),
    "DR-HCF002S": DreoDeviceDetails(
        device_type=DreoDeviceType.CEILING_FAN,
        device_ranges={SPEED_RANGE: (1, 12)},
        supports_rgbic_effect_api=True,
    ),
    "DR-HCF007S": DreoDeviceDetails(
        device_type=DreoDeviceType.CEILING_FAN,
        preset_modes=[("normal", 1), ("natural", 2), ("sleep", 3), ("reverse", 4)],
        # HCF007S uses rgbpresetsel/rgbpresetnum for RGB preset control.
        # The rgbeffectid field in device state is read-only metadata and does NOT respond
        # to write commands; only RGBPRESETSEL_KEY commands actually change the LED ring pattern.
        # The device does NOT echo atmcolor back in state, but still accepts ATMCOLOR_KEY write
        # commands for direct colour control.  supports_direct_rgb_color enables the HA colour
        # picker via the atm_color_rgb_write capability path (write-only, no state echo).
        device_ranges={SPEED_RANGE: (1, 12), "atm_brightness_range": (1, 100), "supports_direct_rgb_color": True},
    ),
    "DR-HCF008S": DreoDeviceDetails(
        device_type=DreoDeviceType.CEILING_FAN,
        preset_modes=[("normal", 1), ("natural", 2), ("sleep", 3), ("reverse", 4)],
        device_ranges={SPEED_RANGE: (1, 12), "atm_brightness_range": (1, 100), "supports_direct_rgb_color": True},
        # Units that report no atmcolor (728S, issue #969) ignore atmcolor writes; like the CF712S they take
        # colours and effects through the RGBIC effect API. Units that report atmcolor keep the direct path.
        supports_rgbic_effect_api=True,
    ),
    "DR-HCF010S": DreoDeviceDetails(
        device_type=DreoDeviceType.CEILING_FAN,
        preset_modes=[("normal", 1), ("natural", 2), ("sleep", 3), ("reverse", 4)],
        device_ranges={SPEED_RANGE: (1, 12), "atm_brightness_range": (1, 100), "supports_direct_rgb_color": True},
    ),
    "DR-HCF521S": DreoDeviceDetails(device_type=DreoDeviceType.CEILING_FAN, device_ranges={SPEED_RANGE: (1, 12)}),
    # Air Purifiers
    "DR-HAP": DreoDeviceDetails(device_type=DreoDeviceType.AIR_PURIFIER),
    "DR-HAP002S": DreoDeviceDetails(
        device_type=DreoDeviceType.AIR_PURIFIER,
        filter_life_percent=False,  # Can exceed 100.
    ),
    "DR-HAP003S": DreoDeviceDetails(
        device_type=DreoDeviceType.AIR_PURIFIER,
        filter_life_percent=False,  # Can exceed 100.
        # Newer hardware and firmware revisions ("midea" or "001" MCU, seriesName "Macro Max S/AS") reject the plain
        # "auto" mode command and requires "auto-silent" instead.  The override sets a flag on
        # the device instance so PyDreoAirPurifier._send_command can remap the command value.
        # Units with the "SC95F8616B-2/US" MCU need "auto-regular" instead (issue #957).
        # The original revision ("meidi" MCU, seriesName "Macro Max S") is left untouched.
        override_fn=_hap003s_mcu_override,
    ),
    # DR-HAP005S (505S) rejects plain "auto" with error 500003 and needs "auto-regular",
    # which its controlsConf schedule modes also advertise.
    "DR-HAP005S": DreoDeviceDetails(
        device_type=DreoDeviceType.AIR_PURIFIER,
        override_fn=_hap009s_override,
        # "lifetime" is the remaining filter life in percent: a new filter reads 100 and the
        # Dreo app's Filter screen shows the same value as a percentage.
        filter_life_percent=True,
        supports_filter_reset=True,
    ),
    # DR-HAP006S diagnostics report no controlsConf, so speed range and preset modes cannot be
    # auto-detected. Hardcode the known fan capabilities. The device also rejects the plain "auto"
    # mode command and requires "auto-regular" instead (issue #909).
    "DR-HAP006S": DreoDeviceDetails(
        device_type=DreoDeviceType.AIR_PURIFIER,
        preset_modes=[("auto", "auto"), ("manual", "manual"), ("sleep", "sleep"), ("turbo", "turbo")],
        device_ranges={SPEED_RANGE: (1, 4)},
        override_fn=_hap009s_override,
    ),
    # DR-HAP009S diagnostics currently report an empty controlsConf object, so speed range and
    # preset modes cannot be auto-detected from the API metadata. Hardcode the known fan
    # capabilities to keep the Home Assistant fan entity available.
    "DR-HAP009S": DreoDeviceDetails(
        device_type=DreoDeviceType.AIR_PURIFIER,
        # The app matched "lifetime" at 98% and 97% (#1118). Reset is unverified.
        filter_life_percent=True,
        preset_modes=[("auto", "auto"), ("manual", "manual"), ("sleep", "sleep"), ("turbo", "turbo")],
        device_ranges={SPEED_RANGE: (1, 4)},
        # The device rejects the plain "auto" mode command and requires "auto-regular" (issue #860).
        override_fn=_hap009s_override,
    ),
    # DR-HAP008S diagnostics report an empty controlsConf object. Hardcode its known fan
    # capabilities so Home Assistant can create the primary fan entity.
    # DR-HAP008S (338S) also rejects plain "auto" with error 500003 and needs "auto-regular" (issue #932).
    "DR-HAP008S": DreoDeviceDetails(
        device_type=DreoDeviceType.AIR_PURIFIER,
        filter_life_percent=False,  # Units unconfirmed.
        preset_modes=[("auto", "auto"), ("manual", "manual"), ("sleep", "sleep"), ("turbo", "turbo")],
        device_ranges={SPEED_RANGE: (1, 4)},
        ambient_light_levels=(1, 2, 3),
        override_fn=_hap009s_override,
    ),
    # DR-HAP010S (Air Purifier 530S) diagnostics report an empty controlsConf object, so the
    # speed range and preset modes cannot be auto-detected. Hardcode the fan capabilities
    # shared by the other empty-controlsConf purifiers so the fan entity is created (issue #906).
    # It also needs "auto-regular" in place of plain "auto" (reported on issue #932).
    "DR-HAP010S": DreoDeviceDetails(
        device_type=DreoDeviceType.AIR_PURIFIER,
        preset_modes=[("auto", "auto"), ("manual", "manual"), ("sleep", "sleep"), ("turbo", "turbo")],
        device_ranges={SPEED_RANGE: (1, 4)},
        override_fn=_hap009s_override,
        supports_rgbic_mode_light=True,
        filter_life_percent=True,
        supports_filter_reset=True,
    ),
    # DR-HAP007S (Air Purifier 337S/337AS) diagnostics report an empty controlsConf object, so the
    # speed range and preset modes cannot be auto-detected; it reports mode "turbo" with windlevel 4.
    # Like the DR-HAP009S it rejects the plain "auto" mode command ("instruction validate failed")
    # and accepts "auto-regular". Its "lifetime" key is the filter life in percent (matches the app).
    "DR-HAP007S": DreoDeviceDetails(
        device_type=DreoDeviceType.AIR_PURIFIER,
        preset_modes=[("auto", "auto"), ("manual", "manual"), ("sleep", "sleep"), ("turbo", "turbo")],
        device_ranges={SPEED_RANGE: (1, 4)},
        override_fn=_hap009s_override,
        filter_life_percent=True,
        supports_filter_reset=True,
    ),
    # Heaters
    "DR-HSH017BS": DreoHeaterDeviceDetails(
        device_ranges={ECOLEVEL_RANGE: (41, 85)},
    ),
    "DR-HSH003S": DreoHeaterDeviceDetails(
        swing_modes=[SWING_OFF, SWING_ON],
    ),
    "DR-HSH004S": DreoHeaterDeviceDetails(
        swing_modes=[SWING_OFF, SWING_ON],
    ),
    # Temperature offset measured by the owner (issue #952): the app sets -2 to +2 °C, stored as "tempoffset"
    # in °F (2 per °C), and the reported temperature already includes it.
    # Fan-only speeds F1-F3 use "coollevel" (issue #983).
    "DR-HSH006S": DreoHeaterDeviceDetails(
        swing_modes=[SWING_OFF, SWING_ON],
        device_ranges={TEMPERATURE_OFFSET_RANGE: (-4, 4), COOL_RANGE: (1, 3)},
        temperature_includes_offset=True,
    ),
    "DR-HSH009S": DreoHeaterDeviceDetails(
        swing_modes=[
            HeaterOscillationAngles.OSC,
            HeaterOscillationAngles.SIXTY,
            HeaterOscillationAngles.NINETY,
            HeaterOscillationAngles.ONE_TWENTY,
        ],
    ),
    "DR-HSH009AS": DreoHeaterDeviceDetails(
        swing_modes=[
            HeaterOscillationAngles.OSC,
            HeaterOscillationAngles.SIXTY,
            HeaterOscillationAngles.NINETY,
            HeaterOscillationAngles.ONE_TWENTY,
        ],
    ),
    # Issue #1120: the heater reports calibrated temperatures and stores 2°F per °C of offset.
    "DR-HSH017S": DreoHeaterDeviceDetails(
        swing_modes=[SWING_OFF, SWING_ON],
        device_ranges={TEMPERATURE_OFFSET_RANGE: (-10, 10)},
        temperature_includes_offset=True,
    ),
    # DR-HSH034S (714S) oscillates horizontally (30/60/90°) and vertically (30/60°), each on its own
    # (issue #982). "oscmode" is a bitmask of the oscillating axes (1 horizontal, 2 vertical); 4 is
    # rejected. The arcs are set through "cruiseconf" ("top,right,bottom,left" in degrees).
    # Fan-only speeds F1-F3 use "coollevel" (issue #983).
    "DR-HSH034S": DreoHeaterDeviceDetails(
        device_ranges={COOL_RANGE: (1, 3)},
        swing_modes=list(HEATER_AXIS_OSCMODE_SWING_MAP.values()),
        axis_oscillation=True,
    ),
    # DR-HSH040S (720S Whole-Room Heater) reports an empty controlsConf. Per the user manual it has
    # three heat levels (H1-H3), an ECO target of 5-35°C (41-95°F, reported in °F) and fan only,
    # which match the heater defaults. It has no oscillation; the top panel switches between
    # 360° airflow and direct heat instead (airflowmode). Its "ptcon" turns on and off by itself as
    # the heating element engages, so it is read-only. The display button turns the LED display
    # and the ambient temperature indicator on and off together. "tempoffset" is a temperature
    # calibration in °F, already applied to the reported temperature. The app sets -5 to +5°C as
    # 2°F per °C, or the °F value directly (checked on a real unit: +3°C -> 6, +2°F -> 2).
    "DR-HSH040S": DreoHeaterDeviceDetails(
        device_ranges={TEMPERATURE_OFFSET_RANGE: (-10, 10)},
        ptc_read_only=True,
        has_display_light=True,
        temperature_includes_offset=True,
        ambient_light_levels=(0, 1, 2, 3),
    ),
    "DR-HSH010S": DreoHeaterDeviceDetails(),
    "DR-HSH011": DreoHeaterDeviceDetails(),
    "DR-HSH011S": DreoHeaterDeviceDetails(),
    # Tower Fan & Heater 706S: heat (H1-H5 / eco) plus a 12-speed fan function with
    # normal/natural/sleep/auto modes and 30-120 degree horizontal oscillation. Reports an
    # integer "mode" (1 heat, 2 fan) with "htamode"/"coolmode" sub-modes; see PyDreoHeater.
    # A "ptcon" command is accepted by the cloud but has no effect on the device, so PTC is read-only.
    # Temperature offset measured by the owner (issue #952): the app sets -5 to +5 °C, stored as "tempoffset"
    # in °F (2 per °C); the reported temperature is raw, so the offset is added to it.
    "DR-HSH016S": DreoHeaterDeviceDetails(
        uses_integer_mode=True,
        device_ranges={HEAT_RANGE: (1, 5), COOL_RANGE: (1, 12), TEMPERATURE_OFFSET_RANGE: (-10, 10)},
        ptc_read_only=True,
        swing_modes=[SWING_OFF, *HEATER_HOSC_SWING_ANGLES.keys()],
    ),
    # DR-HSH041S (Convection Heater 711S) reports an empty controlsConf; its state keys match the
    # HSH011S (heat levels, ECO target in °F, PTC, window-open detection), so the defaults apply (issue #928).
    "DR-HSH041S": DreoHeaterDeviceDetails(),
    # DR-HSH045S (315S) reports empty controlsConf. Its manual confirms the default heat
    # levels and ECO range. In ECO at its setpoint, poweron stays true while ptcon is false.
    "DR-HSH045S": DreoHeaterDeviceDetails(
        ptc_read_only=True,
        use_eco_for_heat=True,
        ambient_light_levels=(0, 1, 2, 3),
        has_ambient_light_color=True,
    ),
    # Are these even used?  They don't show up as model numbers.  Should they be a DR prefix?
    # "WH714S" is the series name the Dreo app gives the DR-HSH034S, so it shares that definition.
    "WH714S": DreoHeaterDeviceDetails(
        device_ranges={COOL_RANGE: (1, 3)},
        swing_modes=list(HEATER_AXIS_OSCMODE_SWING_MAP.values()),
        axis_oscillation=True,
    ),
    "WH719S": DreoHeaterDeviceDetails(
        swing_modes=[
            HeaterOscillationAngles.OSC,
            HeaterOscillationAngles.SIXTY,
            HeaterOscillationAngles.NINETY,
            HeaterOscillationAngles.ONE_TWENTY,
        ],
    ),
    "WH739S": DreoHeaterDeviceDetails(
        swing_modes=[
            HeaterOscillationAngles.OSC,
            HeaterOscillationAngles.SIXTY,
            HeaterOscillationAngles.NINETY,
            HeaterOscillationAngles.ONE_TWENTY,
        ],
    ),
    # Air Conditioners
    # Note we had HAC-005S and HAC-006S in the list but they are identical.
    "DR-HAC": DreoACDeviceDetails(
        device_ranges={
            TEMP_RANGE: (60, 86),
            TARGET_TEMP_RANGE: (64, 86),
            TARGET_TEMP_RANGE_ECO: (75, 86),
            HUMIDITY_RANGE: (30, 80),
        },
        modes=[DreoACMode.COOL, DreoACMode.DRY, DreoACMode.FAN, DreoACMode.ECO, DreoACMode.SLEEP],
        swing_modes=[SWING_OFF, SWING_ON],
        fan_modes=[DreoACFanMode.AUTO, DreoACFanMode.LOW, DreoACFanMode.MEDIUM, DreoACFanMode.HIGH],
    ),
    "DR-KCM001S": DreoDeviceDetails(
        device_type=DreoDeviceType.CHEF_MAKER,
        cooking_modes=COOKING_MODES,
        cooking_range=COOKING_RANGES,
    ),
    "DR-HHM": DreoDeviceDetails(device_type=DreoDeviceType.HUMIDIFIER, ambient_light_levels=(0, 2)),
    "DR-HHM003S": DreoDeviceDetails(
        device_type=DreoDeviceType.HUMIDIFIER,
        ambient_light_levels=(0, 1, 2),
    ),
    # DR-HHM015S (HM755S): supports rgbmode (0=humidity indicator, 1=fixed color),
    # rgbcolor, and rgbth (humidity thresholds).  Brightness is on/full only (no low level).
    "DR-HHM015S": DreoDeviceDetails(
        device_type=DreoDeviceType.HUMIDIFIER,
        ambient_light_levels=(0, 2),
    ),
    "DR-HHM014S": DreoDeviceDetails(
        device_type=DreoDeviceType.HUMIDIFIER,
        preset_modes=[
            ("normal", 0),
            ("auto", 1),
            ("sleep", 2),
        ],
    ),
    "DR-HHM005S": DreoDeviceDetails(
        device_type=DreoDeviceType.HUMIDIFIER,
        refresh_after_command=True,
        preset_modes=[
            ("auto", 1),
            ("normal", 0),
            ("sleep", 2),
        ],
    ),
    "DR-HHM006S": DreoDeviceDetails(
        device_type=DreoDeviceType.HUMIDIFIER,
        preset_modes=[
            ("normal", 0),
            ("auto", 1),
            ("sleep", 2),
        ],
    ),
    "DR-HHM010S": DreoDeviceDetails(
        device_type=DreoDeviceType.HUMIDIFIER,
        ambient_light_levels=(0, 2),
        preset_modes=[
            ("normal", 0),
            ("auto", 1),
            ("sleep", 2),
        ],
    ),
    "DR-HHM021S": DreoDeviceDetails(
        device_type=DreoDeviceType.HUMIDIFIER,
        ambient_light_on_key=RGBON_KEY,
    ),
    # Dehumidifiers
    "DR-HDH001S": DreoDeviceDetails(device_type=DreoDeviceType.DEHUMIDIFIER, device_ranges={HUMIDITY_RANGE: (30, 85), SPEED_RANGE: (1, 3)}),
    "DR-HDH002S": DreoDeviceDetails(device_type=DreoDeviceType.DEHUMIDIFIER, device_ranges={HUMIDITY_RANGE: (30, 85), SPEED_RANGE: (1, 3)}),
    "DR-HDH003S": DreoDeviceDetails(device_type=DreoDeviceType.DEHUMIDIFIER, device_ranges={HUMIDITY_RANGE: (30, 85), SPEED_RANGE: (1, 3)}),
    "DR-HDH005S": DreoDeviceDetails(device_type=DreoDeviceType.DEHUMIDIFIER, device_ranges={HUMIDITY_RANGE: (30, 85), SPEED_RANGE: (1, 3)}),
    # DR-HDH004S (733S/764S) reports the same state keys as HDH002S/HDH005S, plus RGB and energy keys (issue #936).
    "DR-HDH004S": DreoDeviceDetails(device_type=DreoDeviceType.DEHUMIDIFIER, device_ranges={HUMIDITY_RANGE: (30, 85), SPEED_RANGE: (1, 3)}),
    # Evaporative Coolers
    "DR-HEC": DreoDeviceDetails(
        device_type=DreoDeviceType.EVAPORATIVE_COOLER,
        device_ranges={SPEED_RANGE: (1, 4)},
    ),
    # DR-HEC006S is the TurboCool Misting Fan 516S.
    # controlsConf is empty so speed range and preset modes must be hardcoded.
    # DR-HEC006S has +/-75° oscillation range and the turbo-mode is 4
    # DR-HEC006S supports rgbmode (0=humidity indicator, 1=fixed color, 2=breathing, 3=cycling),
    # rgbcolor, and rgbth (humidity thresholds).  Brightness is low/mid/high.
    # Asymmetric horizontal oscillation is also supported with left/right angles
    "DR-HEC006S": DreoDeviceDetails(
        device_type=DreoDeviceType.EVAPORATIVE_COOLER,
        preset_modes=[("normal", 1), ("turbo", 4)],
        device_ranges={
            SPEED_RANGE: (1, 6),
            HORIZONTAL_ANGLE_RANGE: (-75, 75),
            "horizontal_osc_angle_left_range": (-75, 75),
            "horizontal_osc_angle_right_range": (-75, 75),
            RGB_MODE_RANGE: (0, 3),
        },
        ambient_light_levels=(0, 1, 2, 3),
    ),
    # DR-HEC005S is the TurboCool Misting Fan 765S.
    # It has 12 fan speeds and can expose an empty controlsConf.
    # Without an explicit mapping it falls back to generic DR-HEC defaults.
    "DR-HEC005S": DreoDeviceDetails(
        device_type=DreoDeviceType.EVAPORATIVE_COOLER,
        preset_modes=[("normal", 1), ("natural", 4), ("sleep", 3), ("auto", 2)],
        device_ranges={SPEED_RANGE: (1, 12), "fog_level_range": (1, 4)},
    ),
}
