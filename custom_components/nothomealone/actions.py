"""The actions an automation can call (docs/actions.md)."""

from dataclasses import dataclass

import probatio
from homeassistant.core import HomeAssistant, ServiceCall, callback
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import service

from .action_messages import (
    ActionMessage,
    action_error,
    message_for_notification,
    message_for_task,
)
from .const import DOMAIN
from .coordinator import NotHomeAloneConfigEntry
from .devices import member_id_of
from .messages import Message
from .server.errors import ServerError
from .server.notifications import (
    NOTIFICATION_TEXT_MAX_LENGTH,
    NOTIFICATION_TITLE_MAX_LENGTH,
    NewNotification,
)
from .server.tasks import (
    TASK_CATEGORIES,
    TASK_DESCRIPTION_MAX_LENGTH,
    TASK_PRIORITIES,
    TASK_TITLE_MAX_LENGTH,
    NewTask,
)
from .server.text_length import length_for_server

SEND_NOTIFICATION = "send_notification"
CREATE_TASK = "create_task"

FAMILY = "config_entry_id"
TITLE = "title"
TEXT = "text"
MEMBERS = "members"
EVERYONE = "everyone"
DESCRIPTION = "description"
CATEGORY = "category"
PRIORITY = "priority"
MEMBER = "member"
DUE_DATE = "due_date"
DUE_TIME = "due_time"

_SEND_NOTIFICATION_SCHEMA = probatio.Schema(
    {
        probatio.Required(FAMILY): cv.string,
        probatio.Required(TITLE): cv.string,
        probatio.Optional(TEXT, default=""): cv.string,
        probatio.Optional(MEMBERS, default=[]): probatio.All(cv.ensure_list, [cv.string]),
        probatio.Optional(EVERYONE, default=False): cv.boolean,
    }
)
_CREATE_TASK_SCHEMA = probatio.Schema(
    {
        probatio.Required(FAMILY): cv.string,
        probatio.Required(TITLE): cv.string,
        probatio.Optional(DESCRIPTION, default=""): cv.string,
        probatio.Optional(CATEGORY): probatio.In(TASK_CATEGORIES),
        probatio.Optional(PRIORITY): probatio.In(TASK_PRIORITIES),
        probatio.Optional(MEMBER): cv.string,
        probatio.Optional(DUE_DATE): cv.date,
        probatio.Optional(DUE_TIME): cv.time,
    }
)

_LENGTH_MESSAGES = {
    TITLE: ActionMessage.TITLE_LENGTH,
    TEXT: ActionMessage.TEXT_LENGTH,
    DESCRIPTION: ActionMessage.DESCRIPTION_LENGTH,
}


@dataclass(frozen=True, slots=True)
class _PickedMember:
    """A member as picked by their device, with the name Home Assistant shows."""

    id: str
    name: str


@callback
def async_register_actions(hass: HomeAssistant) -> None:
    """Register both actions."""
    hass.services.async_register(
        DOMAIN, SEND_NOTIFICATION, _async_send_notification, _SEND_NOTIFICATION_SCHEMA
    )
    hass.services.async_register(DOMAIN, CREATE_TASK, _async_create_task, _CREATE_TASK_SCHEMA)


async def _async_send_notification(call: ServiceCall) -> None:
    """Send a notification to the picked members or to everyone."""
    family = _family(call)
    device_ids: list[str] = call.data[MEMBERS]
    everyone: bool = call.data[EVERYONE]
    if everyone and device_ids:
        raise _wrong_input(call, Message(ActionMessage.NOT_MEMBERS_AND_EVERYONE))
    if not everyone and not device_ids:
        raise _wrong_input(call, Message(ActionMessage.CHOOSE_MEMBERS_OR_EVERYONE))
    # A member picked twice, as a template may do, is asked for once.
    member_ids = dict.fromkeys(_member(call, family, device_id).id for device_id in device_ids)
    notification = NewNotification(
        title=_text(call, TITLE, 1, NOTIFICATION_TITLE_MAX_LENGTH),
        text=_text(call, TEXT, 0, NOTIFICATION_TEXT_MAX_LENGTH),
        member_ids=None if everyone else tuple(member_ids),
    )
    try:
        await family.runtime_data.api.send_notification(notification)
    except ServerError as error:
        message = message_for_notification(error)
        raise action_error(call.hass, HomeAssistantError, message) from error


async def _async_create_task(call: ServiceCall) -> None:
    """Create a task, for the picked member or for anyone."""
    family = _family(call)
    if DUE_TIME in call.data and DUE_DATE not in call.data:
        raise _wrong_input(call, Message(ActionMessage.DUE_TIME_NEEDS_DATE))
    assignee = _member(call, family, call.data[MEMBER]) if MEMBER in call.data else None
    task = NewTask(
        title=_text(call, TITLE, 1, TASK_TITLE_MAX_LENGTH),
        description=_text(call, DESCRIPTION, 0, TASK_DESCRIPTION_MAX_LENGTH),
        category=call.data.get(CATEGORY),
        priority=call.data.get(PRIORITY),
        assignee_id=None if assignee is None else assignee.id,
        due_date=call.data.get(DUE_DATE),
        due_time=call.data.get(DUE_TIME),
    )
    try:
        await family.runtime_data.api.create_task(task)
    except ServerError as error:
        message = message_for_task(error, None if assignee is None else assignee.name)
        raise action_error(call.hass, HomeAssistantError, message) from error


def _family(call: ServiceCall) -> NotHomeAloneConfigEntry:
    """Give the family that was chosen, or say that it isn't connected."""
    return service.async_get_config_entry(call.hass, DOMAIN, call.data[FAMILY])


def _member(call: ServiceCall, family: NotHomeAloneConfigEntry, device_id: str) -> _PickedMember:
    """Give the member of the family whose device was picked."""
    device = dr.async_get(call.hass).async_get(device_id)
    member_id = None if device is None else member_id_of(device)
    if device is None or member_id is None:
        raise _wrong_input(call, Message(ActionMessage.MEMBER_GONE))
    name = device.name_by_user or device.name or ""
    if device.config_entry_id != family.entry_id:
        placeholders = {"member": name, "family": family.title}
        raise _wrong_input(call, Message(ActionMessage.MEMBER_OF_ANOTHER_FAMILY, placeholders))
    return _PickedMember(member_id, name)


def _text(call: ServiceCall, name: str, minimum: int, maximum: int) -> str:
    """Give a text as the server keeps it, without the space around it, once it fits."""
    text: str = call.data[name].strip()
    if not minimum <= length_for_server(text) <= maximum:
        placeholders = {"minimum": str(minimum), "maximum": str(maximum)}
        raise _wrong_input(call, Message(_LENGTH_MESSAGES[name], placeholders))
    return text


def _wrong_input(call: ServiceCall, message: Message) -> ServiceValidationError:
    return action_error(call.hass, ServiceValidationError, message)
