"""NotHomeAlone for Home Assistant (docs/spec.md)."""

from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.typing import ConfigType

from .actions import async_register_actions
from .const import DOMAIN
from .coordinator import FamilyCoordinator, NotHomeAloneConfigEntry

PLATFORMS = (
    Platform.BINARY_SENSOR,
    Platform.CALENDAR,
    Platform.DEVICE_TRACKER,
    Platform.EVENT,
    Platform.TODO,
)


CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup(hass: HomeAssistant, _config: ConfigType) -> bool:
    """Register the actions, once for all families and also while none is connected."""
    async_register_actions(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: NotHomeAloneConfigEntry) -> bool:
    """Connect a family."""
    coordinator = FamilyCoordinator(hass, entry)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    coordinator.async_start()
    return True


async def async_unload_entry(hass: HomeAssistant, entry: NotHomeAloneConfigEntry) -> bool:
    """Disconnect a family. What its coordinator runs ends with the entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
