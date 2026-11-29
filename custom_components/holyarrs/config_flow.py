"""Config, reauth and options flows for HolyArrs."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.const import CONF_API_KEY, CONF_URL, CONF_VERIFY_SSL
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)
import voluptuous as vol
from yarl import URL

from .api import (
    HolyArrsAuthError,
    HolyArrsClient,
    HolyArrsError,
    normalize_url,
)
from .const import (
    CONF_QUEUE_INTERVAL,
    CONF_UPCOMING_DAYS,
    DEFAULT_QUEUE_INTERVAL,
    DEFAULT_UPCOMING_DAYS,
    DOMAIN,
    LOGGER,
)
from .coordinator import HolyArrsConfigEntry

USER_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_URL): TextSelector(TextSelectorConfig(type=TextSelectorType.URL)),
        vol.Required(CONF_API_KEY): TextSelector(
            TextSelectorConfig(type=TextSelectorType.PASSWORD)
        ),
        vol.Required(CONF_VERIFY_SSL, default=True): bool,
    }
)

REAUTH_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_API_KEY): TextSelector(
            TextSelectorConfig(type=TextSelectorType.PASSWORD)
        ),
    }
)


async def _validate(hass: HomeAssistant, url: str, api_key: str, verify_ssl: bool) -> str | None:
    """Try the key against /auth/me; return an error key or None."""
    session = async_get_clientsession(hass, verify_ssl=verify_ssl)
    client = HolyArrsClient(session, url, api_key)
    try:
        await client.get_me()
    except HolyArrsAuthError:
        return "invalid_auth"
    except HolyArrsError:
        return "cannot_connect"
    except Exception:  # noqa: BLE001
        LOGGER.exception("Unexpected error checking HolyArrs")
        return "unknown"
    return None


class HolyArrsConfigFlow(ConfigFlow, domain=DOMAIN):
    """Set up a HolyArrs server."""

    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Ask for the address and API key."""
        errors: dict[str, str] = {}
        if user_input is not None:
            try:
                url = normalize_url(user_input[CONF_URL])
            except ValueError:
                errors[CONF_URL] = "invalid_url"
            else:
                await self.async_set_unique_id(url.lower())
                self._abort_if_unique_id_configured()
                error = await _validate(
                    self.hass, url, user_input[CONF_API_KEY], user_input[CONF_VERIFY_SSL]
                )
                if error is None:
                    return self.async_create_entry(
                        title=URL(url).host or "HolyArrs",
                        data={
                            CONF_URL: url,
                            CONF_API_KEY: user_input[CONF_API_KEY],
                            CONF_VERIFY_SSL: user_input[CONF_VERIFY_SSL],
                        },
                    )
                errors["base"] = error

        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(USER_SCHEMA, user_input),
            description_placeholders={
                "example_url": "http://192.168.1.10:6262",
                "example_url_base": "https://example.com/holyarrs",
            },
            errors=errors,
        )

    async def async_step_reauth(self, entry_data: Mapping[str, Any]) -> ConfigFlowResult:
        """The stored key was refused."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for a new API key."""
        entry = self._get_reauth_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            error = await _validate(
                self.hass,
                entry.data[CONF_URL],
                user_input[CONF_API_KEY],
                entry.data[CONF_VERIFY_SSL],
            )
            if error is None:
                return self.async_update_reload_and_abort(
                    entry, data_updates={CONF_API_KEY: user_input[CONF_API_KEY]}
                )
            errors["base"] = error

        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=REAUTH_SCHEMA,
            description_placeholders={"url": entry.data[CONF_URL]},
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: HolyArrsConfigEntry) -> OptionsFlow:
        """Return the options flow."""
        return HolyArrsOptionsFlow()


class HolyArrsOptionsFlow(OptionsFlow):
    """Polling interval and days ahead."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Show the options."""
        if user_input is not None:
            return self.async_create_entry(
                data={
                    CONF_QUEUE_INTERVAL: int(user_input[CONF_QUEUE_INTERVAL]),
                    CONF_UPCOMING_DAYS: int(user_input[CONF_UPCOMING_DAYS]),
                }
            )

        options = self.config_entry.options
        schema = vol.Schema(
            {
                vol.Required(
                    CONF_QUEUE_INTERVAL,
                    default=options.get(CONF_QUEUE_INTERVAL, DEFAULT_QUEUE_INTERVAL),
                ): NumberSelector(
                    NumberSelectorConfig(
                        min=10,
                        max=3600,
                        step=1,
                        unit_of_measurement="s",
                        mode=NumberSelectorMode.BOX,
                    )
                ),
                vol.Required(
                    CONF_UPCOMING_DAYS,
                    default=options.get(CONF_UPCOMING_DAYS, DEFAULT_UPCOMING_DAYS),
                ): NumberSelector(
                    NumberSelectorConfig(
                        min=1,
                        max=60,
                        step=1,
                        unit_of_measurement="d",
                        mode=NumberSelectorMode.BOX,
                    )
                ),
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema)
