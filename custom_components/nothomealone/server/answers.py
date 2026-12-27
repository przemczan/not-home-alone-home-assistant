"""Reading the fields of the server's answers, whose JSON could hold anything."""

from collections.abc import Mapping
from datetime import UTC, date, datetime
from typing import Any

from .errors import UnexpectedAnswerError


def field[FieldT](answer: Any, name: str, kind: type[FieldT]) -> FieldT:
    """Read a field that must be there and of a kind."""
    value = answer.get(name) if isinstance(answer, Mapping) else None
    # JSON's true and false are ints in Python, which no field of the server means.
    if not isinstance(value, kind) or (isinstance(value, bool) and kind is not bool):
        raise _unusable(name)
    return value


def optional[FieldT](answer: Any, name: str, kind: type[FieldT]) -> FieldT | None:
    """Read a field that may be null or left out."""
    if isinstance(answer, Mapping) and answer.get(name) is None:
        return None
    return field(answer, name, kind)


def number(answer: Any, name: str) -> float:
    """Read a number, which JSON writes with or without decimals."""
    return float(field(answer, name, int | float))  # type: ignore[arg-type]


def day(answer: Any, name: str) -> date:
    """Read a `YYYY-MM-DD`."""
    try:
        return date.fromisoformat(field(answer, name, str))
    except ValueError:
        raise _unusable(name) from None


def moment(answer: Any, name: str) -> datetime:
    """Read a moment, which is in UTC when it names no zone."""
    try:
        value = datetime.fromisoformat(field(answer, name, str))
    except ValueError:
        raise _unusable(name) from None
    return value if value.tzinfo is not None else value.replace(tzinfo=UTC)


def _unusable(name: str) -> UnexpectedAnswerError:
    return UnexpectedAnswerError(f"The answer has no usable {name}")
