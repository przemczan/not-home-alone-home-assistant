"""The family's ticked places, who is at each, and what that means for the one picked as home.

docs/events-and-home-or-away.md says what of it shows, and docs/decisions/0009 why.
"""

import time
from collections.abc import Callable, Iterable
from datetime import datetime
from typing import TYPE_CHECKING

from homeassistant.core import CALLBACK_TYPE, callback
from homeassistant.helpers.event import async_call_later

from .const import CONF_HOME_PLACE, WAIT_FOR_MORE_EVENTS_SECONDS
from .devices import async_update_place_devices
from .home_events import HomeEvent, HomeEvents, WhoIsHome
from .issues import async_delete_home_place_issues, async_update_home_place_issues
from .server.event_types import PLACE_EVENTS
from .server.models import LiveEvent
from .server.places import Places
from .shared_module import SharedModule

if TYPE_CHECKING:
    from .coordinator import FamilyCoordinator


class SharedPlaces(SharedModule[Places]):
    """Who is at each ticked place, which takes an ability and not a module.

    No event tells that someone became unknown or chose otherwise, nor that a place was ticked, so
    it is read every 5 minutes.

    A new answer shows at once. What the home events are judged on follows only once no event can
    still come for what changed in it.
    """

    key = "places"
    event_types = PLACE_EVENTS
    read_at_regular_refresh = True
    # Arriving would be judged on where someone was before, and "First one home" come twice.
    drops_answers_older_than_an_event = True

    def __init__(self, coordinator: FamilyCoordinator) -> None:
        """Take the place that was picked as home."""
        super().__init__(coordinator)
        self.home_place_id: str | None = coordinator.config_entry.options.get(CONF_HOME_PLACE)
        self._home_events = HomeEvents()
        self._home_event_listeners: dict[object, Callable[[HomeEvent], None]] = {}
        self._cancel_take_over: CALLBACK_TYPE | None = None

    @property
    def who_is_home(self) -> WhoIsHome | None:
        """Tell for each member whether they are home, or None while no home is known."""
        return None if self.content is None else self.content.who_is_at(self.home_place_id)

    @property
    def _given(self) -> bool:
        return self.coordinator.data.connection.abilities.know_who_is_home

    @callback
    def async_start(self) -> None:
        """Keep it up to date, and leave nothing behind when the set-up is unloaded."""
        super().async_start()
        entry = self.coordinator.config_entry
        entry.async_on_unload(self._stop_waiting_to_take_over)
        entry.async_on_unload(lambda: async_delete_home_place_issues(self._hass, entry))

    @callback
    def async_add_home_event_listener(self, listener: Callable[[HomeEvent], None]) -> CALLBACK_TYPE:
        """Tell of each event at home, once `async_add_listener` has told who is home after it."""
        key = object()
        self._home_event_listeners[key] = listener

        @callback
        def remove() -> None:
            self._home_event_listeners.pop(key, None)

        return remove

    async def _async_read_everything(self) -> Places:
        return await self.coordinator.api.places()

    @callback
    def _worked(self, content: Places) -> None:
        super()._worked(content)
        entry = self.coordinator.config_entry
        async_update_place_devices(
            self._hass, entry, self.coordinator.data.connection.family_id, content.names
        )
        async_update_home_place_issues(self._hass, entry, content)

    @callback
    def _forget(self) -> None:
        super()._forget()
        self._take_over()
        entry = self.coordinator.config_entry
        async_update_place_devices(
            self._hass, entry, self.coordinator.data.connection.family_id, {}
        )
        async_delete_home_place_issues(self._hass, entry)

    @callback
    def _on_event(self, event: LiveEvent) -> None:
        # The read after the event is the one to judge it with.
        self._stop_waiting_to_take_over()
        super()._on_event(event)

    @callback
    def _tell_of_events(self, events: Iterable[LiveEvent]) -> None:
        super()._tell_of_events(events)
        who_is_home = self.who_is_home
        if self.home_place_id is None or who_is_home is None:
            self._take_over()
            return
        for event in self._home_events.judge(
            self.home_place_id, events, who_is_home, time.monotonic()
        ):
            for listener in list(self._home_event_listeners.values()):
                listener(event)
        if not self._last_read_worked:
            return
        if self._home_events.explains(who_is_home):
            self._take_over()
        else:
            self._wait_to_take_over()

    @callback
    def _take_over(self) -> None:
        self._stop_waiting_to_take_over()
        self._home_events.take_over(self.who_is_home, time.monotonic())

    @callback
    def _wait_to_take_over(self) -> None:
        self._stop_waiting_to_take_over()
        self._cancel_take_over = async_call_later(
            self._hass, WAIT_FOR_MORE_EVENTS_SECONDS, self._no_event_came
        )

    @callback
    def _no_event_came(self, _now: datetime) -> None:
        self._cancel_take_over = None
        if self.coordinator.holds_events_back:
            self._wait_to_take_over()
        else:
            self._take_over()

    @callback
    def _stop_waiting_to_take_over(self) -> None:
        if self._cancel_take_over is not None:
            self._cancel_take_over()
            self._cancel_take_over = None
