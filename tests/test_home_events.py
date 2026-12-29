"""Who gets home and leaves, for the place picked as home."""

from datetime import UTC, datetime

import pytest

from custom_components.nothomealone.home_events import (
    LAST_STATE_MAX_AGE_SECONDS,
    HomeEvents,
    everyone_out,
)
from custom_components.nothomealone.server.models import LiveEvent
from custom_components.nothomealone.server.places import MEMBER_ARRIVED, MEMBER_LEFT, AtPlace

AT, OUT, UNKNOWN = AtPlace.AT, AtPlace.NOT_AT, AtPlace.UNKNOWN
NOW = 1000.0


def event(event_type: str, member_id: str, place_id: str = "home") -> LiveEvent:
    """Make a live event of a place."""
    ids = {"memberId": member_id, "placeId": place_id}
    return LiveEvent(event_type, datetime(2026, 12, 29, tzinfo=UTC), None, ids)


def judged(
    last: dict[str, AtPlace] | None,
    events: list[LiveEvent],
    newest: dict[str, AtPlace],
    now: float = NOW,
) -> list[str]:
    """Name what is told of the events."""
    home = HomeEvents()
    if last is not None:
        home.take_over(last, NOW)
    return [found.type.value for found in home.judge("home", events, newest, now)]


@pytest.mark.parametrize(
    ("who", "out"),
    [
        ({}, False),
        ({"a": OUT}, True),
        ({"a": OUT, "b": AT}, False),
        ({"a": OUT, "b": UNKNOWN}, False),
    ],
)
def test_everyone_out(who: dict[str, AtPlace], out: bool) -> None:
    """Someone has to share it, and one unknown member may be home."""
    assert everyone_out(who) is out


@pytest.mark.parametrize(
    ("last", "newest", "told"),
    [
        ({"a": OUT, "b": OUT}, {"a": AT, "b": OUT}, ["got_home", "first_one_home"]),
        ({"a": OUT, "b": AT}, {"a": AT, "b": AT}, ["got_home"]),
        ({"a": OUT, "b": UNKNOWN}, {"a": AT, "b": OUT}, ["got_home"]),
        ({"a": UNKNOWN, "b": OUT}, {"a": AT, "b": OUT}, ["got_home"]),
        # Became unknown, is listed for the first time, or stopped sharing.
        ({"a": OUT, "b": OUT}, {"a": AT, "b": UNKNOWN}, ["got_home"]),
        ({"a": OUT}, {"a": AT, "b": OUT}, ["got_home"]),
        ({"a": OUT, "b": AT}, {"a": AT}, ["got_home", "first_one_home"]),
        ({"a": OUT, "b": OUT}, {"b": OUT}, []),
        (None, {"a": AT}, ["got_home"]),
    ],
)
def test_arriving(
    last: dict[str, AtPlace] | None, newest: dict[str, AtPlace], told: list[str]
) -> None:
    """The first one is home only when everyone was known to be out."""
    assert judged(last, [event(MEMBER_ARRIVED, "a")], newest) == told


@pytest.mark.parametrize(
    ("last", "newest", "told"),
    [
        ({"a": AT, "b": OUT}, {"a": OUT, "b": OUT}, ["left_home", "everyone_out"]),
        ({"a": AT, "b": AT}, {"a": OUT, "b": AT}, ["left_home"]),
        ({"a": AT, "b": OUT}, {"a": OUT, "b": UNKNOWN}, ["left_home"]),
        ({"a": AT, "b": OUT}, {"a": UNKNOWN, "b": OUT}, ["left_home"]),
        (None, {"a": OUT}, ["left_home"]),
    ],
)
def test_leaving(
    last: dict[str, AtPlace] | None, newest: dict[str, AtPlace], told: list[str]
) -> None:
    """Everyone is out only when nobody is unknown."""
    assert judged(last, [event(MEMBER_LEFT, "a")], newest) == told


def test_each_event_is_judged_on_the_one_before() -> None:
    """The newest answer holds them all already."""
    events = [event(MEMBER_ARRIVED, "a"), event(MEMBER_ARRIVED, "b"), event(MEMBER_LEFT, "a")]
    last, newest = {"a": OUT, "b": OUT}, {"a": OUT, "b": AT}
    assert judged(last, events, newest) == ["got_home", "first_one_home", "got_home", "left_home"]


def test_another_place_is_not_home() -> None:
    """Whatever it is called."""
    assert judged({"a": OUT}, [event(MEMBER_ARRIVED, "a", "school")], {"a": OUT}) == []


def test_a_last_state_from_long_ago() -> None:
    """Nobody knows who came and went since, so only the arrival is told."""
    later = NOW + LAST_STATE_MAX_AGE_SECONDS + 1
    assert judged({"a": OUT}, [event(MEMBER_ARRIVED, "a")], {"a": AT}, later) == ["got_home"]


def test_an_answer_that_an_event_may_still_come_for() -> None:
    """Until it is taken over, an event is judged on the state from before it."""
    home = HomeEvents()
    assert home.explains({"a": OUT})
    home.take_over({"a": OUT}, NOW)
    assert not home.explains({"a": AT})
    found = home.judge("home", [event(MEMBER_ARRIVED, "a")], {"a": AT}, NOW)
    assert [one.type.value for one in found] == ["got_home", "first_one_home"]
    assert home.explains({"a": AT})
