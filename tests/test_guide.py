"""The guide's automations, run exactly as a family copies them (docs/guide.md and guide.pl.md)."""

import re
from datetime import timedelta
from pathlib import Path
from typing import Any

import pytest
from homeassistant.const import STATE_HOME, STATE_NOT_HOME, STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util
from homeassistant.util.yaml import parse_yaml
from pytest_homeassistant.common import (
    MockConfigEntry,
    async_fire_time_changed,
    async_mock_service,
)

from custom_components.nothomealone.const import CONF_HOME_PLACE
from custom_components.nothomealone.server.places import MEMBER_ARRIVED, MEMBER_LEFT

from .fake_server import HOME, FakeServer
from .helpers import a_moment, eventually, regular_refresh
from .module_items import task

pytestmark = pytest.mark.usefixtures("never_silent", "no_example_blueprints")

DOCS = Path(__file__).parent.parent / "docs"
GUIDE = DOCS / "guide.md"
GUIDE_IN_POLISH = DOCS / "guide.pl.md"
SCHOOL = "place-school"
OLA = "member-ola"
KUBA = "member-kuba"
OLA_TRACKER = "device_tracker.ola"
BUTTON = "input_button.dinner_is_ready"
WASHING_MACHINE = "sensor.washing_machine_power"

EVERYONE = "      everyone: true\n"
TO_HOME = "    to: home\n"

# The integration's entities in the Polish guide, with the same ones in the English guide.
POLISH_ENTITIES = {
    "event.kowalscy_zdarzenia_zadan": "event.the_kowalskis_task_events",
    "event.szkola_przybycia_i_wyjscia": "event.school_arrivals_and_departures",
    "calendar.kowalscy_kalendarz": "calendar.the_kowalskis_calendar",
    "todo.kowalscy_zadania_do_zrobienia": "todo.the_kowalskis_open_tasks",
}
# The rest that the Polish examples put in Polish. The longer of two that start alike is first.
POLISH_WORDS = {
    "Zaakceptowano obowiązek Oli": "Ola's chore was approved",
    "Zaakceptowano obowiązek": "A chore was approved",
    "Dobra robota!": "Well done!",
    "switch.konsola_do_gier": "switch.game_console",
    "Ola jest w domu": "Ola got home",
    "light.przedpokoj": "light.hall",
    "Ola wyszła ze szkoły": "Ola left school",
    "climate.pokoj_oli": "climate.olas_room",
    "input_button.obiad_gotowy": BUTTON,
    "Obiad gotowy": "Dinner is ready",
    "Chodźcie do stołu.": "Come to the table.",
    "Opróżnij pralkę": "Empty the washing machine",
    "sensor.pralka_moc": WASHING_MACHINE,
}


@pytest.fixture(autouse=True)
def _the_guides_family(hass: HomeAssistant, server: FakeServer, entry: MockConfigEntry) -> None:
    server.members = {OLA: "Ola", KUBA: "Kuba"}
    server.places = {HOME: "Home", SCHOOL: "School"}
    server.members_at_places = {OLA: {HOME: "not-at", SCHOOL: "at"}, KUBA: {SCHOOL: "at"}}
    hass.config_entries.async_update_entry(entry, options={CONF_HOME_PLACE: HOME})


def yaml_blocks(guide: Path = GUIDE) -> list[str]:
    """Give what a guide has to copy."""
    return re.findall(r"^```yaml\n(.*?)^```$", guide.read_text(), re.MULTILINE | re.DOTALL)


def example(alias: str) -> str:
    """Give the guide's automation with this name."""
    (found,) = [block for block in yaml_blocks() if block.startswith(f"alias: {alias}\n")]
    return found


async def automate(hass: HomeAssistant, automation: str) -> None:
    """Set up an automation, given as the text pasted into the editor."""
    assert await async_setup_component(hass, "automation", {"automation": parse_yaml(automation)})
    await hass.async_block_till_done()


async def approve(server: FakeServer, title: str, member: str) -> None:
    """Approve a chore that a member did."""
    chore = task(title, assigneeId=member, doneBy=member, status="done")
    server.tasks.append(chore)
    await server.send_event("tasks.task-approved", taskId=chore["id"])


def fields(calls: list[ServiceCall]) -> list[dict[str, Any]]:
    """Give what an action was called with."""
    return [dict(call.data) for call in calls]


async def minutes_pass(hass: HomeAssistant, minutes: float) -> None:
    """Move the time on."""
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(minutes=minutes))
    await hass.async_block_till_done(wait_background_tasks=False)


async def test_a_chore_was_approved(
    hass: HomeAssistant, server: FakeServer, connected: MockConfigEntry
) -> None:
    """The message names the member and the chore."""
    shown = async_mock_service(hass, "persistent_notification", "create")
    await automate(hass, example("A chore was approved"))

    await approve(server, "Bins", KUBA)

    await eventually(lambda: len(shown) == 1)
    assert fields(shown) == [{"title": "Well done!", "message": "Kuba: Bins"}]


async def test_one_members_chore_was_approved(
    hass: HomeAssistant, server: FakeServer, connected: MockConfigEntry
) -> None:
    """Another member's starts nothing."""
    switched_on = async_mock_service(hass, "switch", "turn_on")
    await automate(hass, example("Ola's chore was approved"))

    await approve(server, "Bins", KUBA)
    await a_moment()
    assert not switched_on

    await approve(server, "Dishes", OLA)
    await eventually(lambda: len(switched_on) == 1)
    assert fields(switched_on) == [{"entity_id": ["switch.game_console"]}]


async def test_a_member_got_home(
    hass: HomeAssistant, server: FakeServer, connected: MockConfigEntry
) -> None:
    """It starts from the member's tracker."""
    switched_on = async_mock_service(hass, "light", "turn_on")
    await automate(hass, example("Ola got home"))
    assert hass.states.is_state(OLA_TRACKER, STATE_NOT_HOME)

    server.members_at_places[OLA][HOME] = "at"
    await server.send_event(MEMBER_ARRIVED, memberId=OLA, placeId=HOME)

    await eventually(lambda: hass.states.is_state(OLA_TRACKER, STATE_HOME))
    await eventually(lambda: len(switched_on) == 1)
    assert fields(switched_on) == [{"entity_id": ["light.hall"]}]


def ola_got_home_only_from_away() -> str:
    """Give the guide's example with the lines that it offers against a start after a pause."""
    (only_from_away,) = [block for block in yaml_blocks() if block.lstrip().startswith("from:")]
    as_written = example("Ola got home")
    assert TO_HOME in as_written
    return as_written.replace(TO_HOME, only_from_away)


async def ola_is_told(hass: HomeAssistant, server: FakeServer, told: str, state: str) -> None:
    """Have the server tell this of Ola and the home place, and wait for the tracker."""
    server.members_at_places[OLA][HOME] = told
    await regular_refresh(hass, server)
    await eventually(lambda: hass.states.is_state(OLA_TRACKER, state))


async def test_a_pause_that_ends_at_home_starts_a_member_got_home(
    hass: HomeAssistant, server: FakeServer, connected: MockConfigEntry
) -> None:
    """NotHomeAlone tells a member whose location is Paused or Off as unknown."""
    switched_on = async_mock_service(hass, "light", "turn_on")
    await ola_is_told(hass, server, "unknown", STATE_UNKNOWN)
    await automate(hass, example("Ola got home"))

    await ola_is_told(hass, server, "at", STATE_HOME)

    await eventually(lambda: len(switched_on) == 1)


async def test_a_member_got_home_only_from_away(
    hass: HomeAssistant, server: FakeServer, connected: MockConfigEntry
) -> None:
    """The guide's way to avoid a start after a pause still starts for a real arrival."""
    switched_on = async_mock_service(hass, "light", "turn_on")
    await ola_is_told(hass, server, "unknown", STATE_UNKNOWN)
    await automate(hass, ola_got_home_only_from_away())

    await ola_is_told(hass, server, "at", STATE_HOME)
    await a_moment()
    assert not switched_on

    await ola_is_told(hass, server, "not-at", STATE_NOT_HOME)
    await ola_is_told(hass, server, "at", STATE_HOME)
    await eventually(lambda: len(switched_on) == 1)


@pytest.mark.parametrize(("only_from_away", "starts"), [(False, 1), (True, 0)])
async def test_a_reconnect_at_home(
    hass: HomeAssistant, connected: MockConfigEntry, *, only_from_away: bool, starts: int
) -> None:
    """The tracker coming back starts the example too, and the same lines avoid it."""
    switched_on = async_mock_service(hass, "light", "turn_on")
    hass.states.async_set(OLA_TRACKER, STATE_UNAVAILABLE)
    automation = ola_got_home_only_from_away() if only_from_away else example("Ola got home")
    await automate(hass, automation)

    hass.states.async_set(OLA_TRACKER, STATE_HOME)
    await a_moment()

    assert len(switched_on) == starts


async def test_a_member_left_a_place(
    hass: HomeAssistant, server: FakeServer, connected: MockConfigEntry
) -> None:
    """Another member's leaving starts nothing."""
    turned_on = async_mock_service(hass, "climate", "turn_on")
    await automate(hass, example("Ola left school"))

    server.members_at_places[KUBA][SCHOOL] = "not-at"
    await server.send_event(MEMBER_LEFT, memberId=KUBA, placeId=SCHOOL)
    await a_moment()
    assert not turned_on

    server.members_at_places[OLA][SCHOOL] = "not-at"
    await server.send_event(MEMBER_LEFT, memberId=OLA, placeId=SCHOOL)
    await eventually(lambda: len(turned_on) == 1)
    assert fields(turned_on) == [{"entity_id": ["climate.olas_room"]}]


async def test_dinner_is_ready(
    hass: HomeAssistant, server: FakeServer, connected: MockConfigEntry
) -> None:
    """Each press notifies everyone, and the button coming back doesn't."""
    hass.states.async_set(BUTTON, STATE_UNAVAILABLE)
    await automate(hass, example("Dinner is ready"))

    hass.states.async_set(BUTTON, "2026-12-26T17:00:00+00:00")
    await a_moment()
    assert not server.notifications

    hass.states.async_set(BUTTON, "2026-12-27T17:00:00+00:00")
    await eventually(lambda: len(server.notifications) == 1)
    assert server.notifications == [
        {"title": "Dinner is ready", "text": "Come to the table.", "memberIds": None}
    ]


async def test_dinner_is_ready_for_some_members(
    hass: HomeAssistant, server: FakeServer, connected: MockConfigEntry
) -> None:
    """The guide's other lines fit where it says."""
    (members,) = [block for block in yaml_blocks() if block.lstrip().startswith("members:")]
    for_everyone = example("Dinner is ready")
    assert EVERYONE in for_everyone
    hass.states.async_set(BUTTON, "unknown")
    await automate(hass, for_everyone.replace(EVERYONE, members))

    hass.states.async_set(BUTTON, "2026-12-27T17:00:00+00:00")

    await eventually(lambda: len(server.notifications) == 1)
    assert server.notifications[0]["memberIds"] == [OLA, KUBA]


async def test_empty_the_washing_machine(
    hass: HomeAssistant, server: FakeServer, connected: MockConfigEntry
) -> None:
    """It comes once the machine used little for 3 minutes, not at a pause."""
    hass.states.async_set(WASHING_MACHINE, "400")
    await automate(hass, example("Empty the washing machine"))

    hass.states.async_set(WASHING_MACHINE, "2")
    await minutes_pass(hass, 2)
    hass.states.async_set(WASHING_MACHINE, "300")
    await minutes_pass(hass, 4)
    assert not server.created_tasks

    hass.states.async_set(WASHING_MACHINE, "1")
    await minutes_pass(hass, 3.1)
    await eventually(lambda: len(server.created_tasks) == 1)
    assert server.created_tasks == [{"title": "Empty the washing machine", "category": "cleaning"}]


async def test_a_plug_that_comes_back_is_no_finished_washing(
    hass: HomeAssistant, server: FakeServer, connected: MockConfigEntry
) -> None:
    """A plug that lost its connection reads as below 5 again, with nothing washed."""
    hass.states.async_set(WASHING_MACHINE, "0")
    await automate(hass, example("Empty the washing machine"))

    for lost in (STATE_UNAVAILABLE, "unknown"):
        hass.states.async_set(WASHING_MACHINE, lost)
        await hass.async_block_till_done()
        hass.states.async_set(WASHING_MACHINE, "0")
        await minutes_pass(hass, 3.1)
        await a_moment()

    assert not server.created_tasks


def test_the_polish_guide_has_the_same_automations() -> None:
    """Only names and texts differ, so what is proved for the English ones holds for them."""
    in_english = []
    for block in yaml_blocks(GUIDE_IN_POLISH):
        text = block
        for polish, english in (POLISH_ENTITIES | POLISH_WORDS).items():
            text = text.replace(polish, english)
        in_english.append(parse_yaml(text))

    assert in_english == [parse_yaml(block) for block in yaml_blocks()]


async def test_the_polish_guide_has_the_entities_of_a_polish_home_assistant(
    hass: HomeAssistant, server: FakeServer, entry: MockConfigEntry
) -> None:
    """Their ids are made from the Polish names."""
    hass.config.language = "pl"
    server.places = {HOME: "Dom", SCHOOL: "Szkoła"}
    server.family_name = "Kowalscy"

    assert await hass.config_entries.async_setup(entry.entry_id)

    await eventually(lambda: all(hass.states.get(entity) for entity in POLISH_ENTITIES))
    await hass.config_entries.async_unload(entry.entry_id)
