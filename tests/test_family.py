"""A connected family: its start, its members, and what it may reach (docs/connecting.md)."""

import json
from datetime import timedelta

import pytest
from homeassistant.config_entries import SOURCE_REAUTH, ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.loader import async_get_integration
from homeassistant.util import dt as dt_util
from pytest_homeassistant.common import MockConfigEntry, async_fire_time_changed

from custom_components.nothomealone.const import DOMAIN, REGULAR_REFRESH
from custom_components.nothomealone.diagnostics import async_get_config_entry_diagnostics
from custom_components.nothomealone.server.errors import (
    PermissionMissingError,
    TokenRefusedError,
    TooManyRequestsError,
)
from custom_components.nothomealone.server.event_types import (
    CALENDAR_EVENTS,
    PLACE_EVENTS,
    SHOPPING_LIST_EVENTS,
    TASK_EVENTS,
)
from custom_components.nothomealone.server.models import Module

from .fake_server import ANNA, FAMILY_ID, OLEK, TOKEN, FakeServer, problem
from .helpers import THIS_CONNECTION, a_moment, eventually, regular_refresh
from .module_items import birthday, shopping_list, task

MEMBERS = "/api/v1/integrations/members"


pytestmark = pytest.mark.usefixtures("never_silent")


async def regular_refresh_without_asking(hass: HomeAssistant) -> None:
    """Let the time of a refresh come when the server must not be asked."""
    async_fire_time_changed(hass, dt_util.utcnow() + REGULAR_REFRESH + timedelta(seconds=5))
    await a_moment()


def member_names(hass: HomeAssistant, entry: MockConfigEntry) -> set[str | None]:
    """Give the names of the members' devices."""
    return {
        device.name
        for device in dr.async_entries_for_config_entry(dr.async_get(hass), entry.entry_id)
        if device.entry_type is None
    }


def reauth_flows(hass: HomeAssistant) -> int:
    """Count the forms that ask for a new token."""
    return sum(
        flow["context"]["source"] == SOURCE_REAUTH
        for flow in hass.config_entries.flow.async_progress()
    )


async def test_each_member_is_a_device(
    hass: HomeAssistant, server: FakeServer, connected: MockConfigEntry
) -> None:
    """They belong to the family's own device."""
    registry = dr.async_get(hass)
    family = registry.async_get_device_by_identifier((DOMAIN, FAMILY_ID), connected.entry_id)
    anna = registry.async_get_device_by_identifier((DOMAIN, ANNA), connected.entry_id)

    assert family is not None
    assert (family.name, family.sw_version) == ("The Kowalskis", "1.31.0")
    assert family.configuration_url == server.address
    assert anna is not None
    assert (anna.name, anna.via_device_id) == ("Anna", family.id)
    assert member_names(hass, connected) == {"Anna", "Olek"}


async def test_members_join_leave_and_change_their_name(
    hass: HomeAssistant, server: FakeServer, connected: MockConfigEntry
) -> None:
    """The regular refresh notices, and a name someone gave in Home Assistant stays."""
    registry = dr.async_get(hass)
    anna = registry.async_get_device_by_identifier((DOMAIN, ANNA), connected.entry_id)
    assert anna is not None
    registry.async_update_device(anna.id, name_by_user="Mum")
    server.members = {ANNA: "Ania", "member-zosia": "Zosia"}

    await regular_refresh(hass, server)

    await eventually(lambda: member_names(hass, connected) == {"Ania", "Zosia"})
    renamed = registry.async_get_device_by_identifier((DOMAIN, ANNA), connected.entry_id)
    assert renamed is not None
    assert (renamed.id, renamed.name_by_user) == (anna.id, "Mum")


async def test_a_member_who_left_while_home_assistant_was_off(
    hass: HomeAssistant, server: FakeServer, connected: MockConfigEntry
) -> None:
    """Their device goes at the next start."""
    await hass.config_entries.async_unload(connected.entry_id)
    del server.members[OLEK]

    await hass.config_entries.async_setup(connected.entry_id)

    assert member_names(hass, connected) == {"Anna"}


async def test_a_failed_read_removes_nobody(
    hass: HomeAssistant, server: FakeServer, connected: MockConfigEntry
) -> None:
    """Everything becomes unavailable, and is back with the next read that works."""
    server.answers_instead[MEMBERS] = problem(500, "internal-error")
    await regular_refresh(hass, server)
    await eventually(lambda: not connected.runtime_data.available)
    assert member_names(hass, connected) == {"Anna", "Olek"}

    server.answers_instead.clear()
    await regular_refresh(hass, server)
    await eventually(lambda: connected.runtime_data.available)


async def test_subscribes_to_the_parts_it_may_reach(
    hass: HomeAssistant, server: FakeServer, entry: MockConfigEntry
) -> None:
    """What isn't given is left out without a line in the log."""
    server.modules = {"calendar": "view", "shopping-list": "none", "something-new": "view"}
    server.abilities["knowWhoIsHome"] = False

    assert await hass.config_entries.async_setup(entry.entry_id)

    await eventually(lambda: server.open_sockets == 1)
    assert server.subscribed_events == CALENDAR_EVENTS
    assert entry.runtime_data.data.connection.modules == {Module.CALENDAR}


async def test_a_permission_taken_away_and_given_back(
    hass: HomeAssistant, server: FakeServer, connected: MockConfigEntry
) -> None:
    """The parts hear of it, a new subscription is sent, and nothing restarts."""
    coordinator = connected.runtime_data
    everything = CALENDAR_EVENTS | SHOPPING_LIST_EVENTS | TASK_EVENTS | PLACE_EVENTS
    assert server.subscribed_events == everything
    heard: list[frozenset[Module]] = []
    coordinator.async_add_listener(lambda: heard.append(coordinator.data.connection.modules))

    server.modules["tasks"] = "none"
    server.abilities["knowWhoIsHome"] = False
    await regular_refresh(hass, server)
    await eventually(lambda: server.subscribed_events == CALENDAR_EVENTS | SHOPPING_LIST_EVENTS)
    await a_moment()
    assert heard == [{Module.CALENDAR, Module.SHOPPING_LIST}]
    assert not coordinator.data.connection.abilities.know_who_is_home
    assert len(server.subscriptions) == 2

    server.modules["tasks"] = "view"
    server.abilities["knowWhoIsHome"] = True
    await regular_refresh(hass, server)
    await eventually(lambda: server.subscribed_events == everything)
    await a_moment()
    assert heard[1:] == [frozenset(Module)]
    assert len(server.subscriptions) == 3
    assert connected.runtime_data is coordinator


async def test_a_permission_that_changes_before_the_subscription_is_answered(
    hass: HomeAssistant, server: FakeServer, entry: MockConfigEntry
) -> None:
    """The socket that is just opening gets the new subscription too."""
    server.modules["tasks"] = "none"
    server.subscription_delay = 0.2
    assert await hass.config_entries.async_setup(entry.entry_id)
    await eventually(lambda: len(server.subscriptions) == 1)
    assert not entry.runtime_data.live_events.subscribed

    server.modules["tasks"] = "view"
    await entry.runtime_data.async_refresh()

    await eventually(lambda: server.open_sockets == 1 and server.subscribed_events >= TASK_EVENTS)
    await eventually(lambda: entry.runtime_data.last_refetch_time is not None)


async def test_events_wait_while_a_refresh_has_failed(
    hass: HomeAssistant,
    server: FakeServer,
    connected: MockConfigEntry,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """An event entity that is unavailable would start no automation, so they come after it."""
    coordinator = connected.runtime_data
    heard: list[str] = []
    coordinator.async_add_listener(lambda: heard.append(f"available: {coordinator.available}"))
    coordinator.async_subscribe_events(TASK_EVENTS, lambda event: heard.append(event.type))
    server.answers_instead[MEMBERS] = problem(500, "internal-error")
    await regular_refresh(hass, server)
    await eventually(lambda: heard == ["available: False"])
    # The message on the family's page sends to the log.
    assert "can't be read: Not an answer of the API (500, internal-error)" in caplog.text

    await server.send_event("tasks.task-done")
    await a_moment()
    assert heard == ["available: False"]

    server.answers_instead.clear()
    await regular_refresh(hass, server)
    await eventually(lambda: len(heard) == 3)
    assert heard[1:] == ["available: True", "tasks.task-done"]


async def test_a_server_that_is_down_at_the_start(
    hass: HomeAssistant, server: FakeServer, entry: MockConfigEntry
) -> None:
    """Home Assistant tries it again, and says why in the words of the form."""
    await server.stop()
    await hass.config_entries.async_setup(entry.entry_id)
    assert entry.state is ConfigEntryState.SETUP_RETRY
    assert entry.error_reason_translation_key == "cannot_reach_server"

    await server.start()
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(minutes=1))
    await eventually(lambda: entry.state is ConfigEntryState.LOADED)
    # Its socket is still opening, and the fake server must not stop in the middle of that.
    await eventually(lambda: entry.runtime_data.last_refetch_time is not None)
    await hass.config_entries.async_unload(entry.entry_id)


async def test_a_server_that_became_too_old(
    hass: HomeAssistant, server: FakeServer, entry: MockConfigEntry
) -> None:
    """It is tried again too, so an update there is enough."""
    server.release = "1.28.0"
    server.answers_instead[THIS_CONNECTION] = problem(404, "not-found")

    await hass.config_entries.async_setup(entry.entry_id)

    assert entry.state is ConfigEntryState.SETUP_RETRY
    assert entry.error_reason_translation_key == "server_too_old"
    assert entry.error_reason_translation_placeholders == {"release": "1.28.0", "oldest": "1.29.0"}


async def test_a_token_that_ended_while_home_assistant_was_off(
    hass: HomeAssistant, server: FakeServer, entry: MockConfigEntry
) -> None:
    """A new one is asked for, once."""
    server.tokens.clear()

    await hass.config_entries.async_setup(entry.entry_id)
    await a_moment()

    assert entry.state is ConfigEntryState.SETUP_ERROR
    assert reauth_flows(hass) == 1


async def test_a_token_that_is_ended(
    hass: HomeAssistant, server: FakeServer, connected: MockConfigEntry
) -> None:
    """The socket closes, a new token is asked for once, and the server is left alone."""
    await server.end_token()
    await eventually(lambda: reauth_flows(hass) == 1)
    asked = server.requests.copy()
    await regular_refresh_without_asking(hass)

    assert not connected.runtime_data.available
    assert reauth_flows(hass) == 1
    assert server.requests == asked
    assert member_names(hass, connected) == {"Anna", "Olek"}


async def test_a_call_of_a_part_that_is_refused(
    hass: HomeAssistant, server: FakeServer, connected: MockConfigEntry
) -> None:
    """A new token is asked for, whoever made the call."""
    server.tokens.clear()

    with pytest.raises(TokenRefusedError):
        await connected.runtime_data.api.members()

    await eventually(lambda: reauth_flows(hass) == 1)
    await a_moment()
    assert not connected.runtime_data.available
    assert reauth_flows(hass) == 1


async def test_tells_a_missing_permission_and_too_many_requests_apart(
    server: FakeServer, connected: MockConfigEntry
) -> None:
    """Neither asks for a new token."""
    api = connected.runtime_data.api
    server.answers_instead[MEMBERS] = problem(403, "not-allowed")
    with pytest.raises(PermissionMissingError):
        await api.members()

    server.answers_instead[MEMBERS] = problem(429, "rate-limited", {"Retry-After": "90"})
    with pytest.raises(TooManyRequestsError) as too_many:
        await api.members()
    assert too_many.value.retry_after == 90

    server.answers_instead.clear()
    assert len(await api.members()) == 2


async def test_unloading_closes_the_socket(
    hass: HomeAssistant, server: FakeServer, connected: MockConfigEntry
) -> None:
    """Nothing goes on after it."""
    assert await hass.config_entries.async_unload(connected.entry_id)
    await eventually(lambda: server.open_sockets == 0)
    asked = server.requests.copy()

    await regular_refresh_without_asking(hass)

    assert server.open_sockets == 0
    assert server.requests == asked


async def test_diagnostics_hold_no_personal_details(
    hass: HomeAssistant, server: FakeServer, connected: MockConfigEntry
) -> None:
    """Families post them in public."""
    server.occurrences = [birthday("Zosia", dt_util.now().date().isoformat())]
    server.shopping_lists = [shopping_list("Secret presents")]
    server.tasks = [task("Call the doctor")]
    for module in (
        connected.runtime_data.calendar,
        connected.runtime_data.shopping_lists,
        connected.runtime_data.open_tasks,
    ):
        await module.async_read_everything()
    server.places = {"place-secret": "Therapist"}
    await connected.runtime_data.places.async_read_everything()
    diagnostics = await async_get_config_entry_diagnostics(hass, connected)

    text = json.dumps(diagnostics)
    for secret in (
        TOKEN,
        server.address,
        "127.0.0.1",
        FAMILY_ID,
        "Kowalski",
        "place-secret",
        *server.members,
    ):
        assert secret not in text
    for name in (
        *server.members.values(),
        "Zosia",
        "Therapist",
        "Secret presents",
        "Call the doctor",
    ):
        assert name not in text
    integration = await async_get_integration(hass, DOMAIN)
    assert diagnostics["versions"] == {"integration": str(integration.version), "server": "1.31.0"}
    assert diagnostics["counts"] == {
        "members": 2,
        "calendar": 1,
        "shopping_lists": 1,
        "open_tasks": 1,
        "places": 1,
    }
    assert diagnostics["home_place"] == {"picked": False, "known": False}
    assert diagnostics["modules_available"] == {
        "calendar": True,
        "shopping-list": True,
        "tasks": True,
        "places": True,
    }
    assert diagnostics["live_events"] == {"subscribed": True, "last_catch_up": "none"}
    assert diagnostics["available"] is True
