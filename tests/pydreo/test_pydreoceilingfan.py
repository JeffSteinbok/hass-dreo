"""Tests for Dreo Ceiling Fans"""

# pylint: disable=used-before-assignment
import logging
import threading
import time
from unittest.mock import patch
import pytest
from custom_components.dreo.pydreo.commandoutbox import OutboxTiming
from custom_components.dreo.pydreo.models import SUPPORTED_DEVICES
from .imports import *  # pylint: disable=W0401,W0614
from .call_json import get_response_from_file
from .testbase import TestBase, PATCH_SEND_COMMAND

logger = logging.getLogger(__name__)
logger.setLevel(logging.DEBUG)

CEILING_FAN_EXHAUSTIVE_MODELS = [
    "get_devices_HCF001S.json",
    "get_devices_HCF002S.json",
    "get_devices_HCF002S_CFRGB.json",
    "get_devices_HCF003S.json",
    "get_devices_HCF007S.json",
    "get_devices_HCF521S.json",
]


class TestPyDreoCeilingFan(TestBase):
    """Test PyDreoFan class."""

    def test_HCF008S_capabilities(self):  # pylint: disable=invalid-name
        """DR-HCF008S has the CF513S RGBIC ceiling-fan capabilities."""
        details = SUPPORTED_DEVICES["DR-HCF008S"]
        assert details.device_type == DreoDeviceType.CEILING_FAN
        assert details.device_ranges[SPEED_RANGE] == (1, 12)
        assert details.preset_modes == [("normal", 1), ("natural", 2), ("sleep", 3), ("reverse", 4)]
        assert details.device_ranges["atm_brightness_range"] == (1, 100)
        assert details.device_ranges["supports_direct_rgb_color"] is True

    def test_HCF008S_detects_rgbic_effect_api(self):  # pylint: disable=invalid-name
        """The issue #969 unit (no atmcolor, rgbeffectid present) uses the RGBIC effect API."""
        self.get_devices_file_name = "get_devices_HCF008S.json"
        self.pydreo_manager.load_devices()
        fan: PyDreoCeilingFan = self.pydreo_manager.devices[0]
        assert fan.is_feature_supported("rgbic_effect_api") is True
        assert fan.atm_brightness == 100
        assert fan.atm_brightness_range == (1, 100)

    def test_HCF010S_capabilities(self):  # pylint: disable=invalid-name
        """DR-HCF010S has the CF510S RGBIC ceiling-fan capabilities."""
        details = SUPPORTED_DEVICES["DR-HCF010S"]
        assert details.device_type == DreoDeviceType.CEILING_FAN
        assert details.device_ranges[SPEED_RANGE] == (1, 12)
        assert details.preset_modes == [("normal", 1), ("natural", 2), ("sleep", 3), ("reverse", 4)]
        assert details.device_ranges["atm_brightness_range"] == (1, 100)
        assert details.device_ranges["supports_direct_rgb_color"] is True

    def _exercise_all_settable_properties(self, fan: PyDreoCeilingFan):
        """Exercise all writable ceiling-fan properties that are supported by a model."""
        _ = fan.speed_range
        _ = fan.preset_modes
        _ = fan.is_on
        _ = fan.fan_speed
        _ = fan.preset_mode
        _ = fan.temperature
        _ = fan.temperature_units
        _ = fan.temperature_offset
        _ = fan.light_on
        _ = fan.brightness
        _ = fan.color_temperature
        _ = fan.atm_light_on
        _ = fan.atm_brightness
        _ = fan.atm_color_rgb
        _ = fan.atm_mode
        _ = fan.display_auto_off
        _ = fan.adaptive_brightness
        _ = fan.panel_sound
        _ = fan.pm25
        _ = fan.oscillating

        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.is_on = not bool(fan.is_on)
            mock_send_command.assert_called_once()

        low, high = fan.speed_range
        new_speed = low if fan.fan_speed != low else high
        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.fan_speed = new_speed
            mock_send_command.assert_called_once()

        if fan.preset_modes:
            for mode in fan.preset_modes:
                if mode != fan.preset_mode:
                    with patch(PATCH_SEND_COMMAND) as mock_send_command:
                        fan.preset_mode = mode
                        mock_send_command.assert_called_once()
                    break

        if fan.light_on is not None:
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                fan.light_on = not fan.light_on
                mock_send_command.assert_called_once()

        if fan.brightness is not None:
            new_brightness = 1 if fan.brightness != 1 else 2
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                fan.brightness = new_brightness
                mock_send_command.assert_called_once()

        if fan.color_temperature is not None:
            new_color_temperature = 1 if fan.color_temperature != 1 else 2
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                fan.color_temperature = new_color_temperature
                mock_send_command.assert_called_once()

        if fan.atm_light_on is not None:
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                fan.atm_light_on = not fan.atm_light_on
                mock_send_command.assert_called_once()

        if fan.atm_brightness is not None:
            new_atm_brightness = 1 if fan.atm_brightness != 1 else 2
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                fan.atm_brightness = new_atm_brightness
                mock_send_command.assert_called_once()

        if fan.atm_color_rgb is not None:
            new_color = (255, 0, 0) if fan.atm_color_rgb != (255, 0, 0) else (0, 255, 0)
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                fan.atm_color_rgb = new_color
                mock_send_command.assert_called_once()

        if fan.display_auto_off is not None:
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                fan.display_auto_off = not bool(fan.display_auto_off)
                mock_send_command.assert_called_once()

        if fan.adaptive_brightness is not None:
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                fan.adaptive_brightness = not bool(fan.adaptive_brightness)
                mock_send_command.assert_called_once()

        if fan.panel_sound is not None:
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                fan.panel_sound = not bool(fan.panel_sound)
                mock_send_command.assert_called_once()

        if fan.pm25 is not None:
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                fan.pm25 = fan.pm25 + 1
                mock_send_command.assert_called_once()

        with pytest.raises(NotImplementedError):
            fan.oscillating = True

    def test_HCF001S(self):  # pylint: disable=invalid-name
        """Load fan and test sending commands."""

        self.get_devices_file_name = "get_devices_HCF001S.json"
        self.pydreo_manager.load_devices()
        assert len(self.pydreo_manager.devices) == 1
        fan: PyDreoCeilingFan = self.pydreo_manager.devices[0]
        assert fan.speed_range == (1, 12)
        assert fan.preset_modes == ["normal", "natural", "sleep", "reverse"]
        assert fan.is_feature_supported("poweron") is False
        assert fan.is_feature_supported("light_on") is True
        assert fan.is_feature_supported("brightness") is True
        assert fan.is_feature_supported("color_temperature") is True
        assert fan.brightness == 64
        assert fan.color_temperature == 25

        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.is_on = True
            mock_send_command.assert_called_once_with(fan, {FANON_KEY: True})
        fan.handle_server_update({REPORTED_KEY: {FANON_KEY: True}})

        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.light_on = True
            mock_send_command.assert_called_once_with(fan, {LIGHTON_KEY: True})
        fan.handle_server_update({REPORTED_KEY: {LIGHTON_KEY: True}})

        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.light_on = False
            mock_send_command.assert_called_once_with(fan, {LIGHTON_KEY: False})
        fan.handle_server_update({REPORTED_KEY: {LIGHTON_KEY: False}})

        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.brightness = 50
            mock_send_command.assert_called_once_with(fan, {BRIGHTNESS_KEY: 50})
        fan.handle_server_update({REPORTED_KEY: {BRIGHTNESS_KEY: 50}})

        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.color_temperature = 50
            mock_send_command.assert_called_once_with(fan, {COLORTEMP_KEY: 50})
        fan.handle_server_update({REPORTED_KEY: {COLORTEMP_KEY: 50}})

        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.preset_mode = "natural"
            mock_send_command.assert_called_once_with(fan, {MODE_KEY: 2})
        fan.handle_server_update({REPORTED_KEY: {MODE_KEY: 2}})

        with pytest.raises(ValueError):
            fan.preset_mode = "not_a_mode"

        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.fan_speed = 3
            mock_send_command.assert_called_once_with(fan, {WINDLEVEL_KEY: 3})
        fan.handle_server_update({REPORTED_KEY: {WINDLEVEL_KEY: 3}})

        with pytest.raises(ValueError):
            fan.fan_speed = 13

    def test_HCF002S(self):  # pylint: disable=invalid-name
        """Test DR-HCF002S ceiling fan with RGB atmosphere lights."""
        self.get_devices_file_name = "get_devices_HCF002S.json"
        self.pydreo_manager.load_devices()
        assert len(self.pydreo_manager.devices) == 1
        fan: PyDreoCeilingFan = self.pydreo_manager.devices[0]

        # Test basic fan properties
        assert fan.model == "DR-HCF002S"
        assert fan.speed_range == (1, 12)
        assert fan.preset_modes == ["normal", "natural", "sleep", "auto"]

        # Test main light support
        assert fan.is_feature_supported("light_on") is True
        assert fan.is_feature_supported("brightness") is True
        assert fan.is_feature_supported("color_temperature") is True
        assert fan.brightness == 24
        assert fan.color_temperature == 60

        # Test atmosphere light support
        assert fan.is_feature_supported("atm_light") is True
        assert fan.atm_light_on is False
        assert fan.atm_brightness == 3
        assert fan.atm_color_rgb == (0, 255, 0)  # 65280 = 0x00FF00 = green
        assert fan.atm_mode == 1

        # Test atmosphere light commands. The fixture is gated off (poweron False),
        # so switching a load on must be one atomic command that opens the gate and
        # explicitly forces the other loads off - `poweron: True` alone would
        # re-energise every retained-on load (hardware-validated).
        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.atm_light_on = True
            mock_send_command.assert_called_once_with(fan, {ATMON_KEY: True, POWERON_KEY: True, FANON_KEY: False, LIGHTON_KEY: False})
        fan.handle_server_update({REPORTED_KEY: {ATMON_KEY: True}})

        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.atm_brightness = 5
            mock_send_command.assert_called_once_with(fan, {ATMBRI_KEY: 5})
        fan.handle_server_update({REPORTED_KEY: {ATMBRI_KEY: 5}})

        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.atm_color_rgb = (255, 0, 0)  # Red
            mock_send_command.assert_called_once_with(fan, {ATMCOLOR_KEY: 16711680})  # 0xFF0000
        fan.handle_server_update({REPORTED_KEY: {ATMCOLOR_KEY: 16711680}})

    def test_HCF002S_CFRGB(self):  # pylint: disable=invalid-name
        """Test DR-HCF002S RGBIC variant that uses preset-based RGB instead of direct color.

        RGBIC ceiling fans have rgbpresetsel/rgbpresetnum instead of atmcolor.
        They should expose rgb_preset feature, NOT atm_color_rgb.
        """
        self.get_devices_file_name = "get_devices_HCF002S_CFRGB.json"
        self.pydreo_manager.load_devices()
        assert len(self.pydreo_manager.devices) == 1
        fan: PyDreoCeilingFan = self.pydreo_manager.devices[0]

        # Basic fan properties
        assert fan.model == "DR-HCF002S"
        assert fan.speed_range == (1, 12)
        assert fan.preset_modes == ["normal", "natural", "sleep", "auto"]

        # Main light and colour temperature are supported
        assert fan.is_feature_supported("light_on") is True
        assert fan.is_feature_supported("brightness") is True
        assert fan.is_feature_supported("color_temperature") is True
        assert fan.brightness == 10
        assert fan.color_temperature == 100

        # Atmosphere light is tracked (atmon present in state). The fixture is
        # gated off (poweron False) with atmon retained True: the hardware keeps
        # load states across a power-off, so the gated result must read OFF.
        assert fan.is_feature_supported("atm_light") is True
        assert fan.atm_light_on is False
        # Gate-open re-energises the retained atm light without any atmon key
        # in the message (observed device behavior).
        fan.handle_server_update({REPORTED_KEY: {POWERON_KEY: True}})
        assert fan.atm_light_on is True
        assert fan.atm_brightness == 1

        # This is an RGBIC preset device - atm_color_rgb is NOT supported
        assert fan.atm_color_rgb is None
        assert fan.is_feature_supported("atm_color_rgb") is False

        # RGBIC preset feature IS supported
        assert fan.is_feature_supported("rgb_preset") is True
        assert fan.rgb_preset_sel == 0
        assert fan.rgb_preset_num == 4

        # Setting preset must send the rgbpresetsel command
        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.rgb_preset_sel = 2
            mock_send_command.assert_called_once_with(fan, {RGBPRESETSEL_KEY: 2})
        fan.handle_server_update({REPORTED_KEY: {RGBPRESETSEL_KEY: 2}})

        # After update, preset should be tracked
        assert fan.rgb_preset_sel == 2

        # Setting same preset should skip command
        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.rgb_preset_sel = 2
            mock_send_command.assert_not_called()

        # Setting different preset must send command
        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.rgb_preset_sel = 0
            mock_send_command.assert_called_once_with(fan, {RGBPRESETSEL_KEY: 0})
        fan.handle_server_update({REPORTED_KEY: {RGBPRESETSEL_KEY: 0}})

        # Colour temperature control must also work
        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.color_temperature = 50
            mock_send_command.assert_called_once_with(fan, {COLORTEMP_KEY: 50})
        fan.handle_server_update({REPORTED_KEY: {COLORTEMP_KEY: 50}})

    def test_HCF002S_CFRGB_detects_new_rgbic_effect_api(self):  # pylint: disable=invalid-name
        """Newer HCF002S/CF712S revisions latch the effect API and use 1-100 brightness."""
        self.get_devices_file_name = "get_devices_HCF002S_CFRGB.json"
        self.pydreo_manager.load_devices()
        fan: PyDreoCeilingFan = self.pydreo_manager.devices[0]

        assert fan.is_feature_supported("rgbic_effect_api") is True
        assert fan.atm_brightness_range == (1, 100)
        assert fan.rgbic_effect_names == [
            "Constant", "Breath", "Cycle", "Marquee", "Flow", "Flash", "Starlight", "Chase"
        ]

        # Capability is deliberately latched: a later partial REST payload may
        # omit rgbeffectid, but that must not make the HA entity lose support.
        fan._rgb_effect_id = None  # pylint: disable=protected-access
        fan._detect_rgbic_effect_api()  # pylint: disable=protected-access
        assert fan.is_feature_supported("rgbic_effect_api") is True
        assert fan.atm_brightness_range == (1, 100)

    def test_HCF002S_CFRGB_catalog_stays_english_and_selects_english_effect(self):  # pylint: disable=invalid-name
        """HCF002S uses its English effect names even with Spanish HA language."""
        self.get_devices_file_name = "get_devices_HCF002S_CFRGB.json"
        self.pydreo_manager.load_devices()
        self.pydreo_manager.catalog_language = "es"
        fan: PyDreoCeilingFan = self.pydreo_manager.devices[0]
        catalog = get_response_from_file("get_rgb_effect_catalog_HCF002S_CFRGB.json")
        scheduled = self.install_manual_scheduler()

        with patch.object(fan, "_send_command_batch"), patch(
            "custom_components.dreo.pydreo.Helpers.call_api",
            side_effect=[(catalog, 200), ({"code": 0, "data": {}}, 200)],
        ) as call_api:
            fan.set_rgbic_effect("Breath")
            self.fire_last_scheduled(scheduled)

        assert call_api.call_count == 2
        catalog_call = call_api.call_args_list[0]
        assert catalog_call.args[1] == "/api/device/rgb-effect/all/list"
        assert catalog_call.args[4]["lang"] == "en"
        payload = call_api.call_args_list[1].args[3]
        assert payload[0]["name"] == "Breath"

    def test_HCF002S_CFRGB_empty_english_catalog_does_not_retry(self):  # pylint: disable=invalid-name
        self.get_devices_file_name = "get_devices_HCF002S_CFRGB.json"
        self.pydreo_manager.load_devices()
        self.pydreo_manager.catalog_language = "es"
        fan: PyDreoCeilingFan = self.pydreo_manager.devices[0]
        empty_catalog = {"code": 0, "data": {"basicEffects": [], "sceneEffects": []}}

        with patch(
            "custom_components.dreo.pydreo.Helpers.call_api",
            return_value=(empty_catalog, 200),
        ) as call_api:
            assert self.pydreo_manager.get_rgbic_effect_catalog(fan) is None

        call_api.assert_called_once()
        assert call_api.call_args.args[4]["lang"] == "en"

    def test_HCF002S_CFRGB_schedules_effect_after_wake_delay(self):  # pylint: disable=invalid-name
        """RGBIC effect application is delayed 600 ms after enabling the atmosphere light."""
        self.get_devices_file_name = "get_devices_HCF002S_CFRGB.json"
        self.pydreo_manager.load_devices()
        fan: PyDreoCeilingFan = self.pydreo_manager.devices[0]
        scheduled = self.install_manual_scheduler()

        with patch.object(fan, "_send_command_batch") as mock_send, patch.object(
            self.pydreo_manager, "set_rgbic_effect", return_value=True
        ) as mock_effect:
            fan.set_rgbic_effect("Constant", (128, 0, 255))

            mock_send.assert_called_once_with({ATMON_KEY: True})
            assert fan.rgbic_color is None
            assert fan.rgbic_effect_name is None
            assert len(scheduled) == 1
            assert scheduled[0]["delay"] == pytest.approx(0.6)
            mock_effect.assert_not_called()

            self.fire_last_scheduled(scheduled)
            mock_effect.assert_called_once_with(fan, "Constant", "#8000FF")
            assert fan.rgbic_color == (128, 0, 255)
            assert fan.rgbic_effect_name == "Constant"

    def test_rgbic_failed_apply_does_not_commit_reported_state(self):
        """A failed REST application must not publish color/effect state to HA."""
        self.get_devices_file_name = "get_devices_HCF002S_CFRGB.json"
        self.pydreo_manager.load_devices()
        fan: PyDreoCeilingFan = self.pydreo_manager.devices[0]
        scheduled = self.install_manual_scheduler()
        with patch.object(fan, "_send_command_batch"), patch.object(
            self.pydreo_manager, "set_rgbic_effect", return_value=False
        ):
            fan.set_rgbic_effect("Constant", (128, 0, 255))
            self.fire_last_scheduled(scheduled)
        assert fan.rgbic_color is None
        assert fan.rgbic_effect_name is None

    def test_rgbic_new_request_cancels_superseded_callback(self):
        """Only the newest request waiting in the 600 ms wake window may run."""
        self.get_devices_file_name = "get_devices_HCF002S_CFRGB.json"
        self.pydreo_manager.load_devices()
        fan: PyDreoCeilingFan = self.pydreo_manager.devices[0]
        scheduled = self.install_manual_scheduler()
        with patch.object(fan, "_send_command_batch"), patch.object(
            self.pydreo_manager, "set_rgbic_effect", return_value=True
        ) as mock_effect:
            fan.set_rgbic_effect("Breath")
            fan.set_rgbic_effect("Chase")
            assert len(scheduled) == 2
            assert scheduled[0]["cancelled"] is True
            assert self.pending_scheduled(scheduled) == [scheduled[1]]
            self.fire_last_scheduled(scheduled)
        mock_effect.assert_called_once_with(fan, "Chase", None)
        assert fan.rgbic_effect_name == "Chase"

    def test_rgbic_dispose_cancels_pending_callback(self):
        """Unload must cancel delayed RGBIC work."""
        self.get_devices_file_name = "get_devices_HCF002S_CFRGB.json"
        self.pydreo_manager.load_devices()
        fan: PyDreoCeilingFan = self.pydreo_manager.devices[0]
        scheduled = self.install_manual_scheduler()
        with patch.object(fan, "_send_command_batch"):
            fan.set_rgbic_effect("Flow")
        assert len(self.pending_scheduled(scheduled)) == 1
        fan.dispose()
        assert self.pending_scheduled(scheduled) == []

    def test_rgbic_scene_effect_api_matches_catalog_structure(self):
        """Scene effects POST with empty layouts and effectType 3 (no capture, catalog-derived)."""
        self.get_devices_file_name = "get_devices_HCF002S_CFRGB.json"
        self.pydreo_manager.load_devices()
        fan: PyDreoCeilingFan = self.pydreo_manager.devices[0]

        catalog = get_response_from_file("get_rgb_effect_catalog_HCF002S_CFRGB.json")
        expected = get_response_from_file(
            "post_rgb_effect_edit_batch_scene_wave_catalog_derived.json"
        )

        with patch("custom_components.dreo.pydreo.Helpers.call_api") as mock_call_api:
            mock_call_api.side_effect = [
                (catalog, 200),
                ({"code": 0, "data": {}}, 200),
            ]
            assert self.pydreo_manager.set_rgbic_scene_effect(fan, "Wave") is True

        post_args = mock_call_api.call_args_list[1].args
        payload = post_args[3]
        expected[0]["devicesn"] = payload[0]["devicesn"]
        expected[0]["id"] = payload[0]["id"]
        expected[0]["subEffects"][0]["effectId"] = payload[0]["subEffects"][0]["effectId"]
        assert payload == expected

    def test_rgbic_effect_api_matches_captured_constant_app_request(self):
        """RGBIC Constant payload must match a captured Dreo app request."""
        self.get_devices_file_name = "get_devices_HCF002S_CFRGB.json"
        self.pydreo_manager.load_devices()
        fan: PyDreoCeilingFan = self.pydreo_manager.devices[0]

        catalog = get_response_from_file("get_rgb_effect_catalog_HCF002S_CFRGB.json")
        captured = get_response_from_file(
            "post_rgb_effect_edit_batch_HCF002S_constant.json"
        )

        with patch("custom_components.dreo.pydreo.Helpers.call_api") as mock_call_api:
            mock_call_api.side_effect = [
                (catalog, 200),
                ({"code": 0, "data": {}}, 200),
            ]
            assert (
                self.pydreo_manager.set_rgbic_effect(
                    fan, "Constant", "#b941ff"
                )
                is True
            )

        assert mock_call_api.call_count == 2

        get_args = mock_call_api.call_args_list[0].args
        assert get_args[1] == "/api/device/rgb-effect/all/list"
        assert get_args[2] == "get"
        assert get_args[3] == {"devicesn": fan.serial_number}
        assert "deviceSn" not in get_args[3]

        post_args = mock_call_api.call_args_list[1].args
        assert post_args[1] == "/api/device/rgb-effect/edit/batch"
        assert post_args[2] == "post"

        payload = post_args[3]
        assert isinstance(payload, list) and len(payload) == 1
        color_layout = next(
            layout
            for layout in payload[0]["subEffects"][0]["layouts"]
            if layout.get("effectParamKey") == "colors"
        )
        assert color_layout["wholeColorList"] == ["#B941FF"]

        # The capture and catalog were independently anonymized. Normalize only
        # device-specific identifiers before comparing the request structure.
        captured[0]["devicesn"] = payload[0]["devicesn"]
        captured[0]["id"] = payload[0]["id"]
        captured[0]["subEffects"][0]["effectId"] = payload[0]["subEffects"][0][
            "effectId"
        ]

        # The Android app preserves lowercase hex while hass-dreo normalizes it
        # to uppercase. Both represent the same RGB value.
        captured_color_layout = next(
            layout
            for layout in captured[0]["subEffects"][0]["layouts"]
            if layout.get("effectParamKey") == "colors"
        )
        captured_color_layout["wholeColorList"] = [
            color.upper() for color in captured_color_layout["wholeColorList"]
        ]

        assert payload == captured

    def test_rgbic_api_reauthenticates_and_retries_after_401(self):
        """RGBIC endpoints refresh authentication and retry after HTTP 401."""
        self.get_devices_file_name = "get_devices_HCF002S_CFRGB.json"
        self.pydreo_manager.load_devices()
        fan: PyDreoCeilingFan = self.pydreo_manager.devices[0]
        catalog = {"code": 0, "data": {"basicEffects": [{
            "id": "1", "name": "Breath", "effectType": 0,
            "referencedId": "2", "layouts": [],
        }]}}
        with patch("custom_components.dreo.pydreo.Helpers.call_api") as mock_call_api, patch.object(
            self.pydreo_manager, "_re_login", return_value=True
        ) as mock_relogin:
            mock_call_api.side_effect = [
                ({"code": 401}, 401),
                (catalog, 200),
                ({"code": 0, "data": {}}, 200),
            ]
            assert self.pydreo_manager.set_rgbic_effect(fan, "Breath") is True
        mock_relogin.assert_called_once()
        assert mock_call_api.call_count == 3

    def test_HCF003S(self):  # pylint: disable=invalid-name
        """Load HCF003S and test core fan/light command paths."""
        self.get_devices_file_name = "get_devices_HCF003S.json"
        self.pydreo_manager.load_devices()
        assert len(self.pydreo_manager.devices) == 1
        fan: PyDreoCeilingFan = self.pydreo_manager.devices[0]

        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.is_on = not bool(fan.is_on)
            mock_send_command.assert_called_once()

        low, high = fan.speed_range
        new_speed = low if fan.fan_speed != low else high
        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.fan_speed = new_speed
            mock_send_command.assert_called_once()

        if fan.preset_modes:
            for mode in fan.preset_modes:
                if mode != fan.preset_mode:
                    with patch(PATCH_SEND_COMMAND) as mock_send_command:
                        fan.preset_mode = mode
                        mock_send_command.assert_called_once()
                    break

        if fan.light_on is not None:
            with patch(PATCH_SEND_COMMAND) as mock_send_command:
                fan.light_on = not fan.light_on
                mock_send_command.assert_called_once()

    def test_HCF521S(self):  # pylint: disable=invalid-name
        """Load HCF521S and test fan commands."""
        self.get_devices_file_name = "get_devices_HCF521S.json"
        self.pydreo_manager.load_devices()
        assert len(self.pydreo_manager.devices) == 1
        fan: PyDreoCeilingFan = self.pydreo_manager.devices[0]
        assert fan.model == "DR-HCF521S"
        assert fan.speed_range == (1, 12)
        assert fan.preset_modes == ["normal", "natural", "sleep", "reverse"]
        assert fan.is_feature_supported("light_on") is True
        assert fan.is_feature_supported("brightness") is True
        assert fan.is_feature_supported("color_temperature") is True
        assert fan.brightness == 75
        assert fan.color_temperature == 50

        # Turn on when off - should send command (no gate keys: HCF521S has no poweron)
        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.is_on = True
            mock_send_command.assert_called_once_with(fan, {FANON_KEY: True})
        fan.handle_server_update({REPORTED_KEY: {FANON_KEY: True}})

        # Redundant same-value sends are deliberately NOT skipped any more: a skip
        # decided on a stale cache made entities permanently unreachable (some units
        # stop reporting individual load keys while control keeps working), and
        # redundant commands are hardware-validated no-ops on the device side.
        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.is_on = True
            mock_send_command.assert_called_once_with(fan, {FANON_KEY: True})

        # Turn off when on - should send command
        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.is_on = False
            mock_send_command.assert_called_once_with(fan, {FANON_KEY: False})
        fan.handle_server_update({REPORTED_KEY: {FANON_KEY: False}})

        # Same: off-when-off still sends (harmless no-op beats a stale-cache skip)
        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.is_on = False
            mock_send_command.assert_called_once_with(fan, {FANON_KEY: False})

        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.fan_speed = 8
            mock_send_command.assert_called_once_with(fan, {WINDLEVEL_KEY: 8})
        fan.handle_server_update({REPORTED_KEY: {WINDLEVEL_KEY: 8}})

        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.preset_mode = "natural"
            mock_send_command.assert_called_once_with(fan, {MODE_KEY: 2})
        fan.handle_server_update({REPORTED_KEY: {MODE_KEY: 2}})

        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.preset_mode = "reverse"
            mock_send_command.assert_called_once_with(fan, {MODE_KEY: 4})
        fan.handle_server_update({REPORTED_KEY: {MODE_KEY: 4}})

        with pytest.raises(ValueError):
            fan.fan_speed = 13

    def test_HCF007S(self):  # pylint: disable=invalid-name
        """Load HCF007S (CF521S RGBIC) and verify RGBIC preset capabilities.

        HCF007S uses rgbpresetsel/rgbpresetnum for RGB LED control.  The
        rgbeffectid field is read-only metadata and does NOT respond to write
        commands; direct ATMCOLOR_KEY colour control is also not supported.
        """
        self.get_devices_file_name = "get_devices_HCF007S.json"
        self.pydreo_manager.load_devices()
        assert len(self.pydreo_manager.devices) == 1
        fan: PyDreoCeilingFan = self.pydreo_manager.devices[0]
        assert fan.model == "DR-HCF007S"
        assert fan.speed_range == (1, 12)
        assert fan.preset_modes == ["normal", "natural", "sleep", "reverse"]

        # HCF007S uses the RGBIC preset system for pattern selection; direct colour
        # writes via ATMCOLOR_KEY are also supported (write-only, no state echo).
        assert fan.is_feature_supported("atm_light") is True
        assert fan.is_feature_supported("atm_color_rgb") is False  # no atmcolor in state
        assert fan.is_feature_supported("atm_color_rgb_write") is True  # write-only colour control
        # rgb_effect_id is NOT enabled (rgb_effect_range removed from model)
        assert fan.is_feature_supported("rgb_effect_id") is False
        assert fan.is_feature_supported("rgb_preset") is True
        assert fan.rgb_preset_sel == 0
        assert fan.rgb_preset_num == 4

        # HCF007S uses a 1-100 brightness range (not the default 1-5)
        assert fan.atm_brightness_range == (1, 100)
        assert fan.atm_brightness == 1

        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.fan_speed = 12
            mock_send_command.assert_called_once_with(fan, {WINDLEVEL_KEY: 12})
        fan.handle_server_update({REPORTED_KEY: {WINDLEVEL_KEY: 12}})

        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.preset_mode = "reverse"
            mock_send_command.assert_called_once_with(fan, {MODE_KEY: 4})
        fan.handle_server_update({REPORTED_KEY: {MODE_KEY: 4}})

        # RGBIC preset control
        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.rgb_preset_sel = 3
            mock_send_command.assert_called_once_with(fan, {RGBPRESETSEL_KEY: 3})
        fan.handle_server_update({REPORTED_KEY: {RGBPRESETSEL_KEY: 3}})
        assert fan.rgb_preset_sel == 3

        # HCF007S uses 1-100 brightness range; values up to 100 should be sent as-is
        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.atm_brightness = 50
            mock_send_command.assert_called_once_with(fan, {ATMBRI_KEY: 50})
        fan.handle_server_update({REPORTED_KEY: {ATMBRI_KEY: 50}})
        assert fan.atm_brightness == 50

        # Values above 100 are clamped to 100 for HCF007S
        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.atm_brightness = 120
            mock_send_command.assert_called_once_with(fan, {ATMBRI_KEY: 100})
        fan.handle_server_update({REPORTED_KEY: {ATMBRI_KEY: 100}})
        assert fan.atm_brightness == 100

    @pytest.mark.parametrize("devices_file", CEILING_FAN_EXHAUSTIVE_MODELS)
    def test_all_settable_properties_for_each_model(self, devices_file: str):
        """Exercise all writable properties for each ceiling fan model fixture in this file."""
        self.get_devices_file_name = devices_file
        self.pydreo_manager.load_devices()
        assert len(self.pydreo_manager.devices) >= 1
        for device in self.pydreo_manager.devices:
            fan: PyDreoCeilingFan = device
            self._exercise_all_settable_properties(fan)

    def test_poweron_false_overrides_fanon_true_via_state(self):  # pylint: disable=invalid-name
        """Regression test for issue #727: poweron=false must win over fanon=true in REST state.

        The DR-HCF002S (and similar ceiling fans) retains the last fanon value when the
        device is turned off via the physical remote. The REST state poll therefore reports
        poweron=false AND fanon=true simultaneously. Before the fix, _is_on was set to True
        (wrong). After the fix it must be False.
        """
        self.get_devices_file_name = "get_devices_HCF002S_poweron_off.json"
        self.pydreo_manager.load_devices()
        assert len(self.pydreo_manager.devices) == 1
        fan: PyDreoCeilingFan = self.pydreo_manager.devices[0]

        # poweron=false in state despite fanon=true; device must report as off
        assert fan.is_on is False

    def test_poweron_false_overrides_fanon_true_via_ws(self):  # pylint: disable=invalid-name
        """Regression test for issue #727 under the gate model.

        The device retains load states across a gate close and re-energises them on
        gate open (hardware-validated on DR-HCF002S), so `poweron` acts as a gate
        over the retained `fanon` value in any message order or combination.
        """
        self.get_devices_file_name = "get_devices_HCF002S.json"
        self.pydreo_manager.load_devices()
        assert len(self.pydreo_manager.devices) == 1
        fan: PyDreoCeilingFan = self.pydreo_manager.devices[0]

        # Hardware bundles the gate key with the load delta on gate-open.
        fan.handle_server_update({REPORTED_KEY: {POWERON_KEY: True, FANON_KEY: True}})
        assert fan.is_on is True

        # Remote turns off the whole device: only poweron is reported, fanon is retained.
        fan.handle_server_update({REPORTED_KEY: {POWERON_KEY: False}})
        assert fan.is_on is False

        # Gate-open alone re-energises the retained fan (observed: bare poweron True).
        fan.handle_server_update({REPORTED_KEY: {POWERON_KEY: True}})
        assert fan.is_on is True

        # poweron=false wins even when fanon=true rides in the same message (#727).
        fan.handle_server_update({REPORTED_KEY: {POWERON_KEY: False, FANON_KEY: True}})
        assert fan.is_on is False

    def test_gate_model_light_state(self):
        """The main light state must be `poweron AND lighton`.

        Fixes the observed field bug where HA showed the light ON while the whole
        device was powered off (`is_on=False light_on=True` from raw lighton).
        """
        self.get_devices_file_name = "get_devices_HCF002S.json"
        self.pydreo_manager.load_devices()
        fan: PyDreoCeilingFan = self.pydreo_manager.devices[0]

        # Fixture is gated off. A lighton delta while gated registers as retained
        # state but must not show the light as on.
        assert fan.light_on is False
        fan.handle_server_update({REPORTED_KEY: {LIGHTON_KEY: True}})
        assert fan.light_on is False

        # Gate-open with no lighton key at all: the retained light comes back on.
        # (This is exactly what the app's light button produces on this hardware.)
        fan.handle_server_update({REPORTED_KEY: {POWERON_KEY: True}})
        assert fan.light_on is True

        # Whole-device off: light shows off, retained value survives underneath.
        fan.handle_server_update({REPORTED_KEY: {POWERON_KEY: False}})
        assert fan.light_on is False

    def test_wake_command_is_atomic(self):
        """Turning one load on from gated-off must wake the gate and force the
        other loads off in a single command - poweron alone re-energises every
        retained-on load (a light press would start the fan)."""
        self.get_devices_file_name = "get_devices_HCF002S.json"
        self.pydreo_manager.load_devices()
        fan: PyDreoCeilingFan = self.pydreo_manager.devices[0]

        # Retained fanon True + gate closed: the hazardous case from the field.
        fan.handle_server_update({REPORTED_KEY: {FANON_KEY: True}})
        assert fan.is_on is False

        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.light_on = True
            mock_send_command.assert_called_once_with(fan, {LIGHTON_KEY: True, POWERON_KEY: True, FANON_KEY: False, ATMON_KEY: False})

        # Optimistic application: some units never report load keys, so our own
        # write is the state source - no echo required.
        assert fan.light_on is True
        assert fan.is_on is False

    def test_last_load_off_closes_gate(self):
        """The device never closes the gate itself: switching off the last active
        load must send poweron False in the same command."""
        self.get_devices_file_name = "get_devices_HCF002S.json"
        self.pydreo_manager.load_devices()
        fan: PyDreoCeilingFan = self.pydreo_manager.devices[0]

        fan.handle_server_update({REPORTED_KEY: {POWERON_KEY: True, LIGHTON_KEY: True}})
        assert fan.light_on is True and fan.is_on is False

        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.light_on = False
            mock_send_command.assert_called_once_with(fan, {LIGHTON_KEY: False, POWERON_KEY: False})
        assert fan.light_on is False

    def test_mid_sequence_off_keeps_gate(self):
        """Switching off a load while another load is running must not touch the gate."""
        self.get_devices_file_name = "get_devices_HCF002S.json"
        self.pydreo_manager.load_devices()
        fan: PyDreoCeilingFan = self.pydreo_manager.devices[0]

        fan.handle_server_update({REPORTED_KEY: {POWERON_KEY: True, FANON_KEY: True, LIGHTON_KEY: True}})
        assert fan.is_on is True and fan.light_on is True

        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.light_on = False
            mock_send_command.assert_called_once_with(fan, {LIGHTON_KEY: False})
        assert fan.is_on is True

    def test_turn_light_on_wakes_gated_device(self):
        """turn_light_on (the combined Adaptive-Lighting path) must include the
        wake keys when the device is gated off."""
        self.get_devices_file_name = "get_devices_HCF002S.json"
        self.pydreo_manager.load_devices()
        fan: PyDreoCeilingFan = self.pydreo_manager.devices[0]

        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.turn_light_on(brightness=50, color_temp=80)
            mock_send_command.assert_called_once_with(
                fan,
                {BRIGHTNESS_KEY: 50, COLORTEMP_KEY: 80, LIGHTON_KEY: True, POWERON_KEY: True, FANON_KEY: False, ATMON_KEY: False},
            )
        assert fan.light_on is True

    def test_turn_atm_on_wakes_gated_device(self):
        """turn_atm_on (the combined RGB turn-on path) must include the
        wake keys when the device is gated off, and must not drop the color
        command that a separate atmon send would otherwise clobber (issue #907)."""
        self.get_devices_file_name = "get_devices_HCF002S.json"
        self.pydreo_manager.load_devices()
        fan: PyDreoCeilingFan = self.pydreo_manager.devices[0]

        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.turn_atm_on(brightness=2, color_rgb=(255, 0, 0))
            mock_send_command.assert_called_once_with(
                fan,
                {
                    ATMBRI_KEY: 2,
                    ATMCOLOR_KEY: 16711680,
                    ATMON_KEY: True,
                    POWERON_KEY: True,
                    FANON_KEY: False,
                    LIGHTON_KEY: False,
                },
            )
        assert fan.atm_light_on is True

    def _get_batching_fan(self) -> PyDreoCeilingFan:
        """Load the HCF002S fixture and switch its outbox to async collect mode."""
        self.get_devices_file_name = "get_devices_HCF002S.json"
        self.pydreo_manager.load_devices()
        fan: PyDreoCeilingFan = self.pydreo_manager.devices[0]
        fan._outbox.timing = OutboxTiming(quiet_period=0.03, max_wait=0.12, min_interval=0.0)  # pylint: disable=protected-access
        return fan

    def test_wake_preserves_co_arriving_load(self):
        """The order-dependence trap: a wake derived from the merged batch must not
        clobber a load that arrived in the same window.

        light-on while gated off wakes the device and forces other loads off - but
        atmon arrived in the same burst, so it is the caller's intent and must
        survive as True in the single combined command."""
        fan = self._get_batching_fan()
        fan.handle_server_update({REPORTED_KEY: {POWERON_KEY: True, LIGHTON_KEY: False, ATMON_KEY: False, FANON_KEY: False}})
        fan.handle_server_update({REPORTED_KEY: {POWERON_KEY: False}})

        sends = []
        with patch(PATCH_SEND_COMMAND, side_effect=lambda _d, p: sends.append(p)):
            fan.light_on = True
            fan.atm_light_on = True
            assert self.wait_for(lambda: len(sends) >= 1), "batch never flushed"
            time.sleep(0.15)  # several quiet periods: a second send would have fired by now

        assert sends == [{LIGHTON_KEY: True, ATMON_KEY: True, POWERON_KEY: True, FANON_KEY: False}]

    def test_all_loads_off_closes_gate_once(self):
        """Both loads switched off in one window -> one command that also closes the
        gate (the wall-switch field failure, now atomic)."""
        fan = self._get_batching_fan()
        fan.handle_server_update({REPORTED_KEY: {POWERON_KEY: True, LIGHTON_KEY: True, ATMON_KEY: True, FANON_KEY: False}})

        sends = []
        with patch(PATCH_SEND_COMMAND, side_effect=lambda _d, p: sends.append(p)):
            fan.light_on = False
            fan.atm_light_on = False
            assert self.wait_for(lambda: len(sends) >= 1), "batch never flushed"
            time.sleep(0.15)

        assert sends == [{LIGHTON_KEY: False, ATMON_KEY: False, POWERON_KEY: False}]

    def test_params_only_batch_never_wakes_device(self):
        """A parameter-only batch (e.g. Adaptive Lighting adjusting brightness while
        the light is off at 2am) must pass through with no gate keys added."""
        self.get_devices_file_name = "get_devices_HCF002S.json"
        self.pydreo_manager.load_devices()
        fan: PyDreoCeilingFan = self.pydreo_manager.devices[0]
        fan.handle_server_update({REPORTED_KEY: {POWERON_KEY: True, BRIGHTNESS_KEY: 100, LIGHTON_KEY: False, ATMON_KEY: False, FANON_KEY: False}})
        fan.handle_server_update({REPORTED_KEY: {POWERON_KEY: False}})

        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.brightness = 42
            mock_send_command.assert_called_once_with(fan, {BRIGHTNESS_KEY: 42})

    def test_explicit_poweron_passes_through(self):
        """A batch that already contains poweron is the caller's explicit intent;
        finalize must not add forced-off keys on top of it."""
        self.get_devices_file_name = "get_devices_HCF002S.json"
        self.pydreo_manager.load_devices()
        fan: PyDreoCeilingFan = self.pydreo_manager.devices[0]
        fan.handle_server_update({REPORTED_KEY: {POWERON_KEY: True, LIGHTON_KEY: False, ATMON_KEY: False, FANON_KEY: False}})
        fan.handle_server_update({REPORTED_KEY: {POWERON_KEY: False}})

        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan._send_command_batch({LIGHTON_KEY: True, POWERON_KEY: True})  # pylint: disable=protected-access
            mock_send_command.assert_called_once_with(fan, {LIGHTON_KEY: True, POWERON_KEY: True})

    def test_concurrent_setters_serialize_last_load_decision(self):
        """Field regression: two off-commands 4 ms apart (linked wall switches).

        Thread B's RGB-off lands in the outbox while thread A's light-off send
        is still in flight; the drain step then flushes it against A's already
        applied optimistic state, judges it the last active load, and closes
        the gate. Without this, B decided against A's stale state and left the
        gate open. Also pins the drain guarantee: a key enqueued during an
        in-flight send goes out afterwards with no further enqueue needed.
        """
        self.get_devices_file_name = "get_devices_HCF002S.json"
        self.pydreo_manager.load_devices()
        fan: PyDreoCeilingFan = self.pydreo_manager.devices[0]

        # Light + RGB on, fan off, gate open (the state before the user's flip).
        fan.handle_server_update({REPORTED_KEY: {POWERON_KEY: True, LIGHTON_KEY: True, ATMON_KEY: True}})

        sent = []
        send_started = threading.Event()

        def slow_send(_device, params):
            sent.append(params)
            send_started.set()
            time.sleep(0.15)  # hold thread A inside send_command, as the real ack wait does

        with patch(PATCH_SEND_COMMAND, side_effect=slow_send):
            thread_a = threading.Thread(target=lambda: setattr(fan, "light_on", False))
            thread_a.start()
            send_started.wait(timeout=2)
            thread_b = threading.Thread(target=lambda: setattr(fan, "atm_light_on", False))
            thread_b.start()
            thread_a.join(timeout=5)
            thread_b.join(timeout=5)

        assert sent[0] == {LIGHTON_KEY: False}
        # B waited for A's lock, saw the light already off, and closed the gate.
        assert sent[1] == {ATMON_KEY: False, POWERON_KEY: False}

    def test_min_command_interval_paces_consecutive_batches(self):
        """Field regression: the device silently drops a command arriving <~250 ms
        after the previous one. When two writes are too far apart to merge into
        one batch, the flush timer must re-arm until the pacing floor is
        satisfied instead of sending immediately."""
        self.get_devices_file_name = "get_devices_HCF002S.json"
        self.pydreo_manager.load_devices()
        fan: PyDreoCeilingFan = self.pydreo_manager.devices[0]
        # Fan running so neither command touches the gate; keeps sends single-key.
        fan.handle_server_update({REPORTED_KEY: {POWERON_KEY: True, FANON_KEY: True, LIGHTON_KEY: False, ATMON_KEY: False}})
        fan._outbox.timing = OutboxTiming(quiet_period=0.02, max_wait=0.05, min_interval=0.2)  # pylint: disable=protected-access

        send_times = []
        sends = []

        def record(_device, params):
            send_times.append(time.monotonic())
            sends.append(params)

        with patch(PATCH_SEND_COMMAND, side_effect=record):
            fan.light_on = True
            assert self.wait_for(lambda: len(send_times) == 1), "first batch never flushed"
            fan.atm_light_on = True
            assert self.wait_for(lambda: len(send_times) == 2), "second batch never flushed"

        assert sends == [{LIGHTON_KEY: True}, {ATMON_KEY: True}]
        gap = send_times[1] - send_times[0]
        assert gap >= 0.18, f"sends not paced: gap={gap:.3f}s"

    def test_every_command_schedules_state_verification(self):
        """Field regression: a silently dropped command left HA and the device
        divergent forever. Every sent command must (re)schedule the debounced
        REST verification."""
        self.get_devices_file_name = "get_devices_HCF002S.json"
        self.pydreo_manager.load_devices()
        fan: PyDreoCeilingFan = self.pydreo_manager.devices[0]

        scheduled = self.install_manual_scheduler()

        with patch(PATCH_SEND_COMMAND):
            fan.light_on = True
            assert len(scheduled) == 1
            assert scheduled[0]["delay"] == fan._STATE_VERIFY_DELAY  # pylint: disable=protected-access
            fan.brightness = 42  # parameter commands are paced/verified too

        # Debounce: the second command replaced (not duplicated) the request.
        assert len(scheduled) == 2
        assert scheduled[0]["cancelled"] is True, "first verification should have been superseded"
        assert self.pending_scheduled(scheduled) == [scheduled[1]]

    def test_gate_open_schedules_state_verification(self):
        """A WS gate-open must schedule a REST verification: some units never report the
        load keys, so the WS stream alone cannot be trusted after a gate event."""
        self.get_devices_file_name = "get_devices_HCF002S.json"
        self.pydreo_manager.load_devices()
        fan: PyDreoCeilingFan = self.pydreo_manager.devices[0]
        scheduled = self.install_manual_scheduler()

        assert not scheduled
        fan.handle_server_update({REPORTED_KEY: {POWERON_KEY: True}})
        assert len(self.pending_scheduled(scheduled)) == 1
        assert scheduled[0]["delay"] == fan._STATE_VERIFY_DELAY  # pylint: disable=protected-access

        # Firing it pulls REST state and notifies HA entities.
        with patch.object(self.pydreo_manager, "load_device_state", return_value=True) as mock_load:
            self.fire_last_scheduled(scheduled)
            mock_load.assert_called_once_with(fan)

    def test_dispose_cancels_pending_verification(self):
        """On unload the pending verification must be cancelled, or a delayed
        REST call would run against a torn-down integration."""
        self.get_devices_file_name = "get_devices_HCF002S.json"
        self.pydreo_manager.load_devices()
        fan: PyDreoCeilingFan = self.pydreo_manager.devices[0]
        scheduled = self.install_manual_scheduler()

        fan.handle_server_update({REPORTED_KEY: {POWERON_KEY: True}})
        assert len(self.pending_scheduled(scheduled)) == 1

        fan.dispose()
        assert self.pending_scheduled(scheduled) == []

        # And nothing schedules again afterwards.
        fan.handle_server_update({REPORTED_KEY: {POWERON_KEY: False}})
        fan.handle_server_update({REPORTED_KEY: {POWERON_KEY: True}})
        assert self.pending_scheduled(scheduled) == []

    @staticmethod
    def _rest_state(ts: float, **values):
        """Build a REST-shaped state dict with per-key device timestamps."""
        return {key: {"state": val, "timestamp": ts} for key, val in values.items()}

    def test_stale_rest_readback_does_not_revert_gate(self):
        """Field regression: Dreo's cloud REST lags the device by seconds. A readback
        that fired 4s after a gate close read the PRE-close state, re-opened the
        gate in cache, and the user's next wake command went out without gate
        keys - leaving the room dark. REST values whose device timestamps predate
        our last local write must not overwrite the gate/load cache."""
        self.get_devices_file_name = "get_devices_HCF002S.json"
        self.pydreo_manager.load_devices()
        fan: PyDreoCeilingFan = self.pydreo_manager.devices[0]
        fan.handle_server_update({REPORTED_KEY: {POWERON_KEY: True, LIGHTON_KEY: True, ATMON_KEY: False, FANON_KEY: False}})

        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.light_on = False  # last load off -> closes the gate, stamps _last_local_write
            mock_send_command.assert_called_once_with(fan, {LIGHTON_KEY: False, POWERON_KEY: False})
        assert fan._poweron is False  # pylint: disable=protected-access

        # Cloud lag: REST still shows the PRE-close state with older timestamps.
        stale = self._rest_state(time.time() - 30, poweron=True, lighton=True, fanon=False, atmon=False)
        stale["windlevel"] = {"state": 5, "timestamp": time.time() - 30}
        fan.update_state(stale)

        assert fan._poweron is False, "stale REST re-opened the gate in cache"  # pylint: disable=protected-access
        assert fan._light_on is False  # pylint: disable=protected-access
        assert fan._rest_readback_stale is True  # pylint: disable=protected-access

        # The next wake must still derive gate keys from the (correct) closed-gate cache.
        with patch(PATCH_SEND_COMMAND) as mock_send_command:
            fan.light_on = True
            mock_send_command.assert_called_once_with(fan, {LIGHTON_KEY: True, POWERON_KEY: True, FANON_KEY: False, ATMON_KEY: False})

    def test_fresh_rest_readback_applies_and_resets(self):
        """REST values stamped after our last write are authoritative and apply."""
        self.get_devices_file_name = "get_devices_HCF002S.json"
        self.pydreo_manager.load_devices()
        fan: PyDreoCeilingFan = self.pydreo_manager.devices[0]
        fan.handle_server_update({REPORTED_KEY: {POWERON_KEY: True, LIGHTON_KEY: True, ATMON_KEY: False, FANON_KEY: False}})

        with patch(PATCH_SEND_COMMAND):
            fan.light_on = False

        fresh = self._rest_state(time.time() + 5, poweron=True, lighton=True, fanon=False, atmon=False)
        fresh["windlevel"] = {"state": 5, "timestamp": time.time() + 5}
        fan.update_state(fresh)

        assert fan._rest_readback_stale is False  # pylint: disable=protected-access
        assert fan._poweron is True  # pylint: disable=protected-access
        assert fan._light_on is True  # pylint: disable=protected-access

    def test_rest_without_timestamps_applies_as_before(self):
        """Payloads without per-key timestamps (unusual models) keep old behavior."""
        self.get_devices_file_name = "get_devices_HCF002S.json"
        self.pydreo_manager.load_devices()
        fan: PyDreoCeilingFan = self.pydreo_manager.devices[0]
        fan.handle_server_update({REPORTED_KEY: {POWERON_KEY: True, LIGHTON_KEY: True, ATMON_KEY: False, FANON_KEY: False}})

        with patch(PATCH_SEND_COMMAND):
            fan.light_on = False

        fan.update_state({"poweron": True, "lighton": True, "fanon": False, "atmon": False, "windlevel": 5})
        assert fan._rest_readback_stale is False  # pylint: disable=protected-access
        assert fan._poweron is True  # pylint: disable=protected-access

    def test_stale_readback_retries_then_accepts(self):
        """The verification retries while REST lags, then lifts the guard and accepts REST
        as truth (a genuinely dropped command leaves REST older than our write
        forever - self-heal must still work)."""
        self.get_devices_file_name = "get_devices_HCF002S.json"
        self.pydreo_manager.load_devices()
        fan: PyDreoCeilingFan = self.pydreo_manager.devices[0]
        fan.handle_server_update({REPORTED_KEY: {POWERON_KEY: True, LIGHTON_KEY: True, ATMON_KEY: False, FANON_KEY: False}})

        with patch(PATCH_SEND_COMMAND):
            fan.light_on = False

        stale = self._rest_state(time.time() - 30, poweron=True, lighton=True, fanon=False, atmon=False)
        stale["windlevel"] = {"state": 5, "timestamp": time.time() - 30}

        def fake_load(device):
            device.update_state(stale)
            return True

        scheduled = self.install_manual_scheduler()

        with patch.object(self.pydreo_manager, "load_device_state", side_effect=fake_load) as mock_load:
            for expected_retry in (1, 2, 3):
                fan._verify_state()  # pylint: disable=protected-access
                assert fan._stale_readback_retries == expected_retry  # pylint: disable=protected-access
                assert fan._poweron is False, "stale retry must not apply REST"  # pylint: disable=protected-access
                # Each stale read must queue another attempt rather than give up.
                assert len(self.pending_scheduled(scheduled)) == 1
                self.pending_scheduled(scheduled)[0]["cancelled"] = True  # consume it

            # Retry cap reached: the guard lifts and this read accepts REST.
            fan._verify_state()  # pylint: disable=protected-access

        assert fan._poweron is True  # pylint: disable=protected-access
        assert fan._stale_readback_retries == 0  # pylint: disable=protected-access
        # 3 stale retries + the capped read + the guard-lifted accepting read.
        assert mock_load.call_count == 5

    def test_noop_readback_with_old_timestamps_is_not_stale(self):
        """Field regression: the device only refreshes a key's timestamp when the
        VALUE changes, so a no-op batch (e.g. Adaptive Lighting re-sending
        lighton:True to an already-lit fan) leaves old stamps everywhere. A
        readback that AGREES with the cache is never stale, whatever its
        timestamps - flagging it burned the whole retry budget every AL tick."""
        self.get_devices_file_name = "get_devices_HCF002S.json"
        self.pydreo_manager.load_devices()
        fan: PyDreoCeilingFan = self.pydreo_manager.devices[0]
        fan.handle_server_update({REPORTED_KEY: {POWERON_KEY: True, LIGHTON_KEY: True, ATMON_KEY: True, FANON_KEY: False}})

        with patch(PATCH_SEND_COMMAND):
            fan.light_on = True  # no-op write; stamps _last_local_write

        old = self._rest_state(time.time() - 3600, poweron=True, lighton=True, fanon=False, atmon=True)
        old["windlevel"] = {"state": 5, "timestamp": time.time() - 3600}
        fan.update_state(old)

        assert fan._rest_readback_stale is False  # pylint: disable=protected-access
        assert fan._poweron is True and fan._light_on is True  # pylint: disable=protected-access

    def test_mixed_readback_skips_only_contradicting_stale_keys(self):
        """Per-key granularity: agreeing keys apply even with old stamps, while a
        contradicting key with a pre-write stamp is kept optimistic."""
        self.get_devices_file_name = "get_devices_HCF002S.json"
        self.pydreo_manager.load_devices()
        fan: PyDreoCeilingFan = self.pydreo_manager.devices[0]
        fan.handle_server_update({REPORTED_KEY: {POWERON_KEY: True, LIGHTON_KEY: True, ATMON_KEY: True, FANON_KEY: False}})

        with patch(PATCH_SEND_COMMAND):
            fan.light_on = False  # changes lighton; poweron stays True (atm still on)

        # REST lags: lighton still True (contradicts, old ts) but the rest agree.
        mixed = self._rest_state(time.time() - 30, poweron=True, lighton=True, fanon=False, atmon=True)
        mixed["windlevel"] = {"state": 5, "timestamp": time.time() - 30}
        fan.update_state(mixed)

        assert fan._light_on is False, "stale contradicting key must stay optimistic"  # pylint: disable=protected-access
        assert fan._poweron is True and fan._atm_light_on is True  # pylint: disable=protected-access
        assert fan._rest_readback_stale is True  # pylint: disable=protected-access

    def test_poweron_property_exposes_the_gate(self):
        """The gate is public read-only state: it is what distinguishes "light off"
        from "light retained on behind a closed gate", and the diagnostic entity
        renders it."""
        self.get_devices_file_name = "get_devices_HCF002S.json"
        self.pydreo_manager.load_devices()
        fan: PyDreoCeilingFan = self.pydreo_manager.devices[0]

        fan.handle_server_update({REPORTED_KEY: {POWERON_KEY: True, LIGHTON_KEY: True, FANON_KEY: False, ATMON_KEY: False}})
        assert fan.poweron is True
        assert fan.is_feature_supported("poweron") is True

        fan.handle_server_update({REPORTED_KEY: {POWERON_KEY: False}})
        assert fan.poweron is False
        # The load is gated off but still retained on underneath - the collapse
        # that made the field bugs invisible.
        assert fan.light_on is False

    def test_poweron_is_none_on_ungated_models(self):
        """Models with no poweron key (DR-HCF001S) have no gate, so no entity."""
        self.get_devices_file_name = "get_devices_HCF001S.json"
        self.pydreo_manager.load_devices()
        fan: PyDreoCeilingFan = self.pydreo_manager.devices[0]
        assert fan.poweron is None
        assert fan.is_feature_supported("poweron") is False

    def test_gate_diagnostics_reports_raw_retained_loads(self):
        """gate_diagnostics exposes the UNGATED load values plus reconcile health."""
        self.get_devices_file_name = "get_devices_HCF002S.json"
        self.pydreo_manager.load_devices()
        fan: PyDreoCeilingFan = self.pydreo_manager.devices[0]

        fan.handle_server_update({REPORTED_KEY: {POWERON_KEY: True, LIGHTON_KEY: True, ATMON_KEY: True, FANON_KEY: False}})
        fan.handle_server_update({REPORTED_KEY: {POWERON_KEY: False}})

        diagnostics = fan.gate_diagnostics()
        # Gated off, yet the loads are still retained ON - exactly the state the
        # gated properties cannot show.
        assert fan.light_on is False and fan.atm_light_on is False
        assert diagnostics == {
            FANON_KEY: False,
            LIGHTON_KEY: True,
            ATMON_KEY: True,
            "rest_readback_stale": False,
            "stale_readback_retries": 0,
        }

    def test_gate_diagnostics_surfaces_stale_readbacks(self):
        """A stale REST contradiction shows up in the diagnostics attributes, so a
        misbehaving reconcile loop is visible in HA rather than only in the logs."""
        self.get_devices_file_name = "get_devices_HCF002S.json"
        self.pydreo_manager.load_devices()
        fan: PyDreoCeilingFan = self.pydreo_manager.devices[0]
        fan.handle_server_update({REPORTED_KEY: {POWERON_KEY: True, LIGHTON_KEY: True, ATMON_KEY: False, FANON_KEY: False}})

        with patch(PATCH_SEND_COMMAND):
            fan.light_on = False  # last load off -> closes the gate

        stale = self._rest_state(time.time() - 30, poweron=True, lighton=True, fanon=False, atmon=False)
        stale["windlevel"] = {"state": 5, "timestamp": time.time() - 30}
        fan.update_state(stale)

        assert fan.gate_diagnostics()["rest_readback_stale"] is True

    # ------------------------------------------------------------------
    # Optimistic parameter cache: same-value guards must see our own writes
    # ------------------------------------------------------------------

    def _reported_fan(self) -> PyDreoCeilingFan:
        """HCF002S fan with every guarded parameter reported, so each guard is armed."""
        self.get_devices_file_name = "get_devices_HCF002S.json"
        self.pydreo_manager.load_devices()
        fan: PyDreoCeilingFan = self.pydreo_manager.devices[0]
        fan.handle_server_update(
            {
                REPORTED_KEY: {
                    POWERON_KEY: True,
                    FANON_KEY: True,
                    LIGHTON_KEY: True,
                    ATMON_KEY: True,
                    WINDLEVEL_KEY: 4,
                    BRIGHTNESS_KEY: 45,
                    COLORTEMP_KEY: 50,
                    ATMBRI_KEY: 3,
                    ATMCOLOR_KEY: 16711680,
                },
            }
        )
        return fan

    def test_param_reversal_before_device_report_sends_both_commands(self):
        """Hardware regression (DR-HCF002S, 2026-11-06): speed 33% -> 75% -> 33% and
        brightness 115 -> 200 -> 115 issued 0.3 s apart left the device at the
        intermediate value every time. The device had not reported the first
        change yet, so the return value still matched the cache and the setter's
        same-value guard skipped it. Our own pending write must be visible to the
        guard."""
        fan = self._reported_fan()

        sent = []
        with patch(PATCH_SEND_COMMAND, side_effect=lambda _d, p: sent.append(p)):
            fan.fan_speed = 9
            fan.fan_speed = 4
            fan.turn_light_on(brightness=78)
            fan.turn_light_on(brightness=45)
            fan.color_temperature = 20
            fan.color_temperature = 50
            fan.atm_brightness = 1
            fan.atm_brightness = 3
            fan.atm_color_rgb = (0, 0, 255)
            fan.atm_color_rgb = (255, 0, 0)

        assert sent == [
            {WINDLEVEL_KEY: 9},
            {WINDLEVEL_KEY: 4},
            {BRIGHTNESS_KEY: 78, LIGHTON_KEY: True},
            {BRIGHTNESS_KEY: 45, LIGHTON_KEY: True},
            {COLORTEMP_KEY: 20},
            {COLORTEMP_KEY: 50},
            {ATMBRI_KEY: 1},
            {ATMBRI_KEY: 3},
            {ATMCOLOR_KEY: 255},
            {ATMCOLOR_KEY: 16711680},
        ]
        # Every reversal landed the cache back where it started.
        final = (fan.fan_speed, fan.brightness, fan.color_temperature, fan.atm_brightness, fan.atm_color_rgb)
        assert final == (4, 45, 50, 3, (255, 0, 0))

    def test_param_guard_still_skips_a_genuinely_redundant_write(self):
        """The guards exist to stop Adaptive Lighting's periodic same-value re-sends
        from churning commands; the optimistic cache must not defeat them."""
        fan = self._reported_fan()

        with patch(PATCH_SEND_COMMAND) as mock_send:
            fan.fan_speed = 9
            fan.fan_speed = 9
            fan.brightness = 78
            fan.brightness = 78
        assert mock_send.call_count == 2

    def test_device_report_overrides_optimistic_param(self):
        """The device's own report remains the authority over an optimistic value."""
        fan = self._reported_fan()

        with patch(PATCH_SEND_COMMAND):
            fan.fan_speed = 9
            fan.brightness = 78
        assert (fan.fan_speed, fan.brightness) == (9, 78)

        fan.handle_server_update({REPORTED_KEY: {WINDLEVEL_KEY: 6, BRIGHTNESS_KEY: 60}})
        assert (fan.fan_speed, fan.brightness) == (6, 60)

    def test_optimistic_param_leaves_unreported_keys_none(self):
        """``None`` means the model does not report the key; feature detection and
        the RGBIC-API latch depend on it staying ``None``, so a write to such a
        key must not invent a cached value."""
        self.get_devices_file_name = "get_devices_HCF002S.json"
        self.pydreo_manager.load_devices()
        fan: PyDreoCeilingFan = self.pydreo_manager.devices[0]
        fan.handle_server_update({REPORTED_KEY: {POWERON_KEY: True, ATMON_KEY: True, LIGHTON_KEY: False, FANON_KEY: False}})
        fan._atm_color = None  # pylint: disable=protected-access

        with patch(PATCH_SEND_COMMAND, side_effect=lambda _d, p: None):
            fan.turn_atm_on(color_rgb=(0, 255, 0))

        assert fan._atm_color is None  # pylint: disable=protected-access
        assert fan.atm_color_rgb is None
