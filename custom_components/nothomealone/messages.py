"""What someone is told when the server can't be used (docs/connecting.md#messages).

Each key has its text in the translations twice: under `config.error` for the forms, and under
`exceptions` for the family's page.
"""

import math
from dataclasses import dataclass, field

from .const import OLDEST_SERVER_VERSION
from .server.errors import (
    AddressNotValidError,
    CannotReachServerError,
    CertificateNotTrustedError,
    LiveEventsBlockedError,
    NoNotHomeAloneServerError,
    ServerTooOldError,
    TokenRefusedError,
    TooManyRequestsError,
)

ADDRESS_NOT_VALID = "address_not_valid"
CANNOT_REACH_SERVER = "cannot_reach_server"
CERTIFICATE_NOT_TRUSTED = "certificate_not_trusted"
NO_NOTHOMEALONE_SERVER = "no_nothomealone_server"
SERVER_TOO_OLD = "server_too_old"
TOKEN_REFUSED = "token_refused"  # noqa: S105 - the key of a text
LIVE_EVENTS_BLOCKED = "live_events_blocked"
TOO_MANY_REQUESTS = "too_many_requests"
SOMETHING_WENT_WRONG = "something_went_wrong"


@dataclass(frozen=True, slots=True)
class Message:
    """A text by its key in the translations, with what goes in it."""

    key: str
    placeholders: dict[str, str] = field(default_factory=dict)


def message_for(error: Exception, address: str) -> Message:  # noqa: PLR0911 - one for each error
    """Pick the message for what went wrong at an address."""
    match error:
        case AddressNotValidError():
            return Message(ADDRESS_NOT_VALID)
        case CertificateNotTrustedError():
            return Message(CERTIFICATE_NOT_TRUSTED, {"address": address})
        case CannotReachServerError():
            return Message(CANNOT_REACH_SERVER, {"address": address})
        case NoNotHomeAloneServerError():
            return Message(NO_NOTHOMEALONE_SERVER)
        case ServerTooOldError():
            return Message(
                SERVER_TOO_OLD, {"release": error.release, "oldest": OLDEST_SERVER_VERSION}
            )
        case TokenRefusedError():
            return Message(TOKEN_REFUSED)
        case LiveEventsBlockedError():
            return Message(LIVE_EVENTS_BLOCKED)
        case TooManyRequestsError():
            return Message(TOO_MANY_REQUESTS, {"minutes": str(math.ceil(error.retry_after / 60))})
    return Message(SOMETHING_WENT_WRONG)
