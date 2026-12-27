"""The live events the integration listens to (docs/staying-up-to-date.md#live-events).

The names are those of NotHomeAlone's `packages/contracts/src/<module>/events.ts`.
"""

from .models import Module, ThisConnection

CALENDAR_EVENTS = frozenset(
    {
        "calendar.event-created",
        "calendar.event-changed",
        "calendar.event-deleted",
        "calendar.event-shown",
    }
)

SHOPPING_LIST_EVENTS = frozenset(
    {
        "shopping-list.list-created",
        "shopping-list.list-renamed",
        "shopping-list.list-shown",
        "shopping-list.list-archived",
        "shopping-list.list-restored",
        "shopping-list.list-deleted",
        "shopping-list.item-added",
        "shopping-list.item-ticked",
        "shopping-list.item-unticked",
        "shopping-list.item-changed",
        "shopping-list.item-deleted",
        "shopping-list.bought-items-cleared",
        "shopping-list.category-order-changed",
    }
)

TASK_EVENTS = frozenset(
    {
        "tasks.task-created",
        "tasks.task-changed",
        "tasks.task-done",
        "tasks.task-undone",
        "tasks.task-deleted",
        "tasks.task-shown",
        "tasks.task-status-changed",
        "tasks.task-waiting-for-approval",
        "tasks.task-approved",
        "tasks.task-sent-back",
    }
)

HOME_OR_AWAY_EVENTS = frozenset(
    {
        "location.member-got-home",
        "location.member-left-home",
        "location.everyone-out",
        "location.someone-home",
    }
)

_EVENTS_BY_MODULE = {
    Module.CALENDAR: CALENDAR_EVENTS,
    Module.SHOPPING_LIST: SHOPPING_LIST_EVENTS,
    Module.TASKS: TASK_EVENTS,
}


def event_types_for(connection: ThisConnection) -> frozenset[str]:
    """Tell which live events are for the parts the connection may reach."""
    event_types = {
        event_type for module in connection.modules for event_type in _EVENTS_BY_MODULE[module]
    }
    if connection.abilities.know_who_is_home:
        event_types |= HOME_OR_AWAY_EVENTS
    return frozenset(event_types)
