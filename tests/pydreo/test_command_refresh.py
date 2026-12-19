"""DR-HHM005S can acknowledge controls without sending a state report (#1129)."""

import json
from unittest.mock import Mock, patch

import pytest

from custom_components.dreo.pydreo import DreoCommandRejectedError
from custom_components.dreo.pydreo.commandoutbox import OutboxTiming
from custom_components.dreo.pydreo.constant import DREO_API_DEVICESTATE, DEVICESN_KEY

from .testbase import PATCH_BASE_PATH, TestBase


def _snapshot(**changes):
    """Relevant raw_state.data.mixed fields from the sanitized #1129 diagnostics."""
    state = {
        "connected": True, "poweron": True, "ledlevel": 0, "mode": 1,
        "foglevel": 6, "rh": 51, "rhautolevel": 55, "rhsleeplevel": 50,
    }
    state.update(changes)
    return {"code": 0, "data": {"mixed": {key: {"state": value} for key, value in state.items()}}}


class TestCommandRefresh(TestBase):
    @pytest.fixture(autouse=True)
    def _clock(self, monkeypatch):
        self.now = 0
        monkeypatch.setattr(f"{PATCH_BASE_PATH}.monotonic", lambda: self.now)

    def _load(self, model="DR-HHM005S"):
        self.manager = self.pydreo_manager
        self.mock_api.side_effect = None
        self.mock_api.return_value = (_snapshot(), 200)
        assert self.manager._process_devices([{
            "model": model, "deviceId": 1, "sn": "TEST", "deviceName": "Humidifier",
            "controlsConf": {"version": {"minControlVer": "2.7.6", "minPairingVer": "2.7.6"}},
        }])
        self.device = self.manager.devices[0]
        self.notify = Mock()
        self.device.add_attr_callback(self.notify)
        self.scheduled = self.install_manual_scheduler()
        self.mock_api.reset_mock()
        self.manager._transport.send_message = Mock(side_effect=lambda data: self._push("control-reply", **json.loads(data)["params"]))

    def _push(self, method, **reported):
        self.manager._transport_consume_message({"devicesn": "TEST", "method": method, "reported": reported})

    def test_reply_only_refreshes_from_rest_and_notifies(self):
        self._load()
        # Replay the logged control and reply directly, without a setter's optimistic update.
        self.manager.send_command(self.device, {"ledlevel": 2})
        assert self.device.display_light is False
        self.notify.assert_not_called()
        self.mock_api.assert_not_called()
        assert [entry["delay"] for entry in self.scheduled] == [5]

        self.mock_api.return_value = (_snapshot(ledlevel=2, foglevel=4), 200)
        self.fire_last_scheduled(self.scheduled)
        self.mock_api.assert_called_once_with(DREO_API_DEVICESTATE, {DEVICESN_KEY: "TEST"})
        assert self.device.display_light is True
        assert self.device.mist_level == 2
        self.notify.assert_called_once_with()
        assert len(self.scheduled) == 1  # No follow-up needed when REST already agrees.

    @pytest.mark.parametrize("wait_for_follow_up", [False, True])
    def test_lagging_first_read_cannot_suppress_the_next_display_command(self, wait_for_follow_up):
        self._load()
        original = self.device.raw_state
        self.device.display_light = True
        self.fire_last_scheduled(self.scheduled)  # Cloud still returns ledlevel=0.
        assert self.device.display_light is True
        assert self.device.raw_state is original
        self.notify.assert_not_called()
        assert [entry["delay"] for entry in self.scheduled] == [5, 10]
        follow_up = self.scheduled[-1]
        if wait_for_follow_up:
            self.mock_api.return_value = (_snapshot(ledlevel=2), 200)
            self.fire_last_scheduled(self.scheduled)
            self.notify.assert_called_once_with()
            assert self.device.raw_state["data"]["mixed"]["ledlevel"]["state"] == 2
            assert len(self.scheduled) == 2

        self.device.display_light = False
        assert self.manager._transport.send_message.call_count == 2
        assert json.loads(self.manager._transport.send_message.call_args.args[0])["params"] == {"ledlevel": 0}
        if not wait_for_follow_up:
            assert follow_up["cancelled"]
            follow_up["callback"]()
            self.mock_api.assert_called_once()
            self.notify.assert_not_called()

    def test_early_read_must_include_all_unconfirmed_commands(self):
        self._load()
        self.device.display_light = True
        self.device.mist_level = 2
        self.mock_api.return_value = (_snapshot(foglevel=4), 200)
        self.fire_last_scheduled(self.scheduled)
        assert self.device.display_light is True
        self.notify.assert_not_called()
        self.mock_api.return_value = (_snapshot(ledlevel=2, foglevel=4), 200)
        self.fire_last_scheduled(self.scheduled)
        self.notify.assert_called_once_with()

    @pytest.mark.parametrize(("read_duration", "retry_delay"), [(3, 7), (12, 0)])
    def test_slow_first_read_counts_toward_the_follow_up(self, read_duration, retry_delay):
        self._load()
        self.manager.send_command(self.device, {"ledlevel": 2})

        def slow_request(*_args):
            self.now += read_duration
            raise TimeoutError

        self.mock_api.side_effect = slow_request
        self.fire_last_scheduled(self.scheduled)
        assert [entry["delay"] for entry in self.scheduled] == [5, retry_delay]
        self.mock_api.side_effect = None
        self.mock_api.return_value = (_snapshot(ledlevel=2), 200)
        self.fire_last_scheduled(self.scheduled)
        assert self.device.display_light is True
        self.notify.assert_called_once_with()
        assert len(self.scheduled) == 2

    def test_ignored_sleep_target_in_auto_does_not_stick(self):
        self._load()
        assert self.device.mode == "auto"
        self.device.sleep_target_humidity = 55
        # The reporter's unit kept rhsleeplevel at 50 outside Sleep mode.
        self.fire_last_scheduled(self.scheduled)
        assert self.device.sleep_target_humidity == 55
        self.fire_last_scheduled(self.scheduled)
        assert [entry["delay"] for entry in self.scheduled] == [5, 10]
        assert self.device.sleep_target_humidity == 50
        self.device.sleep_target_humidity = 55
        assert self.manager._transport.send_message.call_count == 2

    @pytest.mark.parametrize("follow_up", [False, True])
    @pytest.mark.parametrize("method", ["control-report", "report", "device-online", "device-offline"])
    def test_newer_push_cancels_queued_read(self, method, follow_up):
        self._load()
        self.manager.send_command(self.device, {"ledlevel": 2})
        if follow_up:
            self.fire_last_scheduled(self.scheduled)
            self.mock_api.reset_mock()
        self._push(method, ledlevel=2)
        assert self.scheduled[-1]["cancelled"]
        self.scheduled[-1]["callback"]()  # Already dispatched to an executor.
        self.mock_api.assert_not_called()
        self.notify.assert_called_once_with()

    def test_report_before_ack_completes_needs_no_refresh(self):
        self._load()
        self.manager._transport.send_message.side_effect = lambda _: self._push("control-report", ledlevel=2)
        self.manager.send_command(self.device, {"ledlevel": 2})
        assert self.device.display_light is True
        assert not self.scheduled

    @pytest.mark.parametrize("follow_up", [False, True])
    @pytest.mark.parametrize("in_flight", [False, True])
    def test_humidity_report_does_not_confirm_mode(self, follow_up, in_flight):
        self._load()
        self.device.mode = "normal"
        if follow_up:
            self.fire_last_scheduled(self.scheduled)

        def telemetry():
            self._push("report", rh=60)
            self._push("report", rh=62)

        def read(*_args):
            if in_flight:
                telemetry()
            return _snapshot(mode=0, rh=51), 200

        if not in_flight:
            telemetry()
        assert self.device.mode == "auto"  # The reply alone cannot confirm a change.
        self.mock_api.side_effect = read
        self.fire_last_scheduled(self.scheduled)
        assert self.device.mode == "normal"
        assert self.device.humidity == 62
        assert self.notify.call_count == 3
        assert len(self.scheduled) == 1 + int(follow_up)
        self.device.mode = "auto"
        assert self.manager._transport.send_message.call_count == 2

    @pytest.mark.parametrize("arrival", ["before_ack", "queued", "in_flight"])
    def test_partial_report_retires_only_reported_keys(self, arrival):
        self._load()
        if arrival == "before_ack":
            self.manager._transport.send_message.side_effect = lambda _: self._push("control-report", ledlevel=0)
        self.manager.send_command(self.device, {"ledlevel": 2, "mode": 0})
        if arrival == "queued":
            self._push("report", ledlevel=0)

        def read(*_args):
            if arrival == "in_flight":
                self._push("report", ledlevel=0)
            # The display stayed off. Even an agreeing cloud echo must not override the report.
            return _snapshot(ledlevel=2, mode=0), 200

        self.mock_api.side_effect = read
        self.fire_last_scheduled(self.scheduled)
        assert self.device.display_light is False
        assert self.device.mode == "normal"
        self.mock_api.assert_called_once()
        assert self.notify.call_count == 2

    def test_reports_can_confirm_a_batch_in_pieces(self):
        self._load()
        self.manager.send_command(self.device, {"ledlevel": 2, "mode": 0})
        self._push("report", ledlevel=2)
        assert not self.scheduled[0]["cancelled"]
        self._push("report", mode=0)
        assert self.scheduled[0]["cancelled"]
        self.scheduled[0]["callback"]()
        self.mock_api.assert_not_called()
        assert self.device.mode == "normal"
        assert self.device.display_light is True

    def test_partial_report_during_rejected_send_preserves_previous_target(self):
        self._load()
        self.device.mode = "normal"

        def reject(_data):
            self._push("report", rh=60)
            self._push("control-reply", error_code=500003)

        self.manager._transport.send_message.side_effect = reject
        with pytest.raises(DreoCommandRejectedError):
            self.manager.send_command(self.device, {"ledlevel": 2})
        self.mock_api.return_value = (_snapshot(mode=0), 200)
        self.fire_last_scheduled(self.scheduled)
        assert self.device.mode == "normal"
        assert self.device.humidity == 60
        self.mock_api.assert_called_once()

    def test_incomplete_final_snapshot_cannot_erase_current_state(self):
        self._load()
        self.device.mode = "normal"
        self.mock_api.return_value = ({"code": 0, "data": {"mixed": {"rh": {"state": 61}}}}, 200)
        self.fire_last_scheduled(self.scheduled)
        self.fire_last_scheduled(self.scheduled)
        assert self.device.mode == "auto"
        assert self.device.display_light is False
        self.notify.assert_not_called()
        assert len(self.scheduled) == 2

    def test_rest_with_only_requested_key_keeps_other_state(self):
        self._load()
        self.device.mode = "normal"
        self.mock_api.return_value = ({"code": 0, "data": {"mixed": {"mode": {"state": 0}}}}, 200)
        self.fire_last_scheduled(self.scheduled)
        assert self.device.mode == "normal"
        assert self.device.display_light is False
        assert self.device.humidity == 51
        self.notify.assert_called_once_with()

    def test_final_read_applies_only_present_keys_of_a_batch(self):
        self._load()
        self.manager.send_command(self.device, {"ledlevel": 2, "mode": 0})
        self.mock_api.return_value = ({"code": 0, "data": {"mixed": {"mode": {"state": 0}}}}, 200)
        self.fire_last_scheduled(self.scheduled)
        self.notify.assert_not_called()
        self.fire_last_scheduled(self.scheduled)
        assert self.device.mode == "normal"
        assert self.device.display_light is False
        self.notify.assert_called_once_with()

    def test_partial_reports_interrupt_reconnect_but_leave_command_read_queued(self):
        self._load()
        self.manager._transport_reconnected()
        reconnect = self.scheduled[-1]
        self.device.mode = "normal"

        def report_during_read(*_args):
            self._push("report", rh=60)
            return _snapshot(rh=50), 200

        self.mock_api.side_effect = report_during_read
        reconnect["callback"]()
        assert self.mock_api.call_count == 2
        assert self.device.humidity == 60
        assert not self.scheduled[-1]["cancelled"]
        self.mock_api.side_effect = None
        self.mock_api.return_value = (_snapshot(mode=0), 200)
        self.fire_last_scheduled(self.scheduled)
        assert self.device.mode == "normal"
        assert self.device.humidity == 60

    def test_new_command_replaces_pending_refresh(self):
        self._load()
        self.device.display_light = True
        self.device.mist_level = 2
        assert self.scheduled[0]["cancelled"]
        self.scheduled[0]["callback"]()
        self.mock_api.assert_not_called()
        self.mock_api.return_value = (_snapshot(ledlevel=2, foglevel=4), 200)
        self.fire_last_scheduled(self.scheduled)
        self.mock_api.assert_called_once()
        self.notify.assert_called_once_with()

    def test_queued_batch_supersedes_read_before_it_is_sent(self):
        self._load()
        self.device.display_light = True
        self.device._outbox.timing = OutboxTiming(quiet_period=0.1, max_wait=0.25, min_interval=0.5)
        self.device.mist_level = 2
        self.manager._transport.send_message.assert_called_once()
        assert self.scheduled[0]["cancelled"]
        self.scheduled[0]["callback"]()
        self.mock_api.assert_not_called()
        assert self.device.mist_level == 2

    def test_refresh_is_per_device(self):
        self._load()
        assert self.manager._process_devices([{"model": self.device.model, "deviceId": 2, "sn": "OTHER"}])
        self.mock_api.reset_mock()
        self.manager.send_command(self.device, {"ledlevel": 2})
        self.manager._transport_consume_message({"devicesn": "OTHER", "method": "report", "reported": {"ledlevel": 2}})
        self.mock_api.return_value = (_snapshot(ledlevel=2), 200)
        self.fire_last_scheduled(self.scheduled)
        self.mock_api.assert_called_once_with(DREO_API_DEVICESTATE, {DEVICESN_KEY: "TEST"})
        self.notify.assert_called_once_with()

    @pytest.mark.parametrize("follow_up", [False, True])
    @pytest.mark.parametrize("interrupt", ["report", "command", "reconnect", "stop", "dispose"])
    def test_discard_stale_inflight_snapshot(self, interrupt, follow_up):
        self._load()
        self.manager.send_command(self.device, {"ledlevel": 2})
        original = self.device.raw_state
        if follow_up:
            self.fire_last_scheduled(self.scheduled)
            self.mock_api.reset_mock()

        def during_request(*_args):
            if interrupt == "report":
                self._push("report", ledlevel=0, foglevel=4)
            elif interrupt == "command":
                self.manager.send_command(self.device, {"ledlevel": 0})
            elif interrupt == "reconnect":
                self.manager._transport_reconnected()
            elif interrupt == "stop":
                self.manager.stop_transport()
            else:
                self.device.dispose()
            return _snapshot(ledlevel=2), 200

        self.mock_api.side_effect = during_request
        self.fire_last_scheduled(self.scheduled)
        self.mock_api.assert_called_once()
        assert self.device.raw_state is original
        assert self.device.display_light is False
        assert self.notify.call_count == int(interrupt == "report")
        assert len(self.scheduled) == 1 + int(follow_up) + int(interrupt in ("command", "reconnect"))
        if interrupt == "report":
            assert self.device.mist_level == 2
        if interrupt == "command":
            self.mock_api.side_effect = None
            self.fire_last_scheduled(self.scheduled)
            self.notify.assert_called_once_with()

    @pytest.mark.parametrize("follow_up", [False, True])
    def test_stop_cancels_queued_read(self, follow_up):
        self._load()
        self.device.display_light = True
        if follow_up:
            self.fire_last_scheduled(self.scheduled)
            self.mock_api.reset_mock()
        self.manager.stop_transport()
        assert self.scheduled[-1]["cancelled"]
        self.scheduled[-1]["callback"]()
        self.mock_api.assert_not_called()

    def test_no_timer_for_late_ack_after_stop(self):
        self._load()

        def stop_before_ack(_data):
            self.manager.stop_transport()
            self._push("control-reply", ledlevel=2)

        self.manager._transport.send_message.side_effect = stop_before_ack
        self.manager.send_command(self.device, {"ledlevel": 2})
        assert not self.scheduled

    def test_report_while_scheduler_returns_cancels_handle(self):
        self._load()
        cancel = Mock()

        def schedule(_delay, _work):
            self._push("report", ledlevel=2)
            return cancel

        self.manager.set_schedule_call_later(schedule)
        self.manager.send_command(self.device, {"ledlevel": 2})
        cancel.assert_called_once_with()
        assert self.device.display_light is True

    @pytest.mark.parametrize("response", [None, {"code": 1}, {"code": 0, "data": {"mixed": {}}}])
    def test_failed_read_preserves_state_and_does_not_notify(self, response):
        self._load()
        original = self.device.raw_state
        self.manager.send_command(self.device, {"ledlevel": 2})
        self.mock_api.return_value = (response, 200)
        self.fire_last_scheduled(self.scheduled)
        self.mock_api.assert_called_once()
        assert self.device.raw_state is original
        assert self.device.display_light is False
        self.notify.assert_not_called()
        assert [entry["delay"] for entry in self.scheduled] == [5, 10]
        self.fire_last_scheduled(self.scheduled)
        assert len(self.scheduled) == 2
        assert self.mock_api.call_count == 2
        self.notify.assert_not_called()

    def test_rejection_without_prior_command_does_not_start_readback(self):
        self._load()
        self.manager._transport.send_message.side_effect = lambda _: self._push("control-reply", error_code=500003)
        with pytest.raises(DreoCommandRejectedError):
            self.manager.send_command(self.device, {"ledlevel": 2})
        assert not self.scheduled
        self.notify.assert_not_called()

    @pytest.mark.parametrize("follow_up", [False, True])
    @pytest.mark.parametrize("outcome", ["rejection", "send_failure", "timeout"])
    def test_later_unsuccessful_command_preserves_accepted_readback(self, outcome, follow_up):
        self._load()
        self.manager.send_command(self.device, {"ledlevel": 2})
        if follow_up:
            self.scheduled.pop(0)["callback"]()
            self.mock_api.reset_mock()
        send = self.manager._transport.send_message
        if outcome == "timeout":
            send.side_effect = None
            with patch(f"{PATCH_BASE_PATH}._COMMAND_ACK_TIMEOUT", 0):
                self.device.mist_level = 2
        elif outcome == "rejection":
            send.side_effect = lambda _: self._push("control-reply", error_code=500003)
            with pytest.raises(DreoCommandRejectedError):
                self.device.mist_level = 2
        else:
            send.side_effect = OSError("send failed")
            with pytest.raises(OSError, match="send failed"):
                self.device.mist_level = 2

        assert self.scheduled[0]["cancelled"]
        self.scheduled[0]["callback"]()
        self.mock_api.assert_not_called()
        assert self.device.display_light is False
        assert len(self.pending_scheduled(self.scheduled)) == 1
        self.mock_api.return_value = (_snapshot(ledlevel=2, foglevel=4 if outcome == "timeout" else 6), 200)
        self.fire_last_scheduled(self.scheduled)
        assert self.device.display_light is True
        assert self.device.mist_level == (2 if outcome == "timeout" else 3)
        self.notify.assert_called_once_with()

    def test_new_batch_queued_during_ack_then_rejected(self):
        self._load()

        def send(data):
            if "mode" in json.loads(data)["params"]:
                self.device.mist_level = 2  # Waits in the outbox until the mode command finishes.
                self._push("control-reply", mode=0)
            else:
                self._push("control-reply", error_code=500003)

        self.manager._transport.send_message.side_effect = send
        with pytest.raises(DreoCommandRejectedError):
            self.device.mode = "normal"
        assert self.device.mode == "auto"
        assert len(self.scheduled) == 1
        self.mock_api.return_value = (_snapshot(mode=0), 200)
        self.fire_last_scheduled(self.scheduled)
        assert self.device.mode == "normal"
        assert self.device.mist_level == 3
        self.notify.assert_called_once_with()

    def test_report_during_later_send_failure_supersedes_prior_readback(self):
        self._load()
        self.manager.send_command(self.device, {"ledlevel": 2})

        def fail_after_report(_data):
            self._push("report", ledlevel=2)
            raise OSError("send failed")

        self.manager._transport.send_message.side_effect = fail_after_report
        with pytest.raises(OSError):
            self.manager.send_command(self.device, {"foglevel": 4})
        assert not self.pending_scheduled(self.scheduled)
        assert self.device.display_light is True
        self.notify.assert_called_once_with()

    def test_timeout_alone_refreshes_once_after_all_retries(self):
        self._load()
        self.manager._transport.send_message.side_effect = None
        with patch(f"{PATCH_BASE_PATH}._COMMAND_ACK_TIMEOUT", 0):
            self.manager.send_command(self.device, {"ledlevel": 2})
        assert self.manager._transport.send_message.call_count == 3
        assert [entry["delay"] for entry in self.scheduled] == [5]
        assert self.device.display_light is False
        self.mock_api.return_value = (_snapshot(ledlevel=2), 200)
        self.fire_last_scheduled(self.scheduled)
        assert self.device.display_light is True
        self.notify.assert_called_once_with()

    def test_other_humidifier_does_not_refresh(self):
        self._load("DR-HHM006S")
        self.manager.send_command(self.device, {"ledlevel": 2})
        assert self.device.display_light is False
        assert not self.scheduled
