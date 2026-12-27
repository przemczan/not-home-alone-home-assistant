"""Small helpers of the tests."""

import asyncio
import logging
from collections.abc import Callable
from datetime import timedelta

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util
from pytest_homeassistant.common import MockConfigEntry, async_fire_time_changed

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


async def read_again(server: FakeServer, entry: MockConfigEntry, subscriptions: int) -> None:
    """Wait until everything was read for a subscription, as moving the time on would end that."""
    coordinator = entry.runtime_data
    await eventually(
        lambda: (
            len(server.subscriptions) == subscriptions
            and coordinator.live_events.subscribed
            and coordinator._refetching is None
        )
    )


def warnings(caplog: pytest.LogCaptureFixture) -> list[str]:
    """Give the integration's lines of the log that a user would see as something wrong."""
    return [
        record.getMessage()
        for record in caplog.records
        if record.levelno >= logging.WARNING and record.name.startswith("custom_components")
    ]
