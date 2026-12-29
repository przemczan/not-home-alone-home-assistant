"""What the tests share: the fake server, and a family connected to it."""

import logging
from collections.abc import AsyncGenerator, Iterator
from datetime import timedelta
from unittest.mock import patch

import pytest
from homeassistant.const import CONF_ADDRESS, CONF_TOKEN
from homeassistant.core import HomeAssistant
from pytest_homeassistant.common import MockConfigEntry

from custom_components.nothomealone import const, shared_module, shared_places
from custom_components.nothomealone.const import CONF_HOME_PLACE, DOMAIN
from custom_components.nothomealone.server import api, live_events, waits

from .fake_server import ANNA, FAMILY_ID, HOME, TOKEN, FakeServer
from .helpers import eventually


@pytest.fixture(autouse=True)
def _set_up_home_assistant(enable_custom_integrations: None, socket_enabled: None) -> None:
    """Let Home Assistant load this integration, and let it reach the fake server."""


@pytest.fixture(autouse=True)
def _quick_waits(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(waits, "WAITS_SECONDS", (0.02,))
    monkeypatch.setattr(shared_module, "WAIT_FOR_MORE_EVENTS_SECONDS", 0.05)
    monkeypatch.setattr(shared_places, "WAIT_FOR_MORE_EVENTS_SECONDS", 0.05)
    monkeypatch.setattr(const, "READ_TASK_AGAIN_SECONDS", 0.05)
    monkeypatch.setattr(api, "WAITS_BETWEEN_TRIES_SECONDS", (0.02, 0.02))


@pytest.fixture
def never_silent(monkeypatch: pytest.MonkeyPatch) -> None:
    """Keep the socket when a test moves the time on, as that ends asyncio's own waits too."""
    monkeypatch.setattr(live_events, "SILENCE_SECONDS", timedelta(days=9).total_seconds())


@pytest.fixture
def no_example_blueprints() -> Iterator[None]:
    """Keep Home Assistant's automations from copying theirs into this repository."""
    with patch("homeassistant.components.blueprint.models.DomainBlueprints.async_populate"):
        yield


@pytest.fixture(autouse=True)
def _token_in_no_log(caplog: pytest.LogCaptureFixture) -> Iterator[None]:
    """Fail any test after which the token is in the log, at its most talkative."""
    caplog.set_level(logging.DEBUG)
    yield
    for when in ("setup", "call"):
        for record in caplog.get_records(when):
            assert TOKEN not in caplog.handler.format(record)


@pytest.fixture
async def server() -> AsyncGenerator[FakeServer]:
    """Run a NotHomeAlone server."""
    fake_server = FakeServer()
    await fake_server.start()
    yield fake_server
    await fake_server.stop()


@pytest.fixture
def entry(hass: HomeAssistant, server: FakeServer) -> MockConfigEntry:
    """Give a family that was connected before, and isn't started yet."""
    config_entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id=FAMILY_ID,
        title="The Kowalskis",
        data={CONF_ADDRESS: server.address, CONF_TOKEN: TOKEN},
    )
    config_entry.add_to_hass(hass)
    return config_entry


@pytest.fixture
def anna_is_home(hass: HomeAssistant, server: FakeServer, entry: MockConfigEntry) -> None:
    """Have a home picked, whose name says nothing, and Anna there, who is the one to share it."""
    server.places = {HOME: "Villa"}
    server.members_at_places = {ANNA: {HOME: "at"}}
    hass.config_entries.async_update_entry(entry, options={CONF_HOME_PLACE: HOME})


@pytest.fixture
async def connected(hass: HomeAssistant, entry: MockConfigEntry) -> AsyncGenerator[MockConfigEntry]:
    """Give a family that is connected, with its live events open and everything read."""
    assert await hass.config_entries.async_setup(entry.entry_id)
    await eventually(lambda: entry.runtime_data.last_refetch_time is not None)
    yield entry
    await hass.config_entries.async_unload(entry.entry_id)
