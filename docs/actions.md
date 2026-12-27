# Actions

The two actions an automation can call: their fields, how members are chosen,
their limits, and what each failure says. Both show in NotHomeAlone under the
connection's own name, never a member's.

They exist as soon as the integration is installed, whatever the connection may
do, so an automation can always be edited.

## Send a notification

`nothomealone.send_notification` calls `POST /api/v1/integrations/notifications`.

| Field | Shown as | Holds |
|---|---|---|
| `config_entry_id`, required | Family | The connected family |
| `title`, required | Title | 1 to 100 characters |
| `text` | Text | Up to 500 characters |
| `members` | Members | One or more members' devices |
| `everyone` | Everyone | Yes or no, no at the start |

**Give either members or everyone.** Both, or neither, is refused, so forgetting
the members never notifies the whole family. Everyone is sent as `memberIds:
null`, so it also covers who joins later.

It respects each member's channels and quiet hours. At night nothing is pushed,
and nothing is sent later, so **it is not for alarms**.

## Create a task

`nothomealone.create_task` calls `POST /api/v1/integrations/tasks`.

| Field | Shown as | Holds |
|---|---|---|
| `config_entry_id`, required | Family | The connected family |
| `title`, required | Title | 1 to 120 characters |
| `description` | Description | Up to 2,000 characters |
| `category` | Category | `homework`, `cleaning`, `cooking`, `outdoor`, `pet-care`, `self-care`, `shopping` or `other`, the default |
| `priority` | Priority | `low`, `medium`, the default, or `high` |
| `member` | Given to | One member's device. **Left out means anyone**, as the field's help says |
| `due_date` | Due date | A day |
| `due_time` | Due time | A time, only with a date. Seconds are cut |

The time is sent as written: the server reads it on the family's clock.

## Families and members

- **The family is always asked for,** even when there is one. Home Assistant asks
  for this, so that an automation doesn't change what it does when a second family
  is connected ([research](research/home-assistant.md#actions)).
- Members are picked by name: the field offers only this integration's member
  devices, known by their model id, `member`. Its list can't be narrowed to the
  family picked above, so a member of another family is refused, and **one call
  never mixes two families**.
- The device of a member who left is removed. An automation that still names it
  fails and says so.

## Sent once

Each call gets a new `Idempotency-Key`. When the server doesn't answer, or answers
with a 5xx, the integration tries twice more, after 1 and 3 seconds, **with the same
key**, so nothing is sent or created twice. Nothing else is retried.

## Limits

20 notifications an hour and 100 a day, and 50 tasks a day, for each connection.
They are the server's, and the integration doesn't count them.

## When it fails

The action fails, and the automation's log says why in Home Assistant's own language
([how](research/home-assistant.md#actions)). Nothing was sent or created, but for the
last row. The rows down to "The family isn't connected now" are found before the
server is called.

| When | Message |
|---|---|
| Neither members nor everyone | "Choose the members to notify, or Everyone." |
| Both | "Choose either members or Everyone, not both." |
| A device that is gone, or isn't a member | "One of the chosen members isn't in the family any more. Choose the members again." |
| A member of another family | "{member} isn't in the family {family}." |
| A text too long or empty | "{field} must have {minimum} to {maximum} characters." |
| A time without a date | "A due time needs a due date." |
| The family isn't connected now | Home Assistant's own message |
| 403 `connection-ability-needed`, sending | "This connection may not send notifications. An admin can allow it in NotHomeAlone's Settings › Integrations." |
| 403 `connection-ability-needed` or `module-permission-too-low`, creating | "This connection may not create tasks. An admin can allow Create tasks, and Tasks, in NotHomeAlone's Settings › Integrations." |
| 404 `module-switched-off` | "Tasks are switched off in this family." |
| 422 `assignee-not-allowed` | "{member} can't be given tasks. Check that they may use Tasks in NotHomeAlone." |
| 422 `validation-failed`, sending | The same as for a device that is gone: a member left since the last refresh |
| 400 `validation-failed` | "The server refused what was sent: {reasons}" The reasons are in English |
| 429 `rate-limited` | "The limit is reached. Try again in {minutes} minutes." from `Retry-After` |
| 401 | "NotHomeAlone's token no longer works. Give a new one in Settings › Devices & services." It also [asks for one](connecting.md#when-the-token-is-ended) |
| No answer, or a 5xx, after the retries | "NotHomeAlone didn't confirm it. It may have been done all the same." |

In the last one the answer was lost, not necessarily the request. Any other answer
says "Something went wrong. The log has the details."

A text's length is counted as the server does it: without the space around it, and
with an emoji as two characters or more.

Who may be given a task isn't known beforehand
([gap 3](research/nothomealone.md#gaps)).
