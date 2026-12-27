"""What a connection sends as a notification, by NotHomeAlone's `packages/contracts`.

Its shape is `connectionNotificationSchema` in `src/integrations.ts`.
"""

from dataclasses import dataclass
from typing import Any

NOTIFICATION_TITLE_MAX_LENGTH = 100
NOTIFICATION_TEXT_MAX_LENGTH = 500


@dataclass(frozen=True, slots=True)
class NewNotification:
    """A notification to send, to everyone when it has no members."""

    title: str
    text: str
    member_ids: tuple[str, ...] | None

    def as_request(self) -> dict[str, Any]:
        """Write the body of `POST /api/v1/integrations/notifications`."""
        request: dict[str, Any] = {
            "title": self.title,
            "memberIds": None if self.member_ids is None else list(self.member_ids),
        }
        if self.text:
            request["text"] = self.text
        return request
