"""Init tests for the Dreo integration."""

import asyncio
import threading
import pytest
from unittest.mock import MagicMock, AsyncMock, patch
from homeassistant.exceptions import ConfigEntryAuthFailed, ConfigEntryNotReady

from custom_components.dreo.const import DEBUG_TEST_MODE


class TestInit:
    def test_rgbic_segment_device_resolution_requires_integration_identifier_and_support(self):
        from custom_components.dreo import _resolve_rgbic_segment_device

        compatible = MagicMock()
        compatible.serial_number = "530S-SERIAL"
        compatible.device_definition.supports_rgbic_mode_light = True
        incompatible = MagicMock()
        incompatible.serial_number = "OTHER-SERIAL"
        incompatible.device_definition.supports_rgbic_mode_light = False
        registry_device = MagicMock()
        registry_device.identifiers = {("dreo", "530S-SERIAL")}
        registry = MagicMock()
        registry.async_get.return_value = registry_device
        hass = MagicMock()
        devices = [incompatible, compatible]

        with patch("custom_components.dreo.dr.async_get", return_value=registry):
            assert _resolve_rgbic_segment_device(hass, devices, "ha-device-id") is compatible
            registry_device.identifiers = {("other_integration", "530S-SERIAL")}
            assert _resolve_rgbic_segment_device(hass, devices, "ha-device-id") is None
            registry_device.identifiers = {("dreo", "OTHER-SERIAL")}
            assert _resolve_rgbic_segment_device(hass, devices, "ha-device-id") is None

    def test_rgbic_segment_action_selector_is_model_filtered(self):
        from pathlib import Path

        services = Path("custom_components/dreo/services.yaml").read_text(encoding="utf-8")
        assert "set_rgbic_segments:" in services
        assert "device_id:" in services
        assert "integration: dreo" in services
        assert "model: DR-HAP010S" in services
        assert "serial_number" not in services

    def test_rgbic_segment_service_validates_calls_and_unloads(self, tmp_path, caplog, monkeypatch):
        from homeassistant.core import HomeAssistant, callback
        from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
        from homeassistant.config_entries import ConfigEntry, ConfigEntryState, SOURCE_USER
        from homeassistant.helpers import frame
        from homeassistant.loader import DATA_CUSTOM_COMPONENTS
        from inspect import signature
        from types import MappingProxyType
        import custom_components.dreo as dreo_integration
        from custom_components.dreo import async_setup_entry
        from custom_components.dreo.const import DOMAIN
        from custom_components.dreo.pydreo.constant import DreoDeviceType
        from custom_components.dreo.pydreo.pydreoairpurifier import RgbicSegmentColorValidationError
        import voluptuous as vol

        async def exercise_service():
            hass = HomeAssistant(str(tmp_path))
            hass.config.language = "pt-BR"
            hass.config_entries = MagicMock()
            hass.config_entries.async_forward_entry_setups = AsyncMock()
            hass.config_entries.async_unload_platforms = AsyncMock(return_value=True)

            compatible = MagicMock()
            compatible.type = DreoDeviceType.AIR_PURIFIER
            compatible.serial_number = "530S-SERIAL"
            compatible.device_definition.supports_rgbic_mode_light = True
            compatible.set_rgbic_segment_colors = MagicMock(return_value=True)
            incompatible = MagicMock()
            incompatible.serial_number = "OTHER-SERIAL"
            incompatible.device_definition.supports_rgbic_mode_light = False
            manager = MagicMock()
            manager.login.return_value = True
            manager.load_devices.return_value = True
            manager.devices = [compatible, incompatible]

            config_entry_kwargs = (
                {"subentries_data": MappingProxyType({})}
                if "subentries_data" in signature(ConfigEntry).parameters
                else {}
            )
            config_entry = ConfigEntry(
                data={"username": "test@example.com", "password": "password"},
                discovery_keys=MappingProxyType({}),
                domain=DOMAIN,
                entry_id="dreo-test-entry",
                minor_version=1,
                options={},
                source=SOURCE_USER,
                state=ConfigEntryState.LOADED,
                **config_entry_kwargs,
                title="Dreo test",
                unique_id="530S-SERIAL",
                version=1,
            )

            registry_device = MagicMock()
            registry_device.identifiers = {(DOMAIN, compatible.serial_number)}
            registry = MagicMock()
            registry.async_get.side_effect = lambda device_id: (
                registry_device if device_id == "ha-530s" else None
            )

            async def call_service(service_data):
                with patch("custom_components.dreo.dr.async_get", return_value=registry):
                    return await hass.services.async_call(
                        DOMAIN, "set_rgbic_segments", service_data, blocking=True
                    )

            with (
                patch("custom_components.dreo.pydreo.PyDreo", return_value=manager) as mock_pydreo,
                patch("custom_components.dreo._install_ha_call_later_scheduler"),
            ):
                assert await async_setup_entry(hass, config_entry)

            mock_pydreo.assert_called_once()
            assert mock_pydreo.call_args.kwargs["language"] == "pt-BR"

            service_data = {"device_id": "ha-530s", "colors": ["#ff0000", "#00ff00"]}
            await call_service(service_data)
            compatible.set_rgbic_segment_colors.assert_called_once_with(service_data["colors"])

            for invalid_data in (
                {"colors": ["#ff0000"]},
                {"device_id": "ha-530s"},
                {"device_id": "ha-530s", "colors": "#ff0000"},
            ):
                with pytest.raises(vol.Invalid):
                    await call_service(invalid_data)

            with pytest.raises(HomeAssistantError, match="does not support"):
                await call_service({"device_id": 123, "colors": ["#ff0000"]})

            with pytest.raises(HomeAssistantError, match="does not support"):
                await call_service({"device_id": "missing", "colors": ["#ff0000"]})

            registry_device.identifiers = {(DOMAIN, incompatible.serial_number)}
            with pytest.raises(HomeAssistantError, match="does not support"):
                await call_service({"device_id": "ha-530s", "colors": ["#ff0000"]})

            registry_device.identifiers = {(DOMAIN, compatible.serial_number)}
            compatible.set_rgbic_segment_colors.return_value = False
            with pytest.raises(HomeAssistantError, match="write failed") as write_error:
                await call_service({"device_id": "ha-530s", "colors": ["#ff0000"]})
            assert not isinstance(write_error.value, ServiceValidationError)

            internal_error = "sensitive internal device detail"
            compatible.set_rgbic_segment_colors.side_effect = RuntimeError(internal_error)
            with pytest.raises(HomeAssistantError, match="write failed") as error:
                await call_service({"device_id": "ha-530s", "colors": ["#ff0000"]})
            assert internal_error not in str(error.value)
            assert internal_error not in caplog.text
            assert "RGBIC segment write failed" in caplog.text
            assert "RuntimeError" in caplog.text

            compatible.set_rgbic_segment_colors.side_effect = RgbicSegmentColorValidationError(
                "Expected 17 colors, got 15."
            )
            with pytest.raises(ServiceValidationError, match="Expected 17 colors, got 15"):
                await call_service({"device_id": "ha-530s", "colors": ["#ff0000"] * 15})
            compatible.set_rgbic_segment_colors.side_effect = RgbicSegmentColorValidationError(
                "Color at position 3 must be a valid #RRGGBB hexadecimal value."
            )
            with pytest.raises(ServiceValidationError, match="position 3"):
                await call_service({"device_id": "ha-530s", "colors": ["#ff0000"] * 17})
            compatible.set_rgbic_segment_colors.side_effect = RgbicSegmentColorValidationError(
                "Color at position 1 must be a valid #RRGGBB hexadecimal value."
            )
            with pytest.raises(ServiceValidationError, match="position 1"):
                await call_service({"device_id": "ha-530s", "colors": [1]})

            assert hass.services.has_service(DOMAIN, "set_rgbic_segments")
            on_unload = MagicMock()

            @callback
            def unload_callback():
                on_unload()

            config_entry.async_on_unload(unload_callback)
            integration = MagicMock()
            integration.domain = DOMAIN
            integration.is_built_in = False
            integration.async_get_component = AsyncMock(return_value=dreo_integration)
            hass.data[DATA_CUSTOM_COMPONENTS] = {DOMAIN: integration}
            monkeypatch.setattr(frame._hass, "hass", hass)
            async with config_entry.setup_lock:
                assert await config_entry.async_unload(hass, integration=integration)
            on_unload.assert_called_once_with()
            assert not hass.services.has_service(DOMAIN, "set_rgbic_segments")

        asyncio.run(exercise_service())

    def test_debug_test_mode(self):
        """Test that DEBUG_TEST_MODE is set to False."""
        assert DEBUG_TEST_MODE is False, "DEBUG_TEST_MODE should be False to merge changes."

    @pytest.mark.parametrize(("response", "exception"), [
        (({"code": 100021}, 200), ConfigEntryAuthFailed),
        ((None, 403), ConfigEntryNotReady),
        ((None, 503), ConfigEntryNotReady),
    ])
    def test_login_failure_raises_config_entry_error(self, response, exception, caplog):
        """Request reauthentication for rejected credentials and retry service failures."""
        from custom_components.dreo import async_setup_entry

        mock_hass = MagicMock()
        mock_hass.data = {}
        mock_hass.async_add_executor_job = AsyncMock(side_effect=asyncio.to_thread)
        mock_hass.config_entries = MagicMock()

        mock_entry = MagicMock()
        mock_entry.data = {"username": "test@example.com", "password": "password"}
        mock_entry.options = {}

        with (
            caplog.at_level("DEBUG"),
            patch("custom_components.dreo.pydreo.PyDreo.call_dreo_api", return_value=response),
            pytest.raises(exception),
        ):
            asyncio.run(async_setup_entry(mock_hass, mock_entry))

        assert "test@example.com" not in caplog.text

    def test_load_devices_failure_raises_config_entry_not_ready(self):
        """Test that a load_devices failure raises ConfigEntryNotReady instead of returning False."""
        from custom_components.dreo import async_setup_entry

        mock_hass = MagicMock()
        mock_hass.data = {}
        # login succeeds, load_devices fails
        mock_hass.async_add_executor_job = AsyncMock(side_effect=[True, False])
        mock_hass.config_entries = MagicMock()

        mock_entry = MagicMock()
        mock_entry.data = {"username": "test@example.com", "password": "password"}
        mock_entry.options = {}

        with pytest.raises(ConfigEntryNotReady):
            asyncio.run(async_setup_entry(mock_hass, mock_entry))

    @pytest.mark.parametrize("has_fan", [True, False])
    def test_successful_setup(self, has_fan):
        """Set up the expected platforms for a fan or an empty account."""
        from custom_components.dreo import async_setup_entry
        from custom_components.dreo.pydreo.constant import DreoDeviceType
        from homeassistant.const import Platform

        mock_hass = MagicMock()
        mock_hass.data = {}
        mock_hass.async_add_executor_job = AsyncMock(side_effect=[True, True])  # login, load_devices
        mock_hass.config_entries = MagicMock()
        mock_hass.config_entries.async_forward_entry_setups = AsyncMock()

        mock_entry = MagicMock()
        mock_entry.data = {"username": "test@example.com", "password": "password"}
        mock_entry.options = {}
        mock_entry.add_update_listener = MagicMock(return_value=MagicMock())
        mock_entry.async_on_unload = MagicMock()

        # Create mock device
        mock_device = MagicMock()
        mock_device.type = DreoDeviceType.TOWER_FAN

        # Mock PyDreo
        mock_pydreo = MagicMock()
        mock_pydreo.devices = [mock_device] if has_fan else []
        mock_pydreo.start_transport = MagicMock()
        mock_pydreo.auto_reconnect = True

        with patch("custom_components.dreo.pydreo.PyDreo", return_value=mock_pydreo):
            result = asyncio.run(async_setup_entry(mock_hass, mock_entry))

        assert result is True
        assert "dreo" in mock_hass.data
        assert mock_hass.data["dreo"][mock_entry.entry_id] is mock_entry
        assert mock_entry.runtime_data.manager is mock_pydreo

        platforms = mock_entry.runtime_data.platforms
        assert platforms == ({Platform.FAN, Platform.SENSOR, Platform.SWITCH, Platform.NUMBER} if has_fan else set())

        mock_pydreo.start_transport.assert_called_once()
        mock_hass.config_entries.async_forward_entry_setups.assert_awaited_once_with(mock_entry, platforms)

    def test_multiple_accounts_keep_independent_runtime_data_and_service(self):
        """Unloading one account must leave the other account and shared service active."""
        from custom_components.dreo import async_setup_entry, async_unload_entry
        from custom_components.dreo.const import DOMAIN

        hass = MagicMock(data={})
        hass.async_add_executor_job = AsyncMock(side_effect=[True, True, True, True, None, None])
        hass.config_entries.async_forward_entry_setups = AsyncMock()
        hass.config_entries.async_unload_platforms = AsyncMock(return_value=True)
        hass.services.has_service.side_effect = [False, True]

        entries = [
            MagicMock(
                entry_id=f"account-{index}",
                data={"username": f"account{index}@example.com", "password": "password"},
                options={},
            )
            for index in (1, 2)
        ]
        managers = [MagicMock(devices=[]), MagicMock(devices=[])]

        async def exercise():
            with (
                patch("custom_components.dreo.pydreo.PyDreo", side_effect=managers),
                patch("custom_components.dreo._install_ha_call_later_scheduler"),
            ):
                for entry in entries:
                    assert await async_setup_entry(hass, entry)

            assert entries[0].runtime_data.manager is managers[0]
            assert entries[1].runtime_data.manager is managers[1]

            assert await async_unload_entry(hass, entries[0])
            assert entries[1].entry_id in hass.data[DOMAIN]
            hass.services.async_remove.assert_not_called()

            assert await async_unload_entry(hass, entries[1])
            assert DOMAIN not in hass.data
            hass.services.async_remove.assert_called_once_with(DOMAIN, "set_rgbic_segments")

        asyncio.run(exercise())

    def test_shared_devices_are_skipped_and_can_be_claimed_after_reload(self, caplog):
        """Only one account exposes a shared device, including through the RGBIC service."""
        from homeassistant.exceptions import HomeAssistantError
        from custom_components.dreo import async_setup_entry, async_unload_entry
        from custom_components.dreo.const import DOMAIN
        from custom_components.dreo.pydreo.constant import DreoDeviceType

        def device(serial):
            result = MagicMock()
            result.serial_number = serial
            result.type = DreoDeviceType.AIR_PURIFIER
            result.device_definition.supports_rgbic_mode_light = True
            result.set_rgbic_segment_colors.return_value = True
            return result

        shared_first, shared_second, unique_second = (
            device("shared"), device("shared"), device("unique")
        )
        managers = [
            MagicMock(devices=[shared_first]),
            MagicMock(devices=[shared_second, unique_second]),
            MagicMock(devices=[shared_second, unique_second]),
        ]
        entries = [
            MagicMock(entry_id=f"account-{index}", data={"username": f"user{index}", "password": "pw"}, options={})
            for index in (1, 2)
        ]
        hass = MagicMock(data={})
        hass.async_add_executor_job = AsyncMock(side_effect=lambda fn, *args: fn(*args))
        hass.config_entries.async_forward_entry_setups = AsyncMock()
        hass.config_entries.async_unload_platforms = AsyncMock(return_value=True)
        hass.services.has_service.side_effect = [False, True, False]
        registry = MagicMock()
        registry.async_get.side_effect = lambda serial: MagicMock(identifiers={(DOMAIN, serial)})

        async def exercise():
            with (
                patch("custom_components.dreo.pydreo.PyDreo", side_effect=managers),
                patch("custom_components.dreo._install_ha_call_later_scheduler"),
                patch("custom_components.dreo.dr.async_get", return_value=registry),
            ):
                assert await async_setup_entry(hass, entries[0])
                assert await async_setup_entry(hass, entries[1])
                assert entries[0].runtime_data.devices == [shared_first]
                assert entries[1].runtime_data.devices == [unique_second]
                assert managers[1].devices == [shared_second, unique_second]
                assert "Skipping Dreo device shared" in caplog.text

                service = hass.services.async_register.call_args.args[2]
                call = MagicMock(data={"device_id": "shared", "colors": ["#ff0000"]})
                await service(call)
                shared_first.set_rgbic_segment_colors.assert_called_once_with(["#ff0000"])
                shared_second.set_rgbic_segment_colors.assert_not_called()
                await service(MagicMock(data={"device_id": "unique", "colors": ["#00ff00"]}))
                unique_second.set_rgbic_segment_colors.assert_called_once_with(["#00ff00"])

                assert await async_unload_entry(hass, entries[0])
                with pytest.raises(HomeAssistantError, match="does not support"):
                    await service(call)
                assert await async_unload_entry(hass, entries[1])
                assert await async_setup_entry(hass, entries[1])
                assert entries[1].runtime_data.devices == [shared_second, unique_second]
                await service(call)
                shared_second.set_rgbic_segment_colors.assert_called_once_with(["#ff0000"])

        asyncio.run(exercise())

    def test_failed_platform_setup_releases_device_reservations(self):
        """A failed account setup must not block a subsequent account."""
        from custom_components.dreo import async_setup_entry
        from custom_components.dreo.const import DOMAIN

        device = MagicMock(serial_number="shared")
        failed_manager = MagicMock(devices=[device])
        next_manager = MagicMock(devices=[MagicMock(serial_number="shared")])
        entries = [
            MagicMock(entry_id=f"account-{index}", data={"username": f"user{index}", "password": "pw"}, options={})
            for index in (1, 2)
        ]
        hass = MagicMock(data={})
        hass.async_add_executor_job = AsyncMock(side_effect=lambda fn, *args: fn(*args))
        hass.config_entries.async_forward_entry_setups = AsyncMock(side_effect=[RuntimeError("setup failed"), None])
        hass.services.has_service.return_value = False

        async def exercise():
            with (
                patch("custom_components.dreo.pydreo.PyDreo", side_effect=[failed_manager, next_manager]),
                patch("custom_components.dreo._install_ha_call_later_scheduler"),
            ):
                with pytest.raises(RuntimeError, match="setup failed"):
                    await async_setup_entry(hass, entries[0])
                failed_manager.stop_transport.assert_called_once_with()
                assert DOMAIN not in hass.data
                hass.services.async_remove.assert_called_once_with(DOMAIN, "set_rgbic_segments")
                assert await async_setup_entry(hass, entries[1])
                assert entries[1].runtime_data.devices == next_manager.devices

        asyncio.run(exercise())

    @pytest.mark.parametrize("platform", [
        "binary_sensor", "button", "climate", "fan", "humidifier",
        "light", "number", "select", "sensor", "switch",
    ])
    def test_platforms_only_expose_entry_owned_devices(self, platform):
        """Every platform must ignore devices assigned to another account."""
        from importlib import import_module
        from custom_components.dreo.entry_data import DreoEntryData
        from custom_components.dreo.pydreo.constant import DreoDeviceType

        module = import_module(f"custom_components.dreo.{platform}")
        owned = MagicMock(type=DreoDeviceType.TOWER_FAN)
        skipped = MagicMock(type=DreoDeviceType.TOWER_FAN)
        entry = MagicMock(runtime_data=DreoEntryData(MagicMock(devices=[owned, skipped]), [owned], set()))
        add_entities = MagicMock()

        with patch.object(module, "get_entries", return_value=[]) as get_entries:
            asyncio.run(module.async_setup_entry(MagicMock(), entry, add_entities))
        get_entries.assert_called_once_with([owned])
        add_entities.assert_called_once_with([])

    def test_purifier_only_setup_forwards_light_platform(self):
        """Load the light platform when the only device is an air purifier."""
        from custom_components.dreo import async_setup_entry
        from custom_components.dreo.pydreo.constant import DreoDeviceType
        from homeassistant.const import Platform

        hass = MagicMock(data={}, async_add_executor_job=AsyncMock(side_effect=[True, True]))
        forward_entry_setups = AsyncMock()
        hass.config_entries.async_forward_entry_setups = forward_entry_setups
        entry = MagicMock(data={"username": "test@example.com", "password": "password"}, options={})
        manager = MagicMock(devices=[MagicMock(type=DreoDeviceType.AIR_PURIFIER)])

        with patch("custom_components.dreo.pydreo.PyDreo", return_value=manager):
            assert asyncio.run(async_setup_entry(hass, entry))

        forward_entry_setups.assert_awaited_once()
        assert Platform.LIGHT in forward_entry_setups.await_args.args[1]
        assert Platform.BUTTON in forward_entry_setups.await_args.args[1]

    def test_successful_setup_with_heater(self):
        """Test successful setup with a HEATER device."""
        from custom_components.dreo import async_setup_entry
        from custom_components.dreo.pydreo.constant import DreoDeviceType
        from homeassistant.const import Platform

        mock_hass = MagicMock()
        mock_hass.data = {}
        mock_hass.async_add_executor_job = AsyncMock(side_effect=[True, True])
        mock_hass.config_entries = MagicMock()
        mock_hass.config_entries.async_forward_entry_setups = AsyncMock()

        mock_entry = MagicMock()
        mock_entry.data = {"username": "test@example.com", "password": "password"}
        mock_entry.options = {}
        mock_entry.add_update_listener = MagicMock(return_value=MagicMock())
        mock_entry.async_on_unload = MagicMock()

        mock_device = MagicMock()
        mock_device.type = DreoDeviceType.HEATER

        mock_pydreo = MagicMock()
        mock_pydreo.devices = [mock_device]
        mock_pydreo.start_transport = MagicMock()
        mock_pydreo.auto_reconnect = True

        with patch("custom_components.dreo.pydreo.PyDreo", return_value=mock_pydreo):
            result = asyncio.run(async_setup_entry(mock_hass, mock_entry))

        assert result is True
        platforms = mock_entry.runtime_data.platforms
        assert Platform.CLIMATE in platforms
        assert Platform.SENSOR in platforms
        assert Platform.SWITCH in platforms
        assert Platform.NUMBER in platforms
        assert Platform.BINARY_SENSOR in platforms
        assert Platform.LIGHT in platforms
        assert Platform.SELECT in platforms

    def test_successful_setup_with_ceiling_fan(self):
        """Test successful setup with a CEILING_FAN device."""
        from custom_components.dreo import async_setup_entry
        from custom_components.dreo.pydreo.constant import DreoDeviceType
        from homeassistant.const import Platform

        mock_hass = MagicMock()
        mock_hass.data = {}
        mock_hass.async_add_executor_job = AsyncMock(side_effect=[True, True])
        mock_hass.config_entries = MagicMock()
        mock_hass.config_entries.async_forward_entry_setups = AsyncMock()

        mock_entry = MagicMock()
        mock_entry.data = {"username": "test@example.com", "password": "password"}
        mock_entry.options = {}
        mock_entry.add_update_listener = MagicMock(return_value=MagicMock())
        mock_entry.async_on_unload = MagicMock()

        mock_device = MagicMock()
        mock_device.type = DreoDeviceType.CEILING_FAN

        mock_pydreo = MagicMock()
        mock_pydreo.devices = [mock_device]
        mock_pydreo.start_transport = MagicMock()
        mock_pydreo.auto_reconnect = True

        with patch("custom_components.dreo.pydreo.PyDreo", return_value=mock_pydreo):
            result = asyncio.run(async_setup_entry(mock_hass, mock_entry))

        assert result is True
        platforms = mock_entry.runtime_data.platforms
        assert Platform.FAN in platforms
        assert Platform.LIGHT in platforms
        assert Platform.SENSOR in platforms
        assert Platform.SWITCH in platforms
        assert Platform.NUMBER in platforms

    def test_successful_setup_with_air_circulator(self):
        """Test successful setup with an AIR_CIRCULATOR device includes LIGHT platform."""
        from custom_components.dreo import async_setup_entry
        from custom_components.dreo.pydreo.constant import DreoDeviceType
        from homeassistant.const import Platform

        mock_hass = MagicMock()
        mock_hass.data = {}
        mock_hass.async_add_executor_job = AsyncMock(side_effect=[True, True])
        mock_hass.config_entries = MagicMock()
        mock_hass.config_entries.async_forward_entry_setups = AsyncMock()

        mock_entry = MagicMock()
        mock_entry.data = {"username": "test@example.com", "password": "password"}
        mock_entry.options = {}
        mock_entry.add_update_listener = MagicMock(return_value=MagicMock())
        mock_entry.async_on_unload = MagicMock()

        mock_device = MagicMock()
        mock_device.type = DreoDeviceType.AIR_CIRCULATOR

        mock_pydreo = MagicMock()
        mock_pydreo.devices = [mock_device]
        mock_pydreo.start_transport = MagicMock()
        mock_pydreo.auto_reconnect = True

        with patch("custom_components.dreo.pydreo.PyDreo", return_value=mock_pydreo):
            result = asyncio.run(async_setup_entry(mock_hass, mock_entry))

        assert result is True
        platforms = mock_entry.runtime_data.platforms
        assert Platform.FAN in platforms
        assert Platform.LIGHT in platforms
        assert Platform.SENSOR in platforms
        assert Platform.SWITCH in platforms
        assert Platform.NUMBER in platforms
        assert Platform.SELECT in platforms
        assert Platform.BUTTON in platforms

    def test_successful_setup_with_humidifier(self):
        """Test successful setup with a HUMIDIFIER device."""
        from custom_components.dreo import async_setup_entry
        from custom_components.dreo.pydreo.constant import DreoDeviceType
        from homeassistant.const import Platform

        mock_hass = MagicMock()
        mock_hass.data = {}
        mock_hass.async_add_executor_job = AsyncMock(side_effect=[True, True])
        mock_hass.config_entries = MagicMock()
        mock_hass.config_entries.async_forward_entry_setups = AsyncMock()

        mock_entry = MagicMock()
        mock_entry.data = {"username": "test@example.com", "password": "password"}
        mock_entry.options = {}
        mock_entry.add_update_listener = MagicMock(return_value=MagicMock())
        mock_entry.async_on_unload = MagicMock()

        mock_device = MagicMock()
        mock_device.type = DreoDeviceType.HUMIDIFIER

        mock_pydreo = MagicMock()
        mock_pydreo.devices = [mock_device]
        mock_pydreo.start_transport = MagicMock()
        mock_pydreo.auto_reconnect = True

        with patch("custom_components.dreo.pydreo.PyDreo", return_value=mock_pydreo):
            result = asyncio.run(async_setup_entry(mock_hass, mock_entry))

        assert result is True
        platforms = mock_entry.runtime_data.platforms
        assert Platform.HUMIDIFIER in platforms
        assert Platform.SENSOR in platforms
        assert Platform.SWITCH in platforms
        assert Platform.NUMBER in platforms
        assert Platform.BUTTON in platforms

    def test_successful_setup_with_dehumidifier(self):
        """Test successful setup with a DEHUMIDIFIER device."""
        from custom_components.dreo import async_setup_entry
        from custom_components.dreo.pydreo.constant import DreoDeviceType
        from homeassistant.const import Platform

        mock_hass = MagicMock()
        mock_hass.data = {}
        mock_hass.async_add_executor_job = AsyncMock(side_effect=[True, True])
        mock_hass.config_entries = MagicMock()
        mock_hass.config_entries.async_forward_entry_setups = AsyncMock()

        mock_entry = MagicMock()
        mock_entry.data = {"username": "test@example.com", "password": "password"}
        mock_entry.options = {}
        mock_entry.add_update_listener = MagicMock(return_value=MagicMock())
        mock_entry.async_on_unload = MagicMock()

        mock_device = MagicMock()
        mock_device.type = DreoDeviceType.DEHUMIDIFIER

        mock_pydreo = MagicMock()
        mock_pydreo.devices = [mock_device]
        mock_pydreo.start_transport = MagicMock()
        mock_pydreo.auto_reconnect = True

        with patch("custom_components.dreo.pydreo.PyDreo", return_value=mock_pydreo):
            result = asyncio.run(async_setup_entry(mock_hass, mock_entry))

        assert result is True
        platforms = mock_entry.runtime_data.platforms
        assert Platform.HUMIDIFIER in platforms
        assert Platform.FAN in platforms
        assert Platform.SENSOR in platforms
        assert Platform.SWITCH in platforms
        assert Platform.NUMBER in platforms

    def test_successful_setup_with_chef_maker(self):
        """Test successful setup with a CHEF_MAKER device."""
        from custom_components.dreo import async_setup_entry
        from custom_components.dreo.pydreo.constant import DreoDeviceType
        from homeassistant.const import Platform

        mock_hass = MagicMock()
        mock_hass.data = {}
        mock_hass.async_add_executor_job = AsyncMock(side_effect=[True, True])
        mock_hass.config_entries = MagicMock()
        mock_hass.config_entries.async_forward_entry_setups = AsyncMock()

        mock_entry = MagicMock()
        mock_entry.data = {"username": "test@example.com", "password": "password"}
        mock_entry.options = {}
        mock_entry.add_update_listener = MagicMock(return_value=MagicMock())
        mock_entry.async_on_unload = MagicMock()

        mock_device = MagicMock()
        mock_device.type = DreoDeviceType.CHEF_MAKER

        mock_pydreo = MagicMock()
        mock_pydreo.devices = [mock_device]
        mock_pydreo.start_transport = MagicMock()
        mock_pydreo.auto_reconnect = True

        with patch("custom_components.dreo.pydreo.PyDreo", return_value=mock_pydreo):
            result = asyncio.run(async_setup_entry(mock_hass, mock_entry))

        assert result is True
        platforms = mock_entry.runtime_data.platforms
        assert Platform.SENSOR in platforms
        assert Platform.SWITCH in platforms
        assert Platform.NUMBER in platforms
        # Should NOT have FAN or CLIMATE
        assert Platform.FAN not in platforms
        assert Platform.CLIMATE not in platforms

    def test_successful_setup_with_evaporative_cooler(self):
        """Test successful setup with an EVAPORATIVE_COOLER device."""
        from custom_components.dreo import async_setup_entry
        from custom_components.dreo.pydreo.constant import DreoDeviceType
        from homeassistant.const import Platform

        mock_hass = MagicMock()
        mock_hass.data = {}
        mock_hass.async_add_executor_job = AsyncMock(side_effect=[True, True])
        mock_hass.config_entries = MagicMock()
        mock_hass.config_entries.async_forward_entry_setups = AsyncMock()

        mock_entry = MagicMock()
        mock_entry.data = {"username": "test@example.com", "password": "password"}
        mock_entry.options = {}
        mock_entry.add_update_listener = MagicMock(return_value=MagicMock())
        mock_entry.async_on_unload = MagicMock()

        mock_device = MagicMock()
        mock_device.type = DreoDeviceType.EVAPORATIVE_COOLER

        mock_pydreo = MagicMock()
        mock_pydreo.devices = [mock_device]
        mock_pydreo.start_transport = MagicMock()
        mock_pydreo.auto_reconnect = True

        with patch("custom_components.dreo.pydreo.PyDreo", return_value=mock_pydreo):
            result = asyncio.run(async_setup_entry(mock_hass, mock_entry))

        assert result is True
        platforms = mock_entry.runtime_data.platforms
        assert Platform.FAN in platforms
        assert Platform.SENSOR in platforms
        assert Platform.SWITCH in platforms
        assert Platform.NUMBER in platforms

    def test_auto_reconnect_default_true(self):
        """Test that auto_reconnect defaults to True when not specified in options."""
        from custom_components.dreo import async_setup_entry
        from custom_components.dreo.pydreo.constant import DreoDeviceType

        mock_hass = MagicMock()
        mock_hass.data = {}
        mock_hass.async_add_executor_job = AsyncMock(side_effect=[True, True])
        mock_hass.config_entries = MagicMock()
        mock_hass.config_entries.async_forward_entry_setups = AsyncMock()

        mock_entry = MagicMock()
        mock_entry.data = {"username": "test@example.com", "password": "password"}
        mock_entry.options = {}  # No auto_reconnect specified
        mock_entry.add_update_listener = MagicMock(return_value=MagicMock())
        mock_entry.async_on_unload = MagicMock()

        mock_device = MagicMock()
        mock_device.type = DreoDeviceType.TOWER_FAN

        mock_pydreo = MagicMock()
        mock_pydreo.devices = [mock_device]
        mock_pydreo.start_transport = MagicMock()

        with patch("custom_components.dreo.pydreo.PyDreo", return_value=mock_pydreo):
            result = asyncio.run(async_setup_entry(mock_hass, mock_entry))

        assert result is True
        assert mock_pydreo.auto_reconnect is True

    def test_auto_reconnect_from_options(self):
        """Test that auto_reconnect is set from options when specified."""
        from custom_components.dreo import async_setup_entry
        from custom_components.dreo.pydreo.constant import DreoDeviceType

        mock_hass = MagicMock()
        mock_hass.data = {}
        mock_hass.async_add_executor_job = AsyncMock(side_effect=[True, True])
        mock_hass.config_entries = MagicMock()
        mock_hass.config_entries.async_forward_entry_setups = AsyncMock()

        mock_entry = MagicMock()
        mock_entry.data = {"username": "test@example.com", "password": "password"}
        mock_entry.options = {"auto_reconnect": False}  # Explicitly set to False
        mock_entry.add_update_listener = MagicMock(return_value=MagicMock())
        mock_entry.async_on_unload = MagicMock()

        mock_device = MagicMock()
        mock_device.type = DreoDeviceType.TOWER_FAN

        mock_pydreo = MagicMock()
        mock_pydreo.devices = [mock_device]
        mock_pydreo.start_transport = MagicMock()

        with patch("custom_components.dreo.pydreo.PyDreo", return_value=mock_pydreo):
            result = asyncio.run(async_setup_entry(mock_hass, mock_entry))

        assert result is True
        assert mock_pydreo.auto_reconnect is False

    @pytest.mark.parametrize("unload_ok", [True, False])
    def test_unload_entry(self, unload_ok):
        """Stop the transport in the executor after a successful platform unload."""
        from custom_components.dreo import async_unload_entry
        from homeassistant.const import Platform

        event_loop_thread = threading.get_ident()

        def stop_transport():
            assert threading.get_ident() != event_loop_thread

        mock_hass = MagicMock()
        mock_pydreo = MagicMock()
        mock_pydreo.stop_transport = MagicMock(side_effect=stop_transport)
        mock_hass.async_add_executor_job = AsyncMock(side_effect=asyncio.to_thread)
        platforms = {Platform.FAN, Platform.SENSOR}
        from custom_components.dreo.entry_data import DreoEntryData

        mock_entry = MagicMock()
        mock_entry.entry_id = "test-entry"
        mock_entry.runtime_data = DreoEntryData(mock_pydreo, [], platforms)
        mock_hass.data = {"dreo": {"test-entry": mock_entry}}
        mock_hass.config_entries.async_unload_platforms = AsyncMock(return_value=unload_ok)

        assert asyncio.run(async_unload_entry(mock_hass, mock_entry)) is unload_ok
        mock_hass.config_entries.async_unload_platforms.assert_awaited_once_with(mock_entry, platforms)
        if unload_ok:
            mock_hass.async_add_executor_job.assert_awaited_once_with(mock_pydreo.stop_transport)
            mock_pydreo.stop_transport.assert_called_once_with()
            assert "dreo" not in mock_hass.data
        else:
            mock_hass.async_add_executor_job.assert_not_called()
            mock_pydreo.stop_transport.assert_not_called()
            assert mock_hass.data["dreo"]["test-entry"] is mock_entry

    def test_ha_call_later_scheduler_does_not_shadow_callback_decorator(self):
        """HA schedule_call_later must not name-shadow @callback; work must run via executor."""
        from custom_components.dreo import _install_ha_call_later_scheduler

        mock_hass = MagicMock()
        # call_soon_threadsafe runs the scheduled function immediately (same thread).
        mock_hass.loop.call_soon_threadsafe = lambda fn, *args: fn(*args)
        mock_hass.async_add_executor_job = MagicMock()

        installed_scheduler = {}

        mock_pydreo = MagicMock()

        def capture_scheduler(fn):
            installed_scheduler["fn"] = fn

        mock_pydreo.set_schedule_call_later = capture_scheduler

        mock_entry = MagicMock()
        mock_entry.async_on_unload = MagicMock()

        timer_callbacks = []

        def fake_async_call_later(_hass, delay, action):
            timer_callbacks.append((delay, action))
            cancel_handle = MagicMock(name="cancel_handle")
            return cancel_handle

        work = MagicMock(name="work")

        with patch("homeassistant.helpers.event.async_call_later", side_effect=fake_async_call_later):
            _install_ha_call_later_scheduler(mock_hass, mock_pydreo, mock_entry)

            assert "fn" in installed_scheduler
            schedule_call_later = installed_scheduler["fn"]

            # Must not raise TypeError from treating `work` as the @callback decorator.
            cancel = schedule_call_later(1.5, work)
            assert callable(cancel)
            assert len(timer_callbacks) == 1
            assert timer_callbacks[0][0] == 1.5

            # Fire the HA timer callback; work should land in the executor, not run inline.
            timer_callbacks[0][1](None)
            mock_hass.async_add_executor_job.assert_called_once_with(work)

            cancel()
            mock_entry.async_on_unload.assert_called_once()

    def test_ha_scheduler_install_failure_is_logged_and_setup_continues(self):
        """Scheduler install failures must warn and not block setup (Timer fallback)."""
        from custom_components.dreo import async_setup_entry
        from custom_components.dreo.pydreo.constant import DreoDeviceType
        from homeassistant.const import Platform

        mock_hass = MagicMock()
        mock_hass.data = {}
        mock_hass.async_add_executor_job = AsyncMock(side_effect=[True, True])
        mock_hass.config_entries = MagicMock()
        mock_hass.config_entries.async_forward_entry_setups = AsyncMock()

        mock_entry = MagicMock()
        mock_entry.data = {"username": "test@example.com", "password": "password"}
        mock_entry.options = {}
        mock_entry.add_update_listener = MagicMock(return_value=MagicMock())
        mock_entry.async_on_unload = MagicMock()

        mock_device = MagicMock()
        mock_device.type = DreoDeviceType.TOWER_FAN

        mock_pydreo = MagicMock()
        mock_pydreo.devices = [mock_device]
        mock_pydreo.start_transport = MagicMock()
        mock_pydreo.auto_reconnect = True

        with (
            patch("custom_components.dreo.pydreo.PyDreo", return_value=mock_pydreo),
            patch(
                "custom_components.dreo._install_ha_call_later_scheduler",
                side_effect=RuntimeError("boom"),
            ),
            patch("custom_components.dreo._LOGGER") as mock_logger,
        ):
            result = asyncio.run(async_setup_entry(mock_hass, mock_entry))

        assert result is True
        assert Platform.FAN in mock_entry.runtime_data.platforms
        warning_msgs = " ".join(str(c) for c in mock_logger.warning.call_args_list)
        assert "failed to install HA call_later scheduler" in warning_msgs
        assert "threading.Timer fallback" in warning_msgs

    def test_remove_config_entry_device(self):
        """Test async_remove_config_entry_device always returns True."""
        from custom_components.dreo import async_remove_config_entry_device

        mock_hass = MagicMock()
        mock_entry = MagicMock()
        mock_device = MagicMock()

        result = asyncio.run(async_remove_config_entry_device(mock_hass, mock_entry, mock_device))

        assert result is True
