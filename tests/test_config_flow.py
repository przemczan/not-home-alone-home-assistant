"""The forms: connecting, a new token and another address (docs/connecting.md)."""

import ssl
from collections.abc import Callable
from typing import Any
from unittest.mock import Mock, patch

import pytest
from aiohttp import ClientConnectorCertificateError, web
from homeassistant.config_entries import SOURCE_REAUTH, SOURCE_USER, ConfigFlowResult
from homeassistant.const import CONF_ADDRESS, CONF_TOKEN
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant.common import MockConfigEntry

from custom_components.nothomealone.const import DOMAIN, OLDEST_SERVER_VERSION

from .fake_server import FAMILY_ID, TOKEN, FakeServer, problem
from .helpers import eventually

THIS_CONNECTION = "/api/v1/integrations/this-connection"
NEW_TOKEN = "nha_the_next_token"


async def connect(hass: HomeAssistant, address: str, token: str = TOKEN) -> ConfigFlowResult:
    """Fill the form in, as someone who adds NotHomeAlone."""
    form = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert form["type"] is FlowResultType.FORM
    assert not form["errors"]
    return await send(hass, form, {CONF_ADDRESS: address, CONF_TOKEN: token})


async def send(hass: HomeAssistant, form: Any, typed: dict[str, str]) -> ConfigFlowResult:
    """Send a form that is open."""
    result = await hass.config_entries.flow.async_configure(form["flow_id"], typed)
    await hass.async_block_till_done()
    return result


async def test_connects_a_family(hass: HomeAssistant, server: FakeServer) -> None:
    """The address is tidied, and the family gives the name."""
    result = await connect(hass, f"  {server.address}/calendar/ ", f" {TOKEN} ")

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "The Kowalskis"
    assert result["data"] == {CONF_ADDRESS: server.address, CONF_TOKEN: TOKEN}
    assert result["result"].unique_id == FAMILY_ID
    # The check's own socket, before the one that stays.
    assert server.subscriptions[0] == {"type": "subscribe", "events": []}


async def test_a_family_without_a_name(hass: HomeAssistant, server: FakeServer) -> None:
    """It is called after the app."""
    server.family_name = None

    assert (await connect(hass, server.address))["title"] == "NotHomeAlone"


async def test_the_token_never_goes_to_another_server(
    hass: HomeAssistant, server: FakeServer
) -> None:
    """What answers first has to be a NotHomeAlone server."""
    server.answers_instead["/api/meta"] = web.Response(text="<h1>A router</h1>")

    result = await connect(hass, server.address)

    assert result["errors"] == {"base": "no_nothomealone_server"}
    assert not server.requests_with_token
    assert server.requests.keys() == {"/api/meta"}


def _nothing_wrong(_server: FakeServer) -> None: ...


def _redirect(server: FakeServer) -> None:
    server.answers_instead["/api/meta"] = web.Response(
        status=302, headers={"Location": "https://example.org"}
    )


def _older_server(server: FakeServer) -> None:
    server.release = "1.28.0"
    server.answers_instead[THIS_CONNECTION] = problem(404, "not-found")


def _starting_behind_a_proxy(server: FakeServer) -> None:
    server.answers_instead["/api/meta"] = web.Response(status=502, text="Bad Gateway")


def _too_many_requests(server: FakeServer) -> None:
    server.answers_instead[THIS_CONNECTION] = problem(429, "rate-limited", {"Retry-After": "61"})


def _no_sockets(server: FakeServer) -> None:
    server.sockets_get_through = False


def _broken_answer(server: FakeServer) -> None:
    server.answers_instead[THIS_CONNECTION] = web.json_response({"familyId": 7})


@pytest.mark.parametrize(
    ("go_wrong", "token", "field", "message", "placeholders"),
    [
        (_nothing_wrong, "not the token", "token", "token_refused", {}),
        (_nothing_wrong, "zażółć", "token", "token_refused", {}),
        (_redirect, TOKEN, "base", "no_nothomealone_server", {}),
        (
            _older_server,
            TOKEN,
            "base",
            "server_too_old",
            {"release": "1.28.0", "oldest": OLDEST_SERVER_VERSION},
        ),
        (_starting_behind_a_proxy, TOKEN, "base", "cannot_reach_server", {}),
        (_too_many_requests, TOKEN, "base", "too_many_requests", {"minutes": "2"}),
        (_no_sockets, TOKEN, "base", "live_events_blocked", {}),
        (_broken_answer, TOKEN, "base", "something_went_wrong", {}),
    ],
)
async def test_says_what_is_wrong_and_goes_on(
    hass: HomeAssistant,
    server: FakeServer,
    go_wrong: Callable[[FakeServer], None],
    token: str,
    field: str,
    message: str,
    placeholders: dict[str, str],
) -> None:
    """Each has its own message, and the form works once it is put right."""
    go_wrong(server)

    result = await connect(hass, server.address, token)

    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {field: message}
    assert placeholders.items() <= (result["description_placeholders"] or {}).items()
    assert not hass.config_entries.async_entries(DOMAIN)

    server.answers_instead.clear()
    server.sockets_get_through = True
    result = await send(hass, result, {CONF_ADDRESS: server.address, CONF_TOKEN: TOKEN})
    assert result["type"] is FlowResultType.CREATE_ENTRY


async def test_an_address_nothing_answers_at(hass: HomeAssistant, server: FakeServer) -> None:
    """The message names the address that was tried."""
    await server.stop()

    result = await connect(hass, server.address)

    assert result["errors"] == {"base": "cannot_reach_server"}
    assert (result["description_placeholders"] or {})["address"] == server.address


async def test_not_an_address(hass: HomeAssistant) -> None:
    """Nothing is asked anywhere."""
    result = await connect(hass, "http://")

    assert result["errors"] == {"address": "address_not_valid"}


async def test_a_certificate_that_is_not_trusted(hass: HomeAssistant) -> None:
    """It isn't the same as a server that can't be reached."""
    refused = ClientConnectorCertificateError(Mock(), ssl.SSLCertVerificationError())
    with patch("aiohttp.ClientSession.request", side_effect=refused):
        result = await connect(hass, "nothomealone.example.org")

    assert result["errors"] == {"base": "certificate_not_trusted"}
    placeholders = result["description_placeholders"] or {}
    assert placeholders["address"] == "https://nothomealone.example.org"


async def test_the_same_family_twice(
    hass: HomeAssistant, server: FakeServer, entry: MockConfigEntry
) -> None:
    """The family is known by its id, whatever the address."""
    under_another_address = FakeServer()
    await under_another_address.start()

    for address in (server.address, under_another_address.address):
        result = await connect(hass, address)

        assert result["type"] is FlowResultType.ABORT
        assert result["reason"] == "already_configured"
    assert entry.data[CONF_ADDRESS] == server.address
    await under_another_address.stop()


async def ask_for_a_new_token(
    hass: HomeAssistant, server: FakeServer, entry: MockConfigEntry
) -> Any:
    """End the token, and give the form that Home Assistant opens by itself."""
    await server.end_token()
    await eventually(lambda: bool(hass.config_entries.flow.async_progress()))
    (flow,) = hass.config_entries.flow.async_progress()
    assert flow["context"]["source"] == SOURCE_REAUTH
    assert flow["context"]["entry_id"] == entry.entry_id
    return flow


async def test_a_new_token(
    hass: HomeAssistant, server: FakeServer, connected: MockConfigEntry
) -> None:
    """Only the token is asked for, and it works again with everything as it was."""
    form = await ask_for_a_new_token(hass, server, connected)
    assert form["step_id"] == "reauth_confirm"
    shown = await hass.config_entries.flow.async_configure(form["flow_id"])
    assert shown["data_schema"] is not None
    assert [str(field) for field in shown["data_schema"].schema] == [CONF_TOKEN]
    entry_id = connected.entry_id

    server.tokens = {NEW_TOKEN}
    result = await send(hass, form, {CONF_TOKEN: NEW_TOKEN})

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reauth_successful"
    assert connected.entry_id == entry_id
    assert dict(connected.data) == {CONF_ADDRESS: server.address, CONF_TOKEN: NEW_TOKEN}
    await eventually(lambda: connected.runtime_data.live_events.subscribed)
    assert connected.runtime_data.available


async def test_a_new_token_that_is_refused(
    hass: HomeAssistant, server: FakeServer, connected: MockConfigEntry
) -> None:
    """The messages are those of the first form."""
    form = await ask_for_a_new_token(hass, server, connected)

    result = await send(hass, form, {CONF_TOKEN: "not the token"})

    assert result["errors"] == {"token": "token_refused"}
    assert connected.data[CONF_TOKEN] == TOKEN


async def test_a_new_token_of_another_family(
    hass: HomeAssistant, server: FakeServer, connected: MockConfigEntry
) -> None:
    """It is refused, and nothing is saved."""
    form = await ask_for_a_new_token(hass, server, connected)
    server.tokens = {NEW_TOKEN}
    server.family_id = "another-family"

    result = await send(hass, form, {CONF_TOKEN: NEW_TOKEN})

    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"token": "another_family"}
    assert (result["description_placeholders"] or {})["family"] == "The Kowalskis"
    assert connected.data[CONF_TOKEN] == TOKEN


async def test_another_address(
    hass: HomeAssistant, server: FakeServer, connected: MockConfigEntry
) -> None:
    """An empty token keeps the one there is."""
    await server.stop()
    moved = FakeServer()
    await moved.start()
    form = await connected.start_reconfigure_flow(hass)
    assert form["step_id"] == "reconfigure"

    result = await send(hass, form, {CONF_ADDRESS: moved.address})

    assert result["reason"] == "reconfigure_successful"
    assert dict(connected.data) == {CONF_ADDRESS: moved.address, CONF_TOKEN: TOKEN}
    await eventually(lambda: moved.open_sockets == 1)
    await hass.config_entries.async_unload(connected.entry_id)
    await moved.stop()


async def test_another_address_with_another_token(
    hass: HomeAssistant, server: FakeServer, connected: MockConfigEntry
) -> None:
    """A token that is given replaces the one there is."""
    server.tokens.add(NEW_TOKEN)
    form = await connected.start_reconfigure_flow(hass)

    await send(hass, form, {CONF_ADDRESS: server.address, CONF_TOKEN: NEW_TOKEN})

    assert connected.data[CONF_TOKEN] == NEW_TOKEN


async def test_another_address_of_another_family(
    hass: HomeAssistant, server: FakeServer, connected: MockConfigEntry
) -> None:
    """It is refused, also with the token left empty."""
    server.family_id = "another-family"
    form = await connected.start_reconfigure_flow(hass)

    result = await send(hass, form, {CONF_ADDRESS: server.address})

    assert result["errors"] == {"token": "another_family"}
