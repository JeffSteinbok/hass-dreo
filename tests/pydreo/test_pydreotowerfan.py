"""Tests for Dreo Fans"""

import logging
from unittest.mock import patch
import pytest
from .imports import *
from .testbase import TestBase, PATCH_SEND_COMMAND

logger = logging.getLogger(__name__)
logger.setLevel(logging.DEBUG)


class TestPyDreoTowerFan(TestBase):
    """Test PyDreoFan class."""

    def test_HTF006S(self):
        """Discover the TF306S and use its speed range and numeric presets."""
        devices = [{"deviceId": "fan", "sn": "SN1", "model": "DR-HTF006S"}]
        self.mock_api.side_effect = [
            ({"code": 0, "data": {"list": devices}}, 200),
            ({"code": 0, "data": {"mixed": {WINDTYPE_KEY: 1}}}, 200),
        ]

        assert self.pydreo_manager.load_devices() is True
        fan, = self.pydreo_manager.devices
        assert isinstance(fan, PyDreoTowerFan)
        assert fan.speed_range == (1, 8)
        assert fan.preset_modes == ["normal", "natural", "sleep", "auto"]

        for mode, value in [("normal", 1), ("natural", 2), ("sleep", 3), ("auto", 4)]:
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                fan.preset_mode = mode
                mock_send_command.assert_called_once_with(fan, {WINDTYPE_KEY: value})

        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.fan_speed = 8
            mock_send_command.assert_called_once_with(fan, {WINDLEVEL_KEY: 8})
        with pytest.raises(ValueError):
            fan.fan_speed = 9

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
        assert fan.is_feature_supported("temperature_offset") is True
        assert fan.temperature_offset == -2
        assert fan.model == "DR-HTF005S"
        assert fan.device_name is not None
        assert fan.serial_number is not None
        assert fan.is_on is not None
        assert fan.fan_speed >= 1 and fan.fan_speed <= 12
        assert fan.preset_mode in fan.preset_modes

        # Test power commands
        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.is_on = False
            mock_send_command.assert_called_once_with(fan, {POWERON_KEY: False})
        fan.handle_server_update({REPORTED_KEY: {POWERON_KEY: False}})

        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.is_on = True
            mock_send_command.assert_called_once_with(fan, {POWERON_KEY: True})
        fan.handle_server_update({REPORTED_KEY: {POWERON_KEY: True}})

        # Test all preset mode commands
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

        # Test fan speed commands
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

        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.fan_speed = 1
            mock_send_command.assert_called_once_with(fan, {WINDLEVEL_KEY: 1})

        # Test speed boundaries
        with pytest.raises(ValueError):
            fan.fan_speed = 0

        with pytest.raises(ValueError):
            fan.fan_speed = 13

        # Test oscillation commands (HTF005S uses shakehorizon key)
        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.oscillating = False
            mock_send_command.assert_called_once_with(fan, {SHAKEHORIZON_KEY: False})
        fan.handle_server_update({REPORTED_KEY: {SHAKEHORIZON_KEY: False}})

        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.oscillating = True
            mock_send_command.assert_called_once_with(fan, {SHAKEHORIZON_KEY: True})

    def test_HTF010S(self):
        """Load fan and test sending commands."""

        self.get_devices_file_name = "get_devices_HTF010S.json"
        self.pydreo_manager.load_devices()
        assert len(self.pydreo_manager.devices) == 1
        fan: PyDreoTowerFan = self.pydreo_manager.devices[0]

        # Test initial state values
        assert fan.speed_range == (1, 12)
        assert fan.preset_modes == ["normal", "natural", "sleep", "auto"]
        assert fan.oscillating is True
        assert fan.pm25 == 1
        assert fan.model == "DR-HTF010S"
        assert fan.device_name is not None
        assert fan.serial_number is not None
        assert fan.is_on is not None
        assert fan.fan_speed >= 1 and fan.fan_speed <= 12
        assert fan.preset_mode in fan.preset_modes

        # Test power commands
        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.is_on = True
            mock_send_command.assert_called_once_with(fan, {POWERON_KEY: True})
        fan.handle_server_update({REPORTED_KEY: {POWERON_KEY: True}})

        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.is_on = False
            mock_send_command.assert_called_once_with(fan, {POWERON_KEY: False})
        fan.handle_server_update({REPORTED_KEY: {POWERON_KEY: False}})

        # Test all preset mode commands (uses WIND_MODE_KEY instead of WINDTYPE_KEY)
        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.preset_mode = "natural"
            mock_send_command.assert_called_once_with(fan, {WIND_MODE_KEY: 2})
        fan.handle_server_update({REPORTED_KEY: {WIND_MODE_KEY: 2}})

        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.preset_mode = "sleep"
            mock_send_command.assert_called_once_with(fan, {WIND_MODE_KEY: 3})
        fan.handle_server_update({REPORTED_KEY: {WIND_MODE_KEY: 3}})

        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.preset_mode = "auto"
            mock_send_command.assert_called_once_with(fan, {WIND_MODE_KEY: 4})
        fan.handle_server_update({REPORTED_KEY: {WIND_MODE_KEY: 4}})

        with pytest.raises(ValueError):
            fan.preset_mode = "not_a_mode"

        # Test fan speed commands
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

        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.fan_speed = 1
            mock_send_command.assert_called_once_with(fan, {WINDLEVEL_KEY: 1})

        # Test speed boundaries
        with pytest.raises(ValueError):
            fan.fan_speed = 0

        with pytest.raises(ValueError):
            fan.fan_speed = 13

        # Test oscillation commands (HTF010S uses oscon key)
        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.oscillating = False
            mock_send_command.assert_called_once_with(fan, {OSCON_KEY: False})
        fan._oscillating = False

        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.oscillating = True
            mock_send_command.assert_called_once_with(fan, {OSCON_KEY: True})

    def test_HTF007S(self):
        """Load HTF007S tower fan (old revision, CMS89F7518/EUR MCU) and test sending commands.

        The old hardware revision only supports 4 speed steps.  The override_fn detects the
        MCU string and restricts speed_range to (1, 4) even though SUPPORTED_DEVICES defaults
        to (1, 8) for the newer revision.
        """

        self.get_devices_file_name = "get_devices_HTF007S.json"
        self.pydreo_manager.load_devices()
        assert len(self.pydreo_manager.devices) == 1
        fan = self.pydreo_manager.devices[0]

        # Old revision: override_fn restricts speed range to 4
        assert fan.speed_range == (1, 4)
        assert fan.preset_modes == ["normal", "natural", "sleep", "auto"]
        assert fan.model == "DR-HTF007S"
        assert fan.device_name is not None
        assert fan.serial_number is not None

        # Test power commands
        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.is_on = True
            mock_send_command.assert_called_once_with(fan, {POWERON_KEY: True})
        fan.handle_server_update({REPORTED_KEY: {POWERON_KEY: True}})

        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.is_on = False
            mock_send_command.assert_called_once_with(fan, {POWERON_KEY: False})
        fan.handle_server_update({REPORTED_KEY: {POWERON_KEY: False}})

        # Test preset mode commands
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

        # Test fan speed commands (1-4 speed range)
        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.fan_speed = 2
            mock_send_command.assert_called_once_with(fan, {WINDLEVEL_KEY: 2})
        fan.handle_server_update({REPORTED_KEY: {WINDLEVEL_KEY: 2}})

        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.fan_speed = 4
            mock_send_command.assert_called_once_with(fan, {WINDLEVEL_KEY: 4})
        fan.handle_server_update({REPORTED_KEY: {WINDLEVEL_KEY: 4}})

        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.fan_speed = 1
            mock_send_command.assert_called_once_with(fan, {WINDLEVEL_KEY: 1})

        # Test speed boundaries
        with pytest.raises(ValueError):
            fan.fan_speed = 0

        with pytest.raises(ValueError):
            fan.fan_speed = 5

    def test_HTF007S_old_rev(self):
        """Load HTF007S old hardware revision and verify speed range is restricted to 4.

        The CMS89F7518/EUR MCU identifies the 4-speed variant; the override_fn
        should clamp the speed range to (1, 4).
        """
        self.get_devices_file_name = "get_devices_HTF007S_2REVS.json"
        self.pydreo_manager.load_devices()
        assert len(self.pydreo_manager.devices) == 2

        fan = self.pydreo_manager.devices[0]
        assert fan.model == "DR-HTF007S"
        assert fan.speed_range == (1, 4)
        assert fan.preset_modes == ["normal", "natural", "sleep", "auto"]

    def test_HTF007S_new_rev(self):
        """Load HTF007S new hardware revision and verify speed range is 8.

        The newer revision reports a different MCU string; the override_fn should not
        fire and the full 8-step speed range from SUPPORTED_DEVICES should be used.
        """
        self.get_devices_file_name = "get_devices_HTF007S_2REVS.json"
        self.pydreo_manager.load_devices()
        assert len(self.pydreo_manager.devices) == 2

        fan = self.pydreo_manager.devices[1]
        assert fan.model == "DR-HTF007S"
        assert fan.speed_range == (1, 8)
        assert fan.preset_modes == ["normal", "natural", "sleep", "auto"]

        # Test fan speed commands (1-8 speed range)
        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.fan_speed = 5
            mock_send_command.assert_called_once_with(fan, {WINDLEVEL_KEY: 5})
        fan.handle_server_update({REPORTED_KEY: {WINDLEVEL_KEY: 5}})

        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.fan_speed = 8
            mock_send_command.assert_called_once_with(fan, {WINDLEVEL_KEY: 8})
        fan.handle_server_update({REPORTED_KEY: {WINDLEVEL_KEY: 8}})

        # Test speed boundaries
        with pytest.raises(ValueError):
            fan.fan_speed = 0

        with pytest.raises(ValueError):
            fan.fan_speed = 9

    def test_HTF007S_bare_mcu(self):
        """Load HTF007S with bare CMS89F7518 MCU string (no region suffix) and verify speed range is 4.

        Some units report the MCU string without a region suffix (e.g. 'CMS89F7518' instead of
        'CMS89F7518/EUR').  The override_fn must recognise the bare string and clamp speed_range
        to (1, 4) so that wind levels 5-8 are never sent to hardware that ignores them.
        """
        self.get_devices_file_name = "get_devices_HTF007S_BARE_MCU.json"
        self.pydreo_manager.load_devices()
        assert len(self.pydreo_manager.devices) == 1

        fan = self.pydreo_manager.devices[0]
        assert fan.model == "DR-HTF007S"
        assert fan.speed_range == (1, 4)
        assert fan.preset_modes == ["normal", "natural", "sleep", "auto"]

        # Speed commands within the 4-step range must work
        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.fan_speed = 4
            mock_send_command.assert_called_once_with(fan, {WINDLEVEL_KEY: 4})
        fan.handle_server_update({REPORTED_KEY: {WINDLEVEL_KEY: 4}})

        # Speed levels above 4 must be rejected
        with pytest.raises(ValueError):
            fan.fan_speed = 5

    def test_HTF009S(self):
        """Load HTF009S tower fan and test sending commands."""

        self.get_devices_file_name = "get_devices_HTF009S.json"
        self.pydreo_manager.load_devices()
        assert len(self.pydreo_manager.devices) == 1
        fan = self.pydreo_manager.devices[0]

        # Test initial state values
        assert fan.speed_range == (1, 9)
        assert fan.preset_modes == ["normal", "natural", "sleep", "auto"]
        assert fan.model == "DR-HTF009S"
        assert fan.device_name is not None
        assert fan.serial_number is not None

        # Test power commands
        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.is_on = True
            mock_send_command.assert_called_once_with(fan, {POWERON_KEY: True})
        fan.handle_server_update({REPORTED_KEY: {POWERON_KEY: True}})

        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.is_on = False
            mock_send_command.assert_called_once_with(fan, {POWERON_KEY: False})
        fan.handle_server_update({REPORTED_KEY: {POWERON_KEY: False}})

        # Test preset mode commands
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

        # Test fan speed commands (1-9 speed range)
        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.fan_speed = 5
            mock_send_command.assert_called_once_with(fan, {WINDLEVEL_KEY: 5})
        fan.handle_server_update({REPORTED_KEY: {WINDLEVEL_KEY: 5}})

        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.fan_speed = 9
            mock_send_command.assert_called_once_with(fan, {WINDLEVEL_KEY: 9})
        fan.handle_server_update({REPORTED_KEY: {WINDLEVEL_KEY: 9}})

        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.fan_speed = 1
            mock_send_command.assert_called_once_with(fan, {WINDLEVEL_KEY: 1})

        # Test speed boundaries
        with pytest.raises(ValueError):
            fan.fan_speed = 0

        with pytest.raises(ValueError):
            fan.fan_speed = 10

    def test_HTF018S(self):
        """Load HTF018S tower fan and test sending commands."""

        self.get_devices_file_name = "get_devices_HTF018S.json"
        self.pydreo_manager.load_devices()
        assert len(self.pydreo_manager.devices) == 1
        fan = self.pydreo_manager.devices[0]

        # Test initial state values - speed_range and preset_modes come from SUPPORTED_DEVICES
        # since controlsConf only has a template reference
        assert fan.speed_range == (1, 9)
        assert fan.preset_modes == ["normal", "natural", "sleep", "auto"]
        assert fan.model == "DR-HTF018S"
        assert fan.device_name is not None
        assert fan.serial_number is not None
        assert fan.is_on is True
        assert fan.fan_speed == 9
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

        # Test preset mode commands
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

        # Test fan speed commands (1-9 speed range)
        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.fan_speed = 5
            mock_send_command.assert_called_once_with(fan, {WINDLEVEL_KEY: 5})
        fan.handle_server_update({REPORTED_KEY: {WINDLEVEL_KEY: 5}})

        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.fan_speed = 1
            mock_send_command.assert_called_once_with(fan, {WINDLEVEL_KEY: 1})
        fan.handle_server_update({REPORTED_KEY: {WINDLEVEL_KEY: 1}})

        # Test speed boundaries
        with pytest.raises(ValueError):
            fan.fan_speed = 0

        with pytest.raises(ValueError):
            fan.fan_speed = 10

        # Test oscillation commands
        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.oscillating = True
            mock_send_command.assert_called_once_with(fan, {SHAKEHORIZON_KEY: True})
        fan.handle_server_update({REPORTED_KEY: {SHAKEHORIZON_KEY: True}})

        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.oscillating = False
            mock_send_command.assert_called_once_with(fan, {SHAKEHORIZON_KEY: False})

    def test_HTF017S(self):
        """Load HTF017S tower fan and test sending commands."""

        self.get_devices_file_name = "get_devices_HTF017S.json"
        self.pydreo_manager.load_devices()
        assert len(self.pydreo_manager.devices) == 1
        fan = self.pydreo_manager.devices[0]

        # controlsConf is empty on this model; values come from SUPPORTED_DEVICES
        assert fan.speed_range == (1, 4)
        assert fan.preset_modes == ["normal", "natural", "sleep", "auto"]
        assert fan.model == "DR-HTF017S"
        assert fan.device_name is not None
        assert fan.serial_number is not None
        assert fan.is_on is False
        assert fan.fan_speed == 4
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

        # Test preset mode commands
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

        # Test fan speed commands (1-4 speed range)
        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.fan_speed = 2
            mock_send_command.assert_called_once_with(fan, {WINDLEVEL_KEY: 2})
        fan.handle_server_update({REPORTED_KEY: {WINDLEVEL_KEY: 2}})

        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.fan_speed = 1
            mock_send_command.assert_called_once_with(fan, {WINDLEVEL_KEY: 1})
        fan.handle_server_update({REPORTED_KEY: {WINDLEVEL_KEY: 1}})

        # Test speed boundaries
        with pytest.raises(ValueError):
            fan.fan_speed = 0

        with pytest.raises(ValueError):
            fan.fan_speed = 5

        # Test oscillation commands
        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.oscillating = True
            mock_send_command.assert_called_once_with(fan, {SHAKEHORIZON_KEY: True})
        fan.handle_server_update({REPORTED_KEY: {SHAKEHORIZON_KEY: True}})

        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.oscillating = False
            mock_send_command.assert_called_once_with(fan, {SHAKEHORIZON_KEY: False})

    def test_HTF024S(self):
        """Load HTF024S tower fan and test sending commands."""

        self.get_devices_file_name = "get_devices_HTF024S.json"
        self.pydreo_manager.load_devices()
        assert len(self.pydreo_manager.devices) == 1
        fan = self.pydreo_manager.devices[0]

        # Test initial state values - speed_range and preset_modes come from SUPPORTED_DEVICES
        # since controlsConf only has a template reference
        assert fan.speed_range == (1, 9)
        assert fan.preset_modes == ["normal", "natural", "sleep", "auto"]
        assert fan.model == "DR-HTF024S"
        assert fan.device_name is not None
        assert fan.serial_number is not None
        assert fan.is_on is True
        assert fan.fan_speed == 9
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

        # Test preset mode commands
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

        # Test fan speed commands (1-9 speed range)
        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.fan_speed = 5
            mock_send_command.assert_called_once_with(fan, {WINDLEVEL_KEY: 5})
        fan.handle_server_update({REPORTED_KEY: {WINDLEVEL_KEY: 5}})

        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.fan_speed = 1
            mock_send_command.assert_called_once_with(fan, {WINDLEVEL_KEY: 1})
        fan.handle_server_update({REPORTED_KEY: {WINDLEVEL_KEY: 1}})

        # Test speed boundaries
        with pytest.raises(ValueError):
            fan.fan_speed = 0

        with pytest.raises(ValueError):
            fan.fan_speed = 10

        # Test oscillation commands
        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.oscillating = True
            mock_send_command.assert_called_once_with(fan, {SHAKEHORIZON_KEY: True})
        fan.handle_server_update({REPORTED_KEY: {SHAKEHORIZON_KEY: True}})

        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.oscillating = False
            mock_send_command.assert_called_once_with(fan, {SHAKEHORIZON_KEY: False})

    def test_HTF021S(self):
        """Load HTF021S tower fan and test sending commands."""

        self.get_devices_file_name = "get_devices_HTF021S.json"
        self.pydreo_manager.load_devices()
        assert len(self.pydreo_manager.devices) == 1
        fan = self.pydreo_manager.devices[0]

        # controlsConf is empty on this model; values come from SUPPORTED_DEVICES
        assert fan.speed_range == (1, 12)
        assert fan.preset_modes == ["normal", "natural", "sleep", "auto"]
        assert fan.model == "DR-HTF021S"
        assert fan.device_name is not None
        assert fan.serial_number is not None
        assert fan.is_on is False
        assert fan.fan_speed == 4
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

        # Misting: the DR-HTF021S (TF711S) has a water-mist pump and reports `miston`.
        assert fan.is_feature_supported("mist") is True
        assert fan.mist is False  # miston=false in the state fixture

        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.mist = True
            mock_send_command.assert_called_once_with(fan, {MISTON_KEY: True})
        fan.handle_server_update({REPORTED_KEY: {MISTON_KEY: True}})
        assert fan.mist is True

        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.mist = True  # already on -> no redundant command
            mock_send_command.assert_not_called()

        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.mist = False
            mock_send_command.assert_called_once_with(fan, {MISTON_KEY: False})

    def test_HTF021AS_hoscangle_fallback(self):
        """Load HTF021AS tower fan and map hoscangle to shakehorizonangle."""
        self.get_devices_file_name = "get_devices_HTF021AS.json"
        self.pydreo_manager.load_devices()
        assert len(self.pydreo_manager.devices) == 1
        fan = self.pydreo_manager.devices[0]

        assert fan.model == "DR-HTF021AS"
        assert fan.speed_range == (1, 12)
        assert fan.preset_modes == ["normal", "natural", "sleep", "auto"]
        assert fan.shakehorizonangle == 90
        assert fan.is_feature_supported("shakehorizonangle") is True
        assert fan.device_definition.device_ranges.get("shakehorizonangle_range") == (30, 150)

        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.shakehorizonangle = 60
            mock_send_command.assert_called_once_with(fan, {HORIZONTAL_OSCILLATION_ANGLE_KEY: "-30,30"})

        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.shakehorizonangle = 150
            mock_send_command.assert_called_once_with(fan, {HORIZONTAL_OSCILLATION_ANGLE_KEY: "-75,75"})

        fan.handle_server_update({REPORTED_KEY: {HORIZONTAL_OSCILLATION_ANGLE_KEY: "-15,15"}})
        assert fan.shakehorizonangle == 30

    def test_HTF011S(self):
        """Load HTF011S tower fan and test sending commands."""

        self.get_devices_file_name = "get_devices_HTF011S.json"
        self.pydreo_manager.load_devices()
        assert len(self.pydreo_manager.devices) == 1
        fan = self.pydreo_manager.devices[0]

        # Test initial state values - speed_range and preset_modes come from SUPPORTED_DEVICES
        # since controlsConf only has a template reference
        assert fan.speed_range == (1, 9)
        assert fan.preset_modes == ["normal", "natural", "sleep", "auto"]
        assert fan.model == "DR-HTF011S"
        assert fan.device_name is not None
        assert fan.serial_number is not None
        assert fan.is_on is True
        assert fan.fan_speed == 9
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

        # Test preset mode commands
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

        # Test fan speed commands (1-9 speed range)
        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.fan_speed = 5
            mock_send_command.assert_called_once_with(fan, {WINDLEVEL_KEY: 5})
        fan.handle_server_update({REPORTED_KEY: {WINDLEVEL_KEY: 5}})

        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.fan_speed = 1
            mock_send_command.assert_called_once_with(fan, {WINDLEVEL_KEY: 1})
        fan.handle_server_update({REPORTED_KEY: {WINDLEVEL_KEY: 1}})

        # Test speed boundaries
        with pytest.raises(ValueError):
            fan.fan_speed = 0

        with pytest.raises(ValueError):
            fan.fan_speed = 10

        # Test oscillation commands
        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.oscillating = True
            mock_send_command.assert_called_once_with(fan, {SHAKEHORIZON_KEY: True})
        fan.handle_server_update({REPORTED_KEY: {SHAKEHORIZON_KEY: True}})

        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.oscillating = False
            mock_send_command.assert_called_once_with(fan, {SHAKEHORIZON_KEY: False})

    def test_HTF518S(self):
        """Load HTF518S tower fan and test sending commands."""

        self.get_devices_file_name = "get_devices_HTF518S.json"
        self.pydreo_manager.load_devices()
        assert len(self.pydreo_manager.devices) == 1
        fan = self.pydreo_manager.devices[0]

        # Test initial state values - speed_range and preset_modes come from SUPPORTED_DEVICES
        # since controlsConf only has a template reference
        assert fan.speed_range == (1, 9)
        assert fan.preset_modes == ["normal", "natural", "sleep", "auto"]
        assert fan.model == "DR-HTF518S"
        assert fan.device_name is not None
        assert fan.serial_number is not None
        assert fan.is_on is True
        assert fan.fan_speed == 9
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

        # Test preset mode commands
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

        # Test fan speed commands (1-9 speed range)
        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.fan_speed = 5
            mock_send_command.assert_called_once_with(fan, {WINDLEVEL_KEY: 5})
        fan.handle_server_update({REPORTED_KEY: {WINDLEVEL_KEY: 5}})

        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.fan_speed = 1
            mock_send_command.assert_called_once_with(fan, {WINDLEVEL_KEY: 1})
        fan.handle_server_update({REPORTED_KEY: {WINDLEVEL_KEY: 1}})

        # Test speed boundaries
        with pytest.raises(ValueError):
            fan.fan_speed = 0

        with pytest.raises(ValueError):
            fan.fan_speed = 10

        # Test oscillation commands
        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.oscillating = True
            mock_send_command.assert_called_once_with(fan, {SHAKEHORIZON_KEY: True})
        fan.handle_server_update({REPORTED_KEY: {SHAKEHORIZON_KEY: True}})

        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.oscillating = False
            mock_send_command.assert_called_once_with(fan, {SHAKEHORIZON_KEY: False})
