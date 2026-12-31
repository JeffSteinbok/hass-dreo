"""Integration Tests for Dreo Ceiling Fans"""

import logging
from datetime import datetime, timezone
from unittest.mock import patch
from custom_components.dreo import binary_sensor
from custom_components.dreo import number
from custom_components.dreo import humidifier
from custom_components.dreo import select
from custom_components.dreo import sensor
from custom_components.dreo import switch
from custom_components.dreo import light
from homeassistant.components.humidifier import HumidifierEntityFeature
from homeassistant.components.light import ColorMode

from .imports import *
from . import call_json
from .integrationtestbase import IntegrationTestBase, PATCH_SEND_COMMAND

PATCH_BASE_PATH = "homeassistant.helpers.entity.Entity"
PATCH_SCHEDULE_UPDATE_HA_STATE = f"{PATCH_BASE_PATH}.schedule_update_ha_state"

logger = logging.getLogger(__name__)
logger.setLevel(logging.DEBUG)


class TestDreoHumidifier(IntegrationTestBase):
    """Test Dreo Humidifers class and PyDreo together."""

    def test_hhm021s_ambient_ring_toggle(self):
        """Expose the second-generation 311S ring as an on/off light."""
        self.get_devices_file_name = "get_devices_HHM021S.json"
        self.pydreo_manager.load_devices()
        (device,) = self.pydreo_manager.devices
        assert device.model == "DR-HHM021S"

        (ring,) = light.get_entries([device])
        assert ring.translation_key == "ambient_light"
        assert ring.supported_color_modes == {ColorMode.ONOFF}
        assert ring.is_on is True

        with patch(PATCH_SCHEDULE_UPDATE_HA_STATE), patch(PATCH_SEND_COMMAND) as send_command:
            ring.turn_off()
            send_command.assert_called_once_with(device, {"rgbon": False})
            send_command.reset_mock()

            device.handle_server_update_base({"method": "control-report", "reported": {"rgbon": False}})
            assert ring.is_on is False
            (off_ring,) = light.get_entries([device])
            assert off_ring.unique_id == ring.unique_id

            ring.turn_on()
            send_command.assert_called_once_with(device, {"rgbon": True})

            device.handle_server_update_base({"method": "control-report", "reported": {"rgbon": False}})
            assert ring.is_on is False
            device.handle_server_update_base({"method": "control-report", "reported": {"rgbon": True}})
            assert ring.is_on is True

    def test_HHM001S(self):
        """Load air conditioner and test sending commands."""
        with patch(PATCH_SCHEDULE_UPDATE_HA_STATE):
            self.get_devices_file_name = "get_devices_HHM001S.json"
            self.pydreo_manager.load_devices()
            assert len(self.pydreo_manager.devices) == 1

            pydreo_humidifier: PyDreoHumidifier = self.pydreo_manager.devices[0]
            assert pydreo_humidifier.type == "Humidifier"
            assert pydreo_humidifier.humidity == 47
            assert pydreo_humidifier.model == "DR-HHM001S"

            ha_humidifier = humidifier.DreoHumidifierHA(pydreo_humidifier)
            assert ha_humidifier.is_on is True
            assert ha_humidifier.current_humidity == 47
            assert ha_humidifier.target_humidity == 60
            assert ha_humidifier.unique_id is not None
            assert ha_humidifier.name is not None

            # Test mode if available
            if ha_humidifier.available_modes:
                assert len(ha_humidifier.available_modes) > 0
                current_mode = ha_humidifier.mode
                assert current_mode is not None or current_mode in ha_humidifier.available_modes

            # Check to see what numbers are added to humidifiers
            numbers = number.get_entries([pydreo_humidifier])
            self.verify_expected_entities(
                numbers,
                ["Fog Level", "Sleep Target Humidity", "Ambient Light Threshold High", "Ambient Light Threshold Low", "Timer On", "Timer Off"],
            )
            timer_off_number = self.get_entity_by_key(numbers, "Timer Off")
            assert timer_off_number.native_value == 0
            with patch("custom_components.dreo.pydreo.pydreobasedevice.time.time", return_value=1793141533.7), patch(PATCH_SEND_COMMAND) as mock_send_command:
                timer_off_number.set_native_value(240)
                mock_send_command.assert_called_once_with(pydreo_humidifier, {TIMEROFF_KEY: {"ts": 1793141533, "du": 240}})
            pydreo_humidifier.handle_server_update_base({REPORTED_KEY: {TIMEROFF_KEY: {"du": 240, "ts": 1793141533}}})
            assert timer_off_number.native_value == 240

            # Check to see what sensors are added
            sensors = sensor.get_entries([pydreo_humidifier])
            self.verify_expected_entities(sensors, ["Filter Active", "Filter Life", "Humidity", "Target Humidity Reached", "Use since cleaning HM"])

            # Check to see what switches are added - display, sound, schedule
            switches = switch.get_entries([pydreo_humidifier])
            self.verify_expected_entities(
                switches, ["Display Light", "Panel Sound", "Schedule"]
            )

            # Check to see what lights are added - ambient light entity
            lights = light.get_entries([pydreo_humidifier])
            self.verify_expected_entities(lights, ["Ambient Light"])

            # Check to see what binary sensors are added - water empty
            binary_sensors = binary_sensor.get_entries([pydreo_humidifier])
            assert len(binary_sensors) == 1
            # The unique_id predates the key-derived default and must never change:
            # a new one would orphan every existing water-empty entity in users'
            # registries. Pinned by unique_id_suffix in the descriptor.
            assert binary_sensors[0].unique_id.endswith("-water-empty")
            assert binary_sensors[0].icon == "mdi:water-check"
            assert "water_level" in binary_sensors[0].extra_state_attributes

    def test_HHM014S(self):
        """Load HHM014S humidifier and test sending commands."""
        with patch(PATCH_SCHEDULE_UPDATE_HA_STATE):
            self.get_devices_file_name = "get_devices_HHM014S.json"
            self.pydreo_manager.load_devices()
            assert len(self.pydreo_manager.devices) == 1

            pydreo_humidifier: PyDreoHumidifier = self.pydreo_manager.devices[0]
            assert pydreo_humidifier.type == "Humidifier"
            assert pydreo_humidifier.humidity == 52
            assert pydreo_humidifier.model == "DR-HHM014S"
            assert pydreo_humidifier.series_name == "HM774S"

            assert pydreo_humidifier.modes == ["normal", "auto", "sleep"]

            ha_humidifier = humidifier.DreoHumidifierHA(pydreo_humidifier)
            assert ha_humidifier.is_on is True
            assert ha_humidifier.current_humidity == 52
            assert ha_humidifier.target_humidity == 55
            assert ha_humidifier.unique_id is not None
            assert ha_humidifier.name is not None

            # Test mode support - HHM014S supports Normal, Auto, Sleep modes
            assert ha_humidifier.available_modes == ["normal", "auto", "sleep"]
            assert ha_humidifier.mode == "auto"

            # Check to see what numbers are added to humidifiers
            numbers = number.get_entries([pydreo_humidifier])
            self.verify_expected_entities(numbers, [])

            # Check to see what sensors are added
            sensors = sensor.get_entries([pydreo_humidifier])
            self.verify_expected_entities(sensors, ["Humidity", "Use since cleaning HM"])

            # Check to see what lights are added
            lights = light.get_entries([pydreo_humidifier])
            self.verify_expected_entities(lights, ["Ambient Light"])

            # Check to see what switches are added - HHM014S has no Display Light
            switches = switch.get_entries([pydreo_humidifier])
            self.verify_expected_entities(
                switches, ["Panel Sound", "Schedule"]
            )

            # Check to see what binary sensors are added - water empty
            binary_sensors = binary_sensor.get_entries([pydreo_humidifier])
            assert len(binary_sensors) == 1

    def test_HHM014S_water_level_percent_attribute(self):
        """Test that a DR-HHM014S reporting waterlevel surfaces it as a water_empty attribute and sensor."""
        with patch(PATCH_SCHEDULE_UPDATE_HA_STATE):
            self.get_devices_file_name = "get_devices_HHM014S_2.json"
            self.pydreo_manager.load_devices()
            assert len(self.pydreo_manager.devices) == 1

            pydreo_humidifier: PyDreoHumidifier = self.pydreo_manager.devices[0]

            binary_sensors = binary_sensor.get_entries([pydreo_humidifier])
            assert len(binary_sensors) == 1
            assert binary_sensors[0].extra_state_attributes.get("water_level_percent") == 42

            sensors = sensor.get_entries([pydreo_humidifier])
            water_level_percent_sensor = next(s for s in sensors if s.entity_description.key == "Water Level Percent")
            assert water_level_percent_sensor.native_value == 42
            assert water_level_percent_sensor.entity_description.entity_registry_enabled_default is False

    def test_HHM003S(self):
        """Load HHM003S (HM713S/813S) humidifier and test all features including humidity sensors."""
        with patch(PATCH_SCHEDULE_UPDATE_HA_STATE):
            self.get_devices_file_name = "get_devices_HHM003S.json"
            self.pydreo_manager.load_devices()
            assert len(self.pydreo_manager.devices) == 1

            pydreo_humidifier: PyDreoHumidifier = self.pydreo_manager.devices[0]
            assert pydreo_humidifier.type == "Humidifier"
            assert pydreo_humidifier.humidity == 40
            assert pydreo_humidifier.model == "DR-HHM003S"
            assert pydreo_humidifier.series_name == "HM713S/813S"

            ha_humidifier = humidifier.DreoHumidifierHA(pydreo_humidifier)
            assert ha_humidifier.is_on is False  # Device is off in test data
            assert ha_humidifier.current_humidity == 40
            assert ha_humidifier.target_humidity == 50
            assert ha_humidifier.unique_id is not None
            assert ha_humidifier.name is not None

            # Test mode if available
            if ha_humidifier.available_modes:
                assert len(ha_humidifier.available_modes) > 0
                current_mode = ha_humidifier.mode
                assert current_mode is not None or current_mode in ha_humidifier.available_modes

            # Check to see what numbers are added to humidifiers
            numbers = number.get_entries([pydreo_humidifier])
            self.verify_expected_entities(
                numbers,
                ["Fog Level", "Sleep Target Humidity", "Ambient Light Threshold High", "Ambient Light Threshold Low", "Timer On", "Timer Off"],
            )

            # Check to see what sensors are added - should include Humidity, and worktime
            sensors = sensor.get_entries([pydreo_humidifier])

            # Find the Humidity sensor
            humidity_sensor = None
            for s in sensors:
                if s.entity_description.key == "Humidity":
                    humidity_sensor = s
                    break

            assert humidity_sensor is not None, "Humidity sensor should exist for HHM003S"
            assert humidity_sensor.native_value == 40, "Humidity sensor value should be 40 for HHM003S"

            # Find the Use since cleaning sensor
            worktime_sensor = None
            for s in sensors:
                if s.entity_description.key == "Use since cleaning HM" and s.entity_description.translation_key == "use_hours_hm":
                    worktime_sensor = s
                    break

            assert worktime_sensor is not None, "Use since cleaning sensor should exist for HHM003S"
            assert worktime_sensor.native_value == 10, "Use since cleaning sensor value should be 10 for HHM003S"

            self.verify_expected_entities(sensors, ["Filter Active", "Filter Life", "Humidity", "Target Humidity Reached", "Use since cleaning HM"])

            # Check to see what switches are added
            switches = switch.get_entries([pydreo_humidifier])
            self.verify_expected_entities(
                switches, ["Display Light", "Panel Sound", "Schedule", "Warm Mist"]
            )
            assert self.get_entity_by_key(switches, "Warm Mist").is_on is False

            # Check to see what lights are added
            lights = light.get_entries([pydreo_humidifier])
            self.verify_expected_entities(lights, ["Ambient Light"])

            # Check to see what binary sensors are added - water empty
            binary_sensors = binary_sensor.get_entries([pydreo_humidifier])
            assert len(binary_sensors) == 1

    def test_hhm003s_warm_mist(self):
        """Use the issue #1002 state and verify warm mist reports and commands."""
        self.get_devices_file_name = "get_devices_HHM003S.json"
        self.pydreo_manager.load_devices()
        device = self.pydreo_manager.devices[0]
        assert device.model == "DR-HHM003S"
        device.update_state(call_json.get_response_from_file("hhm003s_warm_mist_state.json"))

        warm_mist = self.get_entity_by_key(switch.get_entries([device]), "Warm Mist")
        assert warm_mist is not None
        assert warm_mist.is_on is True

        with patch(PATCH_SCHEDULE_UPDATE_HA_STATE):
            device.handle_server_update_base({"reported": {"hotfogon": False}})
            assert warm_mist.is_on is False
            device.handle_server_update_base({"reported": {"hotfogon": True}})
            assert warm_mist.is_on is True

        with patch(PATCH_SEND_COMMAND) as send_command:
            warm_mist.turn_off()
            send_command.assert_called_once_with(device, {"hotfogon": False})
            send_command.reset_mock()
            warm_mist.turn_on()
            send_command.assert_called_once_with(device, {"hotfogon": True})

    def test_HHM015S(self):
        """Load HHM015S (HM755S) humidifier and test sending commands."""
        with patch(PATCH_SCHEDULE_UPDATE_HA_STATE):
            self.get_devices_file_name = "get_devices_HHM015S.json"
            self.pydreo_manager.load_devices()
            assert len(self.pydreo_manager.devices) == 1

            pydreo_humidifier: PyDreoHumidifier = self.pydreo_manager.devices[0]
            assert pydreo_humidifier.type == "Humidifier"
            assert pydreo_humidifier.humidity == 31
            assert pydreo_humidifier.model == "DR-HHM015S"
            assert pydreo_humidifier.series_name == "HM755S"

            ha_humidifier = humidifier.DreoHumidifierHA(pydreo_humidifier)
            assert ha_humidifier.is_on is False
            assert ha_humidifier.current_humidity == 31
            assert ha_humidifier.target_humidity == 60
            assert ha_humidifier.unique_id is not None
            assert ha_humidifier.name is not None

            # HHM015S has no modes — available_modes should be None (not empty list)
            # and supported_features should not include MODES
            assert ha_humidifier.available_modes is None
            assert not (ha_humidifier.supported_features & HumidifierEntityFeature.MODES)

            # Check to see what numbers are added to humidifiers
            numbers = number.get_entries([pydreo_humidifier])
            self.verify_expected_entities(
                numbers,
                ["Fog Level", "Sleep Target Humidity", "Ambient Light Threshold High", "Ambient Light Threshold Low", "Timer On", "Timer Off"],
            )

            # Check to see what sensors are added
            sensors = sensor.get_entries([pydreo_humidifier])
            self.verify_expected_entities(sensors, ["Filter Active", "Filter Life", "Humidity", "Target Humidity Reached", "Use since cleaning HM"])

            # Check to see what lights are added
            lights = light.get_entries([pydreo_humidifier])
            self.verify_expected_entities(lights, ["Ambient Light"])

            # Check to see what switches are added
            switches = switch.get_entries([pydreo_humidifier])
            self.verify_expected_entities(
                switches, ["Display Light", "Panel Sound", "Schedule"]
            )

            # Check to see what binary sensors are added - water empty
            binary_sensors = binary_sensor.get_entries([pydreo_humidifier])
            assert len(binary_sensors) == 1

    def test_HHM006S(self):
        """Load HHM006S (HM306S) humidifier and test sending commands."""
        with patch(PATCH_SCHEDULE_UPDATE_HA_STATE):
            self.get_devices_file_name = "get_devices_HHM006S.json"
            self.pydreo_manager.load_devices()
            assert len(self.pydreo_manager.devices) == 1

            pydreo_humidifier: PyDreoHumidifier = self.pydreo_manager.devices[0]
            assert pydreo_humidifier.type == "Humidifier"
            assert pydreo_humidifier.humidity == 65
            assert pydreo_humidifier.model == "DR-HHM006S"
            assert pydreo_humidifier.series_name == "HM306S"

            ha_humidifier = humidifier.DreoHumidifierHA(pydreo_humidifier)
            assert ha_humidifier.is_on is False  # Device is off in test data
            assert ha_humidifier.current_humidity == 65
            assert ha_humidifier.target_humidity == 55
            assert ha_humidifier.unique_id is not None
            assert ha_humidifier.name is not None

            # Test modes - HHM006S supports normal/auto/sleep
            assert ha_humidifier.available_modes is not None
            assert len(ha_humidifier.available_modes) == 3
            assert "normal" in ha_humidifier.available_modes
            assert "auto" in ha_humidifier.available_modes
            assert "sleep" in ha_humidifier.available_modes
            assert ha_humidifier.mode == "auto"  # mode=1 in test data

            # Check to see what numbers are added to humidifiers
            numbers = number.get_entries([pydreo_humidifier])
            self.verify_expected_entities(numbers, ["Fog Level", "Sleep Target Humidity"])

            # Check to see what sensors are added
            sensors = sensor.get_entries([pydreo_humidifier])
            self.verify_expected_entities(sensors, ["Filter Active", "Filter Life", "Humidity", "Target Humidity Reached", "Use since cleaning HM"])

            # Check to see what lights are added
            lights = light.get_entries([pydreo_humidifier])
            self.verify_expected_entities(lights, ["Ambient Light"])

            # Check to see what switches are added
            switches = switch.get_entries([pydreo_humidifier])
            self.verify_expected_entities(
                switches, ["Display Light", "Panel Sound", "Schedule"]
            )

            # Check to see what binary sensors are added - water empty
            binary_sensors = binary_sensor.get_entries([pydreo_humidifier])
            assert len(binary_sensors) == 1

    def test_hhm010s_modes(self):
        """Read modes from diagnostics and reports, and send changes from Home Assistant."""
        self.get_devices_file_name = "get_devices_HHM010S.json"
        self.pydreo_manager.load_devices()
        (device,) = self.pydreo_manager.devices
        (entity,) = humidifier.get_entries([device])

        assert entity.supported_features & HumidifierEntityFeature.MODES
        assert entity.available_modes == ["normal", "auto", "sleep"]
        assert entity.mode == "auto"
        assert entity.target_humidity == 55

        reports = call_json.get_response_from_file("hhm010s_mode_reports.json")
        for mode, report in zip(("normal", "sleep", "auto"), reports, strict=True):
            with patch(PATCH_SEND_COMMAND) as send_command, patch(PATCH_SCHEDULE_UPDATE_HA_STATE):
                entity.set_mode(mode)
                send_command.assert_called_once_with(device, {"mode": report["reported"]["mode"]})
            device.handle_server_update(report)
            assert entity.mode == mode
            assert entity.target_humidity == (60 if mode == "sleep" else 55)

    def test_HHM003S_mode_changes(self):
        """Test that HHM003S (HM713S/813S) mode changes call schedule_update_ha_state."""

        self.get_devices_file_name = "get_devices_HHM003S.json"
        self.pydreo_manager.load_devices()
        assert len(self.pydreo_manager.devices) == 1

        pydreo_humidifier: PyDreoHumidifier = self.pydreo_manager.devices[0]
        ha_humidifier = humidifier.DreoHumidifierHA(pydreo_humidifier)

        # Mock _send_command to avoid transport errors
        with patch.object(pydreo_humidifier, "_send_command"):
            # Mock schedule_update_ha_state to verify it's called
            with patch.object(ha_humidifier, "schedule_update_ha_state") as mock_schedule:
                # Test turn_on
                ha_humidifier.turn_on()
                mock_schedule.assert_called()
                mock_schedule.reset_mock()

                # Test turn_off
                ha_humidifier.turn_off()
                mock_schedule.assert_called()
                mock_schedule.reset_mock()

                # Test set_mode
                ha_humidifier.set_mode("sleep")
                mock_schedule.assert_called()
                mock_schedule.reset_mock()

                # Test set_humidity
                ha_humidifier.set_humidity(60)
                mock_schedule.assert_called()

    def test_HHM015S_atm_firmware(self):
        """Load HHM015S (ATM firmware) and verify ambient light entity uses the atm* path."""
        with patch(PATCH_SCHEDULE_UPDATE_HA_STATE):
            self.get_devices_file_name = "get_devices_HHM015S_atm.json"
            self.pydreo_manager.load_devices()
            assert len(self.pydreo_manager.devices) == 1

            pydreo_humidifier: PyDreoHumidifier = self.pydreo_manager.devices[0]
            assert pydreo_humidifier.model == "DR-HHM015S"
            assert pydreo_humidifier.atm_on is True
            assert pydreo_humidifier.atm_mode == "Breath"
            assert pydreo_humidifier.atm_color == 16711680
            assert pydreo_humidifier.atm_brightness == 128

            # Ambient light entity must be created when device uses atm* keys.
            lights = light.get_entries([pydreo_humidifier])
            self.verify_expected_entities(lights, ["Ambient Light"])

            # The light entity must be on (atm_on is True in the fixture).
            ambient_ha = lights[0]
            assert ambient_ha.is_on is True
            # RGB color comes from atm_color (16711680 = 0xFF0000 = red).
            assert ambient_ha.rgb_color == (255, 0, 0)

            # No "Ambient Light Mode" select for ATM firmware: that entity uses the integer
            # rgbmode key (0=humidity indicator, 1=fixed color), which is absent on newer
            # firmware.  The ATM firmware uses the string atmmode key instead, for which
            # no select entity is currently registered.
            # "Mist Level" select is present due to foglevel in device state.
            selects = select.get_entries([pydreo_humidifier])
            self.verify_expected_entities(selects, ["Mist Level"])

    def test_HHM014S_dry_mode_entities(self):
        """Verify dry-mode sensors, Auto Dry switch, and Dry Level select on DR-HHM014S."""
        with patch(PATCH_SCHEDULE_UPDATE_HA_STATE):
            self.get_devices_file_name = "get_devices_HHM014S.json"
            self.pydreo_manager.load_devices()
            (pydreo_humidifier,) = self.pydreo_manager.devices

            pydreo_humidifier.update_state(
                {
                    "poweron": {"state": False, "timestamp": 1798751487},
                    "drystate": {"state": 0, "timestamp": 1798751487},
                    "drytimeleft": {"state": 2640, "timestamp": 1798751487},
                    "drylevel": {"state": 2, "timestamp": 1798751487},
                    "autodryon": {"state": True, "timestamp": 1798751487},
                }
            )

            sensors = sensor.get_entries([pydreo_humidifier])
            dry_time = self.get_entity_by_key(sensors, "Dry Time Left")
            dry_finish = self.get_entity_by_key(sensors, "Dry Finish Time")
            dry_state = self.get_entity_by_key(sensors, "Dry State")
            assert dry_time.native_value == 2640
            assert dry_finish.native_value == datetime.fromtimestamp(1798751487 + 2640, tz=timezone.utc)
            assert dry_state.native_value == 0

            selects = select.get_entries([pydreo_humidifier])
            dry_level = self.get_entity_by_key(selects, "Dry Level")
            assert dry_level.options == ["low", "high"]
            assert dry_level.current_option == "high"

            switches = switch.get_entries([pydreo_humidifier])
            auto_dry = self.get_entity_by_key(switches, "Auto Dry")
            assert auto_dry.is_on is True

            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                dry_level.select_option("low")
                mock_send_command.assert_called_once_with(pydreo_humidifier, {"drylevel": 1})
                mock_send_command.reset_mock()

                auto_dry.turn_off()
                mock_send_command.assert_called_once_with(pydreo_humidifier, {"autodryon": False})

            with patch("custom_components.dreo.pydreo.pydreohumidifier.time.time", return_value=1798753137.4):
                pydreo_humidifier.handle_server_update_base(
                    {REPORTED_KEY: {"drylevel": 1, "drytimeleft": 5400, "autodryon": False}}
                )
            assert dry_level.current_option == "low"
            assert dry_time.native_value == 5400
            assert dry_finish.native_value == datetime.fromtimestamp(1798753137 + 5400, tz=timezone.utc)
            assert auto_dry.is_on is False
