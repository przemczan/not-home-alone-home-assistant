"""What Home Assistant's repairs say about the home place (docs/events-and-home-or-away.md)."""

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import issue_registry as ir

from .const import CONF_HOME_PLACE, DOMAIN, GUIDE_URL, OLDEST_SERVER_VERSION_WITH_PLACES
from .server.places import Places

SERVER_NEEDS_UPDATE = "server_needs_update"
PICK_HOME_PLACE = "pick_home_place"
HOME_PLACE_GONE = "home_place_gone"
_ISSUES = (SERVER_NEEDS_UPDATE, PICK_HOME_PLACE, HOME_PLACE_GONE)


@callback
def async_update_home_place_issues(hass: HomeAssistant, entry: ConfigEntry, places: Places) -> None:
    """Show the one thing that keeps it from being known who is home, if any."""
    current = _issue(entry, places)
    for issue in _ISSUES:
        if issue != current:
            ir.async_delete_issue(hass, DOMAIN, _issue_id(entry, issue))
    if current is not None:
        ir.async_create_issue(
            hass,
            DOMAIN,
            _issue_id(entry, current),
            is_fixable=False,
            learn_more_url=f"{GUIDE_URL}#pick-your-home",
            severity=ir.IssueSeverity.WARNING,
            translation_key=current,
            translation_placeholders={
                "family": entry.title,
                "oldest": OLDEST_SERVER_VERSION_WITH_PLACES,
            },
        )


@callback
def async_delete_home_place_issues(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Take them all away."""
    for issue in _ISSUES:
        ir.async_delete_issue(hass, DOMAIN, _issue_id(entry, issue))


def _issue(entry: ConfigEntry, places: Places) -> str | None:
    if places.server_too_old:
        return SERVER_NEEDS_UPDATE
    if CONF_HOME_PLACE not in entry.options:
        return PICK_HOME_PLACE if places.names else None
    home_place_id = entry.options[CONF_HOME_PLACE]
    # Whoever picked "no place" wants none.
    if home_place_id is None or home_place_id in places.names:
        return None
    return HOME_PLACE_GONE


def _issue_id(entry: ConfigEntry, issue: str) -> str:
    return f"{issue}_{entry.entry_id}"
