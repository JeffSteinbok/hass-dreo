"""Tests for the PyDreo class."""

import json
import logging
import pytest
from contextlib import nullcontext
from unittest.mock import patch, MagicMock

from . import call_json
from .imports import *  # pylint: disable=W0401,W0614
from .testbase import TestBase, PATCH_SEND_COMMAND


class TestPyDreoApiServerRegion:
    """Test api_server_region property."""

    def test_na_region_returns_us(self):
        """Test NA auth region returns US API region."""
        pydreo = PyDreo("user", "pass", redact=False)
        pydreo.auth_region = DREO_AUTH_REGION_NA
        assert pydreo.api_server_region == DREO_API_REGION_US

    def test_eu_region_returns_eu(self):
        """Test EU auth region returns EU API region."""
        pydreo = PyDreo("user", "pass", redact=False)
        pydreo.auth_region = DREO_AUTH_REGION_EU
        assert pydreo.api_server_region == DREO_API_REGION_EU

    def test_invalid_region_raises_value_error(self):
        """Test invalid region raises ValueError."""
        pydreo = PyDreo("user", "pass", redact=False)
        pydreo.auth_region = "INVALID"
        with pytest.raises(ValueError, match="Invalid Auth Region"):
            _ = pydreo.api_server_region


class TestCatalogLanguage:
    @pytest.mark.parametrize(("configured", "expected"), [
        ("en-GB", "en"), ("pt-BR", "pt"), ("zh-Hans", "zh"), ("es-419", "es"),
        ("es-AR", "es"), ("es-MX", "es"),
        ("", "en"), ("not a language", "en"), (None, "en"),
    ])
    def test_catalog_language_is_normalized(self, configured, expected):
        manager = PyDreo("user", "pass", language=configured)
        assert manager.catalog_language == expected


class TestPyDreoAuthRegionInit:
    """Test auth region initialization."""

    def test_region_default_is_na(self):
        """Test missing region defaults to NA."""
        pydreo = PyDreo("user", "pass")
        assert pydreo.auth_region == DREO_AUTH_REGION_NA

    def test_region_explicit_eu(self):
        """Test explicit EU region is used."""
        pydreo = PyDreo("user", "pass", region=DREO_AUTH_REGION_EU)
        assert pydreo.auth_region == DREO_AUTH_REGION_EU

    def test_region_invalid_falls_back_to_na(self, caplog):
        """Test invalid region falls back to NA."""
        caplog.set_level(logging.WARNING)
        pydreo = PyDreo("user", "pass", region="ZZ")
        assert pydreo.auth_region == DREO_AUTH_REGION_NA
        assert "Invalid auth region ZZ" in caplog.text

    def test_region_none_uses_default(self):
        """Test None region defaults to NA."""
        pydreo = PyDreo("user", "pass", region=None)
        assert pydreo.auth_region == DREO_AUTH_REGION_NA


class TestPyDreoRedact:
    """Test redact property setter."""

    def test_set_redact_true(self):
        """Test setting redact=True sets Helpers.shouldredact=True."""
        pydreo = PyDreo("user", "pass", redact=False)
        pydreo.redact = True
        assert Helpers.shouldredact is True
        assert pydreo.redact is True

    def test_set_redact_false(self):
        """Test setting redact=False sets Helpers.shouldredact=False."""
        pydreo = PyDreo("user", "pass", redact=True)
        pydreo.redact = False
        assert Helpers.shouldredact is False
        assert pydreo.redact is False


class TestPyDreoAddDevTest:
    """Test add_dev_test method."""

    def test_no_cid_returns_true(self):
        """Test device without cid key always returns True."""
        pydreo = PyDreo("user", "pass", redact=False)
        assert pydreo.add_dev_test({"deviceId": "123"}) is True

    def test_duplicate_device_returns_false(self):
        """Test duplicate device with matching deviceId returns False."""
        pydreo = PyDreo("user", "pass", redact=False)
        mock_dev = MagicMock()
        mock_dev.deviceId = "123"
        pydreo._dev_list = {"fans": [mock_dev]}
        new_dev = {"cid": "some_cid", "deviceid": "123"}
        assert pydreo.add_dev_test(new_dev) is False

    def test_non_duplicate_with_cid_returns_true(self):
        """Test device with cid but no matching deviceId returns True."""
        pydreo = PyDreo("user", "pass", redact=False)
        mock_dev = MagicMock()
        mock_dev.deviceId = "456"
        pydreo._dev_list = {"fans": [mock_dev]}
        new_dev = {"cid": "some_cid", "deviceid": "999"}
        assert pydreo.add_dev_test(new_dev) is True


class TestPyDreoSetDevId:
    """Test set_dev_id static method."""

    def test_filters_devices_without_device_id(self):
        """Test devices without deviceId are filtered out."""
        devices = [
            {"deviceId": "123", "name": "fan1"},
            {"name": "fan2"},
            {"deviceId": "456", "name": "fan3"},
        ]
        result = PyDreo.set_dev_id(devices)
        assert len(result) == 2
        assert result[0]["deviceId"] == "123"
        assert result[1]["deviceId"] == "456"

    def test_empty_list(self):
        """Test empty list returns empty."""
        assert PyDreo.set_dev_id([]) == []

    def test_all_have_device_id(self):
        """Test all devices with deviceId are kept."""
        devices = [{"deviceId": "1"}, {"deviceId": "2"}]
        assert len(PyDreo.set_dev_id(devices)) == 2


class TestPyDreoProcessDevices(TestBase):
    """Test _process_devices method."""

    @pytest.fixture(autouse=True, scope="function")
    def setup(self, caplog):
        """Override setup to use get_devices_all.json."""
        self._get_devices_file_name = "get_devices_all.json"
        self.mock_api_call = patch("custom_components.dreo.pydreo.PyDreo.call_dreo_api")
        self.caplog = caplog
        self.mock_api = self.mock_api_call.start()
        self.mock_api.side_effect = self.call_dreo_api
        self.mock_api.create_autospect()
        self.mock_api.return_value.ok = True
        self.pydreo_manager = PyDreo("EMAIL", "PASSWORD", redact=True)
        self.pydreo_manager.enabled = True
        self.pydreo_manager.token = "sample_tk"
        self.pydreo_manager.account_id = "sample_id"
        caplog.set_level(logging.DEBUG)
        yield
        self.mock_api_call.stop()

    def test_empty_device_list_loads_successfully(self):
        """A successful cloud response with zero devices completes discovery."""
        self.mock_api.side_effect = None
        self.mock_api.return_value = ({"code": 0, "data": {"list": []}}, 200)
        assert self.pydreo_manager.load_devices() is True
        assert self.pydreo_manager.devices == []

    def test_device_errors_do_not_abort_discovery(self):
        """Malformed records and state update failures leave other devices usable."""
        devices = [
            None,
            {"deviceId": "bad-model", "sn": "SN1", "model": 1},
            {"deviceId": "bad-state", "sn": "SN2", "model": "DR-HTF001S"},
            {"deviceId": "good", "sn": "SN3", "model": "DR-HTF001S"},
        ]

        with patch.object(PyDreoTowerFan, "update_state", side_effect=[ValueError("bad state"), None]):
            self.mock_api.side_effect = [
                ({"code": 0, "data": {"list": devices}}, 200),
                ({"code": 0, "data": {"mixed": {}}}, 200),
                ({"code": 0, "data": {"mixed": {}}}, 200),
            ]
            assert self.pydreo_manager.load_devices() is True

        assert [device.serial_number for device in self.pydreo_manager.devices] == ["SN3"]
        assert set(self.pydreo_manager._device_list_by_sn) == {"SN3"}
        assert any("bad-model" in record.message and record.exc_info for record in self.caplog.records)
        assert any("bad-state" in record.message and record.exc_info for record in self.caplog.records)

    def test_devices_without_device_id_filtered(self):
        """Test devices without deviceId are filtered and result is False."""
        result = self.pydreo_manager._process_devices([{"name": "no_id"}])
        assert result is False

    @pytest.mark.parametrize("model", [1, "DR-HTF001S"])
    def test_discovery_fails_when_no_reported_device_initializes(self, model):
        """Retry setup when a nonempty discovery yields no initialized devices."""
        devices = [{"deviceId": "bad", "sn": "SN1", "model": model}]
        self.mock_api.side_effect = [
            ({"code": 0, "data": {"list": devices}}, 200),
            ({"code": 0, "data": {"mixed": {}}}, 200),
        ]

        with patch.object(PyDreoTowerFan, "update_state", side_effect=ValueError("bad state")):
            assert self.pydreo_manager.load_devices() is False

        assert self.pydreo_manager.devices == []
        assert self.pydreo_manager._device_list_by_sn == {}
        assert self.pydreo_manager.in_process is False

    def test_unknown_model_creates_unknown_device(self):
        """Test unknown model creates PyDreoUnknownDevice."""
        devices = [
            {
                "deviceId": "test123",
                "sn": "SN123",
                "deviceName": "Unknown Device",
                "model": "UNKNOWN-MODEL-XYZ",
            }
        ]
        result = self.pydreo_manager._process_devices(devices)
        assert result is True
        assert len(self.pydreo_manager.devices) == 1
        assert isinstance(self.pydreo_manager.devices[0], PyDreoUnknownDevice)

    def test_known_model_prefix_match(self):
        """Test known model prefix creates correct device type."""
        devices = [
            {
                "deviceId": "test123",
                "sn": "SN123",
                "deviceName": "Tower Fan",
                "model": "DR-HTF001S",
            }
        ]
        result = self.pydreo_manager._process_devices(devices)
        assert result is True
        assert len(self.pydreo_manager.devices) == 1
        assert isinstance(self.pydreo_manager.devices[0], PyDreoTowerFan)

    def test_known_dehumidifier_model_match(self):
        """Test known dehumidifier model creates correct device type."""
        devices = [
            {
                "deviceId": "test456",
                "sn": "SN456",
                "deviceName": "Dehumidifier",
                "model": "DR-HDH003S",
            }
        ]
        result = self.pydreo_manager._process_devices(devices)
        assert result is True
        assert len(self.pydreo_manager.devices) == 1
        assert isinstance(self.pydreo_manager.devices[0], PyDreoDehumidifier)


class TestPyDreoLoadDevices(TestBase):
    """Test load_devices method."""

    def test_not_enabled_returns_false(self):
        """Test load_devices returns False when not enabled."""
        self.pydreo_manager.enabled = False
        result = self.pydreo_manager.load_devices()
        assert result is False

    def test_debug_test_mode_payload(self):
        """Test load_devices with debug_test_mode payload."""
        payload = {
            "get_devices": {
                "code": 0,
                "data": {
                    "list": [
                        {
                            "deviceId": "test123",
                            "sn": "SN_DEBUG",
                            "deviceName": "Debug Fan",
                            "model": "DR-HTF001S",
                        }
                    ]
                },
            },
            "SN_DEBUG": {
                "code": 0,
                "data": {
                    "mixed": {
                        "poweron": True,
                        "windlevel": 1,
                    }
                },
            },
        }
        self.pydreo_manager.debug_test_mode = True
        self.pydreo_manager.debug_test_mode_payload = payload
        result = self.pydreo_manager.load_devices()
        assert result is True
        assert len(self.pydreo_manager.devices) == 1

    def test_empty_data_key_in_response(self, caplog):
        """Test load_devices with missing data key in response."""
        self.mock_api.side_effect = None
        self.mock_api.return_value = ({"code": 0}, 200)
        result = self.pydreo_manager.load_devices()
        assert result is False
        assert "Device list in response not found" in caplog.text

    def test_failed_api_response(self, caplog):
        """Test load_devices with failed API response."""
        self.mock_api.side_effect = None
        self.mock_api.return_value = (None, 500)
        result = self.pydreo_manager.load_devices()
        assert result is False
        assert "Error retrieving device list" in caplog.text


class TestPyDreoLogin:
    """Test login method."""

    def test_debug_test_mode_login(self):
        """Test login in debug test mode."""
        pydreo = PyDreo("user", "pass", redact=False, debug_test_mode=True, debug_test_mode_payload={})
        result = pydreo.login()
        assert result is True
        assert pydreo.enabled is True

    def test_token_login_with_region(self):
        """Test token login with region suffix."""
        pydreo = PyDreo("user", "pass", redact=False, token="mytoken:EU")
        result = pydreo.login()
        assert result is True
        assert pydreo.enabled is True
        assert pydreo.token == "mytoken"
        assert pydreo.auth_region == "EU"

    def test_token_login_without_region(self):
        """Test token login without region suffix."""
        pydreo = PyDreo("user", "pass", redact=False, token="simpletoken")
        result = pydreo.login()
        assert result is True
        assert pydreo.token == "simpletoken"

    @pytest.mark.parametrize("username", ["", " \t\n", None])
    def test_empty_username(self, username, caplog):
        """Test login with empty username."""
        caplog.set_level(logging.DEBUG)
        pydreo = PyDreo(username, "pass", redact=False)
        result = pydreo.login()
        assert result is False
        assert "Username invalid" in caplog.text

    def test_login_trims_email_and_preserves_password(self):
        """Send the trimmed email and hash the original password."""
        password = " pass "
        pydreo = PyDreo(" \tTest@example.com\n ", password, redact=False)
        response = {"code": 0, "data": {"region": pydreo.auth_region, "access_token": "token"}}

        with patch.object(Helpers, "call_api", return_value=(response, 200)) as mock_api:
            assert pydreo.login() is True

        payload = mock_api.call_args.args[3]
        assert payload["email"] == "Test@example.com"
        assert payload["password"] == Helpers.hash_password(password)

    @pytest.mark.parametrize("data", [None, {}, {"region": "AP"}, {"region": "NA"}, {"region": "NA", "access_token": ""}])
    def test_invalid_successful_login_response(self, data):
        """Reject malformed successful responses without changing auth state."""
        pydreo = PyDreo("user", "pass", region="NA")
        with patch.object(pydreo, "call_dreo_api", return_value=({"code": 0, "data": data}, 200)) as mock_api:
            assert pydreo.login(raise_on_rejection=True) is False
        mock_api.assert_called_once()
        assert pydreo.auth_region == "NA"
        assert pydreo.token is None
        assert pydreo.enabled is False

    @pytest.mark.parametrize("second_region", ["EU", "NA"])
    def test_region_redirect_retries_once(self, second_region):
        """Follow a valid region redirect and reject a second redirect."""
        pydreo = PyDreo("user", "pass", region="NA")
        responses = [
            ({"code": 0, "data": {"region": "EU"}}, 200),
            ({"code": 0, "data": {"region": second_region, "access_token": "token"}}, 200),
        ]
        with patch.object(pydreo, "call_dreo_api", side_effect=responses) as mock_api:
            assert pydreo.login() is (second_region == "EU")
        assert mock_api.call_count == 2
        assert pydreo.auth_region == "EU"
        assert pydreo.token == ("token" if second_region == "EU" else None)

    def test_empty_password(self, caplog):
        """Test login with empty password."""
        caplog.set_level(logging.DEBUG)
        pydreo = PyDreo("user", "", redact=False)
        result = pydreo.login()
        assert result is False
        assert "Password invalid" in caplog.text

    @pytest.mark.parametrize("raise_on_rejection", [False, True])
    @patch("custom_components.dreo.pydreo.PyDreo.call_dreo_api")
    def test_no_response_from_api(self, mock_api, caplog, raise_on_rejection):
        """Test login with no response from API."""
        caplog.set_level(logging.DEBUG)
        mock_api.return_value = (None, 500)
        pydreo = PyDreo("user", "pass", redact=False)
        result = pydreo.login(raise_on_rejection=raise_on_rejection)
        assert result is False
        assert "No response from Dreo API (status: 500)" in caplog.text

    @pytest.mark.parametrize("raise_on_rejection", [False, True])
    @patch("custom_components.dreo.pydreo.PyDreo.call_dreo_api")
    def test_failed_auth_non_zero_code(self, mock_api, caplog, raise_on_rejection):
        """Keep the API diagnostic while masking credentials echoed in the message."""
        username, password = "private@example.com", "private-password"
        password_hash = Helpers.hash_password(password)
        mock_api.return_value = (
            {"code": 100021, "msg": f"Incorrect account or password: {username} {password} {password_hash}"},
            200,
        )
        pydreo = PyDreo(username, password)
        with pytest.raises(LoginRejected) if raise_on_rejection else nullcontext():
            assert pydreo.login(raise_on_rejection=raise_on_rejection) is False
        assert "Authentication failed - API returned code: 100021, message: Incorrect account or password" in caplog.text
        assert username not in caplog.text
        assert password not in caplog.text
        assert password_hash not in caplog.text


class TestPyDreoSendCommand:
    """Test send_command method."""

    def test_websocket_debug_logs_include_serial_without_changing_payload(self, caplog):
        """Keep the device serial in command and transport logs while routing the reply."""
        pydreo = PyDreo("user", "pass", redact=False)
        device = MagicMock(serial_number="private-device-serial", name="Test Device")
        pydreo._device_list_by_sn[device.serial_number] = device
        params = {"rgbpresetsel": 3, "rgbeffectid": "1760000000000004003"}
        reply = {"devicesn": device.serial_number, "method": "control-reply", "reported": params}

        with (
            caplog.at_level(logging.DEBUG),
            patch.object(pydreo._transport, "send_message", side_effect=lambda _: pydreo._transport_consume_message(reply)) as send,
        ):
            pydreo.send_command(device, params)

        send.assert_called_once()
        sent = json.loads(send.call_args.args[0])
        assert sent["devicesn"] == device.serial_number
        assert sent["params"] == params
        assert reply["devicesn"] == device.serial_number
        assert "send_command:" in caplog.text
        assert "_transport_consume_message:" in caplog.text
        assert "_handle_command_ack: Signaling ack" in caplog.text
        assert "rgbpresetsel" in caplog.text
        assert device.serial_number in caplog.text

    def test_debug_test_mode_simulates_ack(self):
        """Test send_command in debug test mode simulates ack via _transport_consume_message."""
        pydreo = PyDreo("user", "pass", redact=False, debug_test_mode=True, debug_test_mode_payload={})
        mock_device = MagicMock()
        mock_device.serial_number = "SN_TEST"
        mock_device.name = "Test Device"

        # Register device so message routing works
        pydreo._device_list_by_sn["SN_TEST"] = mock_device

        params = {"poweron": True}
        pydreo.send_command(mock_device, params)

        # Verify the device received the update
        mock_device.handle_server_update_base.assert_called_once()
        call_args = mock_device.handle_server_update_base.call_args[0][0]
        assert call_args["devicesn"] == "SN_TEST"
        assert call_args["method"] == "control-report"
        assert call_args["reported"] == {"poweron": True}


class TestPyDreoReconnect(TestBase):
    @pytest.mark.parametrize(
        "model",
        [
            "HTF007S", "HPF002S", "HAP009S", "HAP010S", "HCF001S", "HSH003S",
            "HAC005S", "KCM001S", "HHM001S", "HDH002S", "HEC002S", "UNKNOWN",
        ],
    )
    def test_reconnect_reloads_device_state_and_notifies(self, model):
        self.get_devices_file_name = f"get_devices_{model}.json"
        self.pydreo_manager.load_devices()
        device = self.pydreo_manager.devices[0]
        scheduler = self.install_manual_scheduler()
        notify = MagicMock()
        device.add_attr_callback(notify)
        self.mock_api.reset_mock()

        with patch.object(PyDreoAirPurifier, "fetch_rgbic_catalog", return_value=False) as fetch_catalog:
            self.pydreo_manager._transport_reconnected()
            self.mock_api.assert_not_called()
            notify.assert_not_called()
            self.fire_last_scheduled(scheduler)

        assert self.mock_api.call_args_list[0].args == (
            DREO_API_DEVICESTATE, {DEVICESN_KEY: device.serial_number}
        )
        assert fetch_catalog.call_count == int(model == "HAP010S")
        notify.assert_called_once_with()

    @pytest.mark.parametrize("report_on_retry", [False, True])
    def test_reconnect_retries_when_fan_reports_during_snapshot(self, report_on_retry):
        self.get_devices_file_name = "get_devices_HTF007S.json"
        self.pydreo_manager.load_devices()
        device = self.pydreo_manager.devices[0]
        initial_speed = device.fan_speed
        restored_speed = 2 if initial_speed == 1 else 1
        scheduler = self.install_manual_scheduler()
        observed_states = []
        device.add_attr_callback(lambda: observed_states.append((device.is_on, device.fan_speed)))

        def push_power_report():
            self.pydreo_manager._transport_consume_message({
                "devicesn": device.serial_number, "method": "report", "reported": {"poweron": True},
            })

        def request_state(*_args):
            live_report = fetch_state.call_count == 1 or report_on_retry
            if live_report:
                push_power_report()
            return {"code": 0, "data": {"mixed": {
                "poweron": {"state": not live_report}, "windlevel": {"state": restored_speed},
            }}}, 200

        with patch.object(self.pydreo_manager, "call_dreo_api", side_effect=request_state) as fetch_state:
            self.pydreo_manager._transport_reconnected()
            self.fire_last_scheduled(scheduler)

        assert fetch_state.call_count == 2
        assert observed_states == [
            (True, initial_speed),
            (True, initial_speed if report_on_retry else restored_speed),
        ]


class TestPyDreoTransportConsumeMessage:
    """Test _transport_consume_message method."""

    def test_known_device_sn_routes_to_device(self):
        """Test message with known SN routes to the device."""
        pydreo = PyDreo("user", "pass", redact=False)
        mock_device = MagicMock()
        pydreo._device_list_by_sn["SN123"] = mock_device

        message = {"devicesn": "SN123", "method": "report", "reported": {"poweron": True}}
        pydreo._transport_consume_message(message)

        mock_device.handle_server_update_base.assert_called_once_with(message)

    def test_unknown_device_sn_logs_debug(self, caplog):
        """Test message with unknown SN logs debug message."""
        caplog.set_level(logging.DEBUG)
        pydreo = PyDreo("user", "pass", redact=False)

        message = {"devicesn": "UNKNOWN_SN", "method": "report", "reported": {}}
        pydreo._transport_consume_message(message)

        assert "unknown or unsupported device" in caplog.text
        assert message["devicesn"] in caplog.text


class TestPyDreoDeviceReportLogs(TestBase):
    """Exercise WebSocket logs through real device handlers."""

    @pytest.mark.parametrize("model", ["HSH009S", "HPF008S"])
    def test_device_report_logs_include_identifiers(self, model, caplog):
        """Route a report to the heater or X3 and log its identifiers."""
        self.get_devices_file_name = f"get_devices_{model}.json"
        load_response = call_json.get_response_from_file

        def load_fixture(filename):
            if filename == "get_device_state_HPF008S_1.json":
                filename = "get_device_state_HPF008S_X3.json"
            return load_response(filename)

        with patch.object(call_json, "get_response_from_file", side_effect=load_fixture):
            self.pydreo_manager.load_devices()
        (device,) = self.pydreo_manager.devices
        if model == "HPF008S":
            assert device.is_feature_supported("rgbic_effect_api")

        connected = not device.connected
        report = {
            "method": "report",
            "devicesn": device.serial_number,
            "reported": {
                "connected": connected,
                "module_hardware_mac": "00:11:22:33:44:55",
                "wifi_ssid": "private-network",
            },
        }
        caplog.clear()
        with caplog.at_level(logging.DEBUG):
            self.pydreo_manager._transport_consume_message(report)

        assert device.connected is connected
        assert report["devicesn"] == device.serial_number
        assert report["reported"]["wifi_ssid"] == "private-network"
        assert "_transport_consume_message:" in caplog.text
        assert "handle_server_update_base:" in caplog.text
        if model == "HSH009S":
            assert "handle_server_update:" in caplog.text
        assert device.serial_number in caplog.text
        assert "00:11:22:33:44:55" in caplog.text
        assert "private-network" not in caplog.text


class TestPyDreoHandleCommandAck:
    """Test _handle_command_ack method."""

    def test_none_device_sn_returns_early(self):
        """Test None device_sn returns without doing anything."""
        pydreo = PyDreo("user", "pass", redact=False)
        pydreo._pending_command_device = "SN123"
        pydreo._handle_command_ack(None, "control-report", {})
        assert pydreo._ack_received is False

    def test_wrong_method_name_returns_early(self):
        """Test non-matching method name returns without signaling."""
        pydreo = PyDreo("user", "pass", redact=False)
        pydreo._pending_command_device = "SN123"
        pydreo._handle_command_ack("SN123", "wrong-method", {})
        assert pydreo._ack_received is False

    def test_matching_device_and_params_signals_ack(self):
        """Test matching device and params signals ack."""
        pydreo = PyDreo("user", "pass", redact=False)
        pydreo._pending_command_device = "SN123"
        pydreo._pending_command_params = {"poweron": True}
        pydreo._ack_received = False

        pydreo._handle_command_ack("SN123", "control-report", {"poweron": True})
        assert pydreo._ack_received is True

    def test_non_matching_params_still_signals_ack(self):
        """Test non-matching reported params still signals ack (device match is sufficient)."""
        pydreo = PyDreo("user", "pass", redact=False)
        pydreo._pending_command_device = "SN123"
        pydreo._pending_command_params = {"poweron": True}
        pydreo._ack_received = False

        pydreo._handle_command_ack("SN123", "control-report", {"windlevel": 3})
        assert pydreo._ack_received is True

    def test_no_params_to_match_falls_back(self):
        """Test no pending params falls back to device match and signals ack."""
        pydreo = PyDreo("user", "pass", redact=False)
        pydreo._pending_command_device = "SN123"
        pydreo._pending_command_params = None
        pydreo._ack_received = False

        pydreo._handle_command_ack("SN123", "control-report", None)
        assert pydreo._ack_received is True

    def test_different_pending_device_ignored(self):
        """Test ack for different device is ignored."""
        pydreo = PyDreo("user", "pass", redact=False)
        pydreo._pending_command_device = "SN_OTHER"
        pydreo._pending_command_params = {"poweron": True}
        pydreo._ack_received = False

        pydreo._handle_command_ack("SN123", "control-report", {"poweron": True})
        assert pydreo._ack_received is False


class TestPyDreoScheduleCallLater:
    """Test schedule_call_later host install and Timer fallback."""

    def test_timer_fallback_runs_work_and_cancel_is_callable(self):
        """Without a host scheduler, Timer fallback returns a cancel callable."""
        pydreo = PyDreo("user", "pass", redact=False)
        assert pydreo._schedule_call_later is None  # pylint: disable=protected-access

        work = MagicMock()
        with patch("custom_components.dreo.pydreo.threading.Timer") as mock_timer_cls:
            mock_timer = mock_timer_cls.return_value
            cancel = pydreo.schedule_call_later(2.5, work)

            mock_timer_cls.assert_called_once_with(2.5, work)
            assert mock_timer.daemon is True
            mock_timer.start.assert_called_once()
            assert callable(cancel)
            assert cancel is mock_timer.cancel
            assert pydreo._logged_timer_fallback is True  # pylint: disable=protected-access

            cancel()
            mock_timer.cancel.assert_called_once()

            # Second schedule should not re-log; still uses Timer.
            pydreo.schedule_call_later(1.0, work)
            assert mock_timer_cls.call_count == 2

    def test_host_scheduler_used_when_installed(self):
        """Installed host scheduler is preferred over Timer fallback."""
        pydreo = PyDreo("user", "pass", redact=False)
        host_cancel = MagicMock(name="host_cancel")
        host_scheduler = MagicMock(return_value=host_cancel)
        pydreo.set_schedule_call_later(host_scheduler)

        work = MagicMock()
        with patch("custom_components.dreo.pydreo.threading.Timer") as mock_timer_cls:
            cancel = pydreo.schedule_call_later(1.0, work)
            host_scheduler.assert_called_once_with(1.0, work)
            assert cancel is host_cancel
            mock_timer_cls.assert_not_called()

    def test_clearing_host_scheduler_restores_timer_fallback(self):
        """set_schedule_call_later(None) restores Timer fallback."""
        pydreo = PyDreo("user", "pass", redact=False)
        pydreo.set_schedule_call_later(MagicMock())
        pydreo.set_schedule_call_later(None)

        work = MagicMock()
        with patch("custom_components.dreo.pydreo.threading.Timer") as mock_timer_cls:
            mock_timer = mock_timer_cls.return_value
            cancel = pydreo.schedule_call_later(0.1, work)
            mock_timer_cls.assert_called_once()
            assert cancel is mock_timer.cancel
