"""Support additional Lights for some Dreo devices"""

from __future__ import annotations
from typing import Any
import logging
import math

from .haimports import *
from .pydreo.pydreoaircirculator import PyDreoAirCirculator
from .pydreo.pydreobasedevice import PyDreoBaseDevice
from .pydreo.pydreoceilingfan import PyDreoCeilingFan
from .pydreo.pydreoairpurifier import PyDreoAirPurifier
from .pydreo.pydreoheater import PyDreoHeater
from .pydreo.constant import DreoDeviceType
from .dreobasedevice import DreoBaseDeviceHA


_LOGGER = logging.getLogger(__name__)


def get_entries(pydreo_devices: list[PyDreoBaseDevice]) -> list[DreoLightHA]:
    """Add Light entries for Dreo devices.

    Iterates through all Dreo devices and creates appropriate light entities based on
    device capabilities. A single device may have multiple lights (e.g., ceiling fans
    have both a main light and an RGB atmosphere light).

    Args:
        pydreo_devices: List of PyDreo device objects from the device manager

    Returns:
        List of DreoLightHA entities to be registered with Home Assistant
    """
    light_ha_collection: list[DreoLightHA] = []

    for pydreo_device in pydreo_devices:
        _LOGGER.debug("get_entries: Adding Lights for %s", pydreo_device.name)

        # Keep the 530S on one model-specific light entity. Other purifiers and
        # ceiling-fan RGBIC paths continue through their existing branches.
        if (
            isinstance(pydreo_device, PyDreoAirPurifier)
            and pydreo_device.device_definition.supports_rgbic_mode_light
        ):
            light_ha_collection.append(Dreo530SRGBICLightHA(pydreo_device))
            continue

        if (
            isinstance(pydreo_device, PyDreoAirPurifier)
            and pydreo_device.device_definition.ambient_light_levels is not None
        ):
            light_ha_collection.append(DreoAirPurifierAmbientLightHA(pydreo_device))

        # Check if device has a main light (display, main light with brightness/color temp)
        if pydreo_device.is_feature_supported("light_on"):
            _LOGGER.debug("get_entries: Adding Light for %s", pydreo_device.name)
            light_ha_collection.append(DreoLightHA(pydreo_device))

        # Newer HCF002S and HPF008S revisions use Dreo's RGBIC effect API.
        if pydreo_device.is_feature_supported("rgbic_effect_api"):
            _LOGGER.debug("get_entries: Adding RGBIC API Light for %s", pydreo_device.name)
            light_ha_collection.append(DreoRGBICLightHA(pydreo_device))
        # Check if device has an RGBIC effect-based atmosphere light (e.g., HCF007S with rgbeffectid)
        elif pydreo_device.is_feature_supported("rgb_effect_id"):
            _LOGGER.debug("get_entries: Adding RGBIC Effect Light for %s", pydreo_device.name)
            light_ha_collection.append(DreoRGBICLightHA(pydreo_device))
        # Check if device has an RGBIC preset-based atmosphere light (rgbpresetsel without rgbeffectid)
        elif pydreo_device.is_feature_supported("rgb_preset"):
            _LOGGER.debug("get_entries: Adding RGBIC Preset Light for %s", pydreo_device.name)
            light_ha_collection.append(DreoRGBICLightHA(pydreo_device))
        # Check if device has an RGB atmosphere light with direct color control (ceiling fans)
        elif pydreo_device.is_feature_supported("atm_color_rgb"):
            _LOGGER.debug("get_entries: Adding RGB Light for %s", pydreo_device.name)
            light_ha_collection.append(DreoRGBLightHA(pydreo_device))

        # Check if device has an ambient light ring (humidifiers, evaporative coolers, some heaters).
        # Older firmware exposes rgblevel; newer firmware exposes atm_on (ambient_switch key).
        if isinstance(pydreo_device, PyDreoHeater) and pydreo_device.rgblevel is not None and pydreo_device.rgbcolor is not None:
            light_ha_collection.append(DreoHeaterRGBLightHA(pydreo_device))
        elif pydreo_device.is_feature_supported("rgblevel") or pydreo_device.is_feature_supported("atm_on"):
            _LOGGER.debug("get_entries: Adding Ambient Light for %s", pydreo_device.name)
            light_ha_collection.append(DreoHumidifierLightHA(pydreo_device))

    return light_ha_collection


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the Dreo Light platform.

    Called by Home Assistant when the integration is loaded. Retrieves all devices
    for this entry and creates appropriate light entities for each device
    that supports lighting features.
    """
    _LOGGER.info("get_entries: Starting Dreo Light Platform")

    devices = config_entry.runtime_data.devices

    # Discover and register all light entities
    async_add_entities(get_entries(devices))


class DreoLightHA(DreoBaseDeviceHA, LightEntity):
    """Representation of a Dreo Light entity.

    This class wraps a PyDreo device to expose its lighting capabilities as a
    Home Assistant Light entity. Supports on/off, brightness, and color temperature
    depending on device capabilities. Can be subclassed for specialized light types.
    """

    def __init__(
        self,
        pyDreoDevice: PyDreoBaseDevice,
        light_on_attr: str = "light_on",
        brightness_attr: str = "brightness",
        brightness_scale: tuple[int, int] = (1, 100),
        color_temp_attr: str = "color_temperature",
    ) -> None:
        """Initialize the light entity.

        Args:
            pyDreoDevice: The underlying PyDreo device object
            light_on_attr: Name of the device attribute for on/off state
            brightness_attr: Name of the device attribute for brightness
            brightness_scale: Tuple of (min, max) brightness values the device uses
            color_temp_attr: Name of the device attribute for color temperature
        """
        super().__init__(pyDreoDevice)
        self.device = pyDreoDevice

        # Store configurable attribute names - allows subclasses to use different attributes
        self._light_on_attr = light_on_attr
        self._brightness_attr = brightness_attr
        self._brightness_scale = brightness_scale  # Device-specific range, converted to HA's 0-255 scale
        self._color_temp_attr = color_temp_attr

        self.entity_description = EntityDescription("Light")

        # Localize the entity name via has_entity_name + translation_key instead
        # of hardcoding an English string. The base class sets _attr_name to the
        # device name; delete it so the translation_key is used instead.
        self._attr_has_entity_name = True
        del self._attr_name
        self._attr_translation_key = "light"
        self._attr_unique_id = f"{super().unique_id}-light"

        self._attr_min_color_temp_kelvin = 2700  # Minimum color temperature in Kelvin (2700K)
        self._attr_max_color_temp_kelvin = 6500  # Maximum color temperature in Kelvin (6500K)

        # Use special icon for ceiling fan lights
        if self.device.type is DreoDeviceType.CEILING_FAN:
            self._attr_icon = "mdi:ceiling-fan-light"

        # Determine color mode based on device capabilities
        # Color mode affects what controls are shown in the Home Assistant UI
        self._color_mode: ColorMode = ColorMode.ONOFF  # Default: simple on/off
        if self.device.is_feature_supported(color_temp_attr):
            self._color_mode = ColorMode.COLOR_TEMP  # Supports brightness + color temperature
        elif self.device.is_feature_supported(brightness_attr):
            self._color_mode = ColorMode.BRIGHTNESS  # Supports brightness only

        _LOGGER.info("new DreoLightHA instance(%s), unique ID %s", self._attr_translation_key, self._attr_unique_id)

    @property
    def supported_color_modes(self) -> set[ColorMode]:
        """Return the list of supported color modes.

        Tells Home Assistant what controls to show in the UI (on/off, brightness,
        color temperature, RGB, etc.).
        """
        return set([self._color_mode])

    @property
    def color_mode(self) -> ColorMode:
        """Return the default active color mode based on device capabilities."""
        return self._color_mode

    @property
    def is_on(self) -> bool:
        """Return True if device is on."""
        _LOGGER.debug("is_on for %s is %s", self.pydreo_device.name, getattr(self.pydreo_device, self._light_on_attr))
        return getattr(self.pydreo_device, self._light_on_attr, False)

    def turn_on(
        self,
        **kwargs: Any,
    ) -> None:
        """Turn the device on.

        Note: Home Assistant's Light entity does not have separate methods for adjusting
        brightness or color temperature. Instead, these adjustments are passed as kwargs
        to turn_on(). When the user adjusts brightness or color temperature in the UI,
        Home Assistant calls turn_on() with the new values in kwargs.

        Brightness and color temperature are sent BEFORE the on command so the device
        transitions directly to the target state without first jumping to its previous
        brightness/color.
        """
        _LOGGER.debug("turn_on: Turning on light %s", self.pydreo_device.name)

        # Compute the device-scale brightness value (HA 0-255 -> device scale).
        computed_brightness: int | None = None
        if ATTR_BRIGHTNESS in kwargs:
            brightness = kwargs[ATTR_BRIGHTNESS]
            _LOGGER.debug("turn_on: Setting brightness to %s", brightness)
            computed_brightness = round(brightness_to_value(self._brightness_scale, brightness))

        # Compute the device-scale color temperature value (Kelvin -> device percentage).
        computed_color_temp: int | None = None
        if ATTR_COLOR_TEMP_KELVIN in kwargs:
            color_temp = kwargs[ATTR_COLOR_TEMP_KELVIN]
            _LOGGER.debug("turn_on: Setting color temperature to %s", color_temp)
            # Clamp to the device's valid range to prevent out-of-range (e.g. negative) values
            color_temp = max(self.min_color_temp_kelvin, min(self.max_color_temp_kelvin, color_temp))
            computed_color_temp = math.ceil(ranged_value_to_percentage((self.min_color_temp_kelvin, self.max_color_temp_kelvin), color_temp))

        # If the device exposes an atomic combined turn-on for its main light, use it so
        # brightness/color and the on-command are delivered in a single request. Sending
        # them as separate sequential commands caused the light to intermittently fail to
        # turn on (issue #846). Gated on the main light attribute so atmosphere/RGB lights
        # (which reuse this entity with a different on attribute) keep their own behaviour.
        if self._light_on_attr == "light_on" and isinstance(self.pydreo_device, PyDreoCeilingFan):
            self.pydreo_device.turn_light_on(brightness=computed_brightness, color_temp=computed_color_temp)
            return

        # Handle brightness adjustment BEFORE turning on to avoid a momentary jump
        # to the previous brightness value.
        if computed_brightness is not None:
            setattr(self.pydreo_device, self._brightness_attr, computed_brightness)

        # Handle color temperature adjustment (also before turning on)
        if computed_color_temp is not None:
            setattr(self.pydreo_device, self._color_temp_attr, computed_color_temp)

        setattr(self.pydreo_device, self._light_on_attr, True)

    def turn_off(self, **kwargs: Any) -> None:
        """Turn the device off."""
        _LOGGER.debug("turn_off: Turning off %s", self.pydreo_device.name)
        setattr(self.pydreo_device, self._light_on_attr, False)

    @property
    def brightness(self) -> int | None:
        """Return the current brightness.

        Converts from device-specific brightness scale to Home Assistant's 0-255 scale.
        Returns None if device doesn't support brightness control.
        """
        if not self.device.is_feature_supported(self._brightness_attr):
            return None

        # Convert device's brightness scale (e.g., 1-100) to HA's 0-255 scale
        return round(value_to_brightness(self._brightness_scale, getattr(self.pydreo_device, self._brightness_attr, 0)))

    @property
    def color_temp_kelvin(self) -> int | None:
        """Return the current color temperature in Kelvin.

        Converts from device's percentage-based color temperature to Kelvin (2700K-6500K).
        Returns None if device doesn't support color temperature control.
        """
        if not self.device.is_feature_supported(self._color_temp_attr):
            return None

        # Convert device's percentage (0-100) to Kelvin range (2700K-6500K)
        return math.ceil(
            percentage_to_ranged_value(
                (self.min_color_temp_kelvin, self.max_color_temp_kelvin), getattr(self.pydreo_device, self._color_temp_attr, 0)
            )
        )


class DreoAirPurifierAmbientLightHA(DreoLightHA):
    """Expose a purifier's discrete ambient light levels."""

    def __init__(self, device: PyDreoAirPurifier) -> None:
        levels = device.device_definition.ambient_light_levels
        super().__init__(
            device,
            light_on_attr="ambient_light_on",
            brightness_attr="ambient_light_level",
            brightness_scale=(levels[0], levels[-1]),
        )
        self._color_mode = ColorMode.BRIGHTNESS
        self._attr_translation_key = "ambient_light"
        self._attr_unique_id = f"{device.serial_number}-ambient-light"

    def turn_on(self, **kwargs: Any) -> None:
        """Turn on at the requested or last-used level."""
        level = None
        if ATTR_BRIGHTNESS in kwargs:
            level = round(brightness_to_value(self._brightness_scale, kwargs[ATTR_BRIGHTNESS]))
            low, high = self._brightness_scale
            level = max(low, min(high, level))
        self.pydreo_device.set_ambient_light(True, level)

    def turn_off(self, **kwargs: Any) -> None:
        """Turn off and preserve the last brightness level."""
        self.pydreo_device.set_ambient_light(False)


class Dreo530SRGBICLightHA(DreoLightHA):
    """RGBIC light for DR-HAP010S (530S).

    Effect names are resolved only from ``rgbeffectid`` against the authenticated
    catalog (no inference from layout ``selected`` flags or remote effects). Color
    comes from the Constant effect ``wholeColorList`` when the reported id matches
    that catalog entry, including when the DREO app has that effect saved in
    ``segments`` layout mode. Firmware may report a stale scene id while another effect
    is physically active — Home Assistant shows the reported id's catalog label.

    A Home Assistant RGB selection edits the existing Constant effect from the live
    catalog via ``/api/device/rgb-effect/edit/batch`` with ``applyToDevice``. The write
    updates ``wholeColorList`` and sets ``currentSelected`` to ``whole``. The ``rgb_color``
    property is ``None`` while segment mode is active. Custom segment designs are not
    deleted. The catalog-backed ``<Constant name> (segments)`` effect selects the saved
    segment configuration without editing either color list.
    """

    INDICATOR_EFFECT = "indicator"

    def __init__(self, device: PyDreoBaseDevice) -> None:
        super().__init__(device, light_on_attr="rgbon", brightness_attr="rgbbri")
        self._attr_translation_key = "rgb_light"
        self._attr_unique_id = f"{device.serial_number}-rgb-light"
        self._attr_icon = "mdi:led-strip-variant"
        self._color_mode = ColorMode.RGB

    @property
    def color_mode(self) -> ColorMode:
        """Report brightness for effects without a single whole-ring color."""
        # HA skips scene restoration if RGB mode is saved without an RGB value.
        if self.effect is not None and self.rgb_color is None:
            return ColorMode.BRIGHTNESS
        return self._color_mode

    @property
    def rgb_color(self) -> tuple[int, int, int] | None:
        """Whole-ring color from the catalog or a recent Home Assistant write."""
        return self.pydreo_device.rgbic_color

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """Expose saved per-segment colors for compatible 530S devices."""
        colors = self.pydreo_device.rgbic_segment_colors
        return {"segment_colors": colors} if colors is not None else None

    @property
    def supported_features(self) -> LightEntityFeature:
        """The 530S supports selecting effects and global RGB color."""
        return LightEntityFeature.EFFECT

    @property
    def effect_list(self) -> list[str]:
        """Use basic and scene effect names from this device's live catalog."""
        return [*self.pydreo_device.rgbic_selectable_effect_names, self.INDICATOR_EFFECT]

    @property
    def effect(self) -> str | None:
        """Report a resolved effect name; unknown device IDs remain unlabeled."""
        if self.pydreo_device.rgbmode == 1:
            return self.INDICATOR_EFFECT
        if self.pydreo_device.rgbmode == 2:
            return self.pydreo_device.rgbic_effect_name
        if self.pydreo_device.rgbeffectid is not None:
            return self.pydreo_device.rgbic_effect_name
        return None

    async def async_added_to_hass(self) -> None:
        """Load selectable effect names and persisted whole-ring color from DREO."""
        await super().async_added_to_hass()
        try:
            catalog_applied = await self.hass.async_add_executor_job(self.pydreo_device.fetch_rgbic_catalog)
        except Exception:
            _LOGGER.exception("Unable to load RGBIC effect catalog for %s", self.pydreo_device.name)
            return
        if catalog_applied:
            self.async_write_ha_state()

    def turn_on(self, **kwargs: Any) -> None:
        """Preserve on/brightness behavior, then apply a color or mode/effect."""
        effect = kwargs.get(ATTR_EFFECT)
        selectable_effects = self.pydreo_device.rgbic_selectable_effect_names
        if effect is not None and effect != self.INDICATOR_EFFECT and effect not in selectable_effects:
            _LOGGER.warning("turn_on: Unknown RGBIC effect %s for %s", effect, self.pydreo_device.name)
            return

        # A reported initial state is required before the base light setters can
        # write power or brightness. Effect selection remains independent: its
        # own mode setter safely declines when rgbmode has not been reported.
        can_write_light_state = self.pydreo_device.rgbon is not None and (
            ATTR_BRIGHTNESS not in kwargs or self.pydreo_device.rgbbri is not None
        )
        if can_write_light_state:
            super().turn_on(**kwargs)

        # A color request maps to the catalog's Constant effect. When HA sends
        # both attributes together, the explicit color determines the request.
        if ATTR_RGB_COLOR in kwargs:
            self.pydreo_device.set_rgbic_effect(color_rgb=kwargs[ATTR_RGB_COLOR])
        elif effect == self.INDICATOR_EFFECT:
            self.pydreo_device.set_rgbic_mode(1)
        elif effect in selectable_effects:
            self.pydreo_device.set_rgbic_effect(effect)

    def turn_off(self, **kwargs: Any) -> None:
        """Avoid an off write until the device has reported its current power state."""
        if self.pydreo_device.rgbon is None:
            _LOGGER.info("Ignoring 530S light off command until rgbon is reported")
            return
        super().turn_off(**kwargs)


class DreoRGBLightHA(DreoLightHA):
    """RGB atmosphere light for Dreo ceiling fans and air circulators.

    Ceiling fans have two separate lights:
    1. Main light (DreoLightHA) - standard white light with brightness and color temp
    2. RGB light (DreoRGBLightHA) - colored atmosphere/ambient lighting

    This class extends DreoLightHA to add RGB color control while reusing the base
    on/off and brightness functionality.
    """

    def __init__(self, pyDreoDevice: PyDreoBaseDevice) -> None:
        """Initialize the RGB atmosphere light.

        RGB lights use different device attributes than main lights and have a smaller
        brightness scale than main lights.
        """
        details = getattr(pyDreoDevice, "device_definition", None)
        rgb_brightness_scale = (1, 5)
        if details and details.device_ranges and "atm_brightness_range" in details.device_ranges:
            rgb_brightness_scale = details.device_ranges["atm_brightness_range"]

        # Pass RGB-specific configuration to parent - uses "atm_" prefixed attributes
        super().__init__(
            pyDreoDevice, light_on_attr="atm_light_on", brightness_attr="atm_brightness", brightness_scale=rgb_brightness_scale
        )

        # Override attributes for RGB light to distinguish from main light
        self.entity_description = EntityDescription("RGB Light")
        self._attr_translation_key = "rgb_light"
        self._attr_unique_id = f"{self.pydreo_device.serial_number}-rgb-light"
        self._attr_icon = "mdi:led-strip-variant"

        # RGB lights support RGB color mode (not brightness-only or color temp)
        self._color_mode = ColorMode.RGB

        _LOGGER.info("new DreoRGBLightHA instance(%s), unique ID %s", self._attr_translation_key, self._attr_unique_id)

    @property
    def rgb_color(self) -> tuple[int, int, int] | None:
        """Return the current RGB color as a tuple (red, green, blue).

        Each component is in the range 0-255. This property is required when
        color_mode is ColorMode.RGB.
        """
        return getattr(self.pydreo_device, "atm_color_rgb", None)

    @property
    def supported_features(self) -> LightEntityFeature:
        """Return the supported features for this light."""
        if self.pydreo_device.is_feature_supported("atm_effect_names"):
            return LightEntityFeature.EFFECT
        return LightEntityFeature(0)

    @property
    def effect_list(self) -> list[str] | None:
        """Return the list of available effects."""
        return getattr(self.pydreo_device, "atm_effect_names", None)

    @property
    def effect(self) -> str | None:
        """Return the current active effect."""
        return getattr(self.pydreo_device, "atm_effect", None)

    def turn_on(self, **kwargs: Any) -> None:
        """Turn the RGB light on.

        Note: RGB color adjustments are handled as part of turn_on() action.
        There is no separate method for changing colors - Home Assistant passes
        color changes as kwargs to this turn_on() method.

        When the atmosphere light is currently off, brightness/color and the
        power-on command are sent as a single atomic command via
        ``turn_atm_on()``. Sending the power-on command separately from the
        color command let the device wake up and drop the color command
        before it was ready, leaving the light at its startup color
        (issue #907).
        """
        if not self.is_on and isinstance(self.pydreo_device, PyDreoCeilingFan):
            computed_brightness: int | None = None
            if ATTR_BRIGHTNESS in kwargs:
                computed_brightness = round(brightness_to_value(self._brightness_scale, kwargs[ATTR_BRIGHTNESS]))

            rgb = kwargs.get(ATTR_RGB_COLOR)

            self.pydreo_device.turn_atm_on(brightness=computed_brightness, color_rgb=rgb)
            return

        # Call parent to handle basic light on and brightness
        super().turn_on(**kwargs)

        # Handle RGB color adjustment (part of turn_on action, not a separate method)
        if ATTR_RGB_COLOR in kwargs:
            rgb = kwargs[ATTR_RGB_COLOR]
            _LOGGER.debug("turn_on: Setting RGB color to %s", rgb)
            setattr(self.pydreo_device, "atm_color_rgb", rgb)

        if ATTR_EFFECT in kwargs and self.effect_list:
            _LOGGER.debug("turn_on: Setting effect to %s", kwargs[ATTR_EFFECT])
            self.pydreo_device.atm_effect = kwargs[ATTR_EFFECT]


class DreoRGBICLightHA(DreoLightHA):
    """RGBIC atmosphere light for Dreo fans.

    Some ceiling fans use an RGBIC (addressable LED) ring that operates via preset
    effects rather than direct RGB color control. Two command mechanisms exist:

    1. Effect ID system (HCF007S): uses rgbeffectid (string-based ID where the last 3
       digits encode the effect index). Requires rgb_effect_range in device definition.
    2. Preset system (HCF002S RGBIC): uses rgbpresetsel (0-based index). Used when
       rgb_effect_range is not defined.

    - On/off: atmon (atmosphere light power)
    - Brightness: atmbri (device-specific range, e.g. 1-100 for HCF007S)
    - Optional direct RGB color (HCF007S): atmcolor

    The 508S X3 uses the API catalog for basic effects, scenes, and remote presets.
    """

    def __init__(self, pyDreoDevice: PyDreoBaseDevice) -> None:
        """Initialize the RGBIC atmosphere light."""
        self._uses_rgbic_api = pyDreoDevice.is_feature_supported("rgbic_effect_api")
        self._loads_rgbic_catalog = self._uses_rgbic_api and isinstance(pyDreoDevice, PyDreoAirCirculator)
        self._supports_effects = not self._loads_rgbic_catalog
        # Read brightness range from device so we pass the correct scale to the parent
        atm_bri_range = getattr(pyDreoDevice, "atm_brightness_range", (1, 100))

        # Pass RGBIC-specific configuration to parent
        super().__init__(
            pyDreoDevice, light_on_attr="atm_light_on", brightness_attr="atm_brightness", brightness_scale=atm_bri_range
        )

        # Override attributes for RGBIC light
        self.entity_description = EntityDescription("RGBIC Light")
        self._attr_translation_key = "rgb_light"
        self._attr_unique_id = f"{self.pydreo_device.serial_number}-rgb-light"
        self._attr_icon = "mdi:led-strip-variant"

        # Some RGBIC models support direct RGB color commands in addition to effects.
        # Keep other RGBIC devices in BRIGHTNESS mode (effects + brightness only).
        self._supports_direct_rgb = (
            pyDreoDevice.is_feature_supported("atm_color_rgb_write")
            or (self._uses_rgbic_api and not self._loads_rgbic_catalog)
        )
        self._color_mode = ColorMode.RGB if self._supports_direct_rgb else ColorMode.BRIGHTNESS

        # Determine which command mechanism to use
        self._uses_effect_id = pyDreoDevice.is_feature_supported("rgb_effect_id")

        _LOGGER.info("new DreoRGBICLightHA instance(%s), unique ID %s", self._attr_translation_key, self._attr_unique_id)

    async def async_added_to_hass(self) -> None:
        """Load the X3 effect catalog when Home Assistant adds the light."""
        await super().async_added_to_hass()
        if self._loads_rgbic_catalog:
            self._supports_effects = await self.hass.async_add_executor_job(
                self.pydreo_device.fetch_rgbic_catalog
            )

    @property
    def supported_features(self) -> LightEntityFeature:
        """Return the supported features for this light."""
        return LightEntityFeature.EFFECT if self._supports_effects else LightEntityFeature(0)

    @property
    def rgb_color(self) -> tuple[int, int, int] | None:
        """Return the RGB color when direct RGB control is supported."""
        if not self._supports_direct_rgb:
            return None
        if self._uses_rgbic_api:
            return getattr(self.pydreo_device, "rgbic_color", None)
        return getattr(self.pydreo_device, "atm_color_rgb", None)

    @property
    def effect_list(self) -> list[str] | None:
        """Return the list of available effects.

        For effect-ID devices, uses rgb_effect_range from device definition.
        For preset devices, uses rgb_preset_num from device state.
        """
        if not self._supports_effects:
            return None
        if self._uses_rgbic_api:
            return getattr(self.pydreo_device, "rgbic_effect_names", [])
        if self._uses_effect_id:
            effect_range = getattr(self.pydreo_device, "rgb_effect_range", None)
            if effect_range is not None:
                low, high = effect_range
                return [f"Effect {i + 1}" for i in range(high - low + 1)]
        # Fallback: use preset count from device state
        num_presets = getattr(self.pydreo_device, "rgb_preset_num", None)
        if num_presets is not None and num_presets > 0:
            return [f"Preset {i + 1}" for i in range(num_presets)]
        return [f"Preset {i + 1}" for i in range(4)]

    @staticmethod
    def _parse_effect_index(effect_id: str) -> int | None:
        """Extract the effect index from the last 3 digits of an effect ID string."""
        if effect_id is None or len(effect_id) < 3:
            return None
        try:
            return int(effect_id[-3:])
        except ValueError:
            return None

    @staticmethod
    def _build_effect_id(base_effect_id: str, index: int) -> str:
        """Build a full effect ID by replacing the last 3 digits with the given index."""
        if base_effect_id is None or len(base_effect_id) < 3:
            return None
        return base_effect_id[:-3] + f"{index:03d}"

    @property
    def effect(self) -> str | None:
        """Return the current active effect."""
        if not self._supports_effects:
            return None
        if self._uses_rgbic_api:
            return getattr(self.pydreo_device, "rgbic_effect_name", None)
        if self._uses_effect_id:
            effect_id = getattr(self.pydreo_device, "rgb_effect_id", None)
            if effect_id is None:
                return None
            index = self._parse_effect_index(effect_id)
            if index is None:
                return None
            effect_range = getattr(self.pydreo_device, "rgb_effect_range", None)
            if effect_range is not None:
                low, high = effect_range
                if index < low or index > high:
                    return None
                return f"Effect {index - low + 1}"
            return f"Effect {index + 1}"
        # Preset system
        preset_sel = getattr(self.pydreo_device, "rgb_preset_sel", None)
        if preset_sel is None:
            return None
        return f"Preset {preset_sel + 1}"

    def turn_on(self, **kwargs: Any) -> None:
        """Turn the RGBIC light on, optionally setting effect."""
        # Call parent to handle basic light on and brightness
        super().turn_on(**kwargs)

        if self._supports_direct_rgb and ATTR_RGB_COLOR in kwargs:
            rgb = kwargs[ATTR_RGB_COLOR]
            _LOGGER.debug("turn_on: Setting RGBIC RGB color to %s", rgb)
            if self._uses_rgbic_api:
                self.pydreo_device.set_rgbic_effect("Constant", color_rgb=rgb)
            else:
                self.pydreo_device.atm_color_rgb = rgb

        # A color selection on RGBIC API devices already maps to Constant; do
        # not schedule a second effect from the same HA service call.
        if self._supports_effects and ATTR_EFFECT in kwargs and not (self._uses_rgbic_api and ATTR_RGB_COLOR in kwargs):
            effect = kwargs[ATTR_EFFECT]
            _LOGGER.debug("turn_on: Setting RGBIC effect to %s", effect)

            if self._uses_rgbic_api:
                if effect in self.effect_list:
                    if self._loads_rgbic_catalog:
                        self.pydreo_device.set_rgbic_effect(effect, wake_light=False)
                    else:
                        self.pydreo_device.set_rgbic_effect(effect)
            elif self._uses_effect_id and effect.startswith("Effect "):
                # Effect ID system: construct rgbeffectid from base + index
                try:
                    selected_effect = int(effect.split(" ")[1])
                    effect_range = getattr(self.pydreo_device, "rgb_effect_range", None)
                    if effect_range is not None:
                        low, high = effect_range
                        effect_idx = low + selected_effect - 1
                        if effect_idx < low or effect_idx > high:
                            _LOGGER.warning("turn_on: Effect %s out of supported range %s", effect, effect_range)
                            return
                    else:
                        effect_idx = selected_effect - 1
                    current_id = getattr(self.pydreo_device, "rgb_effect_id", None)
                    if current_id is not None:
                        new_id = self._build_effect_id(current_id, effect_idx)
                        if new_id is not None:
                            self.pydreo_device.rgb_effect_id = new_id
                except (ValueError, IndexError):
                    _LOGGER.warning("turn_on: Invalid effect name %s", effect)
            elif effect.startswith("Preset "):
                # Preset system: send rgbpresetsel index
                try:
                    preset_idx = int(effect.split(" ")[1]) - 1
                    self.pydreo_device.rgb_preset_sel = preset_idx
                except (ValueError, IndexError):
                    _LOGGER.warning("turn_on: Invalid effect name %s", effect)

    def turn_off(self, **kwargs: Any) -> None:
        """Turn off RGBIC and cancel an effect still waiting for its wake delay."""
        if self._uses_rgbic_api:
            self.pydreo_device.cancel_pending_rgbic_effect()
        super().turn_off(**kwargs)


class DreoHumidifierLightHA(DreoBaseDeviceHA, LightEntity):
    """Ambient light ring for Dreo humidifiers and evaporative coolers.

    Supports two firmware generations transparently:
    - **Older firmware** (rgb* keys): rgblevel (on/off/brightness), rgbcolor (color), rgbmode (mode 0/1)
    - **Newer firmware** (atm* keys): ambient_switch (on/off), atmcolor (color), atmbri (brightness)

    The entity detects which firmware path is active at runtime by checking whether
    ``atm_on`` (the newer ``ambient_switch`` key) is present on the device object.
    """

    def __init__(self, pyDreoDevice: PyDreoBaseDevice) -> None:
        """Initialize the ambient light entity."""
        super().__init__(pyDreoDevice)
        self.device = pyDreoDevice

        self.entity_description = EntityDescription("Ambient Light")
        # Localize the entity name via has_entity_name + translation_key instead
        # of hardcoding an English string. The base class sets _attr_name to the
        # device name; delete it so the translation_key is used instead.
        self._attr_has_entity_name = True
        del self._attr_name
        self._attr_translation_key = "ambient_light"
        self._attr_unique_id = f"{self.pydreo_device.serial_number}-ambient-light"
        self._attr_icon = "mdi:lightbulb"

        # Determine brightness levels from model details (old firmware path only).
        details = getattr(pyDreoDevice, "device_definition", None)
        self._levels = getattr(details, "ambient_light_levels", None) if details else None
        if self._levels is None:
            self._levels = (0, 2)  # default: off/full only

        # Detect which firmware path is active.
        # Newer firmware exposes atm_on (bool); older firmware exposes rgblevel (int).
        self._uses_atm = pyDreoDevice.is_feature_supported("atm_on")

        # Determine supported color modes.
        # Newer firmware uses atmcolor; older firmware uses rgbcolor.
        if self._uses_atm:
            self._has_rgb = pyDreoDevice.is_feature_supported("atm_color")
            self._has_brightness = pyDreoDevice.is_feature_supported("atm_brightness")
        else:
            self._has_rgb = pyDreoDevice.is_feature_supported("rgbcolor")
            self._has_brightness = len(self._levels) > 2  # more than just off/on

        # Home Assistant forbids combining ColorMode.BRIGHTNESS with any color
        # mode (RGB already implies brightness control), so pick a single mode.
        modes: set[ColorMode] = set()
        if self._has_rgb:
            modes.add(ColorMode.RGB)
        elif self._has_brightness:
            modes.add(ColorMode.BRIGHTNESS)
        else:
            modes.add(ColorMode.ONOFF)
        self._supported_modes = modes

        _LOGGER.info(
            "new DreoHumidifierLightHA instance(%s), unique ID %s, levels=%s, rgb=%s, uses_atm=%s",
            self._attr_translation_key,
            self._attr_unique_id,
            self._levels,
            self._has_rgb,
            self._uses_atm,
        )

    @property
    def supported_color_modes(self) -> set[ColorMode]:
        """Return the set of supported color modes."""
        return self._supported_modes

    @property
    def color_mode(self) -> ColorMode:
        """Return the active color mode.

        Must always return a value in supported_color_modes, or HA will raise
        HomeAssistantError during state_attributes validation.
        """
        if self._has_rgb:
            return ColorMode.RGB
        if self._has_brightness:
            return ColorMode.BRIGHTNESS
        return ColorMode.ONOFF

    @property
    def is_on(self) -> bool:
        """Return True if the ambient light is on."""
        if self._uses_atm:
            return getattr(self.device, "atm_on", False) is True
        rgblevel = getattr(self.device, "rgblevel", None)
        return rgblevel is not None and int(rgblevel) > 0

    @property
    def brightness(self) -> int | None:
        """Return brightness on HA's 0-255 scale."""
        if self._uses_atm:
            if not self._has_brightness:
                return None
            atm_bri = getattr(self.device, "atm_brightness", None)
            if atm_bri is None:
                return None
            # Newer firmware reports brightness as a raw integer value from the device.
            return int(atm_bri)
        if not self._has_brightness:
            return None
        rgblevel = getattr(self.device, "rgblevel", None)
        if rgblevel is None or int(rgblevel) == 0:
            return 0
        # Map: level according to number of levels
        return int(255 / (max(self._levels)) * rgblevel)

    @property
    def rgb_color(self) -> tuple[int, int, int] | None:
        """Return the current RGB color."""
        if not self._has_rgb:
            return None
        if self._uses_atm:
            color_int = getattr(self.device, "atm_color", None)
        else:
            color_int = getattr(self.device, "rgbcolor", None)
        if color_int is None:
            return None
        # Unpack 24-bit integer to (r, g, b)
        r = (color_int >> 16) & 0xFF
        g = (color_int >> 8) & 0xFF
        b = color_int & 0xFF
        return (r, g, b)

    def turn_on(self, **kwargs: Any) -> None:
        """Turn on the ambient light, optionally setting brightness or color."""
        _LOGGER.debug("turn_on: Turning on ambient light %s, kwargs=%s", self.pydreo_device.name, kwargs)

        if self._uses_atm:
            # Newer firmware path: use ambient_switch and atm* keys.
            self.device.atm_on = True
            if ATTR_RGB_COLOR in kwargs and self._has_rgb:
                r, g, b = kwargs[ATTR_RGB_COLOR]
                color_value = (r << 16) | (g << 8) | b
                _LOGGER.debug("turn_on: Setting ATM color to (%d,%d,%d) -> %d", r, g, b, color_value)
                self.device.atm_color = color_value
            if ATTR_BRIGHTNESS in kwargs and self._has_brightness:
                self.device.atm_brightness = kwargs[ATTR_BRIGHTNESS]
        else:
            # Older firmware path: use rgblevel and rgb* keys.
            if ATTR_BRIGHTNESS in kwargs and self._has_brightness:
                brightness = kwargs[ATTR_BRIGHTNESS]
                # Map HA brightness (1-255) to number of rgblevels:
                desired_level = min(max(self._levels), max(1, math.ceil(brightness / 255 * (max(self._levels)))))
            else:
                # Default to full brightness
                desired_level = max(self._levels)
            self.device.rgblevel = desired_level
            if ATTR_RGB_COLOR in kwargs and self._has_rgb:
                r, g, b = kwargs[ATTR_RGB_COLOR]
                color_value = (r << 16) | (g << 8) | b
                _LOGGER.debug("turn_on: Setting RGB color to (%d,%d,%d) -> %d", r, g, b, color_value)
                # Auto-switch to color mode
                if getattr(self.device, "rgbmode", None) != 1:
                    self.device.rgbmode = 1
                self.device.rgbcolor = color_value

    def turn_off(self, **kwargs: Any) -> None:
        """Turn off the ambient light."""
        _LOGGER.debug("turn_off: Turning off ambient light %s", self.pydreo_device.name)
        if self._uses_atm:
            self.device.atm_on = False
        else:
            self.device.rgblevel = 0


class DreoHeaterRGBLightHA(DreoHumidifierLightHA):
    """Ambient RGB light with separate power, brightness, and color on a Dreo heater."""

    def turn_on(self, **kwargs: Any) -> None:
        """Turn on the light, retaining its level and mode unless explicitly changed."""
        brightness = kwargs.get(ATTR_BRIGHTNESS)
        level = max(1, math.ceil(brightness * max(self._levels) / 255)) if brightness is not None else None
        self.device.set_rgb_ambient_light(True, level, kwargs.get(ATTR_RGB_COLOR))

    def turn_off(self, **kwargs: Any) -> None:
        """Turn off only the ambient light."""
        self.device.set_rgb_ambient_light(False)
