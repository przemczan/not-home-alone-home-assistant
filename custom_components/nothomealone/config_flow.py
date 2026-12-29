"""The forms: connecting, a new token, another address, the home place (docs/connecting.md)."""

import logging
from collections.abc import Mapping
from typing import Any

import probatio
from homeassistant.config_entries import (
    ConfigEntry,
    ConfigEntryState,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlowWithReload,
)
from homeassistant.const import CONF_ADDRESS, CONF_TOKEN
from homeassistant.core import callback
from homeassistant.data_entry_flow import AbortFlow
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from .const import CONF_HOME_PLACE, DOMAIN, NAME, OLDEST_SERVER_VERSION_WITH_PLACES
from .coordinator import NotHomeAloneConfigEntry
from .messages import ADDRESS_NOT_VALID, SOMETHING_WENT_WRONG, TOKEN_REFUSED, message_for
from .server.address import tidy_address
from .server.connection_check import check_connection
from .server.errors import PermissionMissingError, ServerError
from .server.models import ThisConnection
from .server.places import Places

_LOGGER = logging.getLogger(__name__)

ANOTHER_FAMILY = "another_family"

# What the form sends when no place is home, as it can't send None. No place has it as its id.
NO_PLACE = "no_place"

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

    @staticmethod
    @callback
    def async_get_options_flow(_entry: ConfigEntry) -> HomePlaceFlow:
        """Give the form of the options."""
        return HomePlaceFlow()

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


class HomePlaceFlow(OptionsFlowWithReload):
    """Asks which of the family's places is Home Assistant's own home."""

    config_entry: NotHomeAloneConfigEntry

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Offer the ticked places by their names, and save the id of the one that is picked."""
        if user_input is not None:
            picked = user_input[CONF_HOME_PLACE]
            return self.async_create_entry(
                data={CONF_HOME_PLACE: None if picked == NO_PLACE else picked}
            )
        places = await self._async_read_places()
        return self.async_show_form(
            step_id="init",
            data_schema=self.add_suggested_values_to_schema(
                _home_place_form(places), {CONF_HOME_PLACE: self._suggested(places)}
            ),
        )

    async def _async_read_places(self) -> Places:
        """Read the ticked places, or end the form with why there is nothing to pick from."""
        if self.config_entry.state is not ConfigEntryState.LOADED:
            raise AbortFlow("places_not_read")
        try:
            places = await self.config_entry.runtime_data.api.places()
        except PermissionMissingError as error:
            raise AbortFlow("may_not_know_places") from error
        except ServerError as error:
            _LOGGER.warning("The places to pick home from can't be read: %s", error)
            raise AbortFlow("places_not_read") from error
        if places.server_too_old:
            raise AbortFlow("server_without_places", {"oldest": OLDEST_SERVER_VERSION_WITH_PLACES})
        if not places.names:
            raise AbortFlow("no_place_ticked")
        return places

    def _suggested(self, places: Places) -> str | None:
        """Suggest what was picked, or the only place there is. A name says nothing."""
        options = self.config_entry.options
        if CONF_HOME_PLACE in options:
            picked: str | None = options[CONF_HOME_PLACE]
            if picked is None:
                return NO_PLACE
            if picked in places.names:
                return picked
        return next(iter(places.names)) if len(places.names) == 1 else None


def _home_place_form(places: Places) -> probatio.Schema:
    choices = [SelectOptionDict(value=id_, label=name) for id_, name in places.names.items()]
    # Its text comes from the translations.
    choices.append(SelectOptionDict(value=NO_PLACE, label=NO_PLACE))
    return probatio.Schema(
        {
            probatio.Required(CONF_HOME_PLACE): SelectSelector(
                SelectSelectorConfig(options=choices, translation_key="home_place")
            )
        }
    )
