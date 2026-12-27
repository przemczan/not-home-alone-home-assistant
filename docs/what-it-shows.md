# What it shows

The calendar, the shopping lists and the open tasks, all on the family's device
and all read-only. Home or away is in
[its own file](events-and-home-or-away.md#each-members-home-or-away).

| In Home Assistant | Name | Polish name | Needs |
|---|---|---|---|
| A calendar | Calendar | Kalendarz | Calendar |
| A to-do list for each shared shopping list | The list's own name | The same | Shopping list |
| A to-do list | Open tasks | Zadania do zrobienia | Tasks |

None has a supported feature, so Home Assistant offers no adding, changing,
ticking or deleting. Unique ids are made from `familyId` and the server's own ids,
never from a name or an address.

## Calendar

From `/api/v1/calendar/occurrences`, without outside calendars.

- **Its state** is on while an event goes on, and it shows that one or the next.
  For this, today and the next 30 days are held.
- **Another period**, such as a month on a dashboard, is read when asked for. The
  server answers at most 400 days at once, so a longer one is read in parts.
- `timeZone` is Home Assistant's, so days are cut as Home Assistant shows them.

| Occurrence | In Home Assistant |
|---|---|
| `title` | The title |
| `startsAt`, `endsAt` | Start and end, in Home Assistant's time zone |
| `start`, `end` of an all-day event | Dates, with **one day added to the end**: the server's is the last day, Home Assistant's is the day after |
| `place` | The place. A place given as a link has no text, so none shows ([gap 4](research/nothomealone.md#gaps)) |
| `eventId`, `occurrence` | The event's id and which repeat it is |
| `kind: birthday` | An all-day event "Birthday: Ola", or "Birthday: Ola (9)" with `turns`; in Polish "Urodziny: Ola (9)" |

- Repeats come already worked out.
- The description isn't shown: each would need a request of its own.
- "An event starts" is Home Assistant's own trigger on a calendar.

## Shopping lists

From `/api/v1/shopping-list/lists` and `/lists/:listId`.

- One to-do list for each shared list with no `archivedAt`. **Lists come and go
  without a restart:** a new, shown or restored one is added; an archived or
  deleted one is removed. A new name shows on the to-do list, whose id in
  automations stays.
- **Item:** the name, with the amount after it when there is one: "Milk (2 l)",
  "Eggs (10 pieces)", "Bread (2)". The units use NotHomeAlone's own words, taken
  from its translations, with Polish plurals. One of something without a unit shows
  no amount, and a unit the integration doesn't know leaves the number alone.
- `note` is the description. An item with `boughtAt` is done, with that time.
- The order is the server's: to buy by category, then bought.

## Open tasks

From `/api/v1/tasks?view=all`, shared tasks only.

- **Open means `open` and `waiting-for-approval`.** A waiting one still needs a
  Parent, so it counts, and its text says so. `done` isn't in the answer.
- **Item:** the title, then who it is given to: "Take out the bins (Ola)", "Take
  out the bins (Ola, waiting for approval)". One for anyone has only the title.
  Someone who left the family isn't named.
- `description` is the description.
- **Due:** `dueDate` alone is a date. With `dueTime` it is a time in **Home
  Assistant's time zone**. The server's is the family's, which no answer gives
  ([gap 2](research/nothomealone.md#gaps)). A family whose Home Assistant is set
  to another zone sees another moment, and the guide says so.
- The order is the server's.
