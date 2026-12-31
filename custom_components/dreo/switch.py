"""Support additional switches for some Dreo devices"""

from __future__ import annotations

from typing import Any
from dataclasses import dataclass
import logging

from .haimports import *
from .dreobasedevice import DreoBaseDeviceHA
from .dreochefmaker import DreoChefMakerHA
from .pydreo import PyDreoBaseDevice
from .pydreo.constant import DreoDeviceType


_LOGGER = logging.getLogger(__name__)


@dataclass
class DreoSwitchEntityDescription(SwitchEntityDescription):
    """Describe Dreo Switch entity.

    Extends Home Assistant's SwitchEntityDescription to add Dreo-specific fields:
    - attr_name: The PyDreo device attribute name to control
    - icon: Material Design Icon to display in the UI
    """

    attr_name: str = None  # Name of the device attribute (e.g., "childlockon")
    icon: str = None  # MDI icon identifier (e.g., "mdi:lock")


# Master list of all possible switch types supported by Dreo devices
# Not all devices support all switches - get_entries() checks device capabilities
SWITCHES: tuple[DreoSwitchEntityDescription, ...] = (
    DreoSwitchEntityDescription(
        key="Horizontally Oscillating",
        translation_key="horizontally_oscillating",
        attr_name="horizontally_oscillating",
        icon="mdi:rotate-360",
    ),
    DreoSwitchEntityDescription(
        key="Vertically Oscillating",
        translation_key="vertically_oscillating",
        attr_name="vertically_oscillating",
        icon="mdi:rotate-360",
    ),
    DreoSwitchEntityDescription(
        key="Display Auto Off",
        translation_key="display_auto_off",
        attr_name="display_auto_off",
        icon="mdi:monitor",
    ),
    DreoSwitchEntityDescription(
        key="Panel Sound",
        translation_key="panel_sound",
        attr_name="panel_sound",
        icon="mdi:volume-high",
    ),
    DreoSwitchEntityDescription(
        key="Misting",
        translation_key="mist",
        attr_name="mist",
        icon="mdi:sprinkler-variant",
    ),
    DreoSwitchEntityDescription(
        key="Adaptive Brightness",
        translation_key="adaptive_brightness",
        attr_name="adaptive_brightness",
        icon="mdi:monitor",
    ),
    DreoSwitchEntityDescription(
        key="Oscillating",
        translation_key="oscon",
        attr_name="oscon",
        icon="mdi:rotate-360",
    ),
    DreoSwitchEntityDescription(
        key="360° Airflow",
        translation_key="airflow_360",
        attr_name="airflow_360",
        icon="mdi:rotate-360",
    ),
    DreoSwitchEntityDescription(
        key="Window Detection",
        translation_key="window_detection",
        attr_name="window_detection",
        icon="mdi:window-open-variant",
    ),
    DreoSwitchEntityDescription(key="PTC", translation_key="ptcon", attr_name="ptcon", icon="mdi:help"),
    DreoSwitchEntityDescription(
        key="Child Lock",
        translation_key="childlockon",
        attr_name="childlockon",
        icon="mdi:lock",
    ),
    DreoSwitchEntityDescription(
        key="Presence Sensor",
        translation_key="locatemeon",
        attr_name="locatemeon",
        icon="mdi:crosshairs-gps",
    ),
    DreoSwitchEntityDescription(
        key="Light",
        translation_key="light",
        attr_name="ledpotkepton",
        icon="mdi:led-on",
    ),
    DreoSwitchEntityDescription(
        key="Humidify",
        translation_key="humidify",
        attr_name="humidify",
        icon="mdi:air-humidifier",
    ),
    DreoSwitchEntityDescription(
        key="Warm Mist",
        translation_key="warm_mist",
        attr_name="warm_mist",
        icon="mdi:air-humidifier",
    ),
    DreoSwitchEntityDescription(
        key="Auto Dry",
        translation_key="autodryon",
        attr_name="autodryon",
        icon="mdi:hair-dryer",
    ),
    DreoSwitchEntityDescription(
        key="Display Light",
        translation_key="display_light",
        attr_name="display_light",
        icon="mdi:led-on",
    ),
    DreoSwitchEntityDescription(
        key="Auto Turn On",
        translation_key="auto_mode",
        attr_name="auto_mode",
        icon="mdi:autorenew",
    ),
    DreoSwitchEntityDescription(
        key="Schedule",
        translation_key="scheon",
        attr_name="scheon",
        icon="mdi:calendar",
    ),
    DreoSwitchEntityDescription(
        key="Blades Reverse",
        name="Blades Reverse",  # fallback if the translation is not loaded
        translation_key="fan_reverse",
        attr_name="fan_reverse",
        icon="mdi:swap-horizontal",
    ),
    DreoSwitchEntityDescription(
        key="Flip Backward",
        name="Flip Backward",  # fallback if the translation is not loaded
        translation_key="flip_backward",
        attr_name="flip_backward",
        icon="mdi:flip-vertical",
    ),
    DreoSwitchEntityDescription(
        key="Misoperation Correction",
        name="Misoperation Correction",  # fallback if the translation is not loaded
        translation_key="misoperation_correction",
        attr_name="misoperation_correction",
        icon="mdi:auto-fix",
    ),
    DreoSwitchEntityDescription(
        key="Reset OSC After Power Off",
        name="Reset OSC After Power Off",  # fallback if the translation is not loaded
        translation_key="osc_reset_on_power_off",
        attr_name="osc_reset_on_power_off",
        icon="mdi:restart",
    ),
    DreoSwitchEntityDescription(
        key="Follow Me",
        translation_key="follow_me",
        attr_name="follow_me",
        icon="mdi:motion-sensor",
    ),
    DreoSwitchEntityDescription(
        key="Purification",
        translation_key="purifyon",
        attr_name="purifyon",
        icon="mdi:air-filter",
    ),
)


_PREFERENCE_SWITCHES = {description.translation_key: description for description in SWITCHES}
_PREFERENCE_SWITCHES["ambient_light"] = DreoSwitchEntityDescription(
    key="Ambient Light", translation_key="ambient_light", icon="mdi:lightbulb"
)


def get_entries(pydreo_devices: list[PyDreoBaseDevice]) -> list[DreoSwitchHA]:
    """Get the Dreo Switches for the devices.

    Iterates through all Dreo devices and creates switch entities for each supported
    feature. Each switch controls a specific device capability (oscillation, mute, etc.).
    A single device typically has multiple switches.

    Args:
        pydreo_devices: List of PyDreo device objects from the device manager

    Returns:
        List of DreoSwitchHA entities to be registered with Home Assistant
    """
    switch_ha_collection: list[DreoSwitchHA] = []

    for pydreo_device in pydreo_devices:
        _LOGGER.debug("get_entries: Adding switches for %s", pydreo_device.name)
        switch_keys: set[str] = set()  # Track keys to prevent duplicates

        # Keep existing IDs and display semantics. Some devices advertise
        # "Light" for the inverse of the existing Display Auto Off switch.
        has_display = pydreo_device.is_feature_supported("display_auto_off") or pydreo_device.is_feature_supported("display_light")
        for translation_key, cmd in pydreo_device.preference_switches():
            if translation_key in ("display_auto_off", "display_light") and has_display:
                continue
            description = _PREFERENCE_SWITCHES[translation_key]
            if description.key not in switch_keys:
                switch_keys.add(description.key)
                switch_ha_collection.append(DreoSwitchHA(pydreo_device, description, cmd))

        # Check each switch definition to see if this device supports it
        for switch_definition in SWITCHES:
            _LOGGER.debug("get_entries: checking attribute: %s on %s", switch_definition.attr_name, pydreo_device.name)

            if switch_definition.key not in switch_keys and pydreo_device.is_feature_supported(switch_definition.attr_name):
                _LOGGER.debug("get_entries: Adding switch %s", switch_definition.key)
                switch_keys.add(switch_definition.key)
                switch_ha_collection.append(DreoSwitchHA(pydreo_device, switch_definition))

    return switch_ha_collection


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the Dreo Switch platform.

    Called by Home Assistant when the integration is loaded. Creates switch entities
    for each supported device feature, plus special handling for ChefMaker devices.
    """
    _LOGGER.info("get_entries: Starting Dreo Switch Platform")

    devices = config_entry.runtime_data.devices

    switch_entities_ha: list[SwitchEntity] = []

    # Special case: ChefMaker devices get their own switch class
    # (ChefMaker has complex cooking modes that need custom handling)
    for pydreo_device in devices:
        if pydreo_device.type == DreoDeviceType.CHEF_MAKER:
            switch_entities_ha.append(DreoChefMakerHA(pydreo_device))

    # Add standard feature switches for all devices
    switch_entities_to_add = get_entries(devices)
    switch_entities_ha.extend(switch_entities_to_add)

    # Register all switch entities with Home Assistant
    async_add_entities(switch_entities_ha)


class DreoSwitchHA(DreoBaseDeviceHA, SwitchEntity):
    """Representation of a Switch describing a read-write property of a Dreo device."""

    def __init__(
        self,
        pydreo_base_device: PyDreoBaseDevice,
        description: DreoSwitchEntityDescription,
        preference_cmd: str | None = None,
    ) -> None:
        super().__init__(pydreo_base_device)
        self.pydreo_device = pydreo_base_device

        # Note this is a "magic" HA property.  Don't rename
        self.entity_description = description
        self._preference_cmd = preference_cmd

        self._attr_has_entity_name = True
        del self._attr_name
        self._attr_translation_key = description.translation_key
        self._attr_unique_id = f"{super().unique_id}-{description.key}"

        _LOGGER.info("New DreoSwitchHA instance(%s), unique ID %s", pydreo_base_device.name, self._attr_unique_id)

    def __repr__(self):
        # Representation string of object.
        return f"<{self.__class__.__name__}:{self.entity_description}"

    @property
    def is_on(self) -> bool:
        """Return True if the switch feature is enabled.

        Reads the current state from the PyDreo device object. The device object
        is updated automatically via WebSocket messages from Dreo's servers.
        """
        if self._preference_cmd is not None:
            return self.pydreo_device.preference_enabled(self._preference_cmd)
        return getattr(self.pydreo_device, self.entity_description.attr_name)

    def _set_enabled(self, enabled: bool) -> None:
        if self._preference_cmd is not None:
            self.pydreo_device.set_preference(self._preference_cmd, enabled)
        else:
            setattr(self.pydreo_device, self.entity_description.attr_name, enabled)

    def turn_on(
        self,
        percentage: int | None = None,
        preset_mode: str | None = None,
        **kwargs: Any,
    ) -> None:
        """Enable the switch feature.

        Sets the device attribute to True, which triggers the PyDreo library to send
        a command to the device via Dreo's API/WebSocket.

        Note: percentage and preset_mode parameters are not used for switches but are
        part of the Home Assistant API signature.
        """
        _LOGGER.debug("turn_on: Turning on switch %s %s", self.pydreo_device.name, self.entity_description.key)
        self._set_enabled(True)

    def turn_off(self, **kwargs: Any) -> None:
        """Disable the switch feature.

        Sets the device attribute to False, which triggers the PyDreo library to send
        a command to the device via Dreo's API/WebSocket.
        """
        _LOGGER.debug("Turning off %s %s", self.pydreo_device.name, self.entity_description.key)
        self._set_enabled(False)
