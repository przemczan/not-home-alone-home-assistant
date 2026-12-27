"""The modules that are shown, and what each reads (docs/staying-up-to-date.md#live-events)."""

from collections.abc import Iterable, Mapping
from dataclasses import replace

from homeassistant.util import dt as dt_util

from .const import CALENDAR_DAYS_AHEAD
from .server.calendar import Occurrence
from .server.event_types import (
    CALENDAR_EVENTS,
    HOME_OR_AWAY_EVENTS,
    SHOPPING_LIST_EVENTS,
    TASK_EVENTS,
)
from .server.home_or_away import WhoIsHome
from .server.models import LiveEvent, Module
from .server.shopping_list import ShoppingListDetails
from .server.tasks import Task
from .shared_module import SharedModule

_LIST_EVENT = "shopping-list.list-"
_CATEGORY_ORDER_CHANGED = "shopping-list.category-order-changed"

type ShoppingListsById = Mapping[str, ShoppingListDetails]


class SharedCalendar(SharedModule[tuple[Occurrence, ...]]):
    """What is in the calendar today and in the next days."""

    key = Module.CALENDAR
    event_types = CALENDAR_EVENTS

    async def _async_read_everything(self) -> tuple[Occurrence, ...]:
        today = dt_util.now().date()
        return await self.coordinator.api.occurrences(
            today, today + CALENDAR_DAYS_AHEAD, self._hass.config.time_zone
        )


class SharedShoppingLists(SharedModule[ShoppingListsById]):
    """The lists that aren't archived, with their items, by id and in the server's order."""

    key = Module.SHOPPING_LIST
    event_types = SHOPPING_LIST_EVENTS

    async def _async_read_everything(self) -> ShoppingListsById:
        return await self._async_read_lists({})

    async def _async_read_changed(
        self, content: ShoppingListsById, events: Iterable[LiveEvent]
    ) -> ShoppingListsById:
        lists_changed = False
        with_changed_items: set[str] = set()
        for event in events:
            list_id = event.ids.get("listId")
            if event.type.startswith(_LIST_EVENT):
                lists_changed = True
            elif event.type == _CATEGORY_ORDER_CHANGED or list_id is None:
                return await self._async_read_everything()
            else:
                with_changed_items.add(list_id)
        if lists_changed:
            return await self._async_read_lists(
                {key: held for key, held in content.items() if key not in with_changed_items}
            )
        changed = dict(content)
        for list_id in with_changed_items:
            await self._async_read_list(list_id, changed)
        return changed

    async def _async_read_lists(self, held: ShoppingListsById) -> ShoppingListsById:
        """Read which lists there are, and the items of those that aren't held."""
        found: dict[str, ShoppingListDetails] = {}
        for shopping_list in await self.coordinator.api.shopping_lists():
            if shopping_list.archived:
                continue
            if shopping_list.id in held:
                found[shopping_list.id] = replace(held[shopping_list.id], list=shopping_list)
            else:
                await self._async_read_list(shopping_list.id, found)
        return found

    async def _async_read_list(self, list_id: str, into: dict[str, ShoppingListDetails]) -> None:
        """Read a list into the others, or take it out when it is gone or archived."""
        details = await self.coordinator.api.shopping_list(list_id)
        if details is None or details.list.archived:
            into.pop(list_id, None)
        else:
            into[list_id] = details


class SharedOpenTasks(SharedModule[tuple[Task, ...]]):
    """The tasks that are open or wait for approval, in the server's order."""

    key = Module.TASKS
    event_types = TASK_EVENTS

    async def _async_read_everything(self) -> tuple[Task, ...]:
        return await self.coordinator.api.open_tasks()


class SharedHomeOrAway(SharedModule[WhoIsHome]):
    """Whether each member who shares it is home, which takes an ability and not a module.

    No event tells that someone became unknown or chose otherwise, so it is read every 5 minutes.
    """

    key = "home-or-away"
    event_types = HOME_OR_AWAY_EVENTS
    read_at_regular_refresh = True

    @property
    def _given(self) -> bool:
        return self.coordinator.data.connection.abilities.know_who_is_home

    async def _async_read_everything(self) -> WhoIsHome:
        return await self.coordinator.api.who_is_home()
