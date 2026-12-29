"""What the integration holds of one module or of the places, and when that is read again.

docs/staying-up-to-date.md says when, and docs/connecting.md#what-it-may-reach what is left out.
"""

import asyncio
import logging
from abc import ABC, abstractmethod
from collections.abc import Callable, Coroutine, Iterable
from datetime import datetime
from typing import TYPE_CHECKING, Any

from homeassistant.core import CALLBACK_TYPE, callback
from homeassistant.helpers.event import (
    async_call_later,
    async_track_time_change,
    async_track_time_interval,
)

from .const import DOMAIN, MODULE_REFRESH, REGULAR_REFRESH, WAIT_FOR_MORE_EVENTS_SECONDS
from .server.errors import (
    ModuleSwitchedOffError,
    PermissionMissingError,
    ServerError,
    TokenRefusedError,
    TooManyRequestsError,
)
from .server.models import LiveEvent

if TYPE_CHECKING:
    from .coordinator import FamilyCoordinator

_LOGGER = logging.getLogger(__name__)


class SharedModule[ContentT](ABC):
    """The shared items of one module, or the places, which stand for one too.

    `content` is None until it was read, and while the module is `missing`. A read that failed
    leaves it as it was, and turns `available` off.
    """

    # The module's key on the server.
    key: str
    event_types: frozenset[str]
    # Whether it is read at each regular refresh, and not only when a read failed.
    read_at_regular_refresh = False
    # Whether an answer isn't used when an event came while it was read, as it may be from before.
    drops_answers_older_than_an_event = False

    def __init__(self, coordinator: FamilyCoordinator) -> None:
        """Take the family it is of."""
        self.coordinator = coordinator
        self.content: ContentT | None = None
        self._hass = coordinator.hass
        self._refused = False
        self._last_read_worked = True
        # Whether a read of only what changed isn't enough, as the last one didn't get through.
        self._incomplete = True
        self._events: list[LiveEvent] = []
        self._reading = asyncio.Lock()
        self._cancel_next_read: CALLBACK_TYPE | None = None
        self._told_to_wait = False
        self._listeners: dict[object, CALLBACK_TYPE] = {}
        self._event_listeners: dict[object, Callable[[LiveEvent], None]] = {}

    @property
    def missing(self) -> bool:
        """Whether the connection may not view the module, or the family switched it off."""
        return self._refused or not self._given

    @property
    def available(self) -> bool:
        """Whether `content` is up to date."""
        return self.coordinator.available and self._last_read_worked and self.content is not None

    @property
    def _given(self) -> bool:
        return self.key in self.coordinator.data.connection.modules

    @callback
    def async_start(self) -> None:
        """Keep it up to date until the family's set-up is unloaded.

        The first read comes with the first subscription to the live events.
        """
        for stop in (
            self.coordinator.async_add_listener(self._on_family_changed),
            self.coordinator.async_subscribe_events(self.event_types, self._on_event),
            self.coordinator.async_subscribe_refetch(self.async_read_everything),
            async_track_time_interval(self._hass, self._on_regular_refresh, REGULAR_REFRESH),
            async_track_time_interval(self._hass, self._read_everything_again, MODULE_REFRESH),
            async_track_time_change(
                self._hass, self._read_everything_again, hour=0, minute=0, second=0
            ),
            self._stop_waiting,
        ):
            self.coordinator.config_entry.async_on_unload(stop)

    @callback
    def async_add_listener(self, listener: CALLBACK_TYPE) -> CALLBACK_TYPE:
        """Tell of each read, and when the family's members or its availability change."""
        key = object()
        self._listeners[key] = listener

        @callback
        def remove() -> None:
            self._listeners.pop(key, None)

        return remove

    @callback
    def async_add_event_listener(self, listener: Callable[[LiveEvent], None]) -> CALLBACK_TYPE:
        """Tell of each event once a read that came after it is over, whether it worked or not.

        By then `async_add_listener` has told of that read.
        """
        key = object()
        self._event_listeners[key] = listener

        @callback
        def remove() -> None:
            self._event_listeners.pop(key, None)

        return remove

    async def async_read_everything(self) -> None:
        """Read all of it again."""
        await self._async_read(everything=True)

    @abstractmethod
    async def _async_read_everything(self) -> ContentT:
        """Read all of it."""

    async def _async_read_changed(
        self, _content: ContentT, _events: Iterable[LiveEvent]
    ) -> ContentT:
        """Read what the events tell of, which is all of it unless a module knows better."""
        return await self._async_read_everything()

    async def _async_read(self, *, everything: bool) -> None:
        async with self._reading:
            if not self._given:
                self._forget()
                self._tell_listeners()
                return
            if self._told_to_wait:
                self._incomplete = True
                return
            events, self._events = self._events, []
            content = self.content
            everything = everything or self._incomplete
            # Until this read got through, also when it is cancelled halfway.
            self._incomplete = True
            try:
                if everything or content is None:
                    content = await self._async_read_everything()
                else:
                    content = await self._async_read_changed(content, events)
            except PermissionMissingError:
                self._refuse()
                # On its own, as it may end in a new subscription, which stops a refetch.
                self._run(self.coordinator.async_request_refresh())
            except ModuleSwitchedOffError:
                self._refuse()
            except ServerError as error:
                self._failed(error)
            except asyncio.CancelledError:
                # The connection was lost meanwhile. The read after it is the one for these.
                self._events = events + self._events
                raise
            else:
                if self.drops_answers_older_than_an_event and self._events:
                    # The event that came has the next read waiting already.
                    self._events = events + self._events
                    return
                self._worked(content)
            self._tell_listeners()
            if not self.missing:
                self._tell_of_events(events)

    @callback
    def _worked(self, content: ContentT) -> None:
        if not self._last_read_worked:
            _LOGGER.info("The module %s can be read again", self.key)
        self.content = content
        self._refused = False
        self._last_read_worked = True
        self._incomplete = False

    @callback
    def _failed(self, error: ServerError) -> None:
        # A refused token is told of by the family's own refresh.
        if self._last_read_worked and not isinstance(error, TokenRefusedError):
            _LOGGER.warning("The module %s can't be read, trying again: %s", self.key, error)
        self._last_read_worked = False
        if isinstance(error, TooManyRequestsError):
            self._stop_waiting()
            self._told_to_wait = True
            self._read_after(error.retry_after)

    @callback
    def _refuse(self) -> None:
        self._refused = True
        self._forget()

    @callback
    def _forget(self) -> None:
        self.content = None
        self._incomplete = True
        self._last_read_worked = True
        self._events.clear()

    @callback
    def _on_family_changed(self) -> None:
        if not self._given:
            self._refused = False
            self._forget()
        self._tell_listeners()

    @callback
    def _on_event(self, event: LiveEvent) -> None:
        self._events.append(event)
        self._read_after(WAIT_FOR_MORE_EVENTS_SECONDS)

    @callback
    def _read_after(self, seconds: float) -> None:
        """Read once the time has passed, unless a read is waiting already."""
        if self._cancel_next_read is None:
            self._cancel_next_read = async_call_later(self._hass, seconds, self._waited)

    @callback
    def _waited(self, _now: datetime) -> None:
        self._cancel_next_read = None
        self._told_to_wait = False
        self._run(self._async_read(everything=False))

    @callback
    def _stop_waiting(self) -> None:
        if self._cancel_next_read is not None:
            self._cancel_next_read()
            self._cancel_next_read = None

    @callback
    def _on_regular_refresh(self, _now: datetime) -> None:
        if self._given and (self._incomplete or self.read_at_regular_refresh):
            self._run(self.async_read_everything())

    @callback
    def _read_everything_again(self, _now: datetime) -> None:
        self._run(self.async_read_everything())

    @callback
    def _run(self, work: Coroutine[Any, Any, None]) -> None:
        self.coordinator.config_entry.async_create_background_task(
            self._hass, work, f"{DOMAIN} {self.key}"
        )

    @callback
    def _tell_listeners(self) -> None:
        for listener in list(self._listeners.values()):
            listener()

    @callback
    def _tell_of_events(self, events: Iterable[LiveEvent]) -> None:
        for event in events:
            for listener in list(self._event_listeners.values()):
                listener(event)
