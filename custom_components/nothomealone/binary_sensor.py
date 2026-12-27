"""Whether everyone who shares it is out (docs/events-and-home-or-away.md)."""

from functools import partial

from homeassistant.components.binary_sensor import BinarySensorEntity
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import NotHomeAloneConfigEntry
from .entity import ModuleEntity, async_keep_entities
from .shared_modules import SharedHomeOrAway

PARALLEL_UPDATES = 0


async def async_setup_entry(
    _hass: HomeAssistant,
    entry: NotHomeAloneConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the sensor while the connection may know who is home."""
    home_or_away = entry.runtime_data.home_or_away
    unique_id = f"{entry.runtime_data.data.connection.family_id}_everyone-out"
    async_keep_entities(
        home_or_away,
        Platform.BINARY_SENSOR,
        unique_id,
        lambda _: {unique_id: partial(EveryoneOutSensor, home_or_away, unique_id)},
        async_add_entities,
    )


class EveryoneOutSensor(ModuleEntity[SharedHomeOrAway], BinarySensorEntity):
    """On when at least one member shares it and every one of them is away."""

    _attr_translation_key = "everyone_out"

    @property
    def is_on(self) -> bool | None:
        """Tell what the server says."""
        return None if self._module.content is None else self._module.content.everyone_out
