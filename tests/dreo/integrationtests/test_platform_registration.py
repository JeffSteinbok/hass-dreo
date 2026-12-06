"""Check that integration setup forwards every platform that can create entities."""

import asyncio
from importlib import import_module
from importlib.util import find_spec
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, Mock, patch

from homeassistant.const import Platform
import pytest

from custom_components.dreo import async_setup_entry

from .integrationtestbase import API_REPONSE_BASE_PATH, IntegrationTestBase

DEVICE_FIXTURES = sorted(
    path.name
    for path in Path(API_REPONSE_BASE_PATH).glob("get_devices_*.json")
    if path.name != "get_devices_UNKNOWN.json"
)


class TestPlatformRegistration(IntegrationTestBase):
    """Check each fixture device on its own so another device cannot supply its platform."""

    @pytest.mark.parametrize("devices_file", DEVICE_FIXTURES)
    def test_setup_forwards_platforms_that_create_entities(self, devices_file):
        self.get_devices_file_name = devices_file
        assert self.pydreo_manager.load_devices()
        assert self.pydreo_manager.devices

        for device in self.pydreo_manager.devices:
            asyncio.run(self._check_platforms(device))

    async def _check_platforms(self, device):
        hass = MagicMock(data={}, async_add_executor_job=AsyncMock(return_value=True))
        forward_entry_setups = AsyncMock()
        hass.config_entries.async_forward_entry_setups = forward_entry_setups
        entry = MagicMock(data={}, options={})
        manager = Mock(devices=[device])

        with patch("custom_components.dreo.pydreo.PyDreo", return_value=manager):
            assert await async_setup_entry(hass, entry)

        forward_entry_setups.assert_awaited_once()
        forwarded = forward_entry_setups.await_args.args[1]

        expected = set()
        for platform in Platform:
            module_name = f"custom_components.dreo.{platform.value}"
            if find_spec(module_name) is None:
                continue

            # Run the actual platform entry point, including entities created outside get_entries.
            add_entities = Mock()
            await import_module(module_name).async_setup_entry(hass, entry, add_entities)
            if any(call.args[0] for call in add_entities.call_args_list):
                expected.add(platform)

        assert expected <= forwarded, f"{device.model}: missing platforms {sorted(expected - forwarded)}"
