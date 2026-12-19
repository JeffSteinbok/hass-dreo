"""Integration Tests for Dreo Air Purifiers"""

import logging
from unittest.mock import patch
from custom_components.dreo import button, fan, switch, sensor
from .imports import *
from .integrationtestbase import IntegrationTestBase, PATCH_SEND_COMMAND

PATCH_BASE_PATH = "homeassistant.helpers.entity.Entity"
PATCH_SCHEDULE_UPDATE_HA_STATE = f"{PATCH_BASE_PATH}.schedule_update_ha_state"

logger = logging.getLogger(__name__)
logger.setLevel(logging.DEBUG)


class TestDreoAirPurifier(IntegrationTestBase):
    """Test Dreo Air Purifiers and PyDreo together."""

    def test_HAP002S(self):
        """Load HAP002S air purifier (Macro Pro S) and test HA entity."""
        with patch(PATCH_SCHEDULE_UPDATE_HA_STATE):
            self.get_devices_file_name = "get_devices_HAP002S.json"
            self.pydreo_manager.load_devices()
            assert len(self.pydreo_manager.devices) == 1

            pydreo_ap = self.pydreo_manager.devices[0]
            assert pydreo_ap.type == "Air Purifier"
            assert pydreo_ap.model == "DR-HAP002S"
            assert pydreo_ap.series_name == "Macro Pro S"
            assert pydreo_ap.speed_range == (1, 18)
            assert pydreo_ap.preset_modes == ["manual"]

            ha_fan = fan.DreoFanHA(pydreo_ap)
            assert ha_fan.speed_count == 18
            assert ha_fan.unique_id is not None
            assert ha_fan.name is not None
            assert ha_fan.preset_modes == ["manual"]

            # Test turn on/off (fan starts ON in fixture, so turn off first)
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.turn_off()
                mock_send_command.assert_called_once_with(pydreo_ap, {POWERON_KEY: False})
            pydreo_ap.handle_server_update({REPORTED_KEY: {POWERON_KEY: False}})

            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.turn_on()
                mock_send_command.assert_called_once_with(pydreo_ap, {POWERON_KEY: True})
            pydreo_ap.handle_server_update({REPORTED_KEY: {POWERON_KEY: True}})

            # Test speed (1-18 range); fan off so turn_on fires too
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.set_percentage(100)
                mock_send_command.assert_any_call(pydreo_ap, {WINDLEVEL_KEY: 18})

            # Test entity inventory
            switches = switch.get_entries([pydreo_ap])
            self.verify_expected_entities(switches, ["Child Lock", "Display Auto Off", "Panel Sound"])
            sensors = sensor.get_entries([pydreo_ap])
            self.verify_expected_entities(sensors, ["Air Quality Level"])

    def test_HAP003S(self):
        """Load HAP003S air purifier (Macro Max S) — original revision ("meidi" MCU)."""
        with patch(PATCH_SCHEDULE_UPDATE_HA_STATE):
            self.get_devices_file_name = "get_devices_HAP003S.json"
            self.pydreo_manager.load_devices()
            assert len(self.pydreo_manager.devices) == 1

            pydreo_ap = self.pydreo_manager.devices[0]
            assert pydreo_ap.type == "Air Purifier"
            assert pydreo_ap.model == "DR-HAP003S"
            assert pydreo_ap.series_name == "Macro Max S"
            assert pydreo_ap.speed_range == (1, 18)
            assert pydreo_ap.preset_modes == ["auto", "manual", "sleep", "turbo"]
            # Original revision ("meidi" MCU) must NOT have auto-silent remapping
            assert pydreo_ap._auto_mode_uses_auto_silent is False

            ha_fan = fan.DreoFanHA(pydreo_ap)
            assert ha_fan.speed_count == 18
            assert ha_fan.unique_id is not None
            assert ha_fan.name is not None
            assert ha_fan.preset_modes == ["auto", "manual", "sleep", "turbo"]

            # Test turn on/off
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.turn_on()
                mock_send_command.assert_called_once_with(pydreo_ap, {POWERON_KEY: True})
            pydreo_ap.handle_server_update({REPORTED_KEY: {POWERON_KEY: True}})

            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.turn_off()
                mock_send_command.assert_called_once_with(pydreo_ap, {POWERON_KEY: False})
            pydreo_ap.handle_server_update({REPORTED_KEY: {POWERON_KEY: False}})

            # Restore ON state via state update (no command sent) before testing preset mode
            pydreo_ap.handle_server_update({REPORTED_KEY: {POWERON_KEY: True}})
            pydreo_ap.handle_server_update({REPORTED_KEY: {WIND_MODE_KEY: "sleep"}})

            # Original revision must send "auto" unchanged
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.set_preset_mode("auto")
                mock_send_command.assert_called_once_with(pydreo_ap, {WIND_MODE_KEY: "auto"})
            pydreo_ap.handle_server_update({REPORTED_KEY: {WIND_MODE_KEY: "auto"}})

            # Other modes must pass through unchanged
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.set_preset_mode("sleep")
                mock_send_command.assert_called_once_with(pydreo_ap, {WIND_MODE_KEY: "sleep"})

            # Test entity inventory
            # Original revision uses ledalwayson → Display Auto Off switch; no pm25 sensor.
            switches = switch.get_entries([pydreo_ap])
            self.verify_expected_entities(switches, ["Child Lock", "Display Auto Off", "Panel Sound"])
            sensors = sensor.get_entries([pydreo_ap])
            self.verify_expected_entities(sensors, ["Air Quality Level"])

    def test_HAP003S_2(self):
        """Load HAP003S air purifier (Macro Max S/AS) — newer "midea" MCU revision."""
        with patch(PATCH_SCHEDULE_UPDATE_HA_STATE):
            self.get_devices_file_name = "get_devices_HAP003S_2.json"
            self.pydreo_manager.load_devices()
            assert len(self.pydreo_manager.devices) == 1

            pydreo_ap = self.pydreo_manager.devices[0]
            assert pydreo_ap.type == "Air Purifier"
            assert pydreo_ap.model == "DR-HAP003S"
            assert pydreo_ap.series_name == "Macro Max S/AS"
            assert pydreo_ap.speed_range == (1, 18)
            assert pydreo_ap.preset_modes == ["auto", "manual", "sleep", "turbo"]
            # Newer "midea" MCU revision must have auto-silent remapping enabled
            assert pydreo_ap._auto_mode_uses_auto_silent is True

            ha_fan = fan.DreoFanHA(pydreo_ap)
            assert ha_fan.speed_count == 18
            assert ha_fan.unique_id is not None
            assert ha_fan.name is not None
            assert ha_fan.preset_modes == ["auto", "manual", "sleep", "turbo"]

            # Test turn on/off
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.turn_on()
                mock_send_command.assert_called_once_with(pydreo_ap, {POWERON_KEY: True})
            pydreo_ap.handle_server_update({REPORTED_KEY: {POWERON_KEY: True}})

            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.turn_off()
                mock_send_command.assert_called_once_with(pydreo_ap, {POWERON_KEY: False})
            pydreo_ap.handle_server_update({REPORTED_KEY: {POWERON_KEY: False}})

            # Restore ON state via state update (no command sent) before testing preset mode
            pydreo_ap.handle_server_update({REPORTED_KEY: {POWERON_KEY: True}})
            pydreo_ap.handle_server_update({REPORTED_KEY: {WIND_MODE_KEY: "sleep"}})

            # Newer revision must remap "auto" preset command to "auto-silent"
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.set_preset_mode("auto")
                mock_send_command.assert_called_once_with(pydreo_ap, {WIND_MODE_KEY: "auto-silent"})
            pydreo_ap.handle_server_update({REPORTED_KEY: {WIND_MODE_KEY: "auto-silent"}})

            # Other modes must pass through unchanged
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.set_preset_mode("sleep")
                mock_send_command.assert_called_once_with(pydreo_ap, {WIND_MODE_KEY: "sleep"})

            # Test entity inventory
            # Newer revision uses lightmode (not ledalwayson) so no Display Auto Off switch is
            # created.  The firmware also exposes pm25 air quality data, adding a PM2.5 sensor.
            switches = switch.get_entries([pydreo_ap])
            self.verify_expected_entities(switches, ["Child Lock", "Panel Sound"])
            sensors = sensor.get_entries([pydreo_ap])
            self.verify_expected_entities(sensors, ["Air Quality Level", "pm25"])

    def test_HAP003S_3(self):
        """Load HAP003S air purifier (Macro Max S/AS) — newer "001" MCU revision."""
        with patch(PATCH_SCHEDULE_UPDATE_HA_STATE):
            self.get_devices_file_name = "get_devices_HAP003S_3.json"
            self.pydreo_manager.load_devices()
            assert len(self.pydreo_manager.devices) == 1

            pydreo_ap = self.pydreo_manager.devices[0]
            assert pydreo_ap.type == "Air Purifier"
            assert pydreo_ap.model == "DR-HAP003S"
            assert pydreo_ap.series_name == "Macro Max S/AS"
            assert pydreo_ap.speed_range == (1, 18)
            assert pydreo_ap.preset_modes == ["auto", "manual", "sleep", "turbo"]
            # Newer "001" MCU revision must have auto-silent remapping enabled
            assert pydreo_ap._auto_mode_uses_auto_silent is True

            ha_fan = fan.DreoFanHA(pydreo_ap)
            assert ha_fan.speed_count == 18
            assert ha_fan.unique_id is not None
            assert ha_fan.name is not None
            assert ha_fan.preset_modes == ["auto", "manual", "sleep", "turbo"]

            # Test turn on/off
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.turn_on()
                mock_send_command.assert_called_once_with(pydreo_ap, {POWERON_KEY: True})
            pydreo_ap.handle_server_update({REPORTED_KEY: {POWERON_KEY: True}})

            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.turn_off()
                mock_send_command.assert_called_once_with(pydreo_ap, {POWERON_KEY: False})
            pydreo_ap.handle_server_update({REPORTED_KEY: {POWERON_KEY: False}})

            # Restore ON state via state update (no command sent) before testing preset mode
            pydreo_ap.handle_server_update({REPORTED_KEY: {POWERON_KEY: True}})
            pydreo_ap.handle_server_update({REPORTED_KEY: {WIND_MODE_KEY: "sleep"}})

            # Newer revision must remap "auto" preset command to "auto-silent"
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.set_preset_mode("auto")
                mock_send_command.assert_called_once_with(pydreo_ap, {WIND_MODE_KEY: "auto-silent"})
            pydreo_ap.handle_server_update({REPORTED_KEY: {WIND_MODE_KEY: "auto-silent"}})

            # Other modes must pass through unchanged
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.set_preset_mode("sleep")
                mock_send_command.assert_called_once_with(pydreo_ap, {WIND_MODE_KEY: "sleep"})

            # Test entity inventory
            # Newer revision uses lightmode so no Display Auto Off switch is created, and adds a pm25 sensor.
            switches = switch.get_entries([pydreo_ap])
            self.verify_expected_entities(switches, ["Child Lock", "Panel Sound"])
            sensors = sensor.get_entries([pydreo_ap])
            self.verify_expected_entities(sensors, ["Air Quality Level", "pm25"])

    def test_HAP003S_4(self):
        """Load HAP003S air purifier (Macro Max S/AS) with the "SC95F8616B-2/US" MCU (issue #957)."""
        with patch(PATCH_SCHEDULE_UPDATE_HA_STATE):
            self.get_devices_file_name = "get_devices_HAP003S_4.json"
            self.pydreo_manager.load_devices()
            assert len(self.pydreo_manager.devices) == 1

            pydreo_ap = self.pydreo_manager.devices[0]
            assert pydreo_ap.model == "DR-HAP003S"
            assert pydreo_ap.series_name == "Macro Max S/AS"

            ha_fan = fan.DreoFanHA(pydreo_ap)
            assert ha_fan.speed_count == 18
            assert ha_fan.preset_modes == ["auto", "manual", "sleep", "turbo"]
            assert ha_fan.preset_mode == "auto"

            # The device rejects plain "auto" with 500003; "auto-regular" switches it to auto.
            pydreo_ap.handle_server_update({REPORTED_KEY: {WIND_MODE_KEY: "turbo"}})
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.set_preset_mode("auto")
                mock_send_command.assert_called_once_with(pydreo_ap, {WIND_MODE_KEY: "auto-regular"})
            pydreo_ap.handle_server_update({REPORTED_KEY: {WIND_MODE_KEY: "auto-regular"}})
            assert ha_fan.preset_mode == "auto"

            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.set_preset_mode("sleep")
                mock_send_command.assert_called_once_with(pydreo_ap, {WIND_MODE_KEY: "sleep"})

    def test_HAP005S(self):
        """Load HAP005S air purifier (Macro AP505S) and test HA entity."""
        with patch(PATCH_SCHEDULE_UPDATE_HA_STATE):
            self.get_devices_file_name = "get_devices_HAP005S.json"
            self.pydreo_manager.load_devices()
            assert len(self.pydreo_manager.devices) == 1

            pydreo_ap = self.pydreo_manager.devices[0]
            assert pydreo_ap.type == "Air Purifier"
            assert pydreo_ap.model == "DR-HAP005S"
            assert pydreo_ap.series_name == "Macro AP505S"
            assert pydreo_ap.speed_range == (1, 4)
            assert pydreo_ap.preset_modes == ["manual"]

            ha_fan = fan.DreoFanHA(pydreo_ap)
            assert ha_fan.speed_count == 4
            assert ha_fan.unique_id is not None
            assert ha_fan.name is not None

            # Test turn on/off
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.turn_on()
                mock_send_command.assert_called_once_with(pydreo_ap, {POWERON_KEY: True})
            pydreo_ap.handle_server_update({REPORTED_KEY: {POWERON_KEY: True}})

            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.turn_off()
                mock_send_command.assert_called_once_with(pydreo_ap, {POWERON_KEY: False})
            pydreo_ap.handle_server_update({REPORTED_KEY: {POWERON_KEY: False}})

            # Test entity inventory
            switches = switch.get_entries([pydreo_ap])
            self.verify_expected_entities(switches, ["Child Lock", "Display Auto Off", "Panel Sound"])
            sensors = sensor.get_entries([pydreo_ap])
            self.verify_expected_entities(sensors, ["Air Purifier Filter Life", "Air Quality Level", "pm25"])
            self.verify_expected_entities(button.get_entries([pydreo_ap]), ["Reset Filter"])

    def test_HAP007S(self):
        """Load HAP007S (337S/337AS) air purifier with empty controlsConf and test HA entities."""
        with patch(PATCH_SCHEDULE_UPDATE_HA_STATE):
            self.get_devices_file_name = "get_devices_HAP007S.json"
            self.pydreo_manager.load_devices()
            assert len(self.pydreo_manager.devices) == 1

            pydreo_ap = self.pydreo_manager.devices[0]
            assert pydreo_ap.type == "Air Purifier"
            assert pydreo_ap.model == "DR-HAP007S"
            assert pydreo_ap.series_name == "337S/337AS"
            assert pydreo_ap.speed_range == (1, 4)
            assert pydreo_ap.preset_modes == ["auto", "manual", "sleep", "turbo"]

            ha_fan = fan.DreoFanHA(pydreo_ap)
            assert ha_fan.speed_count == 4
            assert ha_fan.preset_modes == ["auto", "manual", "sleep", "turbo"]

            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.set_percentage(25)
                mock_send_command.assert_called_once_with(pydreo_ap, {WINDLEVEL_KEY: 1})

            # Selecting "auto" must send "auto-regular"; the device rejects plain "auto"
            pydreo_ap.handle_server_update({REPORTED_KEY: {WIND_MODE_KEY: "sleep"}})
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.set_preset_mode("auto")
                mock_send_command.assert_called_once_with(pydreo_ap, {WIND_MODE_KEY: "auto-regular"})
            pydreo_ap.handle_server_update({REPORTED_KEY: {WIND_MODE_KEY: "auto-regular"}})
            assert ha_fan.preset_mode == "auto"

            # Filter life (percent, matches the Dreo app) and PM2.5 sensors
            sensors = sensor.get_entries([pydreo_ap])
            self.verify_expected_entities(sensors, ["Air Purifier Filter Life", "Air Quality Level", "pm25"])
            filter_life = self.get_entity_by_key(sensors, "Air Purifier Filter Life")
            assert filter_life.native_value == 89
            self.verify_expected_entities(button.get_entries([pydreo_ap]), ["Reset Filter"])

    def test_HAP009S(self):
        """Load HAP009S air purifier with empty controlsConf and test HA fan entity."""
        with patch(PATCH_SCHEDULE_UPDATE_HA_STATE):
            self.get_devices_file_name = "get_devices_HAP009S.json"
            self.pydreo_manager.load_devices()
            assert len(self.pydreo_manager.devices) == 1

            pydreo_ap = self.pydreo_manager.devices[0]
            assert pydreo_ap.type == "Air Purifier"
            assert pydreo_ap.model == "DR-HAP009S"
            assert pydreo_ap.series_name == "539S/539AS"
            assert pydreo_ap.speed_range == (1, 4)
            assert pydreo_ap.preset_modes == ["auto", "manual", "sleep", "turbo"]

            ha_fan = fan.DreoFanHA(pydreo_ap)
            assert ha_fan.speed_count == 4
            assert ha_fan.unique_id is not None
            assert ha_fan.name is not None
            assert ha_fan.preset_modes == ["auto", "manual", "sleep", "turbo"]

            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.turn_on()
                mock_send_command.assert_called_once_with(pydreo_ap, {POWERON_KEY: True})
            pydreo_ap.handle_server_update({REPORTED_KEY: {POWERON_KEY: True}})

            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.set_percentage(100)
                mock_send_command.assert_called_once_with(pydreo_ap, {WINDLEVEL_KEY: 4})

            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.set_preset_mode("sleep")
                mock_send_command.assert_called_once_with(pydreo_ap, {WIND_MODE_KEY: "sleep"})

            # Selecting "auto" must send "auto-regular" — the device rejects plain "auto" (issue #860)
            pydreo_ap.handle_server_update({REPORTED_KEY: {WIND_MODE_KEY: "sleep"}})
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.set_preset_mode("auto")
                mock_send_command.assert_called_once_with(pydreo_ap, {WIND_MODE_KEY: "auto-regular"})

            # The device reports "auto-regular"; HA must surface it as the "auto" preset
            pydreo_ap.handle_server_update({REPORTED_KEY: {WIND_MODE_KEY: "auto-regular"}})
            assert ha_fan.preset_mode == "auto"

    def test_HAP009S_filter_life(self):
        """Expose the read-only 539S percentage from the sanitized #1118 diagnostics."""
        with patch(PATCH_SCHEDULE_UPDATE_HA_STATE):
            self.get_devices_file_name = "get_devices_HAP009S_2.json"
            self.pydreo_manager.load_devices()
            pydreo_ap = self.pydreo_manager.devices[0]

            sensors = sensor.get_entries([pydreo_ap])
            self.verify_expected_entities(sensors, ["Air Purifier Filter Life", "Air Quality Level", "pm25"])
            filter_life = self.get_entity_by_key(sensors, "Air Purifier Filter Life")
            assert filter_life.native_unit_of_measurement == "%"
            assert filter_life.native_value == 98
            assert button.get_entries([pydreo_ap]) == []

            for remaining in (97, 0):
                pydreo_ap.handle_server_update({REPORTED_KEY: {"lifetime": remaining}})
                assert filter_life.native_value == remaining

            # An exhausted filter must still be discovered on a reload.
            pydreo_ap.update_state({"lifetime": {"state": 0}})
            sensors = sensor.get_entries([pydreo_ap])
            assert self.get_entity_by_key(sensors, "Air Purifier Filter Life").native_value == 0

    def test_HAP008S(self):
        """Load HAP008S air purifier with empty controlsConf and test HA fan entity."""
        with patch(PATCH_SCHEDULE_UPDATE_HA_STATE):
            self.get_devices_file_name = "get_devices_HAP008S.json"
            self.pydreo_manager.load_devices()

            pydreo_ap = self.pydreo_manager.devices[0]
            assert pydreo_ap.model == "DR-HAP008S"
            assert pydreo_ap.speed_range == (1, 4)
            assert pydreo_ap.preset_modes == ["auto", "manual", "sleep", "turbo"]

            ha_fan = fan.DreoFanHA(pydreo_ap)
            assert ha_fan.speed_count == 4
            assert ha_fan.preset_modes == ["auto", "manual", "sleep", "turbo"]

            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.set_percentage(100)
                mock_send_command.assert_called_once_with(pydreo_ap, {WINDLEVEL_KEY: 4})

    def test_HAP010S(self):
        """Load HAP010S (530S) air purifier with empty controlsConf and test HA fan entity."""
        with patch(PATCH_SCHEDULE_UPDATE_HA_STATE):
            self.get_devices_file_name = "get_devices_HAP010S.json"
            self.pydreo_manager.load_devices()

            pydreo_ap = self.pydreo_manager.devices[0]
            assert pydreo_ap.model == "DR-HAP010S"
            assert pydreo_ap.speed_range == (1, 4)
            assert pydreo_ap.preset_modes == ["auto", "manual", "sleep", "turbo"]

            ha_fan = fan.DreoFanHA(pydreo_ap)
            # #912 stopped speed_count from crashing on a None speed_range; the hardcoded
            # range is what makes the entity actually controllable.
            assert ha_fan.speed_count == 4
            assert ha_fan.preset_modes == ["auto", "manual", "sleep", "turbo"]
            assert ha_fan.is_on is True

            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.turn_off()
                mock_send_command.assert_called_once_with(pydreo_ap, {POWERON_KEY: False})
            pydreo_ap.handle_server_update({REPORTED_KEY: {POWERON_KEY: False}})

            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.turn_on()
                mock_send_command.assert_called_once_with(pydreo_ap, {POWERON_KEY: True})
            pydreo_ap.handle_server_update({REPORTED_KEY: {POWERON_KEY: True}})

            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                ha_fan.set_percentage(100)
                mock_send_command.assert_called_once_with(pydreo_ap, {WINDLEVEL_KEY: 4})

    def test_HAP010S_filter_life(self):
        """Create the 530S filter life sensor from REST state and apply WebSocket updates."""
        with patch(PATCH_SCHEDULE_UPDATE_HA_STATE):
            self.get_devices_file_name = "get_devices_HAP010S.json"
            self.pydreo_manager.load_devices()
            pydreo_ap = self.pydreo_manager.devices[0]

            sensors = sensor.get_entries([pydreo_ap])
            filter_life = self.get_entity_by_key(sensors, "Air Purifier Filter Life")
            assert filter_life.native_value == 100
            self.verify_expected_entities(button.get_entries([pydreo_ap]), ["Reset Filter"])

            pydreo_ap.handle_server_update({REPORTED_KEY: {"lifetime": 99}})
            assert filter_life.native_value == 99
