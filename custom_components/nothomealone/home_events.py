"""Who gets home and leaves, for the place picked as home.

The server tells only of arriving and leaving. "Everyone is out" and "First one home" are worked
out here, by the rules of NotHomeAlone's docs/integrations/decisions/0008-places-for-connections.md.
"""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum

from .server.models import LiveEvent
from .server.places import MEMBER_ARRIVED, MEMBER_LEFT, AtPlace

# With a last state that no answer confirmed for longer, everyone counts as unknown.
LAST_STATE_MAX_AGE_SECONDS = 10 * 60

type WhoIsHome = Mapping[str, AtPlace]


class HomeEventType(StrEnum):
    """What happens at home, by its name in Home Assistant."""

    GOT_HOME = "got_home"
    LEFT_HOME = "left_home"
    EVERYONE_OUT = "everyone_out"
    FIRST_ONE_HOME = "first_one_home"


@dataclass(frozen=True, slots=True)
class HomeEvent:
    """Something that happened at home. Everyone being out is about nobody in particular."""

    type: HomeEventType
    occurred_at: datetime
    member_id: str | None = None


def everyone_out(who_is_home: WhoIsHome) -> bool:
    """Tell whether someone shares it and everyone who does is out, which one unknown prevents."""
    return bool(who_is_home) and all(state is AtPlace.NOT_AT for state in who_is_home.values())


class HomeEvents:
    """Judges each event on who was home just before it.

    An answer may already hold what an event tells, so the state from before is kept here until
    `take_over` says that the events of an answer were judged, or that none comes.
    """

    def __init__(self) -> None:
        """Start without knowing who is home."""
        self._last: WhoIsHome | None = None
        self._confirmed_at = 0.0

    def explains(self, who_is_home: WhoIsHome) -> bool:
        """Tell whether an answer holds nothing that an event may still come for."""
        return self._last is None or self._last == who_is_home

    def take_over(self, who_is_home: WhoIsHome | None, now: float) -> None:
        """Judge the next events on this, which is None while no home is known."""
        self._last = who_is_home
        self._confirmed_at = now

    def judge(
        self, place_id: str, events: Iterable[LiveEvent], newest: WhoIsHome, now: float
    ) -> list[HomeEvent]:
        """Tell what the events mean for home, in their order.

        Whom the newest answer doesn't know, or lists for the first time, counts as unknown. One
        who isn't in it any more stopped sharing, and nothing is told of them.
        """
        known = self._last is not None and now - self._confirmed_at <= LAST_STATE_MAX_AGE_SECONDS
        last = self._last or {}
        who = {
            member_id: AtPlace.UNKNOWN
            if state is AtPlace.UNKNOWN
            else last.get(member_id, AtPlace.UNKNOWN)
            for member_id, state in newest.items()
        }
        found: list[HomeEvent] = []
        for event in events:
            member_id = event.ids.get("memberId")
            if (
                event.type not in (MEMBER_ARRIVED, MEMBER_LEFT)
                or event.ids.get("placeId") != place_id
                or member_id not in who
            ):
                continue
            arrived = event.type == MEMBER_ARRIVED
            nobody_was_home = everyone_out(who)
            if newest[member_id] is not AtPlace.UNKNOWN:
                who[member_id] = AtPlace.AT if arrived else AtPlace.NOT_AT
            happened = HomeEventType.GOT_HOME if arrived else HomeEventType.LEFT_HOME
            found.append(HomeEvent(happened, event.occurred_at, member_id))
            if known and arrived and nobody_was_home:
                found.append(HomeEvent(HomeEventType.FIRST_ONE_HOME, event.occurred_at, member_id))
            elif known and not arrived and everyone_out(who):
                found.append(HomeEvent(HomeEventType.EVERYONE_OUT, event.occurred_at))
        if self._last is not None:
            self._last = who
        return found
