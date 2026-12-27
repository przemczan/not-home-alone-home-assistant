"""The family's tasks, as NotHomeAlone's `packages/contracts/src/tasks/routes.ts` has them."""

from dataclasses import dataclass
from datetime import date, time
from typing import Any, Self

from .answers import day, field, optional
from .errors import UnexpectedAnswerError

TASK_TITLE_MAX_LENGTH = 120
TASK_DESCRIPTION_MAX_LENGTH = 2000
TASK_CATEGORIES = (
    "homework",
    "cleaning",
    "cooking",
    "outdoor",
    "pet-care",
    "self-care",
    "shopping",
    "other",
)
TASK_PRIORITIES = ("low", "medium", "high")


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


@dataclass(frozen=True, slots=True)
class NewTask:
    """A task to create, for anyone when it has no assignee. The server fills in what is None."""

    title: str
    description: str
    category: str | None
    priority: str | None
    assignee_id: str | None
    due_date: date | None
    due_time: time | None

    def as_request(self) -> dict[str, str]:
        """Write the body of `POST /api/v1/integrations/tasks` (`connectionTaskSchema`).

        The due date and time go as they are, as the server reads them on the family's clock.
        """
        fields = {
            "title": self.title,
            "description": self.description or None,
            "category": self.category,
            "priority": self.priority,
            "assigneeId": self.assignee_id,
            "dueDate": None if self.due_date is None else self.due_date.isoformat(),
            "dueTime": None if self.due_time is None else self.due_time.strftime("%H:%M"),
        }
        return {name: value for name, value in fields.items() if value is not None}


def tasks_from_answer(answer: Any) -> tuple[Task, ...]:
    """Read `GET /api/v1/tasks`."""
    return tuple(Task.from_answer(task) for task in field(answer, "tasks", list))


def _due_time(answer: Any) -> time | None:
    due_time = optional(answer, "dueTime", str)
    try:
        return None if due_time is None else time.fromisoformat(due_time)
    except ValueError:
        raise UnexpectedAnswerError("The answer has no usable dueTime") from None
