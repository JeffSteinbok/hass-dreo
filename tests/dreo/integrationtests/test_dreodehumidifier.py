"""Integration Tests for Dreo Ceiling Fans"""

# pylint: disable=used-before-assignment
import logging
from unittest.mock import patch
from custom_components.dreo import number
from custom_components.dreo import humidifier
from custom_components.dreo import sensor
from custom_components.dreo import binary_sensor

from .imports import *  # pylint: disable=W0401,W0614
from .integrationtestbase import IntegrationTestBase

PATCH_BASE_PATH = "homeassistant.helpers.entity.Entity"
PATCH_SCHEDULE_UPDATE_HA_STATE = f"{PATCH_BASE_PATH}.schedule_update_ha_state"

logger = logging.getLogger(__name__)
logger.setLevel(logging.DEBUG)


class TestDreoDeHumidifier(IntegrationTestBase):
    """Test Dreo Humidifers class and PyDreo together."""

    def test_HDH002S(self):  # pylint: disable=invalid-name
        """Load dehumidifier and test sending commands."""
        with patch(PATCH_SCHEDULE_UPDATE_HA_STATE):
            self.get_devices_file_name = "get_devices_HDH002S.json"
            self.pydreo_manager.load_devices()
            assert len(self.pydreo_manager.devices) == 1

            pydreo_dehumidifier: PyDreoDehumidifier = self.pydreo_manager.devices[0]
            assert pydreo_dehumidifier.type == "Dehumidifier"
            assert pydreo_dehumidifier.model == "DR-HDH002S"

            ha_humidifier = humidifier.DreoDehumidifierHA(pydreo_dehumidifier)
            assert ha_humidifier.is_on is False
            assert ha_humidifier.current_humidity == 66
            assert ha_humidifier.target_humidity == 50
            assert ha_humidifier.unique_id is not None
            assert ha_humidifier.name is not None

            # Test mode if available
            if ha_humidifier.available_modes:
                assert len(ha_humidifier.available_modes) > 0

            # Verify humidity range
            assert ha_humidifier.min_humidity is not None
            assert ha_humidifier.max_humidity is not None
            assert ha_humidifier.min_humidity <= ha_humidifier.target_humidity <= ha_humidifier.max_humidity

            # Check to see what numbers are added to chef makers
            numbers = number.get_entries([pydreo_dehumidifier])
            self.verify_expected_entities(numbers, ["Target Humidity", "Timer On", "Timer Off"])

            # Check to see what sensors are added - should include Target Humidity
            numbers = number.get_entries([pydreo_dehumidifier])

            # Find the Target Humidity number
            target_humidity_number = None
            for n in numbers:
                if n.entity_description.key == "Target Humidity":
                    target_humidity_number = n
                    break

            assert target_humidity_number is not None, "Target Humidity number should exist"
            assert target_humidity_number.native_value == 50, "Target Humidity number value should be 50"

            # Check sensors
            sensors = sensor.get_entries([pydreo_dehumidifier])
            self.verify_expected_entities(sensors, ["Humidity", "Temperature", "Water Level"])

            # Check water empty binary sensor (derived from error code)
            binary_sensors = binary_sensor.get_entries([pydreo_dehumidifier])
            self.verify_expected_entities(binary_sensors, ["water_empty"])

            water_empty_sensor = self.get_entity_by_key(binary_sensors, "water_empty")
            assert water_empty_sensor is not None, "Water Empty binary sensor should exist for dehumidifier"
            assert water_empty_sensor.is_on is False, "Water Empty should be False when error code wrong=0"

    def test_HDH005S(self):# pylint: disable=invalid-name
        """Load DR-HDH005S dehumidifier and test sending commands."""
        with patch(PATCH_SCHEDULE_UPDATE_HA_STATE):
            self.get_devices_file_name = "get_devices_HDH005S.json"
            self.pydreo_manager.load_devices()
            assert len(self.pydreo_manager.devices) == 1

            pydreo_dehumidifier: PyDreoDehumidifier = self.pydreo_manager.devices[0]
            assert pydreo_dehumidifier.type == "Dehumidifier"
            assert pydreo_dehumidifier.model == "DR-HDH005S"

            ha_humidifier = humidifier.DreoDehumidifierHA(pydreo_dehumidifier)
            assert ha_humidifier.is_on is False
            assert ha_humidifier.current_humidity == 60
            assert ha_humidifier.target_humidity == 55
            assert ha_humidifier.unique_id is not None
            assert ha_humidifier.name is not None

            # Test mode if available
            if ha_humidifier.available_modes:
                assert len(ha_humidifier.available_modes) > 0

            # Verify humidity range
            assert ha_humidifier.min_humidity is not None
            assert ha_humidifier.max_humidity is not None
            assert ha_humidifier.min_humidity <= ha_humidifier.target_humidity <= ha_humidifier.max_humidity

            # Check number entities
            numbers = number.get_entries([pydreo_dehumidifier])
            self.verify_expected_entities(numbers, ["Target Humidity", "Timer On", "Timer Off"])

            # Find the Target Humidity number and verify its value
            target_humidity_number = None
            for n in numbers:
                if n.entity_description.key == "Target Humidity":
                    target_humidity_number = n
                    break

            assert target_humidity_number is not None, "Target Humidity number should exist"
            assert target_humidity_number.native_value == 55, "Target Humidity number value should be 55"

            # Check sensors
            sensors = sensor.get_entries([pydreo_dehumidifier])
            self.verify_expected_entities(sensors, ["Humidity", "Temperature", "Water Level"])

            # Check water empty binary sensor (derived from error code)
            binary_sensors = binary_sensor.get_entries([pydreo_dehumidifier])
            self.verify_expected_entities(binary_sensors, ["water_empty"])

            water_empty_sensor = self.get_entity_by_key(binary_sensors, "water_empty")
            assert water_empty_sensor is not None, "Water Empty binary sensor should exist for dehumidifier"
            assert water_empty_sensor.is_on is False, "Water Empty should be False when error code wrong=0"

    def test_HDH004S(self):  # pylint: disable=invalid-name
        """Load DR-HDH004S (733S/764S) dehumidifier and test HA entities (issue #936)."""
        with patch(PATCH_SCHEDULE_UPDATE_HA_STATE):
            self.get_devices_file_name = "get_devices_HDH004S.json"
            self.pydreo_manager.load_devices()
            assert len(self.pydreo_manager.devices) == 1

            pydreo_dehumidifier: PyDreoDehumidifier = self.pydreo_manager.devices[0]
            assert pydreo_dehumidifier.type == "Dehumidifier"
            assert pydreo_dehumidifier.model == "DR-HDH004S"

            ha_humidifier = humidifier.DreoDehumidifierHA(pydreo_dehumidifier)
            assert ha_humidifier.is_on is True
            assert ha_humidifier.current_humidity == 50
            assert ha_humidifier.target_humidity == 45
            assert ha_humidifier.min_humidity <= ha_humidifier.target_humidity <= ha_humidifier.max_humidity

            numbers = number.get_entries([pydreo_dehumidifier])
            self.verify_expected_entities(numbers, ["Target Humidity", "Timer On", "Timer Off"])
            assert self.get_entity_by_key(numbers, "Target Humidity").native_value == 45

            sensors = sensor.get_entries([pydreo_dehumidifier])
            self.verify_expected_entities(sensors, ["Energy", "Humidity", "Temperature", "Water Level"])
            energy_sensor = self.get_entity_by_key(sensors, "Energy")
            assert energy_sensor.native_value == 433
            assert energy_sensor.native_unit_of_measurement == "Wh"

            binary_sensors = binary_sensor.get_entries([pydreo_dehumidifier])
            self.verify_expected_entities(binary_sensors, ["water_empty"])
            assert self.get_entity_by_key(binary_sensors, "water_empty").is_on is False
