"""NotHomeAlone for Home Assistant (docs/spec.md)."""

from homeassistant.core import HomeAssistant

from .coordinator import FamilyCoordinator, NotHomeAloneConfigEntry


async def async_setup_entry(hass: HomeAssistant, entry: NotHomeAloneConfigEntry) -> bool:
    """Connect a family."""
    coordinator = FamilyCoordinator(hass, entry)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    coordinator.async_start()
    return True


async def async_unload_entry(_hass: HomeAssistant, _entry: NotHomeAloneConfigEntry) -> bool:
    """Disconnect a family. What its coordinator runs ends with the entry."""
    return True
