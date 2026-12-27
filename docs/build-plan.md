# Build plan

What each later Task of the Initiative
[Home Assistant integration for NotHomeAlone](/work/initiatives/c06b81d0-1293-4c4a-9efd-4f8f1e3f08d7)
builds, and which docs it follows. Where a Task's Plan and the spec differ, the
spec holds.

| # | Task | Waits for |
|---|---|---|
| 1 | [Connect Home Assistant to a NotHomeAlone server](/tasks/60f8befa-7b7a-4b9a-b89c-6775cecded3c) | These docs |
| 2 | [Show the family's events, shopping lists and open tasks in Home Assistant](/tasks/7f7995b0-8c7a-4f1e-b032-4bf5ce884f88) | 1 |
| 3 | [Start automations from family events and from members being home or away](/tasks/41b40479-444b-41f6-a945-bf36e0eea7a5) | 1 |
| 4 | [Send a notification and create a task from a Home Assistant automation](/tasks/b48e7aab-b39b-4df0-89a4-657453dcddc1) | 1 |
| 5 | [Guide, first release and a try-out with a real Home Assistant](/tasks/41e88f5d-8de1-430b-b9a1-7ce30dd847f9) | 2, 3, 4 |
| 6 | [Release 1.0.0 of the Home Assistant integration](/tasks/3deeea5e-525b-42e8-a633-7dfc1aa34a96) | 5 |

## 1. Connect

- The repository: layout, tools, checks, both workflows, `CHANGELOG.md` and the
  README ([checks and releases](checks-and-releases.md)).
- The `server/` package: API client, socket, reconnecting, the server's time.
- The form, a new token, another address, what the connection may reach
  ([connecting](connecting.md)), and the
  [regular refresh](staying-up-to-date.md#the-regular-refresh) with its members.
- The family's and members' devices, and diagnostics.
- It set version 0.1.0, which was never released: the repository had no description and
  topics yet, so the Marketplace's check failed.

## 2. Show

The calendar, shopping lists and open tasks ([what it shows](what-it-shows.md)),
with their [live events](staying-up-to-date.md#live-events) and hourly refresh.

## 3. Start automations

- **First** the test of [decision 0003](decisions/0003-home-or-away-is-a-device-tracker.md).
- The trackers, both event entities and "Everyone who shares it is out"
  ([events](events-and-home-or-away.md)), and the
  [2-minute rule](staying-up-to-date.md#missed-events-at-most-2-minutes-old).

## 4. Actions

Both [actions](actions.md), with every failure's message.

## 5. Guide, release and try-out

- A guide for families, with examples that were run as written. It says to use
  2026.12.2 or later, what a reconnect may start, which tasks need approval, that
  home or away events can come late, and
  [what not to rely on](spec.md#never-a-safety-device).
- The try-out, written down in `docs/try-out.md`.
- `OLDEST_SERVER_VERSION` set to the NotHomeAlone release that has the integrations
  work. **Without such a release families can't use this one**, so the Handover note
  says so if it isn't out.
- Version 0.2.0.

## 6. Release 1.0.0

Version 1.0.0 with its release notes. It was to wait until the user had installed the
integration from the link, but the user chose to release it before that
([decision 0008](decisions/0008-release-1-0-0-before-the-users-try-out.md)).

Tasks 2, 3 and 4 can be built side by side. All three touch the translations and
the README, so the later ones merge those.
