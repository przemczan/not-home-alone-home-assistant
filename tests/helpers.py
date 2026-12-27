"""Small helpers of the tests."""

import asyncio
import logging
from collections.abc import Callable
from datetime import timedelta

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util
from pytest_homeassistant.common import MockConfigEntry, async_fire_time_changed

from custom_components.nothomealone.const import DOMAIN, REGULAR_REFRESH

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


def _reading(hass: HomeAssistant) -> bool:
    """Tell whether something is still read. The tasks that wait for events never end."""
    return any(
        isinstance(task, asyncio.Task)
        and not task.done()
        and not task.get_name().endswith(" events")
        for entry in hass.config_entries.async_entries(DOMAIN)
        for task in entry._background_tasks
    )


async def regular_refresh(hass: HomeAssistant, server: FakeServer) -> None:
    """Let the time of the next regular refresh come. The test needs `never_silent`.

    What is still being read is waited for, as moving the time on would end it.
    """
    await eventually(lambda: not _reading(hass))
    reads = server.requests[THIS_CONNECTION]
    async_fire_time_changed(hass, dt_util.utcnow() + REGULAR_REFRESH + timedelta(seconds=5))
    await eventually(lambda: server.requests[THIS_CONNECTION] > reads)
    await hass.async_block_till_done(wait_background_tasks=False)


async def refresh_with_new_subscription(
    hass: HomeAssistant, server: FakeServer, entry: MockConfigEntry
) -> None:
    """Let a regular refresh change the subscription, and wait until everything was read for it.

    Moving the time on before that would end the reads that are still running.
    """
    coordinator = entry.runtime_data
    read_at = coordinator.last_refetch_time
    await regular_refresh(hass, server)
    await eventually(lambda: coordinator.last_refetch_time != read_at)


def warnings(caplog: pytest.LogCaptureFixture) -> list[str]:
    """Give the integration's lines of the log that a user would see as something wrong."""
    return [
        record.getMessage()
        for record in caplog.records
        if record.levelno >= logging.WARNING and record.name.startswith("custom_components")
    ]
