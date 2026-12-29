"""One connected family: what everything else in the integration stands on.

It reads what the connection may reach and the members, holds the live events, and tells the other
parts what happens (docs/staying-up-to-date.md).
"""

import asyncio
import logging
from collections.abc import Awaitable, Callable, Iterable
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_ADDRESS, CONF_TOKEN
from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import (
    TimestampDataUpdateCoordinator,
    UpdateFailed,
)
from homeassistant.util import dt as dt_util

from .const import DOMAIN, NAME, REGULAR_REFRESH
from .devices import async_update_devices
from .messages import SOMETHING_WENT_WRONG, message_for
from .server.api import NotHomeAloneApi
from .server.errors import ServerError, TokenRefusedError, TooManyRequestsError
from .server.event_types import event_types_for
from .server.live_events import LiveEvents
from .server.models import CatchUp, LiveEvent, Member, ThisConnection
from .server.waits import GrowingWaits
from .shared_module import SharedModule
from .shared_modules import SharedCalendar, SharedOpenTasks, SharedShoppingLists
from .shared_places import SharedPlaces

_LOGGER = logging.getLogger(__name__)

type NotHomeAloneConfigEntry = ConfigEntry[FamilyCoordinator]


@dataclass(frozen=True, slots=True)
class Family:
    """What the regular refresh reads."""

    connection: ThisConnection
    members: tuple[Member, ...]

    def name_of(self, member_id: str | None) -> str | None:
        """Give a member's name, or None for nobody and for someone who left the family."""
        return next(
            (member.display_name for member in self.members if member.id == member_id), None
        )


class FamilyCoordinator(TimestampDataUpdateCoordinator[Family]):
    """Keeps one family up to date, and is where the other parts get everything from.

    - `api` is what they read and do things with. When the server refuses the token there, a new
      one is asked for, whoever made the call.
    - `data` says what the connection may reach. `async_add_listener` tells when that, the members
      or `available` changed. A part whose read is refused for a missing permission calls
      `async_request_refresh`.
    - `calendar`, `shopping_lists`, `open_tasks` and `places` hold what is shown.
    - `async_subscribe_events` and `async_subscribe_refetch` tell what happens on the server.
    """

    config_entry: NotHomeAloneConfigEntry

    def __init__(self, hass: HomeAssistant, entry: NotHomeAloneConfigEntry) -> None:
        """Take the family's set-up."""
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=NAME,
            update_interval=REGULAR_REFRESH,
            always_update=False,
        )
        self.api = NotHomeAloneApi(
            async_get_clientsession(hass),
            entry.data[CONF_ADDRESS],
            entry.data[CONF_TOKEN],
            on_token_refused=self._on_token_refused,
        )
        self.live_events = LiveEvents(self.api, self, frozenset())
        self.last_catch_up: CatchUp | None = None
        self.last_refetch_time: datetime | None = None
        self._live_events_lost = False
        self._refetching: asyncio.Task[None] | None = None
        self._held_events: list[LiveEvent] = []
        self._event_subscribers: dict[object, tuple[frozenset[str], Callable[[LiveEvent], None]]]
        self._event_subscribers = {}
        self._refetch_subscribers: dict[object, Callable[[], Awaitable[None]]] = {}
        self.calendar = SharedCalendar(self)
        self.shopping_lists = SharedShoppingLists(self)
        self.open_tasks = SharedOpenTasks(self)
        self.places = SharedPlaces(self)

    @property
    def shared_modules(self) -> tuple[SharedModule[Any], ...]:
        """Everything that is held of what the connection may reach."""
        return (self.calendar, self.shopping_lists, self.open_tasks, self.places)

    @property
    def available(self) -> bool:
        """Whether what is known is up to date. Entities are unavailable while it isn't."""
        return self.last_update_success and not self._live_events_lost

    @property
    def holds_events_back(self) -> bool:
        """Whether events wait, as what is known isn't up to date or is being read again."""
        return self._refetching is not None or not self.available

    @callback
    def async_start(self) -> None:
        """Start the live events and the regular refresh, until the set-up is unloaded."""
        # The base refreshes regularly only while someone listens, and members need no entity.
        self.config_entry.async_on_unload(self.async_add_listener(lambda: None))
        for module in self.shared_modules:
            module.async_start()
        self.config_entry.async_create_background_task(
            self.hass, self.live_events.run(), f"{DOMAIN} live events"
        )

    @callback
    def async_subscribe_events(
        self, event_types: Iterable[str], action: Callable[[LiveEvent], None]
    ) -> CALLBACK_TYPE:
        """Tell of each event of these types, in the order they happened.

        While `available` is off they wait, and come once it is written as on again.
        """
        return _add(self._event_subscribers, (frozenset(event_types), action))

    @callback
    def async_subscribe_refetch(self, refetch: Callable[[], Awaitable[None]]) -> CALLBACK_TYPE:
        """Have everything read again whenever events may have been missed.

        A part whose read fails deals with that itself.
        """
        return _add(self._refetch_subscribers, refetch)

    @callback
    def async_update_listeners(self) -> None:
        """Tell the other parts what changed, and only then of the events that waited for it."""
        super().async_update_listeners()
        self._pass_on_held_events()

    def age_of(self, moment: datetime) -> timedelta | None:
        """Tell how long ago it was by the server's clock, or None when that isn't known."""
        return self.api.clock.age_of(moment)

    async def _async_setup(self) -> None:
        """Make sure that the token goes to a NotHomeAlone server."""
        try:
            await self.api.meta()
        except ServerError as error:
            raise self._failed(error) from error

    async def _async_update_data(self) -> Family:
        """Read what the connection may reach and who is in the family."""
        try:
            connection = await self.api.this_connection()
            members = await self.api.members()
        except ServerError as error:
            raise self._failed(error) from error
        async_update_devices(self.hass, self.config_entry, connection, members)
        await self.live_events.subscribe_to(event_types_for(connection))
        return Family(connection, members)

    def _failed(self, error: ServerError) -> UpdateFailed | ConfigEntryAuthFailed:
        """Say what went wrong in the words of the form."""
        message = message_for(error, self.config_entry.data[CONF_ADDRESS])
        # That message sends to the log. Once is enough, however often it is tried again.
        if message.key == SOMETHING_WENT_WRONG and self.last_update_success:
            _LOGGER.error("The NotHomeAlone server can't be read: %s", error)
        if isinstance(error, TokenRefusedError):
            return ConfigEntryAuthFailed(
                translation_domain=DOMAIN,
                translation_key=message.key,
                translation_placeholders=message.placeholders,
            )
        return UpdateFailed(
            translation_domain=DOMAIN,
            translation_key=message.key,
            translation_placeholders=message.placeholders,
            retry_after=error.retry_after if isinstance(error, TooManyRequestsError) else None,
        )

    @callback
    def _on_token_refused(self) -> None:
        """Ask for a new token, whichever call was refused.

        The refresh fails without calling the server, and Home Assistant does the rest.
        """
        self.config_entry.async_create_background_task(
            self.hass, self.async_refresh(), f"{DOMAIN} token refused", eager_start=False
        )

    @callback
    def live_events_subscribed(self, catch_up: CatchUp) -> None:
        """Read everything again, as nothing tells what changed before the subscription."""
        self.last_catch_up = catch_up
        self._stop_refetching()
        self._refetching = self.config_entry.async_create_background_task(
            self.hass, self._async_refetch(), f"{DOMAIN} refetch", eager_start=False
        )

    @callback
    def live_event(self, event: LiveEvent) -> None:
        """Pass an event on, or hold it until what is known is up to date."""
        self._held_events.append(event)
        self._pass_on_held_events()

    @callback
    def live_events_lost(self) -> None:
        """Make everything unavailable, as what is known may be out of date."""
        self._stop_refetching()
        if self._live_events_lost:
            return
        self._live_events_lost = True
        _LOGGER.warning("The live updates of the NotHomeAlone server are lost, trying again")
        self.async_update_listeners()

    @callback
    def _stop_refetching(self) -> None:
        if self._refetching is not None:
            self._refetching.cancel()
            self._refetching = None

    async def _async_refetch(self) -> None:
        """Read everything again, then make it available, and only then pass the events on."""
        waits = GrowingWaits()
        await self.async_refresh()
        while not self.last_update_success:
            if isinstance(self.last_exception, ConfigEntryAuthFailed):
                return
            retry_after = getattr(self.last_exception, "retry_after", None)
            await asyncio.sleep(retry_after or waits.next())
            await self.async_refresh()
        for result in await asyncio.gather(
            *(refetch() for refetch in self._refetch_subscribers.values()), return_exceptions=True
        ):
            if isinstance(result, Exception):
                _LOGGER.error("Reading everything again failed", exc_info=result)
        self.last_refetch_time = dt_util.utcnow()
        self._refetching = None
        if self._live_events_lost:
            self._live_events_lost = False
            _LOGGER.info("The live updates of the NotHomeAlone server are back")
            self.async_update_listeners()
        self._pass_on_held_events()

    @callback
    def _pass_on_held_events(self) -> None:
        if self.holds_events_back:
            return
        held, self._held_events = self._held_events, []
        for event in held:
            self._pass_on(event)

    @callback
    def _pass_on(self, event: LiveEvent) -> None:
        for event_types, action in list(self._event_subscribers.values()):
            if event.type not in event_types:
                continue
            try:
                action(event)
            except Exception:
                _LOGGER.exception("Handling a live event failed (%s)", event.type)


def _add[SubscriberT](
    subscribers: dict[object, SubscriberT], subscriber: SubscriberT
) -> CALLBACK_TYPE:
    """Add a subscriber, and give what takes it away."""
    key = object()
    subscribers[key] = subscriber

    @callback
    def remove() -> None:
        subscribers.pop(key, None)

    return remove
