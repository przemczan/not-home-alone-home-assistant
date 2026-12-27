"""What the server answers, typed.

The shapes are those of NotHomeAlone's `packages/contracts/src`: `platform.ts`, `integrations.ts`
and `live-updates/`. Fields that aren't known are left alone, so a newer server can add some.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any, Self

from .errors import UnexpectedAnswerError


def _field[FieldT](answer: Any, name: str, kind: type[FieldT]) -> FieldT:
    """Read a field that must be there and of a kind."""
    value = answer.get(name) if isinstance(answer, Mapping) else None
    # JSON's true and false are ints in Python, which no field of the server means.
    if not isinstance(value, kind) or (isinstance(value, bool) and kind is not bool):
        raise UnexpectedAnswerError(f"The answer has no usable {name}")
    return value


def _optional_text(answer: Mapping[str, Any], name: str) -> str | None:
    return None if answer.get(name) is None else _field(answer, name, str)


class Module(StrEnum):
    """A module a connection may be let into, by its key on the server."""

    CALENDAR = "calendar"
    SHOPPING_LIST = "shopping-list"
    TASKS = "tasks"


@dataclass(frozen=True, slots=True)
class Meta:
    """What a server tells anyone about itself."""

    release: str

    @classmethod
    def from_answer(cls, answer: Any) -> Self:
        """Read `GET /api/meta`."""
        _field(answer, "apiVersions", list)
        return cls(release=_field(answer, "release", str))


@dataclass(frozen=True, slots=True)
class Abilities:
    """What a connection may do beyond viewing modules."""

    send_notifications: bool
    create_tasks: bool
    know_who_is_home: bool

    @classmethod
    def from_answer(cls, answer: Any) -> Self:
        """Read the `abilities` of a connection."""
        return cls(
            send_notifications=_field(answer, "sendNotifications", bool),
            create_tasks=_field(answer, "createTasks", bool),
            know_who_is_home=_field(answer, "knowWhoIsHome", bool),
        )


@dataclass(frozen=True, slots=True)
class ThisConnection:
    """The connection the token belongs to, its family and what it may reach."""

    family_id: str
    family_name: str | None
    server_version: str
    modules: frozenset[Module]
    abilities: Abilities

    @classmethod
    def from_answer(cls, answer: Any) -> Self:
        """Read `GET /api/v1/integrations/this-connection`."""
        viewed = {
            _field(module, "key", str)
            for module in _field(answer, "modules", list)
            if _field(module, "permission", str) != "none"
        }
        return cls(
            family_id=_field(answer, "familyId", str),
            family_name=_optional_text(answer, "familyName"),
            server_version=_field(answer, "version", str),
            modules=frozenset(module for module in Module if module in viewed),
            abilities=Abilities.from_answer(answer.get("abilities")),
        )


@dataclass(frozen=True, slots=True)
class Member:
    """A member of the family."""

    id: str
    display_name: str

    @classmethod
    def from_answer(cls, answer: Any) -> Self:
        """Read one of the members of `GET /api/v1/integrations/members`."""
        return cls(id=_field(answer, "id", str), display_name=_field(answer, "displayName", str))


def members_from_answer(answer: Any) -> tuple[Member, ...]:
    """Read `GET /api/v1/integrations/members`."""
    return tuple(Member.from_answer(member) for member in _field(answer, "members", list))


class CatchUp(StrEnum):
    """What the server does about the events a subscriber missed."""

    NONE = "none"
    REPLAYED = "replayed"
    REFETCH_ALL = "refetch-all"


@dataclass(frozen=True, slots=True)
class Subscribed:
    """The server's answer to a subscription."""

    stream_id: str
    sequence: int
    catch_up: CatchUp

    @classmethod
    def from_answer(cls, answer: Any) -> Self:
        """Read a `subscribed` message."""
        catch_up = _field(answer, "catchUp", str)
        try:
            known_catch_up = CatchUp(catch_up)
        except ValueError:
            raise UnexpectedAnswerError("The answer has no usable catchUp") from None
        return cls(
            stream_id=_field(answer, "streamId", str),
            sequence=_field(answer, "sequence", int),
            catch_up=known_catch_up,
        )


@dataclass(frozen=True, slots=True)
class LiveEvent:
    """Something that changed on the server. It carries ids only, such as `listId`."""

    type: str
    occurred_at: datetime
    sequence: int | None
    ids: Mapping[str, str]

    @classmethod
    def from_answer(cls, answer: Any) -> Self:
        """Read the `event` of an `event` message."""
        event_type = _field(answer, "type", str)
        try:
            occurred_at = datetime.fromisoformat(_field(answer, "occurredAt", str))
        except ValueError:
            raise UnexpectedAnswerError("The answer has no usable occurredAt") from None
        if occurred_at.tzinfo is None:
            occurred_at = occurred_at.replace(tzinfo=UTC)
        return cls(
            type=event_type,
            occurred_at=occurred_at,
            sequence=None if answer.get("sequence") is None else _field(answer, "sequence", int),
            ids={
                name: value
                for name, value in answer.items()
                if name.endswith("Id") and isinstance(value, str)
            },
        )
