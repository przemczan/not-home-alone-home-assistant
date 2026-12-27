"""Who is home, as NotHomeAlone's `packages/contracts/src/location/home-or-away.ts` gives it."""

from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum
from typing import Any, Self

from .answers import field
from .errors import UnexpectedAnswerError


class HomeOrAway(StrEnum):
    """All a connection learns of where a member is."""

    HOME = "home"
    AWAY = "away"
    UNKNOWN = "unknown"


@dataclass(frozen=True, slots=True)
class WhoIsHome:
    """Whether each member who chose to share it is home, by the member's id."""

    members: Mapping[str, HomeOrAway]
    everyone_out: bool

    @classmethod
    def from_answer(cls, answer: Any) -> Self:
        """Read `GET /api/v1/integrations/home-or-away`."""
        return cls(
            members={
                field(member, "memberId", str): _home_or_away(member)
                for member in field(answer, "members", list)
            },
            everyone_out=field(answer, "everyoneOut", bool),
        )


def _home_or_away(member: Any) -> HomeOrAway:
    state = field(member, "state", str)
    try:
        return HomeOrAway(state)
    except ValueError:
        raise UnexpectedAnswerError("The answer has no usable state") from None
