# Staying up to date

How what Home Assistant shows follows the server: live events first, a regular
refresh for what no event tells, and what happens after a break. Routes and event
names are the server's ([research](research/nothomealone.md)).

## Live events

One socket per family, at `/api/v1/events`. It subscribes to the events below for
the parts the connection may reach. Events carry ids only, so each one makes the
integration read again:

| Live events | What is read |
|---|---|
| Every `calendar.*` event below | `/api/v1/calendar/occurrences` for the days held |
| `shopping-list.item-*`, `bought-items-cleared` | That list, `/api/v1/shopping-list/lists/:listId` |
| `shopping-list.list-*` | `/api/v1/shopping-list/lists`, then a list that is new or back |
| `shopping-list.category-order-changed` | Every list, as their order changes |
| Every `tasks.*` event below | `/api/v1/tasks?view=all`, and for a [family event](events-and-home-or-away.md#tasks) the task |
| Every `location.*` event below | `/api/v1/integrations/places` |

Subscribed to: `calendar.event-created`, `-changed`, `-deleted`, `-shown`;
`shopping-list.list-created`, `list-renamed`, `list-shown`, `list-archived`,
`list-restored`, `list-deleted`, `item-added`, `item-ticked`, `item-unticked`,
`item-changed`, `item-deleted`, `bought-items-cleared`, `category-order-changed`;
`tasks.task-created`, `-changed`, `-done`, `-undone`, `-deleted`, `-shown`,
`-status-changed`, `-waiting-for-approval`, `-approved`, `-sent-back`;
`location.member-arrived-at-place`, `member-left-place`.

- Events in a row for the same thing cause **one read**, 1 second after the first.
- An answer about places that was asked for before the newest event came is dropped, as
  it may be older than the event. The read after the event takes its place.
- A type the integration doesn't know is ignored.
- Reads that fail for another reason than the ones in
  [connecting](connecting.md#what-it-may-reach) make only that part unavailable,
  and are tried again at the next event or 5-minute refresh. The log says it once,
  and once when it works again. A 429 waits as `Retry-After` says.

## The regular refresh

No event tells a connection that the members, its permissions, someone's choice to
share, a tick on a place, a member becoming unknown or a birthday changed.

| Every | Read |
|---|---|
| 5 minutes | `this-connection`, `/api/v1/integrations/members` and `places`, as the server asks. `home-or-away` only from a server [without places](events-and-home-or-away.md#the-home-place) |
| 1 hour, and at midnight | The calendar, the shopping lists and the open tasks |

A member who isn't in the list any more left the family, and their device goes.
That is compared with every device Home Assistant has, so one who left while it
was off goes too. A failed read never removes anything.

## A lost connection

1. A socket whose subscription held for at least 10 seconds is tried again at once.
   If that works, nothing shows.
2. If it doesn't, **every entity becomes unavailable**. It never keeps showing the
   last known state.
3. It is tried again after 0.25, 0.5, 1, 2, 4 and then every 10 seconds, each with
   some chance added so that not every client comes at once. A subscription that
   held for 10 seconds starts the waits over, so a server that closes each socket
   right after it opens isn't asked without a pause.
4. It asks for what it missed, with the `streamId` and last `sequence` it had. The
   server's `catchUp` says what comes:

| `catchUp` | Then |
|---|---|
| `none` | Nothing was missed |
| `replayed` | The missed events come one by one and are handled as any other |
| `refetch-all` | The break was too long, or the server restarted. Nothing says what was missed |

5. In all three, everything is read again before the entities become available, as
   the regular refresh didn't run meanwhile. Only then do missed events start
   automations: the event entity is written as available first, and the event after
   it, as Event received
   [skips a change from unavailable](research/home-assistant.md#event-entity).
   The same goes for an event that comes while a regular refresh has failed.

The server pings every 30 seconds. A socket that hears nothing for 75 seconds is
taken as lost.

**On a quiet day** the integration subscribes again on the open socket every 10
minutes, only to learn the `sequence` now. The `sequence` also counts events this
connection never gets, and the server can replay 30 minutes, so an old one would end
in `refetch-all`. Nothing is read again for it.

**A permission given or taken away** sends a new subscription, and everything is read
again, as nothing told what changed in the new part before.

**A server restart** starts a new stream, so it always ends in `refetch-all`.
Nothing missed starts an automation from an event entity. That is accepted
([decision 0005](decisions/0005-missed-events.md)). A restart of Home Assistant is
the same: it subscribes afresh.

## Missed events: at most 2 minutes old

A family event starts an automation only when it is **at most 2 minutes old**. An
older one only refreshes what is shown. The 2 minutes are one constant,
`MISSED_EVENT_MAX_AGE`.

- **Age is measured by the server's clock,** never Home Assistant's: the server's
  time now, less the event's `occurredAt`.
- The server's time comes from the `Date` header of its API answers. The
  integration keeps how far it was from Home Assistant's steady timer, which a
  change of the clock doesn't move, and takes it anew with each answer. The reads
  after a reconnect always give a fresh one.
- `Date` has whole seconds, which is close enough for 2 minutes.
- The rule holds for every event, replayed or not.
- `occurredAt` is when the server sent the event. A
  [home or away event](events-and-home-or-away.md#home-or-away) can be about a
  position up to 30 minutes older than that.

**It covers the event entities only.** After a break a tracker or a place's sensor
changes to the state it has now, and an automation on that change starts then. The same
goes for Home Assistant's own triggers on the calendar and the to-do lists. The guide
says so.
