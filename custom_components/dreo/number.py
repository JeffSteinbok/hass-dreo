"""Support additional Numbers for some Dreo devices"""

from __future__ import annotations
from collections.abc import Callable
from dataclasses import dataclass
import logging

from .haimports import *
from .pydreo.pydreobasedevice import PyDreoBaseDevice
from .pydreo.constant import DreoDeviceType, TIMER_MAX_MINUTES
from .dreobasedevice import DreoBaseDeviceHA


_LOGGER = logging.getLogger(__name__)


@dataclass
class DreoNumberEntityDescription(NumberEntityDescription):
    """Describe Dreo Number entity."""

    attr_name: str = None
    icon: str = None
    exists_fn: Callable[[PyDreoBaseDevice], bool] = None

    def __repr__(self):
        # Representation string of object.
        return f"<{self.__class__.__name__}:{self.attr_name}:{self.key}>"


NUMBERS: tuple[DreoNumberEntityDescription, ...] = (
    # Diagnostic: runtime-tune fixedconf settle for models that declare it
    # (e.g. DR-HPF017S). Disabled by default; pair with Angle Settle Pending.
    # key is snake_case so unique_id tokens stay machine-friendly.
    DreoNumberEntityDescription(
        key="fixed_conf_settle_seconds",
        translation_key="fixed_conf_settle_seconds",
        attr_name="fixed_conf_settle_seconds",
        icon="mdi:timer-outline",
        native_min_value=0,
        native_max_value=30,
        native_step=0.5,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        exists_fn=lambda device: device.is_feature_supported("fixed_conf_settle_seconds"),
    ),
    DreoNumberEntityDescription(
        key="Horizontal Angle",
        translation_key="horizontal_angle",
        attr_name="horizontal_angle",
        icon="mdi:angle-acute",
        native_min_value=-60,
        native_max_value=60,
        native_step=5,
        exists_fn=lambda device: device.is_feature_supported("horizontal_angle"),
    ),
    DreoNumberEntityDescription(
        key="Vertical Angle",
        translation_key="vertical_angle",
        attr_name="vertical_angle",
        icon="mdi:angle-acute",
        native_min_value=0,
        native_max_value=90,
        native_step=5,
        exists_fn=lambda device: device.is_feature_supported("vertical_angle"),
    ),
    DreoNumberEntityDescription(
        key="Horizontal Oscillation Angle Left",
        translation_key="horizontal_osc_angle_left",
        attr_name="horizontal_osc_angle_left",
        icon="mdi:vector-radius",
        native_min_value=-60,
        native_max_value=60,
        native_step=5,
        exists_fn=lambda device: device.is_feature_supported("horizontal_osc_angle_left"),
    ),
    DreoNumberEntityDescription(
        key="Horizontal Oscillation Angle Right",
        translation_key="horizontal_osc_angle_right",
        attr_name="horizontal_osc_angle_right",
        icon="mdi:vector-radius",
        native_min_value=-60,
        native_max_value=60,
        native_step=5,
        exists_fn=lambda device: device.is_feature_supported("horizontal_osc_angle_right"),
    ),
    DreoNumberEntityDescription(
        key="Vertical Oscillation Angle Top",
        translation_key="vertical_osc_angle_top",
        attr_name="vertical_osc_angle_top",
        icon="mdi:vector-radius",
        native_min_value=0,
        native_max_value=90,
        native_step=5,
        exists_fn=lambda device: device.is_feature_supported("vertical_osc_angle_top"),
    ),
    DreoNumberEntityDescription(
        key="Vertical Oscillation Angle Bottom",
        translation_key="vertical_osc_angle_bottom",
        attr_name="vertical_osc_angle_bottom",
        icon="mdi:vector-radius",
        native_min_value=0,
        native_max_value=90,
        native_step=5,
        exists_fn=lambda device: device.is_feature_supported("vertical_osc_angle_bottom"),
    ),
    DreoNumberEntityDescription(
        key="Oscillation Angle",
        translation_key="osc_angle",
        attr_name="shakehorizonangle",
        icon="mdi:angle-acute",
        native_min_value=30,
        native_max_value=120,
        native_step=30,
        exists_fn=lambda device: device.is_feature_supported("shakehorizonangle"),
    ),
    DreoNumberEntityDescription(
        key="Horizontal Oscillation Angle",
        translation_key="horizontal_oscillation_angle",
        attr_name="horizontal_oscillation_angle",
        icon="mdi:angle-acute",
        native_min_value=-60,
        native_max_value=60,
        native_step=5,
        exists_fn=lambda device: device.is_feature_supported("horizontal_oscillation_angle"),
    ),
    DreoNumberEntityDescription(
        key="Vertical Oscillation Angle",
        translation_key="vertical_oscillation_angle",
        attr_name="vertical_oscillation_angle",
        icon="mdi:angle-acute",
        native_min_value=0,
        native_max_value=90,
        native_step=5,
        exists_fn=lambda device: device.is_feature_supported("vertical_oscillation_angle"),
    ),
    DreoNumberEntityDescription(
        key="Target Humidity",
        translation_key="target_humidity",
        attr_name="target_humidity",
        icon="mdi:water-percent",
        native_min_value=40,
        native_max_value=90,
        exists_fn=lambda device: device.type != DreoDeviceType.HUMIDIFIER and device.is_feature_supported("target_humidity"),
    ),
    DreoNumberEntityDescription(
        key="Fog Level",
        translation_key="fog_level",
        attr_name="fog_level",
        icon="mdi:weather-fog",
        native_min_value=0,
        native_max_value=6,
        native_step=1,
        exists_fn=lambda device: device.is_feature_supported("fog_level"),
    ),
    DreoNumberEntityDescription(
        key="Sleep Target Humidity",
        translation_key="sleep_target_humidity",
        attr_name="sleep_target_humidity",
        icon="mdi:water-percent",
        native_min_value=30,
        native_max_value=90,
        native_step=1,
        exists_fn=lambda device: device.type == DreoDeviceType.HUMIDIFIER and device.is_feature_supported("sleep_target_humidity"),
    ),
    DreoNumberEntityDescription(
        key="Ambient Light Threshold Low",
        translation_key="ambient_light_threshold_low",
        attr_name="rgbth_low",
        icon="mdi:water-percent",
        native_min_value=15,
        native_max_value=85,
        native_step=1,
        exists_fn=lambda device: device.type in {DreoDeviceType.HUMIDIFIER, DreoDeviceType.EVAPORATIVE_COOLER}
        and device.is_feature_supported("rgbth"),
    ),
    DreoNumberEntityDescription(
        key="Ambient Light Threshold High",
        translation_key="ambient_light_threshold_high",
        attr_name="rgbth_high",
        icon="mdi:water-percent",
        native_min_value=15,
        native_max_value=85,
        native_step=1,
        exists_fn=lambda device: device.type in {DreoDeviceType.HUMIDIFIER, DreoDeviceType.EVAPORATIVE_COOLER}
        and device.is_feature_supported("rgbth"),
    ),
    DreoNumberEntityDescription(
        key="Timer On",
        translation_key="timer_on",
        attr_name="timer_on",
        icon="mdi:timer-play-outline",
        native_min_value=0,
        native_max_value=TIMER_MAX_MINUTES,
        native_step=1,
        native_unit_of_measurement=UnitOfTime.MINUTES,
        exists_fn=lambda device: device.is_feature_supported("timer_on"),
    ),
    DreoNumberEntityDescription(
        key="Timer Off",
        translation_key="timer_off",
        attr_name="timer_off",
        icon="mdi:timer-off-outline",
        native_min_value=0,
        native_max_value=TIMER_MAX_MINUTES,
        native_step=1,
        native_unit_of_measurement=UnitOfTime.MINUTES,
        exists_fn=lambda device: device.is_feature_supported("timer_off"),
    ),
)


def get_entries(pydreo_devices: list[PyDreoBaseDevice]) -> list[DreoNumberHA]:
    """Add Number entries for Dreo devices."""
    number_ha_collection: list[DreoNumberHA] = []

    for pydreo_device in pydreo_devices:
        _LOGGER.debug("get_entries: Adding Numbers for %s", pydreo_device.name)
        number_keys: list[str] = []

        for number_definition in NUMBERS:
            _LOGGER.debug("get_entries: checking exists fn: %s on %s", number_definition.key, pydreo_device.name)

            if number_definition.exists_fn(pydreo_device):
                if number_definition.key in number_keys:
                    _LOGGER.error("get_entries: Duplicate number key %s", number_definition.key)
                    continue

                _LOGGER.debug("get_entries: Adding Number %s for %s", number_definition.key, number_definition.attr_name)
                number_keys.append(number_definition.key)

                device_range = get_device_range(pydreo_device, number_definition)
                if device_range is not None and isinstance(device_range, tuple):
                    dned = DreoNumberEntityDescription(
                        key=number_definition.key,
                        translation_key=number_definition.translation_key,
                        attr_name=number_definition.attr_name,
                        icon=number_definition.icon,
                        native_min_value=device_range[0],
                        native_max_value=device_range[1],
                        native_step=number_definition.native_step,
                        device_class=number_definition.device_class,
                        native_unit_of_measurement=number_definition.native_unit_of_measurement,
                        exists_fn=number_definition.exists_fn,
                    )
                    number_ha_collection.append(DreoNumberHA(pydreo_device, dned))
                else:
                    number_ha_collection.append(DreoNumberHA(pydreo_device, number_definition))

        if pydreo_device.is_feature_supported("temperature_offset_range"):
            number_ha_collection.append(DreoTemperatureOffsetNumberHA(pydreo_device))

    return number_ha_collection


def get_device_range(device: PyDreoBaseDevice, number_definition: DreoNumberEntityDescription) -> tuple | None:
    """Returns the device-specific range for a Number."""
    range_name = number_definition.attr_name + "_range"

    range_from_device = getattr(device, range_name, None)
    if range_from_device is not None:
        _LOGGER.debug("get_device_range: range %s from device is %s", range_name, range_from_device)
        return range_from_device

    if device.device_definition.device_ranges is not None:
        range_from_device_definition = device.device_definition.device_ranges.get(range_name)
    else:
        range_from_device_definition = None
    if range_from_device_definition is not None:
        _LOGGER.debug("get_device_range: range %s from device definition is %s", range_name, range_from_device_definition)
        return range_from_device_definition

    return None


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the Dreo Number platform."""
    _LOGGER.info("async_setup_entry: Starting Dreo Number Platform")

    devices = config_entry.runtime_data.devices

    async_add_entities(get_entries(devices))


class DreoNumberHA(DreoBaseDeviceHA, NumberEntity):
    """Representation of a Number describing a read-only property of a Dreo device."""

    def __init__(self, pyDreoDevice: PyDreoBaseDevice, description: DreoNumberEntityDescription) -> None:
        super().__init__(pyDreoDevice)
        self.device = pyDreoDevice

        # Note this is a "magic" HA property.  Don't rename
        self.entity_description = description

        self._attr_has_entity_name = True
        del self._attr_name
        self._attr_translation_key = description.translation_key
        self._attr_unique_id = f"{super().unique_id}-{description.key}"

        self._attr_native_min_value = description.native_min_value
        self._attr_native_max_value = description.native_max_value
        self._attr_native_step = description.native_step
        self._attr_native_unit_of_measurement = description.native_unit_of_measurement
        self._device_class_name = description.device_class
        if description.entity_category is not None:
            self._attr_entity_category = description.entity_category
        self._attr_entity_registry_enabled_default = description.entity_registry_enabled_default

        _LOGGER.info("new DreoNumberHA instance(%s), unique ID %s", description.key, self._attr_unique_id)

    def __repr__(self):
        # Representation string of object.
        return f"<{self.__class__.__name__}:{self.entity_description}"

    @property
    def native_value(self) -> float:
        """Return the state of the number."""
        return getattr(self.device, self.entity_description.attr_name)

    def set_native_value(self, value: float) -> None:
        # Humidifier controls expect integer values.
        if self.entity_description.attr_name in {"fog_level", "sleep_target_humidity"}:
            value = int(value)
        return setattr(self.device, self.entity_description.attr_name, value)


class DreoTemperatureOffsetNumberHA(DreoNumberHA):
    """Temperature offset, shown in Home Assistant's temperature unit.

    The device stores the offset in °F. Like the Dreo app, Celsius users get 1°C per 2°F.
    The offset is a temperature difference, so it has no temperature device_class: HA would
    convert it as an absolute temperature.
    """

    def __init__(self, pyDreoDevice: PyDreoBaseDevice) -> None:
        super().__init__(
            pyDreoDevice,
            DreoNumberEntityDescription(
                key="Temperature Offset",
                translation_key="temperature_offset",
                attr_name="temperature_offset",
                icon="mdi:thermometer-lines",
                native_step=1,
                exists_fn=lambda device: device.is_feature_supported("temperature_offset_range"),
            ),
        )

    @property
    def _celsius(self) -> bool:
        return self.hass is None or self.hass.config.units.temperature_unit == UnitOfTemperature.CELSIUS

    @property
    def native_unit_of_measurement(self) -> str:
        return UnitOfTemperature.CELSIUS if self._celsius else UnitOfTemperature.FAHRENHEIT

    @property
    def native_min_value(self) -> float:
        low = self.device.temperature_offset_range[0]
        return low / 2 if self._celsius else low

    @property
    def native_max_value(self) -> float:
        high = self.device.temperature_offset_range[1]
        return high / 2 if self._celsius else high

    @property
    def native_value(self) -> float | None:
        offset = self.device.temperature_offset
        if offset is None:
            return None
        return offset / 2 if self._celsius else offset

    def set_native_value(self, value: float) -> None:
        self.device.temperature_offset = round(value * 2) if self._celsius else round(value)
