"""DR-HBF002S box fan.

The fixtures (get_devices_HBF002S.json / get_device_state_HBF002S_1.json) come from the diagnostics of a
real DR-HBF002S (532S, MCU SC95F8613B/US) on v1.14.2. Serial, device ID, product ID and MAC are redacted.
"""

from unittest.mock import patch

import pytest

from custom_components.dreo import button, number, select, sensor, switch

from .testbase import PATCH_SEND_COMMAND, TestBase


class TestPyDreoBoxFan(TestBase):
    """End to end: model lookup, state parsing, entities and commands."""

    def _fan(self):
        self.get_devices_file_name = "get_devices_HBF002S.json"
        self.pydreo_manager.load_devices()
        assert len(self.pydreo_manager.devices) == 1
        return self.pydreo_manager.devices[0]

    def test_state_from_real_diagnostics(self):
        fan = self._fan()
        assert fan.model == "DR-HBF002S"
        assert fan.speed_range == (1, 12)
        assert fan.fan_speed == 12
        assert fan.preset_modes == ["normal", "natural", "sleep", "auto", "turbo"]
        assert fan.preset_mode == "turbo"  # windmode 5
        assert fan.vertical_angle_range == (-15, 180)
        assert fan.vertical_angle == 30  # fixedconf "30,0"
        assert fan.vertical_osc_angle_top == 30 and fan.vertical_osc_angle_bottom == -15  # cruiseconf "30,0,-15,0"
        assert fan.horizontal_angle is None and fan.horizontal_osc_angle_left is None
        assert fan.vertically_oscillating is False
        assert fan.horizontally_oscillating is None
        assert (fan.fan_reverse, fan.misoperation_correction, fan.osc_reset_on_power_off) == (False, False, False)
        assert fan.vertical_osc_reset is False
        assert fan.display_light is True
        assert fan.temperature == 67 and fan.temperature_offset == 0
        assert fan.temperature_offset_range == (-5, 5)

    def test_entities(self):
        devices = [self._fan()]

        def keys(module):
            return {e.entity_description.key for e in module.get_entries(devices)}

        assert keys(switch) >= {
            "Vertically Oscillating", "Blades Reverse", "Flip Backward", "Misoperation Correction",
            "Reset OSC After Power Off", "Display Light", "Panel Sound", "Child Lock",
        }
        assert "Horizontally Oscillating" not in keys(switch)
        assert keys(button) == {"Calibrate Oscillation", "Angle -5", "Angle +5"}
        assert keys(select) == {"3D Angle Preset"}
        assert "Temperature" in keys(sensor)
        numbers = keys(number)
        assert {"Temperature Offset", "Vertical Angle"} <= numbers
        assert not {k for k in numbers if k.startswith("Horizontal")}

    @pytest.mark.parametrize(
        "action, expected",
        [
            (lambda f: setattr(f, "preset_mode", "sleep"), {"windmode": 3}),
            (lambda f: setattr(f, "fan_speed", 5), {"windlevel": 5}),
            (lambda f: setattr(f, "vertically_oscillating", True), {"voscon": True}),
            (lambda f: setattr(f, "fan_reverse", True), {"fanreverse": True}),
            (lambda f: setattr(f, "misoperation_correction", True), {"autoforward": True}),
            (lambda f: setattr(f, "osc_reset_on_power_off", True), {"alignon": True}),
            (lambda f: f.calibrate_vertical_oscillation(), {"voscreset": True}),
            (lambda f: f.vertical_angle_step_up(), {"fixedconf": "35,0"}),
            (lambda f: f.vertical_angle_step_down(), {"fixedconf": "25,0"}),
            (lambda f: setattr(f, "flip_backward", True), {"fixedconf": "180,0"}),
            (
                lambda f: f.turn_on_with_settings(preset_mode="natural", fan_speed=3),
                {"poweron": True, "windmode": 2, "windlevel": 3},
            ),
        ],
    )
    def test_commands(self, action, expected):
        """One command per fresh fan: a mocked send never reports back, so fixedconf state would carry over."""
        fan = self._fan()
        with patch(PATCH_SEND_COMMAND) as send:
            action(fan)
            send.assert_called_once_with(fan, expected)

    def test_new_switches_have_fallback_names(self):
        """A missing translation must not leave a switch labelled with just the device name."""
        entities = {e.entity_description.key: e for e in switch.get_entries([self._fan()])}
        for key in ("Blades Reverse", "Flip Backward", "Misoperation Correction", "Reset OSC After Power Off"):
            assert entities[key].entity_description.name == key


class TestCalibrateOscillationGating(TestBase):
    """Calibrate Oscillation is opt-in per model, because other circulators also report voscreset."""

    def _devices(self, devices_file):
        self.get_devices_file_name = devices_file
        self.pydreo_manager.load_devices()
        return list(self.pydreo_manager.devices)

    def test_box_fan_has_button(self):
        devices = self._devices("get_devices_HBF002S.json")
        assert all(d.is_feature_supported("vertical_osc_reset") for d in devices)
        assert "Calibrate Oscillation" in {e.entity_description.key for e in button.get_entries(devices)}

    @pytest.mark.parametrize("devices_file", ["get_devices_HAF003S.json", "get_devices_HPF005S.json"])
    def test_other_circulators_have_no_button(self, devices_file):
        devices = self._devices(devices_file)
        assert devices
        # These fixtures do report voscreset, so this is the case the gate exists for.
        assert all(d._vertical_osc_reset is not None for d in devices)  # pylint: disable=protected-access
        assert not any(d.is_feature_supported("vertical_osc_reset") for d in devices)
        assert "Calibrate Oscillation" not in {e.entity_description.key for e in button.get_entries(devices)}
