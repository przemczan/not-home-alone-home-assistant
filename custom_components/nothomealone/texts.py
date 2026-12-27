"""What is written inside items and events, in Home Assistant's own language.

These aren't in `translations/`, as Home Assistant has no plurals there. The units and their
plurals are those of NotHomeAlone's own translations.
"""

from .server.calendar import Birthday
from .server.shopping_list import ShoppingItem
from .server.tasks import Task

_POLISH = "pl"

# By the server's key for a unit: one, and any other.
_ENGLISH_UNITS = {
    "pieces": ("piece", "pieces"),
    "pack": ("pack", "packs"),
    "bag": ("bag", "bags"),
    "can": ("can", "cans"),
    "bottle": ("bottle", "bottles"),
    "jar": ("jar", "jars"),
}
# The same in Polish: one, few (2 to 4, 22 to 24), many (5 to 21), and a part of one.
_POLISH_UNITS = {
    "pieces": ("szt.", "szt.", "szt.", "szt."),
    "pack": ("opakowanie", "opakowania", "opakowań", "opakowania"),
    "bag": ("torebka", "torebki", "torebek", "torebki"),
    "can": ("puszka", "puszki", "puszek", "puszki"),
    "bottle": ("butelka", "butelki", "butelek", "butelki"),
    "jar": ("słoik", "słoiki", "słoików", "słoika"),
}
_MEASURES = frozenset({"g", "dag", "kg", "ml", "l"})


def shopping_item_text(item: ShoppingItem, language: str) -> str:
    """Write an item with its amount, such as "Milk (2 l)"."""
    return _with_details(item.name, _amount(item, language))


def task_text(task: Task, assignee: str | None, language: str) -> str:
    """Write a task with who it is given to, and whether it waits for a Parent."""
    waiting = "czeka na akceptację" if _is_polish(language) else "waiting for approval"
    return _with_details(task.title, assignee, waiting if task.waiting_for_approval else None)


def birthday_title(birthday: Birthday, language: str) -> str:
    """Write whose birthday it is, and how old they turn when that is known."""
    title = "Urodziny" if _is_polish(language) else "Birthday"
    turns = None if birthday.turns is None else str(birthday.turns)
    return f"{title}: {_with_details(birthday.display_name, turns)}"


def _with_details(text: str, *details: str | None) -> str:
    known = ", ".join(detail for detail in details if detail)
    return f"{text} ({known})" if known else text


def _amount(item: ShoppingItem, language: str) -> str | None:
    if item.unit is None and item.quantity == 1:
        return None
    number = f"{item.quantity:.3f}".rstrip("0").rstrip(".")
    if _is_polish(language):
        number = number.replace(".", ",")
    unit = _unit(item.unit, item.quantity, language)
    return number if unit is None else f"{number} {unit}"


def _unit(unit: str | None, quantity: float, language: str) -> str | None:
    """Give the word for a unit, or None for one that a newer server added."""
    if unit is None or unit in _MEASURES:
        return unit
    if _is_polish(language):
        polish = _POLISH_UNITS.get(unit)
        return None if polish is None else polish[_polish_form(quantity)]
    english = _ENGLISH_UNITS.get(unit)
    return None if english is None else english[0 if quantity == 1 else 1]


def _polish_form(quantity: float) -> int:
    if quantity != int(quantity):
        return 3
    if quantity == 1:
        return 0
    few = quantity % 10 in (2, 3, 4) and quantity % 100 not in (12, 13, 14)
    return 1 if few else 2


def _is_polish(language: str) -> bool:
    return language == _POLISH
