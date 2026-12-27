"""The forms: connecting a family, a new token and another address (docs/connecting.md)."""

import logging
from collections.abc import Mapping
from typing import Any

import probatio
from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_ADDRESS, CONF_TOKEN
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from .const import DOMAIN, NAME
from .messages import ADDRESS_NOT_VALID, SOMETHING_WENT_WRONG, TOKEN_REFUSED, message_for
from .server.address import tidy_address
from .server.connection_check import check_connection
from .server.errors import ServerError
from .server.models import ThisConnection

_LOGGER = logging.getLogger(__name__)

ANOTHER_FAMILY = "another_family"

_ADDRESS = TextSelector(TextSelectorConfig(type=TextSelectorType.URL, autocomplete="url"))
_TOKEN = TextSelector(
    TextSelectorConfig(type=TextSelectorType.PASSWORD, autocomplete="current-password")
)
_CONNECT_FORM = probatio.Schema(
    {probatio.Required(CONF_ADDRESS): _ADDRESS, probatio.Required(CONF_TOKEN): _TOKEN}
)
_NEW_TOKEN_FORM = probatio.Schema({probatio.Required(CONF_TOKEN): _TOKEN})
_ANOTHER_ADDRESS_FORM = probatio.Schema(
    {probatio.Required(CONF_ADDRESS): _ADDRESS, probatio.Optional(CONF_TOKEN): _TOKEN}
)

# The field each message is about, when the form has it.
_FIELD_OF_MESSAGE = {
    ADDRESS_NOT_VALID: CONF_ADDRESS,
    TOKEN_REFUSED: CONF_TOKEN,
    ANOTHER_FAMILY: CONF_TOKEN,
}


class NotHomeAloneConfigFlow(ConfigFlow, domain=DOMAIN):
    """Asks for the address and the token, and saves them only once everything worked."""

    VERSION = 1

    def __init__(self) -> None:
        """Start with no message."""
        self._message: str | None = None
        self._placeholders = {
            "address_example": "https://home.example.org",
            "insecure_scheme": "http://",
        }

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Connect a family."""
        if user_input is not None:
            checked = await self._async_check(user_input[CONF_ADDRESS], user_input[CONF_TOKEN])
            if checked is not None:
                connection, data = checked
                await self.async_set_unique_id(connection.family_id)
                self._abort_if_unique_id_configured()
                return self.async_create_entry(title=connection.family_name or NAME, data=data)
        return self._show("user", _CONNECT_FORM, user_input)

    async def async_step_reauth(self, _entry_data: Mapping[str, Any]) -> ConfigFlowResult:
        """Ask for a new token, as the one there is was refused."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Take a new token, and keep everything else."""
        entry = self._get_reauth_entry()
        if user_input is not None:
            data = await self._async_check_same_family(
                entry, entry.data[CONF_ADDRESS], user_input[CONF_TOKEN]
            )
            if data is not None:
                return self.async_update_reload_and_abort(entry, data=data)
        self._placeholders["family"] = entry.title
        return self._show("reauth_confirm", _NEW_TOKEN_FORM, user_input)

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Take another address, and another token when one is given."""
        entry = self._get_reconfigure_entry()
        if user_input is not None:
            data = await self._async_check_same_family(
                entry,
                user_input[CONF_ADDRESS],
                user_input.get(CONF_TOKEN) or entry.data[CONF_TOKEN],
            )
            if data is not None:
                return self.async_update_reload_and_abort(entry, data=data)
        self._placeholders["family"] = entry.title
        return self._show(
            "reconfigure",
            _ANOTHER_ADDRESS_FORM,
            user_input or {CONF_ADDRESS: entry.data[CONF_ADDRESS]},
        )

    async def _async_check_same_family(
        self, entry: ConfigEntry, address: str, token: str
    ) -> dict[str, str] | None:
        """Check an address and a token for a family that is connected already."""
        checked = await self._async_check(address, token)
        if checked is None:
            return None
        connection, data = checked
        if connection.family_id != entry.unique_id:
            self._message = ANOTHER_FAMILY
            return None
        return data

    async def _async_check(
        self, typed_address: str, typed_token: str
    ) -> tuple[ThisConnection, dict[str, str]] | None:
        """Try an address and a token. Gives what to save, or None with the message set."""
        self._message = None
        address, token = typed_address, typed_token.strip()
        try:
            address = tidy_address(typed_address)
            connection = await check_connection(async_get_clientsession(self.hass), address, token)
        except ServerError as error:
            message = message_for(error, address)
            if message.key == SOMETHING_WENT_WRONG:
                _LOGGER.exception("Checking the connection failed")
        except Exception:
            _LOGGER.exception("Checking the connection failed")
            message = message_for(RuntimeError(), address)
        else:
            return connection, {CONF_ADDRESS: address, CONF_TOKEN: token}
        self._message = message.key
        self._placeholders |= message.placeholders
        return None

    def _show(
        self, step_id: str, form: probatio.Schema, typed: Mapping[str, Any] | None
    ) -> ConfigFlowResult:
        """Show a form with what was typed, and any message at the field it is about."""
        errors = {}
        if self._message is not None:
            field = _FIELD_OF_MESSAGE.get(self._message)
            errors[field if field is not None and field in form.schema else "base"] = self._message
        return self.async_show_form(
            step_id=step_id,
            data_schema=self.add_suggested_values_to_schema(form, typed),
            errors=errors,
            description_placeholders=self._placeholders,
        )
