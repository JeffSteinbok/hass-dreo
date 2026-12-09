"""Helpers for accessing Dreo config-entry runtime data."""

from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .const import DOMAIN


def get_entry_data(hass: HomeAssistant, config_entry: ConfigEntry) -> dict[str, Any]:
    """Return runtime data for a config entry."""
    return hass.data[DOMAIN][config_entry.entry_id]
