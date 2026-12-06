"""Tests for Dreo Fans"""

import logging
from custom_components.dreo import diagnostics

from .imports import *
from .integrationtestbase import IntegrationTestBase

logger = logging.getLogger(__name__)
logger.setLevel(logging.DEBUG)


class TestDiagnostics(IntegrationTestBase):
    """Test Diagnostics functionality{"""

    def test_diagnostics_simple(self):
        """Load fan and test sending commands."""

        self.get_devices_file_name = "get_devices_multiple_1.json"
        self.pydreo_manager.load_devices()
        diag = diagnostics._get_diagnostics(self.pydreo_manager)
        dreo = diag.get("dreo")
        assert dreo.get("device_count") == 2
        raw_device_list = dreo.get("raw_devicelist").get("data")
        assert raw_device_list.get("totalNum") == 2
        assert raw_device_list.get("list")[0].get("deviceName") == "DEBUGTEST - Tower Fan - DR-HTF005S"
        assert raw_device_list.get("list")[0].get("sn") == "**REDACTED**"
        assert raw_device_list.get("list")[0].get("productId") == "**REDACTED**"

        assert raw_device_list.get("list")[1].get("deviceName") == "DEBUGTEST - Air Conditioner - DR-HAC005S"
