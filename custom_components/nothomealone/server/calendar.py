"""The family's calendar, as NotHomeAlone's `packages/contracts/src/calendar/routes.ts` gives it."""

from dataclasses import dataclass
from datetime import date, datetime
from typing import Any, Self

from .answers import day, field, moment, optional

# `OCCURRENCE_RANGE_MAX_DAYS` of the contracts: the most days one request may ask for.
MOST_DAYS_AT_ONCE = 400


@dataclass(frozen=True, slots=True)
class EventOccurrence:
    """An event, at one of its occurrences when it repeats.

    An all-day one has dates, and its `end` is its last day, included. Another one has moments.
    """

    event_id: str
    occurrence: str | None
    title: str
    place: str
    start: date | datetime
    end: date | datetime

    @classmethod
    def from_answer(cls, answer: Any) -> Self:
        """Read an occurrence of `kind: event`."""
        all_day = field(answer, "allDay", bool)
        return cls(
            event_id=field(answer, "eventId", str),
            occurrence=optional(answer, "occurrence", str),
            title=field(answer, "title", str),
            place=field(answer, "place", str),
            start=day(answer, "start") if all_day else moment(answer, "startsAt"),
            end=day(answer, "end") if all_day else moment(answer, "endsAt"),
        )


@dataclass(frozen=True, slots=True)
class Birthday:
    """A member's birthday, from their profile."""

    id: str
    display_name: str
    date: date
    turns: int | None

    @classmethod
    def from_answer(cls, answer: Any) -> Self:
        """Read an occurrence of `kind: birthday`."""
        return cls(
            id=field(answer, "id", str),
            display_name=field(answer, "displayName", str),
            date=day(answer, "date"),
            turns=optional(answer, "turns", int),
        )


type Occurrence = EventOccurrence | Birthday


def occurrences_from_answer(answer: Any) -> tuple[Occurrence, ...]:
    """Read `GET /api/v1/calendar/occurrences`, leaving out kinds that aren't known."""
    occurrences: list[Occurrence] = []
    for item in field(answer, "occurrences", list):
        match field(item, "kind", str):
            case "event":
                occurrences.append(EventOccurrence.from_answer(item))
            case "birthday":
                occurrences.append(Birthday.from_answer(item))
    return tuple(occurrences)
