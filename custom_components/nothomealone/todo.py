"""The shopping lists and the open tasks (docs/what-it-shows.md)."""

from datetime import date, datetime
from functools import partial

from homeassistant.components.todo import TodoItem, TodoItemStatus, TodoListEntity
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from .coordinator import NotHomeAloneConfigEntry
from .entity import ModuleEntity, async_keep_entities
from .server.shopping_list import ShoppingItem, ShoppingListDetails
from .server.tasks import Task
from .shared_modules import SharedOpenTasks, SharedShoppingLists
from .texts import shopping_item_text, task_text

PARALLEL_UPDATES = 0


async def async_setup_entry(
    _hass: HomeAssistant,
    entry: NotHomeAloneConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the lists while the connection may view them."""
    family_id = entry.runtime_data.data.connection.family_id
    shopping_lists = entry.runtime_data.shopping_lists
    list_start = f"{family_id}_shopping-list_"
    async_keep_entities(
        shopping_lists,
        Platform.TODO,
        list_start,
        lambda lists: {
            f"{list_start}{list_id}": partial(
                ShoppingTodoList, shopping_lists, f"{list_start}{list_id}", list_id
            )
            for list_id in lists
        },
        async_add_entities,
    )
    open_tasks = entry.runtime_data.open_tasks
    tasks_unique_id = f"{family_id}_open-tasks"
    async_keep_entities(
        open_tasks,
        Platform.TODO,
        tasks_unique_id,
        lambda _: {tasks_unique_id: partial(OpenTasksTodoList, open_tasks, tasks_unique_id)},
        async_add_entities,
    )


class ShoppingTodoList(ModuleEntity[SharedShoppingLists], TodoListEntity):
    """One shared shopping list."""

    def __init__(self, module: SharedShoppingLists, unique_id: str, list_id: str) -> None:
        """Take the list it shows."""
        super().__init__(module, unique_id)
        self._list_id = list_id
        self._take_name()

    @property
    def available(self) -> bool:
        """Whether the list is there and up to date."""
        return super().available and self._details is not None

    @property
    def todo_items(self) -> list[TodoItem] | None:
        """Give the items, the bought ones as done."""
        if self._details is None:
            return None
        language = self.hass.config.language
        return [_shopping_todo_item(item, language) for item in self._details.items]

    @property
    def _details(self) -> ShoppingListDetails | None:
        return (self._module.content or {}).get(self._list_id)

    @callback
    def _take_name(self) -> None:
        if self._details is not None:
            self._attr_name = self._details.list.name

    @callback
    def _on_module_changed(self) -> None:
        self._take_name()
        super()._on_module_changed()


class OpenTasksTodoList(ModuleEntity[SharedOpenTasks], TodoListEntity):
    """The family's open tasks."""

    _attr_translation_key = "open_tasks"

    @property
    def todo_items(self) -> list[TodoItem] | None:
        """Give the tasks, none of them done."""
        if self._module.content is None:
            return None
        language = self.hass.config.language
        names = {member.id: member.display_name for member in self._module.coordinator.data.members}
        return [
            TodoItem(
                uid=task.id,
                summary=task_text(task, names.get(task.assignee_id or ""), language),
                status=TodoItemStatus.NEEDS_ACTION,
                due=_due(task),
                description=task.description or None,
            )
            for task in self._module.content
        ]


def _shopping_todo_item(item: ShoppingItem, language: str) -> TodoItem:
    bought = item.bought_at is not None
    return TodoItem(
        uid=item.id,
        summary=shopping_item_text(item, language),
        status=TodoItemStatus.COMPLETED if bought else TodoItemStatus.NEEDS_ACTION,
        description=item.note or None,
        completed=item.bought_at,
    )


def _due(task: Task) -> date | datetime | None:
    """Give the due date, or with a time the moment in Home Assistant's time zone."""
    if task.due_date is None or task.due_time is None:
        return task.due_date
    return datetime.combine(task.due_date, task.due_time, dt_util.get_default_time_zone())
