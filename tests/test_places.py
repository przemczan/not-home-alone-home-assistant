"""The family's places, and the one picked as home (docs/events-and-home-or-away.md)."""

from collections.abc import AsyncIterator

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
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from pytest_homeassistant.common import MockConfigEntry

from custom_components.nothomealone.config_flow import NO_PLACE
from custom_components.nothomealone.const import CONF_HOME_PLACE, DOMAIN
from custom_components.nothomealone.server.places import MEMBER_ARRIVED

from .fake_server import ANNA, HOME, OLEK, SCHOOL, FakeServer, problem
from .helpers import a_moment, eventually, regular_refresh, warnings

pytestmark = pytest.mark.usefixtures("never_silent")

PLACES = "/api/v1/integrations/places"
ANNA_TRACKER = "device_tracker.anna"
EVERYONE_OUT = "binary_sensor.the_kowalskis_everyone_who_shares_it_is_out"
ANNA_AT_SCHOOL = "binary_sensor.school_anna"
OLEK_AT_SCHOOL = "binary_sensor.school_olek"
SCHOOL_EVENTS = "event.school_arrivals_and_departures"


@pytest.fixture(autouse=True)
def _two_places(server: FakeServer) -> None:
    server.places = {HOME: "Villa", SCHOOL: "School"}
    server.members_at_places = {
        ANNA: {HOME: "not-at", SCHOOL: "at"},
        OLEK: {HOME: "at", SCHOOL: "unknown"},
    }


@pytest.fixture(autouse=True)
async def _unloaded(hass: HomeAssistant, entry: MockConfigEntry) -> AsyncIterator[None]:
    """Leave nothing running, also when a form set the family up anew."""
    yield
    if entry.state.recoverable:
        await hass.config_entries.async_unload(entry.entry_id)


async def start(hass: HomeAssistant, entry: MockConfigEntry, *home: str | None) -> None:
    """Connect the family, with the place that was picked as home if one ever was."""
    if home:
        hass.config_entries.async_update_entry(entry, options={CONF_HOME_PLACE: home[0]})
    assert await hass.config_entries.async_setup(entry.entry_id)
    await read(hass, entry)


async def read(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    """Wait until everything was read."""
    await eventually(lambda: entry.runtime_data.last_refetch_time is not None)
    await hass.async_block_till_done()


def place_names(hass: HomeAssistant, entry: MockConfigEntry) -> set[str | None]:
    """Name the places that have a device."""
    devices = dr.async_entries_for_config_entry(dr.async_get(hass), entry.entry_id)
    return {device.name for device in devices if device.model_id == "place"}


def issues(hass: HomeAssistant) -> list[str | None]:
    """Name what the repairs say."""
    return [
        issue.translation_key
        for (domain, _), issue in ir.async_get(hass).issues.items()
        if domain == DOMAIN
    ]


async def test_who_is_at_each_place(
    hass: HomeAssistant, server: FakeServer, entry: MockConfigEntry
) -> None:
    """Each place is a device with a sensor for each member. Not knowing isn't being away."""
    await start(hass, entry, HOME)

    assert place_names(hass, entry) == {"Villa", "School"}
    assert hass.states.is_state(ANNA_AT_SCHOOL, STATE_ON)
    assert hass.states.is_state(OLEK_AT_SCHOOL, STATE_UNKNOWN)
    assert hass.states.is_state("binary_sensor.villa_anna", STATE_OFF)
    assert hass.states.is_state("binary_sensor.villa_olek", STATE_ON)
    assert hass.states.is_state(ANNA_TRACKER, STATE_NOT_HOME)
    assert hass.states.is_state("device_tracker.olek", STATE_HOME)
    assert issues(hass) == []

    server.members_at_places[ANNA][SCHOOL] = "not-at"
    await server.send_event("location.member-left-place", memberId=ANNA, placeId=SCHOOL)
    await eventually(lambda: hass.states.is_state(ANNA_AT_SCHOOL, STATE_OFF))


async def test_a_rename_keeps_the_entities(
    hass: HomeAssistant, server: FakeServer, entry: MockConfigEntry
) -> None:
    """Of the home place too, as nothing goes by a name."""
    await start(hass, entry, HOME)
    before = set(hass.states.async_entity_ids())

    server.places = {HOME: "School", SCHOOL: "Villa"}
    server.members[ANNA] = "Ania"
    await regular_refresh(hass, server)
    await eventually(lambda: place_names(hass, entry) == {"School", "Villa"})
    await eventually(lambda: "Ania" in hass.states.get(ANNA_AT_SCHOOL).name)  # type: ignore[union-attr]

    assert set(hass.states.async_entity_ids()) == before
    device = dr.async_get(hass).async_get_device_by_identifier((DOMAIN, SCHOOL), entry.entry_id)
    assert device is not None
    assert device.name == "Villa"
    assert hass.states.is_state(ANNA_AT_SCHOOL, STATE_ON)
    assert hass.states.is_state(ANNA_TRACKER, STATE_NOT_HOME)


async def test_an_unticked_place_takes_its_entities_away(
    hass: HomeAssistant,
    server: FakeServer,
    entry: MockConfigEntry,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Nothing of it is left, and it is back the same once it is ticked again."""
    await start(hass, entry, HOME)
    of_school = {ANNA_AT_SCHOOL, OLEK_AT_SCHOOL, SCHOOL_EVENTS}
    assert of_school <= set(hass.states.async_entity_ids())

    server.places = {HOME: "Villa"}
    await regular_refresh(hass, server)
    await eventually(lambda: not of_school & set(hass.states.async_entity_ids()))
    assert not of_school & set(er.async_get(hass).entities)
    assert place_names(hass, entry) == {"Villa"}
    assert hass.states.is_state(ANNA_TRACKER, STATE_NOT_HOME)

    server.places = {HOME: "Villa", SCHOOL: "School"}
    await regular_refresh(hass, server)
    await eventually(lambda: of_school <= set(hass.states.async_entity_ids()))
    assert warnings(caplog) == []


async def test_a_place_unticked_while_home_assistant_was_off(
    hass: HomeAssistant, server: FakeServer, entry: MockConfigEntry
) -> None:
    """It goes once the places are read, and those that stay are never taken away for it."""
    await start(hass, entry, HOME)
    await hass.config_entries.async_unload(entry.entry_id)
    registered = er.async_get(hass).async_get("binary_sensor.villa_anna")
    server.places = {HOME: "Villa"}

    await start(hass, entry)

    assert place_names(hass, entry) == {"Villa"}
    assert er.async_get(hass).async_get(SCHOOL_EVENTS) is None
    kept = er.async_get(hass).async_get("binary_sensor.villa_anna")
    assert kept is not None
    assert registered is not None
    assert kept.device_id == registered.device_id


async def test_the_home_place_is_gone(
    hass: HomeAssistant, server: FakeServer, entry: MockConfigEntry
) -> None:
    """Unknown, never away, until another is picked or it is ticked again."""
    await start(hass, entry, HOME)
    server.places = {SCHOOL: "School"}
    await regular_refresh(hass, server)
    await eventually(lambda: issues(hass) == ["home_place_gone"])
    await hass.async_block_till_done()
    assert hass.states.is_state(ANNA_TRACKER, STATE_UNKNOWN)
    assert hass.states.is_state(EVERYONE_OUT, STATE_UNKNOWN)

    server.places = {SCHOOL: "School", HOME: "Villa"}
    await regular_refresh(hass, server)
    await eventually(lambda: issues(hass) == [])
    await eventually(lambda: hass.states.is_state(ANNA_TRACKER, STATE_NOT_HOME))


async def test_picking_the_home_place_after_the_update(
    hass: HomeAssistant, server: FakeServer, entry: MockConfigEntry
) -> None:
    """The only ticked place is suggested by its id. Everyone is unknown until it is picked."""
    server.places = {HOME: "Villa"}
    await start(hass, entry)
    assert issues(hass) == ["pick_home_place"]
    assert hass.states.is_state(ANNA_TRACKER, STATE_UNKNOWN)
    assert hass.states.is_state(EVERYONE_OUT, STATE_UNKNOWN)
    tracker = er.async_get(hass).async_get(ANNA_TRACKER)

    form = await hass.config_entries.options.async_init(entry.entry_id)
    assert form["type"] is FlowResultType.FORM
    assert suggested(form) == HOME
    await hass.config_entries.options.async_configure(form["flow_id"], {CONF_HOME_PLACE: HOME})
    await hass.async_block_till_done()
    await read(hass, entry)

    assert entry.options == {CONF_HOME_PLACE: HOME}
    assert hass.states.is_state(ANNA_TRACKER, STATE_NOT_HOME)
    assert er.async_get(hass).async_get(ANNA_TRACKER) == tracker
    assert issues(hass) == []


def suggested(form: object) -> str | None:
    """Give what the form has filled in."""
    (field,) = form["data_schema"].schema  # type: ignore[index]
    return (field.description or {}).get("suggested_value")


async def test_no_place_is_home(
    hass: HomeAssistant, server: FakeServer, entry: MockConfigEntry
) -> None:
    """Whoever says so isn't asked again. With more places none is suggested by its name."""
    server.places = {HOME: "Home", SCHOOL: "School"}
    await start(hass, entry)
    form = await hass.config_entries.options.async_init(entry.entry_id)
    assert suggested(form) is None
    await hass.config_entries.options.async_configure(form["flow_id"], {CONF_HOME_PLACE: NO_PLACE})
    await hass.async_block_till_done()
    await read(hass, entry)

    assert entry.options == {CONF_HOME_PLACE: None}
    assert issues(hass) == []
    assert hass.states.is_state(ANNA_TRACKER, STATE_UNKNOWN)
    assert hass.states.is_state(ANNA_AT_SCHOOL, STATE_ON)
    form = await hass.config_entries.options.async_init(entry.entry_id)
    assert suggested(form) == NO_PLACE


async def test_the_form_when_there_is_nothing_to_pick_from(
    hass: HomeAssistant, server: FakeServer, entry: MockConfigEntry
) -> None:
    """It says why."""
    await start(hass, entry)

    async def reason() -> str:
        result = await hass.config_entries.options.async_init(entry.entry_id)
        assert result["type"] is FlowResultType.ABORT
        return result["reason"]

    server.places = {}
    assert await reason() == "no_place_ticked"
    server.places = None
    assert await reason() == "server_without_places"
    server.abilities["knowWhoIsHome"] = False
    assert await reason() == "may_not_know_places"
    server.answers_instead[PLACES] = problem(500, "internal-error")
    assert await reason() == "places_not_read"
    await hass.config_entries.async_unload(entry.entry_id)
    assert await reason() == "places_not_read"


async def test_a_server_from_before_the_places(
    hass: HomeAssistant,
    server: FakeServer,
    entry: MockConfigEntry,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Members are unknown whatever it says, the rest works, and the repairs ask for the update."""
    server.places = None
    server.home_or_away = {ANNA: "away"}
    await start(hass, entry)
    assert issues(hass) == ["server_needs_update"]
    assert hass.states.is_state(ANNA_TRACKER, STATE_UNKNOWN)
    assert hass.states.is_state(EVERYONE_OUT, STATE_UNKNOWN)
    assert not hass.states.is_state("todo.the_kowalskis_open_tasks", STATE_UNAVAILABLE)
    assert not hass.states.is_state("calendar.the_kowalskis_calendar", STATE_UNAVAILABLE)
    assert warnings(caplog) == []

    server.places = {HOME: "Villa"}
    await regular_refresh(hass, server)
    await eventually(lambda: issues(hass) == ["pick_home_place"])
    await hass.config_entries.async_unload(entry.entry_id)
    assert issues(hass) == []


async def test_the_ability_taken_away_while_a_place_is_shown(
    hass: HomeAssistant, server: FakeServer, entry: MockConfigEntry
) -> None:
    """The places go with it, and nothing asks to pick one."""
    await start(hass, entry)
    server.abilities["knowWhoIsHome"] = False
    await regular_refresh(hass, server)
    await eventually(lambda: place_names(hass, entry) == set())
    assert issues(hass) == []
    assert hass.states.get(SCHOOL_EVENTS) is None


async def test_an_arrival_while_no_home_is_picked(
    hass: HomeAssistant, server: FakeServer, entry: MockConfigEntry
) -> None:
    """The place tells of it, and nothing is said about home."""
    await start(hass, entry)
    await server.send_event(MEMBER_ARRIVED, memberId=ANNA, placeId=SCHOOL)
    await eventually(lambda: not hass.states.is_state(SCHOOL_EVENTS, STATE_UNKNOWN))
    await a_moment()
    assert hass.states.is_state("event.the_kowalskis_home_or_away_events", STATE_UNKNOWN)
