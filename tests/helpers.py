"""Small helpers of the tests."""

import asyncio
from collections.abc import Callable


async def eventually(condition: Callable[[], bool], within_seconds: float = 5) -> None:
    """Wait until something is so, as what comes over a socket takes a moment."""
    async with asyncio.timeout(within_seconds):
        while not condition():  # noqa: ASYNC110 - nothing tells when any condition changes
            await asyncio.sleep(0.005)


async def a_moment() -> None:
    """Give something that must not happen the time to happen."""
    await asyncio.sleep(0.1)
