"""The server's time, whatever the clock of this computer says."""

import time
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from email.utils import parsedate_to_datetime


class ServerClock:
    """Tells the server's time from the `Date` of its answers.

    It keeps how far that was from a steady timer, which a change of this computer's clock doesn't
    move (docs/staying-up-to-date.md#missed-events-at-most-2-minutes-old).
    """

    def __init__(self, steady_time: Callable[[], float] = time.monotonic) -> None:
        """Start without knowing the server's time."""
        self._steady_time = steady_time
        self._ahead_of_steady_time: float | None = None

    def set_from(self, date_header: str | None) -> None:
        """Take the server's time from an answer that came just now."""
        if date_header is None:
            return
        try:
            date = parsedate_to_datetime(date_header)
        except ValueError:
            return
        if date.tzinfo is None:
            date = date.replace(tzinfo=UTC)
        self._ahead_of_steady_time = date.timestamp() - self._steady_time()

    def now(self) -> datetime | None:
        """Tell the server's time, or None before any answer said it."""
        if self._ahead_of_steady_time is None:
            return None
        return datetime.fromtimestamp(self._steady_time() + self._ahead_of_steady_time, UTC)

    def age_of(self, moment: datetime) -> timedelta | None:
        """Tell how long ago a moment was for the server, or None when its time isn't known."""
        now = self.now()
        return None if now is None else now - moment
