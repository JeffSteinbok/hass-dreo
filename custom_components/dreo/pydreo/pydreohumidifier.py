"""Dreo API for controlling Humidifiers."""

# Trigger CI checks
import logging
import time
from datetime import datetime, timezone
from typing import TYPE_CHECKING, Dict

from .constant import (
    MODE_KEY,
    MUTEON_KEY,
    POWERON_KEY,
    HUMIDITY_KEY,
    TARGET_AUTO_HUMIDITY_KEY,
    TARGET_SLEEP_HUMIDITY_KEY,
    FOGLEVEL_KEY,
    FOG_LEVEL_KEY,
    LEDKEPTON_KEY,
    LEDLEVEL_KEY,
    LED_LEVEL_KEY,
    RGB_LEVEL,
    RGB_TH,
    RGB_MODE,
    RGB_COLOR,
    SCHEDULE_ENABLE,
    AMBIENT_SWITCH_KEY,
    ATMMODE_KEY,
    ATMCOLOR_KEY,
    ATMBRI_KEY,
    TIMESTAMP_KEY,
)

from .helpers import Helpers


from .pydreobasedevice import PyDreoBaseDevice
from .controls import controls_conf, numeric_modes
from .models import DreoDeviceDetails

_LOGGER = logging.getLogger(__name__)

WATER_LEVEL_STATUS_KEY = "wrong"
WATER_LEVEL_PERCENT_KEY = "waterlevel"
WORKTIME_KEY = "worktime"
FOGLEVEL_INTERNAL_KEY = "foglevel"
FILTERTIME_KEY = "filtertime"
FILTERON_KEY = "filteron"
FILTER_LIFE_FULL = 100
SUSPEND_KEY = "suspend"
HOTFOGON_KEY = "hotfogon"
DRYSTATE_KEY = "drystate"
DRYTIMELEFT_KEY = "drytimeleft"
DRYLEVEL_KEY = "drylevel"
AUTODRYON_KEY = "autodryon"

# Status for water level indicator
WATER_LEVEL_OK = "ok"
WATER_LEVEL_EMPTY = "empty"

LIGHT_ON = "Enable"
LIGHT_OFF = "Disabled"

WATER_LEVEL_STATUS_MAP = {0: WATER_LEVEL_OK, 1: WATER_LEVEL_EMPTY, 4: WATER_LEVEL_EMPTY, WATER_LEVEL_OK: 0, WATER_LEVEL_EMPTY: 1}

LEDLEVEL_MAP = {0: LIGHT_OFF, 1: LIGHT_ON, 2: LIGHT_ON, LIGHT_OFF: 0, LIGHT_ON: 2}

# Status for mode indicator
MODE_NORMAL = "normal"
MODE_AUTO = "auto"
MODE_SLEEP = "sleep"

if TYPE_CHECKING:
    from pydreo import PyDreo


class PyDreoHumidifier(PyDreoBaseDevice):
    """Base class for Dreo Humidifiers"""

    def __init__(self, device_definition: DreoDeviceDetails, details: Dict[str, list], dreo: "PyDreo"):
        """Initialize air conditioner devices."""
        super().__init__(device_definition, details, dreo)

        self._modes = self.parse_modes(details)

        self._target_humidity_min = 30
        self._target_humidity_max = 90
        hum_range = controls_conf(details).get("humRange")
        if isinstance(hum_range, dict):
            self._target_humidity_min = hum_range.get("controlMin", 30)
            self._target_humidity_max = hum_range.get("controlMax", 90)

        self._mode = None
        self._mute_on = None
        self._humidity = None
        self._target_humidity = None
        self._sleep_target_humidity = None
        self._ledkepton = None
        self._wrong = None
        self._water_level_percent = None
        self._worktime = None
        self._foglevel = None
        self._rgblevel = None
        self._rgbth = None
        self._rgbmode = None
        self._rgbcolor = None
        self._scheon = None
        self._fog_level = None
        self._ledlevel = None
        self._filtertime = None
        self._filteron = None
        self._suspend = None
        self._warm_mist = None
        self._drystate = None
        self._drytimeleft = None
        self._drytimeleft_ts = None
        self._drylevel = None
        self._autodryon = None
        self._ambient_light_on_key = device_definition.ambient_light_on_key or AMBIENT_SWITCH_KEY
        # Newer firmware uses atm* keys instead of rgb* keys for the ambient light ring.
        self._atm_on = None       # Boolean on/off, normally ambient_switch
        self._atm_mode = None     # atmmode (str): mode name e.g. "Breath", "Circle"
        self._atm_color = None    # atmcolor (int): 24-bit packed RGB
        self._atm_brightness = None  # atmbri (int): brightness level

    def parse_modes(self, details: dict) -> list[tuple[str, int]] | None:
        """Parse numeric presets from the device controls."""
        return numeric_modes(details, self.device_definition.preset_modes)

    @property
    def is_on(self):
        """Returns `True` if the device is on, `False` otherwise."""
        return self._is_on

    @is_on.setter
    def is_on(self, value: bool):
        """Set if the fan is on or off"""
        _LOGGER.debug("is_on: is_on.setter - %s", value)
        self._send_command(POWERON_KEY, value)

    @property
    def modes(self) -> list[str]:
        """Get the list of modes"""
        if self._modes is None:
            return None
        return Helpers.get_name_list(self._modes)

    @property
    def target_humidity_range(self) -> tuple[int, int]:
        """Return the (min, max) settable humidity range for this device."""
        return (self._target_humidity_min, self._target_humidity_max)

    @property
    def humidity(self):
        """Get the humidity"""
        return self._humidity

    @property
    def target_humidity(self):
        """Get the target_humidity. In sleep mode returns sleep target if available."""
        if self._mode == 2 and self._sleep_target_humidity is not None:
            return self._sleep_target_humidity
        return self._target_humidity

    @target_humidity.setter
    def target_humidity(self, value: int) -> None:
        """Set the target humidity. Routes to sleep key when in sleep mode."""
        _LOGGER.debug("target_humidity: target_humidity.setter(%s) %s --> %s", self, self._target_humidity, value)
        if value < 30 or value > 90:
            raise ValueError(f"Target humidity {value} is out of range (30-90)")
        if self._mode == 2:
            if self._sleep_target_humidity == value:
                _LOGGER.debug("target_humidity: sleep target already %s, skipping command", value)
                return
            self._sleep_target_humidity = value
            self._send_command(TARGET_SLEEP_HUMIDITY_KEY, value)
            return
        if self._target_humidity == value:
            _LOGGER.debug("target_humidity: target_humidity - value already %s, skipping command", value)
            return
        self._target_humidity = value
        self._send_command(TARGET_AUTO_HUMIDITY_KEY, value)

    @property
    def sleep_target_humidity(self):
        """Get the sleep target humidity."""
        return self._sleep_target_humidity

    @sleep_target_humidity.setter
    def sleep_target_humidity(self, value: int) -> None:
        """Set the sleep target humidity."""
        _LOGGER.debug(
            "sleep_target_humidity: sleep_target_humidity.setter(%s) %s --> %s",
            self,
            self._sleep_target_humidity,
            value,
        )
        if value < 30 or value > 90:
            raise ValueError(f"Sleep target humidity {value} is out of range (30-90)")
        if self._sleep_target_humidity == value:
            _LOGGER.debug(
                "sleep_target_humidity: sleep_target_humidity - value already %s, skipping command",
                value,
            )
            return
        self._sleep_target_humidity = value
        self._send_command(TARGET_SLEEP_HUMIDITY_KEY, value)

    @property
    def fog_level(self):
        """Get the manual fog level (mist intensity)."""
        return self._fog_level

    @fog_level.setter
    def fog_level(self, value: int) -> None:
        """Set the manual fog level (mist intensity)."""
        _LOGGER.debug(
            "fog_level: fog_level.setter(%s) %s --> %s",
            self,
            self._fog_level,
            value,
        )
        if value < 0 or value > 6:
            raise ValueError(f"Fog level {value} is out of range (0-6)")
        if self._fog_level == value:
            _LOGGER.debug(
                "fog_level: fog_level - value already %s, skipping command",
                value,
            )
            return
        self._fog_level = value
        self._send_command(FOG_LEVEL_KEY, value)

    @property
    def panel_sound(self) -> bool:
        """Is the panel sound on"""
        if self._mute_on is not None:
            return not self._mute_on
        return None

    @panel_sound.setter
    def panel_sound(self, value: bool) -> None:
        """Set if the panel sound"""
        _LOGGER.debug("panel_sound: panel_sound.setter(%s) --> %s", self.name, value)
        if self._mute_on == (not value):
            _LOGGER.debug("panel_sound: panel_sound - value already %s, skipping command", value)
            return
        self._send_command(MUTEON_KEY, not value)

    @property
    def mode(self):
        """Return the current mode."""
        # Handle case where modes haven't been initialized
        if self._modes is None:
            _LOGGER.debug("mode: _modes is None, returning None")
            return None

        str_value: str = Helpers.name_from_value(self._modes, self._mode)
        if str_value is None:
            return None
        return str_value

    @property
    def wrong(self):
        """Return the water level status"""
        return self._wrong

    @property
    def water_level(self):
        """Return the water level status"""
        return self._wrong

    @property
    def water_level_percent(self) -> int | None:
        """Return the numeric water level percentage (0-100), reported by newer humidifiers.

        None on models that only report the fault-code-based ``wrong``/``water_level`` status.
        """
        return self._water_level_percent

    @property
    def worktime(self):
        """Return the working time (used since cleaning)"""
        return self._worktime
        
    @property
    def filtertime(self):
        """Return the filter life remaining (%)."""
        return self._filtertime

    def reset_filter(self) -> None:
        """Reset the filter life to 100%, as the Dreo app does."""
        if self._filtertime is None:
            raise NotImplementedError("Filter life is not supported.")
        self._send_command(FILTERTIME_KEY, FILTER_LIFE_FULL)

    @property
    def filteron(self) -> bool | None:
        """Return whether the demineralization filter is active."""
        return self._filteron

    @property
    def suspend(self) -> bool | None:
        """Return True if humidifier is suspended (target humidity reached)."""
        return self._suspend        

    @property
    def drystate(self) -> int | None:
        """Return the raw drying state code."""
        return self._drystate

    @property
    def drytimeleft(self) -> int | None:
        """Return the remaining drying time in seconds as reported by the device."""
        return self._drytimeleft

    @property
    def dry_finish_time(self) -> datetime | None:
        """Return the estimated UTC completion time for the active drying cycle."""
        if (
            not isinstance(self._drytimeleft, int)
            or isinstance(self._drytimeleft, bool)
            or self._drytimeleft <= 0
            or not isinstance(self._drytimeleft_ts, (int, float))
            or isinstance(self._drytimeleft_ts, bool)
            or self._drytimeleft_ts <= 0
        ):
            return None
        try:
            return datetime.fromtimestamp(int(self._drytimeleft_ts) + self._drytimeleft, tz=timezone.utc)
        except (OverflowError, OSError, ValueError):
            return None

    @property
    def drylevel(self) -> int | None:
        """Return the drying fan level (1=low, 2=high)."""
        return self._drylevel

    @drylevel.setter
    def drylevel(self, value: int) -> None:
        """Set the drying fan level (1=low, 2=high)."""
        _LOGGER.debug("drylevel: drylevel.setter(%s) %s --> %s", self.name, self._drylevel, value)
        if isinstance(value, bool) or value not in (1, 2):
            raise ValueError(f"Dry level {value} is out of range (1-2)")
        if self._drylevel == value:
            _LOGGER.debug("drylevel: value already %s, skipping command", value)
            return
        self._drylevel = value
        self._send_command(DRYLEVEL_KEY, value)

    @property
    def autodryon(self) -> bool | None:
        """Return whether auto-dry after power-off is enabled."""
        return self._autodryon

    @autodryon.setter
    def autodryon(self, value: bool) -> None:
        """Enable or disable auto-dry after power-off."""
        _LOGGER.debug("autodryon: autodryon.setter(%s) --> %s", self.name, value)
        if not isinstance(value, bool):
            raise ValueError(f"Auto dry value {value} must be a boolean")
        if self._autodryon == value:
            _LOGGER.debug("autodryon: value already %s, skipping command", value)
            return
        self._autodryon = value
        self._send_command(AUTODRYON_KEY, value)

    @property
    def warm_mist(self) -> bool | None:
        """Return whether warm mist is enabled."""
        return self._warm_mist

    @warm_mist.setter
    def warm_mist(self, value: bool) -> None:
        """Set whether warm mist is enabled."""
        if self._warm_mist == value:
            return
        self._warm_mist = value
        self._send_command(HOTFOGON_KEY, value)

    @property
    def display_light(self) -> bool | None:
        """Return display (LED) on/off state via ledlevel."""
        if self._ledlevel is None:
            return None
        return self._ledlevel == LIGHT_ON

    @display_light.setter
    def display_light(self, value: bool) -> None:
        """Set display (LED) on/off via ledlevel (0=off, 2=on)."""
        _LOGGER.debug("display_light: display_light.setter(%s) --> %s", self.name, value)
        desired = LIGHT_ON if value else LIGHT_OFF
        if self._ledlevel == desired:
            _LOGGER.debug("display_light: value already %s, skipping command", value)
            return
        self._ledlevel = desired  # optimistic update so HA reflects state immediately
        self._send_command(LEDLEVEL_KEY, LEDLEVEL_MAP[desired])

    @property
    def foglevel(self) -> int | None:
        """Raw fog level reported by the API (typically 0-6)."""
        return self._foglevel

    @property
    def mist_level(self) -> int | None:
        """Mist speed level (1-3).

        Many Dreo humidifiers report `foglevel` as a 0-6 scale where
        2,4,6 correspond to Low/Med/High. We expose a clean 1-3 level.
        """
        if self._foglevel is None:
            return None
        try:
            lvl = int(self._foglevel)
        except (TypeError, ValueError):
            return None
        if lvl <= 0:
            return None
        return max(1, min(3, (lvl + 1) // 2))

    @mist_level.setter
    def mist_level(self, value: int) -> None:
        """Set mist speed level (1-3)."""
        try:
            level = int(value)
        except (TypeError, ValueError):
            raise ValueError(f"mist_level must be an integer 1-3, got {value!r}")
        if level < 1 or level > 3:
            raise ValueError(f"mist_level must be between 1 and 3, got {level}")
        raw = level * 2  # 2,4,6
        if self._foglevel == raw:
            _LOGGER.debug("mist_level: value already %s, skipping command", level)
            return
        self._foglevel = raw  # optimistic update
        self._send_command(FOGLEVEL_KEY, raw)

    @property
    def rgblevel(self) -> int | None:
        """Return raw ambient light level reported by the API (0=off, 1=low, 2=full)."""
        return self._rgblevel

    @rgblevel.setter
    def rgblevel(self, value: int) -> None:
        """Set the raw rgblevel value (0=off, 1=low, 2=full)."""
        _LOGGER.debug("rgblevel: rgblevel.setter(%s) --> %s", self.name, value)
        if self._rgblevel == value:
            _LOGGER.debug("rgblevel: value already %s, skipping command", value)
            return
        self._rgblevel = value  # optimistic update
        self._send_command(RGB_LEVEL, value)

    @property
    def ambient_light(self) -> bool | None:
        """Return ambient light on/off state.

        Uses the model's boolean light state if available, or the legacy
        ``rgblevel`` for older firmware.
        """
        if self._atm_on is not None:
            return self._atm_on
        if self._rgblevel is None:
            return None
        return int(self._rgblevel) > 0

    @ambient_light.setter
    def ambient_light(self, value: bool) -> None:
        """Set ambient light on/off.

        Uses the model's boolean light command or ``rgblevel`` (2=on, 0=off).
        """
        _LOGGER.debug("ambient_light: ambient_light.setter(%s) --> %s", self.name, value)
        if self._atm_on is not None or self.device_definition.ambient_light_on_key is not None:
            self.atm_on = value
        else:
            desired = 2 if value else 0
            if self._rgblevel == desired:
                _LOGGER.debug("ambient_light: value already %s, skipping command", value)
                return
            self._rgblevel = desired  # optimistic update
            self._send_command(RGB_LEVEL, desired)

    @property
    def atm_on(self) -> bool | None:
        """Return the ambient ring's boolean on/off state."""
        return self._atm_on

    @atm_on.setter
    def atm_on(self, value: bool) -> None:
        """Set ambient light on/off using the model's boolean command key."""
        _LOGGER.debug("atm_on: atm_on.setter(%s) --> %s", self.name, value)
        if self._atm_on == value:
            _LOGGER.debug("atm_on: value already %s, skipping command", value)
            return
        self._atm_on = value  # optimistic update
        self._send_command(self._ambient_light_on_key, value)

    @property
    def atm_mode(self) -> str | None:
        """Return the ambient light animation mode string for newer firmware (e.g. 'Breath', 'Circle')."""
        return self._atm_mode

    @atm_mode.setter
    def atm_mode(self, value: str) -> None:
        """Set the ambient light animation mode string (newer firmware)."""
        _LOGGER.debug("atm_mode: atm_mode.setter(%s) --> %s", self.name, value)
        if self._atm_mode == value:
            _LOGGER.debug("atm_mode: value already %s, skipping command", value)
            return
        self._atm_mode = value  # optimistic update
        self._send_command(ATMMODE_KEY, value)

    @property
    def atm_color(self) -> int | None:
        """Return the ambient light RGB color as a 24-bit int (newer firmware, atmcolor key)."""
        return self._atm_color

    @atm_color.setter
    def atm_color(self, value: int) -> None:
        """Set the ambient light RGB color as a 24-bit int (newer firmware, atmcolor key)."""
        _LOGGER.debug("atm_color: atm_color.setter(%s) --> %s", self.name, value)
        if self._atm_color == value:
            _LOGGER.debug("atm_color: value already %s, skipping command", value)
            return
        self._atm_color = value  # optimistic update
        self._send_command(ATMCOLOR_KEY, value)

    @property
    def atm_brightness(self) -> int | None:
        """Return the ambient light brightness level (newer firmware, atmbri key)."""
        return self._atm_brightness

    @atm_brightness.setter
    def atm_brightness(self, value: int) -> None:
        """Set the ambient light brightness level (newer firmware, atmbri key)."""
        _LOGGER.debug("atm_brightness: atm_brightness.setter(%s) --> %s", self.name, value)
        if self._atm_brightness == value:
            _LOGGER.debug("atm_brightness: value already %s, skipping command", value)
            return
        self._atm_brightness = value  # optimistic update
        self._send_command(ATMBRI_KEY, value)

    @property
    def rgbmode(self) -> int | None:
        """Return the ambient light mode (0=humidity indicator, 1=fixed color)."""
        return self._rgbmode

    @rgbmode.setter
    def rgbmode(self, value: int) -> None:
        """Set the ambient light mode."""
        _LOGGER.debug("rgbmode: rgbmode.setter(%s) --> %s", self.name, value)
        if self._rgbmode == value:
            _LOGGER.debug("rgbmode: value already %s, skipping command", value)
            return
        self._rgbmode = value  # optimistic update
        self._send_command(RGB_MODE, value)

    @property
    def rgbcolor(self) -> int | None:
        """Return the ambient light RGB color as a packed 24-bit integer."""
        return self._rgbcolor

    @rgbcolor.setter
    def rgbcolor(self, value: int) -> None:
        """Set the ambient light RGB color (packed 24-bit integer)."""
        _LOGGER.debug("rgbcolor: rgbcolor.setter(%s) --> %s", self.name, value)
        if self._rgbcolor == value:
            _LOGGER.debug("rgbcolor: value already %s, skipping command", value)
            return
        self._rgbcolor = value  # optimistic update
        self._send_command(RGB_COLOR, value)

    @property
    def rgbth(self):
        """Return raw rgbth string (e.g. '30,65') for ambient light thresholds."""
        return self._rgbth

    @property
    def rgbth_low(self) -> int | None:
        """Return low humidity threshold for ambient light."""
        if not self._rgbth or not isinstance(self._rgbth, str) or "," not in self._rgbth:
            return None
        try:
            low_str, _ = self._rgbth.split(",", 1)
            return int(low_str.strip())
        except (ValueError, AttributeError):
            return None

    @rgbth_low.setter
    def rgbth_low(self, value: int) -> None:
        """Set low humidity threshold for ambient light."""
        high = self.rgbth_high
        value = int(value)
        if high is not None and value > high - 5:
            raise ValueError(f"Low humidity threshold {value} must be at least 5 less than high threshold {high}")
        payload = f"{value},{high if high is not None else 0}"
        if self._rgbth == payload:
            return
        self._rgbth = payload  # optimistic update
        self._send_command(RGB_TH, payload)

    @property
    def rgbth_high(self) -> int | None:
        """Return high humidity threshold for ambient light."""
        if not self._rgbth or not isinstance(self._rgbth, str) or "," not in self._rgbth:
            return None
        try:
            _, high_str = self._rgbth.split(",", 1)
            return int(high_str.strip())
        except (ValueError, AttributeError):
            return None

    @rgbth_high.setter
    def rgbth_high(self, value: int) -> None:
        """Set high humidity threshold for ambient light."""
        low = self.rgbth_low
        value = int(value)
        if low is not None and value < low + 5:
            raise ValueError(f"High humidity threshold {value} must be at least 5 greater than low threshold {low}")
        payload = f"{low if low is not None else 0},{value}"
        if self._rgbth == payload:
            return
        self._rgbth = payload  # optimistic update
        self._send_command(RGB_TH, payload)

    @property
    def scheon(self):
        """Returns `True` if the device is on, `False` otherwise."""
        return self._scheon

    @scheon.setter
    def scheon(self, value: bool):
        """Set if the fan is on or off"""
        _LOGGER.debug("scheon: scheon.setter - %s", value)
        if self._scheon == value:
            _LOGGER.debug("scheon: scheon - value already %s, skipping command", value)
            return
        self._send_command(SCHEDULE_ENABLE, value)

    @mode.setter
    def mode(self, value: str) -> None:
        if self._modes is None:
            raise NotImplementedError("Attempting to set mode on a device that doesn't support modes.")
        numeric_value = Helpers.value_from_name(self._modes, value)
        if numeric_value is not None:
            if self._mode == numeric_value:
                _LOGGER.debug("mode: mode - value already %s, skipping command", value)
                return
            self._send_command(MODE_KEY, numeric_value)
        else:
            raise ValueError(f"Preset mode {value} is not in the acceptable list: {self._modes}")

    def update_state(self, state: dict):
        """Process the state dictionary from the REST API."""
        super().update_state(state)  # handles _is_on

        self._mode = self.get_state_update_value(state, MODE_KEY)
        self._mute_on = self.get_state_update_value(state, MUTEON_KEY)
        self._humidity = self.get_state_update_value(state, HUMIDITY_KEY)
        self._target_humidity = self.get_state_update_value(state, TARGET_AUTO_HUMIDITY_KEY)
        self._sleep_target_humidity = self.get_state_update_value(state, TARGET_SLEEP_HUMIDITY_KEY)
        self._ledkepton = self.get_state_update_value(state, LEDKEPTON_KEY)
        self._ledlevel = self.get_state_update_value_mapped(state, LEDLEVEL_KEY, LEDLEVEL_MAP)
        self._wrong = self.get_state_update_value_mapped(state, WATER_LEVEL_STATUS_KEY, WATER_LEVEL_STATUS_MAP)
        self._water_level_percent = self.get_state_update_value(state, WATER_LEVEL_PERCENT_KEY)
        self._worktime = self.get_state_update_value(state, WORKTIME_KEY)
        self._foglevel = self.get_state_update_value(state, FOGLEVEL_INTERNAL_KEY)
        self._rgblevel = self.get_state_update_value(state, RGB_LEVEL)
        self._rgbth = self.get_state_update_value(state, RGB_TH)
        self._rgbmode = self.get_state_update_value(state, RGB_MODE)
        self._rgbcolor = self.get_state_update_value(state, RGB_COLOR)
        self._scheon = self.get_state_update_value(state, SCHEDULE_ENABLE)
        self._fog_level = self.get_state_update_value(state, FOG_LEVEL_KEY)
        self._filtertime = self.get_state_update_value(state, FILTERTIME_KEY)
        self._filteron = self.get_state_update_value(state, FILTERON_KEY)
        self._suspend = self.get_state_update_value(state, SUSPEND_KEY)
        self._warm_mist = self.get_state_update_value(state, HOTFOGON_KEY)
        val_drystate = self.get_state_update_value(state, DRYSTATE_KEY)
        self._drystate = val_drystate if isinstance(val_drystate, int) and not isinstance(val_drystate, bool) else None
        val_drytimeleft = self.get_state_update_value(state, DRYTIMELEFT_KEY)
        self._drytimeleft = val_drytimeleft if isinstance(val_drytimeleft, int) and not isinstance(val_drytimeleft, bool) else None
        drytime_obj = state.get(DRYTIMELEFT_KEY)
        raw_ts = drytime_obj.get(TIMESTAMP_KEY) if isinstance(drytime_obj, dict) else None
        if self._drytimeleft is None:
            self._drytimeleft_ts = None
        elif isinstance(raw_ts, (int, float)) and not isinstance(raw_ts, bool) and raw_ts > 0:
            self._drytimeleft_ts = int(raw_ts)
        else:
            self._drytimeleft_ts = int(time.time())
        val_drylevel = self.get_state_update_value(state, DRYLEVEL_KEY)
        self._drylevel = val_drylevel if isinstance(val_drylevel, int) and not isinstance(val_drylevel, bool) else None
        val_autodryon = self.get_state_update_value(state, AUTODRYON_KEY)
        self._autodryon = val_autodryon if isinstance(val_autodryon, bool) else None
        # Boolean ambient light and optional atm* settings.
        self._atm_on = self.get_state_update_value(state, self._ambient_light_on_key)
        self._atm_mode = self.get_state_update_value(state, ATMMODE_KEY)
        self._atm_color = self.get_state_update_value(state, ATMCOLOR_KEY)
        self._atm_brightness = self.get_state_update_value(state, ATMBRI_KEY)

    def handle_server_update(self, message):
        """Process a websocket update"""
        if _LOGGER.isEnabledFor(logging.DEBUG):
            _LOGGER.debug("handle_server_update: %s received %s", self.name, Helpers.api_log_json(message))

        val_poweron = self.get_server_update_key_value(message, POWERON_KEY)
        if isinstance(val_poweron, bool):
            self._is_on = val_poweron
            _LOGGER.debug("handle_server_update: handle_server_update - poweron is %s", self._is_on)

        val_mode = self.get_server_update_key_value(message, MODE_KEY)
        if isinstance(val_mode, int):
            self._mode = val_mode

        val_worktime = self.get_server_update_key_value(message, WORKTIME_KEY)
        if isinstance(val_worktime, int):
            self._worktime = val_worktime

        val_water_level = self.get_server_update_key_value(message, WATER_LEVEL_STATUS_KEY)
        if isinstance(val_water_level, int):
            val_water_level = WATER_LEVEL_STATUS_MAP.get(val_water_level, val_water_level)
            self._wrong = val_water_level

        val_water_level_percent = self.get_server_update_key_value(message, WATER_LEVEL_PERCENT_KEY)
        if isinstance(val_water_level_percent, int):
            self._water_level_percent = val_water_level_percent

        val_foglevel = self.get_server_update_key_value(message, FOGLEVEL_INTERNAL_KEY)
        if isinstance(val_foglevel, int):
            self._foglevel = val_foglevel

        val_rgblevel = self.get_server_update_key_value(message, RGB_LEVEL)
        if isinstance(val_rgblevel, int):
            self._rgblevel = val_rgblevel

        val_rgbth = self.get_server_update_key_value(message, RGB_TH)
        if isinstance(val_rgbth, str):
            self._rgbth = val_rgbth

        val_rgbmode = self.get_server_update_key_value(message, RGB_MODE)
        if isinstance(val_rgbmode, int):
            self._rgbmode = val_rgbmode

        val_rgbcolor = self.get_server_update_key_value(message, RGB_COLOR)
        if isinstance(val_rgbcolor, int):
            self._rgbcolor = val_rgbcolor

        val_ledlevel = self.get_server_update_key_value(message, LED_LEVEL_KEY)
        if isinstance(val_ledlevel, int):
            self._ledlevel = val_ledlevel

        val_ledlevel = self.get_server_update_key_value(message, LED_LEVEL_KEY)
        if isinstance(val_ledlevel, int):
            self._ledlevel = val_ledlevel

        val_scheon = self.get_server_update_key_value(message, SCHEDULE_ENABLE)
        if isinstance(val_scheon, bool):
            self._scheon = val_scheon

        val_mute_on = self.get_server_update_key_value(message, MUTEON_KEY)
        if isinstance(val_mute_on, bool):
            self._mute_on = val_mute_on

        val_humidity = self.get_server_update_key_value(message, HUMIDITY_KEY)
        if isinstance(val_humidity, int):
            self._humidity = val_humidity
            _LOGGER.debug("handle_server_update: handle_server_update - humidity is %s", self._humidity)

        val_target_humidity = self.get_server_update_key_value(message, TARGET_AUTO_HUMIDITY_KEY)
        if isinstance(val_target_humidity, int):
            self._target_humidity = val_target_humidity
            _LOGGER.debug("handle_server_update: handle_server_update - target_humidity is %s", self._target_humidity)

        val_sleep_target_humidity = self.get_server_update_key_value(message, TARGET_SLEEP_HUMIDITY_KEY)
        if isinstance(val_sleep_target_humidity, int):
            self._sleep_target_humidity = val_sleep_target_humidity
            _LOGGER.debug("handle_server_update: handle_server_update - sleep_target_humidity is %s", self._sleep_target_humidity)

        val_ledkepton = self.get_server_update_key_value(message, LEDKEPTON_KEY)
        if isinstance(val_ledkepton, bool):
            self._ledkepton = val_ledkepton

        val_ledlevel = self.get_server_update_key_value(message, LEDLEVEL_KEY)
        if isinstance(val_ledlevel, int):
            self._ledlevel = LEDLEVEL_MAP.get(val_ledlevel, LIGHT_OFF)

        val_fog_level = self.get_server_update_key_value(message, FOG_LEVEL_KEY)
        if isinstance(val_fog_level, int):
            self._fog_level = val_fog_level
            _LOGGER.debug("handle_server_update: handle_server_update - fog_level is %s", self._fog_level)
            
        val_filtertime = self.get_server_update_key_value(message, FILTERTIME_KEY)
        if isinstance(val_filtertime, int):
            self._filtertime = val_filtertime

        val_filteron = self.get_server_update_key_value(message, FILTERON_KEY)
        if isinstance(val_filteron, bool):
            self._filteron = val_filteron

        val_suspend = self.get_server_update_key_value(message, SUSPEND_KEY)
        if isinstance(val_suspend, bool):
            self._suspend = val_suspend

        val_warm_mist = self.get_server_update_key_value(message, HOTFOGON_KEY)
        if isinstance(val_warm_mist, bool):
            self._warm_mist = val_warm_mist

        val_drystate = self.get_server_update_key_value(message, DRYSTATE_KEY)
        if isinstance(val_drystate, int) and not isinstance(val_drystate, bool):
            self._drystate = val_drystate

        val_drytimeleft = self.get_server_update_key_value(message, DRYTIMELEFT_KEY)
        if isinstance(val_drytimeleft, int) and not isinstance(val_drytimeleft, bool):
            self._drytimeleft = val_drytimeleft
            self._drytimeleft_ts = int(time.time())

        val_drylevel = self.get_server_update_key_value(message, DRYLEVEL_KEY)
        if isinstance(val_drylevel, int) and not isinstance(val_drylevel, bool):
            self._drylevel = val_drylevel

        val_autodryon = self.get_server_update_key_value(message, AUTODRYON_KEY)
        if isinstance(val_autodryon, bool):
            self._autodryon = val_autodryon

        # Boolean ambient light and optional atm* settings.
        val_atm_on = self.get_server_update_key_value(message, self._ambient_light_on_key)
        if isinstance(val_atm_on, bool):
            self._atm_on = val_atm_on

        val_atm_mode = self.get_server_update_key_value(message, ATMMODE_KEY)
        if isinstance(val_atm_mode, str):
            self._atm_mode = val_atm_mode

        val_atm_color = self.get_server_update_key_value(message, ATMCOLOR_KEY)
        if isinstance(val_atm_color, int):
            self._atm_color = val_atm_color

        val_atm_brightness = self.get_server_update_key_value(message, ATMBRI_KEY)
        if isinstance(val_atm_brightness, int):
            self._atm_brightness = val_atm_brightness
