"""The family events that automations start from (docs/events-and-home-or-away.md)."""

from collections.abc import Iterator
from datetime import timedelta
from typing import Any
from unittest.mock import patch

import pytest
from homeassistant.const import STATE_HOME, STATE_UNAVAILABLE
from homeassistant.core import Event, HomeAssistant, State
from homeassistant.setup import async_setup_component
from pytest_homeassistant.common import (
    MockConfigEntry,
    async_capture_events,
    mock_restore_cache_with_extra_data,
)

from .fake_server import ANNA, OLEK, FakeServer, problem
from .helpers import a_moment, eventually, regular_refresh, warnings
from .module_items import task

pytestmark = pytest.mark.usefixtures("never_silent")

TASK_EVENTS = "event.the_kowalskis_task_events"
HOME_OR_AWAY_EVENTS = "event.the_kowalskis_home_or_away_events"
ANNA_TRACKER = "device_tracker.anna"
EVENT_TYPES = {
    TASK_EVENTS: ["created", "done", "undone", "waiting_for_approval", "approved", "sent_back"],
    HOME_OR_AWAY_EVENTS: ["got_home", "left_home", "everyone_out", "first_one_home"],
}
APPROVED = "tasks.task-approved"
GOT_HOME = "location.member-got-home"


@pytest.fixture(autouse=True)
def _anna_shares_it(server: FakeServer) -> None:
    server.home_or_away = {ANNA: "home"}


@pytest.fixture(autouse=True)
def _no_example_blueprints() -> Iterator[None]:
    """Keep Home Assistant's automations from copying theirs into this repository."""
    with patch("homeassistant.components.blueprint.models.DomainBlueprints.async_populate"):
        yield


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


@pytest.mark.parametrize(
    ("live_event", "event_type"),
    [
        (GOT_HOME, "got_home"),
        ("location.member-left-home", "left_home"),
        ("location.someone-home", "first_one_home"),
    ],
)
async def test_each_home_or_away_event_of_a_member(
    hass: HomeAssistant,
    server: FakeServer,
    connected: MockConfigEntry,
    live_event: str,
    event_type: str,
) -> None:
    """Each starts an automation and carries the member, and never a place."""
    started = await automate(hass)
    await server.send_event(live_event, memberId=ANNA)
    await eventually(lambda: types(started) == [event_type])
    assert carried(hass, HOME_OR_AWAY_EVENTS) == {
        "event_type": event_type,
        "member_id": ANNA,
        "member_name": "Anna",
    }


async def test_the_first_one_home_starts_both(
    hass: HomeAssistant, server: FakeServer, connected: MockConfigEntry
) -> None:
    """The server sends both at once, and neither hides the other."""
    started = await automate(hass)
    await server.send_event(GOT_HOME, memberId=ANNA)
    await server.send_event("location.someone-home", memberId=ANNA)
    await eventually(lambda: types(started) == ["got_home", "first_one_home"])


async def test_everyone_out(
    hass: HomeAssistant, server: FakeServer, connected: MockConfigEntry
) -> None:
    """It is about nobody in particular."""
    started = await automate(hass)
    await server.send_event("location.everyone-out")
    await eventually(lambda: types(started) == ["everyone_out"])
    assert carried(hass, HOME_OR_AWAY_EVENTS) == {"event_type": "everyone_out"}


async def test_the_trackers_are_up_to_date_before_the_event(
    hass: HomeAssistant, server: FakeServer, connected: MockConfigEntry
) -> None:
    """So an automation sees them as they are."""
    server.home_or_away[ANNA] = "away"
    await regular_refresh(hass, server)
    started = await automate(hass)
    server.home_or_away[ANNA] = "home"
    server.answer_delays["/api/v1/integrations/home-or-away"] = 0.1

    await server.send_event(GOT_HOME, memberId=ANNA)

    await eventually(lambda: types(started) == ["got_home"])
    assert started[0].data["anna"] == STATE_HOME


async def test_an_event_of_someone_who_does_not_share_it(
    hass: HomeAssistant, server: FakeServer, connected: MockConfigEntry
) -> None:
    """Someone may stop sharing right after the server told of them."""
    started = await automate(hass)
    await server.send_event(GOT_HOME, memberId=OLEK)
    await server.send_event("location.someone-home", memberId=ANNA)
    await eventually(lambda: bool(started))
    assert types(started) == ["first_one_home"]


async def test_the_last_event_forgets_who_stops_sharing(
    hass: HomeAssistant, server: FakeServer, connected: MockConfigEntry
) -> None:
    """It would name them until the next event."""
    started = await automate(hass)
    await server.send_event(GOT_HOME, memberId=ANNA)
    await eventually(lambda: "member_id" in carried(hass, HOME_OR_AWAY_EVENTS))

    server.home_or_away = {}
    await regular_refresh(hass, server)

    await eventually(lambda: carried(hass, HOME_OR_AWAY_EVENTS) == {"event_type": "got_home"})
    await hass.async_block_till_done()
    assert types(started) == ["got_home"]


async def test_the_last_event_forgets_who_stopped_sharing_while_it_was_gone(
    hass: HomeAssistant, server: FakeServer, connected: MockConfigEntry
) -> None:
    """Home Assistant remembers it, and it comes back only after the read that tells."""
    await server.send_event(GOT_HOME, memberId=ANNA)
    await eventually(lambda: "member_id" in carried(hass, HOME_OR_AWAY_EVENTS))
    path = "/api/v1/integrations/home-or-away"
    server.answers_instead[path] = problem(403, "connection-ability-needed")
    await regular_refresh(hass, server)
    await eventually(lambda: hass.states.get(HOME_OR_AWAY_EVENTS) is None)

    server.home_or_away = {}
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
        server.home_or_away = {}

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
    server.home_or_away[ANNA] = "unknown"
    await server.send_event(GOT_HOME, ago=over, memberId=ANNA)
    await eventually(lambda: hass.states.is_state(ANNA_TRACKER, "unknown"))
    await server.send_event("location.member-left-home", ago=under, memberId=ANNA)
    await eventually(lambda: len(started) == 2)
    assert types(started) == ["approved", "left_home"]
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
    await server.send_event(GOT_HOME, ago=timedelta(minutes=5), memberId=ANNA)
    await server.send_event(APPROVED, taskId=recent["id"])
    await server.send_event("location.someone-home", memberId=ANNA)

    await server.start()

    await eventually(lambda: len(started) == 2)
    await a_moment()
    assert connected.runtime_data.last_catch_up == "replayed"
    assert sorted(types(started)) == ["approved", "first_one_home"]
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
    await server.send_event(GOT_HOME, memberId=ANNA)

    await server.restart()

    await eventually(lambda: connected.runtime_data.last_catch_up == "refetch-all")
    await eventually(lambda: not hass.states.is_state(TASK_EVENTS, STATE_UNAVAILABLE))
    await a_moment()
    assert types(started) == []
    await server.send_event("tasks.task-undone", taskId=bins["id"])
    await eventually(lambda: types(started) == ["undone"])
