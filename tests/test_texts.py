"""What is written inside items, by NotHomeAlone's own rules (docs/what-it-shows.md)."""

from datetime import date

import pytest

from custom_components.nothomealone.server.calendar import Birthday
from custom_components.nothomealone.server.shopping_list import ShoppingItem
from custom_components.nothomealone.server.tasks import Task
from custom_components.nothomealone.texts import birthday_title, shopping_item_text, task_text

from .module_items import UNIT_KEYS


@pytest.mark.parametrize(
    ("quantity", "unit", "english", "polish"),
    [
        (1, None, "X", "X"),
        (2, None, "X (2)", "X (2)"),
        (0.5, None, "X (0.5)", "X (0,5)"),
        (100, None, "X (100)", "X (100)"),
        (2, "l", "X (2 l)", "X (2 l)"),
        (1.25, "kg", "X (1.25 kg)", "X (1,25 kg)"),
        (1, "pieces", "X (1 piece)", "X (1 szt.)"),
        (10, "pieces", "X (10 pieces)", "X (10 szt.)"),
        (1, "jar", "X (1 jar)", "X (1 słoik)"),
        (3, "jar", "X (3 jars)", "X (3 słoiki)"),
        (5, "jar", "X (5 jars)", "X (5 słoików)"),
        (12, "jar", "X (12 jars)", "X (12 słoików)"),
        (21, "jar", "X (21 jars)", "X (21 słoików)"),
        (22, "jar", "X (22 jars)", "X (22 słoiki)"),
        (112, "jar", "X (112 jars)", "X (112 słoików)"),
        (1.5, "jar", "X (1.5 jars)", "X (1,5 słoika)"),
        (3, "barrel", "X (3)", "X (3)"),
    ],
)
def test_amounts(quantity: float, unit: str | None, english: str, polish: str) -> None:
    """Units follow each language's plurals, and one that isn't known is left out."""
    item = ShoppingItem("1", "X", quantity, unit, None, None)
    assert shopping_item_text(item, "en") == english
    assert shopping_item_text(item, "pl") == polish
    assert shopping_item_text(item, "de") == english


def test_every_unit_of_the_server_has_a_word() -> None:
    """In both languages, by the server's own keys."""
    items = [ShoppingItem("1", "X", 5, unit, None, None) for unit in UNIT_KEYS]
    measures = ["X (5 g)", "X (5 dag)", "X (5 kg)", "X (5 ml)", "X (5 l)"]
    assert [shopping_item_text(item, "en") for item in items] == [
        "X (5 pieces)",
        "X (5 packs)",
        "X (5 bags)",
        "X (5 cans)",
        "X (5 bottles)",
        "X (5 jars)",
        *measures,
    ]
    assert [shopping_item_text(item, "pl") for item in items] == [
        "X (5 szt.)",
        "X (5 opakowań)",
        "X (5 torebek)",
        "X (5 puszek)",
        "X (5 butelek)",
        "X (5 słoików)",
        *measures,
    ]


@pytest.mark.parametrize(
    ("assignee", "waiting", "english", "polish"),
    [
        (None, False, "Bins", "Bins"),
        ("Ola", False, "Bins (Ola)", "Bins (Ola)"),
        ("Ola", True, "Bins (Ola, waiting for approval)", "Bins (Ola, czeka na akceptację)"),
        (None, True, "Bins (waiting for approval)", "Bins (czeka na akceptację)"),
    ],
)
def test_tasks(assignee: str | None, waiting: bool, english: str, polish: str) -> None:
    """They say who a task is given to, and that it waits for a Parent."""
    task = Task("1", "Bins", "", "cleaning", "medium", None, None, None, None, waiting)
    assert task_text(task, assignee, "en") == english
    assert task_text(task, assignee, "pl") == polish


def test_birthdays() -> None:
    """The age shows when it is known."""
    day = date(2026, 12, 29)
    assert birthday_title(Birthday("1", "Ola", day, None), "en") == "Birthday: Ola"
    assert birthday_title(Birthday("1", "Ola", day, 9), "en") == "Birthday: Ola (9)"
    assert birthday_title(Birthday("1", "Ola", day, 9), "pl") == "Urodziny: Ola (9)"
