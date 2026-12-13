"""Discovery regressions for the controls reported in issue #1111."""

from unittest.mock import patch

import pytest

from custom_components.dreo import fan, switch
from custom_components.dreo.diagnostics import _get_diagnostics
from custom_components.dreo.pydreo.constant import REPORTED_KEY
from custom_components.dreo.pydreo.controls import numeric_modes
from .integrationtestbase import IntegrationTestBase, PATCH_SEND_COMMAND


AMBIENT = {"title": "dev_ctrl_ambient_light", "cmd": "rgbalwayson", "reverse": False}


class TestControlsConf(IntegrationTestBase):
    """Use the existing REST fixtures with alternate discovery metadata."""

    def load(self, conf, model="HAP005S", state_changes=None):
        self.get_devices_file_name = f"get_devices_{model}.json"

        def api_response(api, json_object=None):
            result, status = self.call_dreo_api(api, json_object)
            if api == "devicelist":
                result["data"]["list"][0]["controlsConf"] = conf
            if api == "devicestate" and state_changes:
                result["data"]["mixed"].update(state_changes)
            return result, status

        self.mock_api.side_effect = api_response
        self.pydreo_manager.load_devices()
        return self.pydreo_manager.devices[0]

    @patch("homeassistant.helpers.entity.Entity.schedule_update_ha_state")
    def test_new_505s(self, _schedule_update):
        """The menu says auto, the schedule says auto-regular, and ambient is binary."""
        device = self.load(
            {
                "schedule": {"modes": [{"title": "device_fans_mode_auto", "cmd": "mode", "value": "auto-regular"}]},
                "control": [
                    {"type": "Mode", "items": [{"cmd": "mode", "value": "auto"}, {"cmd": "mode", "value": "sleep"}]},
                    {"type": "Manual", "cmd": "mode", "value": "manual", "items": [{"value": 1}, {"value": 4}]},
                ],
                "preference": [
                    {"title": "device_control_light", "cmd": "ledalwayson", "reverse": False},
                    AMBIENT,
                    {"title": "device_control_panelsound", "cmd": "muteon", "reverse": True},
                    {"title": "device_control_childlock", "cmd": "childlockon", "reverse": False},
                ],
            },
            state_changes={"poweron": True},
        )
        ha_fan = fan.DreoFanHA(device)
        assert ha_fan.preset_modes == ["auto", "manual", "sleep"]
        assert ha_fan.preset_mode == "auto"
        for mode in ("manual", "sleep"):
            device.handle_server_update({REPORTED_KEY: {"mode": mode}})
            with patch(PATCH_SEND_COMMAND) as send:
                ha_fan.set_preset_mode("auto")
                send.assert_called_once_with(device, {"mode": "auto-regular"})

        switches = switch.get_entries([device])
        self.verify_expected_entities(switches, ["Display Auto Off", "Ambient Light", "Panel Sound", "Child Lock"])
        ambient = self.get_entity_by_key(switches, "Ambient Light")
        sound = self.get_entity_by_key(switches, "Panel Sound")
        assert ambient.translation_key == "ambient_light"
        assert not ambient.is_on and not sound.is_on
        with patch(PATCH_SEND_COMMAND) as send:
            ambient.turn_on()
            send.assert_called_once_with(device, {"rgbalwayson": True})
            sound.turn_on()
            send.assert_called_with(device, {"muteon": False})
            device.handle_server_update_base({REPORTED_KEY: {"rgbalwayson": True, "muteon": False}})
            assert ambient.is_on and sound.is_on
            ambient.turn_off()
            send.assert_called_with(device, {"rgbalwayson": False})
            sound.turn_off()
            send.assert_called_with(device, {"muteon": True})

        profile = _get_diagnostics(self.pydreo_manager)["devices"][0]
        assert profile["_mode_commands"]["auto"] == "auto-regular"
        assert profile["_preference_toggles"]["muteon"] == {"key": "panel_sound", "reverse": True}

    def test_older_purifier_light_detection(self):
        """Some HAP003S revisions use lightsenon instead of lightsensoron."""
        self.get_devices_file_name = "get_devices_HAP003S_4.json"
        self.pydreo_manager.load_devices()
        device = self.pydreo_manager.devices[0]
        adaptive = self.get_entity_by_key(switch.get_entries([device]), "Adaptive Brightness")
        assert adaptive.is_on is False
        with patch(PATCH_SEND_COMMAND) as send:
            adaptive.turn_on()
            send.assert_called_once_with(device, {"lightsenon": True})

    @pytest.mark.parametrize(
        "conf",
        [
            None,
            {},
            "template",
            {"template": "DR-HAP009S"},
            {"control": [None, {"type": "Mode", "items": None}], "schedule": [], "preference": [None, {}]},
            {"schedule": {"modes": [False, {"cmd": "other", "value": "auto-other"}, {"cmd": "mode", "value": []}]}},
            {"schedule": {"modes": [{"cmd": "mode", "value": "sleep"}]}},
        ],
    )
    def test_incomplete_profile_keeps_model_fallback(self, conf):
        device = self.load(conf, "HAP009S", {"mode": {"state": "sleep"}})
        with patch(PATCH_SEND_COMMAND) as send:
            device.preset_mode = "auto"
            send.assert_called_once_with(device, {"mode": "auto-regular"})

    @pytest.mark.parametrize(
        "conf, expected",
        [
            ({"control": [{"type": "Mode", "items": [{"cmd": "mode", "value": "auto-silent"}]}]}, "auto-silent"),
            ({"schedule": {"modes": [{"cmd": "mode", "value": "auto"}]}}, "auto"),
        ],
    )
    def test_advertised_command_overrides_static_value(self, conf, expected):
        device = self.load(conf, "HAP009S", {"mode": {"state": "sleep"}})
        with patch(PATCH_SEND_COMMAND) as send:
            device.preset_mode = "auto"
            send.assert_called_once_with(device, {"mode": expected})

    @pytest.mark.parametrize(
        "model, state",
        [
            ("HAP005S", {"rgbalwayson": None}),
            ("HAP005S", {"rgbalwayson": {"state": 1}}),
            ("HAP008S", {}),
            ("HAP009S", {}),
            ("HAP010S", {"rgbalwayson": False}),
        ],
    )
    def test_ambient_requires_boolean_state_and_no_richer_light(self, model, state):
        device = self.load({"preference": [AMBIENT]}, model, state)
        device.handle_server_update_base({REPORTED_KEY: {"rgbalwayson": True}})
        assert not self.get_entity_by_key(switch.get_entries([device]), "Ambient Light")

    def test_invalid_preferences_and_incomplete_manual_control(self):
        device = self.load(
            {
                "control": [None, {"type": "Manual", "cmd": "mode", "value": "manual", "items": [None]}],
                "preference": [None, dict(AMBIENT, cmd="poweron"), dict(AMBIENT, reverse="false"), dict(AMBIENT, title=[])],
            }
        )
        assert device.preset_modes == ["manual"]
        assert device.speed_range is None
        self.verify_expected_entities(switch.get_entries([device]), ["Display Auto Off", "Panel Sound", "Child Lock"])


def test_numeric_schedule_and_partial_model_fallback():
    """Do not lose a static preset or map two of them to the same value."""
    fallback = [("normal", 1), ("auto", 4)]
    scheduled = {"cmd": "windtype", "title": "device_fans_mode_auto", "value": 5}
    details = {
        "controlsConf": {
            "control": [{"type": "Mode", "items": [{"text": "device_control_mode_auto", "cmd": "windtype", "value": 4}]}],
            "schedule": {"modes": [None, scheduled]},
        }
    }
    assert numeric_modes(details, fallback) == [("normal", 1), ("auto", 5)]
    scheduled["value"] = 1
    assert numeric_modes(details, fallback) == fallback
