"""The family events an automation can start from (docs/events-and-home-or-away.md)."""

import asyncio
import logging
from abc import abstractmethod
from collections.abc import Mapping
from functools import partial
from typing import Any

from homeassistant.components.event import EventEntity
from homeassistant.components.event.entity import EventExtraStoredData
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import const
from .coordinator import NotHomeAloneConfigEntry
from .entity import ModuleEntity, async_keep_entity
from .server.errors import (
    ModuleSwitchedOffError,
    PermissionMissingError,
    ServerError,
    TokenRefusedError,
    TooManyRequestsError,
)
from .server.models import LiveEvent
from .server.tasks import Task
from .shared_module import SharedModule
from .shared_modules import SharedHomeOrAway, SharedOpenTasks

_LOGGER = logging.getLogger(__name__)

PARALLEL_UPDATES = 0

# By the module's own read and the family's refresh, which also tell of it.
_DEALT_WITH_ELSEWHERE = (PermissionMissingError, ModuleSwitchedOffError, TokenRefusedError)

_TASK_DONE = "tasks.task-done"
_TASK_EVENT_TYPES = {
    "tasks.task-created": "created",
    _TASK_DONE: "done",
    "tasks.task-undone": "undone",
    "tasks.task-waiting-for-approval": "waiting_for_approval",
    "tasks.task-approved": "approved",
    "tasks.task-sent-back": "sent_back",
}

_EVERYONE_OUT = "location.everyone-out"
_HOME_OR_AWAY_EVENT_TYPES = {
    "location.member-got-home": "got_home",
    "location.member-left-home": "left_home",
    _EVERYONE_OUT: "everyone_out",
    "location.someone-home": "first_one_home",
}


async def async_setup_entry(
    _hass: HomeAssistant,
    entry: NotHomeAloneConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add each entity while the connection may reach its part."""
    coordinator = entry.runtime_data
    family_id = coordinator.data.connection.family_id
    tasks_unique_id = f"{family_id}_task-events"
    async_keep_entity(
        coordinator.open_tasks,
        Platform.EVENT,
        tasks_unique_id,
        partial(TaskEvents, coordinator.open_tasks, tasks_unique_id),
        async_add_entities,
    )
    home_or_away_unique_id = f"{family_id}_home-or-away-events"
    async_keep_entity(
        coordinator.home_or_away,
        Platform.EVENT,
        home_or_away_unique_id,
        partial(HomeOrAwayEvents, coordinator.home_or_away, home_or_away_unique_id),
        async_add_entities,
    )


class FamilyEvents[ModuleT: SharedModule[Any]](ModuleEntity[ModuleT], EventEntity):
    """Turns live events into family events, one after another and in their order."""

    # The family event of each live event.
    _family_event_types: Mapping[str, str]

    def __init__(self, module: ModuleT, unique_id: str) -> None:
        """Start with no event waiting."""
        super().__init__(module, unique_id)
        self._attr_event_types = list(self._family_event_types.values())
        self._waiting: asyncio.Queue[LiveEvent] = asyncio.Queue()
        # Set only once the entity is written as available: no automation starts from an event
        # that comes together with that.
        self._written_as_available = asyncio.Event()
        # What the last event carries, the same object that Home Assistant holds.
        self._last_attributes: dict[str, Any] | None = None

    @property
    def available(self) -> bool:
        """Whether events come, which needs nothing else of the module to be up to date."""
        return self._module.coordinator.available

    async def async_added_to_hass(self) -> None:
        """Start to pass events on."""
        await super().async_added_to_hass()
        self._follow_availability()
        passing_on = self._module.coordinator.config_entry.async_create_background_task(
            self.hass, self._async_pass_on_events(), f"{const.DOMAIN} {self._module.key} events"
        )

        @callback
        def stop() -> None:
            passing_on.cancel()

        self.async_on_remove(stop)

    @abstractmethod
    async def _async_attributes(self, event: LiveEvent) -> dict[str, Any] | None:
        """Give what the event carries, or None when it is to start nothing."""

    @callback
    def _on_live_event(self, event: LiveEvent) -> None:
        self._waiting.put_nowait(event)

    @callback
    def _on_module_changed(self) -> None:
        super()._on_module_changed()
        self._follow_availability()

    @callback
    def _follow_availability(self) -> None:
        if self.available:
            self._written_as_available.set()
        else:
            self._written_as_available.clear()

    async def _async_pass_on_events(self) -> None:
        while True:
            event = await self._waiting.get()
            try:
                await self._async_pass_on(event)
            except Exception:
                _LOGGER.exception("Handling a family event failed (%s)", event.type)

    async def _async_pass_on(self, event: LiveEvent) -> None:
        await self._written_as_available.wait()
        if self._too_old(event):
            return
        attributes = await self._async_attributes(event)
        # The connection may have been lost, and time gone by, while something was read.
        await self._written_as_available.wait()
        if attributes is None or self._too_old(event):
            return
        self._last_attributes = attributes
        self._trigger_event(self._family_event_types[event.type], attributes)
        self.async_write_ha_state()

    def _too_old(self, event: LiveEvent) -> bool:
        age = self._module.coordinator.age_of(event)
        return age is None or age > const.MISSED_EVENT_MAX_AGE


class TaskEvents(FamilyEvents[SharedOpenTasks]):
    """What happens with the family's tasks."""

    _attr_translation_key = "task_events"
    _family_event_types = _TASK_EVENT_TYPES

    async def async_added_to_hass(self) -> None:
        """Listen to the events of tasks."""
        await super().async_added_to_hass()
        self.async_on_remove(
            self._module.coordinator.async_subscribe_events(
                self._family_event_types, self._on_live_event
            )
        )

    async def _async_attributes(self, event: LiveEvent) -> dict[str, Any] | None:
        task_id = event.ids.get("taskId")
        if task_id is None:
            return None
        try:
            task = await self._async_read_task(task_id)
        except _DEALT_WITH_ELSEWHERE:
            return None
        except ServerError as error:
            _LOGGER.warning(
                "A family event started no automation, as its task can't be read (%s): %s",
                event.type,
                error,
            )
            return None
        # The server sends "done" beside "waiting for approval", which says it better.
        if task is None or (event.type == _TASK_DONE and task.waiting_for_approval):
            return None
        member_id = task.done_by or task.assignee_id
        return {
            "task_id": task.id,
            "task_title": task.title,
            "member_id": member_id,
            "member_name": self._module.coordinator.data.name_of(member_id),
            "category": task.category,
            "priority": task.priority,
            "due_date": None if task.due_date is None else task.due_date.isoformat(),
        }

    async def _async_read_task(self, task_id: str) -> Task | None:
        """Read a task, once more when that fails, or give None when it is gone."""
        api = self._module.coordinator.api
        try:
            return await api.task(task_id)
        except _DEALT_WITH_ELSEWHERE:
            raise
        except TooManyRequestsError as error:
            wait = error.retry_after
        except ServerError:
            wait = const.READ_TASK_AGAIN_SECONDS
        await asyncio.sleep(wait)
        await self._written_as_available.wait()
        return await api.task(task_id)


class HomeOrAwayEvents(FamilyEvents[SharedHomeOrAway]):
    """Who of the members who share it gets home or leaves."""

    _attr_translation_key = "home_or_away_events"
    _family_event_types = _HOME_OR_AWAY_EVENT_TYPES

    async def async_added_to_hass(self) -> None:
        """Listen to the events once the trackers were refreshed for them."""
        await super().async_added_to_hass()
        # The read that made it come back told of who shares it before it could listen.
        self._forget_who_stopped_sharing()
        self.async_on_remove(self._module.async_add_event_listener(self._on_live_event))

    async def async_get_last_event_data(self) -> EventExtraStoredData | None:
        """Give the last event from before Home Assistant started."""
        last_event = await super().async_get_last_event_data()
        if last_event is not None:
            self._last_attributes = last_event.last_event_attributes
        return last_event

    async def _async_attributes(self, event: LiveEvent) -> dict[str, Any] | None:
        if event.type == _EVERYONE_OUT:
            return {}
        member_id = event.ids.get("memberId")
        if member_id is None or self._stopped_sharing(member_id):
            return None
        name = self._module.coordinator.data.name_of(member_id)
        return {"member_id": member_id, "member_name": name}

    @callback
    def _on_module_changed(self) -> None:
        self._forget_who_stopped_sharing()
        super()._on_module_changed()

    @callback
    def _forget_who_stopped_sharing(self) -> None:
        """Take whom the last event was about out of it, as it would show until the next one."""
        last = self._last_attributes
        if last and self._stopped_sharing(last.get("member_id")):
            last.clear()

    def _stopped_sharing(self, member_id: str | None) -> bool:
        content = self._module.content
        return self._module.available and content is not None and member_id not in content.members
