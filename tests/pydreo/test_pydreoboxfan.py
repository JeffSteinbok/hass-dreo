"""DR-HBF002S box fan. The fixtures are synthetic, not a capture from a real fan."""

from unittest.mock import patch

from custom_components.dreo import button, number, switch

from .testbase import PATCH_SEND_COMMAND, TestBase


class TestPyDreoBoxFan(TestBase):
    """End to end: model lookup, entities and commands."""

    def _fan(self):
        self.get_devices_file_name = "get_devices_HBF002S.json"
        self.pydreo_manager.load_devices()
        assert len(self.pydreo_manager.devices) == 1
        return self.pydreo_manager.devices[0]

    def test_capabilities(self):
        fan = self._fan()
        assert fan.speed_range == (1, 12)
        assert fan.preset_modes == ["normal", "natural", "sleep", "auto", "turbo"]
        assert fan.vertical_angle_range == (-15, 180)
        assert fan.horizontal_angle is None

    def test_entities(self):
        devices = [self._fan()]
        switches = {e.entity_description.key for e in switch.get_entries(devices)}
        assert {"Vertically Oscillating", "Blades Reverse", "Flip Backward", "Misoperation Correction", "Reset OSC After Power Off"} <= switches
        assert "Horizontally Oscillating" not in switches
        buttons = {e.entity_description.key for e in button.get_entries(devices)}
        assert buttons == {"Calibrate Oscillation", "Angle -5", "Angle +5"}
        numbers = {e.entity_description.key for e in number.get_entries(devices)}
        assert "Temperature Offset" in numbers
        assert "Horizontal Angle" not in numbers

    def test_commands(self):
        fan = self._fan()
        for action, expected in (
            (lambda: setattr(fan, "preset_mode", "turbo"), {"windmode": 5}),
            (lambda: setattr(fan, "fan_speed", 12), {"windlevel": 12}),
            (lambda: setattr(fan, "vertically_oscillating", True), {"voscon": True}),
            (lambda: setattr(fan, "fan_reverse", True), {"fanreverse": True}),
            (fan.vertical_angle_step_up, {"fixedconf": "5,0"}),
            (lambda: fan.turn_on_with_settings(preset_mode="sleep", fan_speed=3), {"poweron": True, "windmode": 3, "windlevel": 3}),
        ):
            with patch(PATCH_SEND_COMMAND) as send:
                action()
                send.assert_called_once_with(fan, expected)

    def test_new_switches_have_fallback_names(self):
        """A missing translation must not leave a switch labelled with just the device name."""
        entities = {e.entity_description.key: e for e in switch.get_entries([self._fan()])}
        for key in ("Blades Reverse", "Flip Backward", "Misoperation Correction", "Reset OSC After Power Off"):
            assert entities[key].entity_description.name == key
