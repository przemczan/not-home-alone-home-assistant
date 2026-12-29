# Research: what the NotHomeAlone server gives a connection

Read on 2026-12-27 from NotHomeAlone's `main` at commit `d2140b14a`, where the
integrations work is merged. These are facts, not the spec. The exact shapes are
in its `packages/contracts/src`; the files are named below.

**Places** were read on 2026-12-29 from the branch
`initiative/connections-learn-which-family-places-a`, before they were on `main`. The
server's rules for them are in its `docs/integrations/decisions/0008-places-for-connections.md`.

## Before and at connecting

| Route | Answers | Source |
|---|---|---|
| `GET /api/meta`, no token | `apiVersions` (each `version`, optional `sunset`), `release`, `appPasskeys`. Older servers have it too, 1.28.0 included | `platform.ts` |
| `GET /api/v1/integrations/this-connection` | `id`, `name`, `familyId`, `familyName` (may be null), `version`, `modules` (list of `key`, `permission`), `abilities` | `integrations.ts` |
| `GET /api/v1/integrations/members` | `members`: `id`, `displayName`, `colour`, `customColour`; removed members are left out | `integrations.ts` |

- `modules` has `calendar`, `shopping-list` and `tasks`, each `view` or `none`.
  `abilities` has `sendNotifications`, `createTasks` and `knowWhoIsHome`,
  which kept its key when its name on screen became Know which places members are at.
- `familyId` stays the same after a restore or a new address.
- `this-connection` isn't in 1.28.0, the newest release on that day, nor in the
  beta 1.29.0-beta.7. The newer releases' tags look like `web-1.28.0_mobile-0.10.0`.
  An unknown API path there answers 404 `not-found`, while `/api/meta` still gives
  the release. An unknown path outside `/api` answers the web app's page.
- A server run from the repository answers version `0.0.0`. A development build
  is `<next version>-dev+<sha7>`.

## Reading

| Route | Notes | Source |
|---|---|---|
| `GET /api/v1/calendar/occurrences?from&to&timeZone` | `from` and `to` are days, `to` included, at most 400 days. `timeZone` is the zone the days are cut in, the family's when left out. `takingPart` and `outside` are refused | `calendar/routes.ts` |
| `GET /api/v1/calendar/events/:eventId?occurrence` | The only one with the `description` | the same |
| `GET /api/v1/shopping-list/lists` | Shared lists, **archived ones included** (`archivedAt`), oldest first | `shopping-list/routes.ts` |
| `GET /api/v1/shopping-list/lists/:listId` | `list` and `items`: unbought first by category, then bought, last bought first | the same |
| `GET /api/v1/tasks?view=all` | Every open and waiting shared task, not paged. `view=mine` is refused | `tasks/routes.ts` |
| `GET /api/v1/tasks/:taskId` | One task; 404 once deleted | the same |
| `GET /api/v1/integrations/home-or-away` | `members` (`memberId`, `state`: `home`, `away`, `unknown`) and `everyoneOut`. Only members who share it. **From the release with places on, everyone is `unknown` and `everyoneOut` is false** | `location/home-or-away.ts` |
| `GET /api/v1/integrations/places` | `places` (`id`, `name`, `icon`), the ticked ones only, and `members` (`memberId`, `places`: `placeId`, `state`: `at`, `not-at`, `unknown`), only those who chose it, each with every ticked place. 404 only from an older server | `location/connection-places.ts` |

- **Occurrence, `kind: event`:** `eventId`, `occurrence` (its key, null when it
  doesn't repeat), `title`, `place`, `placeLink`, `category`, `participantIds`,
  `repeats`, `allDay`, `start`, `end`, `timeZone`, `startsAt`, `endsAt`, `turns`.
  All-day ones have no `startsAt`, `endsAt` or `timeZone`, and their **`end` is
  the last day**, included.
- **`kind: birthday`:** a member's profile birthday: `id`
  (`birthday-<memberId>`), `memberId`, `displayName`, `date`, `start`, `end`,
  `turns`. A connection gets these too.
- **Shopping item:** `id`, `name`, `quantity`, `unit` (null or `pieces`, `pack`,
  `bag`, `can`, `bottle`, `jar`, `g`, `dag`, `kg`, `ml`, `l`), `category`,
  `note`, `boughtBy`, `boughtAt`.
- **Task:** `id`, `title`, `description`, `category`, `priority`, `assigneeId`
  (null for anyone), `dueDate`, `dueTime` (both on the family's wall clock),
  `points`, `doneBy`, `approvedBy`, `sentBack`, and `status`: `open`,
  `waiting-for-approval` or `done`.
- With Location switched off, `home-or-away` and `places` answer everyone as `unknown`.

## Doing

| | `POST /api/v1/integrations/notifications` | `POST /api/v1/integrations/tasks` |
|---|---|---|
| Ability | `sendNotifications` | `createTasks`, and view on Tasks |
| Fields | `title` 1–100, `text` up to 500, `memberIds` (1–100 ids, or null for everyone) | `title` 1–120, `description` up to 2000, `category`, `priority`, `assigneeId` (null for anyone), `dueDate` `YYYY-MM-DD`, `dueTime` `HH:MM`, which needs a date |
| Answers | 204 | 201 with `taskId` |
| Limit | 20 an hour and 100 a day | 50 a day |
| Unknown member | 422 `validation-failed` with `reasons`, no `detail`; nothing is sent | 422 `assignee-not-allowed`, also for a member with no permission on Tasks |

- Categories: `homework`, `cleaning`, `cooking`, `outdoor`, `pet-care`,
  `self-care`, `shopping`, `other` (the default). Priorities: `low`, `medium`
  (the default), `high`.
- `Idempotency-Key`: 1–100 characters. A repeat within a day gets the first
  answer, even past the limit.

## Errors

`application/problem+json` with `type` (`/problems/<name>`), `title`, `status`,
and optional `detail` and `reasons`, both in English (`problem.ts`).

| Answer | Means |
|---|---|
| 400 `validation-failed` | A field breaks the contract; `reasons` says which, and there is no `detail` |
| 401 `sign-in-required` | The token is unknown, replaced or ended |
| 403 `connection-ability-needed` | The ability isn't given |
| 403 `module-permission-too-low` | The connection has none on the module |
| 403 `not-for-connections` | No connection may use the route |
| 404 `module-switched-off` | The family switched the module off; `this-connection` doesn't say so |
| 429 `rate-limited` | Over a limit; `Retry-After` in seconds. All API requests of one connection share 600 a minute |

## Live events

A WebSocket at `/api/v1/events` with the `Authorization` header
(`live-updates/messages.ts`, and `event-stream.ts` in the server).

- **Sent:** `{type: "subscribe", events, resume?: {streamId, sequence}}`, at most
  200 types. A later one replaces the earlier one. Types the server doesn't know
  are left out of the answer, not refused.
- **Answered:** `subscribed` with `streamId`, `sequence`, `events` and `catchUp`:
  `none`, `replayed` or `refetch-all`; then `event` messages. A message that
  isn't a subscription gets `refused` with a `reason`.
- On `replayed`, the missed events follow at once. Nothing marks one as replayed:
  its sequence is at most the `sequence` in `subscribed`.
- Every event has `type`, `occurredAt` and `sequence`. The buffer holds 30
  minutes and at most 5,000 events, in memory. A restart starts a new stream.
- The server pings every 30 seconds and drops a socket that missed one. It closes
  with 4401 when the token ends, 1001 when it stops, and refuses a bad token
  with 401 before the socket opens.
- The sequence counts the whole server's events, so gaps are normal.

A connection gets an event only for a module it may view that is on, and only
when it is for everyone with view.

| Module | Events, all with ids only |
|---|---|
| Calendar (`eventId`) | `calendar.event-created`, `event-changed`, `event-deleted`, `event-shown` |
| Shopping list (`listId`, item events `itemId` too) | `shopping-list.list-created`, `list-renamed`, `list-shown`, `list-archived`, `list-restored`, `list-deleted`, `item-added`, `item-ticked`, `item-unticked`, `item-changed`, `item-deleted`, `bought-items-cleared`; `category-order-changed` has no id |
| Tasks (`taskId`) | `tasks.task-created`, `task-changed`, `task-done`, `task-undone`, `task-deleted`, `task-shown`, `task-status-changed`, `task-waiting-for-approval`, `task-approved`, `task-sent-back` |
| Places (`memberId`, `placeId`) | `location.member-arrived-at-place`, `location.member-left-place` |
| Home or away, never sent from the release with places on | `location.member-got-home`, `location.member-left-home`, `location.someone-home`, `location.everyone-out` |

- Comment events exist for calendar and tasks, and change nothing shown here.
- `task-waiting-for-approval` goes out beside `task-done`; `task-sent-back`
  beside `task-status-changed`; `task-approved` beside either. Only a Child's task
  with points needs approval, and none starts to wait while Rewards is off.
- `task-created` also goes out for the next copy of a repeating task, made when the
  one before is marked done or deleted (`mark-task-done.ts`, `delete-task.ts`).
- `occurredAt` is when the server published the event, not when the member moved.
- A shared list, task or event never turns private again.
- Events of places need `knowWhoIsHome`. They are for positions at most 30
  minutes old, and a replay leaves out a member who stopped sharing or a place
  unticked since. None comes from a changed choice, tick or place, or from a member
  becoming unknown.

## Gaps

Found while reading; none is worked around by the integration.

1. **No event tells a connection** that the members changed, that a module was
   switched off, or that its own modules or abilities changed. Those are platform
   events, which never reach it. A regular read is the only way.
2. **The family's time zone isn't in any answer** a connection may read. A task's
   due time is on that clock, so it can't be turned into a moment for certain.
3. **Who may be given a task isn't known beforehand:**
   `/api/v1/tasks/assignees` is closed to connections.
4. **An event's place given as a link** isn't resolved for a connection, so it
   has no place text.
5. **No release has places yet**, so the oldest version with them has only an expected
   number, 1.30.0. The integrations work came out in 1.29.0 on 2026-12-28.
