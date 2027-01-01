"""Integration Tests for Dreo Air Circulator Fans"""

import asyncio
import logging
from unittest.mock import AsyncMock, Mock, call, patch
import pytest
from homeassistant.components.fan import FanEntityFeature
from homeassistant.components.light import ColorMode, LightEntityFeature
from custom_components.dreo import fan
from custom_components.dreo import switch
from custom_components.dreo import number
from custom_components.dreo import light
from custom_components.dreo import select
from custom_components.dreo import button
from .imports import *
from . import call_json
from .integrationtestbase import IntegrationTestBase, PATCH_SEND_COMMAND
from custom_components.dreo.pydreo.constant import (
    ATMBRI_KEY,
    ATMCOLOR_KEY,
    ATMMODE_KEY,
    ATMON_KEY,
    ATMSPEED_KEY,
    CRUISECONF_KEY,
    RGBEFFECTID_KEY,
    RGBPRESETSEL_KEY,
    FIXEDCONF_KEY,
    HORIZONTAL_OSCILLATION_ANGLE_KEY,
    VERTICAL_OSCILLATION_ANGLE_KEY,
    HORIZONTAL_ANGLE_ADJ_KEY,
    HORIZONTAL_OSCILLATION_ADJ_KEY,
    VERTICAL_OSCILLATION_ADJ_KEY,
)

PATCH_BASE_PATH = "homeassistant.helpers.entity.Entity"
PATCH_SCHEDULE_UPDATE_HA_STATE = f"{PATCH_BASE_PATH}.schedule_update_ha_state"

logger = logging.getLogger(__name__)
logger.setLevel(logging.DEBUG)


class TestDreoAirCirculator(IntegrationTestBase):
    """Test Dreo Air Circulators and PyDreo together."""

    def test_HAF001S(self):
        """Test HAF001S fan."""
        with patch(PATCH_SCHEDULE_UPDATE_HA_STATE):
            self.get_devices_file_name = "get_devices_HAF001S.json"
            self.pydreo_manager.load_devices()
            assert len(self.pydreo_manager.devices) == 1

            pydreo_fan = self.pydreo_manager.devices[0]
            ha_fan = fan.DreoFanHA(pydreo_fan)
            assert ha_fan.is_on is True
            assert ha_fan.speed_count == 4
            assert ha_fan.supported_features & FanEntityFeature.OSCILLATE
            assert ha_fan.supported_features & FanEntityFeature.PRESET_MODE
            assert ha_fan.preset_modes == ["normal", "natural", "sleep", "auto"]
            assert ha_fan.unique_id is not None
            assert pydreo_fan.model == "DR-HAF001S"
            assert pydreo_fan.speed_range == (1, 4)

            # Test percentage calculation
            assert ha_fan.percentage >= 0 and ha_fan.percentage <= 100

            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.turn_off()
                mock_send_command.assert_called_once_with(pydreo_fan, {POWERON_KEY: False})
            pydreo_fan.handle_server_update({REPORTED_KEY: {POWERON_KEY: False}})

            # Test oscillation (HAF001S uses hoscon/voscon, not oscmode)
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.oscillate(True)
                # HAF001S triggers hoscon=True and voscon=False (horizontal oscillation only)
                assert mock_send_command.call_count == 2
                calls = [call[0][1] for call in mock_send_command.call_args_list]
                assert {"hoscon": True} in calls
                assert {"voscon": False} in calls
            pydreo_fan.handle_server_update({REPORTED_KEY: {"hoscon": True, "voscon": False}})

            # Test speed settings
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.set_percentage(25)  # Speed 1 (also turns on the fan since it's off)
                # This triggers both poweron and windlevel commands
                assert mock_send_command.call_count == 2
                calls = [call[0][1] for call in mock_send_command.call_args_list]
                assert {POWERON_KEY: True} in calls
                assert {WINDLEVEL_KEY: 1} in calls
            pydreo_fan.handle_server_update({REPORTED_KEY: {POWERON_KEY: True, WINDLEVEL_KEY: 1}})

            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.set_percentage(100)  # Speed 4 (max)
                mock_send_command.assert_called_once_with(pydreo_fan, {WINDLEVEL_KEY: 4})
            pydreo_fan.handle_server_update({REPORTED_KEY: {WINDLEVEL_KEY: 4}})

            # Test preset mode setting
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.set_preset_mode("sleep")
                mock_send_command.assert_called_once_with(pydreo_fan, {WIND_MODE_KEY: 3})
            pydreo_fan.handle_server_update({REPORTED_KEY: {WIND_MODE_KEY: 3}})

            # Check to see what switches are added to air circulator fans
            switches = switch.get_entries([pydreo_fan])
            self.verify_expected_entities(switches, ["Horizontally Oscillating", "Panel Sound", "Vertically Oscillating", "Display Auto Off", "Child Lock"])

            # Test timer support (issue #915: DR-HAF001S has an on-device auto on/off timer)
            numbers = number.get_entries([pydreo_fan])
            self.verify_expected_entities(numbers, ["Timer On", "Timer Off"])
            timer_off_number = self.get_entity_by_key(numbers, "Timer Off")
            assert timer_off_number.native_value == 0

            with patch("custom_components.dreo.pydreo.pydreobasedevice.time.time", return_value=1793141533.7), patch(PATCH_SEND_COMMAND) as mock_send_command:
                timer_off_number.set_native_value(480)
                mock_send_command.assert_called_once_with(pydreo_fan, {TIMEROFF_KEY: {"ts": 1793141533, "du": 480}})
            pydreo_fan.handle_server_update_base({REPORTED_KEY: {TIMEROFF_KEY: {"du": 480, "ts": 1793141533}}})
            assert timer_off_number.native_value == 480

    def test_HAF004S(self):
        """Test HAF004S fan."""
        with patch(PATCH_SCHEDULE_UPDATE_HA_STATE):
            self.get_devices_file_name = "get_devices_HAF004S.json"
            self.pydreo_manager.load_devices()
            assert len(self.pydreo_manager.devices) == 1

            pydreo_fan = self.pydreo_manager.devices[0]
            ha_fan = fan.DreoFanHA(pydreo_fan)
            assert ha_fan.is_on is False
            assert ha_fan.speed_count == 9
            assert ha_fan.supported_features & FanEntityFeature.OSCILLATE
            assert ha_fan.unique_id is not None
            assert pydreo_fan.model == "DR-HAF004S"
            assert pydreo_fan.speed_range == (1, 9)

            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.turn_on()
                mock_send_command.assert_called_once_with(pydreo_fan, {POWERON_KEY: True})
            pydreo_fan.handle_server_update({REPORTED_KEY: {POWERON_KEY: True}})

            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.turn_off()
                mock_send_command.assert_called_once_with(pydreo_fan, {POWERON_KEY: False})
            pydreo_fan.handle_server_update({REPORTED_KEY: {POWERON_KEY: False}})

            # Test oscillation (device starts with oscmode=2 which is VERTICAL oscillation)
            # Turn off oscillation first, then turn it back on
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.oscillate(False)
                mock_send_command.assert_called_once_with(pydreo_fan, {OSCMODE_KEY: 0})
            pydreo_fan.handle_server_update({REPORTED_KEY: {OSCMODE_KEY: 0}})

            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.oscillate(True)
                mock_send_command.assert_called_once_with(pydreo_fan, {OSCMODE_KEY: 1})
            pydreo_fan.handle_server_update({REPORTED_KEY: {OSCMODE_KEY: 1}})

            # Turn fan back on for speed tests
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.turn_on()
                mock_send_command.assert_called_once_with(pydreo_fan, {POWERON_KEY: True})
            pydreo_fan.handle_server_update({REPORTED_KEY: {POWERON_KEY: True}})

            # Test speed range (1-9)
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.set_percentage(11)  # Speed 1
                mock_send_command.assert_called_once_with(pydreo_fan, {WINDLEVEL_KEY: 1})
            pydreo_fan.handle_server_update({REPORTED_KEY: {WINDLEVEL_KEY: 1}})

            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.set_percentage(50)  # Mid-range (~speed 5)
                mock_send_command.assert_called_once_with(pydreo_fan, {WINDLEVEL_KEY: 5})
            pydreo_fan.handle_server_update({REPORTED_KEY: {WINDLEVEL_KEY: 5}})

            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.set_percentage(100)  # Speed 9 (max)
                mock_send_command.assert_called_once_with(pydreo_fan, {WINDLEVEL_KEY: 9})
            pydreo_fan.handle_server_update({REPORTED_KEY: {WINDLEVEL_KEY: 9}})

            # Check to see what switches are added to air circulator fans
            switches = switch.get_entries([pydreo_fan])
            self.verify_expected_entities(switches, ["Adaptive Brightness", "Child Lock", "Horizontally Oscillating", "Panel Sound", "Vertically Oscillating"])

    def test_HAF004S_old_rev(self):
        """Test HAF004S old hardware revision (SC95F8613B MCU).

        The override_fn should clamp the vertical angle range to (0, 90) since this
        chip cannot physically reach negative vertical angles.
        """
        with patch(PATCH_SCHEDULE_UPDATE_HA_STATE):
            self.get_devices_file_name = "get_devices_HAF004S_2REVS.json"
            self.pydreo_manager.load_devices()
            assert len(self.pydreo_manager.devices) == 2

            pydreo_fan = self.pydreo_manager.devices[0]
            assert pydreo_fan.model == "DR-HAF004S"
            assert pydreo_fan.vertical_angle_range == (0, 90)

    def test_HAF004S_new_rev(self):
        """Test HAF004S new hardware revision (SC95F8613B-2/US MCU).

        The override_fn should not fire; the vertical angle range comes directly
        from the swingAngle data in the API response, giving the full (-30, 90) range.
        """
        with patch(PATCH_SCHEDULE_UPDATE_HA_STATE):
            self.get_devices_file_name = "get_devices_HAF004S_2REVS.json"
            self.pydreo_manager.load_devices()
            assert len(self.pydreo_manager.devices) == 2

            pydreo_fan = self.pydreo_manager.devices[1]
            assert pydreo_fan.model == "DR-HAF004S"
            assert pydreo_fan.vertical_angle_range == (-30, 90)

    def test_HAF008S(self):
        """Test HAF008S air circulator (565S series)."""
        with patch(PATCH_SCHEDULE_UPDATE_HA_STATE):
            self.get_devices_file_name = "get_devices_HAF008S.json"
            self.pydreo_manager.load_devices()
            assert len(self.pydreo_manager.devices) == 1

            pydreo_fan = self.pydreo_manager.devices[0]
            ha_fan = fan.DreoFanHA(pydreo_fan)
            assert ha_fan.is_on is False
            assert ha_fan.speed_count == 9
            assert ha_fan.supported_features & FanEntityFeature.OSCILLATE
            assert ha_fan.supported_features & FanEntityFeature.PRESET_MODE
            assert ha_fan.unique_id is not None
            assert pydreo_fan.model == "DR-HAF008S"
            assert pydreo_fan.speed_range == (1, 9)

            # Verify preset modes
            assert pydreo_fan.preset_modes == ["normal", "natural", "sleep", "auto", "turbo"]
            assert pydreo_fan.preset_mode == "normal"
            assert ha_fan.preset_modes == ["normal", "natural", "sleep", "auto", "turbo"]
            assert ha_fan.preset_mode == "normal"

            # Test percentage calculation doesn't crash (was the bug in #678)
            assert ha_fan.percentage is not None
            assert ha_fan.percentage >= 0 and ha_fan.percentage <= 100

            # Test power commands
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.turn_on()
                mock_send_command.assert_called_once_with(pydreo_fan, {POWERON_KEY: True})
            pydreo_fan.handle_server_update({REPORTED_KEY: {POWERON_KEY: True}})

            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.turn_off()
                mock_send_command.assert_called_once_with(pydreo_fan, {POWERON_KEY: False})
            pydreo_fan.handle_server_update({REPORTED_KEY: {POWERON_KEY: False}})

            # Test speed settings
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.set_percentage(11)  # Speed 1
                # Fan is off, so this also turns it on
                assert mock_send_command.call_count == 2
                calls = [call[0][1] for call in mock_send_command.call_args_list]
                assert {POWERON_KEY: True} in calls
                assert {WINDLEVEL_KEY: 1} in calls
            pydreo_fan.handle_server_update({REPORTED_KEY: {POWERON_KEY: True, WINDLEVEL_KEY: 1}})

            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.set_percentage(100)  # Speed 9 (max)
                mock_send_command.assert_called_once_with(pydreo_fan, {WINDLEVEL_KEY: 9})
            pydreo_fan.handle_server_update({REPORTED_KEY: {WINDLEVEL_KEY: 9}})

            # Test oscillation (oscmode-based)
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.oscillate(True)
                mock_send_command.assert_called_once_with(pydreo_fan, {OSCMODE_KEY: 1})
            pydreo_fan.handle_server_update({REPORTED_KEY: {OSCMODE_KEY: 1}})

            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.oscillate(False)
                mock_send_command.assert_called_once_with(pydreo_fan, {OSCMODE_KEY: 0})
            pydreo_fan.handle_server_update({REPORTED_KEY: {OSCMODE_KEY: 0}})

            # Test preset mode commands
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.set_preset_mode("natural")
                mock_send_command.assert_called_once_with(pydreo_fan, {WIND_MODE_KEY: 2})
            pydreo_fan.handle_server_update({REPORTED_KEY: {WIND_MODE_KEY: 2}})

            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.set_preset_mode("sleep")
                mock_send_command.assert_called_once_with(pydreo_fan, {WIND_MODE_KEY: 3})
            pydreo_fan.handle_server_update({REPORTED_KEY: {WIND_MODE_KEY: 3}})

            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.set_preset_mode("auto")
                mock_send_command.assert_called_once_with(pydreo_fan, {WIND_MODE_KEY: 4})
            pydreo_fan.handle_server_update({REPORTED_KEY: {WIND_MODE_KEY: 4}})

            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.set_preset_mode("turbo")
                mock_send_command.assert_called_once_with(pydreo_fan, {WIND_MODE_KEY: 5})
            pydreo_fan.handle_server_update({REPORTED_KEY: {WIND_MODE_KEY: 5}})
            assert pydreo_fan.preset_mode == "turbo"
            assert ha_fan.preset_mode == "turbo"

            # Check switches
            switches = switch.get_entries([pydreo_fan])
            self.verify_expected_entities(switches, ["Child Lock", "Display Auto Off", "Horizontally Oscillating", "Panel Sound", "Vertically Oscillating"])

    def test_HPF007S(self):
        """Test test_HPF007S fan."""
        with patch(PATCH_SCHEDULE_UPDATE_HA_STATE):
            self.get_devices_file_name = "get_devices_HPF007S.json"
            self.pydreo_manager.load_devices()
            assert len(self.pydreo_manager.devices) == 1

            pydreo_fan = self.pydreo_manager.devices[0]
            ha_fan = fan.DreoFanHA(pydreo_fan)
            assert ha_fan.is_on is True
            assert ha_fan.speed_count == 9
            assert ha_fan.supported_features & FanEntityFeature.PRESET_MODE

            # Verify preset modes (normal=1, natural=2, sleep=3, auto=4, turbo=5, custom=6)
            assert pydreo_fan.preset_modes == ["normal", "natural", "sleep", "auto", "turbo", "custom"]
            assert ha_fan.preset_modes == ["normal", "natural", "sleep", "auto", "turbo", "custom"]

            # Verify preset mode command mappings for the DR-HPF007S firmware
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.set_preset_mode("auto")
                mock_send_command.assert_called_once_with(pydreo_fan, {WIND_MODE_KEY: 4})
            pydreo_fan.handle_server_update({REPORTED_KEY: {WIND_MODE_KEY: 4}})
            assert ha_fan.preset_mode == "auto"

            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.set_preset_mode("natural")
                mock_send_command.assert_called_once_with(pydreo_fan, {WIND_MODE_KEY: 2})
            pydreo_fan.handle_server_update({REPORTED_KEY: {WIND_MODE_KEY: 2}})
            assert ha_fan.preset_mode == "natural"

            # Check switches
            switches = switch.get_entries([pydreo_fan])
            self.verify_expected_entities(
                switches,
                ["Child Lock", "Follow Me", "Horizontally Oscillating", "Panel Sound", "Presence Sensor", "Vertically Oscillating"],
            )

    def test_HPF007S_display_mode_theme_and_offset_entities(self):
        """DR-HPF007S gets Display Mode, Sensor Light Theme and Temperature Offset."""
        with patch(PATCH_SCHEDULE_UPDATE_HA_STATE):
            self.get_devices_file_name = "get_devices_HPF007S.json"
            self.pydreo_manager.load_devices()
            pydreo_fan = self.pydreo_manager.devices[0]

            selects = select.get_entries([pydreo_fan])
            display_mode = self.get_entity_by_key(selects, "Display Mode")
            sensor_light_theme = self.get_entity_by_key(selects, "Sensor Light Theme")

            # Fixture: lightmode=2 (auto), batmcolor/fatmcolor = 36728/255 (Green/Blue)
            assert display_mode.current_option == "auto"
            assert sensor_light_theme.current_option == "green_blue"
            assert sensor_light_theme.options == ["purple_pink", "blue_green", "green_blue", "orange_yellow"]

            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                display_mode.select_option("off")
                mock_send_command.assert_called_once_with(pydreo_fan, {"lightmode": 0})
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                sensor_light_theme.select_option("orange_yellow")
                mock_send_command.assert_called_once_with(pydreo_fan, {"batmcolor": 6894848, "fatmcolor": 16769838})

            numbers = number.get_entries([pydreo_fan])
            offset = self.get_entity_by_key(numbers, "Temperature Offset")
            assert offset.native_value == 0

    def test_HPF008S_has_no_display_mode_select(self):
        """DR-HPF008S reports lightmode, but its values are unverified, so it gets no Display Mode select."""
        with patch(PATCH_SCHEDULE_UPDATE_HA_STATE):
            self.get_devices_file_name = "get_devices_HPF008S.json"
            self.pydreo_manager.load_devices()
            pydreo_fan = self.pydreo_manager.devices[0]
            assert pydreo_fan.is_feature_supported("lightmode")

            keys = [entity.entity_description.key for entity in select.get_entries([pydreo_fan])]
            assert "Display Mode" not in keys
            assert "Sensor Light Theme" not in keys

    def test_HPF008S_light_effects(self):
        """The RGB light offers the built-in effects, and a select sets their speed."""
        with patch(PATCH_SCHEDULE_UPDATE_HA_STATE):
            self.get_devices_file_name = "get_devices_HPF008S.json"
            self.pydreo_manager.load_devices()
            pydreo_fan = self.pydreo_manager.devices[0]

            rgb_light = next(entity for entity in light.get_entries([pydreo_fan]) if isinstance(entity, light.DreoRGBLightHA))
            assert rgb_light.supported_features == LightEntityFeature.EFFECT
            assert rgb_light.effect_list == ["Constant", "Circle", "Breath"]
            assert rgb_light.effect == "Constant"

            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                rgb_light.turn_on(effect="Breath")
                assert mock_send_command.call_args_list == [
                    call(pydreo_fan, {ATMON_KEY: True}),
                    call(pydreo_fan, {ATMMODE_KEY: 3}),
                ]
            pydreo_fan.handle_server_update({REPORTED_KEY: {ATMON_KEY: True, ATMMODE_KEY: 3}})
            assert rgb_light.effect == "Breath"

            speed = self.get_entity_by_key(select.get_entries([pydreo_fan]), "RGB Effect Speed")
            assert speed.options == ["low", "medium", "high"]
            assert speed.current_option == "low"
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                speed.select_option("high")
                mock_send_command.assert_called_once_with(pydreo_fan, {ATMSPEED_KEY: 3})
            pydreo_fan.handle_server_update({REPORTED_KEY: {ATMSPEED_KEY: 3}})
            assert speed.current_option == "high"

    def test_HPF008S_light_effect_reports(self):
        """Reports a DR-HPF008S sent while effects and speeds were selected in the Dreo app (PR #1142)."""
        with patch(PATCH_SCHEDULE_UPDATE_HA_STATE):
            self.get_devices_file_name = "get_devices_HPF008S.json"
            self.pydreo_manager.load_devices()
            pydreo_fan = self.pydreo_manager.devices[0]
            rgb_light = next(entity for entity in light.get_entries([pydreo_fan]) if isinstance(entity, light.DreoRGBLightHA))
            speed = self.get_entity_by_key(select.get_entries([pydreo_fan]), "RGB Effect Speed")

            for reported, effect, option in (
                ({ATMON_KEY: True}, "Constant", "low"),
                ({ATMMODE_KEY: 2}, "Circle", "low"),
                ({ATMSPEED_KEY: 2}, "Circle", "medium"),
                ({ATMSPEED_KEY: 3}, "Circle", "high"),
                ({ATMMODE_KEY: 3}, "Breath", "high"),
                ({ATMSPEED_KEY: 2}, "Breath", "medium"),
            ):
                pydreo_fan.handle_server_update({"method": "control-report", REPORTED_KEY: reported})
                assert rgb_light.is_on
                assert (rgb_light.effect, speed.current_option) == (effect, option)

    def test_HPF025S_light_effects(self):
        """A DR-HPF025S on MCU firmware 0.0.7 offers three light effects, three effect speeds and three brightness levels."""
        load_response = call_json.get_response_from_file

        def load_fixture(filename):
            if filename == "get_device_state_HPF025S_1.json":
                filename = "get_device_state_HPF025S_MCU_0_0_7.json"
            return load_response(filename)

        with (
            patch(PATCH_SCHEDULE_UPDATE_HA_STATE),
            patch.object(call_json, "get_response_from_file", side_effect=load_fixture),
        ):
            self.get_devices_file_name = "get_devices_HPF025S.json"
            self.pydreo_manager.load_devices()
            pydreo_fan = self.pydreo_manager.devices[0]

            rgb_light = next(entity for entity in light.get_entries([pydreo_fan]) if isinstance(entity, light.DreoRGBLightHA))
            assert rgb_light.supported_features == LightEntityFeature.EFFECT
            assert rgb_light.effect_list == ["Constant", "Circle", "Breath"]
            assert rgb_light.is_on is False
            pydreo_fan.handle_server_update({REPORTED_KEY: {ATMON_KEY: True}})
            assert rgb_light.is_on is True
            assert rgb_light.effect == "Constant"

            for effect, value in (("Circle", 2), ("Breath", 3), ("Constant", 1)):
                with patch(PATCH_SEND_COMMAND) as mock_send_command:
                    rgb_light.turn_on(effect=effect)
                    mock_send_command.assert_called_once_with(pydreo_fan, {ATMMODE_KEY: value})
                pydreo_fan.handle_server_update({REPORTED_KEY: {ATMMODE_KEY: value}})
                assert rgb_light.effect == effect

            speed = self.get_entity_by_key(select.get_entries([pydreo_fan]), "RGB Effect Speed")
            assert speed.options == ["low", "medium", "high"]
            assert speed.current_option == "low"
            for option, value in (("medium", 2), ("high", 3), ("low", 1)):
                with patch(PATCH_SEND_COMMAND) as mock_send_command:
                    speed.select_option(option)
                    mock_send_command.assert_called_once_with(pydreo_fan, {ATMSPEED_KEY: value})
                pydreo_fan.handle_server_update({REPORTED_KEY: {ATMSPEED_KEY: value}})
                assert speed.current_option == option

            # The fixture reports level 2 of 3.
            assert pydreo_fan.atm_brightness_range == (1, 3)
            assert rgb_light.brightness == 170
            for brightness, value in ((255, 3), (85, 1), (170, 2)):
                with patch(PATCH_SEND_COMMAND) as mock_send_command:
                    rgb_light.turn_on(brightness=brightness)
                    mock_send_command.assert_called_once_with(pydreo_fan, {ATMBRI_KEY: value})
                pydreo_fan.handle_server_update({REPORTED_KEY: {ATMBRI_KEY: value}})
                assert rgb_light.brightness == brightness

    def test_HPF017S_has_no_light_effects(self):
        """DR-HPF017S keeps its RGB light without effects or a speed select."""
        with patch(PATCH_SCHEDULE_UPDATE_HA_STATE):
            self.get_devices_file_name = "get_devices_HPF017S.json"
            self.pydreo_manager.load_devices()
            pydreo_fan = self.pydreo_manager.devices[0]

            rgb_light = next(entity for entity in light.get_entries([pydreo_fan]) if isinstance(entity, light.DreoRGBLightHA))
            assert rgb_light.supported_features == LightEntityFeature(0)
            assert rgb_light.effect_list is None
            assert rgb_light.effect is None
            assert "RGB Effect Speed" not in [entity.entity_description.key for entity in select.get_entries([pydreo_fan])]

    def test_HPF008S(self):
        """Test HPF008S fan."""
        with patch(PATCH_SCHEDULE_UPDATE_HA_STATE):
            self.get_devices_file_name = "get_devices_HPF008S.json"
            self.pydreo_manager.load_devices()
            assert len(self.pydreo_manager.devices) == 1

            pydreo_fan = self.pydreo_manager.devices[0]
            ha_fan = fan.DreoFanHA(pydreo_fan)
            assert ha_fan.is_on is True
            assert ha_fan.speed_count == 9
            assert ha_fan.supported_features & FanEntityFeature.PRESET_MODE
            assert pydreo_fan.model == "DR-HPF008S"
            assert not pydreo_fan.is_feature_supported("rgbic_effect_api")
            assert pydreo_fan.atm_brightness_range == (1, 3)
            assert pydreo_fan.speed_range == (1, 9)

            # Verify preset modes (normal=1, natural=2, sleep=3, auto=4, turbo=5)
            assert pydreo_fan.preset_modes == ["normal", "natural", "sleep", "auto", "turbo"]
            assert pydreo_fan.preset_mode == "normal"  # Initial mode is 1 which is "normal"
            assert ha_fan.preset_modes == ["normal", "natural", "sleep", "auto", "turbo"]
            assert ha_fan.preset_mode == "normal"

            # Verify temperature sensor (HPF008S has temperature monitoring)
            assert pydreo_fan.temperature is not None
            assert isinstance(pydreo_fan.temperature, (int, float))

            # Test power commands
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.turn_off()
                mock_send_command.assert_called_once_with(pydreo_fan, {FANON_KEY: False})
            pydreo_fan.handle_server_update({REPORTED_KEY: {FANON_KEY: False}})

            # Test turn_on with preset_mode when device is off (regression: #905)
            # Both power-on and mode change must be sent atomically in a single command
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.turn_on(preset_mode="natural")
                mock_send_command.assert_called_once_with(pydreo_fan, {FANON_KEY: True, WIND_MODE_KEY: 2})
            pydreo_fan.handle_server_update({REPORTED_KEY: {FANON_KEY: True, WIND_MODE_KEY: 2}})
            assert ha_fan.is_on is True
            assert ha_fan.preset_mode == "natural"

            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.turn_off()
                mock_send_command.assert_called_once_with(pydreo_fan, {FANON_KEY: False})
            pydreo_fan.handle_server_update({REPORTED_KEY: {FANON_KEY: False}})

            # The automation in #905 sets a preset mode AND a speed; both have to ride
            # along with the power-on or the device restores its remembered state.
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.turn_on(percentage=20, preset_mode="auto")
                mock_send_command.assert_called_once_with(
                    pydreo_fan, {FANON_KEY: True, WIND_MODE_KEY: 4, WINDLEVEL_KEY: 2}
                )
            pydreo_fan.handle_server_update({REPORTED_KEY: {FANON_KEY: True, WIND_MODE_KEY: 4, WINDLEVEL_KEY: 2}})
            assert ha_fan.is_on is True
            assert ha_fan.preset_mode == "auto"
            assert pydreo_fan.fan_speed == 2

            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.turn_off()
                mock_send_command.assert_called_once_with(pydreo_fan, {FANON_KEY: False})
            pydreo_fan.handle_server_update({REPORTED_KEY: {FANON_KEY: False}})

            # A speed on its own has to power on atomically too.
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.turn_on(percentage=60)
                mock_send_command.assert_called_once_with(pydreo_fan, {FANON_KEY: True, WINDLEVEL_KEY: 6})
            pydreo_fan.handle_server_update({REPORTED_KEY: {FANON_KEY: True, WINDLEVEL_KEY: 6}})
            assert pydreo_fan.fan_speed == 6

            # Put the mode back where the rest of this test expects to find it.
            pydreo_fan.handle_server_update({REPORTED_KEY: {WIND_MODE_KEY: 1}})

            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.turn_off()
                mock_send_command.assert_called_once_with(pydreo_fan, {FANON_KEY: False})
            pydreo_fan.handle_server_update({REPORTED_KEY: {FANON_KEY: False}})

            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.turn_on()
                mock_send_command.assert_called_once_with(pydreo_fan, {FANON_KEY: True})
            pydreo_fan.handle_server_update({REPORTED_KEY: {FANON_KEY: True}})

            # Test speed settings across range
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.set_percentage(1)  # Minimum
                mock_send_command.assert_called_once_with(pydreo_fan, {WINDLEVEL_KEY: 1})
            pydreo_fan.handle_server_update({REPORTED_KEY: {WINDLEVEL_KEY: 1}})

            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.set_percentage(100)  # Maximum
                mock_send_command.assert_called_once_with(pydreo_fan, {WINDLEVEL_KEY: 9})
            pydreo_fan.handle_server_update({REPORTED_KEY: {WINDLEVEL_KEY: 9}})

            # Test preset mode commands
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.set_preset_mode("auto")
                mock_send_command.assert_called_once_with(pydreo_fan, {WIND_MODE_KEY: 4})
            pydreo_fan.handle_server_update({REPORTED_KEY: {WIND_MODE_KEY: 4}})

            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.set_preset_mode("sleep")
                mock_send_command.assert_called_once_with(pydreo_fan, {WIND_MODE_KEY: 3})
            pydreo_fan.handle_server_update({REPORTED_KEY: {WIND_MODE_KEY: 3}})

            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.set_preset_mode("natural")
                mock_send_command.assert_called_once_with(pydreo_fan, {WIND_MODE_KEY: 2})
            pydreo_fan.handle_server_update({REPORTED_KEY: {WIND_MODE_KEY: 2}})

            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.set_preset_mode("turbo")
                mock_send_command.assert_called_once_with(pydreo_fan, {WIND_MODE_KEY: 5})
            pydreo_fan.handle_server_update({REPORTED_KEY: {WIND_MODE_KEY: 5}})

            # Test atmosphere (RGB) light support
            lights = light.get_entries([pydreo_fan])
            self.verify_expected_entities(lights, ["RGB Light"])

            rgb_light = self.get_entity_by_key(lights, "RGB Light")
            assert rgb_light is not None
            assert rgb_light.is_on is False  # atmon=false in initial state
            assert rgb_light.supported_color_modes == {ColorMode.RGB}

            # Verify brightness is reported correctly (atmbri=1, scale 1-3)
            assert rgb_light.brightness is not None
            assert rgb_light.brightness == 85  # 1/3 * 255 = 85

            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                rgb_light.turn_on()
                mock_send_command.assert_called_once_with(pydreo_fan, {ATMON_KEY: True})
            pydreo_fan.handle_server_update({REPORTED_KEY: {ATMON_KEY: True}})

            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                rgb_light.turn_off()
                mock_send_command.assert_called_once_with(pydreo_fan, {ATMON_KEY: False})
            pydreo_fan.handle_server_update({REPORTED_KEY: {ATMON_KEY: False}})

            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                rgb_light.turn_on(rgb_color=(255, 0, 0))  # Red
                assert mock_send_command.call_count == 2  # atmon + atmcolor
                mock_send_command.assert_any_call(pydreo_fan, {ATMCOLOR_KEY: 16711680})

            # Test brightness control via turn_on
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                rgb_light.turn_on(brightness=255)  # Max brightness -> 3 on 1-3 scale
                mock_send_command.assert_any_call(pydreo_fan, {ATMBRI_KEY: 3})
            pydreo_fan.handle_server_update({REPORTED_KEY: {ATMBRI_KEY: 3}})
            assert rgb_light.brightness == 255

    @pytest.fixture
    def x3_light(self):
        """Load the X3 revision through the normal REST and light discovery paths."""
        self.get_devices_file_name = "get_devices_HPF008S.json"
        load_response = call_json.get_response_from_file

        def load_x3_response(filename):
            if filename == "get_device_state_HPF008S_1.json":
                filename = "get_device_state_HPF008S_X3.json"
            return load_response(filename)

        with patch.object(call_json, "get_response_from_file", side_effect=load_x3_response):
            self.pydreo_manager.load_devices()

        (device,) = self.pydreo_manager.devices
        (rgb_light,) = light.get_entries([device])
        rgb_light.hass = Mock(async_add_executor_job=AsyncMock(side_effect=lambda fn: fn()))
        return device, rgb_light

    @pytest.mark.parametrize("catalog_result", [({"code": 0, "data": {}}, 200), (None, 503), OSError("offline")])
    def test_hpf008s_x3_light(self, x3_light, catalog_result):
        """Catalog failures preserve the X3 power and brightness controls."""
        device, rgb_light = x3_light
        assert device.atm_effect_names is None
        assert "RGB Effect Speed" not in [entity.entity_description.key for entity in select.get_entries([device])]
        api = self.pydreo_manager
        with patch.object(api, "_call_authenticated_api") as request:
            if isinstance(catalog_result, Exception):
                request.side_effect = catalog_result
            else:
                request.return_value = catalog_result
            asyncio.run(rgb_light.async_added_to_hass())

        assert "using brightness only" in self.caplog.text
        assert rgb_light.effect_list is None
        assert rgb_light.effect is None
        assert rgb_light.unique_id == "HPF008S_1-rgb-light"
        assert rgb_light.supported_color_modes == {ColorMode.BRIGHTNESS}
        assert not rgb_light.supported_features
        assert rgb_light.is_on is True
        assert rgb_light.brightness == 255

        for ha_brightness, device_brightness in ((1, 1), (128, 50), (255, 100)):
            with patch(PATCH_SEND_COMMAND) as send:
                rgb_light.turn_on(brightness=ha_brightness)
                send.assert_called_once_with(device, {ATMBRI_KEY: device_brightness})
            device.handle_server_update({REPORTED_KEY: {ATMBRI_KEY: device_brightness}})
        device.handle_server_update({REPORTED_KEY: {ATMBRI_KEY: 51}})
        assert rgb_light.brightness == 130

        # Master-only reports gate the light while preserving its remembered switch state.
        with patch(PATCH_SEND_COMMAND) as send:
            rgb_light.turn_off()
            send.assert_called_once_with(device, {POWERON_KEY: False})
        device.handle_server_update({REPORTED_KEY: {POWERON_KEY: False}})
        assert rgb_light.is_on is False
        with patch(PATCH_SEND_COMMAND) as send:
            rgb_light.turn_on()
            send.assert_called_once_with(device, {POWERON_KEY: True, ATMON_KEY: True})
        device.handle_server_update({REPORTED_KEY: {POWERON_KEY: True}})
        assert rgb_light.is_on is True

        # Toggling the light while the fan is running leaves both fan and master power alone.
        device.handle_server_update({REPORTED_KEY: {FANON_KEY: True, ATMON_KEY: False}})
        with patch(PATCH_SEND_COMMAND) as send:
            rgb_light.turn_on()
            send.assert_called_once_with(device, {ATMON_KEY: True})
        device.handle_server_update({REPORTED_KEY: {ATMON_KEY: True}})
        with patch(PATCH_SEND_COMMAND) as send:
            rgb_light.turn_off()
            send.assert_called_once_with(device, {ATMON_KEY: False})

    def test_hpf008s_x3_effect_catalog(self, x3_light):
        """Resolve the reported X3 IDs and send REST payloads for basic effects and scenes."""
        device, rgb_light = x3_light
        # This synthetic catalog uses the reporter's effect IDs from issue #1011.
        response = call_json.get_response_from_file("get_rgb_effect_catalog_HPF008S_X3.json")
        basic, scenes, presets = (
            response["data"][key] for key in ("basicEffects", "sceneEffects", "remoteEffects")
        )
        api = self.pydreo_manager
        with patch.object(api, "_call_authenticated_api", return_value=(response, 200)) as request:
            asyncio.run(rgb_light.async_added_to_hass())
        assert request.call_args.args == (
            "/api/device/rgb-effect/all/list", "get", {"devicesn": device.serial_number}
        )
        assert rgb_light.supported_features == LightEntityFeature.EFFECT
        assert rgb_light.supported_color_modes == {ColorMode.BRIGHTNESS}
        assert rgb_light.effect == "Preset 3"

        selectable_effects = basic + scenes
        assert len(selectable_effects) == 14
        assert rgb_light.effect_list == [entry["name"] for entry in selectable_effects]
        for entry in selectable_effects + presets:
            device.handle_server_update({REPORTED_KEY: {RGBEFFECTID_KEY: int(entry["id"])}})
            assert rgb_light.effect == entry["name"]
        device.handle_server_update({REPORTED_KEY: {RGBEFFECTID_KEY: "unknown"}})
        assert rgb_light.effect is None

        for entry in (basic[0], scenes[0]):
            with (
                patch.object(api, "schedule_call_later", return_value=Mock()) as schedule,
                patch.object(api, "_call_authenticated_api") as request,
                patch(PATCH_SEND_COMMAND) as send,
            ):
                request.side_effect = [(response, 200), ({"code": 0}, 200)]
                device.handle_server_update({REPORTED_KEY: {POWERON_KEY: False}})
                device.set_rgbic_effect(entry["name"])
                send.assert_called_once_with(device, {POWERON_KEY: True, ATMON_KEY: True})
                assert request.call_count == 0
                delay, apply = schedule.call_args.args
                assert delay == 0.6
                apply()

            payload = {
                "applyToDevice": True,
                "devicesn": device.serial_number,
                "effectType": entry["effectType"],
                "id": entry["id"],
                "name": entry["name"],
                "subEffects": [{"effectId": entry["referencedId"], "layouts": entry.get("layouts", [])}],
            }
            assert request.call_args.args == ("/api/device/rgb-effect/edit/batch", "post", [payload])
            assert rgb_light.effect is None

    def test_hpf008s_x3_remote_presets_are_read_only(self, x3_light):
        """Report physical preset selections without exposing or applying preset effects."""
        device, rgb_light = x3_light
        response = call_json.get_response_from_file("get_rgb_effect_catalog_HPF008S_X3.json")
        # Use the live catalog's names and distinct record IDs.
        presets = response["data"]["remoteEffects"]
        for slot, (preset, name) in enumerate(
            zip(presets, ("Rainbow Marquee", "Rainbow Breath", "Rainbow Cycle", "white"), strict=True),
            start=1,
        ):
            preset["referencedId"] = preset["id"]
            preset["id"] = str(2127508906555998207 + slot)
            preset["name"] = name
        # A basic effect may share the resource ID reported for an IR preset.
        basic_cycle = response["data"]["basicEffects"][2]
        basic_cycle["id"] = basic_cycle["referencedId"] = presets[2]["referencedId"]
        basic_cycle["name"] = "Cycle"
        api = self.pydreo_manager
        with patch.object(api, "_call_authenticated_api", return_value=(response, 200)):
            asyncio.run(rgb_light.async_added_to_hass())

        assert rgb_light.effect == "Rainbow Cycle"

        with (
            patch.object(api, "schedule_call_later", return_value=Mock()) as schedule,
            patch.object(api, "_call_authenticated_api") as request,
            patch(PATCH_SEND_COMMAND) as send,
        ):
            device.handle_server_update({REPORTED_KEY: {POWERON_KEY: True, ATMON_KEY: True}})
            for slot, preset in enumerate(presets, start=1):
                assert preset["name"] not in rgb_light.effect_list
                rgb_light.turn_on(effect=preset["name"])
                device.set_rgbic_effect(preset["name"])
                device.handle_server_update({REPORTED_KEY: {RGBPRESETSEL_KEY: slot}})
                device.handle_server_update({REPORTED_KEY: {RGBEFFECTID_KEY: preset["referencedId"]}})
                assert rgb_light.effect == preset["name"]

            schedule.assert_not_called()
            request.assert_not_called()
            send.assert_not_called()

        # On slot 4, an ID-only Cycle report still resolves to the basic effect.
        device.handle_server_update({REPORTED_KEY: {RGBEFFECTID_KEY: basic_cycle["id"]}})
        assert rgb_light.effect == "Cycle"
        scene = response["data"]["sceneEffects"][0]
        device.handle_server_update({REPORTED_KEY: {RGBEFFECTID_KEY: scene["id"]}})
        assert rgb_light.effect == scene["name"]

    def test_hpf008s_x3_turn_off_cancels_pending_effect(self, x3_light):
        """Turn on through the light entity, then cancel its delayed REST write."""
        device, rgb_light = x3_light
        response = call_json.get_response_from_file("get_rgb_effect_catalog_HPF008S_X3.json")
        api = self.pydreo_manager
        with patch.object(api, "_call_authenticated_api", return_value=(response, 200)):
            asyncio.run(rgb_light.async_added_to_hass())

        with (
            patch.object(api, "schedule_call_later", return_value=Mock()) as schedule,
            patch.object(api, "_call_authenticated_api") as request,
            patch(PATCH_SEND_COMMAND) as send,
        ):
            device.handle_server_update({REPORTED_KEY: {POWERON_KEY: False}})
            rgb_light.turn_on(effect="Wave")
            send.assert_called_once_with(device, {POWERON_KEY: True, ATMON_KEY: True})
            send.reset_mock()
            device.handle_server_update({REPORTED_KEY: {POWERON_KEY: True}})
            _, apply = schedule.call_args.args
            rgb_light.turn_off()
            schedule.return_value.assert_called_once()
            send.assert_called_once_with(device, {POWERON_KEY: False})
            apply()
            request.assert_not_called()

    def test_HPF015S(self):
        """Test HPF015S fan with empty controlsConf."""
        with patch(PATCH_SCHEDULE_UPDATE_HA_STATE):
            self.get_devices_file_name = "get_devices_HPF015S.json"
            self.pydreo_manager.load_devices()
            assert len(self.pydreo_manager.devices) == 1

            pydreo_fan = self.pydreo_manager.devices[0]
            ha_fan = fan.DreoFanHA(pydreo_fan)

            assert pydreo_fan.model == "DR-HPF015S"
            assert pydreo_fan.speed_range == (1, 12)
            assert pydreo_fan.horizontal_angle_range == (-75, 75)
            assert ha_fan.speed_count == 12
            assert ha_fan.percentage == 50
            assert ha_fan.preset_modes == ["normal", "natural", "sleep", "auto", "turbo", "custom"]
            assert ha_fan.preset_mode == "auto"

            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.set_preset_mode("turbo")
                mock_send_command.assert_called_once_with(pydreo_fan, {POWERON_KEY: True, WIND_MODE_KEY: 5})
            pydreo_fan.handle_server_update({REPORTED_KEY: {POWERON_KEY: True, WIND_MODE_KEY: 5}})
            assert ha_fan.is_on is True
            assert ha_fan.preset_mode == "turbo"

            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.set_percentage(100)
                mock_send_command.assert_called_once_with(pydreo_fan, {WINDLEVEL_KEY: 12})
            pydreo_fan.handle_server_update({REPORTED_KEY: {WINDLEVEL_KEY: 12}})

            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.set_preset_mode("natural")
                mock_send_command.assert_called_once_with(pydreo_fan, {WIND_MODE_KEY: 2})
            pydreo_fan.handle_server_update({REPORTED_KEY: {WIND_MODE_KEY: 2}})

    def test_HPF015S_old_rev(self):
        """Test HPF015S hardware revision with the bare SC95F8613B MCU.

        The override_fn should not fire; the vertical angle range stays at the
        conservative (0, 90) default from the device definition.
        """
        with patch(PATCH_SCHEDULE_UPDATE_HA_STATE):
            self.get_devices_file_name = "get_devices_HPF015S_2REVS.json"
            self.pydreo_manager.load_devices()
            assert len(self.pydreo_manager.devices) == 2

            pydreo_fan = self.pydreo_manager.devices[0]
            assert pydreo_fan.model == "DR-HPF015S"
            assert pydreo_fan.vertical_angle_range == (0, 90)

    def test_HPF015S_new_rev(self):
        """Test HPF015S new hardware revision (SC95F8613B/GL MCU, Matter-capable).

        The override_fn should widen the vertical angle range to (-10, 90) since this
        revision can physically tilt below horizontal; product page confirms 100° range
        (-10° to 90°).
        """
        with patch(PATCH_SCHEDULE_UPDATE_HA_STATE):
            self.get_devices_file_name = "get_devices_HPF015S_2REVS.json"
            self.pydreo_manager.load_devices()
            assert len(self.pydreo_manager.devices) == 2

            pydreo_fan = self.pydreo_manager.devices[1]
            assert pydreo_fan.model == "DR-HPF015S"
            assert pydreo_fan.vertical_angle_range == (-10, 90)

    def test_HPF017S(self):
        """Test HPF017S fan uses fanon for on/off commands."""
        with patch(PATCH_SCHEDULE_UPDATE_HA_STATE):
            self.get_devices_file_name = "get_devices_HPF017S.json"
            self.pydreo_manager.load_devices()
            assert len(self.pydreo_manager.devices) == 1

            pydreo_fan = self.pydreo_manager.devices[0]
            ha_fan = fan.DreoFanHA(pydreo_fan)

            assert pydreo_fan.model == "DR-HPF017S"
            assert pydreo_fan.speed_range == (1, 12)
            assert ha_fan.speed_count == 12
            assert ha_fan.preset_modes == ["normal", "auto", "sleep", "natural", "turbo", "custom"]
            assert ha_fan.preset_mode == "natural"
            assert ha_fan.is_on is True

            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.turn_off()
                mock_send_command.assert_called_once_with(pydreo_fan, {FANON_KEY: False})
            pydreo_fan.handle_server_update({REPORTED_KEY: {FANON_KEY: False}})
            assert ha_fan.is_on is False

            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.turn_on()
                mock_send_command.assert_called_once_with(pydreo_fan, {FANON_KEY: True})
            pydreo_fan.handle_server_update({REPORTED_KEY: {FANON_KEY: True}})
            assert ha_fan.is_on is True

    def test_HAF003S_newer_firmware(self):
        """Test HAF003S fan with newer firmware (Device 1 - with cruiseconf/fixedconf)."""
        with patch(PATCH_SCHEDULE_UPDATE_HA_STATE):
            self.get_devices_file_name = "get_devices_HAF003S.json"
            self.pydreo_manager.load_devices()
            assert len(self.pydreo_manager.devices) == 2

            # Device 1 is the newer firmware
            pydreo_fan = self.pydreo_manager.devices[0]
            assert pydreo_fan.model == "DR-HAF003S"
            assert pydreo_fan.speed_range == (1, 8)
            assert pydreo_fan.horizontal_angle_range == (-60, 60)
            assert pydreo_fan.vertical_angle_range == (-15, 90)

            # Verify it has cruise_conf and fixed_conf
            assert pydreo_fan._cruise_conf is not None
            assert pydreo_fan._fixed_conf is not None
            assert pydreo_fan._horizontal_oscillation_angle is None
            assert pydreo_fan._vertical_oscillation_angle is None

            # Check that the cruise mode entities are available
            numbers = number.get_entries([pydreo_fan])
            number_names = [n.entity_description.key for n in numbers]
            assert "Horizontal Angle" in number_names
            assert "Vertical Angle" in number_names
            assert "Horizontal Oscillation Angle Left" in number_names
            assert "Horizontal Oscillation Angle Right" in number_names
            assert "Vertical Oscillation Angle Top" in number_names
            assert "Vertical Oscillation Angle Bottom" in number_names

            # Should NOT have the single oscillation angle entities (those are for older firmware)
            assert "Horizontal Oscillation Angle" not in number_names
            assert "Vertical Oscillation Angle" not in number_names

    def test_HAF003S_older_firmware(self):
        """Test HAF003S fan with older firmware (Device 2 - with hoscon/voscon)."""
        with patch(PATCH_SCHEDULE_UPDATE_HA_STATE):
            self.get_devices_file_name = "get_devices_HAF003S.json"
            self.pydreo_manager.load_devices()
            assert len(self.pydreo_manager.devices) == 2

            # Device 2 is the older firmware
            pydreo_fan = self.pydreo_manager.devices[1]
            assert pydreo_fan.model == "DR-HAF003S"
            assert pydreo_fan.speed_range == (1, 8)
            assert pydreo_fan.horizontal_angle_range == (-60, 60)
            assert pydreo_fan.vertical_angle_range == (-15, 90)

            # Verify it does NOT have cruise_conf or fixed_conf
            assert pydreo_fan._cruise_conf is None
            assert pydreo_fan._fixed_conf is None

            # But it DOES have horizontal/vertical oscillation angles
            assert pydreo_fan._horizontal_oscillation_angle is not None
            assert pydreo_fan._vertical_oscillation_angle is not None

            # Check that the single oscillation angle entities are available
            numbers = number.get_entries([pydreo_fan])
            number_names = [n.entity_description.key for n in numbers]
            assert "Horizontal Oscillation Angle" in number_names
            assert "Vertical Oscillation Angle" in number_names

            # Should NOT have cruise mode entities (those require cruise_conf)
            assert "Horizontal Angle" not in number_names
            assert "Vertical Angle" not in number_names
            assert "Horizontal Oscillation Angle Left" not in number_names
            assert "Horizontal Oscillation Angle Right" not in number_names
            assert "Vertical Oscillation Angle Top" not in number_names
            assert "Vertical Oscillation Angle Bottom" not in number_names

            # Test setting the oscillation angle
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                pydreo_fan.horizontal_oscillation_angle = 30
                mock_send_command.assert_called_once_with(pydreo_fan, {HORIZONTAL_OSCILLATION_ANGLE_KEY: 30})
            pydreo_fan.handle_server_update({REPORTED_KEY: {HORIZONTAL_OSCILLATION_ANGLE_KEY: 30}})

            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                pydreo_fan.vertical_oscillation_angle = 45
                mock_send_command.assert_called_once_with(pydreo_fan, {VERTICAL_OSCILLATION_ANGLE_KEY: 45})
            pydreo_fan.handle_server_update({REPORTED_KEY: {VERTICAL_OSCILLATION_ANGLE_KEY: 45}})

            # Nudge buttons for older firmware movement controls
            pydreo_fan.handle_server_update({REPORTED_KEY: {HORIZONTAL_OSCILLATION_ADJ_KEY: 0}})
            buttons = button.get_entries([pydreo_fan])
            button_names = [b.entity_description.key for b in buttons]
            assert "Pan Left" in button_names
            assert "Pan Right" in button_names
            assert "Tilt Up" in button_names
            assert "Tilt Down" in button_names

            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                self.get_entity_by_key(buttons, "Pan Left").press()
                mock_send_command.assert_called_once_with(pydreo_fan, {HORIZONTAL_OSCILLATION_ADJ_KEY: -5})

            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                self.get_entity_by_key(buttons, "Pan Right").press()
                mock_send_command.assert_called_once_with(pydreo_fan, {HORIZONTAL_OSCILLATION_ADJ_KEY: 5})

            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                self.get_entity_by_key(buttons, "Tilt Up").press()
                mock_send_command.assert_called_once_with(pydreo_fan, {VERTICAL_OSCILLATION_ADJ_KEY: 5})

            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                self.get_entity_by_key(buttons, "Tilt Down").press()
                mock_send_command.assert_called_once_with(pydreo_fan, {VERTICAL_OSCILLATION_ADJ_KEY: -5})

    def test_HPF020S(self):
        """Test HPF020S fan (Costco 350S pedestal fan)."""
        with patch(PATCH_SCHEDULE_UPDATE_HA_STATE):
            self.get_devices_file_name = "get_devices_HPF020S.json"
            self.pydreo_manager.load_devices()
            assert len(self.pydreo_manager.devices) == 1

            pydreo_fan = self.pydreo_manager.devices[0]
            ha_fan = fan.DreoFanHA(pydreo_fan)
            assert ha_fan.is_on is False
            assert ha_fan.speed_count == 9
            assert ha_fan.supported_features & FanEntityFeature.OSCILLATE
            assert ha_fan.supported_features & FanEntityFeature.PRESET_MODE
            assert ha_fan.unique_id is not None
            assert pydreo_fan.model == "DR-HPF020S"
            assert pydreo_fan.speed_range == (1, 9)

            # Verify preset modes (normal=1, natural=2, sleep=3, auto=4, turbo=5, custom=6)
            assert pydreo_fan.preset_modes == ["normal", "natural", "sleep", "auto", "turbo", "custom"]
            assert ha_fan.preset_modes == ["normal", "natural", "sleep", "auto", "turbo", "custom"]

            # Test power on/off
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.turn_on()
                mock_send_command.assert_called_once_with(pydreo_fan, {POWERON_KEY: True})
            pydreo_fan.handle_server_update({REPORTED_KEY: {POWERON_KEY: True}})

            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.turn_off()
                mock_send_command.assert_called_once_with(pydreo_fan, {POWERON_KEY: False})
            pydreo_fan.handle_server_update({REPORTED_KEY: {POWERON_KEY: False}})

            # Test oscillation (HPF020S uses oscmode)
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.oscillate(True)
                mock_send_command.assert_called_once_with(pydreo_fan, {OSCMODE_KEY: 1})
            pydreo_fan.handle_server_update({REPORTED_KEY: {OSCMODE_KEY: 1}})

            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.oscillate(False)
                mock_send_command.assert_called_once_with(pydreo_fan, {OSCMODE_KEY: 0})
            pydreo_fan.handle_server_update({REPORTED_KEY: {OSCMODE_KEY: 0}})

            # Test speed range (1-9)
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.set_percentage(100)  # Speed 9 (max)
                # Fan is off, so this triggers power on + speed
                assert mock_send_command.call_count == 2
                calls = [call[0][1] for call in mock_send_command.call_args_list]
                assert {POWERON_KEY: True} in calls
                assert {WINDLEVEL_KEY: 9} in calls
            pydreo_fan.handle_server_update({REPORTED_KEY: {POWERON_KEY: True, WINDLEVEL_KEY: 9}})

            # Test preset modes. Exact values matter here: HPF020S returns an empty
            # controlsConf, so the mapping is hardcoded and a swap is invisible
            # without asserting the command value (issue #920).
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.set_preset_mode("natural")
                mock_send_command.assert_called_once_with(pydreo_fan, {WIND_MODE_KEY: 2})
            pydreo_fan.handle_server_update({REPORTED_KEY: {WIND_MODE_KEY: 2}})
            assert ha_fan.preset_mode == "natural"

            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.set_preset_mode("sleep")
                mock_send_command.assert_called_once_with(pydreo_fan, {WIND_MODE_KEY: 3})
            pydreo_fan.handle_server_update({REPORTED_KEY: {WIND_MODE_KEY: 3}})
            assert ha_fan.preset_mode == "sleep"

            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.set_preset_mode("auto")
                mock_send_command.assert_called_once_with(pydreo_fan, {WIND_MODE_KEY: 4})
            pydreo_fan.handle_server_update({REPORTED_KEY: {WIND_MODE_KEY: 4}})
            assert ha_fan.preset_mode == "auto"

            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.set_preset_mode("turbo")
                mock_send_command.assert_called_once_with(pydreo_fan, {WIND_MODE_KEY: 5})
            pydreo_fan.handle_server_update({REPORTED_KEY: {WIND_MODE_KEY: 5}})
            assert ha_fan.preset_mode == "turbo"

            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.set_preset_mode("custom")
                mock_send_command.assert_called_once_with(pydreo_fan, {WIND_MODE_KEY: 6})
            pydreo_fan.handle_server_update({REPORTED_KEY: {WIND_MODE_KEY: 6}})
            assert ha_fan.preset_mode == "custom"

            # Test cruise_conf angles
            assert pydreo_fan.vertical_osc_angle_top == 30
            assert pydreo_fan.horizontal_osc_angle_right == 15
            assert pydreo_fan.vertical_osc_angle_bottom == 0
            assert pydreo_fan.horizontal_osc_angle_left == -15

            # Check entities
            switches = switch.get_entries([pydreo_fan])
            self.verify_expected_entities(switches, ["Child Lock", "Display Light", "Horizontally Oscillating", "Panel Sound", "Vertically Oscillating"])

    def test_HPF002S(self):
        """Test HPF002S fan."""
        with patch(PATCH_SCHEDULE_UPDATE_HA_STATE):
            self.get_devices_file_name = "get_devices_HPF002S.json"
            self.pydreo_manager.load_devices()
            assert len(self.pydreo_manager.devices) == 1

            pydreo_fan = self.pydreo_manager.devices[0]
            ha_fan = fan.DreoFanHA(pydreo_fan)
            assert ha_fan.is_on is False
            assert ha_fan.speed_count == 8
            assert ha_fan.supported_features & FanEntityFeature.PRESET_MODE
            assert pydreo_fan.model == "DR-HPF002S"
            assert pydreo_fan.speed_range == (1, 8)

            # Verify preset modes (auto-detected from controlsConf)
            assert pydreo_fan.preset_modes == ["normal", "natural", "sleep", "auto", "turbo", "custom"]
            assert pydreo_fan.preset_mode == "sleep"  # Initial mode is 3
            assert ha_fan.preset_modes == ["normal", "natural", "sleep", "auto", "turbo", "custom"]
            assert ha_fan.preset_mode == "sleep"

            # Verify temperature sensor
            assert pydreo_fan.temperature is not None
            assert isinstance(pydreo_fan.temperature, (int, float))

            # Test power commands
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.turn_on()
                mock_send_command.assert_called_once_with(pydreo_fan, {POWERON_KEY: True})
            pydreo_fan.handle_server_update({REPORTED_KEY: {POWERON_KEY: True}})

            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.turn_off()
                mock_send_command.assert_called_once_with(pydreo_fan, {POWERON_KEY: False})
            pydreo_fan.handle_server_update({REPORTED_KEY: {POWERON_KEY: False}})

            # Test oscillation (HPF002S uses oscmode, initial state is 1/on)
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.oscillate(False)
                mock_send_command.assert_called_once_with(pydreo_fan, {OSCMODE_KEY: 0})
            pydreo_fan.handle_server_update({REPORTED_KEY: {OSCMODE_KEY: 0}})

            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.oscillate(True)
                mock_send_command.assert_called_once_with(pydreo_fan, {OSCMODE_KEY: 1})
            pydreo_fan.handle_server_update({REPORTED_KEY: {OSCMODE_KEY: 1}})

            # Test preset modes (device is off after turn_off, set_preset_mode atomically powers on)
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.set_preset_mode("turbo")
                mock_send_command.assert_called_once_with(pydreo_fan, {POWERON_KEY: True, WIND_MODE_KEY: 5})
            pydreo_fan.handle_server_update({REPORTED_KEY: {POWERON_KEY: True, WIND_MODE_KEY: 5}})

            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.set_preset_mode("custom")
                mock_send_command.assert_called_once_with(pydreo_fan, {WIND_MODE_KEY: 6})
            pydreo_fan.handle_server_update({REPORTED_KEY: {WIND_MODE_KEY: 6}})

            # Verify 3D angle preset select
            selects = select.get_entries([pydreo_fan])
            self.verify_expected_entities(selects, ["3D Angle Preset"])
            angle_preset_select = selects[0]
            assert angle_preset_select.current_option == "0,0"

            pydreo_fan.handle_server_update({REPORTED_KEY: {FIXEDCONF_KEY: "-15,-5"}})
            assert "-15,-5" in angle_preset_select.options
            assert angle_preset_select.current_option == "-15,-5"

            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                angle_preset_select.select_option("0,0")
                mock_send_command.assert_called_once_with(pydreo_fan, {FIXEDCONF_KEY: "0,0"})

            # Check entities
            switches = switch.get_entries([pydreo_fan])
            self.verify_expected_entities(switches, ["Child Lock", "Display Light", "Horizontally Oscillating", "Panel Sound", "Vertically Oscillating"])

    def test_HPF005S(self):
        """Test HPF005S fan with hangleadj support and full preset mode coverage."""
        with patch(PATCH_SCHEDULE_UPDATE_HA_STATE):
            self.get_devices_file_name = "get_devices_HPF005S.json"
            self.pydreo_manager.load_devices()
            assert len(self.pydreo_manager.devices) == 1

            pydreo_fan = self.pydreo_manager.devices[0]
            ha_fan = fan.DreoFanHA(pydreo_fan)
            assert ha_fan.is_on is True
            assert ha_fan.speed_count == 10
            assert pydreo_fan.model == "DR-HPF005S"
            assert pydreo_fan.speed_range == (1, 10)
            assert pydreo_fan.horizontal_angle_range == (-60, 60)

            # Verify preset modes include turbo and custom
            assert pydreo_fan.preset_modes == ["normal", "natural", "sleep", "auto", "turbo", "custom"]
            assert ha_fan.supported_features & FanEntityFeature.PRESET_MODE
            assert ha_fan.preset_modes == ["normal", "natural", "sleep", "auto", "turbo", "custom"]

            # Verify it has hangleadj
            assert pydreo_fan._horizontal_angle_adj is not None
            assert pydreo_fan._horizontal_angle_adj == -36

            # Verify it does NOT have cruise_conf or fixed_conf (uses hangleadj instead)
            assert pydreo_fan._cruise_conf is None
            assert pydreo_fan._fixed_conf is None

            # Check that the horizontal angle entity is available
            numbers = number.get_entries([pydreo_fan])
            number_names = [n.entity_description.key for n in numbers]
            assert "Horizontal Angle" in number_names

            # Get the horizontal angle number entity
            horizontal_angle_number = next((n for n in numbers if n.entity_description.key == "Horizontal Angle"), None)
            assert horizontal_angle_number is not None

            # Verify the range matches the device definition
            assert horizontal_angle_number._attr_native_min_value == -60
            assert horizontal_angle_number._attr_native_max_value == 60

            # Verify the current value
            assert horizontal_angle_number.native_value == -36

            # Test setting the horizontal angle
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                pydreo_fan.horizontal_angle = 45
                mock_send_command.assert_called_once_with(pydreo_fan, {HORIZONTAL_ANGLE_ADJ_KEY: 45})
            pydreo_fan.handle_server_update({REPORTED_KEY: {HORIZONTAL_ANGLE_ADJ_KEY: 45}})

            # Should NOT have cruise mode entities (those require cruise_conf)
            assert "Horizontal Oscillation Angle Left" not in number_names
            assert "Horizontal Oscillation Angle Right" not in number_names
            assert "Vertical Oscillation Angle Top" not in number_names
            assert "Vertical Oscillation Angle Bottom" not in number_names

            # Should NOT have old firmware entities (those require hoscangle/voscangle values)
            assert "Horizontal Oscillation Angle" not in number_names
            assert "Vertical Oscillation Angle" not in number_names

            # Test preset mode commands (normal, natural, sleep, auto, turbo, custom)
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.set_preset_mode("natural")
                mock_send_command.assert_called_once_with(pydreo_fan, {WIND_MODE_KEY: 2})
            pydreo_fan.handle_server_update({REPORTED_KEY: {WIND_MODE_KEY: 2}})

            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.set_preset_mode("sleep")
                mock_send_command.assert_called_once_with(pydreo_fan, {WIND_MODE_KEY: 3})
            pydreo_fan.handle_server_update({REPORTED_KEY: {WIND_MODE_KEY: 3}})

            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.set_preset_mode("auto")
                mock_send_command.assert_called_once_with(pydreo_fan, {WIND_MODE_KEY: 4})
            pydreo_fan.handle_server_update({REPORTED_KEY: {WIND_MODE_KEY: 4}})

            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.set_preset_mode("turbo")
                mock_send_command.assert_called_once_with(pydreo_fan, {WIND_MODE_KEY: 5})
            pydreo_fan.handle_server_update({REPORTED_KEY: {WIND_MODE_KEY: 5}})
            assert ha_fan.preset_mode == "turbo"

            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.set_preset_mode("custom")
                mock_send_command.assert_called_once_with(pydreo_fan, {WIND_MODE_KEY: 6})
            pydreo_fan.handle_server_update({REPORTED_KEY: {WIND_MODE_KEY: 6}})
            assert ha_fan.preset_mode == "custom"

            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.set_preset_mode("normal")
                mock_send_command.assert_called_once_with(pydreo_fan, {WIND_MODE_KEY: 1})
            pydreo_fan.handle_server_update({REPORTED_KEY: {WIND_MODE_KEY: 1}})
            assert ha_fan.preset_mode == "normal"

    def test_HPF025S(self):
        """Load HPF025S tall air circulator fan and test HA entity."""
        with patch(PATCH_SCHEDULE_UPDATE_HA_STATE):
            self.get_devices_file_name = "get_devices_HPF025S.json"
            self.pydreo_manager.load_devices()
            assert len(self.pydreo_manager.devices) == 1

            pydreo_fan = self.pydreo_manager.devices[0]
            assert pydreo_fan.model == "DR-HPF025S"
            assert pydreo_fan.speed_range == (1, 9)
            assert pydreo_fan.preset_modes == ["normal", "auto", "sleep", "natural", "turbo"]

            ha_fan = fan.DreoFanHA(pydreo_fan)
            assert ha_fan.is_on is True
            assert ha_fan.speed_count == 9
            assert ha_fan.unique_id is not None
            assert ha_fan.name is not None
            assert ha_fan.preset_modes == ["normal", "auto", "sleep", "natural", "turbo"]

            # Test turn on/off
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.turn_off()
                mock_send_command.assert_called_once_with(pydreo_fan, {POWERON_KEY: False})
            pydreo_fan.handle_server_update({REPORTED_KEY: {POWERON_KEY: False}})

            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.turn_on()
                mock_send_command.assert_called_once_with(pydreo_fan, {POWERON_KEY: True})
            pydreo_fan.handle_server_update({REPORTED_KEY: {POWERON_KEY: True}})

            # Test speed
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.set_percentage(100)
                mock_send_command.assert_called_once_with(pydreo_fan, {WINDLEVEL_KEY: 9})
            pydreo_fan.handle_server_update({REPORTED_KEY: {WINDLEVEL_KEY: 9}})

            # Test preset modes (HPF025S uses WIND_MODE_KEY)
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.set_preset_mode("auto")
                mock_send_command.assert_called_once_with(pydreo_fan, {WIND_MODE_KEY: 2})
            pydreo_fan.handle_server_update({REPORTED_KEY: {WIND_MODE_KEY: 2}})

            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.set_preset_mode("turbo")
                mock_send_command.assert_called_once_with(pydreo_fan, {WIND_MODE_KEY: 5})
            pydreo_fan.handle_server_update({REPORTED_KEY: {WIND_MODE_KEY: 5}})

            # Test entity inventory
            switches = switch.get_entries([pydreo_fan])
            self.verify_expected_entities(switches, ["Child Lock", "Display Light", "Horizontally Oscillating", "Panel Sound", "Vertically Oscillating"])
            numbers = number.get_entries([pydreo_fan])
            self.verify_expected_entities(numbers, ["Horizontal Angle"])

            pydreo_fan.handle_server_update({REPORTED_KEY: {FIXEDCONF_KEY: "-30,0", CRUISECONF_KEY: "60,30,-30,-30"}})
            numbers = number.get_entries([pydreo_fan])
            self.verify_expected_entities(
                numbers,
                [
                    "Horizontal Angle",
                    "Horizontal Oscillation Angle Left",
                    "Horizontal Oscillation Angle Right",
                    "Vertical Angle",
                    "Vertical Oscillation Angle Top",
                    "Vertical Oscillation Angle Bottom",
                ],
            )

            vertical_angle_number = next(n for n in numbers if n.entity_description.key == "Vertical Angle")
            assert vertical_angle_number._attr_native_min_value == -30
            assert vertical_angle_number._attr_native_max_value == 90

            vertical_bottom_number = next(n for n in numbers if n.entity_description.key == "Vertical Oscillation Angle Bottom")
            assert vertical_bottom_number._attr_native_min_value == -30
            assert vertical_bottom_number._attr_native_max_value == 90

            vertical_top_number = next(n for n in numbers if n.entity_description.key == "Vertical Oscillation Angle Top")
            assert vertical_top_number._attr_native_min_value == -30
            assert vertical_top_number._attr_native_max_value == 90

    def test_HPF004S(self):
        """Test HPF004S TurboPoly 704S air circulator fan and HA entity."""
        with patch(PATCH_SCHEDULE_UPDATE_HA_STATE):
            self.get_devices_file_name = "get_devices_HPF004S.json"
            self.pydreo_manager.load_devices()
            assert len(self.pydreo_manager.devices) == 1

            pydreo_fan = self.pydreo_manager.devices[0]
            assert pydreo_fan.model == "DR-HPF004S"
            assert pydreo_fan.speed_range == (1, 9)
            assert pydreo_fan.preset_modes == ["normal", "natural", "sleep", "auto", "turbo", "custom"]

            ha_fan = fan.DreoFanHA(pydreo_fan)
            assert ha_fan.is_on is False
            assert ha_fan.speed_count == 9
            assert ha_fan.unique_id is not None
            assert ha_fan.name is not None
            assert ha_fan.supported_features & FanEntityFeature.PRESET_MODE
            assert ha_fan.preset_modes == ["normal", "natural", "sleep", "auto", "turbo", "custom"]

            # Test turn on/off
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.turn_on()
                mock_send_command.assert_called_once_with(pydreo_fan, {POWERON_KEY: True})
            pydreo_fan.handle_server_update({REPORTED_KEY: {POWERON_KEY: True}})

            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.turn_off()
                mock_send_command.assert_called_once_with(pydreo_fan, {POWERON_KEY: False})
            pydreo_fan.handle_server_update({REPORTED_KEY: {POWERON_KEY: False}})

            # Test speed
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.set_percentage(100)
                # Fan is off, so this triggers power on + speed
                assert mock_send_command.call_count == 2
                calls = [call[0][1] for call in mock_send_command.call_args_list]
                assert {POWERON_KEY: True} in calls
                assert {WINDLEVEL_KEY: 9} in calls
            pydreo_fan.handle_server_update({REPORTED_KEY: {POWERON_KEY: True, WINDLEVEL_KEY: 9}})

            # Test preset modes
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.set_preset_mode("natural")
                mock_send_command.assert_called_once_with(pydreo_fan, {WIND_MODE_KEY: 2})
            pydreo_fan.handle_server_update({REPORTED_KEY: {WIND_MODE_KEY: 2}})

            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.set_preset_mode("sleep")
                mock_send_command.assert_called_once_with(pydreo_fan, {WIND_MODE_KEY: 3})
            pydreo_fan.handle_server_update({REPORTED_KEY: {WIND_MODE_KEY: 3}})

            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.set_preset_mode("auto")
                mock_send_command.assert_called_once_with(pydreo_fan, {WIND_MODE_KEY: 4})
            pydreo_fan.handle_server_update({REPORTED_KEY: {WIND_MODE_KEY: 4}})

            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.set_preset_mode("turbo")
                mock_send_command.assert_called_once_with(pydreo_fan, {WIND_MODE_KEY: 5})
            pydreo_fan.handle_server_update({REPORTED_KEY: {WIND_MODE_KEY: 5}})

            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.set_preset_mode("custom")
                mock_send_command.assert_called_once_with(pydreo_fan, {WIND_MODE_KEY: 6})
            pydreo_fan.handle_server_update({REPORTED_KEY: {WIND_MODE_KEY: 6}})

            # Test entity inventory
            switches = switch.get_entries([pydreo_fan])
            self.verify_expected_entities(switches, ["Adaptive Brightness", "Child Lock", "Display Light", "Horizontally Oscillating", "Panel Sound", "Vertically Oscillating"])
            numbers = number.get_entries([pydreo_fan])
            self.verify_expected_entities(
                numbers,
                [
                    "Horizontal Angle",
                    "Horizontal Oscillation Angle Left",
                    "Horizontal Oscillation Angle Right",
                    "Timer Off",
                    "Timer On",
                    "Vertical Angle",
                    "Vertical Oscillation Angle Bottom",
                    "Vertical Oscillation Angle Top",
                ],
            )
