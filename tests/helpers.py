"""Small helpers of the tests."""

import asyncio
from collections.abc import Callable
from datetime import timedelta

from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util
from pytest_homeassistant.common import async_fire_time_changed

from custom_components.nothomealone.const import REGULAR_REFRESH

from .fake_server import FakeServer

THIS_CONNECTION = "/api/v1/integrations/this-connection"


async def eventually(condition: Callable[[], bool], within_seconds: float = 5) -> None:
    """Wait until something is so, as what comes over a socket takes a moment."""
    async with asyncio.timeout(within_seconds):
        while not condition():  # noqa: ASYNC110 - nothing tells when any condition changes
            await asyncio.sleep(0.005)


async def a_moment() -> None:
    """Give something that must not happen the time to happen."""
    await asyncio.sleep(0.1)


async def regular_refresh(hass: HomeAssistant, server: FakeServer) -> None:
    """Let the time of the next regular refresh come. The test needs `never_silent`."""
    reads = server.requests[THIS_CONNECTION]
    async_fire_time_changed(hass, dt_util.utcnow() + REGULAR_REFRESH + timedelta(seconds=5))
    await eventually(lambda: server.requests[THIS_CONNECTION] > reads)
    await hass.async_block_till_done(wait_background_tasks=False)
