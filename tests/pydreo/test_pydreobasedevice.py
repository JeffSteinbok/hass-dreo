"""Tests for PyDreoBaseDevice callback safety."""

import logging
from unittest.mock import MagicMock, patch
from .imports import *  # pylint: disable=W0401,W0614
from .testbase import TestBase

logger = logging.getLogger(__name__)
logger.setLevel(logging.DEBUG)


class TestPyDreoBaseDevice(TestBase):
    """Test PyDreoBaseDevice class."""

    def test_update_state_masks_device_and_network_identifiers(self, caplog):
        """Mask the identifiers in the logged state while retaining useful controls."""
        self.get_devices_file_name = "get_devices_HSH009S.json"
        self.pydreo_manager.load_devices()
        device = self.pydreo_manager.devices[0]
        state = {
            "poweron": {"state": True},
            "module_hardware_mac": {"state": "00:11:22:33:44:55"},
            "wifi_ssid": {"state": "private-network"},
            "productId": "private-product-id",
            "wifi_bssid": "66:77:88:99:AA:BB",
        }

        caplog.clear()
        with caplog.at_level(logging.DEBUG):
            device.update_state(state)

        device_logs = [record.getMessage() for record in caplog.records if record.getMessage().startswith("update_state: {")]
        assert device_logs
        logged_state = device_logs[-1]
        assert '"poweron": {"state": true}' in logged_state
        assert logged_state.count("##_REDACTED_##") == 4
        assert "00:11:22:33:44:55" not in caplog.text
        assert "private-network" not in caplog.text
        assert "private-product-id" not in caplog.text
        assert "66:77:88:99:AA:BB" not in caplog.text

    def test_do_callbacks_continues_after_exception(self):
        """Test that _do_callbacks continues executing remaining callbacks when one raises."""
        self.get_devices_file_name = "get_devices_HSH009S.json"
        self.pydreo_manager.load_devices()
        device = self.pydreo_manager.devices[0]

        cb1 = MagicMock()
        cb2 = MagicMock(side_effect=RuntimeError("callback error"))
        cb3 = MagicMock()

        device.add_attr_callback(cb1)
        device.add_attr_callback(cb2)
        device.add_attr_callback(cb3)

        device._do_callbacks()

        # All three should have been called, even though cb2 raised
        cb1.assert_called_once()
        cb2.assert_called_once()
        cb3.assert_called_once()

    def test_do_callbacks_no_callbacks(self):
        """Test _do_callbacks with no registered callbacks."""
        self.get_devices_file_name = "get_devices_HSH009S.json"
        self.pydreo_manager.load_devices()
        device = self.pydreo_manager.devices[0]

        # Should not raise
        device._do_callbacks()
