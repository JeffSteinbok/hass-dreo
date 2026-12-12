"""Runtime data for a Dreo config entry."""

from dataclasses import dataclass

from homeassistant.const import Platform

from .pydreo import PyDreo, PyDreoBaseDevice


@dataclass
class DreoEntryData:
    """Data owned by one Dreo account."""

    manager: PyDreo
    devices: list[PyDreoBaseDevice]
    platforms: set[Platform]
