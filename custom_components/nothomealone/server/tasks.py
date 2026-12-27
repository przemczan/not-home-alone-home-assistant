"""The family's tasks, as NotHomeAlone's `packages/contracts/src/tasks/routes.ts` gives them."""

from dataclasses import dataclass
from datetime import date, time
from typing import Any, Self

from .answers import day, field, optional
from .errors import UnexpectedAnswerError


@dataclass(frozen=True, slots=True)
class Task:
    """A shared task. Its due date and time are on the family's clock, whose zone nobody tells."""

    id: str
    title: str
    description: str
    category: str
    priority: str
    assignee_id: str | None
    done_by: str | None
    due_date: date | None
    due_time: time | None
    waiting_for_approval: bool

    @classmethod
    def from_answer(cls, answer: Any) -> Self:
        """Read a task."""
        due = optional(answer, "dueDate", str) is not None
        return cls(
            id=field(answer, "id", str),
            title=field(answer, "title", str),
            description=field(answer, "description", str),
            category=field(answer, "category", str),
            priority=field(answer, "priority", str),
            assignee_id=optional(answer, "assigneeId", str),
            done_by=optional(answer, "doneBy", str),
            due_date=day(answer, "dueDate") if due else None,
            due_time=_due_time(answer),
            waiting_for_approval=field(answer, "status", str) == "waiting-for-approval",
        )


def tasks_from_answer(answer: Any) -> tuple[Task, ...]:
    """Read `GET /api/v1/tasks`."""
    return tuple(Task.from_answer(task) for task in field(answer, "tasks", list))


def _due_time(answer: Any) -> time | None:
    due_time = optional(answer, "dueTime", str)
    try:
        return None if due_time is None else time.fromisoformat(due_time)
    except ValueError:
        raise UnexpectedAnswerError("The answer has no usable dueTime") from None
