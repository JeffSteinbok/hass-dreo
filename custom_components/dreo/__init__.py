"""Dreo HomeAssistant Integration."""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable
from functools import partial
from typing import TYPE_CHECKING

from .haimports import *
from .const import DOMAIN, CONF_AUTO_RECONNECT, DEBUG_TEST_MODE
from .entry_data import DreoEntryData
from homeassistant.exceptions import ConfigEntryAuthFailed, HomeAssistantError, ServiceValidationError
from homeassistant.helpers import device_registry as dr
from .pydreo.pydreoairpurifier import RgbicSegmentColorValidationError

if TYPE_CHECKING:
    from .pydreo import PyDreo, PyDreoBaseDevice

_LOGGER = logging.getLogger(__name__)

RGBIC_SEGMENT_SERVICE_SCHEMA = vol.Schema(
    {
        vol.Required("device_id"): cv.string,
        vol.Required("colors"): [cv.string],
    }
)


def _resolve_rgbic_segment_device(hass: HomeAssistant, devices: list["PyDreoBaseDevice"], device_id: str):
    """Resolve a selected Home Assistant device to a compatible Dreo purifier."""
    registry_device = dr.async_get(hass).async_get(device_id)
    if registry_device is None:
        return None
    serial = None
    for identifier in registry_device.identifiers:
        if isinstance(identifier, tuple) and len(identifier) == 2 and identifier[0] == DOMAIN:
            serial = identifier[1]
            break
    if serial is None:
        return None
    for device in devices:
        if device.serial_number == serial and device.device_definition.supports_rgbic_mode_light:
            return device
    return None


def _install_ha_call_later_scheduler(
    hass: HomeAssistant,
    pydreo_manager: "PyDreo",
    config_entry: ConfigEntry,
) -> None:
    """Route PyDreo delayed work through HA ``async_call_later``.

    Lifecycle (maintainers)
    -----------------------
    - **Install**: called once from ``async_setup_entry`` after ``PyDreo`` is
      constructed. Failures are caught by setup and fall back to Timer.
    - **Schedule**: may be invoked from HA **executor** threads (entity setters).
      Posts onto the **event loop** via ``call_soon_threadsafe`` →
      ``async_call_later``; when due, ``work`` runs in an **executor job** so
      device I/O never blocks the loop.
    - **Cancel**: device ``dispose()`` / ``stop_transport`` and this function's
      returned cancel handles; ``config_entry.async_on_unload`` cancels any
      remaining handles and clears the host scheduler on integration unload.
    """
    from homeassistant.core import callback as ha_callback
    from homeassistant.helpers.event import async_call_later

    # List (not set): async_call_later unsub callables are hashable, but a list
    # avoids any set/hash edge cases and keeps cancellation order stable. All
    # mutations run under active_lock (may be touched from executor + loop).
    active_cancel_handles: list[Callable[[], None]] = []
    active_lock = threading.Lock()

    def schedule_call_later(delay: float, work: Callable[[], None]) -> Callable[[], None]:
        """Schedule ``work`` after delay; return a thread-safe cancel function.

        Parameter is named ``work`` (not ``callback``) so it does not shadow the
        Home Assistant ``@ha_callback`` / ``@callback`` decorator used below.
        """
        cancelled = threading.Event()
        # Filled on the event loop when async_call_later returns its unsub handle.
        cancel_handle_box: list[Callable[[], None] | None] = [None]

        @ha_callback
        def _on_timer(_now) -> None:
            with active_lock:
                cancel_handle = cancel_handle_box[0]
                if cancel_handle is not None:
                    try:
                        active_cancel_handles.remove(cancel_handle)
                    except ValueError:
                        pass
                    cancel_handle_box[0] = None
            if cancelled.is_set():
                return
            # Device I/O (_send_command / websockets) is synchronous — run off the
            # event loop so settle work never blocks HA.
            hass.async_add_executor_job(work)

        def _schedule_on_loop() -> None:
            if cancelled.is_set():
                return
            cancel_handle = async_call_later(hass, delay, _on_timer)
            cancel_handle_box[0] = cancel_handle
            with active_lock:
                active_cancel_handles.append(cancel_handle)

        hass.loop.call_soon_threadsafe(_schedule_on_loop)

        def cancel() -> None:
            cancelled.set()

            def _cancel_on_loop() -> None:
                cancel_handle = cancel_handle_box[0]
                if cancel_handle is None:
                    return
                try:
                    cancel_handle()
                except Exception as ex:
                    # Teardown race: handle may already be invalid.
                    _LOGGER.debug("schedule_call_later.cancel: handle failed: %s", ex)
                finally:
                    with active_lock:
                        try:
                            active_cancel_handles.remove(cancel_handle)
                        except ValueError:
                            pass
                    cancel_handle_box[0] = None

            try:
                hass.loop.call_soon_threadsafe(_cancel_on_loop)
            except RuntimeError:
                # Event loop already closed during shutdown.
                pass

        return cancel

    pydreo_manager.set_schedule_call_later(schedule_call_later)

    def _cancel_all_pending() -> None:
        # Integration unload: cancel every outstanding settle timer, then drop
        # the host scheduler so any late schedule_call_later uses Timer (or no-ops
        # after devices are disposed).
        with active_lock:
            pending = list(active_cancel_handles)
            active_cancel_handles.clear()
        for cancel_handle in pending:
            try:
                cancel_handle()
            except Exception as ex:
                # Unload must finish even if a handle is already dead; log and continue.
                _LOGGER.debug(
                    "_cancel_all_pending: cancel_handle failed (%s): %s",
                    type(ex).__name__,
                    ex,
                )
        pydreo_manager.set_schedule_call_later(None)

    config_entry.async_on_unload(_cancel_all_pending)


async def async_setup_entry(hass: HomeAssistant, config_entry: ConfigEntry) -> bool:
    "HomeAssistant EntryPoint"
    _LOGGER.debug("async_setup_entry: Starting setup")

    username = config_entry.data.get(CONF_USERNAME)
    password = config_entry.data.get(CONF_PASSWORD)
    auto_reconnect = config_entry.options.get(CONF_AUTO_RECONNECT)
    if auto_reconnect is None:
        _LOGGER.debug("async_setup_entry: auto_reconnect is None.  Default to True")
        auto_reconnect = True

    region = config_entry.data.get(CONF_REGION)
    if region == "auto":
        region = None

    from .pydreo import LoginRejected, PyDreo
    from .pydreo.constant import DreoDeviceType

    if DEBUG_TEST_MODE:
        _LOGGER.error("async_setup_entry: DEBUG_TEST_MODE is True!")
        from .debug_test_mode import get_debug_test_mode_payload

        debug__test_mode_payload: dict = get_debug_test_mode_payload("custom_components/dreo")
        if debug__test_mode_payload is None:
            _LOGGER.error("async_setup_entry: Unable to get debug test mode payload.  Exiting setup.")
            return False
        pydreo_manager = PyDreo("TEST_EMAIL", "TEST_PASSWORD", redact=True, debug_test_mode=True, debug_test_mode_payload=debug__test_mode_payload, language=hass.config.language)
    else:
        pydreo_manager = PyDreo(username, password, region=region, language=hass.config.language)
        pydreo_manager.auto_reconnect = auto_reconnect

    # Prefer HA event-loop timers over raw threading.Timer for delayed device work.
    try:
        _install_ha_call_later_scheduler(hass, pydreo_manager, config_entry)
        _LOGGER.debug(
            "async_setup_entry: installed HA async_call_later scheduler for PyDreo"
        )
    except Exception as ex:
        # Integration continues with threading.Timer fallback; surface clearly.
        _LOGGER.warning(
            "async_setup_entry: failed to install HA call_later scheduler "
            "(%s: %s); delayed fixedconf settle will use threading.Timer fallback",
            type(ex).__name__,
            ex,
        )

    try:
        login = await hass.async_add_executor_job(partial(pydreo_manager.login, raise_on_rejection=True))
    except LoginRejected as err:
        raise ConfigEntryAuthFailed("Dreo rejected the account credentials") from err

    if not login:
        _LOGGER.error("async_setup_entry: Unable to login to the dreo server")
        raise ConfigEntryNotReady("Unable to login to the Dreo server")

    load_devices = await hass.async_add_executor_job(pydreo_manager.load_devices)

    if not load_devices:
        _LOGGER.error("async_setup_entry: Unable to load devices from the dreo server")
        raise ConfigEntryNotReady("Unable to load devices from the Dreo server")

    # Reserve devices before the next await so concurrent account setups cannot
    # both expose the same serial number.
    entries = hass.data.setdefault(DOMAIN, {})
    managed_serials = {
        device.serial_number
        for entry in entries.values()
        for device in entry.runtime_data.devices
    }
    devices = []
    for device in pydreo_manager.devices:
        if device.serial_number in managed_serials:
            _LOGGER.warning(
                "Skipping Dreo device %s: already managed by another account; "
                "reload this account after unloading the other account",
                device.serial_number,
            )
            continue
        devices.append(device)

    _LOGGER.debug("async_setup_entry: Checking for supported installed device types")
    device_types = set()
    for device in devices:
        device_types.add(device.type)
    _LOGGER.debug("async_setup_entry: Device types found are: %s", device_types)
    _LOGGER.info("async_setup_entry: %d Dreo devices available for this account", len(devices))

    platforms = set()
    if (
        DreoDeviceType.TOWER_FAN in device_types
        or DreoDeviceType.AIR_CIRCULATOR in device_types
        or DreoDeviceType.AIR_PURIFIER in device_types
        or DreoDeviceType.CEILING_FAN in device_types
    ):
        platforms.add(Platform.FAN)
        platforms.add(Platform.SENSOR)
        platforms.add(Platform.SWITCH)
        platforms.add(Platform.NUMBER)

    if (
        DreoDeviceType.CEILING_FAN in device_types
        or DreoDeviceType.AIR_CIRCULATOR in device_types
        or DreoDeviceType.AIR_PURIFIER in device_types
    ):
        platforms.add(Platform.LIGHT)
    if DreoDeviceType.AIR_PURIFIER in device_types:
        # Reset Filter, for purifiers that report filter life in percent.
        platforms.add(Platform.BUTTON)
    if DreoDeviceType.CEILING_FAN in device_types:
        # Diagnostic main-power sensor; see binary_sensor.py.
        platforms.add(Platform.BINARY_SENSOR)
    if DreoDeviceType.AIR_CIRCULATOR in device_types:
        platforms.add(Platform.SELECT)
        platforms.add(Platform.BUTTON)
        # Diagnostic settle-pending binary sensor for models with fixedconf settle.
        platforms.add(Platform.BINARY_SENSOR)

    if DreoDeviceType.HEATER in device_types or DreoDeviceType.AIR_CONDITIONER in device_types:
        platforms.add(Platform.CLIMATE)
        platforms.add(Platform.SENSOR)
        platforms.add(Platform.SWITCH)
        platforms.add(Platform.NUMBER)
    if DreoDeviceType.HEATER in device_types:
        # Heating and window sensors, and the ambient light, on models that have them (e.g. DR-HSH040S).
        platforms.add(Platform.BINARY_SENSOR)
        platforms.add(Platform.LIGHT)
        # Display Mode on tower fan/heater combos (DR-HSH016S).
        platforms.add(Platform.SELECT)

    if DreoDeviceType.HUMIDIFIER in device_types:
        platforms.add(Platform.HUMIDIFIER)
        platforms.add(Platform.SENSOR)
        platforms.add(Platform.SWITCH)
        platforms.add(Platform.NUMBER)
        platforms.add(Platform.SELECT)
        platforms.add(Platform.BINARY_SENSOR)
        platforms.add(Platform.LIGHT)
        platforms.add(Platform.BUTTON)

    if DreoDeviceType.DEHUMIDIFIER in device_types:
        platforms.add(Platform.HUMIDIFIER)
        platforms.add(Platform.FAN)
        platforms.add(Platform.BINARY_SENSOR)
        platforms.add(Platform.SENSOR)
        platforms.add(Platform.SWITCH)
        platforms.add(Platform.NUMBER)

    if DreoDeviceType.CHEF_MAKER in device_types:
        platforms.add(Platform.SENSOR)
        platforms.add(Platform.SWITCH)
        platforms.add(Platform.NUMBER)

    if DreoDeviceType.EVAPORATIVE_COOLER in device_types:
        platforms.add(Platform.FAN)
        platforms.add(Platform.SENSOR)
        platforms.add(Platform.SWITCH)
        platforms.add(Platform.NUMBER)
        platforms.add(Platform.BINARY_SENSOR)
        platforms.add(Platform.LIGHT)
        platforms.add(Platform.SELECT)

    pydreo_manager.start_transport()

    config_entry.runtime_data = DreoEntryData(pydreo_manager, devices, platforms)
    entries[config_entry.entry_id] = config_entry

    async def _async_set_rgbic_segments(call: ServiceCall) -> None:
        """Set the ordered RGBIC segment colors on a selected compatible device."""
        selected_device_id = call.data.get("device_id")
        colors = call.data.get("colors")
        device = None
        for entry in hass.data.get(DOMAIN, {}).values():
            device = _resolve_rgbic_segment_device(
                hass, entry.runtime_data.devices, selected_device_id
            )
            if device is not None:
                break
        if device is None:
            raise HomeAssistantError("The selected device does not support RGBIC segment colors")
        try:
            success = await hass.async_add_executor_job(
                partial(device.set_rgbic_segment_colors, colors)
            )
        except RgbicSegmentColorValidationError as err:
            raise ServiceValidationError(str(err)) from None
        except Exception as err:
            _LOGGER.warning("RGBIC segment write failed for %s (%s)", device.name, type(err).__name__)
            raise HomeAssistantError("RGBIC segment color write failed; check integration logs") from None
        if not success:
            raise HomeAssistantError("RGBIC segment color write failed; check integration logs")

    if not hass.services.has_service(DOMAIN, "set_rgbic_segments"):
        hass.services.async_register(
            DOMAIN,
            "set_rgbic_segments",
            _async_set_rgbic_segments,
            schema=RGBIC_SEGMENT_SERVICE_SCHEMA,
        )

    _LOGGER.debug("async_setup_entry: Platforms are: %s", platforms)

    setup_complete = False
    try:
        await hass.config_entries.async_forward_entry_setups(config_entry, platforms)
        setup_complete = True
    finally:
        if not setup_complete:
            try:
                await hass.async_add_executor_job(pydreo_manager.stop_transport)
            finally:
                _remove_runtime_entry(hass, config_entry)

    async def _update_listener(hass: HomeAssistant, config_entry: ConfigEntry):
        """Handle options update."""
        await hass.config_entries.async_reload(config_entry.entry_id)

    ## Create update listener
    config_entry.async_on_unload(config_entry.add_update_listener(_update_listener))

    return True


async def async_unload_entry(hass: HomeAssistant, config_entry: ConfigEntry) -> bool:
    """Unload a config entry."""
    entry_data = config_entry.runtime_data
    pydreo_manager = entry_data.manager
    if unload_ok := await hass.config_entries.async_unload_platforms(
        config_entry,
        entry_data.platforms,
    ):
        await hass.async_add_executor_job(pydreo_manager.stop_transport)
        _remove_runtime_entry(hass, config_entry)

    return unload_ok


def _remove_runtime_entry(hass: HomeAssistant, config_entry: ConfigEntry) -> None:
    """Release the account's device reservations and shared service if last."""
    hass.data[DOMAIN].pop(config_entry.entry_id)
    if not hass.data[DOMAIN]:
        hass.data.pop(DOMAIN)
        hass.services.async_remove(DOMAIN, "set_rgbic_segments")


async def async_remove_config_entry_device(hass: HomeAssistant, config_entry: ConfigEntry, device_entry: DeviceEntry) -> bool:
    """Remove a config entry from a device.

    This allows users to delete Dreo devices from the UI.
    Since Dreo devices are cloud-based and managed by the Dreo service,
    we can safely remove them from Home Assistant's device registry.
    """
    _LOGGER.debug(
        "async_remove_config_entry_device: Removing device %s (identifiers: %s) from config entry %s",
        device_entry.name,
        device_entry.identifiers,
        config_entry.entry_id,
    )

    # For cloud-based devices, we don't need to do any cleanup on the device itself.
    # The device will still exist in the Dreo cloud and can be re-added by reloading
    # the integration or if the device is discovered again.
    return True
