"""What the modules of the fake server hold, in the shapes of NotHomeAlone's contracts."""

from typing import Any
from uuid import uuid4

from .fake_server import ANNA

# `UNIT_KEYS` of the contracts' `shopping-list/routes.ts`.
UNIT_KEYS = ("pieces", "pack", "bag", "can", "bottle", "jar", "g", "dag", "kg", "ml", "l")


def timed_event(title: str, starts_at: str, ends_at: str, **changes: Any) -> dict[str, Any]:
    """Make an event with times, given as moments in UTC."""
    times = {"allDay": False, "timeZone": "Etc/UTC", "startsAt": starts_at, "endsAt": ends_at}
    clock = {"start": starts_at[:16], "end": ends_at[:16]}
    return _event(title) | times | clock | changes


def all_day_event(title: str, first_day: str, last_day: str, **changes: Any) -> dict[str, Any]:
    """Make an event of whole days, the last one included."""
    times = {"allDay": True, "timeZone": None, "startsAt": None, "endsAt": None}
    return _event(title) | times | {"start": first_day, "end": last_day} | changes


def birthday(name: str, day: str, turns: int | None = None) -> dict[str, Any]:
    """Make a member's birthday."""
    return {
        "kind": "birthday",
        "id": f"birthday-{name}",
        "memberId": name,
        "displayName": name,
        "date": day,
        "allDay": True,
        "start": day,
        "end": day,
        "turns": turns,
    }


def shopping_list(name: str, **changes: Any) -> dict[str, Any]:
    """Make a shared list."""
    return {
        "id": str(uuid4()),
        "name": name,
        "ownerId": ANNA,
        "createdAt": "2026-12-01T08:00:00Z",
        "openItemCount": 0,
        "boughtItemCount": 0,
        "private": False,
        "archivedAt": None,
        "pinned": False,
    } | changes


def shopping_item(name: str, **changes: Any) -> dict[str, Any]:
    """Make an item, one of it and not bought."""
    assert changes.get("unit") in {None, *UNIT_KEYS}
    return {
        "id": str(uuid4()),
        "name": name,
        "quantity": 1,
        "unit": None,
        "category": "other",
        "note": None,
        "addedBy": ANNA,
        "addedAt": "2026-12-01T08:00:00Z",
        "boughtBy": None,
        "boughtAt": None,
    } | changes


def task(title: str, **changes: Any) -> dict[str, Any]:
    """Make an open task for anyone."""
    return {
        "id": str(uuid4()),
        "title": title,
        "description": "",
        "category": "other",
        "priority": "medium",
        "assigneeId": None,
        "private": False,
        "ownerId": ANNA,
        "dueDate": None,
        "dueTime": None,
        "points": 0,
        "status": "open",
        "doneBy": None,
        "doneAt": None,
        "pointsMemberId": None,
        "pointsAdded": 0,
        "approvedBy": None,
        "approvedAt": None,
        "sentBack": None,
        "createdAt": "2026-12-01T08:00:00Z",
        "checklist": [],
        "repeat": None,
        "seriesId": None,
    } | changes


def _event(title: str) -> dict[str, Any]:
    return {
        "kind": "event",
        "eventId": str(uuid4()),
        "occurrence": None,
        "title": title,
        "place": "",
        "placeLink": None,
        "category": "event",
        "private": False,
        "ownerId": ANNA,
        "participantIds": [],
        "repeats": False,
        "turns": None,
    }
