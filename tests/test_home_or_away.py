"""Each member's home or away, and everyone being out (docs/events-and-home-or-away.md)."""

import pytest
from homeassistant.const import (
    STATE_HOME,
    STATE_NOT_HOME,
    STATE_OFF,
    STATE_ON,
    STATE_UNAVAILABLE,
    STATE_UNKNOWN,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.setup import async_setup_component
from pytest_homeassistant.common import MockConfigEntry

from custom_components.nothomealone.const import DOMAIN

from .fake_server import ANNA, HOME, OLEK, FakeServer
from .helpers import eventually, refresh_with_new_subscription, regular_refresh, warnings

pytestmark = pytest.mark.usefixtures("never_silent", "anna_is_home")

ANNA_TRACKER = "device_tracker.anna"
ANNA_PERSON = "person.anna_nowak"
OLEK_TRACKER = "device_tracker.olek"
EVERYONE_OUT = "binary_sensor.the_kowalskis_everyone_who_shares_it_is_out"
EVENTS = "event.the_kowalskis_home_or_away_events"


def state_of(hass: HomeAssistant, entity_id: str) -> str | None:
    """Give a state, or None without the entity."""
    state = hass.states.get(entity_id)
    return None if state is None else state.state


def shown(hass: HomeAssistant) -> set[str]:
    """Name which entities of home or away there are."""
    return {ANNA_TRACKER, OLEK_TRACKER, EVERYONE_OUT, EVENTS} & set(hass.states.async_entity_ids())


async def test_a_linked_person_follows_home_away_and_unknown(
    hass: HomeAssistant, server: FakeServer, connected: MockConfigEntry
) -> None:
    """What decision 0003 stands on. Neither the tracker nor the person has a position."""
    person = {"id": "anna", "name": "Anna Nowak", "device_trackers": [ANNA_TRACKER]}
    assert await async_setup_component(hass, "person", {"person": [person]})

    for told, state, zones, everyone_out in (
        ("at", STATE_HOME, ["zone.home"], STATE_OFF),
        ("not-at", STATE_NOT_HOME, [], STATE_ON),
        ("unknown", STATE_UNKNOWN, [], STATE_OFF),
        ("at", STATE_HOME, ["zone.home"], STATE_OFF),
    ):
        server.members_at_places[ANNA][HOME] = told
        await regular_refresh(hass, server)
        await eventually(lambda state=state: state_of(hass, ANNA_TRACKER) == state)  # type: ignore[misc]
        await hass.async_block_till_done()
        assert state_of(hass, ANNA_PERSON) == state
        assert state_of(hass, EVERYONE_OUT) == everyone_out
        for entity_id in (ANNA_TRACKER, ANNA_PERSON):
            shown = hass.states.get(entity_id)
            assert shown is not None
            assert shown.attributes["in_zones"] == zones
            assert not shown.attributes.keys() & {"latitude", "longitude", "gps_accuracy"}
    assert hass.states.async_entity_ids("device_tracker") == [ANNA_TRACKER]


async def test_a_tracker_is_on_the_device_of_its_member(
    hass: HomeAssistant, connected: MockConfigEntry
) -> None:
    """With no category, so that it shows beside other presence."""
    tracker = er.async_get(hass).async_get(ANNA_TRACKER)
    assert tracker is not None
    assert tracker.entity_category is None
    assert tracker.device_id is not None
    device = dr.async_get(hass).async_get(tracker.device_id)
    assert device is not None
    assert device.identifiers == {(DOMAIN, ANNA)}


async def test_everyone_out_is_about_those_who_share_it(
    hass: HomeAssistant, server: FakeServer, connected: MockConfigEntry
) -> None:
    """Olek, who never shared, counts for nothing. It is off when nobody shares."""
    assert state_of(hass, OLEK_TRACKER) is None
    for shared, everyone_out in (
        ({ANNA: "not-at"}, STATE_ON),
        ({ANNA: "not-at", OLEK: "at"}, STATE_OFF),
        ({ANNA: "not-at", OLEK: "unknown"}, STATE_OFF),
        ({ANNA: "not-at", OLEK: "not-at"}, STATE_ON),
        ({}, STATE_OFF),
    ):
        server.members_at_places = {member: {HOME: state} for member, state in shared.items()}
        await regular_refresh(hass, server)
        await eventually(lambda state=everyone_out: state_of(hass, EVERYONE_OUT) == state)  # type: ignore[misc]


async def test_a_member_who_stops_sharing(
    hass: HomeAssistant,
    server: FakeServer,
    connected: MockConfigEntry,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """The tracker goes at the next regular refresh, and no line in the log says so."""
    server.members_at_places[OLEK] = {HOME: "at"}
    await regular_refresh(hass, server)
    await eventually(lambda: state_of(hass, OLEK_TRACKER) == STATE_HOME)
    caplog.clear()

    del server.members_at_places[ANNA]
    await regular_refresh(hass, server)
    await eventually(lambda: state_of(hass, ANNA_TRACKER) is None)
    await hass.async_block_till_done()

    assert er.async_get(hass).async_get(ANNA_TRACKER) is None
    assert state_of(hass, OLEK_TRACKER) == STATE_HOME
    assert not [
        record.getMessage()
        for record in caplog.records
        if record.name.startswith("custom_components")
        and ("Anna" in record.getMessage() or ANNA in record.getMessage())
    ]
    assert warnings(caplog) == []


async def test_a_member_who_stopped_sharing_while_home_assistant_was_off(
    hass: HomeAssistant, server: FakeServer, entry: MockConfigEntry
) -> None:
    """Nothing of it is left once it is read."""
    assert await hass.config_entries.async_setup(entry.entry_id)
    await eventually(lambda: state_of(hass, ANNA_TRACKER) == STATE_HOME)
    await hass.config_entries.async_unload(entry.entry_id)
    server.members_at_places = {}

    assert await hass.config_entries.async_setup(entry.entry_id)
    await eventually(lambda: state_of(hass, ANNA_TRACKER) is None)
    assert er.async_get(hass).async_get(ANNA_TRACKER) is None
    await hass.config_entries.async_unload(entry.entry_id)


async def test_a_server_that_goes_and_comes_back(
    hass: HomeAssistant, server: FakeServer, connected: MockConfigEntry
) -> None:
    """Unavailable, never the last known state, and then what it is now."""
    all_of_it = {ANNA_TRACKER, EVERYONE_OUT, EVENTS}
    assert shown(hass) == all_of_it

    await server.stop()
    await eventually(lambda: {state_of(hass, one) for one in all_of_it} == {STATE_UNAVAILABLE})
    server.members_at_places[ANNA][HOME] = "not-at"
    await server.start()

    await eventually(lambda: state_of(hass, ANNA_TRACKER) == STATE_NOT_HOME)
    assert state_of(hass, EVERYONE_OUT) == STATE_ON
    assert state_of(hass, EVENTS) == STATE_UNKNOWN


async def test_the_ability_to_know_who_is_home(
    hass: HomeAssistant,
    server: FakeServer,
    entry: MockConfigEntry,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Without it nothing is there and nothing is wrong. It comes and goes with it."""
    server.abilities["knowWhoIsHome"] = False
    assert await hass.config_entries.async_setup(entry.entry_id)
    await eventually(lambda: entry.runtime_data.last_refetch_time is not None)
    await hass.async_block_till_done()
    assert shown(hass) == set()
    assert server.requests["/api/v1/integrations/places"] == 0

    for given in (True, False, True):
        server.abilities["knowWhoIsHome"] = given
        await refresh_with_new_subscription(hass, server, entry)
        there = {ANNA_TRACKER, EVERYONE_OUT, EVENTS} if given else set[str]()
        await eventually(lambda there=there: shown(hass) == there)  # type: ignore[misc]
    await eventually(lambda: state_of(hass, ANNA_TRACKER) == STATE_HOME)
    assert warnings(caplog) == []
    await hass.config_entries.async_unload(entry.entry_id)


async def test_names_in_polish(
    hass: HomeAssistant, server: FakeServer, entry: MockConfigEntry
) -> None:
    """The names that the docs give."""
    hass.config.language = "pl"
    assert await hass.config_entries.async_setup(entry.entry_id)
    await eventually(lambda: bool(hass.states.async_entity_ids("device_tracker")))
    names = {
        state.name for state in hass.states.async_all(("device_tracker", "binary_sensor", "event"))
    }
    assert names == {
        "Anna",
        "Villa Anna",
        "Villa Przybycia i wyjścia",
        "The Kowalskis Wszyscy, którzy to udostępniają, są poza domem",
        "The Kowalskis Zdarzenia zadań",
        "The Kowalskis Zdarzenia obecności",
    }
    await hass.config_entries.async_unload(entry.entry_id)
