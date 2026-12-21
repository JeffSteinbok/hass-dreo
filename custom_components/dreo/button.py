"""Support stateless action buttons (angle nudges, filter reset) for some Dreo devices."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
import logging

from .haimports import *
from .dreobasedevice import DreoBaseDeviceHA
from .pydreo import PyDreoBaseDevice
from .pydreo.constant import DreoDeviceType

_LOGGER = logging.getLogger(__name__)


@dataclass
class DreoButtonEntityDescription(ButtonEntityDescription):
    """Describe Dreo Button entity."""

    press_method: str | None = None
    exists_fn: Callable[[PyDreoBaseDevice], bool] | None = None


BUTTONS: tuple[DreoButtonEntityDescription, ...] = (
    DreoButtonEntityDescription(
        key="Pan Left",
        icon="mdi:arrow-left-bold",
        press_method="nudge_horizontal_left",
        exists_fn=lambda device: device.type == DreoDeviceType.AIR_CIRCULATOR and device.is_feature_supported("horizontal_angle_nudge"),
    ),
    DreoButtonEntityDescription(
        key="Pan Right",
        icon="mdi:arrow-right-bold",
        press_method="nudge_horizontal_right",
        exists_fn=lambda device: device.type == DreoDeviceType.AIR_CIRCULATOR and device.is_feature_supported("horizontal_angle_nudge"),
    ),
    DreoButtonEntityDescription(
        key="Tilt Up",
        icon="mdi:arrow-up-bold",
        press_method="nudge_vertical_up",
        exists_fn=lambda device: device.type == DreoDeviceType.AIR_CIRCULATOR and device.is_feature_supported("vertical_angle_nudge"),
    ),
    DreoButtonEntityDescription(
        key="Tilt Down",
        icon="mdi:arrow-down-bold",
        press_method="nudge_vertical_down",
        exists_fn=lambda device: device.type == DreoDeviceType.AIR_CIRCULATOR and device.is_feature_supported("vertical_angle_nudge"),
    ),
    DreoButtonEntityDescription(
        key="Calibrate Oscillation",
        icon="mdi:tune-vertical",
        press_method="calibrate_vertical_oscillation",
        exists_fn=lambda device: device.type == DreoDeviceType.AIR_CIRCULATOR and device.is_feature_supported("vertical_osc_reset"),
    ),
    DreoButtonEntityDescription(
        key="Angle -5",
        name="Angle -5°",
        icon="mdi:minus-circle-outline",
        press_method="vertical_angle_step_down",
        exists_fn=lambda device: device.type == DreoDeviceType.AIR_CIRCULATOR and device.is_feature_supported("vertical_angle_step"),
    ),
    DreoButtonEntityDescription(
        key="Angle +5",
        name="Angle +5°",
        icon="mdi:plus-circle-outline",
        press_method="vertical_angle_step_up",
        exists_fn=lambda device: device.type == DreoDeviceType.AIR_CIRCULATOR and device.is_feature_supported("vertical_angle_step"),
    ),
    DreoButtonEntityDescription(
        key="Reset Filter",
        icon="mdi:air-filter",
        entity_category=EntityCategory.CONFIG,
        press_method="reset_filter",
        exists_fn=lambda device: (device.type == DreoDeviceType.HUMIDIFIER and device.is_feature_supported("filtertime"))
        or (device.type == DreoDeviceType.AIR_PURIFIER and device.can_reset_filter),
    ),
)


def get_entries(pydreo_devices: list[PyDreoBaseDevice]) -> list["DreoButtonHA"]:
    """Create Button entities for supported devices."""
    entities: list[DreoButtonHA] = []

    for device in pydreo_devices:
        for button_description in BUTTONS:
            if button_description.exists_fn is None or not button_description.exists_fn(device):
                continue
            entities.append(DreoButtonHA(device, button_description))

    return entities


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the Dreo Button platform."""
    _LOGGER.info("Starting Dreo Button Platform")

    devices = config_entry.runtime_data.devices
    async_add_entities(get_entries(devices))


class DreoButtonHA(DreoBaseDeviceHA, ButtonEntity):
    """Representation of a stateless button action for a Dreo device."""

    def __init__(self, device: PyDreoBaseDevice, description: DreoButtonEntityDescription) -> None:
        super().__init__(device)
        self.device = device
        self.entity_description = description

        self._attr_has_entity_name = True
        # description.name defaults to HA's UNDEFINED sentinel (truthy), so check for a real string
        self._attr_name = description.name if isinstance(description.name, str) else description.key
        self._attr_unique_id = f"{super().unique_id}-{description.key}"

    def press(self) -> None:
        """Press the button."""
        press_method = self.entity_description.press_method
        if press_method is None:
            return
        getattr(self.device, press_method)()
