"""The family's and its members' devices (docs/spec.md#devices)."""

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_ADDRESS
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import device_registry as dr

from .const import DOMAIN, NAME
from .server.models import Member, ThisConnection

# By this the actions' fields offer the members' devices and not the family's (services.yaml).
MEMBER_MODEL_ID = "member"


@callback
def async_update_devices(
    hass: HomeAssistant,
    entry: ConfigEntry,
    connection: ThisConnection,
    members: tuple[Member, ...],
) -> None:
    """Make the devices those of the family and its members now.

    The members must be the whole list, as the device of anyone who isn't in it goes, also of one
    who left while Home Assistant was off.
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
    for device_id in [
        device.id
        for device in dr.async_entries_for_config_entry(registry, entry.entry_id)
        if device.id not in kept
    ]:
        registry.async_remove_device(device_id)


def member_id_of(device: dr.AnyDeviceEntry) -> str | None:
    """Give the id of the member whose device it is, or None when it is no member's."""
    if not isinstance(device, dr.DeviceEntry) or device.model_id != MEMBER_MODEL_ID:
        return None
    return next((id_ for domain, id_ in device.identifiers if domain == DOMAIN), None)
