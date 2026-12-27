"""What the automation's log says when an action fails (docs/actions.md#when-it-fails)."""

import logging
import math
from enum import StrEnum

from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.translation import async_get_cached_translations

from .const import DOMAIN
from .messages import SOMETHING_WENT_WRONG, Message
from .server.errors import (
    ModuleSwitchedOffError,
    NotConfirmedError,
    PermissionMissingError,
    ServerError,
    TokenRefusedError,
    TooManyRequestsError,
    UnexpectedAnswerError,
)

_LOGGER = logging.getLogger(__name__)


class ActionMessage(StrEnum):
    """The key of each text, under `exceptions` in the translations."""

    CHOOSE_MEMBERS_OR_EVERYONE = "choose_members_or_everyone"
    NOT_MEMBERS_AND_EVERYONE = "not_members_and_everyone"
    MEMBER_GONE = "member_gone"
    MEMBER_OF_ANOTHER_FAMILY = "member_of_another_family"
    TITLE_LENGTH = "title_length"
    TEXT_LENGTH = "text_length"
    DESCRIPTION_LENGTH = "description_length"
    DUE_TIME_NEEDS_DATE = "due_time_needs_date"
    MAY_NOT_SEND_NOTIFICATIONS = "may_not_send_notifications"
    MAY_NOT_CREATE_TASKS = "may_not_create_tasks"
    TASKS_SWITCHED_OFF = "tasks_switched_off"
    CANNOT_BE_GIVEN_TASKS = "cannot_be_given_tasks"
    REFUSED_BY_SERVER = "refused_by_server"
    LIMIT_REACHED = "limit_reached"
    TOKEN_ENDED = "token_ended"  # noqa: S105 - the key of a text
    NOT_CONFIRMED = "not_confirmed"


@callback
def action_error[ErrorT: HomeAssistantError](
    hass: HomeAssistant, kind: type[ErrorT], message: Message
) -> ErrorT:
    """Make the error that ends an action, with its text in Home Assistant's own language.

    Given only the key, Home Assistant would always write the log in English. The key is there too,
    for who calls the action by hand and has another language.
    """
    texts = async_get_cached_translations(hass, hass.config.language, "exceptions", DOMAIN)
    text = texts.get(f"component.{DOMAIN}.exceptions.{message.key}.message")
    return kind(
        *(() if text is None else (text.format(**message.placeholders),)),
        translation_domain=DOMAIN,
        translation_key=message.key,
        translation_placeholders=message.placeholders,
    )


def message_for_notification(error: ServerError) -> Message:
    """Pick the message for a notification that wasn't sent."""
    match error:
        case PermissionMissingError(problem="connection-ability-needed"):
            return Message(ActionMessage.MAY_NOT_SEND_NOTIFICATIONS)
        case UnexpectedAnswerError(status=422, problem="validation-failed"):
            return Message(ActionMessage.MEMBER_GONE)
    return _message_for_any_action(error)


def message_for_task(error: ServerError, assignee: str | None) -> Message:
    """Pick the message for a task that wasn't created, given to a member by this name."""
    match error:
        case PermissionMissingError(
            problem="connection-ability-needed" | "module-permission-too-low"
        ):
            return Message(ActionMessage.MAY_NOT_CREATE_TASKS)
        case ModuleSwitchedOffError():
            return Message(ActionMessage.TASKS_SWITCHED_OFF)
        case UnexpectedAnswerError(problem="assignee-not-allowed") if assignee is not None:
            return Message(ActionMessage.CANNOT_BE_GIVEN_TASKS, {"member": assignee})
    return _message_for_any_action(error)


def _message_for_any_action(error: ServerError) -> Message:
    match error:
        case UnexpectedAnswerError(status=400, problem="validation-failed") if error.reasons:
            return Message(ActionMessage.REFUSED_BY_SERVER, {"reasons": "; ".join(error.reasons)})
        case TooManyRequestsError():
            minutes = math.ceil(error.retry_after / 60)
            return Message(ActionMessage.LIMIT_REACHED, {"minutes": str(minutes)})
        case TokenRefusedError():
            return Message(ActionMessage.TOKEN_ENDED)
        case NotConfirmedError():
            return Message(ActionMessage.NOT_CONFIRMED)
    # That message sends to the log.
    _LOGGER.error("The NotHomeAlone server didn't do what an action asked: %s", error)
    return Message(SOMETHING_WENT_WRONG)
