# Family events, places, and home or away

What an automation can start from, with the attributes each event carries, how the
family's places show, and how a member shows as home or away. Late events are in
[staying up to date](staying-up-to-date.md#missed-events-at-most-2-minutes-old).

## The event entities

Two are on the family's device, and each [place](#places) has one of its own. Their
types can be picked in the automation editor with the **Event received** trigger. They
are unavailable only while the server can't be reached, and not when just the open tasks
or the places can't be read.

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

"Home or away events", in Polish "Zdarzenia obecności". Needs Know which places
members are at, and a [home place](#the-home-place). The server tells only who
arrives at and leaves a place, so the integration works these out for the home place:

| Type | Name | When |
|---|---|---|
| `got_home` | Member got home | A member arrives there |
| `left_home` | Member left home | A member leaves it |
| `everyone_out` | Everyone who shares it is out | A member leaves it, and now everyone who shares it is known to be out |
| `first_one_home` | First one back home | A member arrives, and just before that everyone who shares it was known to be out |

`member_id` and `member_name` are on all but `everyone_out`. The trackers are
refreshed before the event is sent, so an automation sees them as they are.

- **One unknown member** keeps `everyone_out` and `first_one_home` from being sent.
- **Only an arrival or a departure makes an event.** None comes from a member who
  changes their choice or becomes unknown, nor from picking another home place.
- **Each is judged on who was home just before it.** An answer may already hold what an
  event tells, so a new answer is shown at once, but events are judged on it only after
  1 second without one ([decision
  0009](decisions/0009-places-and-the-home-you-pick.md)).
- After a start, or when no answer confirmed who is home for 10 minutes, everyone
  counts as unknown for this until the next answer.

**Someone who stopped sharing** by the time of that read starts nothing. Once a read
finds that the member of the last event stopped, `member_id` and `member_name` are
taken out of it, also when Home Assistant remembers it from before it started.

**An event can come up to 30 minutes after the member got home or left,** when the
phone sent its position late. The server sends none for an older position, and
doesn't say how old it was, so the integration can't tell. The guide says so.

### Arrivals and departures

"Arrivals and departures", in Polish "Przybycia i wyjścia", on each place's device,
such as `event.school_arrivals_and_departures`. Needs Know which places members are at.

| Type | Name | Live event |
|---|---|---|
| `arrived` | Member arrived | `location.member-arrived-at-place` |
| `left` | Member left | `location.member-left-place` |

Both carry `member_id` and `member_name`. What is said above about someone who
stopped sharing, and about late events, holds here too.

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
  no condition. That may also start right after a reconnect, and when Ola's location was
  Paused or Off and is On again while Ola is at home, as the tracker goes from
  [unknown](#each-members-home-or-away) to home. The guide offers `from: not_home` beside
  `to: home` against both. It isn't in the main example, as it starts nothing when Ola
  really arrives while unknown or unavailable, and a light switched on once too often does
  no harm. Home Assistant's "Zone entered" skips and misses the same.
- Types are declared up front, so a new server event waits for a new version of
  the integration.
- Use Event received, not a state trigger: it doesn't start when the entity comes
  back from unavailable.

## Places

A parent ticks places for connections in NotHomeAlone, and each member chooses whether
connections may know when they are there. `/api/v1/integrations/places` gives both.

- **Each ticked place is a device,** named after the place, under the family. It has
  its [arrivals and departures](#arrivals-and-departures), and a binary sensor for
  each member who shares it, named after the member, such as
  `binary_sensor.school_anna`.

| `state` | The sensor reads | In Polish |
|---|---|---|
| `at` | At the place | Na miejscu |
| `not-at` | Not there | Nie ma |
| `unknown` | Unknown | Nieznany |

- **Several can be on at once,** as places can overlap.
- **A rename** in NotHomeAlone renames the device and keeps its entities and their
  ids, as they are made from the place's id.
- **A place that is unticked or deleted** takes its device and entities away within
  5 minutes. Ticked again, it comes back with the settings it had.
- A place that isn't ticked is never in the answer, so nothing hints at it.

## The home place

The server doesn't say which place is home. **The user picks it,** in **Settings ›
Devices & services › NotHomeAlone › Configure**: one of the ticked places, or "No
place". It is kept by its id, so a rename changes nothing.

- **Suggested:** the place picked before, or the only one ticked. With more, none is,
  and a place's name is never gone by.
- **With no home place** every tracker is unknown, never away, and no home or away
  event is sent. The places themselves work all the same.

A repair in Home Assistant says what to do, one at a time for each family:

| Repair | When | Goes away |
|---|---|---|
| Update the NotHomeAlone server | The server has no places | When it has them |
| Pick the home place | Places are ticked and nothing was picked yet | Once one, or "No place", is picked |
| The home place is gone | The picked one was unticked or deleted | Once another is picked, or it is ticked again |

**A server without places** answers 404. The trackers then stay for the members who
share it, read from `home-or-away`, and are unknown, as is "Everyone who shares it is
out". Everything else works. Places are asked for again every 5 minutes, so nothing
has to be done here once the server is updated, except picking the home place.

## Each member's home or away

- **A device tracker for each member who shares it**, on the member's device, with no
  category so that it shows beside other presence.

| At the home place | The tracker's `in_zones` | Reads |
|---|---|---|
| `at` | `[zone.home]` | Home |
| `not-at` | an empty list | Away |
| `unknown`, or no home place | none, and no coordinates | Unknown |

- **No position:** no coordinates, accuracy, place name, time or reason, in any
  attribute, log or diagnostics.
- "Home" is the [home place](#the-home-place). Home Assistant's home zone only
  stands for it.
- **A person** in Home Assistant linked to the tracker follows home and away. It
  skips an unknown tracker, so it is unknown when it has no other.
- **A member whose location is Paused or Off** in NotHomeAlone, from 1.32.0, is told as
  `unknown` for every place, never `not-at`, and stays in the answer. So the tracker stays
  and reads unknown, and [everyone is out](#everyone-who-shares-it-is-out) is off
  meanwhile. Turning off "Share with integrations" is what takes them out of the answer.
- **Unavailable** while the server can't be reached, never the last known state.
- **A member who stops sharing** isn't in the next answer, so the tracker is
  removed within 5 minutes. One who never shared has none. **Nothing says that
  they chose not to share:** no text, count or log line.
- Why it is a tracker, and the test that proved it, are in
  [decision 0003](decisions/0003-home-or-away-is-a-device-tracker.md).

## Everyone who shares it is out

A binary sensor on the family's device, in Polish "Wszyscy, którzy to udostępniają, są
poza domem". It is on when at least one member shares it and every one of them is away
from the [home place](#the-home-place). Off means that someone is home, that someone is
unknown, or that nobody shares. With no home place it is unknown.

**It covers only members who share it. Don't lock up or set an alarm on it, or on
its event** ([spec](spec.md#never-a-safety-device)).
