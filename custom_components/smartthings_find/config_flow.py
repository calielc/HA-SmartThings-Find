from typing import Any
import logging

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlowResult,
    OptionsFlowWithConfigEntry
)
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .auth import (
    PendingLogin,
    SmartThingsFindAuthError,
    async_finish_login,
    async_start_login,
)
from .const import (
    DOMAIN,
    CONF_JSESSIONID,
    CONF_UPDATE_INTERVAL,
    CONF_UPDATE_INTERVAL_DEFAULT,
    CONF_ACTIVE_MODE_SMARTTAGS,
    CONF_ACTIVE_MODE_SMARTTAGS_DEFAULT,
    CONF_ACTIVE_MODE_OTHERS,
    CONF_ACTIVE_MODE_OTHERS_DEFAULT
)

_LOGGER = logging.getLogger(__name__)


class SmartThingsFindConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for SmartThings Find."""

    VERSION = 1
    CONNECTION_CLASS = config_entries.CONN_CLASS_CLOUD_POLL

    reauth_entry: ConfigEntry | None = None

    def __init__(self) -> None:
        # Stashed across the oauth_code form's re-renders (e.g. on a bad
        # redirect URL) so the login link doesn't disappear on error.
        self._login_url: str | None = None
        self._pending: PendingLogin | None = None

    async def async_step_user(self, user_input=None):
        """Let the user choose how to log in."""
        return self.async_show_menu(
            step_id="user",
            menu_options=["oauth", "manual"],
        )

    async def async_step_oauth(self, user_input=None):
        """Begin sign-in by handing the user a Samsung Account login URL."""
        session = async_get_clientsession(self.hass)
        try:
            self._login_url, self._pending = await async_start_login(
                session, self.hass.config.country
            )
        except SmartThingsFindAuthError as err:
            _LOGGER.error("Could not start Samsung Account sign-in: %s", err)
            return self.async_show_form(
                step_id="oauth",
                data_schema=vol.Schema({}),
                errors={"base": "login_error"},
                description_placeholders={"error_msg": str(err)},
            )
        return await self.async_step_oauth_code()

    async def async_step_oauth_code(self, user_input=None):
        """Take the pasted ms-app:// callback and store the master credentials."""
        errors: dict[str, str] = {}
        error_msg = ""

        if user_input is not None and self._pending is not None:
            session = async_get_clientsession(self.hass)
            try:
                creds = await async_finish_login(
                    session, user_input["redirect_url"], self._pending
                )
            except SmartThingsFindAuthError as err:
                _LOGGER.error("Samsung Account sign-in failed: %s", err)
                errors["base"] = "auth_failed"
                error_msg = str(err)
            else:
                # Drop any cached cookie: it belongs to the previous session,
                # and may even belong to a different account if the user just
                # switched, so it must not be reused as-is.
                return await self._async_finish_login(
                    {**creds.to_entry_data(), CONF_JSESSIONID: None}
                )

        return self.async_show_form(
            step_id="oauth_code",
            data_schema=vol.Schema({
                vol.Required("redirect_url"): str
            }),
            description_placeholders={
                "login_url": self._login_url or "",
                "error_msg": error_msg,
            },
            errors=errors,
        )

    async def async_step_manual(self, user_input=None):
        """Prompt for a manually-pasted JSESSIONID."""
        errors = {}
        if user_input is not None:
            jsessionid = user_input.get(CONF_JSESSIONID)
            if not jsessionid:
                errors["base"] = "missing_jsessionid"
            else:
                return await self._async_finish_login({CONF_JSESSIONID: jsessionid})

        data_schema = vol.Schema({
            vol.Required(CONF_JSESSIONID): str
        })
        return self.async_show_form(
            step_id="manual",
            data_schema=data_schema,
            errors=errors
        )

    async def _async_finish_login(self, data: dict):
        """Create a new entry, or update the entry being reauthenticated/reconfigured."""
        if self.reauth_entry:
            return self.async_update_reload_and_abort(
                self.reauth_entry,
                data=data,
            )
        return self.async_create_entry(title="SmartThings Find", data=data)

    async def async_step_reauth(self, user_input=None):
        self.reauth_entry = self.hass.config_entries.async_get_entry(
            self.context["entry_id"]
        )
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input=None):
        return await self.async_step_user()

    async def async_step_reconfigure(self, user_input: dict[str, Any] | None = None):
        self.reauth_entry = self._get_reconfigure_entry()
        return await self.async_step_reauth_confirm()

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: config_entries.ConfigEntry,
    ) -> config_entries.OptionsFlow:
        """Create the options flow."""
        return SmartThingsFindOptionsFlowHandler(config_entry)


class SmartThingsFindOptionsFlowHandler(OptionsFlowWithConfigEntry):
    """Handle an options flow."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle options flow."""

        if user_input is not None:

            res = self.async_create_entry(title="", data=user_input)

            # Reload the integration entry to make sure the newly set options take effect
            self.hass.config_entries.async_schedule_reload(self.config_entry.entry_id)
            return res

        data_schema = vol.Schema(
            {
                vol.Optional(
                    CONF_UPDATE_INTERVAL,
                    default=self.options.get(
                        CONF_UPDATE_INTERVAL, CONF_UPDATE_INTERVAL_DEFAULT
                    ),
                ): vol.All(vol.Coerce(int), vol.Clamp(min=30)),
                vol.Optional(
                    CONF_ACTIVE_MODE_SMARTTAGS,
                    default=self.options.get(
                        CONF_ACTIVE_MODE_SMARTTAGS, CONF_ACTIVE_MODE_SMARTTAGS_DEFAULT
                    ),
                ): bool,
                vol.Optional(
                    CONF_ACTIVE_MODE_OTHERS,
                    default=self.options.get(
                        CONF_ACTIVE_MODE_OTHERS, CONF_ACTIVE_MODE_OTHERS_DEFAULT
                    ),
                ): bool,
            }
        )
        return self.async_show_form(step_id="init", data_schema=data_schema)
