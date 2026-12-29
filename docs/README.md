# NotHomeAlone for Home Assistant: docs

What the integration is and why, written before it is built. Start with the
[spec](spec.md).

## The spec

- [spec.md](spec.md): what it is, its words, what is out of scope, versions and languages.
- [connecting.md](connecting.md): step by step, each message, a new token, missing permissions.
- [what-it-shows.md](what-it-shows.md): the calendar, the shopping lists and the open tasks.
- [events-and-home-or-away.md](events-and-home-or-away.md): what an automation can start
  from, the family's places, and who is home.
- [actions.md](actions.md): sending a notification and creating a task.
- [staying-up-to-date.md](staying-up-to-date.md): live events, a lost connection, the regular refresh.
- [guide.md](guide.md): for families, from installing it to a dashboard and automations.
  In Polish: [guide.pl.md](guide.pl.md).
- [try-out.md](try-out.md): what was tried with a real Home Assistant and server, and
  what wasn't.
- [checks-and-releases.md](checks-and-releases.md): tests, trying it for real, versions and releases.
- [build-plan.md](build-plan.md): what each later Task builds.

## Decisions

- [0001](decisions/0001-server-code-inside-the-integration.md): the server code is a package inside the integration.
- [0002](decisions/0002-automations-start-from-event-entities.md): automations start from event entities.
- [0003](decisions/0003-home-or-away-is-a-device-tracker.md): home or away is a device tracker with no coordinates.
- [0004](decisions/0004-members-are-devices.md): each member is a device, and the actions pick from devices.
- [0005](decisions/0005-missed-events.md): a missed event starts an automation only when at most 2 minutes old.
- [0006](decisions/0006-releases.md): a new version in the manifest makes the release.
- [0007](decisions/0007-foundations.md): names, versions, languages and tools.
- [0008](decisions/0008-release-1-0-0-before-the-users-try-out.md): 1.0.0 is released before the user's own try-out, which changes 0006.
- [0009](decisions/0009-places-and-the-home-you-pick.md): each ticked place is a device,
  and the user picks which one is home, which changes 0002 and 0003.

## Research

- [home-assistant.md](research/home-assistant.md): what Home Assistant and its Marketplace ask, with links.
- [nothomealone.md](research/nothomealone.md): what the server gives a connection.

## How these docs are laid out

As NotHomeAlone's are: one home for each fact, a short summary at the top, and a
decision isn't rewritten once agreed but replaced by a new one.

## Open questions

**Gaps on the server.** Changing NotHomeAlone is outside this Initiative, and
[none is worked around](research/nothomealone.md#gaps):

1. No event tells a connection that the members, a switched-off module or its own
   permissions changed. They show within 5 minutes.
2. The family's time zone isn't in any answer. Due times are shown in Home
   Assistant's.
3. Who may be given a task isn't known beforehand. The action fails and says so.
4. A place given as a link has no text for a connection, so the calendar shows none.
5. No release has places yet, so the oldest version with them has only an expected
   number, `1.30.0`.

**Not confirmed yet:**

- Places with a real Home Assistant and a real server. Only the tests, with their made-up
  server, have run them.
- Installing from the link and getting an update, which
  [only the user can try](try-out.md#for-the-user-to-try).
