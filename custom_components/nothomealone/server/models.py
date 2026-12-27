"""What the server answers, typed.

The shapes are those of NotHomeAlone's `packages/contracts/src`: `platform.ts`, `integrations.ts`
and `live-updates/`. What a module holds is in a file of its own. Fields that aren't known
are left alone, so a newer server can add some.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from typing import Any, Self

from .answers import field, moment, optional
from .errors import UnexpectedAnswerError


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
        field(answer, "apiVersions", list)
        return cls(release=field(answer, "release", str))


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
            send_notifications=field(answer, "sendNotifications", bool),
            create_tasks=field(answer, "createTasks", bool),
            know_who_is_home=field(answer, "knowWhoIsHome", bool),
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
            field(module, "key", str)
            for module in field(answer, "modules", list)
            if field(module, "permission", str) != "none"
        }
        return cls(
            family_id=field(answer, "familyId", str),
            family_name=optional(answer, "familyName", str),
            server_version=field(answer, "version", str),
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
        return cls(id=field(answer, "id", str), display_name=field(answer, "displayName", str))


def members_from_answer(answer: Any) -> tuple[Member, ...]:
    """Read `GET /api/v1/integrations/members`."""
    return tuple(Member.from_answer(member) for member in field(answer, "members", list))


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
        catch_up = field(answer, "catchUp", str)
        try:
            known_catch_up = CatchUp(catch_up)
        except ValueError:
            raise UnexpectedAnswerError("The answer has no usable catchUp") from None
        return cls(
            stream_id=field(answer, "streamId", str),
            sequence=field(answer, "sequence", int),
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
        event_type = field(answer, "type", str)
        return cls(
            type=event_type,
            occurred_at=moment(answer, "occurredAt"),
            sequence=optional(answer, "sequence", int),
            ids={
                name: value
                for name, value in answer.items()
                if name.endswith("Id") and isinstance(value, str)
            },
        )
