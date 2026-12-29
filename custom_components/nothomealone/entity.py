"""What the entities of the modules share, and how they come and go."""

from collections.abc import Callable, Mapping
from typing import Any

from homeassistant.core import callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity import Entity
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import DOMAIN
from .shared_module import SharedModule


class ModuleEntity[ModuleT: SharedModule[Any]](Entity):
    """Shows something of a module, on the device of the family, a member or a place."""

    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, module: ModuleT, unique_id: str, on: str | None = None) -> None:
        """Take what it shows, and the member or place whose device it is on, by their id."""
        self._module = module
        self._attr_unique_id = unique_id
        device_id = on or module.coordinator.data.connection.family_id
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, device_id)})

    @property
    def available(self) -> bool:
        """Whether what it shows is up to date."""
        return self._module.available

    async def async_added_to_hass(self) -> None:
        """Follow the module."""
        await super().async_added_to_hass()
        self.async_on_remove(self._module.async_add_listener(self._on_module_changed))

    @callback
    def _on_module_changed(self) -> None:
        self.async_write_ha_state()


@callback
def async_keep_entities[ContentT](
    module: SharedModule[ContentT],
    platform: str,
    unique_id_start: str,
    wanted: Callable[[ContentT], Mapping[str, Callable[[], Entity]]],
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Have an entity for each unique id that is wanted, for as long as it is, in its order.

    The others whose unique id starts the same go, also those that Home Assistant remembers from
    before it started. It keeps their settings for when they are back.
    """
    _async_keep(
        module,
        platform,
        unique_id_start,
        lambda: None if module.content is None else wanted(module.content),
        async_add_entities,
    )


@callback
def async_keep_entity(
    module: SharedModule[Any],
    platform: str,
    unique_id: str,
    make: Callable[[], Entity],
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Have an entity that needs nothing read, for as long as the module isn't missing."""
    _async_keep(module, platform, unique_id, lambda: {unique_id: make}, async_add_entities)


@callback
def _async_keep(
    module: SharedModule[Any],
    platform: str,
    unique_id_start: str,
    wanted: Callable[[], Mapping[str, Callable[[], Entity]] | None],
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Keep the entities that are wanted, which is None while that isn't known yet."""
    coordinator = module.coordinator
    registry = er.async_get(coordinator.hass)
    present: set[str] = set()

    @callback
    def update() -> None:
        entities = {} if module.missing else wanted()
        if entities is None:
            return
        for entity in er.async_entries_for_config_entry(
            registry, coordinator.config_entry.entry_id
        ):
            if (
                entity.domain == platform
                and entity.unique_id.startswith(unique_id_start)
                and entity.unique_id not in entities
            ):
                registry.async_remove(entity.entity_id)
        new = [make() for unique_id, make in entities.items() if unique_id not in present]
        present.clear()
        present.update(entities)
        if new:
            async_add_entities(new)

    update()
    coordinator.config_entry.async_on_unload(module.async_add_listener(update))


def place_unique_id(family_id: str, *parts: str) -> str:
    """Give the unique id of an entity of a place, or what all of theirs start with."""
    return "_".join((family_id, "place", *parts)) if parts else f"{family_id}_place_"
