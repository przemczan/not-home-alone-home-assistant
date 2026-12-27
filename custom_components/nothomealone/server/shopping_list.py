"""Shopping lists, as NotHomeAlone's `packages/contracts/src/shopping-list/routes.ts` gives them."""

from dataclasses import dataclass
from datetime import datetime
from typing import Any, Self

from .answers import field, moment, number, optional


@dataclass(frozen=True, slots=True)
class ShoppingList:
    """A shared list, without its items."""

    id: str
    name: str
    archived: bool

    @classmethod
    def from_answer(cls, answer: Any) -> Self:
        """Read a list."""
        return cls(
            id=field(answer, "id", str),
            name=field(answer, "name", str),
            archived=optional(answer, "archivedAt", str) is not None,
        )


@dataclass(frozen=True, slots=True)
class ShoppingItem:
    """An item on a list. Its `unit` is the server's key, which a newer server may add to."""

    id: str
    name: str
    quantity: float
    unit: str | None
    note: str | None
    bought_at: datetime | None

    @classmethod
    def from_answer(cls, answer: Any) -> Self:
        """Read an item."""
        bought = optional(answer, "boughtAt", str) is not None
        return cls(
            id=field(answer, "id", str),
            name=field(answer, "name", str),
            quantity=number(answer, "quantity"),
            unit=optional(answer, "unit", str),
            note=optional(answer, "note", str),
            bought_at=moment(answer, "boughtAt") if bought else None,
        )


@dataclass(frozen=True, slots=True)
class ShoppingListDetails:
    """A list with its items, in the server's order."""

    list: ShoppingList
    items: tuple[ShoppingItem, ...]

    @classmethod
    def from_answer(cls, answer: Any) -> Self:
        """Read `GET /api/v1/shopping-list/lists/:listId`."""
        return cls(
            list=ShoppingList.from_answer(field(answer, "list", dict)),
            items=tuple(ShoppingItem.from_answer(item) for item in field(answer, "items", list)),
        )


def shopping_lists_from_answer(answer: Any) -> tuple[ShoppingList, ...]:
    """Read `GET /api/v1/shopping-list/lists`, archived ones included."""
    return tuple(ShoppingList.from_answer(item) for item in field(answer, "lists", list))
