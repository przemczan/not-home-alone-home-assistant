"""The devices of the family, its members and its places (docs/spec.md#devices)."""

from collections.abc import Iterable, Mapping

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_ADDRESS
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import device_registry as dr

from .const import DOMAIN, NAME
from .server.models import Member, ThisConnection

# By this the actions' fields offer the members' devices and not the family's (services.yaml).
MEMBER_MODEL_ID = "member"
_PLACE_MODEL_ID = "place"


@callback
def async_update_devices(
    hass: HomeAssistant,
    entry: ConfigEntry,
    connection: ThisConnection,
    members: tuple[Member, ...],
) -> None:
    """Make the devices those of the family and its members now.

    The members must be the whole list, as the device of anyone who isn't in it goes, also of one
    who left while Home Assistant was off. The places' are left to `async_update_place_devices`.
    """
    registry = dr.async_get(hass)
    family = registry.async_get_or_create(
        config_entry_id=entry.entry_id,
        identifiers={(DOMAIN, connection.family_id)},
        entry_type=dr.DeviceEntryType.SERVICE,
        name=connection.family_name or NAME,
        manufacturer=NAME,
        sw_version=connection.server_version,
        configuration_url=entry.data[CONF_ADDRESS],
    )
    kept = {family.id}
    for member in members:
        device = registry.async_get_or_create(
            config_entry_id=entry.entry_id,
            identifiers={(DOMAIN, member.id)},
            name=member.display_name,
            manufacturer=NAME,
            model_id=MEMBER_MODEL_ID,
            via_device_id=family.id,
        )
        kept.add(device.id)
    _remove_devices(
        registry,
        [
            device
            for device in dr.async_entries_for_config_entry(registry, entry.entry_id)
            if device.id not in kept and device.model_id != _PLACE_MODEL_ID
        ],
    )


@callback
def async_update_place_devices(
    hass: HomeAssistant, entry: ConfigEntry, family_id: str, names: Mapping[str, str]
) -> None:
    """Make the places' devices those of the ticked places, whose names are given by their ids.

    A place that isn't ticked any more takes its device away, and with it its entities.
    """
    registry = dr.async_get(hass)
    family = registry.async_get_device_by_identifier((DOMAIN, family_id), entry.entry_id)
    kept = {
        registry.async_get_or_create(
            config_entry_id=entry.entry_id,
            identifiers={(DOMAIN, place_id)},
            name=name,
            manufacturer=NAME,
            model_id=_PLACE_MODEL_ID,
            via_device_id=None if family is None else family.id,
        ).id
        for place_id, name in names.items()
    }
    _remove_devices(
        registry,
        [
            device
            for device in dr.async_entries_for_config_entry(registry, entry.entry_id)
            if device.id not in kept and device.model_id == _PLACE_MODEL_ID
        ],
    )


def _remove_devices(registry: dr.DeviceRegistry, devices: Iterable[dr.DeviceEntry]) -> None:
    for device in devices:
        registry.async_remove_device(device.id)


def member_id_of(device: dr.AnyDeviceEntry) -> str | None:
    """Give the id of the member whose device it is, or None when it is no member's."""
    if not isinstance(device, dr.DeviceEntry) or device.model_id != MEMBER_MODEL_ID:
        return None
    return next((id_ for domain, id_ in device.identifiers if domain == DOMAIN), None)
