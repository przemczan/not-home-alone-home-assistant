"""Reading what the modules hold, without Home Assistant's part of the integration."""

from collections.abc import AsyncGenerator
from datetime import UTC, date, datetime, time, timedelta

import pytest
from aiohttp import ClientSession

from custom_components.nothomealone.server.api import NotHomeAloneApi
from custom_components.nothomealone.server.calendar import Birthday, EventOccurrence
from custom_components.nothomealone.server.errors import (
    ModuleSwitchedOffError,
    PermissionMissingError,
    UnexpectedAnswerError,
)
from custom_components.nothomealone.server.places import AtPlace, Places

from .fake_server import ANNA, OLEK, TOKEN, FakeServer
from .module_items import (
    all_day_event,
    birthday,
    shopping_item,
    shopping_list,
    task,
    timed_event,
)


@pytest.fixture
async def api(server: FakeServer) -> AsyncGenerator[NotHomeAloneApi]:
    """Give the API of the fake server."""
    async with ClientSession() as session:
        yield NotHomeAloneApi(session, server.address, TOKEN)


async def test_reads_the_calendar(server: FakeServer, api: NotHomeAloneApi) -> None:
    """Times are moments, whole days are dates, and a kind that isn't known is left out."""
    match = timed_event(
        "Match",
        "2026-12-27T23:30:00Z",
        "2026-12-28T01:00:00Z",
        place="Stadium",
        occurrence="2026-12-28T00:30",
    )
    trip = all_day_event("Trip", "2026-12-28", "2026-12-30")
    server.occurrences = [match, trip, birthday("Ola", "2026-12-29", 9), {**trip, "kind": "new"}]

    found = await api.occurrences(date(2026, 12, 28), date(2026, 12, 28), "Europe/Warsaw")

    assert found == (
        EventOccurrence(
            match["eventId"],
            "2026-12-28T00:30",
            "Match",
            "Stadium",
            datetime(2026, 12, 27, 23, 30, tzinfo=UTC),
            datetime(2026, 12, 28, 1, tzinfo=UTC),
        ),
        EventOccurrence(trip["eventId"], None, "Trip", "", date(2026, 12, 28), date(2026, 12, 30)),
    )
    assert Birthday("birthday-Ola", "Ola", date(2026, 12, 29), 9) in await api.occurrences(
        date(2026, 12, 29), date(2026, 12, 29), "UTC"
    )


async def test_reads_a_long_period_in_parts(server: FakeServer, api: NotHomeAloneApi) -> None:
    """An event that goes on over two parts comes once."""
    first_day = date(2026, 1, 1)
    edge = first_day + timedelta(days=399)
    server.occurrences = [
        all_day_event("Holiday", edge.isoformat(), (edge + timedelta(days=1)).isoformat())
    ]

    found = await api.occurrences(first_day, first_day + timedelta(days=800), "UTC")

    assert len(found) == 1
    assert [(query["from"], query["to"]) for query in server.occurrence_queries] == [
        ("2026-01-01", "2027-02-04"),
        ("2027-02-05", "2028-03-10"),
        ("2028-03-11", "2028-03-11"),
    ]


async def test_reads_shopping_lists(server: FakeServer, api: NotHomeAloneApi) -> None:
    """A list that is gone is None, not an error."""
    groceries = shopping_list("Groceries")
    server.shopping_lists = [groceries, shopping_list("Old", archivedAt="2026-12-02T08:00:00Z")]
    server.shopping_items[groceries["id"]] = [
        shopping_item("Milk", quantity=1.5, unit="l", note="Fresh"),
        shopping_item("Bread", boughtAt="2026-12-03T08:00:00Z"),
    ]

    assert [(one.name, one.archived) for one in await api.shopping_lists()] == [
        ("Groceries", False),
        ("Old", True),
    ]
    details = await api.shopping_list(groceries["id"])
    assert details is not None
    milk, bread = details.items
    assert (milk.quantity, milk.unit, milk.note, milk.bought_at) == (1.5, "l", "Fresh", None)
    assert (bread.quantity, bread.bought_at) == (1, datetime(2026, 12, 3, 8, tzinfo=UTC))
    assert await api.shopping_list("gone") is None


async def test_reads_open_tasks(server: FakeServer, api: NotHomeAloneApi) -> None:
    """The due time stays on the family's clock."""
    server.tasks = [
        task("Bins", assigneeId=OLEK, dueDate="2026-12-28", dueTime="18:00"),
        task("Homework", status="waiting-for-approval"),
    ]

    bins, homework = await api.open_tasks()

    assert (bins.assignee_id, bins.due_date, bins.due_time) == (OLEK, date(2026, 12, 28), time(18))
    assert not bins.waiting_for_approval
    assert (homework.assignee_id, homework.due_date, homework.due_time) == (None, None, None)
    assert homework.waiting_for_approval


async def test_reads_one_task(server: FakeServer, api: NotHomeAloneApi) -> None:
    """Also one that is done. One that is gone is None, not an error."""
    bins = task("Bins", category="cleaning", priority="high", status="done", doneBy=OLEK)
    server.tasks = [bins]

    found = await api.task(bins["id"])

    assert found is not None
    assert (found.title, found.category, found.priority) == ("Bins", "cleaning", "high")
    assert found.done_by == OLEK
    assert await api.task("gone") is None


async def test_reads_the_places(server: FakeServer, api: NotHomeAloneApi) -> None:
    """Who is at each ticked place. A state nobody knows isn't guessed."""
    server.places = {"p1": "Home", "p2": "School"}
    server.members_at_places = {ANNA: {"p1": "not-at", "p2": "at"}, OLEK: {"p1": "unknown"}}
    places = await api.places()
    assert places == Places(
        names={"p1": "Home", "p2": "School"},
        members={
            ANNA: {"p1": AtPlace.NOT_AT, "p2": AtPlace.AT},
            OLEK: {"p1": AtPlace.UNKNOWN, "p2": AtPlace.UNKNOWN},
        },
    )
    assert places.who_is_at("p2") == {ANNA: AtPlace.AT, OLEK: AtPlace.UNKNOWN}
    assert places.who_is_at("unticked") is None
    assert places.who_is_at(None) is None

    server.members_at_places = {ANNA: {"p1": "nearby"}}
    with pytest.raises(UnexpectedAnswerError):
        await api.places()

    server.abilities["knowWhoIsHome"] = False
    with pytest.raises(PermissionMissingError):
        await api.places()


async def test_a_server_from_before_the_places(server: FakeServer, api: NotHomeAloneApi) -> None:
    """It tells who shares it, and what it says of home or away is left alone."""
    server.places = None
    server.home_or_away = {ANNA: "away"}
    assert await api.places() == Places(names={}, members={ANNA: {}}, server_too_old=True)


async def test_tells_why_a_module_cannot_be_read(server: FakeServer, api: NotHomeAloneApi) -> None:
    """A missing permission, a module switched off and an unusable answer are told apart."""
    server.modules["tasks"] = "none"
    server.modules_switched_off = {"shopping-list"}
    server.occurrences = [all_day_event("Trip", "2026-12-28", "2026-12-28", place=None)]

    with pytest.raises(PermissionMissingError):
        await api.open_tasks()
    with pytest.raises(ModuleSwitchedOffError):
        await api.shopping_lists()
    with pytest.raises(ModuleSwitchedOffError):
        await api.shopping_list("any")
    with pytest.raises(UnexpectedAnswerError):
        await api.occurrences(date(2026, 12, 28), date(2026, 12, 28), "UTC")
