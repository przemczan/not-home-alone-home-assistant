"""The API of a NotHomeAlone server, as a connection uses it."""

import asyncio
import json
from collections.abc import Callable, Mapping
from datetime import date, timedelta
from http import HTTPStatus
from typing import Any
from urllib.parse import quote
from uuid import uuid4

from aiohttp import (
    ClientConnectorCertificateError,
    ClientError,
    ClientResponse,
    ClientSession,
    ClientTimeout,
    ClientWebSocketResponse,
    ClientWSTimeout,
    WSServerHandshakeError,
)

from .calendar import MOST_DAYS_AT_ONCE, Occurrence, occurrences_from_answer
from .clock import ServerClock
from .errors import (
    CannotReachServerError,
    CertificateNotTrustedError,
    LiveEventsBlockedError,
    ModuleSwitchedOffError,
    NoNotHomeAloneServerError,
    NotConfirmedError,
    PermissionMissingError,
    ServerError,
    ServerTooOldError,
    TokenRefusedError,
    TooManyRequestsError,
    UnexpectedAnswerError,
)
from .models import Member, Meta, ThisConnection, members_from_answer
from .notifications import NewNotification
from .places import Places
from .shopping_list import ShoppingList, ShoppingListDetails, shopping_lists_from_answer
from .tasks import NewTask, Task, tasks_from_answer

ANSWER_TIMEOUT_SECONDS = 10
RETRY_AFTER_WHEN_NOT_SAID_SECONDS = 60
# Before the second and the third try of something the server didn't confirm.
WAITS_BETWEEN_TRIES_SECONDS = (1.0, 3.0)

_JSON = "application/json"
_PROBLEM = "application/problem+json"
# What a proxy answers for a server that is down or starting.
_NOTHING_BEHIND_THE_PROXY = (
    HTTPStatus.BAD_GATEWAY,
    HTTPStatus.SERVICE_UNAVAILABLE,
    HTTPStatus.GATEWAY_TIMEOUT,
)


class NotHomeAloneApi:
    """Asks one server with one token.

    Once the server refused the token, it isn't called again: every later call fails at once.
    """

    def __init__(
        self,
        session: ClientSession,
        address: str,
        token: str,
        *,
        on_token_refused: Callable[[], None] | None = None,
    ) -> None:
        """Take a tidied address, a token, and whom to tell when the token is refused."""
        self.clock = ServerClock()
        self._session = session
        self._address = address
        self._token = token
        self._on_token_refused = on_token_refused
        self._token_refused = False

    async def meta(self) -> Meta:
        """Ask what the server is, without sending the token."""
        try:
            return Meta.from_answer(await self._get("/api/meta", with_token=False))
        except (UnexpectedAnswerError, PermissionMissingError) as error:
            raise NoNotHomeAloneServerError("No NotHomeAlone server answers") from error

    async def this_connection(self) -> ThisConnection:
        """Ask whose token this is and what it may reach."""
        try:
            answer = await self._get("/api/v1/integrations/this-connection")
        except UnexpectedAnswerError as error:
            if error.problem != "not-found":
                raise
        else:
            return ThisConnection.from_answer(answer)
        raise ServerTooOldError((await self.meta()).release)

    async def members(self) -> tuple[Member, ...]:
        """Ask who is in the family."""
        return members_from_answer(await self._get("/api/v1/integrations/members"))

    async def occurrences(
        self, first_day: date, last_day: date, time_zone: str
    ) -> tuple[Occurrence, ...]:
        """Ask what is in the calendar from one day to another, both included.

        The days are those of the time zone. A period longer than one request may ask for is read
        in parts, and what goes on over two parts comes once.
        """
        found: dict[Occurrence, None] = {}
        start = first_day
        while start <= last_day:
            end = min(last_day, start + timedelta(days=MOST_DAYS_AT_ONCE - 1))
            answer = await self._get(
                "/api/v1/calendar/occurrences",
                query={"from": start.isoformat(), "to": end.isoformat(), "timeZone": time_zone},
            )
            found |= dict.fromkeys(occurrences_from_answer(answer))
            start = end + timedelta(days=1)
        return tuple(found)

    async def shopping_lists(self) -> tuple[ShoppingList, ...]:
        """Ask for the shared lists, archived ones included."""
        return shopping_lists_from_answer(await self._get("/api/v1/shopping-list/lists"))

    async def shopping_list(self, list_id: str) -> ShoppingListDetails | None:
        """Ask for a list with its items, or None when it is gone."""
        answer = await self._get_unless_gone(
            f"/api/v1/shopping-list/lists/{quote(list_id, safe='')}"
        )
        return None if answer is None else ShoppingListDetails.from_answer(answer)

    async def open_tasks(self) -> tuple[Task, ...]:
        """Ask for the shared tasks that are open or wait for approval."""
        return tasks_from_answer(await self._get("/api/v1/tasks", query={"view": "all"}))

    async def task(self, task_id: str) -> Task | None:
        """Ask for a task, or None when it is gone."""
        answer = await self._get_unless_gone(f"/api/v1/tasks/{quote(task_id, safe='')}")
        return None if answer is None else Task.from_answer(answer)

    async def places(self) -> Places:
        """Ask for the ticked places, and who of the members who chose it is at each."""
        answer = await self._get_unless_gone("/api/v1/integrations/places")
        if answer is not None:
            return Places.from_answer(answer)
        # Only a server from before this has no such route.
        return Places.from_older_server(await self._get("/api/v1/integrations/home-or-away"))

    async def send_notification(self, notification: NewNotification) -> None:
        """Send members a notification under the connection's name."""
        await self._do_once(
            "/api/v1/integrations/notifications",
            notification.as_request(),
            done=HTTPStatus.NO_CONTENT,
        )

    async def create_task(self, task: NewTask) -> None:
        """Create a shared task under the connection's name."""
        await self._do_once(
            "/api/v1/integrations/tasks", task.as_request(), done=HTTPStatus.CREATED
        )

    async def open_live_events(self) -> ClientWebSocketResponse:
        """Open the socket of the live events. Pings are left to whoever reads it."""
        try:
            async with asyncio.timeout(ANSWER_TIMEOUT_SECONDS):
                return await self._session.ws_connect(
                    f"{self._address}/api/v1/events",
                    headers=self._authorization(),
                    autoping=False,
                    timeout=ClientWSTimeout(ws_close=2),
                )
        except WSServerHandshakeError as error:
            status = error.status
        except (ClientError, TimeoutError) as error:
            raise CannotReachServerError("The live events can't be reached") from error
        # Out of the `except`, as that error holds the request with the token in it.
        if status == HTTPStatus.UNAUTHORIZED:
            raise self.token_refused()
        raise LiveEventsBlockedError(f"The live events didn't open ({status})")

    def token_refused(self) -> TokenRefusedError:
        """Stop calling the server and tell why, as an error to raise."""
        if not self._token_refused:
            self._token_refused = True
            if self._on_token_refused is not None:
                self._on_token_refused()
        return TokenRefusedError("The server refused the token")

    def _authorization(self) -> dict[str, str]:
        # Anything else can't be in a header, and no token of the server has it.
        if not self._token or not self._token.isascii() or not self._token.isprintable():
            raise self.token_refused()
        if self._token_refused:
            raise TokenRefusedError("The server refused the token before")
        return {"Authorization": f"Bearer {self._token}"}

    async def _get_unless_gone(self, path: str) -> Any | None:
        """Ask for one thing, and give None when there is no such thing any more."""
        try:
            return await self._get(path)
        except UnexpectedAnswerError as error:
            if error.problem == "not-found":
                return None
            raise

    async def _do_once(self, path: str, body: Mapping[str, Any], *, done: HTTPStatus) -> None:
        """Have something done, and ask again when the answer is lost.

        Every try has the same key, by which the server knows what it did already.
        """
        idempotency_key = {"Idempotency-Key": str(uuid4())}
        for wait in (*WAITS_BETWEEN_TRIES_SECONDS, None):
            try:
                await self._request("POST", path, body=body, headers=idempotency_key, expected=done)
            except ServerError as error:
                if not _may_be_done(error):
                    raise
                if wait is None:
                    raise NotConfirmedError("The server didn't confirm it") from error
                await asyncio.sleep(wait)
            else:
                return

    async def _get(
        self, path: str, *, query: Mapping[str, str] | None = None, with_token: bool = True
    ) -> Any:
        return await self._request("GET", path, query=query, with_token=with_token)

    async def _request(  # noqa: PLR0913 - each is a part of an HTTP request
        self,
        method: str,
        path: str,
        *,
        query: Mapping[str, str] | None = None,
        body: Mapping[str, Any] | None = None,
        headers: Mapping[str, str] | None = None,
        with_token: bool = True,
        expected: HTTPStatus = HTTPStatus.OK,
    ) -> Any:
        authorization = self._authorization() if with_token else {}
        try:
            async with self._session.request(
                method,
                f"{self._address}{path}",
                params=query,
                json=body,
                headers={**(headers or {}), **authorization},
                allow_redirects=False,
                timeout=ClientTimeout(total=ANSWER_TIMEOUT_SECONDS),
            ) as response:
                answer = await response.read()
        except ClientConnectorCertificateError as error:
            raise CertificateNotTrustedError("The certificate isn't trusted") from error
        except (ClientError, TimeoutError) as error:
            raise CannotReachServerError("The server can't be reached") from error
        return self._read(response, answer, with_token=with_token, expected=expected)

    def _read(
        self, response: ClientResponse, body: bytes, *, with_token: bool, expected: HTTPStatus
    ) -> Any:
        """Read an answer, or raise what it says went wrong."""
        status = response.status
        answer = _json(body) if response.content_type in (_JSON, _PROBLEM) else None
        if answer is not None:
            self.clock.set_from(response.headers.get("Date"))
        if status == expected and (answer is not None or expected == HTTPStatus.NO_CONTENT):
            return answer
        problem = _problem_name(answer)
        if status == HTTPStatus.UNAUTHORIZED and with_token:
            raise self.token_refused()
        if status == HTTPStatus.FORBIDDEN:
            raise PermissionMissingError(problem)
        if problem == "module-switched-off":
            raise ModuleSwitchedOffError("The family switched the module off")
        if status == HTTPStatus.TOO_MANY_REQUESTS:
            raise TooManyRequestsError(_retry_after(response))
        if status in _NOTHING_BEHIND_THE_PROXY:
            raise CannotReachServerError(f"The server isn't up ({status})")
        raise UnexpectedAnswerError(
            "Not an answer of the API", status=status, problem=problem, reasons=_reasons(answer)
        )


def _may_be_done(error: ServerError) -> bool:
    """Tell whether the server may have done what it was asked, though it didn't say so."""
    if isinstance(error, UnexpectedAnswerError):
        return error.status is not None and error.status >= HTTPStatus.INTERNAL_SERVER_ERROR
    return isinstance(error, CannotReachServerError)


def _json(body: bytes) -> Any:
    try:
        return json.loads(body)
    except ValueError:
        return None


def _problem_name(answer: Any) -> str | None:
    """Give the last part of a problem's `type`, such as `not-found`."""
    problem_type = answer.get("type") if isinstance(answer, dict) else None
    if not isinstance(problem_type, str) or not problem_type.startswith("/problems/"):
        return None
    return problem_type.removeprefix("/problems/")


def _reasons(answer: Any) -> tuple[str, ...]:
    """Give a problem's `reasons`, which are in English."""
    reasons = answer.get("reasons") if isinstance(answer, dict) else None
    if not isinstance(reasons, list):
        return ()
    return tuple(reason for reason in reasons if isinstance(reason, str))


def _retry_after(response: ClientResponse) -> float:
    try:
        return max(1.0, float(int(response.headers["Retry-After"])))
    except KeyError, ValueError:
        return RETRY_AFTER_WHEN_NOT_SAID_SECONDS
