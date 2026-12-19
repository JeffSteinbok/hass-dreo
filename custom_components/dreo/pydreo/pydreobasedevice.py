"""Base class for all Dreo devices."""

import threading
import logging
import time
from collections.abc import Callable, Iterator
from typing import Dict
from typing import TYPE_CHECKING

from .commandoutbox import CommandOutbox, OutboxTiming
from .constant import (
    DreoDeviceType,
    REPORTED_KEY,
    POWERON_KEY,
    CONNECTED_KEY,
    STATE_KEY,
    TIMERON_KEY,
    TIMEROFF_KEY,
    TIMER_MAX_MINUTES,
)
from .controls import controls_conf, objects, preference_toggles
from .helpers import Helpers
from .models import DreoDeviceDetails

if TYPE_CHECKING:
    from pydreo import PyDreo

_LOGGER = logging.getLogger(__name__)


class UnknownProductError(Exception):
    """Exception thrown when we don't recognize a product of a device."""


class UnknownModelError(Exception):
    """Exception thrown when we don't recognize a model of a device."""


class PyDreoBaseDevice:
    """Base class for all Dreo devices.

    Has code to handle providing common attributes and comment event handling.
    """

    # Outgoing commands go through a per-device CommandOutbox so that
    # near-simultaneous key changes merge into one request (see the rationale
    # in commandoutbox.py). A device class may override this with
    # ``OutboxTiming.IMMEDIATE`` to restore synchronous per-key sends.
    _COMMAND_TIMING = OutboxTiming(quiet_period=0.10, max_wait=0.25, min_interval=0.50)
    # Disable readbacks on disposal without modifying the shared model definition.
    refresh_after_command = False

    def __init__(
        self,
        device_definition: DreoDeviceDetails,
        details: Dict[str, list],
        dreo: "PyDreo",
    ):
        self._device_definition = device_definition
        self._name = details.get("deviceName", None)
        self._device_id = details.get("deviceId", None)
        self._sn = details.get("sn", None)
        self._brand = details.get("brand", None)
        self._model = details.get("model", None)
        self._product_id = details.get("productId", None)
        self._product_name = details.get("productName", None)
        self._device_name = details.get("deviceName", None)
        self._shared = details.get("shared", None)
        self._series = details.get("series", None)
        self._series_name = details.get("seriesName", None)
        self._color = details.get("color", None)
        self._preference_toggles = preference_toggles(details) if device_definition.device_type != DreoDeviceType.UNKNOWN else {}
        self._preference_states: dict[str, bool] = {}

        self._dreo = dreo
        self._is_on = False
        self._connected = None
        self._timer_on = None
        self._timer_off = None

        self._feature_key_names: Dict[str, str] = {}

        self.raw_state = None
        self._attr_cbs = []
        self._lock = threading.Lock()
        self._rgbic_effect_cancel: Callable[[], None] | None = None
        self._rgbic_effect_generation = 0
        self._rgbic_effect_disposed = False
        if device_definition.refresh_after_command:
            self.refresh_after_command = True

        self._outbox = CommandOutbox(
            name=self._name,
            timing=self._COMMAND_TIMING,
            send=lambda params: self._dreo.send_command(self, params),
            # Bound method, so a host scheduler installed after construction
            # (HA wires async_call_later during setup) is picked up.
            schedule=self._dreo.schedule_call_later,
            on_submit=self._apply_optimistic_state,
            finalize=self._finalize_command_params,
            on_sent=self._on_command_sent,
        )

    def __repr__(self):
        # Representation string of object.
        return f"<{self.__class__.__name__}:{self._name}>"

    def get_server_update_key_value(self, message: dict, key: str):
        """Helper method to get values from a WebSocket update in a safe way."""
        if (message is not None) and (isinstance(message, dict)) and (REPORTED_KEY in message) and (isinstance(message[REPORTED_KEY], dict)):
            reported: dict = message[REPORTED_KEY]

            if (reported is not None) and (key in reported):
                value = reported[key]
                _LOGGER.debug("report_value: %s reported: %s", key, value)
                return value

        return None

    def is_preference_supported(self, preference_type: str, details: dict) -> bool:
        """Check if a preference type is supported."""
        _LOGGER.debug("is_preference_supported: Checking for preference type %s", preference_type)
        return any(item.get("type") == preference_type for item in objects(controls_conf(details).get("preference")))

    def preference_switches(self) -> Iterator[tuple[str, str]]:
        """Only REST-confirmed boolean preferences can create entities."""
        for cmd in self._preference_states:
            yield self._preference_toggles[cmd]["key"], cmd

    def preference_enabled(self, cmd: str) -> bool:
        """Translate a raw device flag into the advertised switch polarity."""
        return self._preference_states[cmd] != self._preference_toggles[cmd]["reverse"]

    def set_preference(self, cmd: str, enabled: bool) -> None:
        """Use the same polarity for writes and reads."""
        if self.preference_enabled(cmd) != enabled:
            self._send_command(cmd, enabled != self._preference_toggles[cmd]["reverse"])

    def get_setting(self, dreo: "PyDreo", setting_name: str, default_value: any) -> any:
        """Get the value of a preference."""
        _LOGGER.debug("get_setting: %s", setting_name)
        setting_val = dreo.get_device_setting(self, setting_name)
        if setting_val is None:
            _LOGGER.debug("get_setting: %s not found.  Using default value.", setting_name)
            setting_val = default_value

        _LOGGER.debug("get_setting: %s -> %s", setting_name, setting_val)
        return setting_val

    def handle_server_update_base(self, message, *, notify: bool = True):
        """Apply a partial update. Command readbacks notify after releasing the snapshot lock."""
        if _LOGGER.isEnabledFor(logging.DEBUG):
            _LOGGER.debug("handle_server_update_base: %s received %s", self.name, Helpers.api_log_json(message))

        for cmd in tuple(self._preference_states):
            value = self.get_server_update_key_value(message, cmd)
            if isinstance(value, bool):
                self._preference_states[cmd] = value

        val_connected = self.get_server_update_key_value(message, CONNECTED_KEY)
        if isinstance(val_connected, bool):
            _LOGGER.debug("handle_server_update_base: connected: %s --> %s", self._connected, val_connected)
            self._connected = val_connected

        if self._timer_on is not None:
            val_timer_on = self._timer_duration(self.get_server_update_key_value(message, TIMERON_KEY))
            if val_timer_on is not None:
                self._timer_on = val_timer_on

        if self._timer_off is not None:
            val_timer_off = self._timer_duration(self.get_server_update_key_value(message, TIMEROFF_KEY))
            if val_timer_off is not None:
                self._timer_off = val_timer_off

        # This method exists so that we can run the polymorphic function to process updates, and then
        # run a _do_callbacks() command safely afterwards.
        self.handle_server_update(message)
        if notify:
            self._do_callbacks()

    def set_connected(self, connected: bool, notify: bool = True) -> None:
        """Record a connectivity change pushed by the cloud (device-online / device-offline)."""
        _LOGGER.debug("set_connected: {%s}: connected: %s --> %s", self.name, self._connected, connected)
        self._connected = connected
        if notify:
            self._do_callbacks()

    def handle_server_update(self, message: dict):
        """Method to process WebSocket message"""

    def _send_command(self, command_key: str, value):
        """Send a command to the Dreo servers via WebSocket."""
        _LOGGER.debug("_send_command: %s-> %s", command_key, value)
        self._send_command_batch({command_key: value})

    def _send_command_batch(self, params: dict) -> None:
        """Send several key changes as ONE command.

        The keys are guaranteed to ship together in a single request (the
        hardware applies multi-key commands atomically); single-key
        ``_send_command`` calls make no such grouping promise, though the
        outbox may still merge them with a concurrent burst.
        """
        if self.refresh_after_command:
            self._dreo.cancel_command_refresh(self, keep_targets=True)
        self._outbox.submit(params)

    def _apply_optimistic_state(self, params: dict) -> None:
        """Hook: fold keys we are about to send into local state.

        Called by the outbox at submit time with the caller's keys and at
        flush time with any keys ``_finalize_command_params`` derived. Base
        implementation is a no-op; setters that update their own attributes
        keep doing so themselves.
        """

    def _finalize_command_params(self, params: dict) -> dict:
        """Hook: adjust a merged batch just before it is sent.

        Base implementation returns the batch unchanged. Device classes with
        cross-key semantics (e.g. the ceiling fan's whole-device power gate)
        override this to derive extra keys from the merged final state.
        """
        return params

    def _on_command_sent(self) -> None:
        """Hook: called after each send attempt (success or failure).

        Base implementation is a no-op.
        """

    def _set_setting(self, setting_key: str, value):
        """Set a setting on the device."""
        _LOGGER.debug("_set_setting: %s-> %s", setting_key, value)
        self._dreo.set_device_setting(self, setting_key, value)

    def get_state_update_value(self, state: dict, key: str):
        """Get a value from the state update in a safe manner."""
        if key in state:
            key_val_object = state[key]
            if key_val_object is not None:
                if isinstance(key_val_object, dict) and STATE_KEY in key_val_object:
                    _LOGGER.debug(
                        "get_state_update_value: %s-> %s",
                        key,
                        key_val_object[STATE_KEY],
                    )
                    return key_val_object[STATE_KEY]
                _LOGGER.debug("get_state_update_value: %s-> raw value %s", key, key_val_object)
                return key_val_object

        _LOGGER.debug("get_state_update_value: State value (%s) not present.  Device: %s", key, self.name)
        return None

    def get_state_update_value_mapped(self, state: dict, key: str, mapping: dict):
        """Get a value from the state update in a safe manner, and map it to something."""
        raw_value = self.get_state_update_value(state, key)

        if raw_value is not None:
            if raw_value in mapping:
                return mapping[raw_value]
            else:
                _LOGGER.error("get_state_update_value_mapped: Value (%s) not in mapping for key %s.  Device: %s", raw_value, key, self.name)
        else:
            _LOGGER.debug("get_state_update_value_mapped: State value (%s) not present.  Device: %s", key, self.name)

        return None

    def update_state(self, state: dict):
        """Process the state dictionary from the REST API."""
        if _LOGGER.isEnabledFor(logging.DEBUG):
            _LOGGER.debug("update_state: %s", Helpers.api_log_json(state))

        for cmd in self._preference_toggles:
            # Leave leveled and RGBIC lights to the dedicated light platform.
            if cmd == "rgbalwayson" and (
                "rgblevel" in state or self.device_definition.ambient_light_levels or self.device_definition.supports_rgbic_mode_light
            ):
                continue
            value = self.get_state_update_value(state, cmd)
            if isinstance(value, bool):
                self._preference_states[cmd] = value

        # TODO: Inconsistent placement of POWERON between BaseDevice and Fan for State/WebSocket
        self._is_on = self.get_state_update_value(state, POWERON_KEY)

        connected_val = self.get_state_update_value(state, CONNECTED_KEY)
        if connected_val is not None:
            self._connected = connected_val

        self._timer_on = self._timer_duration(self.get_state_update_value(state, TIMERON_KEY))
        self._timer_off = self._timer_duration(self.get_state_update_value(state, TIMEROFF_KEY))

    @staticmethod
    def _timer_duration(value) -> int | None:
        """Extract the minutes remaining from a ``{"du": ..., "ts": ...}`` timer value."""
        if isinstance(value, dict):
            value = value.get("du")
        return value if isinstance(value, int) and not isinstance(value, bool) else None

    @property
    def timer_on(self) -> int | None:
        """Minutes remaining on the auto turn-on timer, or None if unsupported."""
        return self._timer_on

    @timer_on.setter
    def timer_on(self, value: int) -> None:
        """Set the auto turn-on timer, in minutes. Use 0 to cancel the timer."""
        self._set_timer("timer_on", TIMERON_KEY, value)

    @property
    def timer_off(self) -> int | None:
        """Minutes remaining on the auto turn-off timer, or None if unsupported."""
        return self._timer_off

    @timer_off.setter
    def timer_off(self, value: int) -> None:
        """Set the auto turn-off timer, in minutes. Use 0 to cancel the timer."""
        self._set_timer("timer_off", TIMEROFF_KEY, value)

    def _set_timer(self, name: str, command_key: str, value: int) -> None:
        _LOGGER.debug("%s: %s.setter(%s)", name, name, value)
        current = getattr(self, f"_{name}")
        if current is None:
            raise NotImplementedError(f"{self.__class__.__name__}: Attempting to set {name} on a device that doesn't support it.")
        value = int(value)
        if not 0 <= value <= TIMER_MAX_MINUTES:
            _LOGGER.error("%s: Timer duration %s is not in the acceptable range: (0, %s)", name, value, TIMER_MAX_MINUTES)
            return
        if current == value:
            _LOGGER.debug("%s: value already %s, skipping command", name, value)
            return
        self._send_command(command_key, {"ts": int(time.time()), "du": value})

    def _cancel_pending_rgbic_effect_locked(self) -> None:
        """Cancel pending RGBIC effect work. Caller must hold ``_lock``."""
        self._rgbic_effect_generation += 1
        if self._rgbic_effect_cancel is None:
            return
        try:
            self._rgbic_effect_cancel()
        except Exception as ex:
            _LOGGER.debug("RGBIC effect cancel failed for %s: %s", self.name, ex)
        self._rgbic_effect_cancel = None

    def cancel_pending_rgbic_effect(self) -> None:
        """Cancel an RGBIC effect that has not yet reached the REST API."""
        with self._lock:
            self._cancel_pending_rgbic_effect_locked()

    def _schedule_rgbic_effect(
        self,
        effect_name: str,
        apply: Callable[[], bool],
        *,
        wake: Callable[[], None] | None = None,
        on_success: Callable[[], None] | None = None,
    ) -> None:
        """Wake the light and delay the effect command until it is ready."""
        with self._lock:
            if self._rgbic_effect_disposed:
                return
            self._cancel_pending_rgbic_effect_locked()
            generation = self._rgbic_effect_generation

        if wake is not None:
            wake()

        def apply_after_wake() -> None:
            with self._lock:
                if generation != self._rgbic_effect_generation:
                    return
                self._rgbic_effect_cancel = None
            try:
                success = apply()
            except Exception:
                _LOGGER.exception("set_rgbic_effect: Failed to apply %s on %s", effect_name, self.name)
                return
            if not success:
                _LOGGER.warning("set_rgbic_effect: Unable to apply %s on %s", effect_name, self.name)
                return
            if on_success is not None:
                with self._lock:
                    if generation != self._rgbic_effect_generation:
                        return
                    on_success()
                self._do_callbacks()

        # The Dreo app waits about 600 ms after enabling the light.
        cancel = self._dreo.schedule_call_later(0.6, apply_after_wake)
        with self._lock:
            if generation == self._rgbic_effect_generation:
                self._rgbic_effect_cancel = cancel
            else:
                cancel()

    def dispose(self) -> None:
        """Release device-owned resources (timers, workers, etc.).

        Called when the PyDreo manager tears down (integration unload). Subclasses
        that schedule background work should override and cancel it here so
        callbacks cannot run against torn-down state.

        Drops any batched-but-unsent commands so no outbox timer fires against a
        torn-down connection; subclasses that override must call super().
        """
        with self._lock:
            self._rgbic_effect_disposed = True
            self._cancel_pending_rgbic_effect_locked()
        if self.refresh_after_command:
            self.refresh_after_command = False
            self._dreo.cancel_command_refresh(self)
        self._outbox.cancel()

    def add_attr_callback(self, cb):
        """Add a callback to be called by _do_callbacks."""
        with self._lock:
            self._attr_cbs.append(cb)

    def _do_callbacks(self):
        """Run all registered callbacks."""
        cbs = []
        with self._lock:
            for cb in self._attr_cbs:
                cbs.append(cb)
        for cb in cbs:
            try:
                cb()
            except Exception as ex:
                _LOGGER.error("_do_callbacks: Callback %s raised: %s", cb, ex)

    @property
    def device_definition(self) -> DreoDeviceDetails:
        """Returns the device definition."""
        return self._device_definition

    @property
    def name(self):
        """Returns the device name."""
        return self._name

    @property
    def device_id(self):
        """Returns the device's id."""
        return self._device_id

    @property
    def serial_number(self):
        """Returns the device's serial number."""
        return self._sn

    @property
    def brand(self):
        """Returns the device's manufacturer."""
        return "Dreo"

    @property
    def type(self):
        """Returns the device's type."""
        return self._device_definition.device_type

    @property
    def model(self):
        """Returns the device's model number."""
        return self._model

    @property
    def product_id(self):
        """Returns the device's product ID."""
        return self._product_id

    @property
    def product_name(self):
        """Return's the device's product name."""
        return self._product_name

    @property
    def device_name(self):
        """Returns the device's name"""
        return self._device_name

    @property
    def shared(self):
        """Returns true if the device is shared"""
        return self._shared

    @property
    def series(self):
        """Returns the series of the model of the device"""
        return self._series

    @property
    def series_name(self):
        """Returns the series name of the device model"""
        return self._series_name

    @property
    def color(self):
        """Returns the color of the device. Maybe use for an image at some point"""
        return self._color

    @property
    def connected(self) -> bool | None:
        """Returns True if the device is connected, None if unknown."""
        return self._connected

    def is_feature_supported(self, feature: str) -> bool:
        """Does this device support a given feature"""
        _LOGGER.debug("is_feature_supported: Checking if %s supports feature %s", self, feature)
        property_name = feature
        if hasattr(self, property_name):
            val = getattr(self, property_name)
            if val is not None:
                _LOGGER.debug("is_feature_supported: %s found attribute for %s --> %s", self, property_name, val)
                return True

        return False
