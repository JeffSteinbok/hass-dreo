"""Tests for the Dreo Button entity."""

from unittest.mock import MagicMock

from custom_components.dreo import button
from custom_components.dreo.pydreo.constant import DreoDeviceType

from .testdevicebase import TestDeviceBase


class TestDreoButtonHA(TestDeviceBase):
    """Test the Dreo Button entity."""

    def test_button_get_entries_filters_by_feature(self):
        """Only create nudge buttons for supported air circulators."""
        device = self.create_mock_device(
            type=DreoDeviceType.AIR_CIRCULATOR,
            name="Test Circulator",
            serial_number="AC001",
            features={
                "horizontal_angle_nudge": True,
                "vertical_angle_nudge": True,
            },
        )
        device.nudge_horizontal_left = MagicMock()
        device.nudge_horizontal_right = MagicMock()
        device.nudge_vertical_up = MagicMock()
        device.nudge_vertical_down = MagicMock()

        entities = button.get_entries([device])
        keys = [entity.entity_description.key for entity in entities]
        assert keys == ["Pan Left", "Pan Right", "Tilt Up", "Tilt Down"]

    def test_button_press_calls_device_method(self):
        """Pressing an entity should invoke the mapped nudge method."""
        device = self.create_mock_device(
            type=DreoDeviceType.AIR_CIRCULATOR,
            name="Test Circulator",
            serial_number="AC001",
            features={"horizontal_angle_nudge": True},
        )
        device.nudge_horizontal_left = MagicMock()

        entities = button.get_entries([device])
        pan_left = next(entity for entity in entities if entity.entity_description.key == "Pan Left")
        pan_left.press()

        device.nudge_horizontal_left.assert_called_once_with()

    def test_reset_filter_button_only_for_humidifiers_with_filter_life(self):
        """Create the filter reset button only for humidifiers reporting filtertime."""
        with_filter = self.create_mock_device(
            type=DreoDeviceType.HUMIDIFIER,
            name="Test Humidifier",
            serial_number="HM001",
            features={"filtertime": 85},
        )
        without_filter = self.create_mock_device(
            type=DreoDeviceType.HUMIDIFIER,
            name="Other Humidifier",
            serial_number="HM002",
            features={},
        )

        entities = button.get_entries([with_filter, without_filter])
        assert [(entity.device, entity.entity_description.key) for entity in entities] == [(with_filter, "Reset Filter")]

    def test_reset_filter_button_press_calls_reset_filter(self):
        """Pressing the filter reset button should call reset_filter on the device."""
        device = self.create_mock_device(
            type=DreoDeviceType.HUMIDIFIER,
            name="Test Humidifier",
            serial_number="HM001",
            features={"filtertime": 85},
        )
        device.reset_filter = MagicMock()

        entities = button.get_entries([device])
        entities[0].press()

        device.reset_filter.assert_called_once_with()

    def test_reset_filter_button_only_for_purifiers_with_reset_support(self):
        """Only create the button when the purifier supports resetting filter life."""
        with_reset = self.create_mock_device(
            type=DreoDeviceType.AIR_PURIFIER,
            name="Test Purifier",
            serial_number="AP001",
            features={"filter_life": 99, "can_reset_filter": True},
        )
        read_only = self.create_mock_device(
            type=DreoDeviceType.AIR_PURIFIER,
            name="Other Purifier",
            serial_number="AP002",
            features={"filter_life": 98, "can_reset_filter": False},
        )
        with_reset.reset_filter = MagicMock()

        entities = button.get_entries([with_reset, read_only])
        assert [(entity.device, entity.entity_description.key) for entity in entities] == [(with_reset, "Reset Filter")]
        entities[0].press()
        with_reset.reset_filter.assert_called_once_with()
