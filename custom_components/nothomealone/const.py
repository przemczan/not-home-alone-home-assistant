"""Constants of the NotHomeAlone integration."""

from datetime import timedelta

DOMAIN = "nothomealone"
NAME = "NotHomeAlone"

# The first NotHomeAlone release with connections (docs/spec.md#supported-versions).
OLDEST_SERVER_VERSION = "1.29.0"
# The first one that tells who is at which place (docs/decisions/0009).
OLDEST_SERVER_VERSION_WITH_PLACES = "1.30.0"

GUIDE_URL = "https://github.com/przemczan/not-home-alone-home-assistant/blob/main/docs/guide.md"

# In the options: the id of the place picked as home, None for none, and nothing until it is asked.
CONF_HOME_PLACE = "home_place_id"

REGULAR_REFRESH = timedelta(minutes=5)

# How often the calendar, the shopping lists and the open tasks are read when no event tells of a
# change, and how long to wait after an event for others (docs/staying-up-to-date.md).
MODULE_REFRESH = timedelta(hours=1)
WAIT_FOR_MORE_EVENTS_SECONDS = 1.0
CALENDAR_DAYS_AHEAD = timedelta(days=30)

# An older event only refreshes what is shown, and starts no automation
# (docs/staying-up-to-date.md#missed-events-at-most-2-minutes-old).
MISSED_EVENT_MAX_AGE = timedelta(minutes=2)
# How long to wait before the task of an event is read once more, after a read that failed.
READ_TASK_AGAIN_SECONDS = 1.0
