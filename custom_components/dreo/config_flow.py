"""Config (and Options) flow for Dreo integration."""

import logging
from typing import Any, Dict
from collections import OrderedDict
from functools import partial
import voluptuous as vol
from homeassistant.helpers import selector

from .haimports import *
from .const import DOMAIN, CONF_AUTO_RECONNECT
from .pydreo import LoginRejected, PyDreo

_LOGGER = logging.getLogger(__name__)

CONF_REGION_AUTO = "auto"
REGION_OPTIONS = [
    {"value": CONF_REGION_AUTO, "label": "Auto-detect"},
    {"value": "NA", "label": "North America"},
    {"value": "EU", "label": "Europe"},
]

OPTIONS_SCHEMA = vol.Schema({vol.Required(CONF_AUTO_RECONNECT): bool})
REAUTH_SCHEMA = vol.Schema({
    vol.Required(CONF_PASSWORD): selector.TextSelector(
        selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD)
    ),
})


class OptionsFlowHandler(OptionsFlow):
    """Handles options flow for the component.

    Note: This class follows Home Assistant 2025.12 best practices:
    - Does not explicitly set self.config_entry (provided by parent class)
    - Access config_entry via self.config_entry property
    - No constructor arguments needed
    """

    async def async_step_init(self, user_input: Dict[str, Any] | None = None) -> ConfigFlowResult:
        """Manage the options for the custom component."""

        _LOGGER.debug("async_step_init: Options Flow Step Init")
        if user_input is not None:
            _LOGGER.debug("async_step_init: UserInput is not none")
            return self.async_create_entry(data=user_input)

        return self.async_show_form(
            step_id="init",
            data_schema=self.add_suggested_values_to_schema(OPTIONS_SCHEMA, self.config_entry.options),
        )


class DreoFlowHandler(config_entries.ConfigFlow, domain=DOMAIN):
    """Dreo Custom config flow."""

    # The schema version of the entries that it creates
    # Home Assistant will call your migrate method if the version changes
    VERSION = 1

    def __init__(self) -> None:
        """Instantiate config flow."""
        self._username = None
        self._password = None
        self.data_schema = OrderedDict()
        self.data_schema[vol.Required(CONF_USERNAME)] = str
        self.data_schema[vol.Required(CONF_PASSWORD)] = str
        self.data_schema[vol.Optional(CONF_REGION, default=CONF_REGION_AUTO)] = selector.SelectSelector(
            selector.SelectSelectorConfig(
                options=REGION_OPTIONS,
                mode=selector.SelectSelectorMode.DROPDOWN,
            )
        )

    @callback
    def _show_form(self, errors=None):
        """Show form to the user."""
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(self.data_schema),
            errors=errors if errors else {},
        )

    async def async_step_user(self, user_input=None):
        """Handle a flow start."""
        if not user_input:
            return self._show_form()

        self._username = user_input[CONF_USERNAME].strip()
        self._password = user_input[CONF_PASSWORD]
        if any(
            (entry.data.get(CONF_USERNAME) or "").strip().casefold()
            == self._username.casefold()
            for entry in self._async_current_entries()
        ):
            return self.async_abort(reason="already_configured")

        region = user_input.get(CONF_REGION, CONF_REGION_AUTO)
        errors = await self._async_validate_login(self._username, self._password, region)
        if errors:
            return self._show_form(errors=errors)

        await self.async_set_unique_id(self._username.casefold())
        self._abort_if_unique_id_configured()

        return self.async_create_entry(
            title=self._username,
            data={CONF_USERNAME: self._username, CONF_PASSWORD: self._password, CONF_REGION: region},
        )

    async def async_step_reauth(self, entry_data: dict[str, Any]) -> ConfigFlowResult:
        """Prompt for a new password for the existing account."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input=None) -> ConfigFlowResult:
        """Validate the replacement password and reload the existing entry."""
        errors = {}
        if user_input is not None:
            entry = self._get_reauth_entry()
            password = user_input[CONF_PASSWORD]
            errors = await self._async_validate_login(
                entry.data.get(CONF_USERNAME), password, entry.data.get(CONF_REGION)
            )
            if not errors:
                return self.async_update_reload_and_abort(entry, data_updates={CONF_PASSWORD: password})

        return self.async_show_form(step_id="reauth_confirm", data_schema=REAUTH_SCHEMA, errors=errors)

    async def _async_validate_login(self, username, password, region) -> dict[str, str]:
        """Distinguish rejected credentials from other login failures."""
        normalized_region = None if region == CONF_REGION_AUTO else region
        manager = PyDreo(username, password, region=normalized_region)
        try:
            if await self.hass.async_add_executor_job(partial(manager.login, raise_on_rejection=True)):
                return {}
        except LoginRejected:
            return {"base": "invalid_auth"}
        return {"base": "cannot_connect"}

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlowHandler:
        """Get the options flow for this handler.

        Note: Following Home Assistant 2025.12 pattern:
        - Returns OptionsFlowHandler() without passing config_entry
        - config_entry is automatically provided by Home Assistant
        """
        return OptionsFlowHandler()
