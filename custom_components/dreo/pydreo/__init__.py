"""Dreo API Library."""

# flake8: noqa
# from .pydreo import PyDreo
import logging
import re
import threading
import sys

import json
from dataclasses import dataclass, field
from functools import partial
from itertools import chain
from time import monotonic
from typing import Callable, NoReturn, Optional, Tuple, TypeAlias
from asyncio.exceptions import CancelledError

from .constant import *
from .helpers import Helpers
from .models import *
from .commandtransport import CommandTransport, LoginRejected
from .pydreobasedevice import PyDreoBaseDevice, UnknownModelError, UnknownProductError
from .pydreounknowndevice import PyDreoUnknownDevice
from .pydreotowerfan import PyDreoTowerFan
from .pydreoaircirculator import PyDreoAirCirculator
from .pydreoceilingfan import PyDreoCeilingFan
from .pydreoairpurifier import PyDreoAirPurifier, RgbicSegmentColorValidationError
from .pydreoheater import PyDreoHeater
from .pydreoairconditioner import PyDreoAC
from .pydreochefmaker import PyDreoChefMaker
from .pydreohumidifier import PyDreoHumidifier
from .pydreodehumidifier import PyDreoDehumidifier
from .pydreoevaporativecooler import PyDreoEvaporativeCooler

_LOGGER = logging.getLogger(__name__)

_COMMAND_ACK_TIMEOUT = 2  # seconds to wait for server to confirm command
_ACK_METHOD_NAMES = {"control-report", "control-reply"}  # consider fast server reply and later device confirmation as ack
_MAX_COMMAND_RETRIES = 2  # retry failed commands up to this many times
_COMMAND_REFRESH_DELAY = 5
_COMMAND_REFRESH_RETRY_DELAY = 10  # One final read around 15 seconds after the command (#1129).


def _normalize_catalog_language(language: str | None) -> str:
    """Return a valid BCP-47 base language, defaulting to English.

    Dreo does not recognize the tested regional catalog codes directly.
    """
    if not isinstance(language, str):
        return "en"
    language = language.strip()
    if not re.fullmatch(r"[A-Za-z]{2,3}(?:-[A-Za-z0-9]{1,8})*", language):
        return "en"
    return language.split("-", maxsplit=1)[0].lower()


def _rgbic_catalog_has_effects(catalog: dict, *, include_remote: bool = False) -> bool:
    """Return whether a DREO catalog contains selectable effects."""
    sections = [("basicEffects", 0), ("sceneEffects", 3)]
    if include_remote:
        sections.append(("remoteEffects", 2))
    for key, effect_type in sections:
        effects = catalog.get(key)
        if not isinstance(effects, list):
            continue
        if any(
            isinstance(effect, dict)
            and effect.get("effectType") == effect_type
            and effect.get("id")
            and effect.get("referencedId")
            and effect.get("name")
            for effect in effects
        ):
            return True
    return False

# Host delayed scheduler: (delay_seconds, work) -> cancel_fn.
# Home Assistant installs async_call_later; tests inject a manual scheduler.
ScheduleCallLater: TypeAlias = Callable[[float, Callable[[], None]], Callable[[], None]]

# control-reply is the server echoing what it ACCEPTED, not what the device did:
# it is unicast to the issuing connection and arrives before (or without) any
# device execution. Applying it as device state corrupts the local cache when the
# device doesn't follow through. Only these methods carry actual device state.
#
# device-online is the device's own full state snapshot, pushed when it
# (re)connects to the cloud. Unlike control-reply it is real device state, and it
# is the only notification we get when a device comes back from a mains outage in
# its power-on default (e.g. air circulators return with poweron=False). Dropping
# it leaves HA showing the pre-outage state indefinitely, and the same-value
# guards in the power setters then turn turn_on into a silent no-op.
_STATE_METHOD_NAMES = {"report", "control-report", "device-online"}

# Sent by the cloud when a device drops off (e.g. unplugged). It carries no
# "reported" state, only the device serial, so it is handled as a connectivity
# change rather than as state.
_DEVICE_OFFLINE_METHOD = "device-offline"
_DEVICE_ONLINE_METHOD = "device-online"


class DreoCommandRejectedError(Exception):
    """The Dreo server rejected a command (e.g. error 500003, "instruction validate failed")."""


@dataclass
class _CommandRefresh:
    """Unconfirmed writes for one device, protected by the snapshot lock."""

    targets: dict = field(default_factory=dict)
    # A report can arrive during send. Keep these separate until we know if the send succeeded.
    sending: dict = field(default_factory=dict)
    partial_reports: int = 0

    def consume_report(self, reported: object) -> bool:
        """Retire reported keys even if their values differ. Return True when all are covered."""
        if isinstance(reported, dict):
            for key, value in reported.items():
                if value is not None:
                    self.targets.pop(key, None)
                    self.sending.pop(key, None)
        self.partial_reports += 1
        return not self.targets and not self.sending

    def apply_snapshot(self, device: PyDreoBaseDevice, response: dict, expected: dict | None) -> bool:
        """Reconcile pending fields without rolling back newer reports or erasing missing fields."""
        mixed = response[DATA_KEY][MIXED_KEY]
        if not isinstance(mixed, dict) or not mixed:
            return False
        values = {key: value for key in self.targets if (value := device.get_state_update_value(mixed, key)) is not None}
        # The final read can disagree with a write, but missing state is never confirmation.
        if not values:
            _LOGGER.debug("Ignoring command snapshot without any pending fields")
            return False
        if expected is not None and values != expected:
            # A lagging snapshot could undo a setter's optimistic change and
            # make its same-value guard suppress the user's next command.
            return False

        previous = device.raw_state.get(DATA_KEY) if isinstance(device.raw_state, dict) else None
        prior_mixed = previous.get(MIXED_KEY) if isinstance(previous, dict) else None
        complete = isinstance(prior_mixed, dict) and prior_mixed.keys() <= mixed.keys() and values.keys() == self.targets.keys()
        if self.partial_reports or not complete:
            # The full REST parser resets omitted fields. Apply only the outstanding
            # keys through the partial-update path and keep the last full raw snapshot.
            device.handle_server_update_base({REPORTED_KEY: values}, notify=False)
        else:
            device.update_state(mixed)
            device.raw_state = response
        return True


_DREO_DEVICE_TYPE_TO_CLASS = {
    DreoDeviceType.TOWER_FAN: PyDreoTowerFan,
    DreoDeviceType.AIR_CIRCULATOR: PyDreoAirCirculator,
    DreoDeviceType.AIR_PURIFIER: PyDreoAirPurifier,
    DreoDeviceType.CEILING_FAN: PyDreoCeilingFan,
    DreoDeviceType.HEATER: PyDreoHeater,
    DreoDeviceType.AIR_CONDITIONER: PyDreoAC,
    DreoDeviceType.CHEF_MAKER: PyDreoChefMaker,
    DreoDeviceType.HUMIDIFIER: PyDreoHumidifier,
    DreoDeviceType.DEHUMIDIFIER: PyDreoDehumidifier,
    DreoDeviceType.EVAPORATIVE_COOLER: PyDreoEvaporativeCooler,
}


class PyDreo:
    """Dreo API functions.

    Threading model (when used under Home Assistant)
    ------------------------------------------------
    - HA entity setters (``set_native_value``, select, etc.) are **sync** and HA
      typically runs them on **executor threads**, not the event loop.
    - ``schedule_call_later`` posts delayed work onto the **HA event loop**
      (``async_call_later``) via a host-installed scheduler, then the settle
      callback re-enters an **executor job** so ``_send_command`` / websocket
      I/O never blocks the loop.
    - WebSocket receive/dispatch runs on the **transport thread** (or its
      callbacks); device state updates may therefore race with setters and are
      protected by per-device locks where needed (e.g. fixedconf).
    - On unload, ``stop_transport`` calls ``device.dispose()`` and the HA
      config-entry unload path cancels outstanding scheduled handles.

    Without a host scheduler (standalone library / unit tests), delayed work
    falls back to ``threading.Timer`` (daemon).
    """

    def __init__(
        self,
        username,
        password,
        redact=True,
        debug_test_mode=False,
        debug_test_mode_payload=None,
        token=None,
        region: str | None = None,
        language: str | None = None,
    ) -> None:
        """Initialize Dreo class with username, password and time zone."""
        self._re_login_lock = threading.Lock()
        self._transport = CommandTransport(
            self._transport_consume_message,
            self._transport_reconnected,
            auth_failed_callback=partial(self._re_login, raise_on_rejection=True),
        )
        self._transport_reconnect_generation = 0
        self._transport_reconnect_lock = threading.Lock()
        # Reports and, on reply-only models, new commands supersede older snapshots.
        self._device_state_generations: dict[str, int] = {}
        self._command_refresh_cancels: dict[str, Callable[[], None]] = {}
        # Unconfirmed writes survive rescheduling. Only REST or device reports supply state.
        self._command_refreshes: dict[str, _CommandRefresh] = {}

        if region in (DREO_AUTH_REGION_NA, DREO_AUTH_REGION_EU):
            self.auth_region = region
        else:
            self.auth_region = DREO_AUTH_REGION_NA
            if region not in (None, "auto"):
                _LOGGER.warning("__init__: Invalid auth region %s. Defaulting to %s", region, DREO_AUTH_REGION_NA)

        self._redact = redact
        self.catalog_language = _normalize_catalog_language(language)
        if redact:
            self.redact = redact
        self.raw_response = None
        self.username: str = username.strip() if isinstance(username, str) else username
        self.password: str = password
        self.token = token
        self.account_id = None
        self.enabled = False
        self._dev_list = {}
        self._device_list_by_sn = {}
        self.devices: list[PyDreoBaseDevice] = []

        self.debug_test_mode: bool = debug_test_mode
        self.debug_test_mode_payload: dict = debug_test_mode_payload

        self._command_condition = threading.Condition()
        self._pending_command_device: Optional[str] = None
        self._pending_command_params: Optional[dict] = None
        self._ack_received: bool = False
        # (error_code, error_msg) when the server's reply to the in-flight command was a rejection.
        self._command_rejection: Optional[Tuple[object, object]] = None

        # Host-provided delayed scheduler; see ScheduleCallLater / class docstring.
        self._schedule_call_later: ScheduleCallLater | None = None
        # Log once if delayed work falls back to threading.Timer (no host scheduler).
        self._logged_timer_fallback: bool = False

        if self.debug_test_mode:
            _LOGGER.error("__init__: Debug Test Mode is enabled!")
            if self.debug_test_mode_payload is None:
                _LOGGER.error("__init__: Debug Test Mode payload is None!")

    @property
    def api_server_region(self) -> str:
        """Return region."""
        if self.auth_region == DREO_AUTH_REGION_NA:
            return DREO_API_REGION_US
        elif self.auth_region == DREO_AUTH_REGION_EU:
            return DREO_API_REGION_EU
        else:
            _LOGGER.error("api_server_region: Invalid Auth Region: %s", self.auth_region)
            raise ValueError(f"Invalid Auth Region: {self.auth_region}")

    @property
    def auto_reconnect(self) -> bool:
        """Return auto_reconnect option."""
        return self._transport.auto_reconnect

    @auto_reconnect.setter
    def auto_reconnect(self, value: bool) -> None:
        """Set auto_reconnect option."""
        _LOGGER.debug("auto_reconnect.setter: Setting auto_reconnect to %s", value)
        self._transport.auto_reconnect = value

    @property
    def redact(self) -> bool:
        """Return debug flag."""
        return self._redact

    @redact.setter
    def redact(self, new_flag: bool) -> None:
        """Set debug flag."""
        if new_flag:
            Helpers.shouldredact = True
        elif new_flag is False:
            Helpers.shouldredact = False
        self._redact = new_flag

    @staticmethod
    def set_dev_id(devices: list) -> list:
        """Return device list, filtering out devices without a deviceId."""
        return [dev for dev in devices if isinstance(dev, dict) and dev.get("deviceId") is not None]

    def _process_devices(self, dev_list: list) -> bool:
        """Instantiate Device Objects."""
        if not dev_list:
            return True
        devices = self.set_dev_id(dev_list)
        _LOGGER.debug("_process_devices: Processing devices")
        num_devices = 0
        for _, v in self._dev_list.items():
            if isinstance(v, list):
                num_devices += len(v)
            else:
                num_devices += 1

        if not devices:
            _LOGGER.warning("_process_devices: No devices found in api return")
            return False
        if num_devices == 0:
            _LOGGER.debug("_process_devices: New device list initialized")
        # else:
        #    self.remove_old_devices(devices)

        # detail_keys = ['deviceType', 'deviceName', 'deviceStatus']
        initial_device_count = len(self.devices)
        for dev in devices:
            # Get the state of the device...separate API call...boo
            try:
                model = dev.get("model", None)

                _LOGGER.debug("_process_devices: Found device with model %s", model)

                device_details = None
                if model is not None:
                    # Get the prefix of the model number to match against the supported devices.
                    # Not all models will have known prefixes.
                    model_prefix = None
                    for prefix in SUPPORTED_MODEL_PREFIXES:
                        if model[: len(prefix) :] == prefix:
                            model_prefix = prefix
                            _LOGGER.debug("_process_devices: Prefix %s assigned from model %s", model_prefix, model)
                            break

                    if model in SUPPORTED_DEVICES:
                        _LOGGER.debug("_process_devices: Device %s found!", model)
                        device_details = SUPPORTED_DEVICES[model]
                    elif model_prefix is not None and model_prefix in SUPPORTED_DEVICES:
                        _LOGGER.debug("_process_devices: Device %s found! via prefix %s", model, model_prefix)
                        device_details = SUPPORTED_DEVICES[model_prefix]

                # If device_details is None at this point, we have an unknown device model.
                # Unsupported/Unknown Device. Load the state, but store it in an "unsupported objects"
                # list for later use in diagnostics.
                device_class = None

                if device_details is not None:
                    device_class = _DREO_DEVICE_TYPE_TO_CLASS.get(device_details.device_type, None)
                else:
                    device_details = DreoDeviceDetails(device_type=DreoDeviceType.UNKNOWN)

                if device_class is None:
                    device_class = PyDreoUnknownDevice

                device: PyDreoBaseDevice = device_class(device_details, dev, self)

                self.load_device_state(device)

                if device_details.override_fn is not None:
                    device_details.override_fn(device)

                self._device_list_by_sn[device.serial_number] = device
                self.devices.append(device)
            except UnknownModelError as ume:
                _LOGGER.warning("_process_devices: Unknown device model: %s", ume)
                _LOGGER.debug("_process_devices: %s", Helpers.api_log_json(dev))
            except Exception:
                _LOGGER.exception("_process_devices: Failed to initialize device %s", dev.get("deviceId"))

        if len(self.devices) == initial_device_count:
            _LOGGER.warning("_process_devices: None of the reported devices initialized")
            return False
        return True

    def load_devices(self) -> bool:
        """Load devices from API. This is called once upon initialization."""
        if not self.enabled:
            return False

        proc_return = False

        response = None

        if self.debug_test_mode:
            _LOGGER.debug("load_devices: Debug Test Mode is enabled.  Using test payload.")
            response = self.debug_test_mode_payload.get("get_devices", None)
        else:
            response, _ = self.call_dreo_api(DREO_API_DEVICELIST)

        # Stash the raw response for use by the diagnostics system, so we don't have to pull
        # logs
        self.raw_response = response

        if response and Helpers.code_check(response):
            data = response.get(DATA_KEY)
            device_list = data.get(LIST_KEY) if isinstance(data, dict) else None
            if isinstance(device_list, list):
                proc_return = self._process_devices(device_list)
            else:
                _LOGGER.error("load_devices: Device list in response not found")
        else:
            _LOGGER.warning("load_devices: Error retrieving device list")

        return proc_return

    def load_device_state(
        self,
        device: PyDreoBaseDevice,
        *,
        expected_transport_reconnect_generation: int | None = None,
        expected_command_generation: int | None = None,
        expected_command_params: dict | None = None,
    ) -> bool:
        """Load a REST state snapshot at initialization, after reconnect or after a command."""
        _LOGGER.debug("load_device_state: %s, enabled: %s", device.name, self.enabled)
        if not self.enabled:
            return False

        serial_number = device.serial_number
        reconnect_refresh = expected_transport_reconnect_generation is not None
        command_refresh = expected_command_generation is not None
        log_failure = _LOGGER.warning if command_refresh else _LOGGER.error
        attempts = 2 if reconnect_refresh else 1

        for _ in range(attempts):
            with self._transport_reconnect_lock:
                if reconnect_refresh and expected_transport_reconnect_generation != self._transport_reconnect_generation:
                    return False
                state_generation = self._device_state_generations.get(serial_number, 0)
                refresh = self._command_refreshes.get(serial_number)
                partial_reports = refresh.partial_reports if refresh else 0
                if command_refresh:
                    if expected_command_generation != state_generation or refresh is None:
                        return False
                    self._command_refresh_cancels.pop(serial_number, None)

            if self.debug_test_mode:
                _LOGGER.debug("load_device_state: Debug Test Mode is enabled.  Using test payload.")
                response = self.debug_test_mode_payload.get(serial_number)
            else:
                response, _ = self.call_dreo_api(DREO_API_DEVICESTATE, {DEVICESN_KEY: serial_number})

            with self._transport_reconnect_lock:
                if reconnect_refresh and expected_transport_reconnect_generation != self._transport_reconnect_generation:
                    return False
                # A partial report invalidates a full reconnect snapshot. A command
                # read can still recover the fields the report did not cover.
                if state_generation != self._device_state_generations.get(serial_number, 0) or (
                    reconnect_refresh and refresh is not None and refresh.partial_reports != partial_reports
                ):
                    if command_refresh:
                        return False
                    if reconnect_refresh:
                        # Retry once so fields missing from the report can still recover.
                        continue

                if not command_refresh:
                    device.raw_state = response
                if not response or not Helpers.code_check(response):
                    log_failure("load_device_state: Error retrieving device state: %s", device.name)
                    return False
                if not isinstance(response.get(DATA_KEY), dict) or MIXED_KEY not in response[DATA_KEY]:
                    log_failure("load_device_state: Mixed state in response not found: %s", device.name)
                    return False

                if command_refresh:
                    if not refresh.apply_snapshot(device, response, expected_command_params):
                        return False
                    # A reconnect read already in flight must not overwrite this snapshot.
                    self._advance_device_state_locked(serial_number)
                else:
                    device.update_state(response[DATA_KEY][MIXED_KEY])
                return True

        _LOGGER.debug("load_device_state: Ignoring stale reconnect snapshots for %s", device.name)
        return False

    def login(self, *, raise_on_rejection: bool = False) -> bool:
        """Return login success, optionally raising on a credential failure."""

        if self.debug_test_mode:
            self.enabled = True
            _LOGGER.debug("login: Debug Test Mode is enabled.  Skipping login.")
            return True

        if self.token is not None:
            # Support token format "token:REGION" (e.g., "abc123:NA" or "abc123:EU")
            if ":" in self.token:
                self.token, self.auth_region = self.token.rsplit(":", 1)
            _LOGGER.debug("login: Token already provided. Skipping login.")
            self.enabled = True
            return True

        user_check = isinstance(self.username, str) and len(self.username) > 0
        pass_check = isinstance(self.password, str) and len(self.password) > 0
        if raise_on_rejection and not (user_check and pass_check):
            raise LoginRejected
        if user_check is False:
            _LOGGER.error("login: Username invalid")
            return False
        if pass_check is False:
            _LOGGER.error("login: Password invalid")
            return False
        for allow_redirect in (True, False):
            response, status_code = self.call_dreo_api(DREO_API_LOGIN)

            if response is None:
                status_msg = f"status: {status_code}" if status_code else "no status code"
                _LOGGER.error("login: No response from Dreo API (%s). Check network connectivity and API endpoint.", status_msg)
                return False

            if not Helpers.code_check(response):
                break
            data = response.get(DATA_KEY)
            if not isinstance(data, dict):
                _LOGGER.error("login: Invalid login response data")
                return False
            auth_region = data.get(REGION_KEY)
            if auth_region not in (DREO_AUTH_REGION_NA, DREO_AUTH_REGION_EU):
                _LOGGER.error("login: Missing or unsupported auth region in API response")
                return False
            _LOGGER.info("login: Dreo Auth reports user region as: %s", auth_region)
            if auth_region != self.auth_region:
                if not allow_redirect:
                    _LOGGER.error("login: Dreo Auth returned a different region after retrying")
                    return False
                _LOGGER.info("login: Dreo Auth reports different region than current; retrying.")
                self.auth_region = auth_region
                continue
            token = data.get(ACCESS_TOKEN_KEY)
            if not isinstance(token, str) or not token.strip():
                _LOGGER.error("login: Missing or invalid access token in API response")
                return False
            self.token = token
            self.enabled = True
            _LOGGER.debug("login: Login successful")
            return True

        if response and isinstance(response, dict):
            error_code = response.get("code", "unknown")
            error_msg = str(response.get("msg", "no message"))
            detail = f"code: {error_code}, message: {error_msg}"
            for credential in (self.username, self.password, Helpers.hash_password(self.password)):
                detail = detail.replace(credential, "[redacted]")
            _LOGGER.error("login: Authentication failed - API returned %s", detail)
            if raise_on_rejection and status_code == 200 and (
                error_code in (100021, "100021") or error_msg.strip().casefold() == "invalid credentials"
            ):
                raise LoginRejected
        else:
            _LOGGER.error("login: Error logging in with username and password - invalid response format")
        return False

    def get_device_setting(self, device: PyDreoBaseDevice, setting: DreoDeviceSetting) -> bool | int:
        """Get a device setting from the API."""
        _LOGGER.debug("get_device_setting: %s(%s), enabled: %s", device.name, setting, self.enabled)
        if not self.enabled:
            return None

        setting_value = None
        response = None

        if self.debug_test_mode:
            _LOGGER.debug("get_device_setting: Debug Test Mode is enabled.  Using test payload.")
            # Look for key format: {serial_number}_{setting_value}
            lookup_key = f"{device.serial_number}_{setting.value}"
            response = self.debug_test_mode_payload.get(lookup_key, None)
        else:
            response, _ = self.call_dreo_api(DREO_API_SETTING_GET, {DEVICESN_KEY: device.serial_number, DREO_API_SETTING_DATA_KEY: setting})

        if response and Helpers.code_check(response):
            if DATA_KEY in response:
                data_node = response[DATA_KEY]
                if DREO_API_SETTING_DATA_VALUE in data_node:
                    setting_value = data_node[DREO_API_SETTING_DATA_VALUE]
                else:
                    _LOGGER.error(
                        "get_device_setting: %s key not found in returned data. %s",
                        DREO_API_SETTING_DATA_VALUE,
                        Helpers.api_log_json(data_node),
                    )
        else:
            _LOGGER.error("get_device_setting: Error retrieving device setting: %s:%s", device.name, setting.name)

        return setting_value

    def _call_authenticated_api(
        self,
        path: str,
        method: str,
        payload,
        header_overrides: dict | None = None,
    ) -> tuple:
        """Call a Dreo endpoint and retry once after refreshing an expired token."""
        api_url = DREO_API_URL_FORMAT.format(self.api_server_region)

        def _call():
            # Build defaults for each attempt so a refreshed token is used after
            # a 401; endpoint-specific headers override general account defaults.
            request_headers = {**Helpers.req_headers(self), **(header_overrides or {})}
            return Helpers.call_api(api_url, path, method, payload, request_headers)

        response, status_code = _call()
        if status_code == 401:
            _LOGGER.warning("_call_authenticated_api: Got 401 for %s - attempting re-login", path)
            if self._re_login():
                response, status_code = _call()
        return response, status_code

    def get_rgbic_effect_catalog(self, device: PyDreoBaseDevice) -> dict | None:
        """Return the RGBIC effect catalog used by newer Dreo devices."""
        language = (
            self.catalog_language
            if device.device_definition.supports_rgbic_mode_light
            else "en"
        )
        response = None
        status_code = None

        def _request(lang: str):
            nonlocal response, status_code
            response, status_code = self._call_authenticated_api(
                "/api/device/rgb-effect/all/list",
                "get",
                {"devicesn": device.serial_number},  # RGBIC API expects lowercase, not deviceSn
                # Keep US fixed intentionally: tested ES/US requests returned the same
                # Spanish and English names and effect identifiers.
                header_overrides={"lang": lang, "country": "US", "appversion": "3.8.2"},
            )
            if (
                status_code == 200
                and isinstance(response, dict)
                and type(response.get("code")) is int
                and response["code"] == 0
                and isinstance(response.get("data"), dict)
            ):
                return response["data"]
            return None

        include_remote = isinstance(device, PyDreoAirCirculator)
        catalog = _request(language)
        if include_remote and _LOGGER.isEnabledFor(logging.DEBUG):
            _LOGGER.debug(
                "RGBIC effect catalog for %s status=%s response=%s",
                device.name,
                status_code,
                Helpers.api_log_json(response),
            )
        # Unknown catalog languages already receive English from Dreo. Retry only
        # after a successful API response that contains no usable effects.
        if catalog is not None and not _rgbic_catalog_has_effects(catalog, include_remote=include_remote):
            if language != "en":
                catalog = _request("en")
                if catalog is not None and not _rgbic_catalog_has_effects(catalog, include_remote=include_remote):
                    catalog = None
            else:
                catalog = None
        if catalog is None:
            _LOGGER.warning(
                "get_rgbic_effect_catalog: no usable catalog for %s status=%s response=%s",
                device.name,
                status_code,
                Helpers.api_log_json(response),
            )
            return None
        return catalog

    def _prepare_rgbic_edit_batch_entry(
        self,
        device: PyDreoBaseDevice,
        effect: dict,
        *,
        effect_name: str,
        color: str | None = None,
        current_selected: str | None = None,
    ) -> dict | None:
        """Build one ``/api/device/rgb-effect/edit/batch`` item from a catalog entry."""
        if effect.get("effectType") == 2:
            return None
        layouts = json.loads(json.dumps(effect.get("layouts") or []))
        if current_selected is not None:
            for layout in layouts:
                if isinstance(layout, dict) and layout.get("viewType") == "SEGMENT_COLOR_LIST":
                    layout["currentSelected"] = current_selected
        if color is not None:
            if not layouts:
                _LOGGER.warning(
                    "set_rgbic_effect: color override requires a wholeColorList layout"
                )
                return None

            whole_color_layouts = [
                layout for layout in layouts
                if isinstance(layout, dict) and "wholeColorList" in layout
            ]
            if not whole_color_layouts:
                _LOGGER.warning(
                    "set_rgbic_effect: Constant effect has no wholeColorList layout for %s",
                    device.name,
                )
                return None

            for layout in whole_color_layouts:
                # Catalogs can store wholeColorList on multiple layouts; update all
                # matching layouts so every persisted whole-color value stays in sync.
                layout["currentSelected"] = "whole"
                # The 530S catalog uses lowercase hex, while HCF catalogs use uppercase.
                if device.device_definition.supports_rgbic_mode_light:
                    layout["wholeColorList"] = [color.lower()]
                else:
                    layout["wholeColorList"] = [color.upper()]

        # `id` identifies this catalog record; `referencedId` is the effect
        # resource used by the REST subEffects payload. Keep them separate: for
        # the DR-HAP010S, WebSocket rgbeffectid matches the catalog `id`.
        referenced_id = effect.get("referencedId")
        if not referenced_id:
            _LOGGER.warning(
                "set_rgbic_effect: effect %s has no referencedId",
                effect_name,
            )
            return None

        return {
            "applyToDevice": True,
            "devicesn": device.serial_number,
            "effectType": effect.get("effectType", 0),
            # Preserve the selected catalog-record ID in the outer edit entry.
            "id": effect.get("id"),
            "name": effect.get("name"),
            "subEffects": [{
                "effectId": referenced_id,
                "layouts": layouts,
            }],
        }

    def _post_rgbic_edit_batch(self, device: PyDreoBaseDevice, payload: list) -> bool:
        """POST a prepared edit/batch payload using the existing authenticated client."""
        response, status_code = self._call_authenticated_api(
            "/api/device/rgb-effect/edit/batch",
            "post",
            payload,
        )
        if status_code != 200 or not isinstance(response, dict) or response.get("code") != 0:
            _LOGGER.warning(
                "RGBIC edit/batch request failed for %s status=%s",
                device.name,
                status_code,
            )
            return False
        return True

    def set_rgbic_effect(
        self,
        device: PyDreoBaseDevice,
        effect_name: str,
        color: str | None = None,
        current_selected: str | None = None,
    ) -> bool:
        """Apply a basic RGBIC effect, optionally overriding Constant's whole-ring color."""
        catalog = self.get_rgbic_effect_catalog(device)
        if not catalog:
            return False

        effect = next(
            (item for item in (catalog.get("basicEffects") or []) if isinstance(item, dict) and item.get("name") == effect_name),
            None,
        )
        if effect is None:
            _LOGGER.warning("set_rgbic_effect: effect %s not found for %s", effect_name, device.name)
            return False

        entry = self._prepare_rgbic_edit_batch_entry(
            device, effect, effect_name=effect_name, color=color,
            current_selected=current_selected,
        )
        if entry is None:
            return False
        return self._post_rgbic_edit_batch(device, [entry])

    def set_rgbic_segment_colors(
        self,
        device: PyDreoBaseDevice,
        colors: list[str],
    ) -> bool:
        """Set saved segment colors on a compatible 530S purifier.

        For supported devices, raise ``RgbicSegmentColorValidationError`` for invalid
        color input or count. Return ``False`` for unsupported devices, an unavailable
        catalog/effect/layout, or a failed API write.
        """
        if not device.device_definition.supports_rgbic_mode_light:
            return False

        def validation_failed(message: str) -> NoReturn:
            _LOGGER.warning("set_rgbic_segment_colors: %s for %s", message, device.name)
            raise RgbicSegmentColorValidationError(message)

        if not isinstance(colors, list):
            validation_failed("colors must be a list of #RRGGBB strings")
        for index, color in enumerate(colors, start=1):
            if not PyDreoAirPurifier._rgbic_segment_color_list_valid([color]):
                validation_failed(
                    f"Color at position {index} must be a valid #RRGGBB hexadecimal value."
                )

        colors = [value.lower() for value in colors]
        catalog = self.get_rgbic_effect_catalog(device)
        if not catalog:
            return False
        effect = PyDreoAirPurifier._rgbic_color_effect(catalog)
        if effect is None:
            _LOGGER.warning("set_rgbic_segment_colors: no compatible Constant effect for %s", device.name)
            return False
        layout = PyDreoAirPurifier._rgbic_segment_layout(effect)
        if layout is None:
            _LOGGER.warning("set_rgbic_segment_colors: no valid segment color layout for %s", device.name)
            return False
        catalog_colors = layout.get("colorList")
        if len(colors) != len(catalog_colors):
            expected = len(catalog_colors)
            validation_failed(f"Expected {expected} colors, got {len(colors)}.")
        entry = self._prepare_rgbic_edit_batch_entry(device, effect, effect_name=effect["name"])
        if entry is None:
            return False
        layouts = entry["subEffects"][0]["layouts"]
        layout_index = next(
            index for index, candidate in enumerate(effect.get("layouts") or [])
            if candidate is layout
        )
        layouts[layout_index]["currentSelected"] = "segment"
        layouts[layout_index]["colorList"] = list(colors)
        return self._post_rgbic_edit_batch(device, [entry])

    def set_rgbic_scene_effect(self, device: PyDreoBaseDevice, effect_name: str) -> bool:
        """Apply a scene RGBIC effect (catalog ``sceneEffects``, ``effectType`` 3)."""
        catalog = self.get_rgbic_effect_catalog(device)
        if not catalog:
            return False

        effect = next(
            (
                item
                for item in (catalog.get("sceneEffects") or [])
                if isinstance(item, dict)
                and item.get("name") == effect_name
                and item.get("effectType") == 3
            ),
            None,
        )
        if effect is None:
            _LOGGER.warning("RGBIC scene effect %s not found for %s", effect_name, device.name)
            return False

        entry = self._prepare_rgbic_edit_batch_entry(device, effect, effect_name=effect_name)
        if entry is None:
            return False
        return self._post_rgbic_edit_batch(device, [entry])

    def set_device_setting(self, device: PyDreoBaseDevice, setting: DreoDeviceSetting, value: bool | int) -> bool | None:
        """Set a device setting from the API."""
        _LOGGER.debug("set_device_setting: %s(%s=%s), enabled: %s", device.name, setting, value, self.enabled)
        if not self.enabled:
            return None

        proc_return = False
        response, _ = self.call_dreo_api(
            DREO_API_SETTING_PUT, {DEVICESN_KEY: device.serial_number, DREO_API_SETTING_DATA_KEY: setting, DREO_API_SETTING_DATA_VALUE: value}
        )

        # stash the raw return value from the devicestate api call
        device.raw_state = response

        if response and Helpers.code_check(response):
            if DATA_KEY in response and MIXED_KEY in response[DATA_KEY]:
                device_state = response[DATA_KEY][MIXED_KEY]
                device.update_state(device_state)
                proc_return = True
            else:
                _LOGGER.error(
                    "set_device_setting: Mixed state in response not found- %s(%s=%s), enabled: %s", device.name, setting, value, self.enabled
                )
        else:
            _LOGGER.error("set_device_setting: Error setting device setting - %s(%s=%s), enabled: %s", device.name, setting, value, self.enabled)

        return proc_return

    def call_dreo_api(self, api: str, json_object: Optional[dict] = None) -> tuple:
        """Call the Dreo API. This is used for login and the initial device list and states as well
        as device settings."""
        _LOGGER.debug("call_dreo_api: Calling Dreo API: {%s}", api)
        api_url = DREO_API_URL_FORMAT.format(self.api_server_region)

        if json_object is None:
            json_object = {}

        json_object_full = {**Helpers.req_body(self, api), **json_object}

        response, status_code = Helpers.call_api(
            api_url,
            DREO_APIS[api][DREO_API_PATH],
            DREO_APIS[api][DREO_API_METHOD],
            json_object_full,
            Helpers.req_headers(self),
        )

        # If we got a 401 and this isn't the login call itself, try re-authenticating
        if status_code == 401 and api != DREO_API_LOGIN:
            _LOGGER.warning("call_dreo_api: Got 401 for %s - attempting re-login", api)
            if self._re_login():
                # Retry the original call with refreshed token
                json_object_full = {**Helpers.req_body(self, api), **json_object}
                response, status_code = Helpers.call_api(
                    api_url,
                    DREO_APIS[api][DREO_API_PATH],
                    DREO_APIS[api][DREO_API_METHOD],
                    json_object_full,
                    Helpers.req_headers(self),
                )

        return response, status_code

    def _re_login(self, *, raise_on_rejection: bool = False) -> bool:
        """Re-authenticate to refresh the token. Updates transport if running."""
        # REST calls and the WebSocket worker can both trigger re-login.
        with self._re_login_lock:
            _LOGGER.info("_re_login: Attempting to refresh authentication token")
            old_token = self.token
            # Clear token so login() performs a real authentication
            self.token = None
            refreshed = False
            try:
                refreshed = self.login(raise_on_rejection=True) if raise_on_rejection else self.login()
            finally:
                if not refreshed:
                    self.token = old_token
            if refreshed:
                _LOGGER.info("_re_login: Re-login successful, token refreshed")
                # Update the WebSocket transport with the new token
                if not self.debug_test_mode and self.token != old_token:
                    self._transport.update_token(self.token)
                return True
            log = _LOGGER.debug if raise_on_rejection else _LOGGER.error
            log("_re_login: Re-login failed")
            return False

    def set_schedule_call_later(self, schedule_call_later: ScheduleCallLater | None) -> None:
        """Install a host delayed-call scheduler (e.g. HA ``async_call_later``).

        See ``ScheduleCallLater`` for the callable shape. Pass ``None`` to restore
        the standalone ``threading.Timer`` fallback.
        """
        self._schedule_call_later = schedule_call_later

    def schedule_call_later(self, delay: float, work: Callable[[], None]) -> Callable[[], None]:
        """Schedule ``work`` after ``delay`` seconds; return a cancel function.

        Contract (``ScheduleCallLater``):
            ``(delay_seconds: float, work: Callable[[], None]) -> cancel: Callable[[], None]``
            - ``cancel()`` is idempotent when possible and must not raise to callers
              in normal use (host/teardown paths may still swallow cancel errors).
            - ``work`` may run on a background/executor thread; it must not assume
              it is on the HA event loop.

        Prefer the host scheduler when installed so Home Assistant owns lifecycle
        (event-loop timers cancelled on unload). Without a host scheduler (unit
        tests / standalone library use), fall back to a daemon ``threading.Timer``.

        Parameter is named ``work`` (not ``callback``) so HA host wiring can use
        ``@callback`` / ``@ha_callback`` without name shadowing.

        Threading: may be called from HA executor threads (entity setters). The
        host implementation must be thread-safe when posting onto the event loop.
        """
        if self._schedule_call_later is not None:
            return self._schedule_call_later(delay, work)

        if not self._logged_timer_fallback:
            self._logged_timer_fallback = True
            _LOGGER.warning(
                "schedule_call_later: no host scheduler installed; using "
                "threading.Timer fallback (HA should install async_call_later at "
                "setup — check logs if this appears under Home Assistant)"
            )

        timer = threading.Timer(delay, work)
        timer.daemon = True
        timer.start()
        return timer.cancel

    def start_transport(self) -> None:
        """Initialize the websocket and start transport"""
        if not self.debug_test_mode:
            self._transport.start_transport(self.api_server_region, self.token)

    def _advance_device_state_locked(self, serial_number: str, *, keep_targets: bool = False) -> int:
        """Invalidate both queued and in-flight command reads under the snapshot lock."""
        generation = self._device_state_generations.get(serial_number, 0) + 1
        self._device_state_generations[serial_number] = generation
        if not keep_targets:
            self._command_refreshes.pop(serial_number, None)
        cancel = self._command_refresh_cancels.pop(serial_number, None)
        if cancel is not None:
            try:
                cancel()
            except Exception as error:
                _LOGGER.debug("Could not cancel command refresh (%s)", type(error).__name__)
        return generation

    def cancel_command_refresh(self, device: PyDreoBaseDevice, *, keep_targets: bool = False) -> None:
        """Supersede a read as soon as a new batch is queued or the device is disposed."""
        with self._transport_reconnect_lock:
            self._advance_device_state_locked(device.serial_number, keep_targets=keep_targets)

    def _schedule_command_refresh(self, device: PyDreoBaseDevice, generation: int, *, retry_delay: float | None = None) -> None:
        """Check unconfirmed writes once, then accept even an unchanged final snapshot."""
        serial_number = device.serial_number
        final = retry_delay is not None
        with self._transport_reconnect_lock:
            if not device.refresh_after_command or generation != self._device_state_generations.get(serial_number):
                return
            refresh = self._command_refreshes.get(serial_number)
            if not refresh or not refresh.targets:
                # An isolated rejection or send failure has nothing to reconcile.
                self._command_refreshes.pop(serial_number, None)
                return

        def _refresh() -> None:
            started = monotonic()
            try:
                if self.load_device_state(
                    device, expected_command_generation=generation, expected_command_params=None if final else refresh.targets
                ):
                    if device.refresh_after_command:
                        device._do_callbacks()
                    return
            except Exception as error:
                _LOGGER.warning("Command state refresh failed for %s (%s)", device.name, type(error).__name__)

            with self._transport_reconnect_lock:
                if generation != self._device_state_generations.get(serial_number):
                    return
                next_generation = self._advance_device_state_locked(serial_number, keep_targets=not final)
            if not final:
                # Count time spent waiting for REST toward the second delay.
                remaining = max(0, _COMMAND_REFRESH_RETRY_DELAY - (monotonic() - started))
                self._schedule_command_refresh(device, next_generation, retry_delay=remaining)

        try:
            delay = retry_delay if final else _COMMAND_REFRESH_DELAY
            cancel = self.schedule_call_later(delay, _refresh)
            with self._transport_reconnect_lock:
                if generation == self._device_state_generations.get(serial_number):
                    self._command_refresh_cancels[serial_number] = cancel
                    return
            cancel()  # A report, newer command or unload raced the scheduler.
        except Exception as error:
            _LOGGER.warning("Could not schedule command refresh (%s)", type(error).__name__)

    def _advance_transport_generation_locked(self) -> None:
        """Invalidate old reads, including commands still waiting for an ACK."""
        self._transport_reconnect_generation += 1
        for serial_number in self._device_state_generations:
            self._advance_device_state_locked(serial_number)

    def _transport_reconnected(self) -> None:
        """Refresh device state after an established WebSocket reconnects."""
        devices = list(self.devices)
        rgbic_devices = {
            device for device in devices
            if isinstance(device, PyDreoAirPurifier) and device.device_definition.supports_rgbic_mode_light
        }
        with self._transport_reconnect_lock:
            self._advance_transport_generation_locked()
            reconnect_generation = self._transport_reconnect_generation
            for device in rgbic_devices:
                device.handle_websocket_reconnect()
        if not devices:
            return

        def _refresh() -> None:
            # Run one device at a time using the existing REST request timeout.
            for device in devices:
                if reconnect_generation != self._transport_reconnect_generation:
                    return
                try:
                    state_applied = self.load_device_state(
                        device,
                        expected_transport_reconnect_generation=reconnect_generation,
                    )
                    if reconnect_generation != self._transport_reconnect_generation:
                        return
                    catalog_applied = False
                    try:
                        if device in rgbic_devices:
                            catalog_applied = device.fetch_rgbic_catalog()
                    finally:
                        if (state_applied or catalog_applied) and (
                            reconnect_generation == self._transport_reconnect_generation
                        ):
                            device._do_callbacks()
                except Exception as error:
                    _LOGGER.warning(
                        "_transport_reconnected: State refresh failed for %s (%s)",
                        device.name,
                        type(error).__name__,
                    )

        try:
            self.schedule_call_later(0, _refresh)
        except Exception as error:
            _LOGGER.warning("_transport_reconnected: Could not schedule state refresh (%s)", type(error).__name__)

    def stop_transport(self) -> None:
        """Close down the transport socket and dispose device resources."""
        with self._transport_reconnect_lock:
            self._advance_transport_generation_locked()
        # Cancel device-owned delayed work before tearing down the WebSocket so
        # callbacks cannot run after unload.
        for device in list(self.devices):
            try:
                device.dispose()
            except Exception as ex:
                # Teardown must continue even if one device fails to dispose.
                _LOGGER.debug("stop_transport: dispose failed for %s: %s", device, ex)
        if not self.debug_test_mode:
            self._transport.stop_transport()

    def testonly_interrupt_transport(self) -> None:
        """Close down the transport socket"""
        self._transport.testonly_interrupt_transport()

    def _transport_consume_message(self, message):
        if _LOGGER.isEnabledFor(logging.DEBUG):
            _LOGGER.debug("_transport_consume_message: %s", Helpers.api_log_json(message))

        message_device_sn = message.get("devicesn")
        message_method = message.get("method")
        message_reported = message.get("reported")

        # Check for command acknowledgment (pass reported params for matching)
        self._handle_command_ack(message_device_sn, message_method, message_reported)

        device = self._device_list_by_sn.get(message_device_sn)
        if device is None:
            _LOGGER.debug("_transport_consume_message: Received message for unknown or unsupported device")
            return

        if message_method not in (None, _DEVICE_OFFLINE_METHOD) and message_method not in _STATE_METHOD_NAMES:
            # Control replies feed the ack machinery above without applying device state.
            _LOGGER.debug("_transport_consume_message: %s is not a state method; not applying as state", message_method)
            return

        with self._transport_reconnect_lock:
            refresh = self._command_refreshes.get(message_device_sn)
            if (
                refresh is None
                or message_method in (_DEVICE_OFFLINE_METHOD, _DEVICE_ONLINE_METHOD)
                or refresh.consume_report(message_reported)
            ):
                self._advance_device_state_locked(message_device_sn)

        if message_method == _DEVICE_OFFLINE_METHOD:
            device.set_connected(False)
            return
        if message_method == _DEVICE_ONLINE_METHOD:
            # The snapshot doesn't necessarily include "connected", so mark it explicitly.
            device.set_connected(True, notify=False)
        device.handle_server_update_base(message)

    def send_command(self, device: PyDreoBaseDevice, params) -> None:
        """Send a command to Dreo servers via the WebSocket."""
        if self.debug_test_mode:
            _LOGGER.debug("send_command: Debug Test Mode enabled. Simulating ack...")
            self._transport_consume_message({"devicesn": device.serial_number, "method": "control-report", "reported": params})
            return

        for attempt in range(_MAX_COMMAND_RETRIES + 1):
            full_params = {
                "devicesn": device.serial_number,
                "method": "control",
                "params": params,
                "timestamp": Helpers.api_timestamp(),
            }
            content = json.dumps(full_params)

            if attempt > 0:
                _LOGGER.info("send_command: Retry %d for %s: %s", attempt, device.name, params)
            elif _LOGGER.isEnabledFor(logging.DEBUG):
                _LOGGER.debug("send_command: %s", Helpers.api_log_json(full_params))

            self._reserve_command_slot(device.serial_number, params)

            command_generation = None
            refresh = None
            record_targets = False
            schedule_readback = True
            try:
                if device.refresh_after_command is True:
                    # Capture before sending: a report may arrive before the ACK waiter wakes.
                    with self._transport_reconnect_lock:
                        command_generation = self._advance_device_state_locked(device.serial_number, keep_targets=True)
                        refresh = self._command_refreshes.setdefault(device.serial_number, _CommandRefresh())
                        refresh.sending = params.copy()
                self._transport.send_message(content)
                ack_received, rejection = self._wait_for_command_ack(device)
                schedule_readback = ack_received or attempt == _MAX_COMMAND_RETRIES
                record_targets = rejection is None
            finally:
                if refresh is not None:
                    # A lost ACK does not imply the write failed. Record the sent keys
                    # before handing the slot to another sender, unless a report cleared them.
                    with self._transport_reconnect_lock:
                        if record_targets:
                            refresh.targets.update(refresh.sending)
                        refresh.sending.clear()
                self._release_command_slot()
                # A failed send or rejection must still reconcile earlier writes.
                if command_generation is not None and schedule_readback:
                    self._schedule_command_refresh(device, command_generation)

            if ack_received:
                if rejection is not None:
                    # Retrying the same payload would be rejected again.
                    error_code, error_msg = rejection
                    raise DreoCommandRejectedError(f"Dreo rejected command {params} for {device.name}: {error_msg} (error {error_code})")
                return  # Success!

            # Timeout - will retry if attempts remain
            if attempt < _MAX_COMMAND_RETRIES:
                _LOGGER.warning("send_command: No ack for %s, will retry...", device.name)

        _LOGGER.warning("send_command: Failed after %d retries for %s", _MAX_COMMAND_RETRIES, device.name)

    def _reserve_command_slot(self, device_sn: str, params: dict) -> None:
        """Wait until no other command is in-flight, then reserve slot."""
        _LOGGER.debug("_reserve_command_slot: Waiting for slot")
        with self._command_condition:
            while self._pending_command_device is not None:
                _LOGGER.debug("_reserve_command_slot: Slot busy, waiting...")
                self._command_condition.wait()
            self._pending_command_device = device_sn
            self._pending_command_params = params
            self._ack_received = False
            self._command_rejection = None
            _LOGGER.debug("_reserve_command_slot: Acquired slot")

    def _release_command_slot(self) -> None:
        """Release the slot after recording this attempt's outcome."""
        with self._command_condition:
            self._clear_pending_command_locked()

    def _wait_for_command_ack(self, device: PyDreoBaseDevice) -> Tuple[bool, Optional[Tuple[object, object]]]:
        """Wait for server acknowledgment or timeout.

        Return (ack_received, rejection). The caller still owns the command slot.
        """
        _LOGGER.debug("_wait_for_command_ack: Waiting for ack from %s", device.name)
        with self._command_condition:
            ack_received = self._command_condition.wait_for(
                lambda: self._ack_received,  # Wait for OUR ack flag, not slot release
                timeout=_COMMAND_ACK_TIMEOUT,
            )
            if not ack_received:
                _LOGGER.debug("_wait_for_command_ack: Timed out for %s", device.name)
            else:
                _LOGGER.debug("_wait_for_command_ack: Ack received for %s", device.name)
            rejection = self._command_rejection if ack_received else None
            return ack_received, rejection

    def _handle_command_ack(self, device_sn: Optional[str], method: Optional[str], reported: Optional[dict]) -> None:
        """Signal ack received when server sends control-reply/control-report for our device.

        Some Dreo devices (e.g. humidifier) do not echo back the changed parameter
        in the response payload, so strict param matching would always fail.
        Any control-reply/control-report for the correct device is therefore treated as an ACK;
        the actual resulting state is updated separately by handle_server_update.
        """
        if device_sn is None or method not in _ACK_METHOD_NAMES:
            return
        with self._command_condition:
            if self._pending_command_device != device_sn:
                _LOGGER.debug("_handle_command_ack: Ignoring %s for a device without a pending command", method)
                return
            # Accept any control-reply/control-report for the correct device as an ACK.
            # A reply carrying error_code is still an answer (stop waiting), but a rejection.
            if isinstance(reported, dict) and "error_code" in reported:
                self._command_rejection = (reported.get("error_code"), reported.get("error_msg"))
            if _LOGGER.isEnabledFor(logging.DEBUG):
                _LOGGER.debug("_handle_command_ack: Signaling ack for %s, reported=%s", method, Helpers.api_log_json(reported))
            self._ack_received = True
            self._command_condition.notify_all()

    def _clear_pending_command_locked(self) -> None:
        """Reset pending command (must hold condition lock)."""
        self._pending_command_device = None
        self._pending_command_params = None
        self._command_condition.notify_all()
