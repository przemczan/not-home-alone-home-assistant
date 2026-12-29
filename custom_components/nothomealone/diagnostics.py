"""Diagnostics of a connected family.

Families post these in public, so only what is listed here goes in: no address, token, id or name
(docs/connecting.md#the-token-and-personal-details). Nor how many members share where they are.
"""

from dataclasses import asdict
from datetime import datetime
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.loader import async_get_integration

from .const import DOMAIN
from .coordinator import NotHomeAloneConfigEntry
from .shared_module import SharedModule


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: NotHomeAloneConfigEntry
) -> dict[str, Any]:
    """Tell how the connection is."""
    coordinator = entry.runtime_data
    connection = coordinator.data.connection
    places = coordinator.places.content
    integration = await async_get_integration(hass, DOMAIN)
    return {
        "versions": {
            "integration": str(integration.version),
            "server": connection.server_version,
        },
        "may_reach": {
            "modules": sorted(connection.modules),
            "abilities": asdict(connection.abilities),
        },
        "counts": {
            "members": len(coordinator.data.members),
            "calendar": _count(coordinator.calendar),
            "shopping_lists": _count(coordinator.shopping_lists),
            "open_tasks": _count(coordinator.open_tasks),
            "places": None if places is None else len(places.names),
        },
        "home_place": {
            "picked": coordinator.places.home_place_id is not None,
            "known": coordinator.places.who_is_home is not None,
        },
        "modules_available": {
            module.key: module.available for module in coordinator.shared_modules
        },
        "live_events": {
            "subscribed": coordinator.live_events.subscribed,
            "last_catch_up": coordinator.last_catch_up,
        },
        "available": coordinator.available,
        "last_refresh_worked": coordinator.last_update_success,
        "last_refresh": _iso(coordinator.last_update_success_time),
        "last_time_everything_was_read_again": _iso(coordinator.last_refetch_time),
    }


def _count(module: SharedModule[Any]) -> int | None:
    return None if module.content is None else len(module.content)


def _iso(moment: datetime | None) -> str | None:
    return None if moment is None else moment.isoformat()
