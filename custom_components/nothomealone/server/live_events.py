"""The live events of a NotHomeAlone server (docs/staying-up-to-date.md)."""

import asyncio
import json
import logging
import time
from collections import deque
from dataclasses import dataclass, replace
from typing import Any, Protocol

from aiohttp import ClientWebSocketResponse, WSMsgType

from .api import ANSWER_TIMEOUT_SECONDS, NotHomeAloneApi
from .errors import (
    CannotReachServerError,
    LiveEventsBlockedError,
    ServerError,
    TokenRefusedError,
    UnexpectedAnswerError,
)
from .models import CatchUp, LiveEvent, Subscribed
from .waits import GrowingWaits

# The server pings every 30 seconds, so this is two pings and a half.
SILENCE_SECONDS = 75
# A subscription that held this long worked: when it ends, it is tried again at once.
LASTING_SECONDS = 10
# How often the place in the stream is asked for, well within the 30 minutes the server can replay.
PLACE_SECONDS = 10 * 60
TOKEN_ENDED_CLOSE_CODE = 4401

_LOGGER = logging.getLogger(__name__)


class LiveEventsListener(Protocol):
    """Whom the live events are for."""

    def live_events_subscribed(self, catch_up: CatchUp) -> None:
        """Hear that events come from now on, so that everything is to be read again.

        With `CatchUp.REPLAYED` the missed events come next, as any other.
        """

    def live_event(self, event: LiveEvent) -> None:
        """Hear of an event of a type that was asked for."""

    def live_events_lost(self) -> None:
        """Hear that events don't come, after the try that is made at once failed too."""


@dataclass(frozen=True, slots=True)
class _Place:
    """The last event seen, by its stream and sequence."""

    stream_id: str
    sequence: int

    def at_least(self, sequence: int) -> _Place:
        return replace(self, sequence=max(self.sequence, sequence))


class LiveEvents:
    """Holds one socket open, and opens it again when it is lost."""

    def __init__(
        self, api: NotHomeAloneApi, listener: LiveEventsListener, event_types: frozenset[str]
    ) -> None:
        """Take the server, whom to tell, and the types of events to ask for."""
        self._api = api
        self._listener = listener
        self._event_types = event_types
        self._socket: ClientWebSocketResponse | None = None
        # For each subscription without its answer yet: whether the listener is to hear of it.
        self._unanswered: deque[bool] = deque()
        self._subscribed_since: float | None = None
        self._place: _Place | None = None
        self._place_asked_at = 0.0
        self._replayed_through = 0

    @property
    def subscribed(self) -> bool:
        """Whether events come now."""
        return self._subscribed_since is not None

    async def subscribe_to(self, event_types: frozenset[str]) -> None:
        """Ask for these types from now on, on the open socket too."""
        if event_types == self._event_types:
            return
        self._event_types = event_types
        if self._socket is not None:
            try:
                await self._subscribe(self._socket, tell_listener=True)
            except ConnectionError:
                _LOGGER.debug("The live events were lost meanwhile, so the next socket asks")

    async def run(self) -> None:
        """Listen until cancelled, or until the server refuses the token."""
        waits = GrowingWaits()
        while True:
            try:
                lasted = await self._listen_once()
            except TokenRefusedError:
                self._listener.live_events_lost()
                return
            if lasted:
                waits.start_over()
                continue
            self._listener.live_events_lost()
            await asyncio.sleep(waits.next())

    async def _listen_once(self) -> bool:
        """Listen on one socket until it is lost, and tell whether it had lasted."""
        subscribed_since: float | None = None
        try:
            async with await self._api.open_live_events() as socket:
                self._socket = socket
                try:
                    await self._subscribe(socket, resume=self._place, tell_listener=True)
                    await self._read(socket)
                finally:
                    subscribed_since = self._subscribed_since
                    self._socket = None
                    self._subscribed_since = None
                    self._unanswered.clear()
        except TokenRefusedError:
            raise
        except (ServerError, ConnectionError, TimeoutError) as error:
            _LOGGER.debug("The live events were lost: %s %s", type(error).__name__, error)
        return subscribed_since is not None and _seconds_since(subscribed_since) >= LASTING_SECONDS

    async def _read(self, socket: ClientWebSocketResponse) -> None:
        while True:
            message = await socket.receive(
                SILENCE_SECONDS if self.subscribed else ANSWER_TIMEOUT_SECONDS
            )
            if message.type is WSMsgType.TEXT:
                self._on_message(_parse(message.data))
            elif message.type is WSMsgType.PING:
                await socket.pong(message.data)
                await self._on_ping(socket)
            elif socket.closed:
                if socket.close_code == TOKEN_ENDED_CLOSE_CODE:
                    raise self._api.token_refused()
                raise CannotReachServerError(f"The socket closed ({socket.close_code})")

    async def _subscribe(
        self, socket: ClientWebSocketResponse, *, resume: _Place | None = None, tell_listener: bool
    ) -> None:
        self._place_asked_at = time.monotonic()
        self._unanswered.append(tell_listener)
        await _send_subscription(socket, self._event_types, resume)

    def _on_message(self, message: dict[str, Any]) -> None:
        match message.get("type"):
            case "subscribed":
                self._on_subscribed(Subscribed.from_answer(message))
            case "event":
                self._on_event(message)
            case "refused":
                raise UnexpectedAnswerError("The server refused the subscription")

    def _on_subscribed(self, answer: Subscribed) -> None:
        tell_listener = self._unanswered.popleft() if self._unanswered else False
        if self._subscribed_since is None:
            self._subscribed_since = time.monotonic()
        if answer.catch_up is CatchUp.REPLAYED and self._place is not None:
            # The missed events are still to come, so a socket lost before them asks for them again.
            self._replayed_through = answer.sequence
        else:
            self._place = _Place(answer.stream_id, answer.sequence)
            self._replayed_through = answer.sequence
        if tell_listener:
            self._listener.live_events_subscribed(answer.catch_up)

    def _on_event(self, message: dict[str, Any]) -> None:
        try:
            event = LiveEvent.from_answer(message.get("event"))
        except UnexpectedAnswerError as error:
            _LOGGER.debug("A live event was left out: %s", error)
            return
        if event.sequence is not None and self._place is not None:
            self._place = self._place.at_least(event.sequence)
        if event.type in self._event_types:
            self._listener.live_event(event)

    async def _on_ping(self, socket: ClientWebSocketResponse) -> None:
        """Move the place on. What the server sent before the ping has all come by now."""
        if self._place is None:
            return
        self._place = self._place.at_least(self._replayed_through)
        # The sequence counts events this connection never gets, so on a quiet day the place would
        # fall behind what the server can replay.
        if self.subscribed and _seconds_since(self._place_asked_at) >= PLACE_SECONDS:
            await self._subscribe(socket, tell_listener=False)


async def check_live_events(api: NotHomeAloneApi) -> None:
    """Open the live events once and subscribe, to tell whether they get through."""
    try:
        async with asyncio.timeout(ANSWER_TIMEOUT_SECONDS), await api.open_live_events() as socket:
            await _send_subscription(socket, frozenset(), None)
            while True:
                message = await socket.receive()
                if message.type is WSMsgType.TEXT:
                    Subscribed.from_answer(_parse(message.data))
                    return
                if socket.closed:
                    break
    except (CannotReachServerError, ConnectionError, TimeoutError) as error:
        raise LiveEventsBlockedError("The live events don't get through") from error
    if socket.close_code == TOKEN_ENDED_CLOSE_CODE:
        raise api.token_refused()
    raise LiveEventsBlockedError("The live events closed at once")


async def _send_subscription(
    socket: ClientWebSocketResponse, event_types: frozenset[str], resume: _Place | None
) -> None:
    message: dict[str, Any] = {"type": "subscribe", "events": sorted(event_types)}
    if resume is not None:
        message["resume"] = {"streamId": resume.stream_id, "sequence": resume.sequence}
    await socket.send_json(message)


def _parse(text: str) -> dict[str, Any]:
    try:
        message = json.loads(text)
    except ValueError:
        message = None
    if not isinstance(message, dict):
        raise UnexpectedAnswerError("Not a message of the live events")
    return message


def _seconds_since(moment: float) -> float:
    return time.monotonic() - moment
