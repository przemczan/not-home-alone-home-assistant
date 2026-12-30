"""A NotHomeAlone server for the tests, with the real API and socket on a real port.

Its answers follow NotHomeAlone's `packages/contracts/src`: `platform.ts`, `integrations.ts`,
`problem.ts`, `live-updates/` and the `routes.ts` of each module. Its handling of
a subscription follows the server's `live-updates/event-stream.ts` and `replay-buffer.ts`.
"""

import asyncio
import json
from collections import Counter
from datetime import UTC, date, datetime, timedelta
from email.utils import format_datetime
from typing import Any
from uuid import uuid4
from zoneinfo import ZoneInfo

from aiohttp import WSMsgType, web

TOKEN = "nha_token_that_must_not_leak"
FAMILY_ID = "5b0c2f39-4a0e-4b57-9a55-0c1de3f7a001"
TOKEN_ENDED_CLOSE_CODE = 4401

ANNA = "member-anna"
OLEK = "member-olek"
HOME = "place-home"
SCHOOL = "place-school"


class FakeServer:
    """One family's server. Tests change its fields, and it answers accordingly."""

    def __init__(self) -> None:
        """Start as a server where everything works."""
        self.tokens = {TOKEN}
        self.release = "1.31.0"
        self.family_id = FAMILY_ID
        self.family_name: str | None = "The Kowalskis"
        self.members = {ANNA: "Anna", OLEK: "Olek"}
        self.modules = {"calendar": "view", "shopping-list": "view", "tasks": "view"}
        self.abilities = {"sendNotifications": True, "createTasks": True, "knowWhoIsHome": True}
        self.modules_switched_off: set[str] = set()
        # What the modules hold, as the API answers it. A list's items are by the list's id.
        self.occurrences: list[dict[str, Any]] = []
        self.shopping_lists: list[dict[str, Any]] = []
        self.shopping_items: dict[str, list[dict[str, Any]]] = {}
        self.tasks: list[dict[str, Any]] = []
        # The bodies of what it was asked to do and did, and each try's `Idempotency-Key`.
        self.notifications: list[dict[str, Any]] = []
        self.created_tasks: list[dict[str, Any]] = []
        self.idempotency_keys: list[str] = []
        self.members_without_tasks: set[str] = set()
        # How many of the next answers get lost on the way, after it did what it was asked.
        self.answers_to_lose = 0
        # What a server from before the places says: `home`, `away` or `unknown` for each member who
        # chose to share it.
        self.home_or_away: dict[str, str] = {}
        # The ticked places' names by id, and `at`, `not-at` or `unknown` by member and place. With
        # no places at all (None) it is a server from before them.
        self.places: dict[str, str] | None = {}
        self.members_at_places: dict[str, dict[str, str]] = {}
        # How far its clock is from this computer's.
        self.clock_ahead = timedelta()
        # What it answers instead, by path. A path that isn't there yet makes an older server.
        self.answers_instead: dict[str, web.Response] = {}
        self.answer_delays: dict[str, float] = {}
        self.sockets_get_through = True
        # How long it takes to answer a subscription.
        self.subscription_delay = 0.0

        self.requests: Counter[str] = Counter()
        self.requests_with_token: Counter[str] = Counter()
        self.occurrence_queries: list[dict[str, str]] = []
        self.subscriptions: list[dict[str, Any]] = []

        self._stream_id = str(uuid4())
        self._events: list[dict[str, Any]] = []
        self._sockets: dict[web.WebSocketResponse, frozenset[str]] = {}
        self._port = 0
        self._runner: web.AppRunner | None = None

    @property
    def address(self) -> str:
        """Where it answers."""
        return f"http://127.0.0.1:{self._port}"

    @property
    def subscribed_events(self) -> frozenset[str]:
        """What the only open socket is subscribed to."""
        (events,) = self._sockets.values()
        return events

    @property
    def open_sockets(self) -> int:
        """How many sockets have a subscription."""
        return len(self._sockets)

    def now(self) -> datetime:
        """Tell the time by its own clock."""
        return datetime.now(UTC) + self.clock_ahead

    async def start(self) -> None:
        """Listen, on the port it had before."""
        app = web.Application()
        app.router.add_get("/api/meta", self._meta)
        app.router.add_get("/api/v1/integrations/this-connection", self._this_connection)
        app.router.add_get("/api/v1/integrations/members", self._members)
        app.router.add_get("/api/v1/calendar/occurrences", self._occurrences)
        app.router.add_get("/api/v1/shopping-list/lists", self._shopping_lists)
        app.router.add_get("/api/v1/shopping-list/lists/{list_id}", self._shopping_list)
        app.router.add_get("/api/v1/tasks", self._tasks)
        app.router.add_get("/api/v1/tasks/{task_id}", self._task)
        app.router.add_get("/api/v1/integrations/home-or-away", self._home_or_away)
        app.router.add_get("/api/v1/integrations/places", self._places)
        app.router.add_get("/api/v1/events", self._live_events)
        app.router.add_post("/api/v1/integrations/notifications", self._send_notification)
        app.router.add_post("/api/v1/integrations/tasks", self._create_task)
        self._runner = web.AppRunner(app, shutdown_timeout=0.1)
        await self._runner.setup()
        site = web.TCPSite(self._runner, "127.0.0.1", self._port, reuse_address=True)
        await site.start()
        self._port = self._runner.addresses[0][1]

    async def stop(self) -> None:
        """Stop listening, and lose every socket."""
        if self._runner is not None:
            await self.drop_sockets()
            await self._runner.cleanup()
            self._runner = None

    async def restart(self) -> None:
        """Stop and start, which begins a new stream."""
        await self.stop()
        self._stream_id = str(uuid4())
        self._events = []
        await self.start()

    async def drop_sockets(self, code: int = 1001) -> None:
        """Close every socket."""
        for socket in list(self._sockets):
            self._sockets.pop(socket, None)
            await socket.close(code=code)

    async def end_token(self, token: str = TOKEN) -> None:
        """End the connection, as an admin does in the settings."""
        self.tokens.discard(token)
        await self.drop_sockets(TOKEN_ENDED_CLOSE_CODE)

    async def send_event(
        self, event_type: str, *, ago: timedelta = timedelta(), **ids: str
    ) -> dict[str, Any]:
        """Tell of a change, to whoever subscribed to it, and keep it for who comes back."""
        event = {
            "type": event_type,
            "sequence": len(self._events) + 1,
            "occurredAt": (self.now() - ago).isoformat().replace("+00:00", "Z"),
            **ids,
        }
        self._events.append(event)
        for socket, event_types in list(self._sockets.items()):
            if event_type in event_types:
                await socket.send_json({"type": "event", "event": event})
        return event

    async def send_raw(self, message: Any) -> None:
        """Send a message as it is to every socket, whatever they subscribed to."""
        for socket in list(self._sockets):
            await socket.send_str(message if isinstance(message, str) else json.dumps(message))

    async def ping(self) -> None:
        """Ping every socket, as the server does every 30 seconds."""
        for socket in list(self._sockets):
            await socket.ping()

    async def _answer(  # noqa: PLR0911 - one for each thing that can be wrong
        self,
        request: web.Request,
        answer: Any,
        *,
        public: bool = False,
        module: str | None = None,
        ability: str | None = None,
    ) -> web.Response:
        """Answer, or say that something isn't there when the answer is None."""
        path = request.path
        self.requests[path] += 1
        if "Authorization" in request.headers:
            self.requests_with_token[path] += 1
        await asyncio.sleep(self.answer_delays.get(path, 0))
        headers = {"Date": format_datetime(self.now(), usegmt=True)}
        if path in self.answers_instead:
            instead = self.answers_instead[path]
            return web.Response(
                status=instead.status, body=instead.body, headers={**instead.headers, **headers}
            )
        if not public and not self._lets_in(request):
            return problem(401, "sign-in-required", headers)
        if module is not None and self.modules.get(module, "none") == "none":
            return problem(403, "module-permission-too-low", headers)
        if ability is not None and not self.abilities[ability]:
            return problem(403, "connection-ability-needed", headers)
        if module in self.modules_switched_off:
            return problem(404, "module-switched-off", headers)
        if answer is None:
            return problem(404, "not-found", headers)
        return web.json_response(answer, headers=headers)

    def _lets_in(self, request: web.Request) -> bool:
        return request.headers.get("Authorization", "").removeprefix("Bearer ") in self.tokens

    async def _meta(self, request: web.Request) -> web.Response:
        answer = {"apiVersions": ["v1"], "release": self.release}
        return await self._answer(request, answer, public=True)

    async def _this_connection(self, request: web.Request) -> web.Response:
        return await self._answer(
            request,
            {
                "id": "connection-1",
                "name": "Home Assistant",
                "familyId": self.family_id,
                "familyName": self.family_name,
                "version": self.release,
                "modules": [
                    {"key": key, "permission": permission}
                    for key, permission in self.modules.items()
                ],
                "abilities": self.abilities,
            },
        )

    async def _members(self, request: web.Request) -> web.Response:
        members = [
            {"id": member_id, "displayName": name, "colour": "blue", "customColour": None}
            for member_id, name in self.members.items()
        ]
        return await self._answer(request, {"members": members})

    async def _occurrences(self, request: web.Request) -> web.Response:
        query = dict(request.query)
        assert query.keys() == {"from", "to", "timeZone"}
        self.occurrence_queries.append(query)
        first_day, last_day = (date.fromisoformat(query[name]) for name in ("from", "to"))
        assert timedelta() <= last_day - first_day < timedelta(days=400)
        zone = ZoneInfo(query["timeZone"])
        found = [
            occurrence
            for occurrence in self.occurrences
            if _day(occurrence, "start", zone) <= last_day
            and _day(occurrence, "end", zone) >= first_day
        ]
        return await self._answer(request, {"occurrences": found}, module="calendar")

    async def _shopping_lists(self, request: web.Request) -> web.Response:
        return await self._answer(request, {"lists": self.shopping_lists}, module="shopping-list")

    async def _shopping_list(self, request: web.Request) -> web.Response:
        list_id = request.match_info["list_id"]
        answer = next(
            (
                {"list": shopping_list, "items": self.shopping_items.get(list_id, [])}
                for shopping_list in self.shopping_lists
                if shopping_list["id"] == list_id
            ),
            None,
        )
        return await self._answer(request, answer, module="shopping-list")

    async def _tasks(self, request: web.Request) -> web.Response:
        assert dict(request.query) == {"view": "all"}
        return await self._answer(
            request,
            {
                "tasks": [task for task in self.tasks if task["status"] != "done"],
                "nextCursor": None,
            },
            module="tasks",
        )

    async def _task(self, request: web.Request) -> web.Response:
        task_id = request.match_info["task_id"]
        answer = next((task for task in self.tasks if task["id"] == task_id), None)
        return await self._answer(request, answer, module="tasks")

    async def _home_or_away(self, request: web.Request) -> web.Response:
        states = self.home_or_away
        return await self._answer(
            request,
            {
                "members": [
                    {"memberId": member_id, "state": state} for member_id, state in states.items()
                ],
                "everyoneOut": bool(states) and set(states.values()) == {"away"},
            },
            ability="knowWhoIsHome",
        )

    async def _places(self, request: web.Request) -> web.Response:
        if self.places is None:
            return await self._answer(request, None)
        answer = {
            "places": [
                {"id": place_id, "name": name, "icon": "other"}
                for place_id, name in self.places.items()
            ],
            "members": [
                {
                    "memberId": member_id,
                    "places": [
                        {"placeId": place_id, "state": states.get(place_id, "unknown")}
                        for place_id in self.places
                    ],
                }
                for member_id, states in self.members_at_places.items()
            ],
        }
        return await self._answer(request, answer, ability="knowWhoIsHome")

    async def _send_notification(self, request: web.Request) -> web.Response:
        refused = await self._answer(request, {}, ability="sendNotifications")
        if refused.status != 200:
            return refused
        body = await request.json()
        assert body.keys() >= {"title", "memberIds"}
        assert body.keys() <= {"title", "text", "memberIds"}
        unknown = set(body["memberIds"] or ()) - self.members.keys()
        if unknown:
            reasons = [f"memberIds: {member} isn't a member of the family" for member in unknown]
            return problem(422, "validation-failed", reasons=reasons)
        self._do_once(request, self.notifications, body)
        return web.Response(status=204)

    async def _create_task(self, request: web.Request) -> web.Response:
        refused = await self._answer(request, {}, module="tasks", ability="createTasks")
        if refused.status != 200:
            return refused
        body = await request.json()
        assert "title" in body
        assert body.keys() <= {
            "title",
            "description",
            "category",
            "priority",
            "assigneeId",
            "dueDate",
            "dueTime",
        }
        assignee = body.get("assigneeId")
        if assignee is not None and (
            assignee not in self.members or assignee in self.members_without_tasks
        ):
            return problem(422, "assignee-not-allowed")
        self._do_once(request, self.created_tasks, body)
        return web.json_response({"taskId": str(uuid4())}, status=201)

    def _do_once(
        self, request: web.Request, done: list[dict[str, Any]], body: dict[str, Any]
    ) -> None:
        """Do what is asked unless its key came before, and lose the answer when told to."""
        key = request.headers["Idempotency-Key"]
        if key not in self.idempotency_keys:
            done.append(body)
        self.idempotency_keys.append(key)
        if self.answers_to_lose:
            self.answers_to_lose -= 1
            assert request.transport is not None
            request.transport.abort()

    async def _live_events(self, request: web.Request) -> web.StreamResponse:
        if not self.sockets_get_through:
            return web.Response(status=400, text="No upgrade here")
        if not self._lets_in(request):
            return problem(401, "sign-in-required")
        socket = web.WebSocketResponse()
        await socket.prepare(request)
        try:
            async for message in socket:
                if message.type is WSMsgType.TEXT:
                    await self._subscribe(socket, json.loads(message.data))
        finally:
            self._sockets.pop(socket, None)
        return socket

    async def _subscribe(self, socket: web.WebSocketResponse, message: dict[str, Any]) -> None:
        assert message["type"] == "subscribe"
        assert message.keys() <= {"type", "events", "resume"}
        self.subscriptions.append(message)
        await asyncio.sleep(self.subscription_delay)
        self._sockets[socket] = frozenset(message["events"])
        resume = message.get("resume")
        missed: list[dict[str, Any]] = []
        if resume is None:
            catch_up = "none"
        elif resume["streamId"] != self._stream_id or resume["sequence"] > len(self._events):
            catch_up = "refetch-all"
        else:
            catch_up = "replayed"
            missed = self._events[resume["sequence"] :]
        await socket.send_json(
            {
                "type": "subscribed",
                "streamId": self._stream_id,
                "sequence": len(self._events),
                "events": sorted(message["events"]),
                "catchUp": catch_up,
            }
        )
        for event in missed:
            if event["type"] in message["events"]:
                await socket.send_json({"type": "event", "event": event})


def _day(occurrence: dict[str, Any], edge: str, zone: ZoneInfo) -> date:
    """Tell on which day of a zone an occurrence starts or ends."""
    if occurrence["allDay"]:
        return date.fromisoformat(occurrence[edge])
    return datetime.fromisoformat(occurrence[f"{edge}sAt"]).astimezone(zone).date()


def problem(
    status: int,
    name: str,
    headers: dict[str, str] | None = None,
    *,
    reasons: list[str] | None = None,
) -> web.Response:
    """Make an error as the API answers it (RFC 9457)."""
    body: dict[str, Any] = {"type": f"/problems/{name}", "title": name, "status": status}
    if reasons is not None:
        body["reasons"] = reasons
    return web.json_response(
        body,
        status=status,
        headers=headers,
        content_type="application/problem+json",
    )
