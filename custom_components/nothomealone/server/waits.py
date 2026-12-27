"""The waits between tries, which grow (docs/staying-up-to-date.md#a-lost-connection)."""

import random

WAITS_SECONDS = (0.25, 0.5, 1.0, 2.0, 4.0, 10.0)


class GrowingWaits:
    """Gives the wait before each try, the last one over and over."""

    def __init__(self) -> None:
        """Start with the shortest wait."""
        self._tries = 0

    def next(self) -> float:
        """Give the next wait in seconds, up to half longer so that clients don't come at once."""
        wait = WAITS_SECONDS[min(self._tries, len(WAITS_SECONDS) - 1)]
        self._tries += 1
        return wait * random.uniform(1, 1.5)  # noqa: S311 - it spreads clients, and hides nothing

    def start_over(self) -> None:
        """Go back to the shortest wait."""
        self._tries = 0
