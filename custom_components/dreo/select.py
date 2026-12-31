"""Support Select entities for some Dreo devices."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
import logging

from .haimports import *
from .dreobasedevice import DreoBaseDeviceHA
from .pydreo.pydreobasedevice import PyDreoBaseDevice
from .pydreo.constant import DreoDeviceType, HEATER_AXIS_HORIZONTAL_SPANS, HEATER_AXIS_VERTICAL_SPANS


_LOGGER = logging.getLogger(__name__)


@dataclass
class DreoSelectEntityDescription(SelectEntityDescription):
    """Describe Dreo Select entity."""

    attr_name: str | None = None
    options_list: list[str] = field(default_factory=list)
    raw_values: list[int] = field(default_factory=list)
    exists_fn: Callable[[PyDreoBaseDevice], bool] | None = None


SELECTS: tuple[DreoSelectEntityDescription, ...] = (
    DreoSelectEntityDescription(
        key="Mist Level",
        translation_key="mist_level",
        attr_name="mist_level",
        icon="mdi:weather-windy",
        options_list=["low", "medium", "high"],
        raw_values=[1, 2, 3],
        exists_fn=lambda device: device.type == DreoDeviceType.HUMIDIFIER and device.is_feature_supported("mist_level"),
    ),
    DreoSelectEntityDescription(
        key="Dry Level",
        translation_key="dry_level",
        attr_name="drylevel",
        icon="mdi:fan",
        options_list=["low", "high"],
        raw_values=[1, 2],
        exists_fn=lambda device: device.type == DreoDeviceType.HUMIDIFIER and device.is_feature_supported("drylevel"),
    ),
    DreoSelectEntityDescription(
        key="Ambient Light Mode",
        translation_key="ambient_light_mode",
        attr_name="rgbmode",
        icon="mdi:lightbulb-cog",
        options_list=["humidity", "color"],
        raw_values=[0, 1],
        exists_fn=lambda device: device.type in {DreoDeviceType.HUMIDIFIER, DreoDeviceType.EVAPORATIVE_COOLER}
        and device.is_feature_supported("rgbmode"),
    ),
    DreoSelectEntityDescription(
        key="3D Angle Preset",
        translation_key="three_d_angle_preset",
        attr_name="angle_preset",
        icon="mdi:axis-arrow",
        exists_fn=lambda device: device.type == DreoDeviceType.AIR_CIRCULATOR and device.is_feature_supported("angle_preset"),
    ),
    # Display off / on / auto-brightness. Values verified on the tower fan/heater combo, and on air circulators
    # that opt in with supports_display_mode (DR-HPF007S).
    DreoSelectEntityDescription(
        key="Display Mode",
        translation_key="display_mode",
        attr_name="lightmode",
        icon="mdi:monitor",
        options_list=["off", "on", "auto"],
        raw_values=[0, 1, 2],
        exists_fn=lambda device: (
            (device.type == DreoDeviceType.HEATER and device.is_fan_heater)
            or (device.type == DreoDeviceType.AIR_CIRCULATOR and device.device_definition.supports_display_mode)
        )
        and device.is_feature_supported("lightmode"),
    ),
    # Speed of the Circle and Breath effects on the atmosphere light.
    DreoSelectEntityDescription(
        key="RGB Effect Speed",
        translation_key="rgb_effect_speed",
        attr_name="atm_speed",
        icon="mdi:speedometer",
        options_list=["low", "medium", "high"],
        raw_values=[1, 2, 3],
        exists_fn=lambda device: device.type == DreoDeviceType.AIR_CIRCULATOR and device.is_feature_supported("atm_speed"),
    ),
    # Presence-sensor light colour theme. Themes (colour pairs) are defined per model in models.py;
    # the options here are in the same order.
    DreoSelectEntityDescription(
        key="Sensor Light Theme",
        translation_key="sensor_light_theme",
        attr_name="sensor_light_theme",
        icon="mdi:palette",
        options_list=["purple_pink", "blue_green", "green_blue", "orange_yellow"],
        raw_values=[0, 1, 2, 3],
        exists_fn=lambda device: device.type == DreoDeviceType.AIR_CIRCULATOR and device.is_feature_supported("sensor_light_theme"),
    ),
    # Oscillation arcs of heaters with separate horizontal and vertical oscillation (714S, DR-HSH034S).
    DreoSelectEntityDescription(
        key="Horizontal Oscillation Angle",
        translation_key="horizontal_oscillation_angle",
        attr_name="horizontal_oscillation_span",
        icon="mdi:angle-acute",
        options_list=[str(span) for span in HEATER_AXIS_HORIZONTAL_SPANS],
        raw_values=list(HEATER_AXIS_HORIZONTAL_SPANS),
        exists_fn=lambda device: device.type == DreoDeviceType.HEATER and device.is_feature_supported("horizontal_oscillation_span"),
    ),
    DreoSelectEntityDescription(
        key="Vertical Oscillation Angle",
        translation_key="vertical_oscillation_angle",
        attr_name="vertical_oscillation_span",
        icon="mdi:angle-acute",
        options_list=[str(span) for span in HEATER_AXIS_VERTICAL_SPANS],
        raw_values=list(HEATER_AXIS_VERTICAL_SPANS),
        exists_fn=lambda device: device.type == DreoDeviceType.HEATER and device.is_feature_supported("vertical_oscillation_span"),
    ),
)


def get_entries(pydreo_devices: list[PyDreoBaseDevice]) -> list["DreoSelectHA"]:
    """Create Select entities for supported devices."""
    entities: list[DreoSelectHA] = []

    for device in pydreo_devices:
        for sel in SELECTS:
            if sel.exists_fn is not None and not sel.exists_fn(device):
                continue
            if not device.is_feature_supported(sel.attr_name):
                continue
            entities.append(DreoSelectHA(device, sel))

    return entities


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the Dreo Select platform."""
    _LOGGER.info("Starting Dreo Select Platform")

    devices = config_entry.runtime_data.devices
    async_add_entities(get_entries(devices))


class DreoSelectHA(DreoBaseDeviceHA, SelectEntity):
    """Representation of a Select describing a read-write property of a Dreo device."""

    def __init__(self, device: PyDreoBaseDevice, description: DreoSelectEntityDescription) -> None:
        super().__init__(device)
        self.device = device
        self.entity_description = description

        self._attr_has_entity_name = True
        del self._attr_name
        self._attr_translation_key = description.translation_key
        self._attr_unique_id = f"{super().unique_id}-{description.key}"
        self._attr_options = self._get_device_options()

    def _dynamic_options(self) -> list[str] | None:
        """Return the device-provided options list, if any.

        When a device exposes a `{attr_name}_options` list, the raw device value is treated
        as the index into that list.  This lets a single entity description adapt to devices
        that support a different number of options (e.g. DR-HEC006S exposes four ambient light
        modes while humidifiers expose two).
        """
        options_attr_name = f"{self.entity_description.attr_name}_options"
        options = getattr(self.device, options_attr_name, None)
        if isinstance(options, list) and len(options) > 0:
            return options
        return None

    def _get_device_options(self) -> list[str]:
        """Return current options list for this select."""
        return self._dynamic_options() or self.entity_description.options_list

    @property
    def options(self) -> list[str]:
        """Return the list of selectable options."""
        self._attr_options = self._get_device_options()
        return self._attr_options

    @property
    def current_option(self) -> str | None:
        """Return the current selected option."""
        raw = getattr(self.device, self.entity_description.attr_name)
        if raw is None:
            return None
        # For int-coded selects (those declaring raw_values), a device-provided options list
        # means the raw value is the index into that list.  This lets one entity adapt to a
        # variable number of options (e.g. DR-HEC006S exposes four ambient light modes).
        dynamic = self._dynamic_options()
        if dynamic is not None and len(self.entity_description.raw_values) > 0:
            try:
                return dynamic[int(raw)]
            except (ValueError, IndexError):
                return None
        if len(self.entity_description.raw_values) == 0:
            return str(raw)
        try:
            idx = self.entity_description.raw_values.index(int(raw))
            return self.entity_description.options_list[idx]
        except (ValueError, IndexError):
            return None

    def select_option(self, option: str) -> None:
        """Set a new option."""
        # For int-coded selects with a device-provided options list, the list index is the raw value.
        dynamic = self._dynamic_options()
        if dynamic is not None and len(self.entity_description.raw_values) > 0:
            try:
                setattr(self.device, self.entity_description.attr_name, dynamic.index(option))
            except ValueError:
                return
            return
        if len(self.entity_description.raw_values) == 0:
            setattr(self.device, self.entity_description.attr_name, option)
            return
        try:
            idx = self.entity_description.options_list.index(option)
        except ValueError:
            return
        setattr(self.device, self.entity_description.attr_name, self.entity_description.raw_values[idx])
