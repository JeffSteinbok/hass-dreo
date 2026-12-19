"""Tests for Dreo Fans"""

import logging
from unittest.mock import patch
import pytest
from custom_components.dreo import fan, number, switch, sensor
from .imports import *
from .integrationtestbase import IntegrationTestBase, PATCH_SEND_COMMAND

PATCH_BASE_PATH = "homeassistant.helpers.entity.Entity"
PATCH_SCHEDULE_UPDATE_HA_STATE = f"{PATCH_BASE_PATH}.schedule_update_ha_state"

logger = logging.getLogger(__name__)
logger.setLevel(logging.DEBUG)


class TestDreoTowerFan(IntegrationTestBase):
    """Test PyDreoFan class."""

    def test_HTF005S(self):
        """Load fan and test sending commands."""

        self.get_devices_file_name = "get_devices_HTF005S.json"
        self.pydreo_manager.load_devices()
        assert len(self.pydreo_manager.devices) == 1
        fan = self.pydreo_manager.devices[0]

        # Test initial state values
        assert fan.speed_range == (1, 12)
        assert fan.preset_modes == ["normal", "natural", "sleep", "auto"]
        assert fan.oscillating is True
        assert fan.model == "DR-HTF005S"
        assert fan.serial_number is not None
        assert fan.is_on is not None
        assert fan.is_on is True

        # Test power commands
        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.is_on = False
            mock_send_command.assert_called_once_with(fan, {POWERON_KEY: False})
        fan.handle_server_update({REPORTED_KEY: {POWERON_KEY: False}})

        # Test all preset modes
        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.preset_mode = "natural"
            mock_send_command.assert_called_once_with(fan, {WINDTYPE_KEY: 2})
        fan.handle_server_update({REPORTED_KEY: {WINDTYPE_KEY: 2}})

        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.preset_mode = "sleep"
            mock_send_command.assert_called_once_with(fan, {WINDTYPE_KEY: 3})
        fan.handle_server_update({REPORTED_KEY: {WINDTYPE_KEY: 3}})

        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.preset_mode = "auto"
            mock_send_command.assert_called_once_with(fan, {WINDTYPE_KEY: 4})
        fan.handle_server_update({REPORTED_KEY: {WINDTYPE_KEY: 4}})

        with pytest.raises(ValueError):
            fan.preset_mode = "not_a_mode"

        # Test speed commands at various levels
        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.fan_speed = 3
            mock_send_command.assert_called_once_with(fan, {WINDLEVEL_KEY: 3})
        fan.handle_server_update({REPORTED_KEY: {WINDLEVEL_KEY: 3}})

        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.fan_speed = 6
            mock_send_command.assert_called_once_with(fan, {WINDLEVEL_KEY: 6})
        fan.handle_server_update({REPORTED_KEY: {WINDLEVEL_KEY: 6}})

        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.fan_speed = 12
            mock_send_command.assert_called_once_with(fan, {WINDLEVEL_KEY: 12})
        fan.handle_server_update({REPORTED_KEY: {WINDLEVEL_KEY: 12}})

        # Test speed boundaries
        with pytest.raises(ValueError):
            fan.fan_speed = 0

        with pytest.raises(ValueError):
            fan.fan_speed = 13

        # Test oscillation
        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.oscillating = False
            mock_send_command.assert_called_once_with(fan, {SHAKEHORIZON_KEY: False})
        fan.handle_server_update({REPORTED_KEY: {SHAKEHORIZON_KEY: False}})

        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.oscillating = True
            mock_send_command.assert_called_once_with(fan, {SHAKEHORIZON_KEY: True})
        fan.handle_server_update({REPORTED_KEY: {SHAKEHORIZON_KEY: True}})

    def test_HTF018S(self):
        """Load HTF018S fan and test sending commands."""

        self.get_devices_file_name = "get_devices_HTF018S.json"
        self.pydreo_manager.load_devices()
        assert len(self.pydreo_manager.devices) == 1
        fan = self.pydreo_manager.devices[0]

        # Test initial state values - speed_range and preset_modes come from SUPPORTED_DEVICES
        # since controlsConf only has a template reference
        assert fan.speed_range == (1, 9)
        assert fan.preset_modes == ["normal", "natural", "sleep", "auto"]
        assert fan.model == "DR-HTF018S"
        assert fan.serial_number is not None
        assert fan.is_on is True
        assert fan.oscillating is False

        # Test power commands
        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.is_on = False
            mock_send_command.assert_called_once_with(fan, {POWERON_KEY: False})
        fan.handle_server_update({REPORTED_KEY: {POWERON_KEY: False}})

        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.is_on = True
            mock_send_command.assert_called_once_with(fan, {POWERON_KEY: True})
        fan.handle_server_update({REPORTED_KEY: {POWERON_KEY: True}})

        # Test all preset modes
        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.preset_mode = "natural"
            mock_send_command.assert_called_once_with(fan, {WINDTYPE_KEY: 2})
        fan.handle_server_update({REPORTED_KEY: {WINDTYPE_KEY: 2}})

        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.preset_mode = "sleep"
            mock_send_command.assert_called_once_with(fan, {WINDTYPE_KEY: 3})
        fan.handle_server_update({REPORTED_KEY: {WINDTYPE_KEY: 3}})

        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.preset_mode = "auto"
            mock_send_command.assert_called_once_with(fan, {WINDTYPE_KEY: 4})
        fan.handle_server_update({REPORTED_KEY: {WINDTYPE_KEY: 4}})

        with pytest.raises(ValueError):
            fan.preset_mode = "not_a_mode"

        # Test speed commands
        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.fan_speed = 5
            mock_send_command.assert_called_once_with(fan, {WINDLEVEL_KEY: 5})
        fan.handle_server_update({REPORTED_KEY: {WINDLEVEL_KEY: 5}})

        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.fan_speed = 9
            mock_send_command.assert_called_once_with(fan, {WINDLEVEL_KEY: 9})
        fan.handle_server_update({REPORTED_KEY: {WINDLEVEL_KEY: 9}})

        # Test speed boundaries
        with pytest.raises(ValueError):
            fan.fan_speed = 0

        with pytest.raises(ValueError):
            fan.fan_speed = 10

        # Test oscillation
        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.oscillating = True
            mock_send_command.assert_called_once_with(fan, {SHAKEHORIZON_KEY: True})
        fan.handle_server_update({REPORTED_KEY: {SHAKEHORIZON_KEY: True}})

        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.oscillating = False
            mock_send_command.assert_called_once_with(fan, {SHAKEHORIZON_KEY: False})
        fan.handle_server_update({REPORTED_KEY: {SHAKEHORIZON_KEY: False}})

    def test_HTF024S(self):
        """Load HTF024S fan and test sending commands."""

        self.get_devices_file_name = "get_devices_HTF024S.json"
        self.pydreo_manager.load_devices()
        assert len(self.pydreo_manager.devices) == 1
        fan = self.pydreo_manager.devices[0]

        # Test initial state values - speed_range and preset_modes come from SUPPORTED_DEVICES
        # since controlsConf only has a template reference
        assert fan.speed_range == (1, 9)
        assert fan.preset_modes == ["normal", "natural", "sleep", "auto"]
        assert fan.model == "DR-HTF024S"
        assert fan.serial_number is not None
        assert fan.is_on is True
        assert fan.oscillating is False

        # Test power commands
        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.is_on = False
            mock_send_command.assert_called_once_with(fan, {POWERON_KEY: False})
        fan.handle_server_update({REPORTED_KEY: {POWERON_KEY: False}})

        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.is_on = True
            mock_send_command.assert_called_once_with(fan, {POWERON_KEY: True})
        fan.handle_server_update({REPORTED_KEY: {POWERON_KEY: True}})

        # Test all preset modes
        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.preset_mode = "natural"
            mock_send_command.assert_called_once_with(fan, {WINDTYPE_KEY: 2})
        fan.handle_server_update({REPORTED_KEY: {WINDTYPE_KEY: 2}})

        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.preset_mode = "sleep"
            mock_send_command.assert_called_once_with(fan, {WINDTYPE_KEY: 3})
        fan.handle_server_update({REPORTED_KEY: {WINDTYPE_KEY: 3}})

        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.preset_mode = "auto"
            mock_send_command.assert_called_once_with(fan, {WINDTYPE_KEY: 4})
        fan.handle_server_update({REPORTED_KEY: {WINDTYPE_KEY: 4}})

        with pytest.raises(ValueError):
            fan.preset_mode = "not_a_mode"

        # Test speed commands
        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.fan_speed = 5
            mock_send_command.assert_called_once_with(fan, {WINDLEVEL_KEY: 5})
        fan.handle_server_update({REPORTED_KEY: {WINDLEVEL_KEY: 5}})

        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.fan_speed = 9
            mock_send_command.assert_called_once_with(fan, {WINDLEVEL_KEY: 9})
        fan.handle_server_update({REPORTED_KEY: {WINDLEVEL_KEY: 9}})

        # Test speed boundaries
        with pytest.raises(ValueError):
            fan.fan_speed = 0

        with pytest.raises(ValueError):
            fan.fan_speed = 10

        # Test oscillation
        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.oscillating = True
            mock_send_command.assert_called_once_with(fan, {SHAKEHORIZON_KEY: True})
        fan.handle_server_update({REPORTED_KEY: {SHAKEHORIZON_KEY: True}})

        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.oscillating = False
            mock_send_command.assert_called_once_with(fan, {SHAKEHORIZON_KEY: False})
        fan.handle_server_update({REPORTED_KEY: {SHAKEHORIZON_KEY: False}})

    def test_HTF017S(self):
        """Load HTF017S fan and test sending commands."""

        self.get_devices_file_name = "get_devices_HTF017S.json"
        self.pydreo_manager.load_devices()
        assert len(self.pydreo_manager.devices) == 1
        fan = self.pydreo_manager.devices[0]

        # controlsConf is empty on this model; values come from SUPPORTED_DEVICES
        assert fan.speed_range == (1, 4)
        assert fan.preset_modes == ["normal", "natural", "sleep", "auto"]
        assert fan.model == "DR-HTF017S"
        assert fan.serial_number is not None
        assert fan.is_on is False
        assert fan.oscillating is False

        # Test power commands
        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.is_on = True
            mock_send_command.assert_called_once_with(fan, {POWERON_KEY: True})
        fan.handle_server_update({REPORTED_KEY: {POWERON_KEY: True}})

        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.is_on = False
            mock_send_command.assert_called_once_with(fan, {POWERON_KEY: False})
        fan.handle_server_update({REPORTED_KEY: {POWERON_KEY: False}})

        # Test all preset modes
        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.preset_mode = "natural"
            mock_send_command.assert_called_once_with(fan, {WINDTYPE_KEY: 2})
        fan.handle_server_update({REPORTED_KEY: {WINDTYPE_KEY: 2}})

        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.preset_mode = "sleep"
            mock_send_command.assert_called_once_with(fan, {WINDTYPE_KEY: 3})
        fan.handle_server_update({REPORTED_KEY: {WINDTYPE_KEY: 3}})

        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.preset_mode = "auto"
            mock_send_command.assert_called_once_with(fan, {WINDTYPE_KEY: 4})
        fan.handle_server_update({REPORTED_KEY: {WINDTYPE_KEY: 4}})

        with pytest.raises(ValueError):
            fan.preset_mode = "not_a_mode"

        # Test speed commands
        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.fan_speed = 2
            mock_send_command.assert_called_once_with(fan, {WINDLEVEL_KEY: 2})
        fan.handle_server_update({REPORTED_KEY: {WINDLEVEL_KEY: 2}})

        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.fan_speed = 4
            mock_send_command.assert_called_once_with(fan, {WINDLEVEL_KEY: 4})
        fan.handle_server_update({REPORTED_KEY: {WINDLEVEL_KEY: 4}})

        # Test speed boundaries
        with pytest.raises(ValueError):
            fan.fan_speed = 0

        with pytest.raises(ValueError):
            fan.fan_speed = 5

        # Test oscillation
        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.oscillating = True
            mock_send_command.assert_called_once_with(fan, {SHAKEHORIZON_KEY: True})
        fan.handle_server_update({REPORTED_KEY: {SHAKEHORIZON_KEY: True}})

        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.oscillating = False
            mock_send_command.assert_called_once_with(fan, {SHAKEHORIZON_KEY: False})
        fan.handle_server_update({REPORTED_KEY: {SHAKEHORIZON_KEY: False}})

    def test_HTF021S(self):
        """Load HTF021S fan and test sending commands."""

        self.get_devices_file_name = "get_devices_HTF021S.json"
        self.pydreo_manager.load_devices()
        assert len(self.pydreo_manager.devices) == 1
        fan = self.pydreo_manager.devices[0]

        # controlsConf is empty on this model; values come from SUPPORTED_DEVICES
        assert fan.speed_range == (1, 12)
        assert fan.preset_modes == ["normal", "natural", "sleep", "auto"]
        assert fan.model == "DR-HTF021S"
        assert fan.serial_number is not None
        assert fan.is_on is False
        assert fan.oscillating is False

        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.is_on = True
            mock_send_command.assert_called_once_with(fan, {POWERON_KEY: True})
        fan.handle_server_update({REPORTED_KEY: {POWERON_KEY: True}})

        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.preset_mode = "auto"
            mock_send_command.assert_called_once_with(fan, {WINDTYPE_KEY: 4})
        fan.handle_server_update({REPORTED_KEY: {WINDTYPE_KEY: 4}})

        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.fan_speed = 12
            mock_send_command.assert_called_once_with(fan, {WINDLEVEL_KEY: 12})
        fan.handle_server_update({REPORTED_KEY: {WINDLEVEL_KEY: 12}})

        with pytest.raises(ValueError):
            fan.fan_speed = 13

        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.oscillating = True
            mock_send_command.assert_called_once_with(fan, {SHAKEHORIZON_KEY: True})
        fan.handle_server_update({REPORTED_KEY: {SHAKEHORIZON_KEY: True}})

        # The 711S exposes a Misting switch that drives the `miston` water pump.
        switches = switch.get_entries([fan])
        misting = next(s for s in switches if s.entity_description.key == "Misting")
        assert misting.is_on is False
        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            misting.turn_on()
            mock_send_command.assert_called_once_with(fan, {MISTON_KEY: True})
        fan.handle_server_update({REPORTED_KEY: {MISTON_KEY: True}})
        assert misting.is_on is True
        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            misting.turn_off()
            mock_send_command.assert_called_once_with(fan, {MISTON_KEY: False})

    def test_HTF021AS_hoscangle_fallback(self):
        """Load HTF021AS fan and expose oscillation angle number entity."""
        self.get_devices_file_name = "get_devices_HTF021AS.json"
        self.pydreo_manager.load_devices()
        assert len(self.pydreo_manager.devices) == 1
        fan = self.pydreo_manager.devices[0]

        assert fan.model == "DR-HTF021AS"
        assert fan.shakehorizonangle == 90

        numbers = number.get_entries([fan])
        oscillation_angle = next(n for n in numbers if n.entity_description.key == "Oscillation Angle")
        assert oscillation_angle.native_value == 90
        assert oscillation_angle.native_min_value == 30
        assert oscillation_angle.native_max_value == 150

        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            oscillation_angle.set_native_value(60)
            mock_send_command.assert_called_once_with(fan, {HORIZONTAL_OSCILLATION_ANGLE_KEY: "-30,30"})

        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            oscillation_angle.set_native_value(150)
            mock_send_command.assert_called_once_with(fan, {HORIZONTAL_OSCILLATION_ANGLE_KEY: "-75,75"})

    def test_HTF007S(self):
        """Load HTF007S tower fan (old revision, CMS89F7518/EUR MCU) and test HA entity.

        The old hardware revision only supports 4 speed steps.  The override_fn detects
        the MCU string and restricts speed_range to (1, 4).
        """
        with patch(PATCH_SCHEDULE_UPDATE_HA_STATE):
            self.get_devices_file_name = "get_devices_HTF007S.json"
            self.pydreo_manager.load_devices()
            assert len(self.pydreo_manager.devices) == 1

            pydreo_fan = self.pydreo_manager.devices[0]
            assert pydreo_fan.model == "DR-HTF007S"
            assert pydreo_fan.speed_range == (1, 4)
            assert pydreo_fan.preset_modes == ["normal", "natural", "sleep", "auto"]

            ha_fan = fan.DreoFanHA(pydreo_fan)
            assert ha_fan.speed_count == 4
            assert ha_fan.unique_id is not None
            assert ha_fan.name is not None
            assert ha_fan.preset_modes == ["normal", "natural", "sleep", "auto"]

            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.turn_on()
                mock_send_command.assert_called_once_with(pydreo_fan, {POWERON_KEY: True})
            pydreo_fan.handle_server_update({REPORTED_KEY: {POWERON_KEY: True}})

            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.turn_off()
                mock_send_command.assert_called_once_with(pydreo_fan, {POWERON_KEY: False})
            pydreo_fan.handle_server_update({REPORTED_KEY: {POWERON_KEY: False}})

            # Test max speed (fan off, so turn_on fires too)
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.set_percentage(100)
                mock_send_command.assert_any_call(pydreo_fan, {WINDLEVEL_KEY: 4})

            switches = switch.get_entries([pydreo_fan])
            self.verify_expected_entities(switches, ["Display Auto Off", "Panel Sound"])
            sensors = sensor.get_entries([pydreo_fan])
            self.verify_expected_entities(sensors, ["Temperature"])

    def test_HTF007S_old_rev(self):
        """Test HTF007S old hardware revision (CMS89F7518/EUR MCU).

        The override_fn should clamp the speed range to (1, 4) since this
        chip only supports 4 speed steps.
        """
        with patch(PATCH_SCHEDULE_UPDATE_HA_STATE):
            self.get_devices_file_name = "get_devices_HTF007S_2REVS.json"
            self.pydreo_manager.load_devices()
            assert len(self.pydreo_manager.devices) == 2

            pydreo_fan = self.pydreo_manager.devices[0]
            assert pydreo_fan.model == "DR-HTF007S"
            assert pydreo_fan.speed_range == (1, 4)

            ha_fan = fan.DreoFanHA(pydreo_fan)
            assert ha_fan.speed_count == 4

    def test_HTF007S_new_rev(self):
        """Test HTF007S new hardware revision.

        The override_fn should not fire; the full 8-step speed range from
        SUPPORTED_DEVICES should be used.
        """
        with patch(PATCH_SCHEDULE_UPDATE_HA_STATE):
            self.get_devices_file_name = "get_devices_HTF007S_2REVS.json"
            self.pydreo_manager.load_devices()
            assert len(self.pydreo_manager.devices) == 2

            pydreo_fan = self.pydreo_manager.devices[1]
            assert pydreo_fan.model == "DR-HTF007S"
            assert pydreo_fan.speed_range == (1, 8)

            ha_fan = fan.DreoFanHA(pydreo_fan)
            assert ha_fan.speed_count == 8

            # Test max speed maps to windlevel 8
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.set_percentage(100)
                mock_send_command.assert_any_call(pydreo_fan, {WINDLEVEL_KEY: 8})

    def test_HTF008S(self):
        """Load HTF008S tower fan and test HA entity."""
        with patch(PATCH_SCHEDULE_UPDATE_HA_STATE):
            self.get_devices_file_name = "get_devices_HTF008S.json"
            self.pydreo_manager.load_devices()
            assert len(self.pydreo_manager.devices) == 1

            pydreo_fan = self.pydreo_manager.devices[0]
            assert pydreo_fan.model == "DR-HTF008S"

            ha_fan = fan.DreoFanHA(pydreo_fan)
            assert ha_fan.unique_id is not None
            assert ha_fan.name is not None

            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.turn_on()
                mock_send_command.assert_called_once_with(pydreo_fan, {POWERON_KEY: True})
            pydreo_fan.handle_server_update({REPORTED_KEY: {POWERON_KEY: True}})

            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.turn_off()
                mock_send_command.assert_called_once_with(pydreo_fan, {POWERON_KEY: False})
            pydreo_fan.handle_server_update({REPORTED_KEY: {POWERON_KEY: False}})

            switches = switch.get_entries([pydreo_fan])
            self.verify_expected_entities(switches, ["Display Auto Off", "Panel Sound"])
            sensors = sensor.get_entries([pydreo_fan])
            self.verify_expected_entities(sensors, ["Temperature"])

    def test_HTF009S(self):
        """Load HTF009S tower fan and test HA entity."""
        with patch(PATCH_SCHEDULE_UPDATE_HA_STATE):
            self.get_devices_file_name = "get_devices_HTF009S.json"
            self.pydreo_manager.load_devices()
            assert len(self.pydreo_manager.devices) == 1

            pydreo_fan = self.pydreo_manager.devices[0]
            assert pydreo_fan.model == "DR-HTF009S"
            assert pydreo_fan.speed_range == (1, 9)
            assert pydreo_fan.preset_modes == ["normal", "natural", "sleep", "auto"]

            ha_fan = fan.DreoFanHA(pydreo_fan)
            assert ha_fan.speed_count == 9
            assert ha_fan.unique_id is not None
            assert ha_fan.name is not None
            assert ha_fan.preset_modes == ["normal", "natural", "sleep", "auto"]

            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.turn_on()
                mock_send_command.assert_called_once_with(pydreo_fan, {POWERON_KEY: True})
            pydreo_fan.handle_server_update({REPORTED_KEY: {POWERON_KEY: True}})

            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.turn_off()
                mock_send_command.assert_called_once_with(pydreo_fan, {POWERON_KEY: False})
            pydreo_fan.handle_server_update({REPORTED_KEY: {POWERON_KEY: False}})

            # Test max speed (fan off, so turn_on fires too)
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.set_percentage(100)
                mock_send_command.assert_any_call(pydreo_fan, {WINDLEVEL_KEY: 9})

            switches = switch.get_entries([pydreo_fan])
            self.verify_expected_entities(switches, ["Display Auto Off", "Panel Sound"])
            sensors = sensor.get_entries([pydreo_fan])
            self.verify_expected_entities(sensors, ["Temperature"])

    @pytest.mark.parametrize(("reported_angle", "target"), [(-21, -20), (0, 60), ("30", -60)])
    def test_HTF010S_fixed_horizontal_angle(self, reported_angle, target):
        """Issue #1106 reported -21° with the sweep disabled and no fixedconf."""
        devices = [{"deviceId": "fan", "sn": "SN1", "model": "DR-HTF010S"}]
        mixed = {
            "poweron": {"state": True},
            "windlevel": {"state": 5},
            "mode": {"state": 2},
            "oscon": {"state": False},
            "hoscangle": {"state": "0,0"},
            "hangleadj": {"state": reported_angle},
        }
        self.mock_api.side_effect = [
            ({"code": 0, "data": {"list": devices}}, 200),
            ({"code": 0, "data": {"mixed": mixed}}, 200),
        ]
        assert self.pydreo_manager.load_devices()
        device, = self.pydreo_manager.devices
        numbers = number.get_entries([device])
        angle = self.get_entity_by_key(numbers, "Horizontal Angle")
        assert angle is not None
        assert angle.native_value == int(reported_angle)
        assert (angle.native_min_value, angle.native_max_value, angle.native_step) == (-60, 60, 5)
        assert self.get_entity_by_key(numbers, "Oscillation Angle") is None
        assert device.oscillating is False

        with patch(PATCH_SEND_COMMAND) as send:
            angle.set_native_value(float(target))
            send.assert_called_once_with(device, {"hangleadj": target})
            assert type(send.call_args.args[1]["hangleadj"]) is int

        device.handle_server_update({"reported": {"hangleadj": -21}})
        assert angle.native_value == -21
        device.handle_server_update({"reported": {"hangleadj": False}})
        assert angle.native_value == -21
        device.handle_server_update({"reported": {"hangleadj": 0}})
        assert angle.native_value == 0
        with patch(PATCH_SEND_COMMAND) as send:
            angle.set_native_value(0)
            send.assert_not_called()

        device.handle_server_update({"reported": {"oscon": True, "hoscangle": "-30,30"}})
        assert device.oscillating is True
        assert device.shakehorizonangle == 60
        assert angle.native_value == 0
        device.handle_server_update({"reported": {"hangleadj": 30}})
        assert angle.native_value == 30
        assert device.oscillating is True
        assert device.shakehorizonangle == 60
        with patch(PATCH_SEND_COMMAND) as send:
            device.shakehorizonangle = 90
            send.assert_called_once_with(device, {"hoscangle": "-45,45"})

    @pytest.mark.parametrize("extra", [{}, {"hangleadj": {"state": None}}, {"hangleadj": False}, {"hangleadj": "invalid"}])
    def test_HTF010S_without_fixed_horizontal_angle(self, extra):
        """A sweep alone does not indicate fixed-position support."""
        self.get_devices_file_name = "get_devices_HTF010S.json"
        self.pydreo_manager.load_devices()
        device, = self.pydreo_manager.devices
        device.update_state({"oscon": True, "hoscangle": "-45,45", **extra})
        numbers = number.get_entries([device])
        assert self.get_entity_by_key(numbers, "Horizontal Angle") is None
        assert self.get_entity_by_key(numbers, "Oscillation Angle").native_value == 90
        with patch(PATCH_SEND_COMMAND) as send:
            with pytest.raises(NotImplementedError):
                device.horizontal_angle = 30
            send.assert_not_called()

    def test_HTF010S(self):
        """Load HTF010S tower fan and test HA entity.

        HTF010S differs from HTF005S: uses WIND_MODE_KEY for preset modes and
        OSCON_KEY for oscillation.
        """
        with patch(PATCH_SCHEDULE_UPDATE_HA_STATE):
            self.get_devices_file_name = "get_devices_HTF010S.json"
            self.pydreo_manager.load_devices()
            assert len(self.pydreo_manager.devices) == 1

            pydreo_fan = self.pydreo_manager.devices[0]
            assert pydreo_fan.model == "DR-HTF010S"
            assert pydreo_fan.speed_range == (1, 12)
            assert pydreo_fan.preset_modes == ["normal", "natural", "sleep", "auto"]

            ha_fan = fan.DreoFanHA(pydreo_fan)
            assert ha_fan.speed_count == 12
            assert ha_fan.unique_id is not None
            assert ha_fan.name is not None
            assert ha_fan.preset_modes == ["normal", "natural", "sleep", "auto"]

            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.turn_on()
                mock_send_command.assert_called_once_with(pydreo_fan, {POWERON_KEY: True})
            pydreo_fan.handle_server_update({REPORTED_KEY: {POWERON_KEY: True}})

            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.turn_off()
                mock_send_command.assert_called_once_with(pydreo_fan, {POWERON_KEY: False})
            pydreo_fan.handle_server_update({REPORTED_KEY: {POWERON_KEY: False}})

            # Test preset mode (HTF010S uses WIND_MODE_KEY, not WINDTYPE_KEY)
            pydreo_fan.handle_server_update({REPORTED_KEY: {POWERON_KEY: True}})
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.set_preset_mode("natural")
                mock_send_command.assert_called_once_with(pydreo_fan, {WIND_MODE_KEY: 2})
            pydreo_fan.handle_server_update({REPORTED_KEY: {WIND_MODE_KEY: 2}})

            switches = switch.get_entries([pydreo_fan])
            self.verify_expected_entities(switches, ["Child Lock", "Panel Sound"])
            sensors = sensor.get_entries([pydreo_fan])
            self.verify_expected_entities(sensors, ["Temperature", "pm25"])
