"""Tests for the Dreo Ceiling heater HA class."""

import math
from fractions import Fraction
from unittest.mock import MagicMock

import pytest
from custom_components.dreo import climate
from .testdevicebase import TestDeviceBase
from .custommocks import PyDreoDeviceMock

from homeassistant.components.climate import (
    HVACMode,
    ClimateEntityFeature,
    SWING_OFF,
    SWING_ON,
    PRESET_NONE,
    ATTR_TEMPERATURE,
)
from homeassistant.const import UnitOfTemperature
from homeassistant.helpers.temperature import display_temp
from homeassistant.util.unit_conversion import TemperatureConverter

from custom_components.dreo.pydreo.constant import (
    HEAT_RANGE,
    ECOLEVEL_RANGE,
    PRESET_ECO,
    HeaterOscillationAngles,
    DreoHeaterMode,
    ANGLE_OSCANGLE_MAP,
    OSCANGLE_ANGLE_MAP,
)


class TestDreoHeaterHA(TestDeviceBase):
    """Test the Dreo Ceiling heater HA class."""

    def test_ceiling_heater_simple(self):
        """Test the Dreo Ceiling heater HA class."""

        mocked_pydreo_heater: PyDreoDeviceMock = self.create_mock_device(
            name="Test Heater",
            serial_number="123456",
            features={
                "poweron": True,
                "temperature": 75,
                "device_ranges": {HEAT_RANGE: (1, 3), ECOLEVEL_RANGE: (41, 95)},
                "htalevel": 2,
                "ecolevel": 70,
                "mode": DreoHeaterMode.HOTAIR,  # Use string mode instead of HVACMode enum
            },
            modes=[
                DreoHeaterMode.COOLAIR,
                DreoHeaterMode.HOTAIR,
                DreoHeaterMode.ECO,
                DreoHeaterMode.OFF,
            ],
            swing_modes=[
                HeaterOscillationAngles.OSC,
                HeaterOscillationAngles.SIXTY,
                HeaterOscillationAngles.NINETY,
                HeaterOscillationAngles.ONE_TWENTY,
            ],
        )

        test_heater = climate.DreoHeaterHA(mocked_pydreo_heater)
        assert test_heater.is_on is True
        # Name is derived from translation_key + has_entity_name (resolved by the
        # entity platform at runtime), not a hardcoded _attr_name.
        assert test_heater.translation_key == "heater"
        assert not hasattr(test_heater, "_attr_name")
        assert test_heater.unique_id is not None
        assert test_heater.native_current_temperature == 75
        assert test_heater.hvac_mode == HVACMode.HEAT

        # Test HVAC mode changes: turning off must NOT change the mode to "off".
        # The last known active mode is preserved so that when the device powers
        # back on, hvac_mode can correctly reflect the active mode.
        test_heater.set_hvac_mode(HVACMode.OFF)
        assert mocked_pydreo_heater.poweron is False
        assert mocked_pydreo_heater.mode != DreoHeaterMode.OFF, (
            "set_hvac_mode(OFF) must not set mode to 'off'; "
            "the last known active mode must be preserved"
        )

        test_heater.set_hvac_mode(HVACMode.HEAT)
        assert mocked_pydreo_heater.mode == DreoHeaterMode.HOTAIR

        test_heater.set_preset_mode(PRESET_ECO)
        assert mocked_pydreo_heater.mode == DreoHeaterMode.ECO

        test_heater.set_hvac_mode(HVACMode.FAN_ONLY)
        assert mocked_pydreo_heater.mode == DreoHeaterMode.COOLAIR

        # Test heat level presets (H1, H2, H3)
        assert "h1" in test_heater.preset_modes
        assert "h2" in test_heater.preset_modes
        assert "h3" in test_heater.preset_modes

        # Test setting H1 preset
        test_heater.set_preset_mode("h1")
        assert mocked_pydreo_heater.htalevel == 1
        assert mocked_pydreo_heater.mode == DreoHeaterMode.HOTAIR

        # Test setting H2 preset
        test_heater.set_preset_mode("h2")
        assert mocked_pydreo_heater.htalevel == 2
        assert mocked_pydreo_heater.mode == DreoHeaterMode.HOTAIR

        # Test setting H3 preset
        test_heater.set_preset_mode("h3")
        assert mocked_pydreo_heater.htalevel == 3
        assert mocked_pydreo_heater.mode == DreoHeaterMode.HOTAIR

        # Test that preset mode reflects heat level when in HOTAIR mode
        mocked_pydreo_heater.htalevel = 1
        mocked_pydreo_heater.mode = DreoHeaterMode.HOTAIR
        assert test_heater.preset_mode == "h1"

        mocked_pydreo_heater.htalevel = 2
        assert test_heater.preset_mode == "h2"

        mocked_pydreo_heater.htalevel = 3
        assert test_heater.preset_mode == "h3"

    def test_target_temperature_available_when_off(self):
        """Test that target temperature is available even when device is OFF.

        This is a regression test for issue where target temperature showed as
        unavailable when the device was OFF, even though the device stores the
        target temperature (ecolevel) and it should remain visible to users.
        """
        # Create a heater device that supports ECO mode (and thus has ecolevel/target temp)
        mocked_pydreo_heater: PyDreoDeviceMock = self.create_mock_device(
            name="WH517S Test Heater",
            serial_number="123456",
            features={
                "poweron": False,  # Device is OFF
                "temperature": 67,  # Current temperature
                "device_ranges": {HEAT_RANGE: (1, 3), ECOLEVEL_RANGE: (41, 95)},
                "htalevel": 3,
                "ecolevel": 72,  # Target temperature stored in device
                "mode": DreoHeaterMode.OFF,  # Mode is OFF
            },
            modes=[
                DreoHeaterMode.COOLAIR,
                DreoHeaterMode.HOTAIR,
                DreoHeaterMode.ECO,
                DreoHeaterMode.OFF,
            ],
            swing_modes=None,
        )

        test_heater = climate.DreoHeaterHA(mocked_pydreo_heater)

        # Verify device is OFF
        assert test_heater.is_on is False
        assert test_heater.hvac_mode == HVACMode.OFF

        # Verify target temperature is available (ecolevel is set)
        assert test_heater.native_target_temperature == 72
        assert mocked_pydreo_heater.ecolevel == 72

        # The key assertion: TARGET_TEMPERATURE feature should be supported
        # even when the device is OFF, as long as the device has ecolevel capability
        supported_features = test_heater.supported_features
        assert supported_features & ClimateEntityFeature.TARGET_TEMPERATURE, (
            "TARGET_TEMPERATURE feature should be supported when device has ecolevel, even when OFF"
        )

        # Also verify that when we turn the device ON and set to ECO mode,
        # the target temperature is still available
        mocked_pydreo_heater.poweron = True
        mocked_pydreo_heater.mode = DreoHeaterMode.ECO
        test_heater.set_preset_mode(PRESET_ECO)

        assert test_heater.preset_mode == PRESET_ECO
        assert test_heater.native_target_temperature == 72
        supported_features_eco = test_heater.supported_features
        assert supported_features_eco & ClimateEntityFeature.TARGET_TEMPERATURE, "TARGET_TEMPERATURE feature should be supported in ECO mode"

    def test_set_temperature_in_eco_mode(self):
        """Test that target temperature can be set when device is in ECO mode."""
        # Create a heater device in ECO mode
        mocked_pydreo_heater: PyDreoDeviceMock = self.create_mock_device(
            name="WH517S Test Heater ECO",
            serial_number="123456",
            features={
                "poweron": True,  # Device is ON
                "temperature": 67,  # Current temperature
                "device_ranges": {HEAT_RANGE: (1, 3), ECOLEVEL_RANGE: (41, 95)},
                "htalevel": 3,
                "ecolevel": 72,  # Initial target temperature
                "mode": DreoHeaterMode.ECO,  # Mode is ECO
            },
            modes=[
                DreoHeaterMode.COOLAIR,
                DreoHeaterMode.HOTAIR,
                DreoHeaterMode.ECO,
                DreoHeaterMode.OFF,
            ],
            swing_modes=None,
        )

        test_heater = climate.DreoHeaterHA(mocked_pydreo_heater)

        # Verify device is in ECO mode
        assert test_heater.is_on is True
        assert test_heater.hvac_mode == HVACMode.HEAT  # ECO maps to HEAT
        assert test_heater.preset_mode == PRESET_ECO

        # Verify target temperature is initially 72
        assert test_heater.native_target_temperature == 72

        # Set a new target temperature
        from homeassistant.components.climate import ATTR_TEMPERATURE

        test_heater.set_temperature(**{ATTR_TEMPERATURE: 80})

        # Verify the target temperature was updated
        assert mocked_pydreo_heater.ecolevel == 80
        assert test_heater.native_target_temperature == 80

    def test_set_temperature_in_off_mode(self):
        """Test that set_temperature sends a command to the device even when in OFF mode.

        Regression test: previously the else branch hardcoded _attr_target_temperature=4
        and never called self.device.ecolevel, so no command reached the device.
        """
        mocked_pydreo_heater: PyDreoDeviceMock = self.create_mock_device(
            name="WH517S Test Heater OFF",
            serial_number="123456",
            features={
                "poweron": False,
                "temperature": 67,
                "device_ranges": {HEAT_RANGE: (1, 3), ECOLEVEL_RANGE: (41, 95)},
                "htalevel": 3,
                "ecolevel": 72,
                "mode": DreoHeaterMode.OFF,
            },
            modes=[
                DreoHeaterMode.COOLAIR,
                DreoHeaterMode.HOTAIR,
                DreoHeaterMode.ECO,
                DreoHeaterMode.OFF,
            ],
            swing_modes=None,
        )

        test_heater = climate.DreoHeaterHA(mocked_pydreo_heater)

        assert test_heater.hvac_mode == HVACMode.OFF

        from homeassistant.components.climate import ATTR_TEMPERATURE

        test_heater.set_temperature(**{ATTR_TEMPERATURE: 80})

        # The command must reach the device (ecolevel updated), not silently dropped
        assert mocked_pydreo_heater.ecolevel == 80
        assert test_heater.native_target_temperature == 80

    def test_set_temperature_in_fan_only_mode(self):
        """Test that set_temperature sends a command to the device when in FAN_ONLY mode.

        Regression test: previously the else branch hardcoded _attr_target_temperature=4
        and never called self.device.ecolevel, so no command reached the device.
        """
        mocked_pydreo_heater: PyDreoDeviceMock = self.create_mock_device(
            name="WH517S Test Heater FAN_ONLY",
            serial_number="123456",
            features={
                "poweron": True,
                "temperature": 67,
                "device_ranges": {HEAT_RANGE: (1, 3), ECOLEVEL_RANGE: (41, 95)},
                "htalevel": None,
                "ecolevel": 72,
                "mode": DreoHeaterMode.COOLAIR,
            },
            modes=[
                DreoHeaterMode.COOLAIR,
                DreoHeaterMode.HOTAIR,
                DreoHeaterMode.ECO,
                DreoHeaterMode.OFF,
            ],
            swing_modes=None,
        )

        test_heater = climate.DreoHeaterHA(mocked_pydreo_heater)

        assert test_heater.hvac_mode == HVACMode.FAN_ONLY

        from homeassistant.components.climate import ATTR_TEMPERATURE

        test_heater.set_temperature(**{ATTR_TEMPERATURE: 78})

        # The command must reach the device (ecolevel updated), not silently dropped
        assert mocked_pydreo_heater.ecolevel == 78
        assert test_heater.native_target_temperature == 78

    def test_set_temperature_rounds_up(self):
        """set_temperature rounds the Fahrenheit target up, as the Dreo app does (issue #951).

        HA converts a Celsius target to Fahrenheit before calling set_temperature. The app
        sends the °F value rounded up, so 18 °C (64.4 °F) is 65 and 22 °C (71.6 °F) is 72.
        """
        mocked_pydreo_heater: PyDreoDeviceMock = self.create_mock_device(
            name="HSH003S Test Heater",
            serial_number="123456",
            features={
                "poweron": True,
                "temperature": 67,
                "device_ranges": {HEAT_RANGE: (1, 3), ECOLEVEL_RANGE: (41, 95)},
                "htalevel": 3,
                "ecolevel": 72,
                "mode": DreoHeaterMode.ECO,
            },
            modes=[
                DreoHeaterMode.COOLAIR,
                DreoHeaterMode.HOTAIR,
                DreoHeaterMode.ECO,
                DreoHeaterMode.OFF,
            ],
            swing_modes=None,
        )

        test_heater = climate.DreoHeaterHA(mocked_pydreo_heater)

        for fahrenheit, expected in ((69.8, 70), (77.0, 77), (64.4, 65), (71.6, 72), (70, 70)):
            test_heater.set_temperature(**{ATTR_TEMPERATURE: fahrenheit})
            assert mocked_pydreo_heater.ecolevel == expected
            # Fahrenheit users see the device value unchanged.
            assert test_heater.native_target_temperature == expected

    def _celsius_heater(self):
        """A heater whose HA instance uses Celsius."""
        mocked_pydreo_heater: PyDreoDeviceMock = self.create_mock_device(
            name="HSH006S Test Heater",
            serial_number="HSH006S",
            features={
                "poweron": True,
                "temperature": 70,
                "device_ranges": {HEAT_RANGE: (1, 3), ECOLEVEL_RANGE: (41, 95)},
                "htalevel": 3,
                "ecolevel": 68,
                "mode": DreoHeaterMode.ECO,
            },
            modes=[DreoHeaterMode.COOLAIR, DreoHeaterMode.HOTAIR, DreoHeaterMode.ECO, DreoHeaterMode.OFF],
            swing_modes=None,
        )
        test_heater = climate.DreoHeaterHA(mocked_pydreo_heater)
        test_heater.hass = MagicMock()
        test_heater.hass.config.units.temperature_unit = UnitOfTemperature.CELSIUS
        return test_heater, mocked_pydreo_heater

    def _set_celsius(self, test_heater, celsius):
        """Set a target the way HA's climate.set_temperature does: convert to the entity's unit first."""
        test_heater.set_temperature(
            **{ATTR_TEMPERATURE: TemperatureConverter.convert(celsius, UnitOfTemperature.CELSIUS, UnitOfTemperature.FAHRENHEIT)}
        )

    def _shown_celsius(self, test_heater):
        """The target as HA shows it: converted to °C and rounded to the entity's precision."""
        return display_temp(test_heater.hass, test_heater.native_target_temperature, test_heater.native_temperature_unit, test_heater.precision)

    def test_celsius_target_matches_dreo_app(self):
        """Every whole °C from 5 to 35 sends the ecolevel the Dreo app sends (issue #951).

        Measured on a DR-HSH006S: 7 °C -> 45, 8 °C -> 47, 9 °C -> 49, 10 °C -> 50, and for all
        31 whole degrees the app sends ceil(°C * 9/5 + 32).
        """
        test_heater, device = self._celsius_heater()

        for celsius, ecolevel in ((7, 45), (8, 47), (9, 49), (10, 50)):
            self._set_celsius(test_heater, celsius)
            assert device.ecolevel == ecolevel

        for celsius in range(5, 36):
            self._set_celsius(test_heater, celsius)
            assert device.ecolevel == math.ceil(Fraction(celsius) * 9 / 5 + 32)

    def test_celsius_target_shows_back_as_set(self):
        """A Celsius target shows back as set, not as the °F value converted back (issue #951).

        Before the fix 8 °C (ecolevel 47) showed as 8.5 and 22.5 °C (ecolevel 73) as 23.
        """
        test_heater, device = self._celsius_heater()

        for celsius in [*range(5, 36), 22.5, 7.5]:
            self._set_celsius(test_heater, celsius)
            assert self._shown_celsius(test_heater) == celsius

        # The heater only takes whole °F: 9.5 °C sends the same ecolevel as 10 °C and shows as 10.
        self._set_celsius(test_heater, 9.5)
        assert device.ecolevel == 50
        assert self._shown_celsius(test_heater) == 10

        # A target set from the app shows as the app's whole degree.
        for ecolevel, celsius in ((45, 7), (47, 8), (49, 9), (50, 10)):
            device.ecolevel = ecolevel
            assert self._shown_celsius(test_heater) == celsius

        # Every ecolevel the device accepts shows as a value that sends it back unchanged.
        for ecolevel in range(41, 96):
            device.ecolevel = ecolevel
            self._set_celsius(test_heater, self._shown_celsius(test_heater))
            assert device.ecolevel == ecolevel

    def _create_full_heater(self, **overrides):
        """Helper to create a heater with all modes and swing modes."""
        features = {
            "poweron": True,
            "temperature": 75,
            "device_ranges": {HEAT_RANGE: (1, 3), ECOLEVEL_RANGE: (41, 95)},
            "htalevel": 2,
            "ecolevel": 70,
            "mode": DreoHeaterMode.HOTAIR,
            "oscon": None,
            "oscmode": None,
            "oscangle": None,
        }
        features.update(overrides.pop("features_override", {}))
        axis_oscillation = overrides.pop("axis_oscillation", False)
        swing_modes = overrides.pop(
            "swing_modes",
            [
                HeaterOscillationAngles.OSC,
                HeaterOscillationAngles.SIXTY,
                HeaterOscillationAngles.NINETY,
                HeaterOscillationAngles.ONE_TWENTY,
            ],
        )
        kwargs = {
            "name": "Test Heater",
            "serial_number": "123456",
            "features": features,
            "modes": [
                DreoHeaterMode.COOLAIR,
                DreoHeaterMode.HOTAIR,
                DreoHeaterMode.ECO,
                DreoHeaterMode.OFF,
            ],
            "swing_modes": swing_modes,
        }
        kwargs.update(overrides)
        mock = self.create_mock_device(**kwargs)
        # Wire up device_definition to return real values
        device_ranges = features.get("device_ranges", {})
        mock.device_definition.device_ranges = device_ranges
        mock.device_definition.swing_modes = swing_modes
        mock.device_definition.axis_oscillation = axis_oscillation
        mock.device_definition.use_eco_for_heat = False
        mock.heat_range = device_ranges.get(HEAT_RANGE, (1, 3))
        return mock, climate.DreoHeaterHA(mock)

    def test_device_info(self):
        """Test device_info property returns expected DeviceInfo."""
        mock, heater = self._create_full_heater()
        info = heater.device_info
        assert info is not None

    def test_oscon_property(self):
        """Test oscon property returns device oscon value."""
        mock, heater = self._create_full_heater(features_override={"oscon": True})
        assert heater.oscon is True

    def test_oscangle_property_mapped(self):
        """Test oscangle property when value is in ANGLE_OSCANGLE_MAP."""
        mock, heater = self._create_full_heater(features_override={"oscangle": 60})
        assert heater.oscangle == ANGLE_OSCANGLE_MAP[60]

    def test_oscangle_property_unmapped(self):
        """Test oscangle property returns None for unmapped value."""
        mock, heater = self._create_full_heater(features_override={"oscangle": 999})
        assert heater.oscangle is None

    def test_htalevels_count(self):
        """Test htalevels_count returns correct count from heat_range."""
        mock, heater = self._create_full_heater()
        assert heater.htalevels_count == 3  # range (1,3) = 3 states

    def test_extra_state_attributes(self):
        """Test extra_state_attributes returns model."""
        mock, heater = self._create_full_heater()
        attrs = heater.extra_state_attributes
        assert "model" in attrs

    def test_preset_mode_when_off(self):
        """Test preset_mode returns PRESET_NONE when device is off."""
        mock, heater = self._create_full_heater(features_override={"poweron": False, "mode": DreoHeaterMode.OFF})
        assert heater.preset_mode == PRESET_NONE

    def test_set_preset_mode_invalid(self):
        """Test set_preset_mode with invalid preset logs warning."""
        mock, heater = self._create_full_heater()
        # Should not raise, just log a warning
        heater.set_preset_mode("INVALID_PRESET")
        # Mode should not have changed
        assert mock.mode == DreoHeaterMode.HOTAIR

    def test_set_preset_mode_none(self):
        """Test set_preset_mode with PRESET_NONE does nothing."""
        mock, heater = self._create_full_heater()
        original_mode = mock.mode
        heater.set_preset_mode(PRESET_NONE)
        # PRESET_NONE is not in HVAC_PRESET_TO_DREO_HEATER_MODE and is excluded from warning
        assert mock.mode == original_mode

    def test_turn_on_default(self):
        """Test turn_on falls back to HOTAIR when the device reports no usable mode."""
        mock, heater = self._create_full_heater(features_override={"poweron": False, "mode": DreoHeaterMode.OFF})
        heater.turn_on()
        assert mock.poweron is True
        assert mock.mode == DreoHeaterMode.HOTAIR

    def test_turn_on_keeps_eco(self):
        """Test turn_on leaves the device's ECO mode alone."""
        mock, heater = self._create_full_heater(features_override={"mode": DreoHeaterMode.ECO})
        heater.turn_on()
        assert mock.poweron is True
        assert mock.mode == DreoHeaterMode.ECO

    def test_turn_on_keeps_fan_only(self):
        """Test turn_on after turn_off leaves the device's COOLAIR (fan only) mode alone (issue #953)."""
        mock, heater = self._create_full_heater(features_override={"mode": DreoHeaterMode.COOLAIR})
        heater.turn_off()
        assert mock.poweron is False
        # The device keeps its mode while off; turn_on must not replace it
        heater.turn_on()
        assert mock.poweron is True
        assert mock.mode == DreoHeaterMode.COOLAIR

    def test_turn_on_keeps_hotair(self):
        """Test turn_on after turn_off leaves the device's HOTAIR mode alone."""
        mock, heater = self._create_full_heater(features_override={"mode": DreoHeaterMode.HOTAIR})
        heater.turn_off()
        heater.turn_on()
        assert mock.mode == DreoHeaterMode.HOTAIR

    def test_turn_off(self):
        """Test turn_off sets poweron to False."""
        mock, heater = self._create_full_heater()
        heater.turn_off()
        assert mock.poweron is False

    def test_oscon_setter(self):
        """Test oscon setter sets device oscon."""
        mock, heater = self._create_full_heater(features_override={"oscon": False})
        heater.oscon = True
        assert mock.oscon is True

    def test_oscangle_setter(self):
        """Test oscangle setter maps string to int angle."""
        mock, heater = self._create_full_heater(features_override={"oscangle": 0})
        heater.oscangle = "60°"
        assert mock.oscangle == OSCANGLE_ANGLE_MAP["60°"]

    def test_panel_sound(self):
        """Test panel_sound sets muteon to opposite."""
        mock, heater = self._create_full_heater()
        heater.panel_sound(True)
        assert mock.muteon is False
        heater.panel_sound(False)
        assert mock.muteon is True

    def test_muteon(self):
        """Test muteon sets device muteon."""
        mock, heater = self._create_full_heater()
        heater.muteon(True)
        assert mock.muteon is True
        heater.muteon(False)
        assert mock.muteon is False

    def test_min_temp(self):
        """Test min_temp returns first value of ECOLEVEL_RANGE."""
        mock, heater = self._create_full_heater()
        assert heater.min_temp == 41

    def test_max_temp(self):
        """Test max_temp returns second value of ECOLEVEL_RANGE."""
        mock, heater = self._create_full_heater()
        assert heater.max_temp == 95

    def test_target_temperature_step(self):
        """Test target_temperature_step is left to the frontend's unit-based default."""
        mock, heater = self._create_full_heater()
        assert heater.target_temperature_step is None

    def test_hvac_modes_property(self):
        """Test hvac_modes returns the list of available modes."""
        mock, heater = self._create_full_heater()
        modes = heater.hvac_modes
        assert isinstance(modes, list)
        assert HVACMode.HEAT in modes

    def test_set_hvac_mode_unsupported(self):
        """Test set_hvac_mode with unsupported mode does nothing."""
        mock, heater = self._create_full_heater()
        original_mode = mock.mode
        # HVACMode.COOL is not in the supported modes
        heater.set_hvac_mode(HVACMode.COOL)
        assert mock.mode == original_mode

    def test_set_hvac_mode_heat_already_eco(self):
        """Test set_hvac_mode HEAT when already in ECO doesn't change mode."""
        mock, heater = self._create_full_heater(features_override={"mode": DreoHeaterMode.ECO})
        heater.set_hvac_mode(HVACMode.HEAT)
        # ECO is already a HEAT-compatible mode, should not change
        assert mock.mode == DreoHeaterMode.ECO

    def test_set_hvac_mode_heat_from_coolair(self):
        """Test set_hvac_mode HEAT from COOLAIR changes to HOTAIR."""
        mock, heater = self._create_full_heater(features_override={"mode": DreoHeaterMode.COOLAIR})
        heater.set_hvac_mode(HVACMode.HEAT)
        assert mock.mode == DreoHeaterMode.HOTAIR

    def test_swing_modes_property(self):
        """Test swing_modes returns the configured swing modes."""
        mock, heater = self._create_full_heater()
        modes = heater.swing_modes
        assert modes == ["oscillate", "60", "90", "120"]

    def test_swing_mode_with_oscmode(self):
        """Test swing_mode when oscmode is set (newer firmware)."""
        mock, heater = self._create_full_heater(features_override={"oscmode": 1})
        mode = heater.swing_mode
        assert mode == "oscillate"

    def test_swing_mode_with_oscmode_off(self):
        """Test swing_mode when oscmode is 0."""
        mock, heater = self._create_full_heater(features_override={"oscmode": 0})
        mode = heater.swing_mode
        assert mode == SWING_OFF

    def test_swing_mode_with_oscon_true(self):
        """Test swing_mode when oscon is True."""
        mock, heater = self._create_full_heater(features_override={"oscon": True, "oscmode": None})
        mode = heater.swing_mode
        assert mode == SWING_ON

    def test_swing_mode_with_oscangle(self):
        """Test swing_mode when oscangle is set."""
        mock, heater = self._create_full_heater(features_override={"oscon": None, "oscmode": None, "oscangle": 60})
        mode = heater.swing_mode
        assert mode == "60"

    def test_swing_mode_fallback_off(self):
        """Test swing_mode returns SWING_OFF when nothing is set."""
        mock, heater = self._create_full_heater(features_override={"oscon": None, "oscmode": None, "oscangle": None})
        mode = heater.swing_mode
        assert mode == SWING_OFF

    def test_set_swing_mode_oscmode(self):
        """Test set_swing_mode with oscmode-based device."""
        mock, heater = self._create_full_heater(features_override={"oscmode": 0})
        heater.set_swing_mode("Oscillate")
        assert mock.oscmode == 0
        heater.set_swing_mode("60")
        assert mock.oscmode == 2  # HEATER_SWING_OSCMODE_MAP maps SIXTY to 2

    def test_swing_mode_with_oscillation_axes(self):
        """714S (issue #982): oscmode is a bitmask of the oscillating axes."""
        axis_swing_modes = [SWING_OFF, "horizontal", "vertical", "both"]
        for oscmode, expected in ((0, SWING_OFF), (1, "horizontal"), (2, "vertical"), (3, "both")):
            mock, heater = self._create_full_heater(features_override={"oscmode": oscmode}, swing_modes=axis_swing_modes, axis_oscillation=True)
            assert heater.swing_mode == expected

    def test_set_swing_mode_oscillation_axes(self):
        """714S (issue #982): each swing mode sets the matching axes; other modes are ignored."""
        axis_swing_modes = [SWING_OFF, "horizontal", "vertical", "both"]
        for swing_mode, expected in (("horizontal", 1), ("vertical", 2), ("both", 3), (SWING_OFF, 0)):
            mock, heater = self._create_full_heater(features_override={"oscmode": None}, swing_modes=axis_swing_modes, axis_oscillation=True)
            heater.set_swing_mode(swing_mode)
            assert mock.oscmode == expected
        mock, heater = self._create_full_heater(features_override={"oscmode": 1}, swing_modes=axis_swing_modes, axis_oscillation=True)
        heater.set_swing_mode("120")
        assert mock.oscmode == 1

    def test_set_swing_mode_oscon(self):
        """Test set_swing_mode with oscon-based device."""
        mock, heater = self._create_full_heater(features_override={"oscon": False, "oscmode": None}, swing_modes=[SWING_OFF, SWING_ON])
        heater.set_swing_mode(SWING_ON)
        assert mock.oscon is True

    def test_set_swing_mode_oscon_off(self):
        """Test set_swing_mode to non-SWING_ON value via oscon."""
        mock, heater = self._create_full_heater(features_override={"oscon": True, "oscmode": None}, swing_modes=[SWING_ON, SWING_OFF])
        heater.set_swing_mode(SWING_OFF)
        assert mock.oscon is False

    def test_set_swing_mode_oscangle(self):
        """Test set_swing_mode with oscangle-based device."""
        mock, heater = self._create_full_heater(features_override={"oscon": None, "oscmode": None, "oscangle": 0})
        heater.set_swing_mode("60")
        assert mock.oscangle == OSCANGLE_ANGLE_MAP["60°"]

    def test_set_fan_mode_raises(self):
        """Test set_fan_mode raises NotImplementedError."""
        mock, heater = self._create_full_heater()
        with pytest.raises(NotImplementedError):
            heater.set_fan_mode("auto")

    def test_set_humidity_raises(self):
        """Test set_humidity raises NotImplementedError."""
        mock, heater = self._create_full_heater()
        with pytest.raises(NotImplementedError):
            heater.set_humidity(50)

    def test_set_swing_horizontal_mode_raises(self):
        """Test set_swing_horizontal_mode raises NotImplementedError."""
        mock, heater = self._create_full_heater()
        with pytest.raises(NotImplementedError):
            heater.set_swing_horizontal_mode("auto")

    def test_toggle_on_to_off(self):
        """Test toggle turns off when on."""
        mock, heater = self._create_full_heater(features_override={"poweron": True})
        heater.toggle()
        assert mock.poweron is False

    def test_toggle_off_to_on(self):
        """Test toggle turns on when off."""
        mock, heater = self._create_full_heater(features_override={"poweron": False, "mode": DreoHeaterMode.OFF})
        heater.toggle()
        assert mock.poweron is True

    def test_turn_aux_heat_off_raises(self):
        """Test turn_aux_heat_off raises NotImplementedError."""
        mock, heater = self._create_full_heater()
        with pytest.raises(NotImplementedError):
            heater.turn_aux_heat_off()

    def test_turn_aux_heat_on_raises(self):
        """Test turn_aux_heat_on raises NotImplementedError."""
        mock, heater = self._create_full_heater()
        with pytest.raises(NotImplementedError):
            heater.turn_aux_heat_on()

    def test_supported_features_swing_mode(self):
        """Test supported_features includes SWING_MODE when oscon is set."""
        mock, heater = self._create_full_heater(features_override={"oscon": True})
        assert heater.supported_features & ClimateEntityFeature.SWING_MODE

    def test_supported_features_swing_mode_via_oscmode(self):
        """Test supported_features includes SWING_MODE when oscmode is set."""
        mock, heater = self._create_full_heater(features_override={"oscmode": 0})
        assert heater.supported_features & ClimateEntityFeature.SWING_MODE

    def test_supported_features_swing_mode_via_oscangle(self):
        """Test supported_features includes SWING_MODE when oscangle is set (e.g. DR-HSH009S)."""
        mock, heater = self._create_full_heater(features_override={"oscon": None, "oscmode": None, "oscangle": 60})
        assert heater.supported_features & ClimateEntityFeature.SWING_MODE

    def test_set_temperature_no_temp_key(self):
        """Test set_temperature with no ATTR_TEMPERATURE key does nothing."""
        mock, heater = self._create_full_heater()
        original = mock.ecolevel
        heater.set_temperature(some_other_key=42)
        assert mock.ecolevel == original

    def test_target_temperature_none_when_no_ecolevel(self):
        """Test target_temperature returns None when ecolevel is None."""
        mock, heater = self._create_full_heater(features_override={"ecolevel": None})
        assert heater.native_target_temperature is None
