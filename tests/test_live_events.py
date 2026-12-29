"""The live events, and what happens after a break (docs/staying-up-to-date.md)."""

from datetime import timedelta

import pytest
from homeassistant.core import HomeAssistant
from pytest_homeassistant.common import MockConfigEntry

from custom_components.nothomealone.coordinator import FamilyCoordinator
from custom_components.nothomealone.server import live_events
from custom_components.nothomealone.server.models import CatchUp, LiveEvent

from .fake_server import FakeServer, problem
from .helpers import a_moment, eventually

ITEM_ADDED = "shopping-list.item-added"
TASK_DONE = "tasks.task-done"
MEMBERS = "/api/v1/integrations/members"


class Part:
    """Stands for a part of the integration, and writes down what it hears."""

    def __init__(self, coordinator: FamilyCoordinator) -> None:
        """Listen to everything."""
        self.coordinator = coordinator
        self.heard: list[str] = []
        self.events: list[LiveEvent] = []
        coordinator.async_add_listener(self._on_update)
        coordinator.async_subscribe_events([ITEM_ADDED, TASK_DONE], self._on_event)
        coordinator.async_subscribe_refetch(self._refetch)

    def _on_update(self) -> None:
        available = "available" if self.coordinator.available else "unavailable"
        # Hearing the same again changes nothing for a part.
        if self.heard[-1:] != [available]:
            self.heard.append(available)

    def _on_event(self, event: LiveEvent) -> None:
        self.heard.append(event.type)
        self.events.append(event)

    async def _refetch(self) -> None:
        self.heard.append("refetch")


@pytest.fixture
def part(connected: MockConfigEntry) -> Part:
    """Give a part that listens once everything was read for the first time."""
    return Part(connected.runtime_data)


async def lose_the_socket(server: FakeServer, part: Part) -> None:
    """Lose the socket for long enough that it shows."""
    server.sockets_get_through = False
    await server.drop_sockets()
    await eventually(lambda: "unavailable" in part.heard)


async def test_passes_an_event_on(server: FakeServer, part: Part) -> None:
    """It has the ids the server sent."""
    await server.send_event(ITEM_ADDED, listId="list-1", itemId="item-1")

    await eventually(lambda: bool(part.events))
    assert part.events[0].ids == {"listId": "list-1", "itemId": "item-1"}
    assert part.heard == [ITEM_ADDED]


async def test_a_short_break_does_not_show(
    server: FakeServer, part: Part, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The socket that had worked is tried again at once, and everything is read again."""
    monkeypatch.setattr(live_events, "LASTING_SECONDS", 0)

    await server.drop_sockets()

    await eventually(lambda: "refetch" in part.heard)
    assert part.heard == ["refetch"]
    assert part.coordinator.last_catch_up is CatchUp.REPLAYED


async def test_gets_the_missed_events_after_a_break(server: FakeServer, part: Part) -> None:
    """They come in order, once everything was read again and is available."""
    await server.send_event(ITEM_ADDED, itemId="before")
    await eventually(lambda: bool(part.events))
    part.heard.clear()

    await lose_the_socket(server, part)
    await server.send_event(ITEM_ADDED, itemId="missed-1")
    await server.send_event(TASK_DONE, taskId="missed-2")
    assert part.heard == ["unavailable"]
    server.sockets_get_through = True

    await eventually(lambda: len(part.events) == 3)
    assert part.heard == ["unavailable", "refetch", "available", ITEM_ADDED, TASK_DONE]
    assert part.coordinator.last_catch_up is CatchUp.REPLAYED
    await server.send_event(TASK_DONE, taskId="after")
    await eventually(lambda: len(part.events) == 4)


async def test_events_wait_for_a_read_that_fails(server: FakeServer, part: Part) -> None:
    """It is tried again, and nothing is available before it worked."""
    await lose_the_socket(server, part)
    server.answers_instead[MEMBERS] = problem(500, "internal-error")
    reads = server.requests[MEMBERS]
    server.sockets_get_through = True
    await eventually(lambda: server.requests[MEMBERS] >= reads + 3)
    await server.send_event(ITEM_ADDED)
    await a_moment()
    assert "available" not in part.heard
    assert not part.events

    server.answers_instead.clear()

    await eventually(lambda: bool(part.events))
    assert part.heard[-3:] == ["refetch", "available", ITEM_ADDED]


async def test_reads_everything_again_after_a_server_restart(
    server: FakeServer, part: Part
) -> None:
    """The new stream can't tell what was missed, and its events come from then on."""
    await server.send_event(ITEM_ADDED, itemId="before")
    await eventually(lambda: bool(part.events))
    part.heard.clear()

    await server.stop()
    await eventually(lambda: part.heard == ["unavailable"])
    await server.restart()

    await eventually(lambda: part.heard[-1] == "available")
    assert part.heard == ["unavailable", "refetch", "available"]
    assert part.coordinator.last_catch_up is CatchUp.REFETCH_ALL
    await server.send_event(ITEM_ADDED, itemId="after")
    await eventually(lambda: len(part.events) == 2)


@pytest.mark.parametrize("ahead", [timedelta(hours=-3), timedelta(), timedelta(days=2)])
async def test_age_is_by_the_clock_of_the_server(
    hass: HomeAssistant, server: FakeServer, entry: MockConfigEntry, ahead: timedelta
) -> None:
    """How far that clock is from Home Assistant's makes no difference."""
    server.clock_ahead = ahead
    assert await hass.config_entries.async_setup(entry.entry_id)
    part = Part(entry.runtime_data)
    await eventually(lambda: "refetch" in part.heard)

    await server.send_event(ITEM_ADDED)
    await server.send_event(ITEM_ADDED, ago=timedelta(minutes=5))

    await eventually(lambda: len(part.events) == 2)
    ages = [part.coordinator.age_of(event.occurred_at) for event in part.events]
    # `Date` has whole seconds.
    for age, expected in zip(ages, (timedelta(), timedelta(minutes=5)), strict=True):
        assert age is not None
        assert abs(age - expected) < timedelta(seconds=2)


async def test_ignores_what_it_does_not_know(server: FakeServer, part: Part) -> None:
    """A newer server may send more, and that breaks nothing."""
    await server.send_raw({"type": "event", "event": {"type": "robots.robot-built"}})
    await server.send_raw(
        {"type": "event", "event": {"type": "robots.gone", "occurredAt": "2026-12-27T10:00:00Z"}}
    )
    await server.send_raw({"type": "a-new-message"})
    await server.send_event(ITEM_ADDED)

    await eventually(lambda: bool(part.events))
    assert part.heard == [ITEM_ADDED]
    assert len(server.subscriptions) == 1


async def test_a_part_that_fails_does_not_stop_the_others(
    server: FakeServer, part: Part, caplog: pytest.LogCaptureFixture
) -> None:
    """The log says so, and the socket stays."""

    def fail(_event: LiveEvent) -> None:
        raise RuntimeError("a mistake of a part")

    remove = part.coordinator.async_subscribe_events([ITEM_ADDED], fail)
    await server.send_event(ITEM_ADDED)
    await eventually(lambda: len(part.events) == 1)
    assert "a mistake of a part" in caplog.text

    remove()
    caplog.clear()
    await server.send_event(ITEM_ADDED)
    await eventually(lambda: len(part.events) == 2)
    assert "a mistake of a part" not in caplog.text
    assert len(server.subscriptions) == 1


async def test_a_message_that_is_not_json(server: FakeServer, part: Part) -> None:
    """The socket is taken as lost, and opened again."""
    await server.send_raw("<h1>A proxy</h1>")

    await eventually(lambda: part.heard[-1:] == ["available"])
    assert server.open_sockets == 1


async def test_a_socket_that_hears_nothing_is_lost(
    server: FakeServer, part: Part, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The server's pings keep it, and it is opened again without them."""
    monkeypatch.setattr(live_events, "SILENCE_SECONDS", 0.2)
    await server.ping()
    subscriptions = len(server.subscriptions)

    await eventually(lambda: len(server.subscriptions) > subscriptions)
    monkeypatch.setattr(live_events, "SILENCE_SECONDS", 75)
    await eventually(lambda: part.heard[-1:] == ["available"])


async def test_keeps_its_place_on_a_quiet_day(
    server: FakeServer, part: Part, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Events for others move the stream on, so the place is asked for again."""
    monkeypatch.setattr(live_events, "PLACE_SECONDS", 0)
    for _ in range(3):
        await server.send_event("chat.message-sent")

    await server.ping()
    await eventually(lambda: len(server.subscriptions) == 2)
    monkeypatch.setattr(live_events, "PLACE_SECONDS", 600)
    await server.send_event(ITEM_ADDED)
    await eventually(lambda: bool(part.events))
    assert part.heard == [ITEM_ADDED]

    await lose_the_socket(server, part)
    server.sockets_get_through = True
    await eventually(lambda: len(server.subscriptions) == 3)
    assert server.subscriptions[1].get("resume") is None
    assert server.subscriptions[2]["resume"]["sequence"] == 4


async def test_a_socket_lost_in_the_middle_of_reading_again(server: FakeServer, part: Part) -> None:
    """The next one starts over, and an event that came meanwhile is passed on once."""
    await lose_the_socket(server, part)
    server.answer_delays[MEMBERS] = 0.2
    await server.send_event(ITEM_ADDED)
    server.sockets_get_through = True
    await eventually(lambda: server.open_sockets == 1)
    await server.drop_sockets()

    await eventually(lambda: bool(part.events))
    await a_moment()
    assert len(part.events) == 1
    assert part.heard == ["unavailable", "refetch", "available", ITEM_ADDED]


async def test_a_server_behind_a_proxy_that_blocks_sockets(
    hass: HomeAssistant, server: FakeServer, entry: MockConfigEntry
) -> None:
    """The API alone isn't enough to be available."""
    server.sockets_get_through = False
    assert await hass.config_entries.async_setup(entry.entry_id)

    await eventually(lambda: not entry.runtime_data.available)
    server.sockets_get_through = True
    await eventually(lambda: entry.runtime_data.available)
