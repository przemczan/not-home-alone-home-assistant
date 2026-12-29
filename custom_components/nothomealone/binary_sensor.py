"""Who is at each place, and whether everyone is out (docs/events-and-home-or-away.md)."""

from functools import partial

from homeassistant.components.binary_sensor import BinarySensorEntity
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import NotHomeAloneConfigEntry
from .entity import ModuleEntity, async_keep_entities, place_unique_id
from .home_events import everyone_out
from .server.places import AtPlace
from .shared_places import SharedPlaces

PARALLEL_UPDATES = 0

# Not knowing must never read as not being there.
_IS_ON = {AtPlace.AT: True, AtPlace.NOT_AT: False}


async def async_setup_entry(
    _hass: HomeAssistant,
    entry: NotHomeAloneConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the sensors while the connection may know who is at the places."""
    coordinator = entry.runtime_data
    places = coordinator.places
    family_id = coordinator.data.connection.family_id
    everyone_out_id = f"{family_id}_everyone-out"
    async_keep_entities(
        places,
        Platform.BINARY_SENSOR,
        everyone_out_id,
        lambda _: {everyone_out_id: partial(EveryoneOutSensor, places, everyone_out_id)},
        async_add_entities,
    )
    async_keep_entities(
        places,
        Platform.BINARY_SENSOR,
        place_unique_id(family_id),
        lambda content: {
            unique_id: partial(MemberAtPlaceSensor, places, unique_id, place_id, member.id)
            for place_id in content.names
            for member in coordinator.data.members
            if member.id in content.members
            for unique_id in [place_unique_id(family_id, place_id, member.id)]
        },
        async_add_entities,
    )


class EveryoneOutSensor(ModuleEntity[SharedPlaces], BinarySensorEntity):
    """On when at least one member shares it and none of them is home, unknown without a home."""

    _attr_translation_key = "everyone_out"

    @property
    def is_on(self) -> bool | None:
        """Work it out for the place picked as home."""
        who_is_home = self._module.who_is_home
        return None if who_is_home is None else everyone_out(who_is_home)


class MemberAtPlaceSensor(ModuleEntity[SharedPlaces], BinarySensorEntity):
    """Whether a member is at a place, named after the member on the place's device."""

    _attr_translation_key = "member_at_place"

    def __init__(self, module: SharedPlaces, unique_id: str, place_id: str, member_id: str) -> None:
        """Take the place and the member."""
        super().__init__(module, unique_id, place_id)
        self._place_id = place_id
        self._member_id = member_id
        self._take_name()

    @property
    def available(self) -> bool:
        """Whether the place is ticked, the member shares it, and it is up to date."""
        return super().available and self._state is not None

    @property
    def is_on(self) -> bool | None:
        """Tell whether they are there, or None when that isn't known."""
        return None if self._state is None else _IS_ON.get(self._state)

    @property
    def _state(self) -> AtPlace | None:
        content = self._module.content
        who = None if content is None else content.who_is_at(self._place_id)
        return None if who is None else who.get(self._member_id)

    @callback
    def _take_name(self) -> None:
        name = self._module.coordinator.data.name_of(self._member_id)
        if name is not None:
            self._attr_name = name

    @callback
    def _on_module_changed(self) -> None:
        self._take_name()
        super()._on_module_changed()
