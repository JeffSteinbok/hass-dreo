"""Tests for the Dreo Number entity."""

from unittest.mock import patch, MagicMock

from custom_components.dreo import number
from custom_components.dreo.haimports import EntityCategory
from custom_components.dreo.number import DreoNumberEntityDescription, get_device_range

from .testdevicebase import TestDeviceBase

PATCH_BASE_PATH = "homeassistant.helpers.entity.Entity"
PATCH_UPDATE_HA_STATE = f"{PATCH_BASE_PATH}.schedule_update_ha_state"


class TestDreoNumberHA(TestDeviceBase):
    """Test the Dreo Number entity."""

    def test_number_get_entries_target_humidity(self):
        """Test number entity creation for target_humidity."""
        device = self.create_mock_device(name="Test Dehumidifier", serial_number="DH001", type="Dehumidifier", features={"target_humidity": 50})

        entities = number.get_entries([device])
        keys = [e.entity_description.key for e in entities]
        assert "Target Humidity" in keys

    def test_number_get_entries_humidifier_excluded(self):
        """Test that Humidifier type devices are excluded from target_humidity number."""
        device = self.create_mock_device(name="Test Humidifier", serial_number="HUM001", type="Humidifier", features={"target_humidity": 60})

        entities = number.get_entries([device])
        keys = [e.entity_description.key for e in entities]
        # Humidifier uses the humidifier platform, not number entity
        assert "Target Humidity" not in keys

    def test_number_get_entries_horizontal_angle(self):
        """Test number entity creation for horizontal_angle."""
        device = self.create_mock_device(name="Test Circulator", serial_number="AC001", features={"horizontal_angle": 30})

        entities = number.get_entries([device])
        keys = [e.entity_description.key for e in entities]
        assert "Horizontal Angle" in keys

    def test_number_get_entries_vertical_angle(self):
        """Test number entity creation for vertical_angle."""
        device = self.create_mock_device(name="Test Circulator", serial_number="AC001", features={"vertical_angle": 45})

        entities = number.get_entries([device])
        keys = [e.entity_description.key for e in entities]
        assert "Vertical Angle" in keys

    def test_number_get_entries_timer_on(self):
        """Test number entity creation for timer_on."""
        device = self.create_mock_device(name="Test Circulator", serial_number="AC001", features={"timer_on": 0})

        entities = number.get_entries([device])
        keys = [e.entity_description.key for e in entities]
        assert "Timer On" in keys

    def test_number_get_entries_timer_off(self):
        """Test number entity creation for timer_off."""
        device = self.create_mock_device(name="Test Circulator", serial_number="AC001", features={"timer_off": 0})

        entities = number.get_entries([device])
        keys = [e.entity_description.key for e in entities]
        assert "Timer Off" in keys

    def test_number_get_entries_empty(self):
        """Test that devices without number features get no number entities."""
        device = self.create_mock_device(name="Simple Fan", serial_number="FAN001", features={"is_on": True, "fan_speed": 3})

        entities = number.get_entries([device])
        assert len(entities) == 0

    def test_number_entity_properties(self):
        """Test number entity basic properties."""
        with patch(PATCH_UPDATE_HA_STATE):
            device = self.create_mock_device(name="Test Circulator", serial_number="AC001", features={"horizontal_angle": 30})

            entities = number.get_entries([device])
            angle_number = next(e for e in entities if e.entity_description.key == "Horizontal Angle")
            assert angle_number._attr_has_entity_name is True
            assert angle_number._attr_translation_key == "horizontal_angle"
            assert angle_number.unique_id == "AC001-Horizontal Angle"
            assert angle_number._attr_native_min_value == -60
            assert angle_number._attr_native_max_value == 60

    def test_number_native_value(self):
        """Test the native_value property."""
        with patch(PATCH_UPDATE_HA_STATE):
            device = self.create_mock_device(name="Test Circulator", serial_number="AC001", features={"horizontal_angle": 30})

            entities = number.get_entries([device])
            angle_number = next(e for e in entities if e.entity_description.key == "Horizontal Angle")
            assert angle_number.native_value == 30

    def test_number_set_native_value(self):
        """Test the set_native_value method."""
        with patch(PATCH_UPDATE_HA_STATE):
            device = self.create_mock_device(name="Test Circulator", serial_number="AC001", features={"horizontal_angle": 30})

            entities = number.get_entries([device])
            angle_number = next(e for e in entities if e.entity_description.key == "Horizontal Angle")

            angle_number.set_native_value(45)
            assert device.horizontal_angle == 45

    def test_number_repr(self):
        """Test the repr method of DreoNumberHA."""
        with patch(PATCH_UPDATE_HA_STATE):
            device = self.create_mock_device(name="Test Device", serial_number="DEV001", features={"horizontal_angle": 0})

            entities = number.get_entries([device])
            repr_str = repr(entities[0])
            assert "DreoNumberHA" in repr_str

    def test_number_oscillation_angles(self):
        """Test oscillation angle number entities."""
        device = self.create_mock_device(
            name="Air Circulator",
            serial_number="AC001",
            features={
                "horizontal_osc_angle_left": -30,
                "horizontal_osc_angle_right": 30,
                "vertical_osc_angle_top": 60,
                "vertical_osc_angle_bottom": 10,
            },
        )

        entities = number.get_entries([device])
        keys = [e.entity_description.key for e in entities]
        assert "Horizontal Oscillation Angle Left" in keys
        assert "Horizontal Oscillation Angle Right" in keys
        assert "Vertical Oscillation Angle Top" in keys
        assert "Vertical Oscillation Angle Bottom" in keys
        assert len(entities) == 4

    def test_number_shakehorizonangle(self):
        """Test shakehorizonangle number entity."""
        device = self.create_mock_device(name="Tower Fan", serial_number="TF001", features={"shakehorizonangle": 60})

        entities = number.get_entries([device])
        keys = [e.entity_description.key for e in entities]
        assert "Oscillation Angle" in keys

    def test_number_multiple_devices(self):
        """Test get_entries with multiple devices."""
        device1 = self.create_mock_device(name="Circulator", serial_number="AC001", features={"horizontal_angle": 0, "vertical_angle": 45})
        device2 = self.create_mock_device(name="Fan", serial_number="FAN001", features={"shakehorizonangle": 90})

        entities = number.get_entries([device1, device2])
        assert len(entities) == 3

    def test_get_device_range_from_device_attr(self):
        """Test get_device_range when range is available directly on device."""
        device = MagicMock()
        device.horizontal_angle_range = (-45, 45)
        device.device_definition = MagicMock()
        device.device_definition.device_ranges = MagicMock()
        device.device_definition.device_ranges.horizontal_angle_range = None

        desc = DreoNumberEntityDescription(
            key="Horizontal Angle",
            attr_name="horizontal_angle",
            native_min_value=-60,
            native_max_value=60,
        )

        result = get_device_range(device, desc)
        assert result == (-45, 45)

    def test_get_device_range_from_device_definition(self):
        """Test get_device_range when range is available from device definition."""
        device = MagicMock()
        device.horizontal_angle_range = None
        device.device_definition = MagicMock()
        device.device_definition.device_ranges = {"horizontal_angle_range": (-50, 50)}

        desc = DreoNumberEntityDescription(
            key="Horizontal Angle",
            attr_name="horizontal_angle",
            native_min_value=-60,
            native_max_value=60,
        )

        result = get_device_range(device, desc)
        assert result == (-50, 50)

    def test_get_device_range_none(self):
        """Test get_device_range when no range is available."""
        device = MagicMock()
        device.horizontal_angle_range = None
        device.device_definition = MagicMock()
        device.device_definition.device_ranges = {}

        desc = DreoNumberEntityDescription(
            key="Horizontal Angle",
            attr_name="horizontal_angle",
            native_min_value=-60,
            native_max_value=60,
        )

        result = get_device_range(device, desc)
        assert result is None

    # Home Assistant 2027.1 removed the deprecated min_value, max_value and step
    # fields from NumberEntityDescription. Passing them made importing number.py
    # raise TypeError, so the whole config entry failed to set up (issue #1154).
    # Older HA still defines them (defaulting to None), so check they stay unset
    # to catch a reintroduction on every supported HA version.
    REMOVED_DESCRIPTION_FIELDS = ("min_value", "max_value", "step")

    def assert_no_removed_fields(self, description: DreoNumberEntityDescription) -> None:
        """Assert a description only uses the native_* range fields."""
        for field_name in self.REMOVED_DESCRIPTION_FIELDS:
            assert getattr(description, field_name, None) is None, f"{description.key} sets removed field {field_name}"

    def test_number_descriptions_use_native_fields(self):
        """Test every static Number description carries its range in native_* fields."""
        for description in number.NUMBERS:
            self.assert_no_removed_fields(description)
            assert description.native_min_value is not None, description.key
            assert description.native_max_value is not None, description.key

    def test_number_device_range_uses_native_fields(self):
        """Test a device-specific range rebuilds the description with native_* fields."""
        with patch(PATCH_UPDATE_HA_STATE):
            device = self.create_mock_device(
                name="Test Circulator",
                serial_number="AC001",
                features={"horizontal_angle": 0, "horizontal_angle_range": (-45, 45)},
            )

            entities = number.get_entries([device])
            angle_number = next(e for e in entities if e.entity_description.key == "Horizontal Angle")
            self.assert_no_removed_fields(angle_number.entity_description)
            assert angle_number.entity_description.native_min_value == -45
            assert angle_number.entity_description.native_max_value == 45
            assert (angle_number.native_min_value, angle_number.native_max_value, angle_number.native_step) == (-45, 45, 5)

    def test_number_device_range_preserves_diagnostic_defaults(self):
        """Overriding bounds must preserve diagnostic metadata and leave other devices alone."""
        custom = self.create_mock_device(
            serial_number="AC001",
            features={"fixed_conf_settle_seconds": 5, "fixed_conf_settle_seconds_range": (1, 10)},
        )
        standard = self.create_mock_device(serial_number="AC002", features={"fixed_conf_settle_seconds": 5})

        adjusted, original = number.get_entries([custom, standard])

        assert (adjusted.native_min_value, adjusted.native_max_value, adjusted.native_step) == (1, 10, 0.5)
        assert adjusted.entity_category is EntityCategory.DIAGNOSTIC
        assert adjusted.entity_registry_enabled_default is False
        assert (original.native_min_value, original.native_max_value, original.native_step) == (0, 30, 0.5)

    def test_number_temperature_offset_uses_native_step(self):
        """Test the temperature offset description sets its step through native_step."""
        with patch(PATCH_UPDATE_HA_STATE):
            device = self.create_mock_device(name="Test Heater", serial_number="HT001", features={"temperature_offset_range": (-5, 5)})

            entities = number.get_entries([device])
            offset_number = next(e for e in entities if e.entity_description.key == "Temperature Offset")
            self.assert_no_removed_fields(offset_number.entity_description)
            assert offset_number.native_step == 1
