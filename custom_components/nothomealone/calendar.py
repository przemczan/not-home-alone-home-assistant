"""The family's calendar (docs/what-it-shows.md#calendar)."""

import logging
from datetime import datetime, timedelta
from functools import partial

from homeassistant.components.calendar import CalendarEntity, CalendarEvent
from homeassistant.const import CONF_ADDRESS, Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from .const import DOMAIN
from .coordinator import NotHomeAloneConfigEntry
from .entity import ModuleEntity, async_keep_entities
from .messages import SOMETHING_WENT_WRONG, message_for
from .server.calendar import Birthday, Occurrence
from .server.errors import ModuleSwitchedOffError, PermissionMissingError, ServerError
from .shared_modules import SharedCalendar
from .texts import birthday_title

_LOGGER = logging.getLogger(__name__)

# Reads of other periods may go side by side.
PARALLEL_UPDATES = 0


async def async_setup_entry(
    _hass: HomeAssistant,
    entry: NotHomeAloneConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the calendar while the connection may view it."""
    calendar = entry.runtime_data.calendar
    unique_id = f"{entry.runtime_data.data.connection.family_id}_calendar"
    async_keep_entities(
        calendar,
        Platform.CALENDAR,
        unique_id,
        lambda _: {unique_id: partial(FamilyCalendar, calendar, unique_id)},
        async_add_entities,
    )


class FamilyCalendar(ModuleEntity[SharedCalendar], CalendarEntity):
    """The family's shared events and birthdays."""

    _attr_translation_key = "calendar"

    @property
    def event(self) -> CalendarEvent | None:
        """Give the event that goes on, or the next one."""
        now = dt_util.now()
        return min(
            (
                event
                for event in self._events_of(self._module.content or ())
                if event.end_datetime_local > now
            ),
            key=_by_time,
            default=None,
        )

    async def async_get_events(
        self, hass: HomeAssistant, start_date: datetime, end_date: datetime
    ) -> list[CalendarEvent]:
        """Give the events of a period, whose end isn't part of it."""
        start, end = dt_util.as_local(start_date), dt_util.as_local(end_date)
        last_day = max(start.date(), (end - timedelta.resolution).date())
        coordinator = self._module.coordinator
        try:
            occurrences = await coordinator.api.occurrences(
                start.date(), last_day, hass.config.time_zone
            )
        except PermissionMissingError, ModuleSwitchedOffError:
            # The module's own read takes the calendar away.
            coordinator.config_entry.async_create_background_task(
                hass, self._module.async_read_everything(), f"{DOMAIN} calendar refused"
            )
            return []
        except ServerError as error:
            message = message_for(error, coordinator.config_entry.data[CONF_ADDRESS])
            if message.key == SOMETHING_WENT_WRONG:
                _LOGGER.error("A period of the calendar can't be read: %s", error)  # noqa: TRY400
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key=message.key,
                translation_placeholders=message.placeholders,
            ) from error
        return sorted(
            (
                event
                for event in self._events_of(occurrences)
                if event.start_datetime_local < end
                # The second part is for an event that ends as it starts.
                and (event.end_datetime_local > start or event.start_datetime_local >= start)
            ),
            key=_by_time,
        )

    def _events_of(self, occurrences: tuple[Occurrence, ...]) -> list[CalendarEvent]:
        language = self.hass.config.language
        return [_calendar_event(occurrence, language) for occurrence in occurrences]


def _by_time(event: CalendarEvent) -> tuple[datetime, datetime]:
    return event.start_datetime_local, event.end_datetime_local


def _calendar_event(occurrence: Occurrence, language: str) -> CalendarEvent:
    """Turn it into Home Assistant's, where the end of an all-day event is the day after."""
    if isinstance(occurrence, Birthday):
        return CalendarEvent(
            start=occurrence.date,
            end=occurrence.date + timedelta(days=1),
            summary=birthday_title(occurrence, language),
            uid=occurrence.id,
        )
    start, end = occurrence.start, occurrence.end
    return CalendarEvent(
        start=dt_util.as_local(start) if isinstance(start, datetime) else start,
        end=dt_util.as_local(end) if isinstance(end, datetime) else end + timedelta(days=1),
        summary=occurrence.title,
        location=occurrence.place or None,
        uid=occurrence.event_id,
        recurrence_id=occurrence.occurrence,
    )
