"""The server's time (docs/staying-up-to-date.md#missed-events-at-most-2-minutes-old)."""

from datetime import UTC, datetime, timedelta

from custom_components.nothomealone.server.clock import ServerClock

NOON = datetime(2026, 12, 27, 12, tzinfo=UTC)


def test_goes_on_with_the_steady_timer() -> None:
    """The clock of this computer has no part in it."""
    steady = 1000.0
    clock = ServerClock(lambda: steady)
    clock.set_from("Sun, 27 Dec 2026 12:00:00 GMT")

    steady += 90

    assert clock.now() == NOON + timedelta(seconds=90)
    assert clock.age_of(NOON) == timedelta(seconds=90)


def test_is_not_known_before_an_answer() -> None:
    """A missing or broken `Date` tells nothing either."""
    clock = ServerClock()
    clock.set_from(None)
    clock.set_from("yesterday")

    assert clock.now() is None
    assert clock.age_of(NOON) is None
