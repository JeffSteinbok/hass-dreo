"""Tests for the Dreo config flow."""

import asyncio
import pytest
from unittest.mock import MagicMock, AsyncMock, patch
from collections import OrderedDict

from custom_components.dreo.config_flow import DreoFlowHandler, OptionsFlowHandler, OPTIONS_SCHEMA


def mock_unique_id(flow):
    """Stub Home Assistant's config-entry uniqueness methods."""
    flow.async_set_unique_id = AsyncMock()
    flow._abort_if_unique_id_configured = MagicMock()


class TestDreoFlowHandler:
    """Tests for DreoFlowHandler."""

    def test_flow_handler_init(self):
        """Test that __init__ sets up data_schema with username and password."""
        flow = DreoFlowHandler()

        assert flow._username is None
        assert flow._password is None
        assert isinstance(flow.data_schema, OrderedDict)
        assert len(flow.data_schema) == 3

        # Check that username, password, and region fields are in the schema
        keys = list(flow.data_schema.keys())
        assert any("username" in str(key) for key in keys)
        assert any("password" in str(key) for key in keys)
        assert any("region" in str(key) for key in keys)

    def test_show_form_no_errors(self):
        """Test _show_form with no errors returns form with empty errors dict."""
        flow = DreoFlowHandler()
        flow.async_show_form = MagicMock(return_value="form_result")

        result = flow._show_form()

        assert result == "form_result"
        flow.async_show_form.assert_called_once()
        call_kwargs = flow.async_show_form.call_args[1]
        assert call_kwargs["step_id"] == "user"
        assert call_kwargs["errors"] == {}
        # Verify data_schema is present (type depends on voluptuous version)
        assert "data_schema" in call_kwargs

    def test_show_form_with_errors(self):
        """Test _show_form with errors passes them through."""
        flow = DreoFlowHandler()
        flow.async_show_form = MagicMock(return_value="form_result")

        errors = {"base": "invalid_auth"}
        result = flow._show_form(errors=errors)

        assert result == "form_result"
        flow.async_show_form.assert_called_once()
        call_kwargs = flow.async_show_form.call_args[1]
        assert call_kwargs["step_id"] == "user"
        assert call_kwargs["errors"] == errors

    def test_async_step_user_no_input(self):
        """Test async_step_user with no input shows form."""
        flow = DreoFlowHandler()
        flow._show_form = MagicMock(return_value="form_result")
        flow._async_current_entries = MagicMock(return_value=[])

        result = asyncio.run(flow.async_step_user(user_input=None))

        assert result == "form_result"
        flow._show_form.assert_called_once_with()

    def test_async_step_user_duplicate_account_aborts(self):
        """Do not allow the same account to be configured twice."""
        flow = DreoFlowHandler()
        flow._async_current_entries = MagicMock(return_value=[
            MagicMock(data={"username": " Test@Example.com "}),
        ])
        flow.async_abort = MagicMock(return_value="abort_result")

        result = asyncio.run(flow.async_step_user(user_input={
            "username": "test@example.com",
            "password": "password",
        }))

        assert result == "abort_result"
        flow.async_abort.assert_called_once_with(reason="already_configured")

    def test_async_step_user_login_success_trims_username(self):
        """Use the trimmed username for login, the entry title, and saved data."""
        flow = DreoFlowHandler()
        mock_unique_id(flow)
        flow._async_current_entries = MagicMock(return_value=[
            MagicMock(data={"username": "other@example.com"}),
        ])
        flow.async_create_entry = MagicMock(return_value="entry_result")

        mock_hass = MagicMock()
        mock_hass.async_add_executor_job = AsyncMock(side_effect=asyncio.to_thread)
        flow.hass = mock_hass

        password = " testpass123 "
        user_input = {"username": " \tTest@example.com\n ", "password": password}

        with patch("custom_components.dreo.config_flow.PyDreo") as mock_pydreo:
            mock_manager = MagicMock()
            mock_manager.login.return_value = True
            mock_pydreo.return_value = mock_manager

            result = asyncio.run(flow.async_step_user(user_input=user_input))

        assert result == "entry_result"
        assert flow._username == "Test@example.com"
        assert flow._password == password
        flow.async_set_unique_id.assert_awaited_once_with("test@example.com")
        flow._abort_if_unique_id_configured.assert_called_once_with()

        # Verify PyDreo was instantiated correctly
        mock_pydreo.assert_called_once_with("Test@example.com", password, region=None)

        # Verify login was called
        mock_manager.login.assert_called_once_with(raise_on_rejection=True)

        # Verify entry was created
        flow.async_create_entry.assert_called_once_with(
            title="Test@example.com",
            data={"username": "Test@example.com", "password": password, "region": "auto"},
        )

    def test_async_step_user_login_success_with_eu_region(self):
        """Test async_step_user stores and passes an explicit EU region."""
        flow = DreoFlowHandler()
        mock_unique_id(flow)
        flow._async_current_entries = MagicMock(return_value=[])
        flow.async_create_entry = MagicMock(return_value="entry_result")

        mock_hass = MagicMock()
        mock_hass.async_add_executor_job = AsyncMock(return_value=True)
        flow.hass = mock_hass

        user_input = {"username": "test@example.com", "password": "testpass123", "region": "EU"}

        with patch("custom_components.dreo.config_flow.PyDreo") as mock_pydreo:
            mock_manager = MagicMock()
            mock_pydreo.return_value = mock_manager

            result = asyncio.run(flow.async_step_user(user_input=user_input))

        assert result == "entry_result"
        mock_pydreo.assert_called_once_with("test@example.com", "testpass123", region="EU")
        flow.async_create_entry.assert_called_once_with(
            title="test@example.com",
            data={"username": "test@example.com", "password": "testpass123", "region": "EU"},
        )

    @pytest.mark.parametrize(("response", "error"), [
        (({"code": 100021}, 200), "invalid_auth"),
        ((None, 403), "cannot_connect"),
        ((None, 503), "cannot_connect"),
    ])
    def test_async_step_user_login_failure(self, response, error):
        """Report rejected credentials and connection errors separately."""
        flow = DreoFlowHandler()
        flow._async_current_entries = MagicMock(return_value=[])
        mock_unique_id(flow)
        flow._show_form = MagicMock(return_value="form_with_error")

        mock_hass = MagicMock()
        mock_hass.async_add_executor_job = AsyncMock(side_effect=asyncio.to_thread)
        flow.hass = mock_hass

        user_input = {"username": "test@example.com", "password": "wrongpassword"}

        with patch("custom_components.dreo.pydreo.PyDreo.call_dreo_api", return_value=response):
            result = asyncio.run(flow.async_step_user(user_input=user_input))

        assert result == "form_with_error"
        flow._show_form.assert_called_once_with(errors={"base": error})

    @pytest.mark.parametrize(("response", "error"), [
        (({"code": 100021}, 200), "invalid_auth"),
        ((None, 503), "cannot_connect"),
        (({"code": 0, "data": {"region": "EU", "access_token": "token"}}, 200), None),
    ])
    def test_reauth_updates_existing_entry_only_on_success(self, response, error):
        """Keep the original account and settings while replacing the password."""
        flow = DreoFlowHandler()
        flow.handler = "dreo"
        flow.flow_id = "flow-id"
        flow.context = {"source": "reauth", "entry_id": "entry-id"}
        flow.hass = MagicMock(async_add_executor_job=AsyncMock(side_effect=asyncio.to_thread))
        # Login fails before setup registers its reload listener.
        entry = MagicMock(entry_id="entry-id", update_listeners=())
        entry.data = {"username": "account@example.com", "password": "old password", "region": "EU"}
        flow.hass.config_entries.async_get_known_entry.return_value = entry

        form = asyncio.run(flow.async_step_reauth(entry.data))
        assert form["step_id"] == "reauth_confirm"
        assert {key.schema for key in form["data_schema"].schema} == {"password"}
        assert form["errors"] == {}

        with patch("custom_components.dreo.pydreo.PyDreo.call_dreo_api", return_value=response):
            result = asyncio.run(flow.async_step_reauth_confirm({"password": " new password "}))

        config_entries = flow.hass.config_entries
        config_entries.async_get_known_entry.assert_called_with("entry-id")
        if error:
            assert result["step_id"] == "reauth_confirm"
            assert result["errors"] == {"base": error}
            config_entries.async_update_entry.assert_not_called()
            config_entries.async_schedule_reload.assert_not_called()
        else:
            assert result["reason"] == "reauth_successful"
            config_entries.async_update_entry.assert_called_once()
            assert config_entries.async_update_entry.call_args.kwargs["entry"] is entry
            assert config_entries.async_update_entry.call_args.kwargs["data"] == {
                **entry.data, "password": " new password ",
            }
            config_entries.async_schedule_reload.assert_called_once_with("entry-id")

    def test_async_get_options_flow(self):
        """Test async_get_options_flow returns OptionsFlowHandler instance."""
        mock_config_entry = MagicMock()

        result = DreoFlowHandler.async_get_options_flow(mock_config_entry)

        assert isinstance(result, OptionsFlowHandler)


class TestOptionsFlowHandler:
    """Tests for OptionsFlowHandler."""

    def test_options_flow_no_input(self):
        """Test async_step_init with no input shows form with current options."""
        flow = OptionsFlowHandler()
        flow.async_show_form = MagicMock(return_value="form_result")
        flow.add_suggested_values_to_schema = MagicMock(return_value="schema_with_values")

        mock_config_entry = MagicMock()
        mock_config_entry.options = {"auto_reconnect": True}

        # Mock the config_entry property
        with patch.object(type(flow), "config_entry", new_callable=lambda: property(lambda self: mock_config_entry)):
            result = asyncio.run(flow.async_step_init(user_input=None))

        assert result == "form_result"
        flow.async_show_form.assert_called_once_with(step_id="init", data_schema="schema_with_values")
        flow.add_suggested_values_to_schema.assert_called_once_with(OPTIONS_SCHEMA, {"auto_reconnect": True})

    def test_options_flow_with_input(self):
        """Test async_step_init with input creates entry with provided data."""
        flow = OptionsFlowHandler()
        flow.async_create_entry = MagicMock(return_value="entry_result")

        mock_config_entry = MagicMock()
        mock_config_entry.options = {"auto_reconnect": True}

        # Mock the config_entry property
        with patch.object(type(flow), "config_entry", new_callable=lambda: property(lambda self: mock_config_entry)):
            user_input = {"auto_reconnect": False}
            result = asyncio.run(flow.async_step_init(user_input=user_input))

        assert result == "entry_result"
        flow.async_create_entry.assert_called_once_with(data={"auto_reconnect": False})

    def test_options_schema_structure(self):
        """Test that OPTIONS_SCHEMA has the correct structure."""
        # Verify OPTIONS_SCHEMA exists and has expected structure
        assert OPTIONS_SCHEMA is not None

        # Verify the schema contains auto_reconnect as a required boolean
        schema_dict = OPTIONS_SCHEMA.schema
        assert len(schema_dict) == 1

        # Check that auto_reconnect key exists and is required
        keys = list(schema_dict.keys())
        assert any("auto_reconnect" in str(key) for key in keys)

        # Check that it's a boolean type
        for key, value in schema_dict.items():
            if "auto_reconnect" in str(key):
                assert value is bool
