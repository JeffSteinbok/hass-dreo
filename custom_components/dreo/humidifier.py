"""HomeAssistant Humidifier platform for Dreo Humidifiers."""

from __future__ import annotations
import logging

from .haimports import *
from .pydreo import PyDreo, PyDreoBaseDevice
from .pydreo.constant import DreoDeviceType

from .dreodehumidifier import DreoDehumidifierHA
from .dreohumidifier import DreoHumidifierHA

from .const import PYDREO_MANAGER
from .entry_data import get_entry_data

_LOGGER = logging.getLogger(__name__)


def get_entries(pydreo_devices: list[PyDreoBaseDevice]) -> list:
    """Get the Dreo Humidifier entities for the devices."""
    humidifier_entities_ha = []

    for pydreo_device in pydreo_devices:
        if pydreo_device.type == DreoDeviceType.HUMIDIFIER:
            _LOGGER.debug("get_entries: Found a %s - %s", pydreo_device.type, pydreo_device.name)
            humidifier_entities_ha.append(DreoHumidifierHA(pydreo_device))
        elif pydreo_device.type == DreoDeviceType.DEHUMIDIFIER:
            _LOGGER.debug("get_entries: Found a %s - %s", pydreo_device.type, pydreo_device.name)
            humidifier_entities_ha.append(DreoDehumidifierHA(pydreo_device))

    return humidifier_entities_ha


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
    _discovery_info=None,
) -> None:
    """Set up the Dreo Humidifier platform."""
    _LOGGER.info("get_entries: Starting Dreo Humidifier Platform")
    _LOGGER.debug("Dreo Humidifier:async_setup_entry")

    pydreo_manager: PyDreo = get_entry_data(hass, config_entry)[PYDREO_MANAGER]

    humidifier_entities_ha = get_entries(pydreo_manager.devices)

    _LOGGER.debug("Humidifier:async_setup_entry: Adding Humidifiers (%s)", len(humidifier_entities_ha))
    async_add_entities(humidifier_entities_ha)
