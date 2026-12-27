"""Constants of the NotHomeAlone integration."""

from datetime import timedelta

DOMAIN = "nothomealone"
NAME = "NotHomeAlone"

# The first NotHomeAlone release with connections (docs/spec.md#supported-versions).
OLDEST_SERVER_VERSION = "1.9.0"

REGULAR_REFRESH = timedelta(minutes=5)
