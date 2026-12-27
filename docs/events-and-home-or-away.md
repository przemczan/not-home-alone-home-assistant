# Family events, and home or away

What an automation can start from, with the attributes each event carries, and how
a member shows as home or away. Late events are in
[staying up to date](staying-up-to-date.md#missed-events-at-most-2-minutes-old).

## Two event entities

Both are on the family's device. Their types can be picked in the automation
editor with the **Event received** trigger. They are unavailable only while the
server can't be reached, and not when just the open tasks or home or away can't be
read.

### Tasks

"Task events", in Polish "Zdarzenia zadań". Needs Tasks.

| Type | Name | Live event |
|---|---|---|
| `created` | Task added | `tasks.task-created` |
| `done` | Task done | `tasks.task-done` |
| `undone` | Task marked not done | `tasks.task-undone` |
| `waiting_for_approval` | Waiting for approval | `tasks.task-waiting-for-approval` |
| `approved` | Approved | `tasks.task-approved` |
| `sent_back` | Sent back | `tasks.task-sent-back` |

| Attribute | Holds |
|---|---|
| `task_id`, `task_title` | The task |
| `member_id`, `member_name` | Whoever marked it done (`doneBy`), or else whoever it is given to (`assigneeId`). Empty for a task for anyone that isn't done; the name is empty for someone who left the family |
| `category`, `priority` | As the server has them, such as `cleaning`, `medium` |
| `due_date` | `YYYY-MM-DD`, or empty |

- The task is read first, at `/api/v1/tasks/:taskId`. **If it is gone by then
  (404), nothing starts:** there is no title to give. If the read fails otherwise,
  it is tried once more after 1 second, or after as long as a 429's `Retry-After`
  says, and then nothing starts and the log says so.
- **`done` isn't sent for a chore that waits for approval.** The server sends
  `task-done` beside `task-waiting-for-approval`, so a task read as
  `waiting-for-approval` gives only the second.
- When a Parent marks a Child's chore done, it is done and approved at once, and
  both types come.
- **Only a Child's task with points needs approval,** and none starts to wait for it
  while Rewards is off in NotHomeAlone. Any other task gives `done` alone, so an
  automation on `approved` never starts for it. The guide says so.
- **`created` also comes for each new copy of a repeating task,** which the server
  makes when the one before is marked done or deleted.
- `task-changed`, `task-shown`, `task-status-changed` and `task-deleted` only
  refresh the open tasks.

### Home or away

"Home or away events", in Polish "Zdarzenia obecności". Needs Know who is home.

| Type | Name | Live event |
|---|---|---|
| `got_home` | Member got home | `location.member-got-home` |
| `left_home` | Member left home | `location.member-left-home` |
| `everyone_out` | Everyone who shares it is out | `location.everyone-out` |
| `first_one_home` | First one back home | `location.someone-home` |

`member_id` and `member_name` are on all but `everyone_out`. The trackers are
refreshed before the event is sent, so an automation sees them as they are.

**Someone who stopped sharing** by the time of that read starts nothing. Once a read
finds that the member of the last event stopped, `member_id` and `member_name` are
taken out of it, also when Home Assistant remembers it from before it started.

**An event can come up to 30 minutes after the member got home or left,** when the
phone sent its position late. The server sends none for an older position, and
doesn't say how old it was, so the integration can't tell. The guide says so.

## What the trigger can't do

- **It filters by type only.** "A chore of Ola's was approved" also needs a
  condition on the attributes:

```yaml
triggers:
  - trigger: event.received
    target:
      entity_id: event.kowalski_task_events
    options:
      event_type: approved
conditions:
  - condition: template
    value_template: >
      {{ trigger.to_state.attributes.member_name == 'Ola' }}
```

  `trigger.to_state` is the event that started it, even when another came right
  after ([research](research/home-assistant.md#event-entity)).
- For **"Ola got home"** the guide uses Ola's tracker changing to home, which needs
  no condition. That may also start right after a reconnect. Home Assistant's
  "Zone entered" doesn't, but it also starts nothing when Ola was unknown before.
- Types are declared up front, so a new server event waits for a new version of
  the integration.
- Use Event received, not a state trigger: it doesn't start when the entity comes
  back from unavailable.

## Each member's home or away

- **A device tracker for each member in the answer** of
  `/api/v1/integrations/home-or-away`, on the member's device, with no category so
  that it shows beside other presence.

| `state` | The tracker's `in_zones` | Reads |
|---|---|---|
| `home` | `[zone.home]` | Home |
| `away` | an empty list | Away |
| `unknown` | none, and no coordinates | Unknown |

- **No position:** no coordinates, accuracy, place name, time or reason, in any
  attribute, log or diagnostics.
- "Home" is the place a Parent marked in NotHomeAlone. Home Assistant's home zone
  only stands for it.
- **A person** in Home Assistant linked to the tracker follows home and away. It
  skips an unknown tracker, so it is unknown when it has no other.
- **Unavailable** while the server can't be reached, never the last known state.
- **A member who stops sharing** isn't in the next answer, so the tracker is
  removed within 5 minutes. One who never shared has none. **Nothing says that
  they chose not to share:** no text, count or log line.
- Why it is a tracker, and the test that proved it, are in
  [decision 0003](decisions/0003-home-or-away-is-a-device-tracker.md).

## Everyone who shares it is out

A binary sensor on the family's device, in Polish "Wszyscy, którzy to
udostępniają, są poza domem". It is on when the server's `everyoneOut` is true: at
least one member shares, and every one of them is away. Off means that someone is
home, that someone is unknown, or that nobody shares.

**It covers only members who share it. Don't lock up or set an alarm on it, or on
its event** ([spec](spec.md#never-a-safety-device)).
