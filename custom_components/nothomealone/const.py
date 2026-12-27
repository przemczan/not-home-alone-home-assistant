"""Constants of the NotHomeAlone integration."""

from datetime import timedelta

DOMAIN = "nothomealone"
NAME = "NotHomeAlone"

# The first NotHomeAlone release with connections (docs/spec.md#supported-versions).
OLDEST_SERVER_VERSION = "1.9.0"

REGULAR_REFRESH = timedelta(minutes=5)

# How often the calendar, the shopping lists and the open tasks are read when no event tells of a
# change, and how long to wait after an event for others (docs/staying-up-to-date.md).
MODULE_REFRESH = timedelta(hours=1)
WAIT_FOR_MORE_EVENTS_SECONDS = 1.0
CALENDAR_DAYS_AHEAD = timedelta(days=30)
