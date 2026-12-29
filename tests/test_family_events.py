"""The family events that automations start from (docs/events-and-home-or-away.md)."""

from datetime import timedelta
from typing import Any

import pytest
from aiohttp import web
from homeassistant.const import STATE_HOME, STATE_NOT_HOME, STATE_UNAVAILABLE
from homeassistant.core import Event, HomeAssistant, State
from homeassistant.setup import async_setup_component
from pytest_homeassistant.common import (
    MockConfigEntry,
    async_capture_events,
    mock_restore_cache_with_extra_data,
)

from custom_components.nothomealone.server.places import MEMBER_ARRIVED, MEMBER_LEFT

from .fake_server import ANNA, HOME, OLEK, SCHOOL, FakeServer, problem
from .helpers import a_moment, eventually, regular_refresh, warnings
from .module_items import task

pytestmark = pytest.mark.usefixtures("never_silent", "no_example_blueprints", "anna_is_home")

TASK_EVENTS = "event.the_kowalskis_task_events"
HOME_OR_AWAY_EVENTS = "event.the_kowalskis_home_or_away_events"
ANNA_TRACKER = "device_tracker.anna"
EVENT_TYPES = {
    TASK_EVENTS: ["created", "done", "undone", "waiting_for_approval", "approved", "sent_back"],
    HOME_OR_AWAY_EVENTS: ["got_home", "left_home", "everyone_out", "first_one_home"],
}
APPROVED = "tasks.task-approved"


async def automate(hass: HomeAssistant) -> list[Event[dict[str, Any]]]:
    """Set up an automation for each entity as the editor does, and give what they start."""
    started: list[Event[dict[str, Any]]] = async_capture_events(hass, "automation_started")
    automations = [
        {
            "alias": entity_id,
            "mode": "queued",
            "triggers": {
                "trigger": "event.received",
                "target": {"entity_id": entity_id},
                "options": {"event_type": event_types},
            },
            "actions": {
                "event": "automation_started",
                "event_data": {
                    "type": "{{ trigger.to_state.attributes.event_type }}",
                    "title": "{{ trigger.to_state.attributes.task_title | default('') }}",
                    "anna": f"{{{{ states('{ANNA_TRACKER}') }}}}",
                },
            },
        }
        for entity_id, event_types in EVENT_TYPES.items()
    ]
    assert await async_setup_component(hass, "automation", {"automation": automations})
    await hass.async_block_till_done()
    return started


def types(started: list[Event[dict[str, Any]]]) -> list[str]:
    """Name the family events that started an automation."""
    return [event.data["type"] for event in started]


def titles(started: list[Event[dict[str, Any]]]) -> list[str]:
    """Name the tasks whose events started an automation."""
    return [event.data["title"] for event in started]


def carried(hass: HomeAssistant, entity_id: str) -> dict[str, Any]:
    """Give the type of the last event and what it carries."""
    state = hass.states.get(entity_id)
    assert state is not None
    own = {"event_types", "friendly_name"}
    return {name: value for name, value in state.attributes.items() if name not in own}


@pytest.mark.parametrize(
    ("live_event", "event_type"),
    [
        ("tasks.task-created", "created"),
        ("tasks.task-done", "done"),
        ("tasks.task-undone", "undone"),
        ("tasks.task-waiting-for-approval", "waiting_for_approval"),
        (APPROVED, "approved"),
        ("tasks.task-sent-back", "sent_back"),
    ],
)
async def test_each_task_event(
    hass: HomeAssistant,
    server: FakeServer,
    connected: MockConfigEntry,
    live_event: str,
    event_type: str,
) -> None:
    """Each starts an automation, and carries the task and whom it is about."""
    started = await automate(hass)
    bins = task("Bins", category="cleaning", priority="high", assigneeId=OLEK, dueDate="2026-12-28")
    server.tasks = [bins]

    await server.send_event(live_event, taskId=bins["id"])

    await eventually(lambda: types(started) == [event_type])
    assert carried(hass, TASK_EVENTS) == {
        "event_type": event_type,
        "task_id": bins["id"],
        "task_title": "Bins",
        "member_id": OLEK,
        "member_name": "Olek",
        "category": "cleaning",
        "priority": "high",
        "due_date": "2026-12-28",
    }


@pytest.mark.parametrize(
    ("changes", "member_id", "member_name"),
    [
        ({"assigneeId": OLEK, "doneBy": ANNA}, ANNA, "Anna"),
        ({}, None, None),
        ({"assigneeId": "member-who-left"}, "member-who-left", None),
    ],
)
async def test_whom_a_task_event_is_about(
    hass: HomeAssistant,
    server: FakeServer,
    connected: MockConfigEntry,
    changes: dict[str, Any],
    member_id: str | None,
    member_name: str | None,
) -> None:
    """Whoever did it before whoever it is given to, nobody, or someone without a name."""
    started = await automate(hass)
    bins = task("Bins", **changes)
    server.tasks = [bins]

    await server.send_event(APPROVED, taskId=bins["id"])

    await eventually(lambda: types(started) == ["approved"])
    last = carried(hass, TASK_EVENTS)
    assert (last["member_id"], last["member_name"]) == (member_id, member_name)
    assert last["due_date"] is None


async def test_done_and_waiting_for_approval(
    hass: HomeAssistant, server: FakeServer, connected: MockConfigEntry
) -> None:
    """The server sends both for a chore that waits, and only one starts an automation."""
    started = await automate(hass)
    bins = task("Bins", status="waiting-for-approval", doneBy=OLEK)
    server.tasks = [bins]

    await server.send_event("tasks.task-done", taskId=bins["id"])
    await server.send_event("tasks.task-waiting-for-approval", taskId=bins["id"])

    await eventually(lambda: bool(started))
    await a_moment()
    assert types(started) == ["waiting_for_approval"]


async def test_events_in_a_row_keep_their_order(
    hass: HomeAssistant, server: FakeServer, connected: MockConfigEntry
) -> None:
    """Done and approved come together when a Parent marks a chore done."""
    started = await automate(hass)
    bins = task("Bins", status="done", doneBy=OLEK)
    server.tasks = [bins]
    server.answer_delays[f"/api/v1/tasks/{bins['id']}"] = 0.05

    await server.send_event("tasks.task-done", taskId=bins["id"])
    await server.send_event(APPROVED, taskId=bins["id"])

    await eventually(lambda: types(started) == ["done", "approved"])


async def test_what_starts_nothing(
    hass: HomeAssistant,
    server: FakeServer,
    connected: MockConfigEntry,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A task that is gone, an event that only refreshes, and types that nobody knows."""
    started = await automate(hass)
    bins = task("Bins")
    server.tasks = [bins]

    await server.send_event(APPROVED, taskId="gone")
    await server.send_event("tasks.task-changed", taskId=bins["id"])
    for unknown in ("tasks.task-painted", "location.member-at-school"):
        await server.send_raw(
            {
                "type": "event",
                "event": {
                    "type": unknown,
                    "sequence": 3,
                    "occurredAt": server.now().isoformat(),
                    "taskId": bins["id"],
                    "memberId": ANNA,
                },
            }
        )
    await a_moment()
    assert types(started) == []
    assert warnings(caplog) == []

    await server.send_event("tasks.task-undone", taskId=bins["id"])
    await eventually(lambda: types(started) == ["undone"])


async def test_a_task_that_cannot_be_read(
    hass: HomeAssistant,
    server: FakeServer,
    connected: MockConfigEntry,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """It is tried once more. Then nothing starts, the log says so, and the next event works."""
    started = await automate(hass)
    bins, dishes = task("Bins"), task("Dishes")
    server.tasks = [bins, dishes]
    path = f"/api/v1/tasks/{bins['id']}"
    server.answers_instead[path] = problem(500, "internal-error")

    await server.send_event(APPROVED, taskId=bins["id"])
    await server.send_event(APPROVED, taskId=dishes["id"])

    await eventually(lambda: titles(started) == ["Dishes"])
    assert server.requests[path] == 2
    (line,) = warnings(caplog)
    assert "started no automation" in line
    assert bins["id"] not in line


async def test_a_task_that_can_be_read_the_second_time(
    hass: HomeAssistant, server: FakeServer, connected: MockConfigEntry
) -> None:
    """After as long as the server asks to wait."""
    started = await automate(hass)
    bins = task("Bins")
    server.tasks = [bins]
    path = f"/api/v1/tasks/{bins['id']}"
    server.answers_instead[path] = problem(429, "rate-limited", {"Retry-After": "1"})

    await server.send_event(APPROVED, taskId=bins["id"])
    await eventually(lambda: server.requests[path] == 1)
    server.answers_instead.clear()

    await eventually(lambda: titles(started) == ["Bins"])
    assert server.requests[path] == 2


async def move(
    server: FakeServer,
    member_id: str,
    state: str,
    place_id: str = HOME,
    ago: timedelta = timedelta(),
) -> None:
    """Have a member arrive or leave, which the answer holds before the event comes."""
    server.members_at_places[member_id][place_id] = state
    live_event = MEMBER_ARRIVED if state == "at" else MEMBER_LEFT
    await server.send_event(live_event, ago=ago, memberId=member_id, placeId=place_id)


async def test_the_only_one_who_shares_it_leaves_and_gets_home(
    hass: HomeAssistant, server: FakeServer, connected: MockConfigEntry
) -> None:
    """Both events of each start automations, in their order, and none says which place it is."""
    started = await automate(hass)

    await move(server, ANNA, "not-at")
    await eventually(lambda: types(started) == ["left_home", "everyone_out"])
    assert carried(hass, HOME_OR_AWAY_EVENTS) == {"event_type": "everyone_out"}

    await move(server, ANNA, "at")
    await eventually(lambda: types(started)[2:] == ["got_home", "first_one_home"])
    assert carried(hass, HOME_OR_AWAY_EVENTS) == {
        "event_type": "first_one_home",
        "member_id": ANNA,
        "member_name": "Anna",
    }


async def test_someone_unknown_may_be_home(
    hass: HomeAssistant, server: FakeServer, connected: MockConfigEntry
) -> None:
    """So the other one leaving isn't everyone being out, nor their return the first."""
    server.members_at_places[OLEK] = {HOME: "unknown"}
    await regular_refresh(hass, server)
    started = await automate(hass)
    await move(server, ANNA, "not-at")
    await eventually(lambda: types(started) == ["left_home"])
    await move(server, ANNA, "at")
    await eventually(lambda: len(started) > 1)
    await a_moment()
    assert types(started) == ["left_home", "got_home"]


async def test_changes_without_an_event_start_nothing(
    hass: HomeAssistant, server: FakeServer, connected: MockConfigEntry
) -> None:
    """Becoming unknown, another choice, and a state that nobody arrived or left for."""
    started = await automate(hass)
    for members in (
        {ANNA: {HOME: "unknown"}},
        {ANNA: {HOME: "not-at"}},
        {ANNA: {HOME: "not-at"}, OLEK: {HOME: "at"}},
        {ANNA: {HOME: "not-at"}},
        {},
    ):
        server.members_at_places = members
        await regular_refresh(hass, server)
        await a_moment()
    assert types(started) == []


async def test_a_regular_read_that_shows_an_arrival_before_its_event(
    hass: HomeAssistant, server: FakeServer, connected: MockConfigEntry
) -> None:
    """The event is judged on the state from before that read."""
    server.members_at_places[ANNA][HOME] = "not-at"
    await regular_refresh(hass, server)
    await a_moment()
    started = await automate(hass)

    server.members_at_places[ANNA][HOME] = "at"
    await connected.runtime_data.places.async_read_everything()
    assert hass.states.is_state(ANNA_TRACKER, STATE_HOME)
    await server.send_event(MEMBER_ARRIVED, memberId=ANNA, placeId=HOME)

    await eventually(lambda: types(started) == ["got_home", "first_one_home"])


async def test_an_answer_from_before_the_event_is_not_used(
    hass: HomeAssistant, server: FakeServer, connected: MockConfigEntry
) -> None:
    """The read after the event is the one that counts, and the event is told once."""
    path = "/api/v1/integrations/places"
    places = connected.runtime_data.places
    started = await automate(hass)
    reads = server.requests[path]
    # The answer of a read that is on its way says she is out, though she is home by now.
    server.answers_instead[path] = web.json_response(
        {
            "places": [{"id": HOME, "name": "Villa", "icon": "other"}],
            "members": [{"memberId": ANNA, "places": [{"placeId": HOME, "state": "not-at"}]}],
        }
    )
    server.answer_delays[path] = 0.03
    reading = hass.async_create_task(places.async_read_everything())
    await eventually(lambda: server.requests[path] == reads + 1)
    await server.send_event(MEMBER_ARRIVED, memberId=ANNA, placeId=HOME)
    await reading
    assert hass.states.is_state(ANNA_TRACKER, STATE_HOME)
    server.answers_instead.clear()

    await eventually(lambda: types(started) == ["got_home"])
    await a_moment()
    assert types(started) == ["got_home"]


async def test_another_place_is_not_home(
    hass: HomeAssistant, server: FakeServer, connected: MockConfigEntry
) -> None:
    """Arriving there starts what listens to that place only."""
    server.places = {HOME: "Villa", SCHOOL: "Home"}
    server.members_at_places = {ANNA: {HOME: "not-at", SCHOOL: "not-at"}}
    await regular_refresh(hass, server)
    await eventually(lambda: hass.states.get("event.home_arrivals_and_departures") is not None)
    started = await automate(hass)

    await move(server, ANNA, "at", SCHOOL)

    school = "event.home_arrivals_and_departures"
    await eventually(lambda: carried(hass, school).get("event_type") == "arrived")
    assert carried(hass, school) == {
        "event_type": "arrived",
        "member_id": ANNA,
        "member_name": "Anna",
    }
    await move(server, ANNA, "not-at", SCHOOL)
    await eventually(lambda: carried(hass, school)["event_type"] == "left")
    assert carried(hass, "event.villa_arrivals_and_departures") == {"event_type": None}
    assert types(started) == []


async def test_the_trackers_are_up_to_date_before_the_event(
    hass: HomeAssistant, server: FakeServer, connected: MockConfigEntry
) -> None:
    """So an automation sees them as they are."""
    server.members_at_places[ANNA][HOME] = "not-at"
    await regular_refresh(hass, server)
    await a_moment()
    started = await automate(hass)
    server.answer_delays["/api/v1/integrations/places"] = 0.1

    await move(server, ANNA, "at")

    await eventually(lambda: types(started) == ["got_home", "first_one_home"])
    assert started[0].data["anna"] == STATE_HOME


async def test_an_event_of_someone_who_does_not_share_it(
    hass: HomeAssistant, server: FakeServer, connected: MockConfigEntry
) -> None:
    """Someone may stop sharing right after the server told of them."""
    started = await automate(hass)
    await server.send_event(MEMBER_ARRIVED, memberId=OLEK, placeId=HOME)
    await move(server, ANNA, "not-at")
    await eventually(lambda: types(started) == ["left_home", "everyone_out"])


async def test_the_last_event_forgets_who_stops_sharing(
    hass: HomeAssistant, server: FakeServer, connected: MockConfigEntry
) -> None:
    """It would name them until the next event."""
    started = await automate(hass)
    await server.send_event(MEMBER_ARRIVED, memberId=ANNA, placeId=HOME)
    await eventually(lambda: "member_id" in carried(hass, HOME_OR_AWAY_EVENTS))

    server.members_at_places = {}
    await regular_refresh(hass, server)

    await eventually(lambda: carried(hass, HOME_OR_AWAY_EVENTS) == {"event_type": "got_home"})
    await hass.async_block_till_done()
    assert types(started) == ["got_home"]


async def test_the_last_event_forgets_who_stopped_sharing_while_it_was_gone(
    hass: HomeAssistant, server: FakeServer, connected: MockConfigEntry
) -> None:
    """Home Assistant remembers it, and it comes back only after the read that tells."""
    await server.send_event(MEMBER_ARRIVED, memberId=ANNA, placeId=HOME)
    await eventually(lambda: "member_id" in carried(hass, HOME_OR_AWAY_EVENTS))
    path = "/api/v1/integrations/places"
    server.answers_instead[path] = problem(403, "connection-ability-needed")
    await regular_refresh(hass, server)
    await eventually(lambda: hass.states.get(HOME_OR_AWAY_EVENTS) is None)

    server.members_at_places = {}
    server.answers_instead.clear()
    await regular_refresh(hass, server)

    await eventually(lambda: hass.states.get(HOME_OR_AWAY_EVENTS) is not None)
    assert carried(hass, HOME_OR_AWAY_EVENTS) == {"event_type": "got_home"}


@pytest.mark.parametrize("shares_it", [True, False])
async def test_the_last_event_from_before_home_assistant_started(
    hass: HomeAssistant, server: FakeServer, entry: MockConfigEntry, shares_it: bool
) -> None:
    """It is remembered, but not whom it was about when they stopped sharing meanwhile."""
    about_anna = {"member_id": ANNA, "member_name": "Anna"}
    last_event = {"last_event_type": "got_home", "last_event_attributes": about_anna}
    state = State(HOME_OR_AWAY_EVENTS, "2026-12-27T08:00:00.000+00:00")
    mock_restore_cache_with_extra_data(hass, [(state, last_event)])
    if not shares_it:
        server.members_at_places = {}

    assert await hass.config_entries.async_setup(entry.entry_id)
    await eventually(lambda: entry.runtime_data.last_refetch_time is not None)
    await hass.async_block_till_done()

    expected = {"event_type": "got_home"} | (about_anna if shares_it else {})
    assert carried(hass, HOME_OR_AWAY_EVENTS) == expected
    await hass.config_entries.async_unload(entry.entry_id)


@pytest.mark.parametrize("clock_ahead", [timedelta(hours=-3), timedelta(), timedelta(hours=3)])
async def test_only_events_of_the_last_2_minutes_start_automations(
    hass: HomeAssistant, server: FakeServer, entry: MockConfigEntry, clock_ahead: timedelta
) -> None:
    """By the server's clock, however far Home Assistant's is from it."""
    server.clock_ahead = clock_ahead
    assert await hass.config_entries.async_setup(entry.entry_id)
    await eventually(lambda: entry.runtime_data.last_refetch_time is not None)
    started = await automate(hass)
    old, recent = task("Old"), task("Recent")
    server.tasks = [old, recent]
    # The server's `Date` has whole seconds.
    over, under = timedelta(seconds=122), timedelta(seconds=117)

    await server.send_event(APPROVED, ago=over, taskId=old["id"])
    await server.send_event(APPROVED, ago=under, taskId=recent["id"])
    await eventually(lambda: titles(started) == ["Recent"])
    # The old one still refreshes what is shown.
    await move(server, ANNA, "not-at", ago=over)
    await eventually(lambda: hass.states.is_state(ANNA_TRACKER, STATE_NOT_HOME))
    await a_moment()
    await move(server, ANNA, "at", ago=under)
    await eventually(lambda: len(started) == 3)
    assert types(started) == ["approved", "got_home", "first_one_home"]
    await hass.config_entries.async_unload(entry.entry_id)


async def test_what_was_missed_while_the_connection_was_lost(
    hass: HomeAssistant, server: FakeServer, connected: MockConfigEntry
) -> None:
    """The server tells of it again, and only what is recent starts an automation."""
    started = await automate(hass)
    old, recent = task("Old"), task("Recent")
    server.tasks = [old, recent]
    await server.stop()
    await eventually(lambda: hass.states.is_state(TASK_EVENTS, STATE_UNAVAILABLE))
    await eventually(lambda: hass.states.is_state(HOME_OR_AWAY_EVENTS, STATE_UNAVAILABLE))
    await server.send_event(APPROVED, ago=timedelta(minutes=5), taskId=old["id"])
    await move(server, ANNA, "not-at", ago=timedelta(minutes=5))
    await server.send_event(APPROVED, taskId=recent["id"])
    await move(server, ANNA, "at")

    await server.start()

    await eventually(lambda: len(started) == 3)
    await a_moment()
    assert connected.runtime_data.last_catch_up == "replayed"
    assert sorted(types(started)) == ["approved", "first_one_home", "got_home"]
    assert "Old" not in titles(started)


async def test_a_connection_lost_while_the_task_is_read(
    hass: HomeAssistant,
    server: FakeServer,
    connected: MockConfigEntry,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """It is read once more when the connection is back, and not while it is lost."""
    started = await automate(hass)
    bins = task("Bins")
    server.tasks = [bins]
    path = f"/api/v1/tasks/{bins['id']}"
    server.answer_delays[path] = 5
    await server.send_event(APPROVED, taskId=bins["id"])
    await eventually(lambda: server.requests[path] == 1)

    await server.stop()
    await eventually(lambda: hass.states.is_state(TASK_EVENTS, STATE_UNAVAILABLE))
    await a_moment()
    server.answer_delays.clear()
    await server.start()

    await eventually(lambda: titles(started) == ["Bins"])
    assert not [line for line in warnings(caplog) if "started no automation" in line]


async def test_what_was_missed_over_a_server_restart(
    hass: HomeAssistant, server: FakeServer, connected: MockConfigEntry
) -> None:
    """Nothing says what it was, so it starts nothing. What comes after does."""
    started = await automate(hass)
    bins = task("Bins")
    server.tasks = [bins]
    await server.stop()
    await eventually(lambda: hass.states.is_state(TASK_EVENTS, STATE_UNAVAILABLE))
    await server.send_event(APPROVED, taskId=bins["id"])
    await move(server, ANNA, "not-at")

    await server.restart()

    await eventually(lambda: connected.runtime_data.last_catch_up == "refetch-all")
    await eventually(lambda: not hass.states.is_state(TASK_EVENTS, STATE_UNAVAILABLE))
    await a_moment()
    assert types(started) == []
    await server.send_event("tasks.task-undone", taskId=bins["id"])
    await eventually(lambda: types(started) == ["undone"])
