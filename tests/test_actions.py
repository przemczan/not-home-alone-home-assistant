"""Sending a notification and creating a task from an automation (docs/actions.md)."""

from collections.abc import AsyncGenerator
from pathlib import Path
from typing import Any

import pytest
from homeassistant.config_entries import SOURCE_REAUTH, ConfigEntryState
from homeassistant.const import CONF_ADDRESS, CONF_TOKEN
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.selector import validate_selector
from homeassistant.setup import async_setup_component
from homeassistant.util.yaml import load_yaml_dict
from pytest_homeassistant.common import MockConfigEntry

from custom_components.nothomealone import actions
from custom_components.nothomealone.const import DOMAIN
from custom_components.nothomealone.devices import MEMBER_MODEL_ID
from custom_components.nothomealone.server.tasks import TASK_CATEGORIES, TASK_PRIORITIES

from .fake_server import ANNA, FAMILY_ID, OLEK, TOKEN, FakeServer, problem
from .helpers import eventually, warnings
from .test_translations import TRANSLATIONS, texts

NOTIFICATIONS = "/api/v1/integrations/notifications"
TASKS = "/api/v1/integrations/tasks"
EWA = "member-ewa"
SERVICES = TRANSLATIONS.parent / "services.yaml"
OTHER_FAMILY_ID = "5b0c2f39-4a0e-4b57-9a55-0c1de3f7a002"

SEND = actions.SEND_NOTIFICATION
CREATE = actions.CREATE_TASK

ENGLISH = texts("en")
NOT_CONFIRMED = "NotHomeAlone didn't confirm it. It may have been done all the same."
MEMBER_GONE = "One of the chosen members isn't in the family any more. Choose the members again."


@pytest.fixture
async def other_server() -> AsyncGenerator[FakeServer]:
    """Run the server of a second family."""
    fake_server = FakeServer()
    fake_server.family_id = OTHER_FAMILY_ID
    fake_server.family_name = "The Nowaks"
    fake_server.members = {EWA: "Ewa"}
    await fake_server.start()
    yield fake_server
    await fake_server.stop()


@pytest.fixture
async def other_family(
    hass: HomeAssistant, connected: MockConfigEntry, other_server: FakeServer
) -> AsyncGenerator[MockConfigEntry]:
    """Connect a second family beside the first."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id=OTHER_FAMILY_ID,
        title="The Nowaks",
        data={CONF_ADDRESS: other_server.address, CONF_TOKEN: TOKEN},
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await eventually(lambda: entry.runtime_data.last_refetch_time is not None)
    yield entry
    await hass.config_entries.async_unload(entry.entry_id)


def device(hass: HomeAssistant, entry: MockConfigEntry, id_: str) -> str:
    """Give the id of a member's or a family's device."""
    found = dr.async_get(hass).async_get_device_by_identifier((DOMAIN, id_), entry.entry_id)
    assert found is not None
    return found.id


async def call(hass: HomeAssistant, entry: MockConfigEntry, action: str, **fields: Any) -> None:
    """Call an action for a family."""
    data = {"config_entry_id": entry.entry_id, **fields}
    await hass.services.async_call(DOMAIN, action, data, blocking=True)


async def failure(
    hass: HomeAssistant, entry: MockConfigEntry, action: str, **fields: Any
) -> HomeAssistantError:
    """Call an action that must fail, and give its error."""
    with pytest.raises(HomeAssistantError) as caught:
        await call(hass, entry, action, **fields)
    return caught.value


async def test_notify_one_member_several_and_everyone(
    hass: HomeAssistant, server: FakeServer, connected: MockConfigEntry
) -> None:
    """Exactly what was given is sent, and no member as the author."""
    anna, olek = (device(hass, connected, member) for member in (ANNA, OLEK))

    await call(hass, connected, SEND, title=" Washing ", text="It is done\n", members=anna)
    await call(hass, connected, SEND, title="Washing", members=[olek, anna, olek])
    await call(hass, connected, SEND, title="Washing", text=" ", everyone=True)

    assert server.notifications == [
        {"title": "Washing", "text": "It is done", "memberIds": [ANNA]},
        {"title": "Washing", "memberIds": [OLEK, ANNA]},
        {"title": "Washing", "memberIds": None},
    ]
    assert len(set(server.idempotency_keys)) == 3
    assert server.requests_with_token[NOTIFICATIONS] == 3


async def test_create_a_task_with_its_title_only_and_with_everything(
    hass: HomeAssistant, server: FakeServer, connected: MockConfigEntry
) -> None:
    """What is left out is the server's to fill in, and the time goes as it was written."""
    await call(hass, connected, CREATE, title="Empty the washing machine")
    await call(
        hass,
        connected,
        CREATE,
        title="Walk the dog",
        description="Twice round the park",
        category="pet-care",
        priority="high",
        member=device(hass, connected, OLEK),
        due_date="2027-01-02",
        due_time="07:05:59",
    )

    assert server.created_tasks == [
        {"title": "Empty the washing machine"},
        {
            "title": "Walk the dog",
            "description": "Twice round the park",
            "category": "pet-care",
            "priority": "high",
            "assigneeId": OLEK,
            "dueDate": "2027-01-02",
            "dueTime": "07:05",
        },
    ]


async def test_the_longest_texts(
    hass: HomeAssistant, server: FakeServer, connected: MockConfigEntry
) -> None:
    """They fit, and the server counts an emoji as two."""
    await call(hass, connected, SEND, title="🧺" * 50, text="x" * 500, everyone=True)
    await call(hass, connected, CREATE, title="x" * 120, description="x" * 2000)
    assert (len(server.notifications), len(server.created_tasks)) == (1, 1)


@pytest.mark.parametrize(
    ("action", "fields", "message"),
    [
        (SEND, {"title": "X"}, "Choose the members to notify, or Everyone."),
        (SEND, {"title": "X", "members": []}, "Choose the members to notify, or Everyone."),
        (
            SEND,
            {"title": "X", "members": ["any"], "everyone": True},
            "Choose either members or Everyone, not both.",
        ),
        (SEND, {"title": "X", "members": ["gone"]}, MEMBER_GONE),
        (SEND, {"title": " ", "everyone": True}, "Title must have 1 to 100 characters."),
        (SEND, {"title": "x" * 101, "everyone": True}, "Title must have 1 to 100 characters."),
        (SEND, {"title": "🧺" * 51, "everyone": True}, "Title must have 1 to 100 characters."),
        (
            SEND,
            {"title": "X", "text": "x" * 501, "everyone": True},
            "Text must have 0 to 500 characters.",
        ),
        (CREATE, {"title": "X", "member": "gone"}, MEMBER_GONE),
        (CREATE, {"title": "x" * 121}, "Title must have 1 to 120 characters."),
        (
            CREATE,
            {"title": "X", "description": "x" * 2001},
            "Description must have 0 to 2000 characters.",
        ),
        (CREATE, {"title": "X", "due_time": "07:00"}, "A due time needs a due date."),
    ],
)
async def test_what_is_wrong_before_the_server_is_called(
    hass: HomeAssistant,
    server: FakeServer,
    connected: MockConfigEntry,
    action: str,
    fields: dict[str, Any],
    message: str,
) -> None:
    """It is said without asking the server."""
    error = await failure(hass, connected, action, **fields)
    assert isinstance(error, ServiceValidationError)
    assert str(error) == message
    assert server.requests[NOTIFICATIONS] + server.requests[TASKS] == 0


async def test_the_family_is_no_member(
    hass: HomeAssistant, server: FakeServer, connected: MockConfigEntry
) -> None:
    """Its own device isn't offered, and is refused when it is written by hand."""
    family = device(hass, connected, FAMILY_ID)
    error = await failure(hass, connected, SEND, title="X", members=[family])
    assert str(error) == MEMBER_GONE


@pytest.mark.parametrize(
    ("action", "path", "answer", "message"),
    [
        (
            SEND,
            NOTIFICATIONS,
            problem(403, "connection-ability-needed"),
            ENGLISH["exceptions.may_not_send_notifications.message"],
        ),
        *(
            (
                CREATE,
                TASKS,
                problem(403, name),
                ENGLISH["exceptions.may_not_create_tasks.message"],
            )
            for name in ("connection-ability-needed", "module-permission-too-low")
        ),
        (
            CREATE,
            TASKS,
            problem(404, "module-switched-off"),
            "Tasks are switched off in this family.",
        ),
        (
            CREATE,
            TASKS,
            problem(422, "assignee-not-allowed"),
            "Anna can't be given tasks. Check that they may use Tasks in NotHomeAlone.",
        ),
        (SEND, NOTIFICATIONS, problem(422, "validation-failed"), MEMBER_GONE),
        *(
            (
                action,
                path,
                problem(400, "validation-failed", reasons=["title: too long", "text: too odd"]),
                "The server refused what was sent: title: too long; text: too odd",
            )
            for action, path in ((SEND, NOTIFICATIONS), (CREATE, TASKS))
        ),
        *(
            (
                action,
                path,
                problem(429, "rate-limited", {"Retry-After": "601"}),
                "The limit is reached. Try again in 11 minutes.",
            )
            for action, path in ((SEND, NOTIFICATIONS), (CREATE, TASKS))
        ),
    ],
)
async def test_what_the_server_refuses(
    hass: HomeAssistant,
    server: FakeServer,
    connected: MockConfigEntry,
    action: str,
    path: str,
    answer: Any,
    message: str,
) -> None:
    """The action says why, and doesn't try again."""
    server.answers_instead[path] = answer
    anna = device(hass, connected, ANNA)
    picked = {"members": [anna]} if action == SEND else {"member": anna}

    error = await failure(hass, connected, action, title="X", **picked)

    assert str(error) == message
    assert error.translation_domain == DOMAIN
    assert server.requests[path] == 1


async def test_a_member_who_left_since_the_last_refresh(
    hass: HomeAssistant, server: FakeServer, connected: MockConfigEntry
) -> None:
    """Their device is still there, and the server refuses them."""
    olek = device(hass, connected, OLEK)
    del server.members[OLEK]
    error = await failure(hass, connected, SEND, title="X", members=[olek])
    assert str(error) == MEMBER_GONE
    assert server.notifications == []


async def test_an_ability_that_is_not_given(
    hass: HomeAssistant, server: FakeServer, connected: MockConfigEntry
) -> None:
    """Nothing is sent or created."""
    server.abilities |= {"sendNotifications": False, "createTasks": False}
    sending = await failure(hass, connected, SEND, title="X", everyone=True)
    creating = await failure(hass, connected, CREATE, title="X")
    assert sending.translation_key == "may_not_send_notifications"
    assert creating.translation_key == "may_not_create_tasks"
    assert server.notifications + server.created_tasks == []


async def test_a_token_that_ended_is_asked_for(
    hass: HomeAssistant, server: FakeServer, connected: MockConfigEntry
) -> None:
    """The action says so, and the form for a new one comes."""
    server.tokens.clear()

    error = await failure(hass, connected, SEND, title="X", everyone=True)

    assert str(error) == ENGLISH["exceptions.token_ended.message"]
    await eventually(
        lambda: any(
            flow["context"]["source"] == SOURCE_REAUTH
            for flow in hass.config_entries.flow.async_progress()
        )
    )


@pytest.mark.parametrize("lost", [1, 2])
async def test_a_lost_answer_does_nothing_twice(
    hass: HomeAssistant, server: FakeServer, connected: MockConfigEntry, lost: int
) -> None:
    """Each try has the same key."""
    server.answers_to_lose = lost
    await call(hass, connected, SEND, title="X", everyone=True)
    assert len(server.idempotency_keys) == lost + 1
    assert len(set(server.idempotency_keys)) == 1

    server.idempotency_keys.clear()
    server.answers_to_lose = lost
    await call(hass, connected, CREATE, title="X")
    assert len(server.idempotency_keys) == lost + 1
    assert len(set(server.idempotency_keys)) == 1

    assert (len(server.notifications), len(server.created_tasks)) == (1, 1)


@pytest.mark.parametrize("status", [500, 503])
async def test_a_server_that_keeps_failing(
    hass: HomeAssistant, server: FakeServer, connected: MockConfigEntry, status: int
) -> None:
    """After three tries, the action says that nothing is certain."""
    server.answers_instead[TASKS] = problem(status, "internal-error")
    error = await failure(hass, connected, CREATE, title="X")
    assert str(error) == NOT_CONFIRMED
    assert server.requests[TASKS] == 3


async def test_a_server_that_cannot_be_reached(
    hass: HomeAssistant, server: FakeServer, connected: MockConfigEntry
) -> None:
    """The same is said."""
    await server.stop()
    error = await failure(hass, connected, SEND, title="X", everyone=True)
    assert str(error) == NOT_CONFIRMED


async def test_an_answer_that_is_not_the_servers(
    hass: HomeAssistant,
    server: FakeServer,
    connected: MockConfigEntry,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """The log has the details that the message sends to."""
    server.answers_instead[TASKS] = problem(404, "not-found")
    error = await failure(hass, connected, CREATE, title="X")
    assert str(error) == "Something went wrong. The log has the details."
    assert any("404, not-found" in line for line in warnings(caplog))


async def test_two_families(
    hass: HomeAssistant,
    server: FakeServer,
    other_server: FakeServer,
    connected: MockConfigEntry,
    other_family: MockConfigEntry,
) -> None:
    """Each call reaches the family that was chosen, and none mixes their members."""
    anna, ewa = device(hass, connected, ANNA), device(hass, other_family, EWA)

    await call(hass, other_family, SEND, title="Everyone", everyone=True)
    await call(hass, other_family, SEND, title="Ewa", members=[ewa])
    await call(hass, connected, CREATE, title="Anyone")
    await call(hass, connected, CREATE, title="Anna", member=anna)

    assert (server.notifications, other_server.created_tasks) == ([], [])
    assert [sent["memberIds"] for sent in other_server.notifications] == [None, [EWA]]
    assert [task["title"] for task in server.created_tasks] == ["Anyone", "Anna"]

    mixed = await failure(hass, connected, SEND, title="X", members=[anna, ewa])
    given = await failure(hass, other_family, CREATE, title="X", member=anna)

    assert str(mixed) == "Ewa isn't in the family The Kowalskis."
    assert str(given) == "Anna isn't in the family The Nowaks."
    assert server.notifications == []
    assert other_server.created_tasks == []


async def test_a_family_that_is_not_connected(
    hass: HomeAssistant, server: FakeServer, connected: MockConfigEntry
) -> None:
    """The actions stay, and Home Assistant says that the family isn't loaded."""
    await hass.config_entries.async_unload(connected.entry_id)
    assert connected.state is ConfigEntryState.NOT_LOADED
    error = await failure(hass, connected, SEND, title="X", everyone=True)
    assert error.translation_key == "service_config_entry_not_loaded"


@pytest.mark.parametrize("language", ["en", "pl"])
async def test_the_automations_log_says_why(
    hass: HomeAssistant,
    server: FakeServer,
    entry: MockConfigEntry,
    caplog: pytest.LogCaptureFixture,
    tmp_path: Path,
    language: str,
) -> None:
    """In Home Assistant's own language."""
    hass.config.language = language
    assert await hass.config_entries.async_setup(entry.entry_id)
    # Setting up automations writes example blueprints there.
    hass.config.config_dir = str(tmp_path)
    server.abilities["sendNotifications"] = False
    automation = {
        "alias": "Washing",
        "triggers": {"trigger": "event", "event_type": "washing_done"},
        "actions": {
            "action": f"{DOMAIN}.{SEND}",
            "data": {"config_entry_id": entry.entry_id, "title": "Washing", "everyone": True},
        },
    }
    assert await async_setup_component(hass, "automation", {"automation": automation})

    hass.bus.async_fire("washing_done")

    message = texts(language)["exceptions.may_not_send_notifications.message"]
    await eventually(lambda: message in caplog.text)
    await hass.config_entries.async_unload(entry.entry_id)


async def test_the_automation_editor(hass: HomeAssistant, connected: MockConfigEntry) -> None:
    """It shows each field with a name, and offers the members and not the family."""
    descriptions = await hass.async_add_executor_job(load_yaml_dict, str(SERVICES))
    for action, schema in (
        (SEND, actions._SEND_NOTIFICATION_SCHEMA),
        (CREATE, actions._CREATE_TASK_SCHEMA),
    ):
        fields = descriptions[action]["fields"]
        for field in fields.values():
            validate_selector(field["selector"])
        assert fields.keys() == {str(key) for key in schema.schema}
        named = f"services.{action}.fields."
        assert fields.keys() == {
            path.removeprefix(named).split(".")[0] for path in ENGLISH if path.startswith(named)
        }

    member_filter = {"integration": DOMAIN, "model_id": MEMBER_MODEL_ID}
    task_fields = descriptions[CREATE]["fields"]
    members = descriptions[SEND]["fields"]["members"]["selector"]["device"]
    assert members["multiple"]
    assert members["filter"] == [member_filter]
    assert task_fields["member"]["selector"]["device"]["filter"] == [member_filter]
    for field, options in (("category", TASK_CATEGORIES), ("priority", TASK_PRIORITIES)):
        assert task_fields[field]["selector"]["select"]["options"] == list(options)
        assert {f"selector.{field}.options.{option}" for option in options} == {
            path for path in ENGLISH if path.startswith(f"selector.{field}.")
        }

    offered = {
        found.name
        for found in dr.async_entries_for_config_entry(dr.async_get(hass), connected.entry_id)
        if found.model_id == MEMBER_MODEL_ID
    }
    assert offered == {"Anna", "Olek"}
