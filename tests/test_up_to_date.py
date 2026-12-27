"""How what is shown follows the server (docs/staying-up-to-date.md)."""

import logging
from datetime import timedelta

import pytest
from homeassistant.const import STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util
from pytest_homeassistant.common import MockConfigEntry, async_fire_time_changed

from custom_components.nothomealone import shared_module
from custom_components.nothomealone.server.models import Module

from .fake_server import FakeServer, problem
from .helpers import THIS_CONNECTION, a_moment, eventually, regular_refresh
from .module_items import shopping_list, task

pytestmark = pytest.mark.usefixtures("never_silent")

CALENDAR = "calendar.the_kowalskis_calendar"
GROCERIES = "todo.the_kowalskis_groceries"
OPEN_TASKS = "todo.the_kowalskis_open_tasks"
ALL = {CALENDAR, GROCERIES, OPEN_TASKS}
OF_MODULE = {"calendar": CALENDAR, "shopping-list": GROCERIES, "tasks": OPEN_TASKS}
READS = {
    "/api/v1/calendar/occurrences",
    "/api/v1/shopping-list/lists",
    "/api/v1/tasks",
}
TASKS = "/api/v1/tasks"


@pytest.fixture(autouse=True)
def _groceries(server: FakeServer) -> None:
    server.shopping_lists = [shopping_list("Groceries")]


def shown(hass: HomeAssistant) -> set[str]:
    """Name the entities there are."""
    return set(hass.states.async_entity_ids(("calendar", "todo")))


def unavailable(hass: HomeAssistant) -> set[str]:
    """Name the entities that are unavailable."""
    return {
        state.entity_id
        for state in hass.states.async_all(("calendar", "todo"))
        if state.state == STATE_UNAVAILABLE
    }


def open_tasks(hass: HomeAssistant) -> str | None:
    """Give the state of the open tasks."""
    state = hass.states.get(OPEN_TASKS)
    return None if state is None else state.state


def told_of_modules(caplog: pytest.LogCaptureFixture) -> list[str]:
    """Give the lines of the log about a module, but the most talkative ones."""
    return [
        record.getMessage()
        for record in caplog.records
        if record.levelno >= logging.INFO and "The module" in record.getMessage()
    ]


async def read_again(server: FakeServer, entry: MockConfigEntry, subscriptions: int) -> None:
    """Wait until everything was read for a subscription, as moving the time on would end that."""
    coordinator = entry.runtime_data
    await eventually(
        lambda: (
            len(server.subscriptions) == subscriptions
            and coordinator.live_events.subscribed
            and coordinator._refetching is None
        )
    )


async def test_an_event_reads_only_its_module(
    hass: HomeAssistant, server: FakeServer, connected: MockConfigEntry
) -> None:
    """Several in a row cause one read, and one during a read causes another."""
    server.requests.clear()
    server.answer_delays[TASKS] = 0.3
    for _ in range(4):
        await server.send_event("tasks.task-changed", taskId="1")
    await eventually(lambda: server.requests[TASKS] == 1)

    server.tasks = [task("Bins"), task("Dishes")]
    await server.send_event("tasks.task-created", taskId="2")

    await eventually(lambda: server.requests[TASKS] == 2)
    await eventually(lambda: open_tasks(hass) == "2")
    await a_moment()
    assert server.requests == {TASKS: 2}


async def test_a_lost_connection(
    hass: HomeAssistant, server: FakeServer, connected: MockConfigEntry
) -> None:
    """Everything is unavailable until the server is back, and then up to date."""
    await server.stop()
    await eventually(lambda: unavailable(hass) == ALL)
    server.tasks = [task("Bins")]
    await server.start()
    await eventually(lambda: unavailable(hass) == set())
    assert open_tasks(hass) == "1"


async def test_a_server_restart(
    hass: HomeAssistant, server: FakeServer, connected: MockConfigEntry
) -> None:
    """Nothing says what was missed, so everything is read again."""
    server.requests.clear()
    server.tasks = [task("Bins")]
    server.shopping_lists = []
    await server.restart()
    await eventually(lambda: connected.runtime_data.last_catch_up == "refetch-all")
    await eventually(lambda: open_tasks(hass) == "1")
    assert shown(hass) == {CALENDAR, OPEN_TASKS}
    assert all(server.requests[path] == 1 for path in READS)


async def test_a_dropped_socket_misses_nothing(
    hass: HomeAssistant, server: FakeServer, connected: MockConfigEntry
) -> None:
    """What changed meanwhile shows, though no event tells of it."""
    server.tasks = [task("Bins")]
    await server.drop_sockets()
    await eventually(lambda: open_tasks(hass) == "1")


async def test_reads_everything_each_hour(
    hass: HomeAssistant, server: FakeServer, connected: MockConfigEntry
) -> None:
    """As no event tells of a birthday that changed."""
    server.requests.clear()
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(hours=1, seconds=5))
    await eventually(lambda: all(server.requests[path] for path in READS))


async def test_reads_everything_at_midnight(
    hass: HomeAssistant,
    server: FakeServer,
    entry: MockConfigEntry,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """As another day begins, by Home Assistant's clock."""
    monkeypatch.setattr(shared_module, "MODULE_REFRESH", timedelta(days=2))
    await hass.config.async_set_time_zone("Europe/Warsaw")
    assert await hass.config_entries.async_setup(entry.entry_id)
    await eventually(lambda: entry.runtime_data.last_refetch_time is not None)
    server.requests.clear()

    midnight = dt_util.start_of_local_day(dt_util.now().date() + timedelta(days=1))
    async_fire_time_changed(hass, midnight + timedelta(seconds=1))

    await eventually(lambda: all(server.requests[path] for path in READS))
    await hass.config_entries.async_unload(entry.entry_id)


async def test_a_module_that_cannot_be_read(
    hass: HomeAssistant,
    server: FakeServer,
    connected: MockConfigEntry,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Only that one is unavailable, the log says it once, and it is tried again."""
    server.answers_instead[TASKS] = problem(500, "internal-error")
    for _ in range(2):
        await server.send_event("tasks.task-changed", taskId="1")
        await a_moment()
    assert server.requests[TASKS] == 3
    assert unavailable(hass) == {OPEN_TASKS}
    assert len(told_of_modules(caplog)) == 1

    server.answers_instead.clear()
    await regular_refresh(hass, server)
    await eventually(lambda: unavailable(hass) == set())
    assert len(told_of_modules(caplog)) == 2


async def test_too_many_requests(
    hass: HomeAssistant, server: FakeServer, connected: MockConfigEntry
) -> None:
    """Nothing is asked until the time the server said is over."""
    server.answers_instead[TASKS] = problem(429, "rate-limited", {"Retry-After": "900"})
    await server.send_event("tasks.task-changed", taskId="1")
    await eventually(lambda: unavailable(hass) == {OPEN_TASKS})
    server.answers_instead.clear()
    reads = server.requests[TASKS]

    await server.send_event("tasks.task-changed", taskId="1")
    await regular_refresh(hass, server)
    await a_moment()
    assert server.requests[TASKS] == reads

    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=905))
    await eventually(lambda: unavailable(hass) == set())


@pytest.mark.parametrize("module", OF_MODULE)
async def test_a_missing_module(
    hass: HomeAssistant,
    server: FakeServer,
    entry: MockConfigEntry,
    caplog: pytest.LogCaptureFixture,
    module: str,
) -> None:
    """It is left out without an error, and comes and goes with the permission."""
    server.modules[module] = "none"
    assert await hass.config_entries.async_setup(entry.entry_id)
    await eventually(lambda: entry.runtime_data.last_refetch_time is not None)
    await hass.async_block_till_done()
    assert shown(hass) == ALL - {OF_MODULE[module]}

    server.modules[module] = "view"
    await regular_refresh(hass, server)
    await read_again(server, entry, subscriptions=2)
    await eventually(lambda: shown(hass) == ALL and not unavailable(hass))
    er.async_get(hass).async_update_entity(OF_MODULE[module], name="Ours")

    server.modules[module] = "none"
    await regular_refresh(hass, server)
    await read_again(server, entry, subscriptions=3)
    await eventually(lambda: shown(hass) == ALL - {OF_MODULE[module]})
    assert er.async_get(hass).async_get(OF_MODULE[module]) is None

    server.modules[module] = "view"
    await regular_refresh(hass, server)
    await read_again(server, entry, subscriptions=4)
    await eventually(lambda: shown(hass) == ALL and not unavailable(hass))
    again = er.async_get(hass).async_get(OF_MODULE[module])
    assert again is not None
    assert again.name == "Ours"
    assert not [
        record
        for record in caplog.records
        if record.levelno >= logging.WARNING and record.name.startswith("custom_components")
    ]
    await hass.config_entries.async_unload(entry.entry_id)


async def test_a_read_that_is_not_allowed_any_more(
    hass: HomeAssistant, server: FakeServer, connected: MockConfigEntry
) -> None:
    """What the connection may reach is asked for at once, not at the next regular refresh."""
    asked = server.requests[THIS_CONNECTION]
    server.modules["tasks"] = "none"
    await server.send_event("tasks.task-changed", taskId="1")
    await eventually(lambda: shown(hass) == {CALENDAR, GROCERIES})
    await eventually(lambda: server.requests[THIS_CONNECTION] > asked)
    await eventually(lambda: Module.TASKS not in connected.runtime_data.data.connection.modules)


async def test_a_module_the_family_switched_off(
    hass: HomeAssistant,
    server: FakeServer,
    connected: MockConfigEntry,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """It goes without a line in the log, and is asked for again at each regular refresh."""
    server.modules_switched_off.add("tasks")
    await server.send_event("tasks.task-changed", taskId="1")
    await eventually(lambda: shown(hass) == {CALENDAR, GROCERIES})

    reads = server.requests[TASKS]
    await regular_refresh(hass, server)
    await eventually(lambda: server.requests[TASKS] > reads)
    assert shown(hass) == {CALENDAR, GROCERIES}
    assert told_of_modules(caplog) == []

    server.modules_switched_off.clear()
    await regular_refresh(hass, server)
    await eventually(lambda: shown(hass) == ALL)
