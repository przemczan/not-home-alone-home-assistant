"""English and Polish have the same texts, and the page says what the form says."""

import json
from pathlib import Path
from string import Formatter
from typing import Any

from custom_components.nothomealone.action_messages import ActionMessage
from custom_components.nothomealone.event import (
    _HOME_OR_AWAY_EVENT_TYPES,
    _PLACE_EVENT_TYPES,
    _TASK_EVENT_TYPES,
)

TRANSLATIONS = Path(__file__).parent.parent / "custom_components" / "nothomealone" / "translations"


def texts(language: str) -> dict[str, str]:
    """Give each text of a language by its path."""

    def flatten(value: Any, path: str) -> dict[str, str]:
        if isinstance(value, str):
            return {path: value}
        return {
            key: text
            for name, part in value.items()
            for key, text in flatten(part, f"{path}.{name}" if path else name).items()
        }

    return flatten(json.loads((TRANSLATIONS / f"{language}.json").read_text()), "")


def placeholders(text: str) -> set[str]:
    """Name what goes in a text."""
    return {name for _, name, _, _ in Formatter().parse(text) if name}


def test_both_languages_have_the_same_texts() -> None:
    """Each text is in both, with the same placeholders."""
    english, polish = texts("en"), texts("pl")
    assert english.keys() == polish.keys()
    for path, text in english.items():
        assert placeholders(text) == placeholders(polish[path]), path


def test_the_page_says_the_same_as_the_form() -> None:
    """What went wrong reads the same wherever it shows, and the rest is what actions say."""
    for language in ("en", "pl"):
        by_path = texts(language)
        of_actions = set()
        for path, text in by_path.items():
            if path.startswith("exceptions."):
                key = path.split(".")[1]
                if f"config.error.{key}" in by_path:
                    assert by_path[f"config.error.{key}"] == text
                else:
                    of_actions.add(key)
        assert of_actions == set(ActionMessage)


def test_each_family_event_has_a_name() -> None:
    """The automation editor shows them."""
    by_path = texts("en")
    for entity, event_types in (
        ("task_events", _TASK_EVENT_TYPES),
        ("home_or_away_events", _HOME_OR_AWAY_EVENT_TYPES),
        ("place_events", _PLACE_EVENT_TYPES),
    ):
        path = f"entity.event.{entity}.state_attributes.event_type.state."
        named = {key.removeprefix(path) for key in by_path if key.startswith(path)}
        assert named == set(event_types.values())
