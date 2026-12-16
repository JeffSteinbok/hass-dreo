"""Integration Tests for Dreo Ceiling Fans"""

import json
import logging
from pathlib import Path
from unittest.mock import MagicMock, patch
import pytest
from custom_components.dreo import binary_sensor
from custom_components.dreo import climate
from custom_components.dreo import dreoheater
from custom_components.dreo import light
from custom_components.dreo import sensor
from custom_components.dreo import number
from custom_components.dreo import switch
from custom_components.dreo import select

from homeassistant.components.climate import ATTR_TEMPERATURE, PRESET_ECO, PRESET_NONE, SWING_OFF, ClimateEntityFeature, HVACMode
from homeassistant.components.light import ATTR_BRIGHTNESS, ATTR_RGB_COLOR, ColorMode
from homeassistant.components.binary_sensor import BinarySensorDeviceClass
from homeassistant.components.sensor import SensorDeviceClass
from homeassistant.const import EntityCategory, UnitOfTemperature

from custom_components.dreo.pydreo.pydreoheater import FAULT_CODE_KEY
from . import call_json
from .imports import *
from .integrationtestbase import PATCH_SEND_COMMAND, IntegrationTestBase

PATCH_BASE_PATH = "homeassistant.helpers.entity.Entity"
PATCH_SCHEDULE_UPDATE_HA_STATE = f"{PATCH_BASE_PATH}.schedule_update_ha_state"

logger = logging.getLogger(__name__)
logger.setLevel(logging.DEBUG)


class TestDreoHeater(IntegrationTestBase):
    """Test Dreo Heaters and PyDreo together."""

    @staticmethod
    def _assert_thermostat_mode_metadata(heater_ha):
        integration_dir = Path(dreoheater.__file__).parent
        for path in (integration_dir / "icons.json", integration_dir / "translations" / "en.json"):
            metadata = json.loads(path.read_text(encoding="utf-8"))
            attributes = metadata["entity"]["climate"][heater_ha.translation_key]["state_attributes"]
            assert (set(heater_ha.preset_modes) | {heater_ha.preset_mode}) <= attributes["preset_mode"]["state"].keys()
            assert (set(heater_ha.swing_modes) | {heater_ha.swing_mode}) <= attributes["swing_mode"]["state"].keys()
            if path.name == "icons.json":
                swing_icons = attributes["swing_mode"]["state"]
                assert swing_icons["30"] != swing_icons["60"]

    def test_HSH009S(self):
        """Load heater and test sending commands."""
        with patch(PATCH_SCHEDULE_UPDATE_HA_STATE):
            self.get_devices_file_name = "get_devices_HSH009S.json"
            self.pydreo_manager.load_devices()
            assert len(self.pydreo_manager.devices) == 1

            pydreo_heater: PyDreoHeater = self.pydreo_manager.devices[0]
            assert pydreo_heater.type == "Heater"
            assert pydreo_heater.model == "DR-HSH009S"

            heater_ha = dreoheater.DreoHeaterHA(pydreo_heater)
            assert heater_ha.hvac_mode == HVACMode.HEAT
            assert heater_ha.preset_mode == "h3"
            assert heater_ha.unique_id is not None
            assert heater_ha.translation_key == "heater"
            assert heater_ha.is_on is True
            assert heater_ha.fan_modes is None
            assert not heater_ha.supported_features & ClimateEntityFeature.FAN_MODE

            self._assert_thermostat_mode_metadata(heater_ha)

            # Test temperature reading
            if heater_ha.native_current_temperature is not None:
                assert isinstance(heater_ha.native_current_temperature, (int, float))

            numbers = number.get_entries([pydreo_heater])
            self.verify_expected_entities(numbers, ["Timer On", "Timer Off"])
            timer_on_number = self.get_entity_by_key(numbers, "Timer On")
            timer_off_number = self.get_entity_by_key(numbers, "Timer Off")
            assert timer_on_number.native_value == 0
            assert timer_off_number.native_value == 0

            with patch("custom_components.dreo.pydreo.pydreobasedevice.time.time", return_value=1793141533.7), patch(PATCH_SEND_COMMAND) as mock_send_command:
                timer_off_number.set_native_value(90)
                mock_send_command.assert_called_once_with(pydreo_heater, {TIMEROFF_KEY: {"ts": 1793141533, "du": 90}})
            pydreo_heater.handle_server_update_base({REPORTED_KEY: {TIMEROFF_KEY: {"du": 90, "ts": 1793141533}}})
            assert timer_off_number.native_value == 90

            with patch("custom_components.dreo.pydreo.pydreobasedevice.time.time", return_value=1793141600.2), patch(PATCH_SEND_COMMAND) as mock_send_command:
                timer_on_number.set_native_value(30)
                mock_send_command.assert_called_once_with(pydreo_heater, {TIMERON_KEY: {"ts": 1793141600, "du": 30}})
            pydreo_heater.handle_server_update_base({REPORTED_KEY: {TIMERON_KEY: {"du": 30, "ts": 1793141600}}})
            assert timer_on_number.native_value == 30

            sensors = sensor.get_entries([pydreo_heater])
            self.verify_expected_entities(sensors, ["Fault"])

            switches = switch.get_entries([pydreo_heater])
            # Display Light reads/writes ledkepton: the fixture has no lighton (#964).
            self.verify_expected_entities(switches, ["Child Lock", "Display Light", "PTC", "Panel Sound", "Window Detection"])
            display_switch = self.get_entity_by_key(switches, "Display Light")
            assert display_switch.is_on is True
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                display_switch.turn_off()
                mock_send_command.assert_called_once_with(pydreo_heater, {LEDKEPTON_KEY: False})
            pydreo_heater.handle_server_update({REPORTED_KEY: {LEDKEPTON_KEY: False}})
            assert display_switch.is_on is False

            # Test HVAC mode changes
            # Device is already ON and in HEAT mode. Setting HEAT again should
            # still send the poweron command (fixes stale state after power cycle)
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                heater_ha.set_hvac_mode(HVACMode.HEAT)
                mock_send_command.assert_any_call(pydreo_heater, {POWERON_KEY: True})

            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                heater_ha.set_hvac_mode(HVACMode.OFF)
                mock_send_command.assert_any_call(pydreo_heater, {POWERON_KEY: False})

            pydreo_heater.handle_server_update({REPORTED_KEY: {MODE_KEY: "eco"}})
            assert heater_ha.hvac_mode == HVACMode.HEAT

            # Test preset modes (H1, H2, H3)
            assert "h1" in heater_ha.preset_modes
            assert "h2" in heater_ha.preset_modes
            assert "h3" in heater_ha.preset_modes

            # Test setting H1 preset
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                heater_ha.set_preset_mode("h1")
                mock_send_command.assert_any_call(pydreo_heater, {HTALEVEL_KEY: 1})
                mock_send_command.assert_any_call(pydreo_heater, {MODE_KEY: "hotair"})
            pydreo_heater.handle_server_update({REPORTED_KEY: {HTALEVEL_KEY: 1}})
            pydreo_heater.handle_server_update({REPORTED_KEY: {MODE_KEY: "hotair"}})

            # Test setting H2 preset
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                heater_ha.set_preset_mode("h2")
                mock_send_command.assert_any_call(pydreo_heater, {HTALEVEL_KEY: 2})
            pydreo_heater.handle_server_update({REPORTED_KEY: {HTALEVEL_KEY: 2}})

            # Test setting H3 preset
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                heater_ha.set_preset_mode("h3")
                mock_send_command.assert_any_call(pydreo_heater, {HTALEVEL_KEY: 3})

            pydreo_heater.handle_server_update({REPORTED_KEY: {HTALEVEL_KEY: 3}})

    def test_HSH003S(self):
        """Load heater and test sending commands."""
        with patch(PATCH_SCHEDULE_UPDATE_HA_STATE):
            self.get_devices_file_name = "get_devices_HSH003S.json"
            self.pydreo_manager.load_devices()
            assert len(self.pydreo_manager.devices) == 1

            pydreo_heater: PyDreoHeater = self.pydreo_manager.devices[0]
            assert pydreo_heater.type == "Heater"
            assert pydreo_heater.model == "DR-HSH003S"
            assert pydreo_heater.poweron is True

            heater_ha = dreoheater.DreoHeaterHA(pydreo_heater)
            assert heater_ha.hvac_mode == HVACMode.HEAT
            assert heater_ha.unique_id is not None

            # Verify ecolevel range uses the correct 41-95°F range (not the old 41-85°F)
            assert heater_ha.max_temp == 95
            assert heater_ha.min_temp == 41

            numbers = number.get_entries([pydreo_heater])
            self.verify_expected_entities(numbers, ["Timer On", "Timer Off"])

            sensors = sensor.get_entries([pydreo_heater])
            self.verify_expected_entities(sensors, ["Fault"])

            # Test multiple HVAC mode changes
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                heater_ha.set_hvac_mode(HVACMode.FAN_ONLY)
                mock_send_command.assert_any_call(pydreo_heater, {MODE_KEY: "coolair"})

            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                heater_ha.set_hvac_mode(HVACMode.OFF)
                mock_send_command.assert_any_call(pydreo_heater, {POWERON_KEY: False})
                # Turning off must NOT send a mode="off" command - "off" is not a real
                # device mode and causes state sync problems when powering back on.
                for call_args in mock_send_command.call_args_list:
                    params = call_args[0][1]
                    assert not (MODE_KEY in params and params[MODE_KEY] == "off"), (
                        "set_hvac_mode(OFF) must not send {mode: 'off'} to the device"
                    )

            # Simulate server ACK: only poweron=false, no mode (common real-world pattern).
            # hvac_mode must be OFF.
            pydreo_heater.handle_server_update({REPORTED_KEY: {POWERON_KEY: False}})
            assert heater_ha.hvac_mode == HVACMode.OFF

            # Simulate server turning the device back on with only poweron=true and no mode.
            # This is the key automation bug scenario: if the ACK for the turn-on command
            # doesn't include the mode, hvac_mode must still correctly show HEAT (not OFF).
            pydreo_heater.handle_server_update({REPORTED_KEY: {POWERON_KEY: True}})
            assert heater_ha.hvac_mode == HVACMode.HEAT, (
                "hvac_mode must be HEAT when device is on, even if the WebSocket "
                "power-on update does not include the mode"
            )

            # Simulate server sending an empty mode string (happens when heater is off).
            # The last known active mode must be preserved.
            pydreo_heater.handle_server_update({REPORTED_KEY: {POWERON_KEY: False}})
            pydreo_heater.handle_server_update({REPORTED_KEY: {MODE_KEY: ""}})
            assert heater_ha.hvac_mode == HVACMode.OFF
            # Powering back on - hvac_mode must still be HEAT (not OFF).
            pydreo_heater.handle_server_update({REPORTED_KEY: {POWERON_KEY: True}})
            assert heater_ha.hvac_mode == HVACMode.HEAT, (
                "hvac_mode must be HEAT after power-on even when the server sent an "
                "empty mode string while the device was off"
            )

    def test_HSH034S(self):
        """Load heater and test sending commands."""
        with patch(PATCH_SCHEDULE_UPDATE_HA_STATE):
            self.get_devices_file_name = "get_devices_HSH034S.json"
            self.pydreo_manager.load_devices()
            assert len(self.pydreo_manager.devices) == 1

            pydreo_heater: PyDreoHeater = self.pydreo_manager.devices[0]
            assert pydreo_heater.type == "Heater"
            assert pydreo_heater.model == "DR-HSH034S"
            assert pydreo_heater.poweron is False

            heater_ha = dreoheater.DreoHeaterHA(pydreo_heater)
            assert heater_ha.hvac_mode == HVACMode.OFF
            assert heater_ha.unique_id is not None

            numbers = number.get_entries([pydreo_heater])
            self.verify_expected_entities(numbers, ["Timer On", "Timer Off"])

            sensors = sensor.get_entries([pydreo_heater])
            self.verify_expected_entities(sensors, ["Fault"])

            # Test turning heater on and setting mode
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                heater_ha.set_hvac_mode(HVACMode.HEAT)
                mock_send_command.assert_any_call(pydreo_heater, {POWERON_KEY: True})
            pydreo_heater.handle_server_update({REPORTED_KEY: {POWERON_KEY: True}})
            # Note that this device was set to OFF/Hotair, so mode should remain HEAT
            assert heater_ha.hvac_mode == HVACMode.HEAT

            # Device is now ON. Setting HEAT again should still send poweron command
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                heater_ha.set_hvac_mode(HVACMode.HEAT)
                mock_send_command.assert_any_call(pydreo_heater, {POWERON_KEY: True})

            pydreo_heater.handle_server_update({REPORTED_KEY: {POWERON_KEY: True}})
            pydreo_heater.handle_server_update({REPORTED_KEY: {MODE_KEY: "eco"}})
            assert heater_ha.hvac_mode == HVACMode.HEAT

    @pytest.mark.parametrize(
        ("devices_fixture", "initial_fan_mode"),
        [
            ("get_devices_HSH034S.json", "3"),
            ("get_devices_HSH006S.json", None),
        ],
    )
    def test_three_speed_heater_fan(self, devices_fixture, initial_fan_mode):
        """Expose and control F1-F3 on string-mode heaters without fan sub-modes."""
        self.get_devices_file_name = devices_fixture
        self.pydreo_manager.load_devices()
        pydreo_heater = self.pydreo_manager.devices[0]

        with patch(PATCH_SCHEDULE_UPDATE_HA_STATE):
            heater_ha = dreoheater.DreoHeaterHA(pydreo_heater)
            assert heater_ha.supported_features & ClimateEntityFeature.FAN_MODE
            assert heater_ha.fan_modes == ["1", "2", "3"]
            assert heater_ha.fan_mode == initial_fan_mode
            assert set(heater_ha.preset_modes) == {PRESET_ECO, "h1", "h2", "h3"}

            pydreo_heater.handle_server_update({REPORTED_KEY: {MODE_KEY: "hotair", POWERON_KEY: True}})
            assert heater_ha.hvac_mode == HVACMode.HEAT
            # Like the 706S, keep the advertised speed choices while heating.
            assert heater_ha.fan_modes == ["1", "2", "3"]
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                heater_ha.set_hvac_mode(HVACMode.FAN_ONLY)
                mock_send_command.assert_any_call(pydreo_heater, {MODE_KEY: "coolair"})
            pydreo_heater.handle_server_update({REPORTED_KEY: {MODE_KEY: "coolair"}})
            assert heater_ha.hvac_mode == HVACMode.FAN_ONLY

            for level in (1, 2, 3):
                with patch(PATCH_SEND_COMMAND) as mock_send_command:
                    heater_ha.set_fan_mode(str(level))
                    mock_send_command.assert_called_once_with(pydreo_heater, {COOLLEVEL_KEY: level})
                pydreo_heater.handle_server_update({REPORTED_KEY: {COOLLEVEL_KEY: level}})
                assert heater_ha.fan_mode == str(level)

    def test_WH714S_alias_has_fan_modes(self):
        """Expose three fan speeds when the device reports the WH714S model alias."""
        self.get_devices_file_name = "get_devices_HSH034S.json"
        read_response = call_json.get_response_from_file

        def read_alias_response(filename):
            response = read_response(filename)
            if filename == self.get_devices_file_name:
                response["data"]["list"][0]["model"] = "WH714S"
            return response

        with patch.object(call_json, "get_response_from_file", side_effect=read_alias_response):
            self.pydreo_manager.load_devices()

        pydreo_heater = self.pydreo_manager.devices[0]
        assert pydreo_heater.model == "WH714S"
        heater_ha = dreoheater.DreoHeaterHA(pydreo_heater)
        assert heater_ha.supported_features & ClimateEntityFeature.FAN_MODE
        assert heater_ha.fan_modes == ["1", "2", "3"]

    def test_HSH034S_axis_oscillation(self):
        """The 714S has separate horizontal and vertical oscillation switches and angle selects (issue #982)."""
        with patch(PATCH_SCHEDULE_UPDATE_HA_STATE):
            self.get_devices_file_name = "get_devices_HSH034S.json"
            self.pydreo_manager.load_devices()
            pydreo_heater: PyDreoHeater = self.pydreo_manager.devices[0]
            # Fixture: oscmode 0 (not oscillating), cruiseconf "45,45,-15,-45" (horizontal 90°, vertical 60°)

            switches = switch.get_entries([pydreo_heater])
            self.verify_expected_entities(
                switches,
                [
                    "Child Lock",
                    "Display Auto Off",
                    "Horizontally Oscillating",
                    "PTC",
                    "Panel Sound",
                    "Vertically Oscillating",
                    "Window Detection",
                ],
            )
            hosc = self.get_entity_by_key(switches, "Horizontally Oscillating")
            vosc = self.get_entity_by_key(switches, "Vertically Oscillating")
            assert hosc.translation_key == "horizontally_oscillating"
            assert vosc.translation_key == "vertically_oscillating"
            assert hosc.is_on is False
            assert vosc.is_on is False

            selects = select.get_entries([pydreo_heater])
            self.verify_expected_entities(selects, ["Horizontal Oscillation Angle", "Vertical Oscillation Angle"])
            hangle = self.get_entity_by_key(selects, "Horizontal Oscillation Angle")
            vangle = self.get_entity_by_key(selects, "Vertical Oscillation Angle")
            assert hangle.translation_key == "horizontal_oscillation_angle"
            assert vangle.translation_key == "vertical_oscillation_angle"
            assert hangle.options == ["30", "60", "90"]
            assert vangle.options == ["30", "60"]
            assert hangle.current_option == "90"
            assert vangle.current_option == "60"

            # No angle numbers: the arcs are discrete in the app
            numbers = number.get_entries([pydreo_heater])
            self.verify_expected_entities(numbers, ["Timer On", "Timer Off"])

            heater_ha = dreoheater.DreoHeaterHA(pydreo_heater)
            assert heater_ha.supported_features & ClimateEntityFeature.SWING_MODE
            assert heater_ha.swing_modes == [SWING_OFF, "horizontal", "vertical", "both"]
            assert heater_ha.swing_mode == SWING_OFF

            # Each switch sets its own bit and keeps the other axis
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                hosc.turn_on()
                mock_send_command.assert_called_once_with(pydreo_heater, {OSCMODE_KEY: 1})
            pydreo_heater.handle_server_update({REPORTED_KEY: {OSCMODE_KEY: 1}})
            assert hosc.is_on is True
            assert vosc.is_on is False
            assert heater_ha.swing_mode == "horizontal"

            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                vosc.turn_on()
                mock_send_command.assert_called_once_with(pydreo_heater, {OSCMODE_KEY: 3})
            pydreo_heater.handle_server_update({REPORTED_KEY: {OSCMODE_KEY: 3}})
            assert heater_ha.swing_mode == "both"
            self._assert_thermostat_mode_metadata(heater_ha)

            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                hosc.turn_off()
                mock_send_command.assert_called_once_with(pydreo_heater, {OSCMODE_KEY: 2})
            pydreo_heater.handle_server_update({REPORTED_KEY: {OSCMODE_KEY: 2}})
            assert hosc.is_on is False
            assert vosc.is_on is True
            assert heater_ha.swing_mode == "vertical"

            # Angles: each select changes its own arc in cruiseconf and keeps the other one
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                hangle.select_option("30")
                mock_send_command.assert_called_once_with(pydreo_heater, {CRUISECONF_KEY: "45,15,-15,-15"})
            pydreo_heater.handle_server_update({REPORTED_KEY: {CRUISECONF_KEY: "45,15,-15,-15"}})
            assert hangle.current_option == "30"
            assert vangle.current_option == "60"

            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                vangle.select_option("30")
                mock_send_command.assert_called_once_with(pydreo_heater, {CRUISECONF_KEY: "15,15,-15,-15"})
            pydreo_heater.handle_server_update({REPORTED_KEY: {CRUISECONF_KEY: "15,15,-15,-15"}})
            assert vangle.current_option == "30"

            # The values the Dreo app reported in the issue #982 log
            pydreo_heater.handle_server_update({REPORTED_KEY: {CRUISECONF_KEY: "15,30,-15,-30"}})
            assert (hangle.current_option, vangle.current_option) == ("60", "30")
            pydreo_heater.handle_server_update({REPORTED_KEY: {CRUISECONF_KEY: "45,45,-15,-45"}})
            assert (hangle.current_option, vangle.current_option) == ("90", "60")

            # Climate swing modes map straight onto the axes
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                heater_ha.set_swing_mode("both")
                mock_send_command.assert_called_once_with(pydreo_heater, {OSCMODE_KEY: 3})
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                heater_ha.set_swing_mode(SWING_OFF)
                mock_send_command.assert_called_once_with(pydreo_heater, {OSCMODE_KEY: 0})

    def test_HSH040S(self):
        """Load HSH040S (720S) heater and test sending commands."""
        with patch(PATCH_SCHEDULE_UPDATE_HA_STATE):
            self.get_devices_file_name = "get_devices_HSH040S.json"
            self.pydreo_manager.load_devices()
            assert len(self.pydreo_manager.devices) == 1

            pydreo_heater: PyDreoHeater = self.pydreo_manager.devices[0]
            assert pydreo_heater.type == "Heater"
            assert pydreo_heater.model == "DR-HSH040S"
            assert pydreo_heater.series_name == "720S"

            heater_ha = dreoheater.DreoHeaterHA(pydreo_heater)
            assert heater_ha.is_on is True
            assert heater_ha.hvac_mode == HVACMode.HEAT
            assert sorted(heater_ha.hvac_modes) == sorted([HVACMode.HEAT, HVACMode.FAN_ONLY, HVACMode.OFF])
            assert heater_ha.preset_mode == PRESET_ECO
            assert sorted(heater_ha.preset_modes) == sorted([PRESET_ECO, "h1", "h2", "h3"])
            assert heater_ha.native_current_temperature == 70
            assert heater_ha.native_target_temperature == 68
            assert heater_ha.min_temp == 41
            assert heater_ha.max_temp == 95
            assert heater_ha.swing_modes is None
            assert not heater_ha.supported_features & ClimateEntityFeature.SWING_MODE
            assert heater_ha.supported_features & ClimateEntityFeature.TARGET_TEMPERATURE
            assert heater_ha.supported_features & ClimateEntityFeature.PRESET_MODE

            # PTC is read-only on this model: no switch, a "heating" binary sensor instead.
            switches = switch.get_entries([pydreo_heater])
            self.verify_expected_entities(switches, ["Child Lock", "Display Light", "Panel Sound", "360° Airflow", "Window Detection"])
            airflow_360_switch = self.get_entity_by_key(switches, "360° Airflow")
            assert airflow_360_switch.is_on is False
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                airflow_360_switch.turn_on()
                mock_send_command.assert_called_once_with(pydreo_heater, {AIRFLOWMODE_KEY: 2})
            display_switch = self.get_entity_by_key(switches, "Display Light")
            assert display_switch.is_on is False
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                display_switch.turn_on()
                mock_send_command.assert_called_once_with(pydreo_heater, {LIGHTON_KEY: True})

            binary_sensors = binary_sensor.get_entries([pydreo_heater])
            self.verify_expected_entities(binary_sensors, ["heating", "heater_fault"])
            lights = light.get_entries([pydreo_heater])
            assert len(lights) == 1
            ambient_light = lights[0]
            assert ambient_light.translation_key == "ambient_light"
            assert ambient_light.supported_color_modes == {ColorMode.BRIGHTNESS}
            assert ambient_light.is_on is False
            # The fixture's rgbbri is 1.
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ambient_light.turn_on(**{ATTR_BRIGHTNESS: 1})
                mock_send_command.assert_called_once_with(pydreo_heater, {RGBON_KEY: True})
            pydreo_heater.handle_server_update({REPORTED_KEY: {RGBON_KEY: True}})
            assert ambient_light.is_on is True
            assert ambient_light.brightness == 85
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ambient_light.turn_on(**{ATTR_BRIGHTNESS: 255})
                mock_send_command.assert_called_once_with(pydreo_heater, {RGB_BRI: 3})
            pydreo_heater.handle_server_update({REPORTED_KEY: {RGB_BRI: 3}})
            assert ambient_light.brightness == 255
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ambient_light.turn_off()
                mock_send_command.assert_called_once_with(pydreo_heater, {RGBON_KEY: False})

            window_detection_switch = self.get_entity_by_key(switches, "Window Detection")
            assert window_detection_switch.is_on is False
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                window_detection_switch.turn_on()
                mock_send_command.assert_called_once_with(pydreo_heater, {WINOPENON_KEY: True})
            assert heater_ha.device_info["sw_version"] == "1.3.6"
            assert heater_ha.device_info["hw_version"] == "SC95F8615B/EU"
            heating_sensor = self.get_entity_by_key(binary_sensors, "heating")
            assert heating_sensor.is_on is False
            pydreo_heater.handle_server_update({REPORTED_KEY: {PTCON_KEY: True}})
            assert heating_sensor.is_on is True
            pydreo_heater.handle_server_update({REPORTED_KEY: {PTCON_KEY: False}})
            assert heating_sensor.is_on is False

            numbers = number.get_entries([pydreo_heater])
            self.verify_expected_entities(numbers, ["Temperature Offset", "Timer On", "Timer Off"])
            offset_number = self.get_entity_by_key(numbers, "Temperature Offset")

            # Celsius: 1°C per 2°F, like the Dreo app.
            offset_number.hass = MagicMock()
            offset_number.hass.config.units.temperature_unit = UnitOfTemperature.CELSIUS
            assert offset_number.native_unit_of_measurement == UnitOfTemperature.CELSIUS
            assert (offset_number.native_min_value, offset_number.native_max_value) == (-5, 5)
            assert offset_number.native_value == 0
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                offset_number.set_native_value(-2.0)
                mock_send_command.assert_called_once_with(pydreo_heater, {TEMPOFFSET_KEY: -4})
            # The reported temperature already includes the offset; it must not be added twice.
            pydreo_heater.handle_server_update({REPORTED_KEY: {TEMPOFFSET_KEY: -4, TEMPERATURE_KEY: 66}})
            assert offset_number.native_value == -2
            assert heater_ha.native_current_temperature == 66

            # Fahrenheit: the device value as is.
            offset_number.hass.config.units.temperature_unit = UnitOfTemperature.FAHRENHEIT
            assert offset_number.native_unit_of_measurement == UnitOfTemperature.FAHRENHEIT
            assert (offset_number.native_min_value, offset_number.native_max_value) == (-10, 10)
            assert offset_number.native_value == -4
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                offset_number.set_native_value(3.0)
                mock_send_command.assert_called_once_with(pydreo_heater, {TEMPOFFSET_KEY: 3})
            pydreo_heater.handle_server_update({REPORTED_KEY: {TEMPOFFSET_KEY: 0, TEMPERATURE_KEY: 70}})

            sensors = sensor.get_entries([pydreo_heater])
            self.verify_expected_entities(sensors, ["Fault"])

            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                heater_ha.set_preset_mode("h2")
                mock_send_command.assert_any_call(pydreo_heater, {MODE_KEY: DreoHeaterMode.HOTAIR})
                mock_send_command.assert_any_call(pydreo_heater, {HTALEVEL_KEY: 2})
            pydreo_heater.handle_server_update({REPORTED_KEY: {MODE_KEY: "hotair", HTALEVEL_KEY: 2}})
            assert heater_ha.hvac_mode == HVACMode.HEAT
            assert heater_ha.preset_mode == "h2"

            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                heater_ha.set_hvac_mode(HVACMode.FAN_ONLY)
                mock_send_command.assert_any_call(pydreo_heater, {MODE_KEY: DreoHeaterMode.COOLAIR})
            pydreo_heater.handle_server_update({REPORTED_KEY: {MODE_KEY: "coolair"}})
            assert heater_ha.hvac_mode == HVACMode.FAN_ONLY

            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                heater_ha.set_temperature(**{ATTR_TEMPERATURE: 72})
                mock_send_command.assert_called_once_with(pydreo_heater, {ECOLEVEL_KEY: 72})

            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                heater_ha.set_hvac_mode(HVACMode.OFF)
                mock_send_command.assert_any_call(pydreo_heater, {POWERON_KEY: False})
            pydreo_heater.handle_server_update({REPORTED_KEY: {POWERON_KEY: False}})
            assert heater_ha.hvac_mode == HVACMode.OFF

    def test_HSH011(self):
        """Load DR-HSH011 oil radiator heater and test sending commands."""
        with patch(PATCH_SCHEDULE_UPDATE_HA_STATE):
            self.get_devices_file_name = "get_devices_HSH011.json"
            self.pydreo_manager.load_devices()
            assert len(self.pydreo_manager.devices) == 1

            pydreo_heater: PyDreoHeater = self.pydreo_manager.devices[0]
            assert pydreo_heater.type == "Heater"
            assert pydreo_heater.model == "DR-HSH011"
            assert pydreo_heater.poweron is True

            heater_ha = dreoheater.DreoHeaterHA(pydreo_heater)
            assert heater_ha.hvac_mode == HVACMode.HEAT
            assert heater_ha.preset_mode == "h3"
            assert heater_ha.unique_id is not None
            assert heater_ha.translation_key == "heater"
            assert heater_ha.is_on is True

            # Test temperature reading
            if heater_ha.native_current_temperature is not None:
                assert isinstance(heater_ha.native_current_temperature, (int, float))

            numbers = number.get_entries([pydreo_heater])
            self.verify_expected_entities(numbers, ["Timer On", "Timer Off"])

            sensors = sensor.get_entries([pydreo_heater])
            self.verify_expected_entities(sensors, ["Fault"])

            # Test preset modes (H1, H2, H3)
            assert "h1" in heater_ha.preset_modes
            assert "h2" in heater_ha.preset_modes
            assert "h3" in heater_ha.preset_modes

            # Test setting H1 preset
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                heater_ha.set_preset_mode("h1")
                mock_send_command.assert_any_call(pydreo_heater, {HTALEVEL_KEY: 1})
            pydreo_heater.handle_server_update({REPORTED_KEY: {HTALEVEL_KEY: 1}})

            # Test setting H2 preset
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                heater_ha.set_preset_mode("h2")
                mock_send_command.assert_any_call(pydreo_heater, {HTALEVEL_KEY: 2})
            pydreo_heater.handle_server_update({REPORTED_KEY: {HTALEVEL_KEY: 2}})

            # Test setting H3 preset
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                heater_ha.set_preset_mode("h3")
                mock_send_command.assert_any_call(pydreo_heater, {HTALEVEL_KEY: 3})
            pydreo_heater.handle_server_update({REPORTED_KEY: {HTALEVEL_KEY: 3}})

            # Test HVAC mode changes
            # Device is already ON and in HEAT mode. Setting HEAT again should
            # still send the poweron command (fixes stale state after power cycle)
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                heater_ha.set_hvac_mode(HVACMode.HEAT)
                mock_send_command.assert_any_call(pydreo_heater, {POWERON_KEY: True})

            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                heater_ha.set_hvac_mode(HVACMode.OFF)
                mock_send_command.assert_any_call(pydreo_heater, {POWERON_KEY: False})

            pydreo_heater.handle_server_update({REPORTED_KEY: {MODE_KEY: "eco"}})
            pydreo_heater.handle_server_update({REPORTED_KEY: {POWERON_KEY: True}})
            assert heater_ha.hvac_mode == HVACMode.HEAT

    def test_WH714S(self):
        """Load WH714S heater and test sending commands."""
        with patch(PATCH_SCHEDULE_UPDATE_HA_STATE):
            self.get_devices_file_name = "get_devices_WH714S.json"
            self.pydreo_manager.load_devices()
            assert len(self.pydreo_manager.devices) == 1

            pydreo_heater: PyDreoHeater = self.pydreo_manager.devices[0]
            assert pydreo_heater.type == "Heater"
            assert pydreo_heater.model == "DR-HSH034S"
            assert pydreo_heater.series_name == "WH714S"
            assert pydreo_heater.poweron is True
            assert pydreo_heater.mode == "eco"

            # The 714S reports oscmode as a bitmask of the oscillating axes - 3 = horizontal and vertical
            assert pydreo_heater.oscmode == 3
            assert pydreo_heater.horizontally_oscillating is True
            assert pydreo_heater.vertically_oscillating is True

            heater_ha = dreoheater.DreoHeaterHA(pydreo_heater)
            assert heater_ha.hvac_mode == HVACMode.HEAT
            assert heater_ha.preset_mode == PRESET_ECO
            assert heater_ha.unique_id is not None

            # Swing mode should be available since oscmode is not None
            from homeassistant.components.climate import ClimateEntityFeature

            assert heater_ha.supported_features & ClimateEntityFeature.SWING_MODE

            # Swing modes are the oscillating axes (issue #982)
            assert heater_ha.swing_modes == [SWING_OFF, "horizontal", "vertical", "both"]
            assert heater_ha.swing_mode == "both"
            self._assert_thermostat_mode_metadata(heater_ha)

            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                heater_ha.set_swing_mode("horizontal")
                mock_send_command.assert_called_once_with(pydreo_heater, {OSCMODE_KEY: 1})
            pydreo_heater.handle_server_update({REPORTED_KEY: {OSCMODE_KEY: 1}})

            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                heater_ha.set_swing_mode("off")
                mock_send_command.assert_called_once_with(pydreo_heater, {OSCMODE_KEY: 0})

            # The old angle swing modes are no longer accepted, so nothing can send oscmode 4
            pydreo_heater.handle_server_update({REPORTED_KEY: {OSCMODE_KEY: 0}})
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                heater_ha.set_swing_mode("120")
                heater_ha.set_swing_mode("oscillate")
                mock_send_command.assert_not_called()

            # Server update for oscmode
            pydreo_heater.handle_server_update({REPORTED_KEY: {OSCMODE_KEY: 2}})
            assert pydreo_heater.oscmode == 2
            assert heater_ha.swing_mode == "vertical"

            numbers = number.get_entries([pydreo_heater])
            self.verify_expected_entities(numbers, ["Timer On", "Timer Off"])

            sensors = sensor.get_entries([pydreo_heater])
            self.verify_expected_entities(sensors, ["Fault"])

            # Test turning heater on and setting mode
            # Device is already ON. Setting HEAT should still send poweron command
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                heater_ha.set_hvac_mode(HVACMode.HEAT)
                mock_send_command.assert_any_call(pydreo_heater, {POWERON_KEY: True})

            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                heater_ha.set_hvac_mode(HVACMode.HEAT)
                mock_send_command.assert_any_call(pydreo_heater, {POWERON_KEY: True})

            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                heater_ha.set_hvac_mode(HVACMode.OFF)
                mock_send_command.assert_any_call(pydreo_heater, {POWERON_KEY: False})

            pydreo_heater.handle_server_update({REPORTED_KEY: {POWERON_KEY: True}})
            pydreo_heater.handle_server_update({REPORTED_KEY: {MODE_KEY: "eco"}})
            assert heater_ha.hvac_mode == HVACMode.HEAT

    def test_HSH004S(self):
        """Load HSH004S (Atom One S) heater and test sending commands."""
        with patch(PATCH_SCHEDULE_UPDATE_HA_STATE):
            self.get_devices_file_name = "get_devices_HSH004S.json"
            self.pydreo_manager.load_devices()
            assert len(self.pydreo_manager.devices) == 1

            pydreo_heater: PyDreoHeater = self.pydreo_manager.devices[0]
            assert pydreo_heater.type == "Heater"
            assert pydreo_heater.model == "DR-HSH004S"
            assert pydreo_heater.series_name == "Atom One S"

            heater_ha = dreoheater.DreoHeaterHA(pydreo_heater)
            assert heater_ha.hvac_mode == HVACMode.HEAT
            assert heater_ha.preset_mode == "h3"
            assert heater_ha.is_on is True
            assert heater_ha.unique_id is not None
            assert heater_ha.translation_key == "heater"

            # Test temperature reading
            if heater_ha.native_current_temperature is not None:
                assert isinstance(heater_ha.native_current_temperature, (int, float))

            numbers = number.get_entries([pydreo_heater])
            self.verify_expected_entities(numbers, ["Timer On", "Timer Off"])

            sensors = sensor.get_entries([pydreo_heater])
            self.verify_expected_entities(sensors, ["Fault"])

            # Test preset modes (H1, H2, H3)
            assert "h1" in heater_ha.preset_modes
            assert "h2" in heater_ha.preset_modes
            assert "h3" in heater_ha.preset_modes

            # Test setting H1 preset
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                heater_ha.set_preset_mode("h1")
                mock_send_command.assert_any_call(pydreo_heater, {HTALEVEL_KEY: 1})
            pydreo_heater.handle_server_update({REPORTED_KEY: {HTALEVEL_KEY: 1}})

            # Test setting H2 preset
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                heater_ha.set_preset_mode("h2")
                mock_send_command.assert_any_call(pydreo_heater, {HTALEVEL_KEY: 2})
            pydreo_heater.handle_server_update({REPORTED_KEY: {HTALEVEL_KEY: 2}})

            # Test setting H3 preset
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                heater_ha.set_preset_mode("h3")
                mock_send_command.assert_any_call(pydreo_heater, {HTALEVEL_KEY: 3})
            pydreo_heater.handle_server_update({REPORTED_KEY: {HTALEVEL_KEY: 3}})

            # Test HVAC mode changes
            # Device is already ON. Setting HEAT should still send poweron command
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                heater_ha.set_hvac_mode(HVACMode.HEAT)
                mock_send_command.assert_any_call(pydreo_heater, {POWERON_KEY: True})

            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                heater_ha.set_hvac_mode(HVACMode.OFF)
                mock_send_command.assert_any_call(pydreo_heater, {POWERON_KEY: False})

            pydreo_heater.handle_server_update({REPORTED_KEY: {MODE_KEY: "hotair"}})
            assert heater_ha.hvac_mode == HVACMode.HEAT

    def test_ptc_update_without_poweron(self):
        """Test that when PTC turns on without explicit poweron update, the heater state is updated correctly.

        This test reproduces the issue where heaters turned on externally (via app or manually)
        show PTC as on but the main heater state doesn't update in HA.
        """
        with patch(PATCH_SCHEDULE_UPDATE_HA_STATE):
            # Load HSH034S heater that is initially OFF
            self.get_devices_file_name = "get_devices_HSH034S.json"
            self.pydreo_manager.load_devices()
            assert len(self.pydreo_manager.devices) == 1

            pydreo_heater: PyDreoHeater = self.pydreo_manager.devices[0]
            assert pydreo_heater.model == "DR-HSH034S"

            # Verify heater starts OFF
            assert pydreo_heater.poweron is False
            assert pydreo_heater.ptcon is False

            heater_ha = dreoheater.DreoHeaterHA(pydreo_heater)
            assert heater_ha.hvac_mode == HVACMode.OFF
            assert heater_ha.is_on is False

            # Simulate external turn-on: PTC turns on without explicit poweron update
            # This simulates what happens when user turns on heater via app or manually
            pydreo_heater.handle_server_update({REPORTED_KEY: {PTCON_KEY: True}})

            # After PTC turns on, the heater should be considered ON
            assert pydreo_heater.ptcon is True, "PTC should be on after update"

            # With the fix, poweron should be inferred from PTC being on
            assert pydreo_heater.poweron is True, "Heater should be on when PTC is on"
            assert heater_ha.is_on is True, "HA entity should show heater as on"
            assert heater_ha.hvac_mode != HVACMode.OFF, "HVAC mode should not be OFF when PTC is on"

    def test_HSH010S(self):
        """Load DR-HSH010S oil panel heater and test HA entity."""
        with patch(PATCH_SCHEDULE_UPDATE_HA_STATE):
            self.get_devices_file_name = "get_devices_HSH010S.json"
            self.pydreo_manager.load_devices()
            assert len(self.pydreo_manager.devices) == 1

            pydreo_heater: PyDreoHeater = self.pydreo_manager.devices[0]
            assert pydreo_heater.type == "Heater"
            assert pydreo_heater.model == "DR-HSH010S"

            heater_ha = dreoheater.DreoHeaterHA(pydreo_heater)
            assert heater_ha.unique_id is not None
            assert heater_ha.translation_key == "heater"
            assert heater_ha.hvac_mode in [HVACMode.HEAT, HVACMode.FAN_ONLY, HVACMode.OFF]

            # HSH010S has no swing modes
            from homeassistant.components.climate import ClimateEntityFeature

            assert not (heater_ha.supported_features & ClimateEntityFeature.SWING_MODE)

            # Test HVAC mode changes
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                heater_ha.set_hvac_mode(HVACMode.HEAT)
                mock_send_command.assert_any_call(pydreo_heater, {POWERON_KEY: True})

            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                heater_ha.set_hvac_mode(HVACMode.OFF)
                mock_send_command.assert_any_call(pydreo_heater, {POWERON_KEY: False})

            # Test preset modes (H1, H2, H3)
            assert "h1" in heater_ha.preset_modes
            assert "h2" in heater_ha.preset_modes
            assert "h3" in heater_ha.preset_modes

            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                heater_ha.set_preset_mode("h1")
                mock_send_command.assert_any_call(pydreo_heater, {HTALEVEL_KEY: 1})
            pydreo_heater.handle_server_update({REPORTED_KEY: {HTALEVEL_KEY: 1}})

            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                heater_ha.set_preset_mode("h3")
                mock_send_command.assert_any_call(pydreo_heater, {HTALEVEL_KEY: 3})
            pydreo_heater.handle_server_update({REPORTED_KEY: {HTALEVEL_KEY: 3}})

            numbers = number.get_entries([pydreo_heater])
            self.verify_expected_entities(numbers, ["Timer On", "Timer Off"])

            sensors = sensor.get_entries([pydreo_heater])
            self.verify_expected_entities(sensors, ["Fault"])

    def test_HSH017S_temperature_calibration(self):
        """Replay the calibrated readings and offset writes from issue #1120."""
        with patch(PATCH_SCHEDULE_UPDATE_HA_STATE):
            self.get_devices_file_name = "get_devices_HSH017S.json"
            self.pydreo_manager.load_devices()
            heater = self.pydreo_manager.devices[0]
            heater_ha = dreoheater.DreoHeaterHA(heater)
            assert heater_ha.native_current_temperature == 48

            offset = self.get_entity_by_key(number.get_entries([heater]), "Temperature Offset")
            offset.hass = MagicMock()
            offset.hass.config.units.temperature_unit = UnitOfTemperature.CELSIUS
            assert (offset.native_min_value, offset.native_max_value) == (-5, 5)
            assert offset.native_value == -1

            with patch(PATCH_SEND_COMMAND) as send:
                offset.set_native_value(-2)
                send.assert_called_once_with(heater, {TEMPOFFSET_KEY: -4})
            heater.handle_server_update({REPORTED_KEY: {TEMPERATURE_KEY: 46, TEMPOFFSET_KEY: -4}})
            assert offset.native_value == -2
            assert heater_ha.native_current_temperature == 46

            with patch(PATCH_SEND_COMMAND) as send:
                offset.set_native_value(-1)
                send.assert_called_once_with(heater, {TEMPOFFSET_KEY: -2})
            heater.handle_server_update({REPORTED_KEY: {TEMPOFFSET_KEY: -2}})
            assert offset.native_value == -1
            assert heater_ha.native_current_temperature == 46

            offset.hass.config.units.temperature_unit = UnitOfTemperature.FAHRENHEIT
            assert (offset.native_min_value, offset.native_max_value) == (-10, 10)
            assert offset.native_value == -2

    def test_HSH006S(self):
        """Load DR-HSH006S (Atom 316S) from the issue #953 diagnostics and test HA entities."""
        with patch(PATCH_SCHEDULE_UPDATE_HA_STATE):
            self.get_devices_file_name = "get_devices_HSH006S.json"
            self.pydreo_manager.load_devices()
            assert len(self.pydreo_manager.devices) == 1

            pydreo_heater: PyDreoHeater = self.pydreo_manager.devices[0]
            assert pydreo_heater.model == "DR-HSH006S"
            heater_ha = dreoheater.DreoHeaterHA(pydreo_heater)
            # Diagnostics: poweron=False, mode=coolair, temperature=70, tempoffset=0.
            assert heater_ha.hvac_mode == HVACMode.OFF
            assert heater_ha.native_current_temperature == 70

            # Temperature offset as measured on the device (issue #952): the app sets -2 to +2 °C, stored as
            # tempoffset in °F (2 per °C), and the reported temperature already includes it.
            numbers = number.get_entries([pydreo_heater])
            self.verify_expected_entities(numbers, ["Temperature Offset", "Timer On", "Timer Off"])
            offset_number = self.get_entity_by_key(numbers, "Temperature Offset")
            offset_number.hass = MagicMock()
            offset_number.hass.config.units.temperature_unit = UnitOfTemperature.CELSIUS
            assert (offset_number.native_min_value, offset_number.native_max_value) == (-2, 2)
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                offset_number.set_native_value(2.0)
                mock_send_command.assert_called_once_with(pydreo_heater, {TEMPOFFSET_KEY: 4})
            pydreo_heater.handle_server_update({REPORTED_KEY: {TEMPOFFSET_KEY: 4, TEMPERATURE_KEY: 74}})
            assert offset_number.native_value == 2
            assert heater_ha.native_current_temperature == 74  # not 78: the offset is not added a second time

    @pytest.mark.parametrize(
        "devices_file, sequence",
        [
            # DR-HSH006S (316S), issue #953 log 16:05:28-16:05:38: H2 selected, powered off, powered on again.
            ("get_devices_HSH006S.json", [{MODE_KEY: "hotair", HTALEVEL_KEY: 2}, {"fstrmtopat": 0, POWERON_KEY: False, "cooldown": 30}]),
            # DR-HSH006S (316S), issue #953 log 16:05:01-16:05:09: ECO selected, powered off.
            ("get_devices_HSH006S.json", [{MODE_KEY: "eco"}, {"fstrmtopat": 0, POWERON_KEY: False, "cooldown": 30}]),
            # DR-HSH040S (720S), issue #953 log 16:05:51-16:05:54: ECO selected, powered off.
            ("get_devices_HSH040S.json", [{MODE_KEY: "eco"}, {POWERON_KEY: False}]),
            # Issue #953 diagnostics: both heaters were off in fan-only (mode=coolair), with no HA history (restart).
            ("get_devices_HSH006S.json", []),
        ],
    )
    def test_turn_on_resumes_device_mode(self, devices_file, sequence):
        """turn_on sends only poweron: the heater keeps its mode and heat level while off (issue #953).

        The #953 log shows power-off reports carry no mode, and the diagnostics show heaters reporting
        their last mode (coolair) while off. Sending a mode on power-on turned ECO and Fan Only into H1.
        """
        with patch(PATCH_SCHEDULE_UPDATE_HA_STATE):
            self.get_devices_file_name = devices_file
            self.pydreo_manager.load_devices()
            pydreo_heater: PyDreoHeater = self.pydreo_manager.devices[0]
            for reported in sequence:
                pydreo_heater.handle_server_update({REPORTED_KEY: reported})
            # A fresh entity, as after a Home Assistant restart: there is no remembered HVAC mode.
            heater_ha = dreoheater.DreoHeaterHA(pydreo_heater)
            assert heater_ha.hvac_mode == HVACMode.OFF
            mode_before, level_before = pydreo_heater.mode, pydreo_heater.htalevel

            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                heater_ha.turn_on()
                mock_send_command.assert_called_once_with(pydreo_heater, {POWERON_KEY: True})

            pydreo_heater.handle_server_update({REPORTED_KEY: {POWERON_KEY: True}})
            assert (pydreo_heater.mode, pydreo_heater.htalevel) == (mode_before, level_before)
            expected = {"eco": (HVACMode.HEAT, PRESET_ECO), "coolair": (HVACMode.FAN_ONLY, PRESET_NONE)}
            expected_hvac, expected_preset = expected.get(mode_before, (HVACMode.HEAT, f"h{level_before}"))
            assert heater_ha.hvac_mode == expected_hvac
            assert heater_ha.preset_mode == expected_preset

    def test_HSH045S(self):
        """Discover the 315S and exercise its climate entity with a mocked transport."""
        self.get_devices_file_name = "get_devices_HSH045S.json"
        with patch(PATCH_SEND_COMMAND) as send_command:
            self.pydreo_manager.load_devices()
            (device,) = self.pydreo_manager.devices
            (heater,) = climate.get_entries([device])
            assert device.model == "DR-HSH045S"
            assert device.series_name == "315S"
            assert heater.temperature_unit == UnitOfTemperature.FAHRENHEIT
            assert heater.hvac_mode == HVACMode.HEAT
            assert set(heater.hvac_modes) == {HVACMode.OFF, HVACMode.HEAT, HVACMode.FAN_ONLY}
            assert heater.preset_mode == PRESET_ECO
            assert set(heater.preset_modes) == {PRESET_ECO, "h1", "h2", "h3"}
            assert heater.native_current_temperature == heater.native_target_temperature == 67
            assert (heater.min_temp, heater.max_temp) == (41, 95)
            assert heater.supported_features & ClimateEntityFeature.TARGET_TEMPERATURE
            assert not heater.supported_features & ClimateEntityFeature.SWING_MODE

            heating = self.get_entity_by_key(binary_sensor.get_entries([device]), "heating")
            assert heating.is_on is False
            assert self.get_entity_by_key(switch.get_entries([device]), "PTC") is None
            send_command.assert_not_called()

            with patch(PATCH_SCHEDULE_UPDATE_HA_STATE):
                heater.set_temperature(**{ATTR_TEMPERATURE: 68})
                send_command.assert_called_once_with(device, {ECOLEVEL_KEY: 68})
                device.handle_server_update({REPORTED_KEY: {ECOLEVEL_KEY: 68, PTCON_KEY: True}})
                assert heater.native_target_temperature == 68
                assert heating.is_on is True

                send_command.reset_mock()
                heater.set_hvac_mode(HVACMode.OFF)
                send_command.assert_called_once_with(device, {POWERON_KEY: False})
                device.handle_server_update_base({REPORTED_KEY: {POWERON_KEY: False, PTCON_KEY: False}})
                assert heater.hvac_mode == HVACMode.OFF
                assert heating.is_on is False

    def test_HSH045S_ambient_light(self):
        """Read and change 315S ambient RGB independently of heater power and HVAC mode."""
        self.get_devices_file_name = "get_devices_HSH045S.json"
        self.pydreo_manager.load_devices()
        (device,) = self.pydreo_manager.devices
        (ambient,) = light.get_entries([device])
        assert ambient.translation_key == "ambient_light"
        assert ambient.supported_color_modes == {ColorMode.RGB}
        assert ambient.is_on is True
        assert ambient.brightness == 255
        assert ambient.rgb_color == (0, 119, 255)

        with patch(PATCH_SEND_COMMAND) as send_command:
            ambient.turn_off()
            send_command.assert_called_once_with(device, {RGBON_KEY: False})
            device.handle_server_update({REPORTED_KEY: {RGBON_KEY: False}})
            assert ambient.is_on is False

            send_command.reset_mock()
            ambient.turn_on()
            send_command.assert_called_once_with(device, {RGBON_KEY: True})

            send_command.reset_mock()
            ambient.turn_on(**{ATTR_BRIGHTNESS: 100, ATTR_RGB_COLOR: (255, 0, 0)})
            expected = {RGBON_KEY: True, RGB_BRI: 2, "rgbmode": 4, "rgbcolor": 0xFF0000}
            send_command.assert_called_once_with(device, expected)
            device.handle_server_update({REPORTED_KEY: expected})
            assert ambient.is_on is True
            assert ambient.brightness == 170
            assert ambient.rgb_color == (255, 0, 0)

            send_command.reset_mock()
            ambient.turn_on(**{ATTR_RGB_COLOR: (0, 255, 0)})
            send_command.assert_called_once_with(device, {RGBON_KEY: True, "rgbmode": 4, "rgbcolor": 0x00FF00})

    @pytest.mark.parametrize("previous_mode", ["hotair", "coolair", "eco"])
    def test_HSH045S_heat_selects_eco(self, previous_mode):
        """Selecting Heat resumes the 315S in ECO, including after Power Heat or Fan Only."""
        self.get_devices_file_name = "get_devices_HSH045S.json"
        self.pydreo_manager.load_devices()
        (device,) = self.pydreo_manager.devices
        (heater,) = climate.get_entries([device])
        device.handle_server_update_base({REPORTED_KEY: {POWERON_KEY: False, MODE_KEY: previous_mode}})
        assert heater.hvac_mode == HVACMode.OFF

        with patch(PATCH_SCHEDULE_UPDATE_HA_STATE), patch(PATCH_SEND_COMMAND) as send_command:
            heater.set_hvac_mode(HVACMode.HEAT)
            heat_command = {POWERON_KEY: True}
            if previous_mode != "eco":
                heat_command[MODE_KEY] = "eco"
            send_command.assert_called_once_with(device, heat_command)

            device.handle_server_update_base({REPORTED_KEY: {MODE_KEY: "eco", POWERON_KEY: True}})
            assert heater.preset_mode == PRESET_ECO

            send_command.reset_mock()
            heater.set_temperature(**{ATTR_TEMPERATURE: 68})
            send_command.assert_called_once_with(device, {ECOLEVEL_KEY: 68})
            device.handle_server_update({REPORTED_KEY: {ECOLEVEL_KEY: 68}})
            assert heater.native_target_temperature == 68

            send_command.reset_mock()
            heater.set_preset_mode("h1")
            send_command.assert_any_call(device, {MODE_KEY: "hotair"})
            send_command.assert_any_call(device, {HTALEVEL_KEY: 1})

    def test_HSH041S(self):
        """Load DR-HSH041S (711S) convection heater and test HA entities (issue #928)."""
        with patch(PATCH_SCHEDULE_UPDATE_HA_STATE):
            self.get_devices_file_name = "get_devices_HSH041S.json"
            self.pydreo_manager.load_devices()
            assert len(self.pydreo_manager.devices) == 1

            pydreo_heater: PyDreoHeater = self.pydreo_manager.devices[0]
            assert pydreo_heater.type == "Heater"
            assert pydreo_heater.model == "DR-HSH041S"
            assert pydreo_heater.series_name == "711S"

            heater_ha = dreoheater.DreoHeaterHA(pydreo_heater)
            assert heater_ha.unique_id is not None
            assert heater_ha.hvac_mode == HVACMode.OFF  # poweron=False
            assert heater_ha.native_current_temperature == 74

            from homeassistant.components.climate import ClimateEntityFeature

            assert not (heater_ha.supported_features & ClimateEntityFeature.SWING_MODE)

            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                heater_ha.set_hvac_mode(HVACMode.HEAT)
                mock_send_command.assert_any_call(pydreo_heater, {POWERON_KEY: True})
            pydreo_heater.handle_server_update({REPORTED_KEY: {POWERON_KEY: True}})

            assert {"h1", "h2", "h3"} <= set(heater_ha.preset_modes)
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                heater_ha.set_preset_mode("h3")
                mock_send_command.assert_any_call(pydreo_heater, {HTALEVEL_KEY: 3})

            # lighton=True in the diagnostics -> Display Auto Off is off (inverted, as on HSH006S).
            switches = switch.get_entries([pydreo_heater])
            display_auto_off = self.get_entity_by_key(switches, "Display Auto Off")
            assert display_auto_off is not None
            assert display_auto_off.is_on is False
            assert self.get_entity_by_key(switches, "Child Lock") is not None

    def test_HSH011S(self):
        """Load DR-HSH011S (OH521S) oil radiator heater and test HA entity."""
        with patch(PATCH_SCHEDULE_UPDATE_HA_STATE):
            self.get_devices_file_name = "get_devices_HSH011S.json"
            self.pydreo_manager.load_devices()
            assert len(self.pydreo_manager.devices) == 1

            pydreo_heater: PyDreoHeater = self.pydreo_manager.devices[0]
            assert pydreo_heater.type == "Heater"
            assert pydreo_heater.model == "DR-HSH011S"
            assert pydreo_heater.series_name == "OH521S"

            heater_ha = dreoheater.DreoHeaterHA(pydreo_heater)
            assert heater_ha.unique_id is not None
            assert heater_ha.translation_key == "heater"
            assert heater_ha.hvac_mode in [HVACMode.HEAT, HVACMode.FAN_ONLY, HVACMode.OFF]

            # HSH011S has no swing modes
            from homeassistant.components.climate import ClimateEntityFeature

            assert not (heater_ha.supported_features & ClimateEntityFeature.SWING_MODE)

            # Test HVAC mode changes
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                heater_ha.set_hvac_mode(HVACMode.HEAT)
                mock_send_command.assert_any_call(pydreo_heater, {POWERON_KEY: True})

            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                heater_ha.set_hvac_mode(HVACMode.OFF)
                mock_send_command.assert_any_call(pydreo_heater, {POWERON_KEY: False})

            # Test preset modes (H1, H2, H3)
            assert "h1" in heater_ha.preset_modes
            assert "h2" in heater_ha.preset_modes
            assert "h3" in heater_ha.preset_modes

            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                heater_ha.set_preset_mode("h1")
                mock_send_command.assert_any_call(pydreo_heater, {HTALEVEL_KEY: 1})
            pydreo_heater.handle_server_update({REPORTED_KEY: {HTALEVEL_KEY: 1}})

            numbers = number.get_entries([pydreo_heater])
            self.verify_expected_entities(numbers, ["Timer On", "Timer Off"])

            sensors = sensor.get_entries([pydreo_heater])
            self.verify_expected_entities(sensors, ["Fault"])

    def test_HSH016S(self):
        """Load DR-HSH016S (Tower Fan & Heater 706S) and test the combined heat/fan climate entity."""
        with patch(PATCH_SCHEDULE_UPDATE_HA_STATE):
            self.get_devices_file_name = "get_devices_HSH016S.json"
            self.pydreo_manager.load_devices()
            assert len(self.pydreo_manager.devices) == 1

            pydreo_heater: PyDreoHeater = self.pydreo_manager.devices[0]
            assert pydreo_heater.type == "Heater"
            assert pydreo_heater.model == "DR-HSH016S"
            assert pydreo_heater.series_name == "706S/806S"

            heater_ha = dreoheater.DreoHeaterHA(pydreo_heater)
            assert heater_ha.unique_id is not None
            assert heater_ha.translation_key == "heater"

            from homeassistant.components.climate import ClimateEntityFeature

            assert heater_ha.supported_features & ClimateEntityFeature.SWING_MODE
            assert heater_ha.supported_features & ClimateEntityFeature.FAN_MODE
            assert heater_ha.supported_features & ClimateEntityFeature.PRESET_MODE
            assert heater_ha.supported_features & ClimateEntityFeature.TARGET_TEMPERATURE
            assert sorted(heater_ha.hvac_modes) == sorted([HVACMode.HEAT, HVACMode.FAN_ONLY, HVACMode.OFF])

            # Fixture: on, fan function at speed 5 in normal mode, oscillation off
            assert heater_ha.hvac_mode == HVACMode.FAN_ONLY
            assert heater_ha.preset_mode == PRESET_NONE
            assert heater_ha.fan_modes == [str(n) for n in range(1, 13)]
            assert heater_ha.fan_mode == "5"
            assert heater_ha.swing_modes == [SWING_OFF, "30", "60", "90", "120"]
            assert heater_ha.swing_mode == SWING_OFF
            assert heater_ha.native_current_temperature == 66
            assert heater_ha.native_target_temperature == 85
            assert (heater_ha.min_temp, heater_ha.max_temp) == (41, 95)
            assert heater_ha.preset_modes == [PRESET_ECO, "h1", "h2", "h3", "h4", "h5", PRESET_NONE, "natural", "sleep", "auto"]
            self._assert_thermostat_mode_metadata(heater_ha)

            # Old attribute values are rejected without sending any device commands.
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                for preset in ("H1", "H2", "H3", "H4", "H5", "Natural", "Sleep", "Auto"):
                    heater_ha.set_preset_mode(preset)
                for swing in ("Oscillate", "30°", "60°", "90°", "120°"):
                    heater_ha.set_swing_mode(swing)
                mock_send_command.assert_not_called()

            # Fan speed
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                heater_ha.set_fan_mode("12")
                mock_send_command.assert_any_call(pydreo_heater, {COOLLEVEL_KEY: 12})
            pydreo_heater.handle_server_update({REPORTED_KEY: {COOLLEVEL_KEY: 12}})
            assert heater_ha.fan_mode == "12"
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                heater_ha.set_fan_mode("13")
                mock_send_command.assert_not_called()

            # Fan sub-mode presets
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                heater_ha.set_preset_mode("sleep")
                mock_send_command.assert_any_call(pydreo_heater, {COOLMODE_KEY: 3})
            pydreo_heater.handle_server_update({REPORTED_KEY: {COOLMODE_KEY: 3}})
            assert heater_ha.preset_mode == "sleep"
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                heater_ha.set_preset_mode(PRESET_NONE)
                mock_send_command.assert_any_call(pydreo_heater, {COOLMODE_KEY: 1})
            pydreo_heater.handle_server_update({REPORTED_KEY: {COOLMODE_KEY: 1}})
            assert heater_ha.preset_mode == PRESET_NONE

            # Switching to heat sends the function and sub-mode together, as the app does
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                heater_ha.set_hvac_mode(HVACMode.HEAT)
                mock_send_command.assert_any_call(pydreo_heater, {POWERON_KEY: True})
                mock_send_command.assert_any_call(pydreo_heater, {MODE_KEY: 1, HTAMODE_KEY: 1})
            pydreo_heater.handle_server_update({REPORTED_KEY: {MODE_KEY: 1}})
            # Already heating: no function command. An unknown reported function reads as heat but is replaced
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                heater_ha.set_hvac_mode(HVACMode.HEAT)
                mock_send_command.assert_called_once_with(pydreo_heater, {POWERON_KEY: True})
            pydreo_heater.handle_server_update({REPORTED_KEY: {MODE_KEY: 99}})
            assert heater_ha.hvac_mode == HVACMode.HEAT
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                heater_ha.set_hvac_mode(HVACMode.HEAT)
                mock_send_command.assert_any_call(pydreo_heater, {MODE_KEY: 1, HTAMODE_KEY: 1})
            pydreo_heater.handle_server_update({REPORTED_KEY: {MODE_KEY: 1}})
            assert heater_ha.hvac_mode == HVACMode.HEAT
            assert heater_ha.preset_mode == "h1"

            # Heat levels up to H5
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                heater_ha.set_preset_mode("h5")
                mock_send_command.assert_any_call(pydreo_heater, {HTALEVEL_KEY: 5})
            pydreo_heater.handle_server_update({REPORTED_KEY: {HTALEVEL_KEY: 5}})
            assert heater_ha.preset_mode == "h5"

            # Eco is the heat function with the eco sub-mode; thermostat in Fahrenheit
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                heater_ha.set_preset_mode(PRESET_ECO)
                mock_send_command.assert_any_call(pydreo_heater, {MODE_KEY: 1, HTAMODE_KEY: 2})
            pydreo_heater.handle_server_update({REPORTED_KEY: {HTAMODE_KEY: 2}})
            assert heater_ha.hvac_mode == HVACMode.HEAT
            assert heater_ha.preset_mode == PRESET_ECO
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                heater_ha.set_temperature(temperature=70)
                mock_send_command.assert_any_call(pydreo_heater, {ECOLEVEL_KEY: 70})

            # Back to the fan function
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                heater_ha.set_hvac_mode(HVACMode.FAN_ONLY)
                mock_send_command.assert_any_call(pydreo_heater, {MODE_KEY: 2})
            pydreo_heater.handle_server_update({REPORTED_KEY: {MODE_KEY: 2}})
            assert heater_ha.hvac_mode == HVACMode.FAN_ONLY

            # Swing: a preset angle sets a symmetric range and turns oscillation on; off just stops it
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                heater_ha.set_swing_mode("90")
                mock_send_command.assert_any_call(pydreo_heater, {HORIZONTAL_OSCILLATION_ANGLE_KEY: "-45,45"})
                mock_send_command.assert_any_call(pydreo_heater, {HORIZONTAL_OSCILLATION_KEY: True})
            pydreo_heater.handle_server_update({REPORTED_KEY: {HORIZONTAL_OSCILLATION_KEY: True, HORIZONTAL_OSCILLATION_ANGLE_KEY: "-45,45"}})
            assert heater_ha.swing_mode == "90"
            # An asymmetric range set from the app maps to the nearest preset by width
            pydreo_heater.handle_server_update({REPORTED_KEY: {HORIZONTAL_OSCILLATION_ANGLE_KEY: "-30,20"}})
            assert heater_ha.swing_mode == "60"
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                heater_ha.set_swing_mode(SWING_OFF)
                mock_send_command.assert_any_call(pydreo_heater, {HORIZONTAL_OSCILLATION_KEY: False})
            pydreo_heater.handle_server_update({REPORTED_KEY: {HORIZONTAL_OSCILLATION_KEY: False}})
            assert heater_ha.swing_mode == SWING_OFF

            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                heater_ha.set_hvac_mode(HVACMode.OFF)
                mock_send_command.assert_any_call(pydreo_heater, {POWERON_KEY: False})
            pydreo_heater.handle_server_update({REPORTED_KEY: {POWERON_KEY: False}})
            assert heater_ha.hvac_mode == HVACMode.OFF

            # Companion entities: fixed direction + oscillation range numbers, the usual heater switches
            # plus open-window detection, and the off/on/auto display select
            numbers = number.get_entries([pydreo_heater])
            self.verify_expected_entities(
                numbers,
                [
                    "Horizontal Angle",
                    "Horizontal Oscillation Angle Left",
                    "Horizontal Oscillation Angle Right",
                    "Temperature Offset",
                    "Timer On",
                    "Timer Off",
                ],
            )
            # Temperature offset as measured on the device (issue #952): the app's +3 °C is stored as tempoffset 6, and
            # the reported temperature stays raw (64 °F) while the app shows 21 °C, so the offset is added: 64 + 6 = 70 °F.
            offset_number = self.get_entity_by_key(numbers, "Temperature Offset")
            offset_number.hass = MagicMock()
            offset_number.hass.config.units.temperature_unit = UnitOfTemperature.CELSIUS
            assert (offset_number.native_min_value, offset_number.native_max_value) == (-5, 5)
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                offset_number.set_native_value(3.0)
                mock_send_command.assert_called_once_with(pydreo_heater, {TEMPOFFSET_KEY: 6})
            pydreo_heater.handle_server_update({REPORTED_KEY: {TEMPOFFSET_KEY: 6, TEMPERATURE_KEY: 64}})
            assert offset_number.native_value == 3
            assert heater_ha.native_current_temperature == 70
            pydreo_heater.handle_server_update({REPORTED_KEY: {TEMPOFFSET_KEY: 0}})
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                self.get_entity_by_key(numbers, "Horizontal Angle").set_native_value(-20)
                mock_send_command.assert_any_call(pydreo_heater, {HORIZONTAL_ANGLE_ADJ_KEY: -20})

            switches = switch.get_entries([pydreo_heater])
            self.verify_expected_entities(switches, ["Horizontally Oscillating", "Panel Sound", "Child Lock", "Window Detection"])
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                self.get_entity_by_key(switches, "Window Detection").turn_on()
                mock_send_command.assert_any_call(pydreo_heater, {WINOPENON_KEY: True})

            selects = select.get_entries([pydreo_heater])
            self.verify_expected_entities(selects, ["Display Mode"])
            display = self.get_entity_by_key(selects, "Display Mode")
            assert display.options == ["off", "on", "auto"]
            assert display.current_option == "auto"
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                display.select_option("off")
                mock_send_command.assert_any_call(pydreo_heater, {LIGHTMODE_KEY: 0})

            sensors = sensor.get_entries([pydreo_heater])
            self.verify_expected_entities(sensors, ["Fault"])

    def test_HSH006S_fault_entities(self):
        """Issue #979: the heater fault sensor and problem binary sensor follow the "wrong" code over the websocket."""
        with patch(PATCH_SCHEDULE_UPDATE_HA_STATE):
            self.get_devices_file_name = "get_devices_HSH006S.json"
            self.pydreo_manager.load_devices()
            pydreo_heater: PyDreoHeater = self.pydreo_manager.devices[0]

            fault_sensor = self.get_entity_by_key(sensor.get_entries([pydreo_heater]), "Fault")
            problem_sensor = self.get_entity_by_key(binary_sensor.get_entries([pydreo_heater]), "heater_fault")
            assert fault_sensor is not None and problem_sensor is not None

            assert fault_sensor.entity_category == EntityCategory.DIAGNOSTIC
            assert fault_sensor.device_class == SensorDeviceClass.ENUM
            assert fault_sensor.options == ["ok", "tip_over", "other"]
            assert fault_sensor.translation_key == "heater_fault"
            assert fault_sensor.unique_id == f"{pydreo_heater.serial_number}-Fault"
            assert problem_sensor.entity_category == EntityCategory.DIAGNOSTIC
            assert problem_sensor.device_class == BinarySensorDeviceClass.PROBLEM
            assert problem_sensor.unique_id == f"{pydreo_heater.serial_number}-heater_fault"

            # Fixture state: wrong=0.
            assert fault_sensor.native_value == "ok"
            assert fault_sensor.extra_state_attributes == {"fault_code": 0}
            assert problem_sensor.is_on is False

            # Issue #979 log 13:39:16: tipped over (P4).
            pydreo_heater.handle_server_update({REPORTED_KEY: {FAULT_CODE_KEY: 64}})
            assert fault_sensor.native_value == "tip_over"
            assert fault_sensor.extra_state_attributes == {"fault_code": 64}
            assert problem_sensor.is_on is True
            assert problem_sensor.extra_state_attributes == {"fault": "tip_over", "fault_code": 64}
            assert problem_sensor.icon == "mdi:alert-circle"

            # A code not mapped yet still raises the problem sensor and shows the raw code.
            pydreo_heater.handle_server_update({REPORTED_KEY: {FAULT_CODE_KEY: 3}})
            assert fault_sensor.native_value == "other"
            assert fault_sensor.extra_state_attributes == {"fault_code": 3}
            assert problem_sensor.is_on is True

            # Issue #979 log 13:39:18: stood back up.
            pydreo_heater.handle_server_update({REPORTED_KEY: {FAULT_CODE_KEY: 0}})
            assert fault_sensor.native_value == "ok"
            assert problem_sensor.is_on is False
            assert problem_sensor.icon == "mdi:check-circle-outline"

    def test_fault_entities_absent_without_wrong_field(self):
        """A heater that doesn't report "wrong" gets neither fault entity."""
        with patch(PATCH_SCHEDULE_UPDATE_HA_STATE):
            self.get_devices_file_name = "get_devices_HSH006S.json"
            self.pydreo_manager.load_devices()
            pydreo_heater: PyDreoHeater = self.pydreo_manager.devices[0]
            pydreo_heater.update_state({HTALEVEL_KEY: {"state": 2}})
            assert self.get_entity_by_key(sensor.get_entries([pydreo_heater]), "Fault") is None
            assert self.get_entity_by_key(binary_sensor.get_entries([pydreo_heater]), "heater_fault") is None

    @pytest.mark.parametrize("devices_file", ["get_devices_HDH002S.json", "get_devices_HHM001S.json", "get_devices_HAP003S.json"])
    def test_fault_entities_only_on_heaters(self, devices_file):
        """Other device types also report "wrong" (with other meanings); they don't get the heater fault entities."""
        with patch(PATCH_SCHEDULE_UPDATE_HA_STATE):
            self.get_devices_file_name = devices_file
            self.pydreo_manager.load_devices()
            for device in self.pydreo_manager.devices:
                assert self.get_entity_by_key(sensor.get_entries([device]), "Fault") is None
                assert self.get_entity_by_key(binary_sensor.get_entries([device]), "heater_fault") is None
