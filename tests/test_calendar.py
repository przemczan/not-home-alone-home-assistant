"""The family's calendar in Home Assistant (docs/what-it-shows.md#calendar)."""

from datetime import UTC, date, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

import pytest
from homeassistant.components.calendar import CalendarEntity, CalendarEvent
from homeassistant.const import STATE_OFF, STATE_ON
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_component import DATA_INSTANCES
from homeassistant.util import dt as dt_util
from pytest_homeassistant.common import MockConfigEntry, async_fire_time_changed

from .fake_server import FakeServer, problem
from .helpers import eventually
from .module_items import all_day_event, birthday, timed_event

pytestmark = pytest.mark.usefixtures("never_silent")

CALENDAR = "calendar.the_kowalskis_calendar"
OCCURRENCES = "/api/v1/calendar/occurrences"
WARSAW = ZoneInfo("Europe/Warsaw")


@pytest.fixture(autouse=True)
async def _in_warsaw(hass: HomeAssistant) -> None:
    await hass.config.async_set_time_zone("Europe/Warsaw")


@pytest.fixture
async def calendar(
    hass: HomeAssistant, server: FakeServer, connected: MockConfigEntry
) -> CalendarEntity:
    """Give the calendar of a connected family."""
    await eventually(lambda: hass.states.get(CALENDAR) is not None)
    entity = hass.data[DATA_INSTANCES]["calendar"].get_entity(CALENDAR)
    assert isinstance(entity, CalendarEntity)
    return entity


def utc(moment: datetime) -> str:
    """Write a moment as the server does."""
    return moment.astimezone(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")


def state_of(hass: HomeAssistant) -> tuple[str, dict[str, Any]]:
    """Give the calendar's state and attributes."""
    state = hass.states.get(CALENDAR)
    assert state is not None
    return state.state, dict(state.attributes)


async def events_of(
    hass: HomeAssistant, calendar: CalendarEntity, start: datetime, end: datetime
) -> list[CalendarEvent]:
    """Ask for a period as a dashboard does."""
    return await calendar.async_get_events(hass, start, end)


async def change(hass: HomeAssistant, server: FakeServer, connected: MockConfigEntry) -> None:
    """Tell that the calendar changed, and wait for it to be read."""
    told: list[None] = []
    stop = connected.runtime_data.calendar.async_add_listener(lambda: told.append(None))
    await server.send_event("calendar.event-changed", eventId="1")
    await eventually(lambda: bool(told))
    stop()
    await hass.async_block_till_done()


async def test_shows_the_event_that_goes_on(
    hass: HomeAssistant,
    server: FakeServer,
    connected: MockConfigEntry,
    calendar: CalendarEntity,
) -> None:
    """One that is over isn't shown, and the next comes when this one ends."""
    now = dt_util.now().replace(microsecond=0)
    hour = timedelta(hours=1)
    ends = now + timedelta(minutes=1)
    server.occurrences = [
        timed_event("Next", utc(ends + hour), utc(ends + 2 * hour)),
        timed_event("Match", utc(now - hour), utc(ends), place="Stadium"),
        timed_event("Over", utc(now - 2 * hour), utc(now - hour)),
    ]
    await change(hass, server, connected)

    state, attributes = state_of(hass)
    assert state == STATE_ON
    assert (attributes["message"], attributes["location"]) == ("Match", "Stadium")
    assert attributes["all_day"] is False
    assert attributes["start_time"] == (now - hour).strftime("%Y-%m-%d %H:%M:%S")
    assert attributes["friendly_name"] == "The Kowalskis Calendar"
    assert not attributes.get("supported_features")

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(dt_util, "now", lambda: ends + timedelta(seconds=1))
        async_fire_time_changed(hass, ends + timedelta(seconds=1))
        await hass.async_block_till_done()
        state, attributes = state_of(hass)
    assert (state, attributes["message"]) == (STATE_OFF, "Next")


async def test_shows_an_event_of_several_days_until_its_last_day_ends(
    hass: HomeAssistant,
    server: FakeServer,
    connected: MockConfigEntry,
    calendar: CalendarEntity,
) -> None:
    """The server's end is the last day, and Home Assistant's the day after."""
    today = dt_util.now().date()
    yesterday, tomorrow = today - timedelta(days=1), today + timedelta(days=1)
    server.occurrences = [
        all_day_event("Trip", yesterday.isoformat(), today.isoformat()),
        all_day_event("Over", yesterday.isoformat(), yesterday.isoformat()),
    ]
    await change(hass, server, connected)

    state, attributes = state_of(hass)
    assert (state, attributes["message"], attributes["all_day"]) == (STATE_ON, "Trip", True)
    assert attributes["end_time"] == f"{tomorrow} 00:00:00"


async def test_holds_today_and_the_next_30_days(
    server: FakeServer, calendar: CalendarEntity
) -> None:
    """In Home Assistant's time zone."""
    today = datetime.now(WARSAW).date()
    assert server.occurrence_queries == [
        {
            "from": today.isoformat(),
            "to": (today + timedelta(days=30)).isoformat(),
            "timeZone": "Europe/Warsaw",
        }
    ]


async def test_answers_a_period(
    hass: HomeAssistant, server: FakeServer, calendar: CalendarEntity
) -> None:
    """Whole days are dates, times are Home Assistant's, and both follow the clocks' change."""
    repeated = timed_event(
        "Piano", "2027-03-28T15:00:00Z", "2027-03-28T16:00:00Z", occurrence="2027-03-28T17:00"
    )
    late = timed_event("New York call", "2027-03-27T23:30:00Z", "2027-03-28T01:30:00Z")
    trip = all_day_event("Trip", "2027-03-26", "2027-03-28")
    server.occurrences = [repeated, trip, late, birthday("Ola", "2027-03-28", 9)]
    server.occurrence_queries.clear()

    found = await events_of(
        hass,
        calendar,
        datetime(2027, 3, 28, tzinfo=WARSAW),
        datetime(2027, 3, 29, tzinfo=WARSAW),
    )

    assert server.occurrence_queries == [
        {"from": "2027-03-28", "to": "2027-03-28", "timeZone": "Europe/Warsaw"}
    ]
    assert [(event.summary, event.start, event.end) for event in found] == [
        ("Trip", date(2027, 3, 26), date(2027, 3, 29)),
        ("Birthday: Ola (9)", date(2027, 3, 28), date(2027, 3, 29)),
        (
            "New York call",
            datetime(2027, 3, 28, 0, 30, tzinfo=WARSAW),
            datetime(2027, 3, 28, 3, 30, tzinfo=WARSAW),
        ),
        (
            "Piano",
            datetime(2027, 3, 28, 17, tzinfo=WARSAW),
            datetime(2027, 3, 28, 18, tzinfo=WARSAW),
        ),
    ]
    assert found[2].start.isoformat() == "2027-03-28T00:30:00+01:00"
    assert found[2].end.isoformat() == "2027-03-28T03:30:00+02:00"
    assert (found[3].uid, found[3].recurrence_id) == (repeated["eventId"], "2027-03-28T17:00")


async def test_leaves_out_what_is_outside_a_part_of_a_day(
    hass: HomeAssistant, server: FakeServer, calendar: CalendarEntity
) -> None:
    """The server answers whole days, and a period may be a few hours in another zone."""
    server.occurrences = [
        timed_event("Before", "2027-01-10T08:00:00Z", "2027-01-10T09:00:00Z"),
        timed_event("Moment", "2027-01-10T09:00:00Z", "2027-01-10T09:00:00Z"),
        timed_event("Within", "2027-01-10T09:30:00Z", "2027-01-10T12:00:00Z"),
        timed_event("After", "2027-01-10T10:00:00Z", "2027-01-10T11:00:00Z"),
    ]

    found = await events_of(
        hass, calendar, datetime(2027, 1, 10, 9, tzinfo=UTC), datetime(2027, 1, 10, 10, tzinfo=UTC)
    )

    assert [event.summary for event in found] == ["Moment", "Within"]


async def test_a_period_that_cannot_be_read(
    hass: HomeAssistant, server: FakeServer, calendar: CalendarEntity
) -> None:
    """Whoever asked hears why, and the calendar stays."""
    server.answers_instead[OCCURRENCES] = problem(502, "bad-gateway")
    period = datetime(2027, 1, 10, tzinfo=UTC), datetime(2027, 1, 11, tzinfo=UTC)
    with pytest.raises(HomeAssistantError) as failed:
        await events_of(hass, calendar, *period)
    assert failed.value.translation_key == "cannot_reach_server"
    assert state_of(hass)[0] == STATE_OFF


async def test_a_period_asked_for_after_the_permission_went(
    hass: HomeAssistant, server: FakeServer, calendar: CalendarEntity
) -> None:
    """It is empty, and the calendar goes at once."""
    server.modules["calendar"] = "none"
    period = datetime(2027, 1, 10, tzinfo=UTC), datetime(2027, 1, 11, tzinfo=UTC)
    assert await events_of(hass, calendar, *period) == []
    await eventually(lambda: hass.states.get(CALENDAR) is None)


async def test_an_open_dashboard_hears_of_a_change_outside_the_held_days(
    hass: HomeAssistant,
    server: FakeServer,
    connected: MockConfigEntry,
    calendar: CalendarEntity,
) -> None:
    """The state is written after each read, though nothing in it changed."""
    heard: list[Any] = []
    start = dt_util.now() + timedelta(days=90)
    unsubscribe = calendar.async_subscribe_events(start, start + timedelta(days=7), heard.append)
    day = (start + timedelta(days=2)).date().isoformat()
    server.occurrences = [all_day_event("Holiday", day, day)]

    await change(hass, server, connected)
    await eventually(lambda: bool(heard))

    assert [event["summary"] for event in heard[-1]] == ["Holiday"]
    unsubscribe()
