"""HomeAssistant Climate platform for Dreo fans."""

import logging

from .haimports import *
from .pydreo import PyDreo, PyDreoBaseDevice
from .pydreo.constant import DreoDeviceType
from .dreoairconditioner import DreoAirConditionerHA
from .dreoheater import DreoHeaterHA

from .const import PYDREO_MANAGER
from .entry_data import get_entry_data

_LOGGER = logging.getLogger(__name__)


def get_entries(
    pydreo_devices: list[PyDreoBaseDevice],
) -> list[DreoHeaterHA | DreoAirConditionerHA]:
    """Get the Dreo climate entities for the devices."""
    climate_entities_ha: list[DreoHeaterHA | DreoAirConditionerHA] = []

    for pydreo_device in pydreo_devices:
        if pydreo_device.type == DreoDeviceType.HEATER:
            _LOGGER.debug("get_entries: Found a Heater - %s", pydreo_device.name)
            climate_entities_ha.append(DreoHeaterHA(pydreo_device))
        elif pydreo_device.type == DreoDeviceType.AIR_CONDITIONER:
            _LOGGER.debug(
                "get_entries: Found an Air Conditioner - %s",
                pydreo_device.name,
            )
            climate_entities_ha.append(DreoAirConditionerHA(pydreo_device))

    return climate_entities_ha


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the Dreo Climate platform."""
    _LOGGER.info("get_entries: Starting Dreo Climate Platform")
    _LOGGER.debug("get_entries: async_setup_entry")

    pydreo_manager: PyDreo = get_entry_data(hass, config_entry)[PYDREO_MANAGER]

    climate_entities_ha = get_entries(pydreo_manager.devices)

    _LOGGER.debug(
        "async_setup_entry: Adding Climate Devices (%s)",
        len(climate_entities_ha),
    )
    async_add_entities(climate_entities_ha)
