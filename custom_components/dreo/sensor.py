"""Support Sensors for some Dreo devices"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
import logging

from .dreobasedevice import DreoBaseDeviceHA
from .pydreo.pydreobasedevice import PyDreoBaseDevice
from .pydreo.constant import MODE_KEY, PM25_KEY, DreoDeviceType


from .haimports import *


from .pydreo.pydreochefmaker import (
    MODE_OFF,
    MODE_CONFIGURING,
    MODE_COOKING,
    MODE_STANDBY,
    MODE_PAUSED,
    MODE_COMPLETE,
)

from .pydreo.pydreoheater import FAULT_OPTIONS as HEATER_FAULT_OPTIONS

from .pydreo.pydreohumidifier import (
    WORKTIME_KEY,
    FILTERTIME_KEY,
    FILTERON_KEY,
    SUSPEND_KEY,
    DRYSTATE_KEY,
    DRYTIMELEFT_KEY,
    WATER_LEVEL_OK,
    WATER_LEVEL_EMPTY,
    WATER_LEVEL_STATUS_KEY,
)

_LOGGER = logging.getLogger(__name__)


@dataclass
class DreoSensorEntityDescription(SensorEntityDescription):
    """Describe Dreo sensor entity."""

    value_fn: Callable[[DreoBaseDeviceHA], StateType] = None
    exists_fn: Callable[[DreoBaseDeviceHA], bool] = None
    native_unit_of_measurement_fn: Callable[[DreoBaseDeviceHA], str] = None
    attrs_fn: Callable[[DreoBaseDeviceHA], dict] = None


SENSORS: tuple[DreoSensorEntityDescription, ...] = (
    DreoSensorEntityDescription(
        key="Temperature",
        translation_key="temperature",
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfTemperature.FAHRENHEIT,
        value_fn=lambda device: device.temperature,
        exists_fn=lambda device: (
            (device.type not in {DreoDeviceType.HEATER, DreoDeviceType.AIR_CONDITIONER}) and device.is_feature_supported("temperature")
        ),
    ),
    DreoSensorEntityDescription(
        key="Humidity",
        translation_key="humidity",
        device_class=SensorDeviceClass.HUMIDITY,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement_fn=lambda device: "%",
        value_fn=lambda device: device.humidity,
        exists_fn=lambda device: device.is_feature_supported("humidity"),
    ),
    DreoSensorEntityDescription(
        key="Use since cleaning",
        translation_key="use_hours",
        device_class=SensorDeviceClass.DURATION,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement_fn=lambda device: "h",
        value_fn=lambda device: device.work_time,
        exists_fn=lambda device: device.is_feature_supported("work_time"),
    ),
    DreoSensorEntityDescription(
        key="Target temp reached",
        translation_key="reach_target_temp",
        device_class=SensorDeviceClass.ENUM,
        options=["yes", "no"],
        value_fn=lambda device: device.temp_target_reached,
        exists_fn=lambda device: device.is_feature_supported("temp_target_reached"),
    ),
    DreoSensorEntityDescription(
        key="Status",
        translation_key="status",
        device_class=SensorDeviceClass.ENUM,
        options=[MODE_STANDBY, MODE_CONFIGURING, MODE_COOKING, MODE_OFF, MODE_PAUSED, MODE_COMPLETE],
        value_fn=lambda device: device.mode,
        exists_fn=lambda device: (device.type in {DreoDeviceType.CHEF_MAKER}) and device.is_feature_supported(MODE_KEY),
    ),
    DreoSensorEntityDescription(
        key="Cook end time",
        translation_key="cook_end_time",
        device_class=SensorDeviceClass.TIMESTAMP,
        value_fn=lambda device: device.cook_end_time,
        exists_fn=lambda device: device.type in {DreoDeviceType.CHEF_MAKER},
    ),
    DreoSensorEntityDescription(
        key="pm25",
        translation_key="pm25",
        device_class=SensorDeviceClass.PM25,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=MICROGRAMS_PER_CUBIC_METER,
        value_fn=lambda device: device.pm25,
        exists_fn=lambda device: device.is_feature_supported(PM25_KEY),
    ),
    DreoSensorEntityDescription(
        key="Air Quality Level",
        translation_key="air_quality_level",
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:air-filter",
        value_fn=lambda device: device.air_quality_level,
        exists_fn=lambda device: (device.type in {DreoDeviceType.AIR_PURIFIER}) and device.is_feature_supported("air_quality_level"),
    ),
    DreoSensorEntityDescription(
        key="Water Level",
        translation_key="water",
        device_class=SensorDeviceClass.ENUM,
        options=[WATER_LEVEL_OK, WATER_LEVEL_EMPTY],
        value_fn=lambda device: device.water_level,
        exists_fn=lambda device: (device.type != DreoDeviceType.HUMIDIFIER) and device.is_feature_supported(WATER_LEVEL_STATUS_KEY),
    ),
    DreoSensorEntityDescription(
        # Cumulative watt-hours reported by the device ("wh"). total_increasing lets Home Assistant treat a counter that starts over as a new cycle.
        key="Energy",
        translation_key="energy",
        device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.TOTAL_INCREASING,
        native_unit_of_measurement=UnitOfEnergy.WATT_HOUR,
        value_fn=lambda device: device.energy_wh,
        exists_fn=lambda device: (device.type == DreoDeviceType.DEHUMIDIFIER) and device.is_feature_supported("energy_wh"),
    ),
    DreoSensorEntityDescription(
        key="Use since cleaning HM",
        translation_key="use_hours_hm",
        device_class=SensorDeviceClass.DURATION,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement_fn=lambda device: "h",
        value_fn=lambda device: device.worktime,
        exists_fn=lambda device: (device.type in {DreoDeviceType.HUMIDIFIER}) and device.is_feature_supported(WORKTIME_KEY),
    ),
    DreoSensorEntityDescription(
        key="Filter Life",
        translation_key="filter_life",
        icon="mdi:air-filter",
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement_fn=lambda device: "%",
        value_fn=lambda device: device.filtertime,
        exists_fn=lambda device: (device.type in {DreoDeviceType.HUMIDIFIER}) and device.is_feature_supported(FILTERTIME_KEY),
    ),
    DreoSensorEntityDescription(
        key="Air Purifier Filter Life",
        translation_key="filter_life",
        icon="mdi:air-filter",
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement_fn=lambda device: "%",
        value_fn=lambda device: device.filter_life,
        exists_fn=lambda device: (device.type in {DreoDeviceType.AIR_PURIFIER}) and device.is_feature_supported("filter_life"),
    ),
    DreoSensorEntityDescription(
        # Opt-in: confirmed on DR-HHM014S only; not yet verified on other humidifier models.
        key="Water Level Percent",
        translation_key="water_level_percent",
        icon="mdi:water-percent",
        state_class=SensorStateClass.MEASUREMENT,
        entity_registry_enabled_default=False,
        native_unit_of_measurement_fn=lambda device: "%",
        value_fn=lambda device: device.water_level_percent,
        exists_fn=lambda device: (device.type in {DreoDeviceType.HUMIDIFIER}) and device.is_feature_supported("water_level_percent"),
    ),
    DreoSensorEntityDescription(
        key="Filter Active",
        translation_key="filter_active",
        icon="mdi:filter-check",
        device_class=SensorDeviceClass.ENUM,
        options=["active", "inactive"],
        value_fn=lambda device: None if device.filteron is None else ("active" if device.filteron else "inactive"),
        exists_fn=lambda device: (device.type in {DreoDeviceType.HUMIDIFIER}) and device.is_feature_supported(FILTERON_KEY),
    ),
    DreoSensorEntityDescription(
        key="Target Humidity Reached",
        translation_key="target_humidity_reached",
        icon="mdi:water-check",
        device_class=SensorDeviceClass.ENUM,
        options=["yes", "no"],
        value_fn=lambda device: None if device.suspend is None else ("yes" if device.suspend else "no"),
        exists_fn=lambda device: (device.type in {DreoDeviceType.HUMIDIFIER, DreoDeviceType.EVAPORATIVE_COOLER}) and device.is_feature_supported(SUSPEND_KEY),
    ),
    DreoSensorEntityDescription(
        key="Dry Time Left",
        translation_key="dry_time_left",
        icon="mdi:timer-sand",
        device_class=SensorDeviceClass.DURATION,
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        native_unit_of_measurement=UnitOfTime.SECONDS,
        suggested_unit_of_measurement=UnitOfTime.MINUTES,
        suggested_display_precision=0,
        value_fn=lambda device: device.drytimeleft,
        exists_fn=lambda device: device.type == DreoDeviceType.HUMIDIFIER and device.is_feature_supported(DRYTIMELEFT_KEY),
    ),
    DreoSensorEntityDescription(
        key="Dry Finish Time",
        translation_key="dry_finish_time",
        icon="mdi:clock-end",
        device_class=SensorDeviceClass.TIMESTAMP,
        value_fn=lambda device: device.dry_finish_time,
        exists_fn=lambda device: device.type == DreoDeviceType.HUMIDIFIER and device.is_feature_supported(DRYTIMELEFT_KEY),
    ),
    DreoSensorEntityDescription(
        # Opt-in diagnostic: raw device drystate integer until all firmware state codes are confirmed.
        key="Dry State",
        translation_key="dry_state",
        icon="mdi:fan-auto",
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=lambda device: device.drystate,
        exists_fn=lambda device: device.type == DreoDeviceType.HUMIDIFIER and device.is_feature_supported(DRYSTATE_KEY),
    ),
    DreoSensorEntityDescription(
        key="People Detected",
        translation_key="people_detected",
        icon="mdi:account-multiple",
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda device: device.people_detected,
        exists_fn=lambda device: device.is_feature_supported("people_detected"),
    ),
    DreoSensorEntityDescription(
        key="Follow Me Angle",
        translation_key="follow_me_angle",
        icon="mdi:angle-acute",
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement_fn=lambda device: "°",
        value_fn=lambda device: device.follow_me_angle,
        exists_fn=lambda device: device.is_feature_supported("follow_me_angle"),
    ),
    DreoSensorEntityDescription(
        # Heater safety faults (issue #979): tip-over (P4) is mapped; other codes read "other" with the raw code attached.
        key="Fault",
        translation_key="heater_fault",
        icon="mdi:alert-circle-outline",
        device_class=SensorDeviceClass.ENUM,
        entity_category=EntityCategory.DIAGNOSTIC,
        options=HEATER_FAULT_OPTIONS,
        value_fn=lambda device: device.fault,
        exists_fn=lambda device: (device.type == DreoDeviceType.HEATER) and device.is_feature_supported("fault_code"),
        attrs_fn=lambda device: {"fault_code": device.fault_code},
    ),
)


def get_entries(pydreo_devices: list[PyDreoBaseDevice]) -> list[DreoSensorHA]:
    """Add Sensor entries for Dreo devices."""
    sensor_ha_collection: list[DreoSensorHA] = []

    for pydreo_device in pydreo_devices:
        _LOGGER.debug("get_entries: Adding Sensors for %s", pydreo_device.name)
        sensor_keys: list[str] = []

        for sensor_definition in SENSORS:
            _LOGGER.debug("get_entries: checking exists fn: %s on %s", sensor_definition.key, pydreo_device.name)

            if sensor_definition.exists_fn(pydreo_device):
                if sensor_definition.key in sensor_keys:
                    _LOGGER.error("get_entries: Duplicate sensor key %s", sensor_definition.key)
                    continue

                _LOGGER.debug("get_entries: Adding Sensor %s", sensor_definition.key)
                sensor_keys.append(sensor_definition.key)

                sensor_ha_collection.append(DreoSensorHA(pydreo_device, sensor_definition))

    return sensor_ha_collection


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the Dreo Sensor platform."""
    _LOGGER.info("get_entries: Starting Dreo Sensor Platform")

    devices = config_entry.runtime_data.devices

    async_add_entities(get_entries(devices))


class DreoSensorHA(DreoBaseDeviceHA, SensorEntity):
    """Representation of a sensor describing a read-only property of a Dreo device."""

    def __init__(self, pyDreoDevice: PyDreoBaseDevice, description: DreoSensorEntityDescription) -> None:
        super().__init__(pyDreoDevice)
        self.device = pyDreoDevice

        # Note this is a "magic" HA property.  Don't rename
        self.entity_description = description
        # Use has_entity_name + translation_key so the entity name (and, where
        # provided, state values) are localized from the translations/*.json files.
        # The base class sets _attr_name to the device name; delete it so the
        # translation_key on the entity description is used instead.
        self._attr_has_entity_name = True
        del self._attr_name
        self._attr_unique_id = f"{super().unique_id}-{description.key}"
        if description.native_unit_of_measurement_fn is not None:
            self._attr_native_unit_of_measurement = description.native_unit_of_measurement_fn(self.device)
        if description.options is not None:
            self._attr_options = description.options

        _LOGGER.info("new DreoSensorHA instance(%s), unique ID %s", description.translation_key, self._attr_unique_id)

    def __repr__(self):
        # Representation string of object.
        return f"<{self.__class__.__name__}:{self.entity_description}"

    @property
    def native_value(self) -> StateType:
        """Return the state of the sensor."""
        return self.entity_description.value_fn(self.device)

    @property
    def extra_state_attributes(self) -> dict | None:
        """Return extra attributes, for sensors that define them."""
        if self.entity_description.attrs_fn is None:
            return None
        return self.entity_description.attrs_fn(self.device)
