"""Each member's home or away (docs/events-and-home-or-away.md#each-members-home-or-away)."""

from functools import partial

from homeassistant.components.device_tracker import TrackerEntity
from homeassistant.components.zone import ENTITY_ID_HOME
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import NotHomeAloneConfigEntry
from .entity import ModuleEntity, async_keep_entities
from .server.places import AtPlace
from .shared_places import SharedPlaces

PARALLEL_UPDATES = 0

# Unknown is neither zones nor coordinates (docs/decisions/0003).
_IN_ZONES = {AtPlace.AT: [ENTITY_ID_HOME], AtPlace.NOT_AT: list[str]()}


async def async_setup_entry(
    _hass: HomeAssistant,
    entry: NotHomeAloneConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add a tracker for each member while they share it."""
    coordinator = entry.runtime_data
    places = coordinator.places
    start = f"{coordinator.data.connection.family_id}_home-or-away_"
    async_keep_entities(
        places,
        Platform.DEVICE_TRACKER,
        start,
        # Someone new gets theirs with their device, which comes when the members are read.
        lambda content: {
            f"{start}{member.id}": partial(MemberTracker, places, f"{start}{member.id}", member.id)
            for member in coordinator.data.members
            if member.id in content.members
        },
        async_add_entities,
    )


class MemberTracker(ModuleEntity[SharedPlaces], TrackerEntity):
    """Whether a member is home, and never where they are."""

    # It is what the member's device is for, so it has the member's name and no category.
    _attr_name = None
    _attr_entity_category = None  # type: ignore[assignment]

    def __init__(self, module: SharedPlaces, unique_id: str, member_id: str) -> None:
        """Take the member it is of."""
        super().__init__(module, unique_id, member_id)
        self._member_id = member_id

    @property
    def available(self) -> bool:
        """Whether the member shares it and it is up to date."""
        content = self._module.content
        return super().available and content is not None and self._member_id in content.members

    @property
    def force_update(self) -> bool:
        """Say no, as reading the same again is no news.

        A person linked to more than one tracker follows the one that was written last.
        """
        return False

    @property
    def in_zones(self) -> list[str] | None:
        """Give Home Assistant's home zone, standing for the place picked as home, or none."""
        who_is_home = self._module.who_is_home or {}
        return _IN_ZONES.get(who_is_home.get(self._member_id, AtPlace.UNKNOWN))
