"""The shopping lists and the open tasks in Home Assistant (docs/what-it-shows.md)."""

from datetime import UTC, date, datetime
from typing import Any

import pytest
from homeassistant.components.todo import TodoItemStatus
from homeassistant.components.todo.const import DATA_COMPONENT
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util
from pytest_homeassistant.common import MockConfigEntry

from .fake_server import ANNA, OLEK, FakeServer
from .helpers import a_moment, eventually, regular_refresh
from .module_items import shopping_item, shopping_list, task

pytestmark = pytest.mark.usefixtures("never_silent")

GROCERIES = "todo.the_kowalskis_groceries"
OPEN_TASKS = "todo.the_kowalskis_open_tasks"
LISTS = "/api/v1/shopping-list/lists"


@pytest.fixture
def groceries(server: FakeServer) -> dict[str, Any]:
    """Give the server a list with something to buy and something bought."""
    groceries = shopping_list("Groceries")
    server.shopping_lists = [groceries]
    server.shopping_items[groceries["id"]] = [
        shopping_item("Milk", quantity=2, unit="l", note="The blue one"),
        shopping_item("Bread", boughtAt="2026-12-27T09:00:00Z", boughtBy=ANNA),
    ]
    return groceries


def lists(hass: HomeAssistant) -> set[str]:
    """Name the to-do lists there are, but the open tasks."""
    return set(hass.states.async_entity_ids("todo")) - {OPEN_TASKS}


def items(hass: HomeAssistant, entity_id: str) -> list[Any]:
    """Give the items of a to-do list."""
    entity = hass.data[DATA_COMPONENT].get_entity(entity_id)
    assert entity is not None
    return entity.todo_items or []


def summaries(hass: HomeAssistant, entity_id: str) -> list[str]:
    """Give the texts of a to-do list."""
    return [item.summary for item in items(hass, entity_id)]


def state_of(hass: HomeAssistant, entity_id: str) -> str | None:
    """Give a state, or None without the entity."""
    state = hass.states.get(entity_id)
    return None if state is None else state.state


async def test_a_shopping_list(
    hass: HomeAssistant, groceries: dict[str, Any], connected: MockConfigEntry
) -> None:
    """The state counts what is to buy, and what is bought is done."""
    await eventually(lambda: state_of(hass, GROCERIES) == "1")
    milk, bread = items(hass, GROCERIES)
    assert (milk.summary, milk.description) == ("Milk (2 l)", "The blue one")
    assert (milk.status, milk.completed) == (TodoItemStatus.NEEDS_ACTION, None)
    assert (bread.summary, bread.status) == ("Bread", TodoItemStatus.COMPLETED)
    assert bread.completed == datetime(2026, 12, 27, 9, tzinfo=UTC)


async def test_lists_come_and_go(
    hass: HomeAssistant,
    server: FakeServer,
    groceries: dict[str, Any],
    connected: MockConfigEntry,
) -> None:
    """A new, archived, restored and deleted one, with the settings someone gave it."""
    er.async_get(hass).async_update_entity(GROCERIES, name="What to buy")
    pharmacy = shopping_list("Pharmacy")
    server.shopping_lists.append(pharmacy)
    await server.send_event("shopping-list.list-created", listId=pharmacy["id"])
    await eventually(lambda: lists(hass) == {GROCERIES, "todo.the_kowalskis_pharmacy"})

    groceries["archivedAt"] = "2026-12-27T10:00:00Z"
    await server.send_event("shopping-list.list-archived", listId=groceries["id"])
    await eventually(lambda: lists(hass) == {"todo.the_kowalskis_pharmacy"})

    groceries["archivedAt"] = None
    server.shopping_lists.remove(pharmacy)
    await server.send_event("shopping-list.list-restored", listId=groceries["id"])
    await server.send_event("shopping-list.list-deleted", listId=pharmacy["id"])
    await eventually(lambda: lists(hass) == {GROCERIES})
    restored = er.async_get(hass).async_get(GROCERIES)
    assert restored is not None
    assert restored.name == "What to buy"
    assert summaries(hass, GROCERIES) == ["Milk (2 l)", "Bread"]


async def test_a_list_that_is_gone_when_its_items_are_read(
    hass: HomeAssistant,
    server: FakeServer,
    groceries: dict[str, Any],
    connected: MockConfigEntry,
) -> None:
    """It goes without an error."""
    server.shopping_lists.clear()
    await server.send_event("shopping-list.item-added", listId=groceries["id"], itemId="1")
    await eventually(lambda: lists(hass) == set())
    assert connected.runtime_data.shopping_lists.available


async def test_a_list_that_went_while_home_assistant_was_off(
    hass: HomeAssistant,
    server: FakeServer,
    groceries: dict[str, Any],
    connected: MockConfigEntry,
) -> None:
    """Nothing of it stays behind."""
    await hass.config_entries.async_unload(connected.entry_id)
    server.shopping_lists = [shopping_list("Pharmacy")]
    await hass.config_entries.async_setup(connected.entry_id)
    await eventually(lambda: lists(hass) == {"todo.the_kowalskis_pharmacy"})
    assert er.async_get(hass).async_get(GROCERIES) is None


async def test_a_renamed_list_keeps_its_id(
    hass: HomeAssistant,
    server: FakeServer,
    groceries: dict[str, Any],
    connected: MockConfigEntry,
) -> None:
    """So automations go on, and its items aren't read again."""
    reads = server.requests[f"{LISTS}/{groceries['id']}"]
    groceries["name"] = "Food"
    await server.send_event("shopping-list.list-renamed", listId=groceries["id"])

    def name() -> str | None:
        state = hass.states.get(GROCERIES)
        return None if state is None else state.name

    await eventually(lambda: name() == "The Kowalskis Food")
    entry = er.async_get(hass).async_get(GROCERIES)
    assert entry is not None
    assert entry.original_name == "Food"
    assert server.requests[f"{LISTS}/{groceries['id']}"] == reads


async def test_an_item_event_reads_only_its_list(
    hass: HomeAssistant,
    server: FakeServer,
    groceries: dict[str, Any],
    connected: MockConfigEntry,
) -> None:
    """Several in a row cause one read."""
    pharmacy = shopping_list("Pharmacy")
    server.shopping_lists.append(pharmacy)
    await connected.runtime_data.shopping_lists.async_read_everything()
    server.requests.clear()
    server.shopping_items[groceries["id"]].append(shopping_item("Eggs", quantity=10, unit="pieces"))

    for _ in range(3):
        await server.send_event("shopping-list.item-added", listId=groceries["id"], itemId="1")

    await eventually(lambda: "Eggs (10 pieces)" in summaries(hass, GROCERIES))
    await a_moment()
    assert server.requests == {f"{LISTS}/{groceries['id']}": 1}


async def test_a_new_category_order_reads_every_list(
    hass: HomeAssistant,
    server: FakeServer,
    groceries: dict[str, Any],
    connected: MockConfigEntry,
) -> None:
    """As it changes the order of the items."""
    server.shopping_items[groceries["id"]].reverse()
    await server.send_event("shopping-list.category-order-changed")
    await eventually(lambda: summaries(hass, GROCERIES) == ["Bread", "Milk (2 l)"])


async def test_open_tasks(
    hass: HomeAssistant, server: FakeServer, connected: MockConfigEntry
) -> None:
    """With who each is given to, and a due time in Home Assistant's time zone."""
    await hass.config.async_set_time_zone("Europe/Warsaw")
    server.tasks = [
        task("Bins", assigneeId=OLEK, dueDate="2026-12-28", description="Both of them"),
        task("Vet", dueDate="2027-07-01", dueTime="17:30"),
        task("Homework", assigneeId=OLEK, status="waiting-for-approval"),
        task("Someone's who left", assigneeId="member-gone"),
    ]
    await server.send_event("tasks.task-created", taskId="1")
    await eventually(lambda: state_of(hass, OPEN_TASKS) == "4")

    bins, vet, homework, left = items(hass, OPEN_TASKS)
    assert (bins.summary, bins.due) == ("Bins (Olek)", date(2026, 12, 28))
    assert bins.description == "Both of them"
    assert vet.summary == "Vet"
    assert vet.due == datetime(2027, 7, 1, 17, 30, tzinfo=dt_util.get_default_time_zone())
    assert vet.due.isoformat() == "2027-07-01T17:30:00+02:00"
    assert (homework.summary, homework.due) == ("Homework (Olek, waiting for approval)", None)
    assert left.summary == "Someone's who left"
    assert {item.status for item in (bins, vet, homework, left)} == {TodoItemStatus.NEEDS_ACTION}


async def test_a_member_who_changes_their_name(
    hass: HomeAssistant, server: FakeServer, connected: MockConfigEntry
) -> None:
    """The tasks given to them follow."""
    server.tasks = [task("Bins", assigneeId=OLEK)]
    await connected.runtime_data.open_tasks.async_read_everything()
    server.members[OLEK] = "Aleksander"
    await regular_refresh(hass, server)
    await eventually(lambda: summaries(hass, OPEN_TASKS) == ["Bins (Aleksander)"])


async def test_in_polish(hass: HomeAssistant, server: FakeServer, entry: MockConfigEntry) -> None:
    """The names, and what is written inside the items."""
    hass.config.language = "pl"
    groceries = shopping_list("Zakupy")
    server.shopping_lists = [groceries]
    server.shopping_items[groceries["id"]] = [shopping_item("Dżem", quantity=2, unit="jar")]
    server.tasks = [task("Śmieci", assigneeId=OLEK, status="waiting-for-approval")]
    assert await hass.config_entries.async_setup(entry.entry_id)
    await eventually(lambda: entry.runtime_data.last_refetch_time is not None)
    await hass.async_block_till_done()

    names = {state.name for state in hass.states.async_all(("calendar", "todo"))}
    assert names == {
        "The Kowalskis Kalendarz",
        "The Kowalskis Zakupy",
        "The Kowalskis Zadania do zrobienia",
    }
    texts = {
        text
        for entity_id in hass.states.async_entity_ids("todo")
        for text in summaries(hass, entity_id)
    }
    assert texts == {"Dżem (2 słoiki)", "Śmieci (Olek, czeka na akceptację)"}
    await hass.config_entries.async_unload(entry.entry_id)


@pytest.mark.parametrize(
    ("service", "data"),
    [
        ("add_item", {"item": "Butter"}),
        ("update_item", {"item": "Milk (2 l)", "status": "completed"}),
        ("remove_item", {"item": "Milk (2 l)"}),
        ("remove_completed_items", {}),
    ],
)
async def test_offers_no_change(
    hass: HomeAssistant,
    server: FakeServer,
    groceries: dict[str, Any],
    connected: MockConfigEntry,
    service: str,
    data: dict[str, str],
) -> None:
    """Neither the lists nor the tasks."""
    await hass.async_block_till_done()
    for entity_id in (GROCERIES, OPEN_TASKS):
        state = hass.states.get(entity_id)
        assert state is not None
        assert not state.attributes.get("supported_features")
        with pytest.raises(HomeAssistantError):
            await hass.services.async_call(
                "todo", service, data, target={"entity_id": entity_id}, blocking=True
            )
