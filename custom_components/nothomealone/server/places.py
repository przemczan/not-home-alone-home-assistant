"""The ticked places and who is at each, as NotHomeAlone's `location/connection-places.ts` gives it.

The file is in its `packages/contracts/src`.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum
from typing import Any, Self

from .answers import field
from .errors import UnexpectedAnswerError

MEMBER_ARRIVED = "location.member-arrived-at-place"
MEMBER_LEFT = "location.member-left-place"


class AtPlace(StrEnum):
    """Whether a member is at a place. Not knowing is never the same as not being there."""

    AT = "at"
    NOT_AT = "not-at"
    UNKNOWN = "unknown"


@dataclass(frozen=True, slots=True)
class Places:
    """The places a Parent ticked, and who of the members who chose it is at each."""

    # Each place's name by its id, in the server's order.
    names: Mapping[str, str]
    # For each member's id, whether they are at each place, by the place's id.
    members: Mapping[str, Mapping[str, AtPlace]]
    # Whether the server is from before this, so that it can only tell who chose to share.
    server_too_old: bool = False

    @classmethod
    def from_answer(cls, answer: Any) -> Self:
        """Read `GET /api/v1/integrations/places`."""
        return cls(
            names={
                field(place, "id", str): field(place, "name", str)
                for place in field(answer, "places", list)
            },
            members={
                field(member, "memberId", str): {
                    field(place, "placeId", str): _at_place(place)
                    for place in field(member, "places", list)
                }
                for member in field(answer, "members", list)
            },
        )

    @classmethod
    def from_older_server(cls, answer: Any) -> Self:
        """Take only who shares it from `GET /api/v1/integrations/home-or-away`, never the state."""
        return cls(
            names={},
            members={
                field(member, "memberId", str): {} for member in field(answer, "members", list)
            },
            server_too_old=True,
        )

    def who_is_at(self, place_id: str | None) -> Mapping[str, AtPlace] | None:
        """Tell for each member whether they are at a place, or None when it isn't ticked."""
        if place_id is None or place_id not in self.names:
            return None
        return {
            member_id: places.get(place_id, AtPlace.UNKNOWN)
            for member_id, places in self.members.items()
        }


def _at_place(place: Any) -> AtPlace:
    state = field(place, "state", str)
    try:
        return AtPlace(state)
    except ValueError:
        raise UnexpectedAnswerError("The answer has no usable state") from None
