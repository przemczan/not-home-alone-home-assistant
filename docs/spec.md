# Spec

What the NotHomeAlone integration for Home Assistant is, its words, and what it
supports. Each part has a file of its own, listed in the [README](README.md).

## What it is

A family that runs both installs the integration from Home Assistant's
Marketplace, connects it to its own NotHomeAlone server with a token, and uses
the two together:

- Home Assistant [shows](what-it-shows.md) the family's calendar, shopping lists
  and open tasks;
- [family events and who is home](events-and-home-or-away.md) can start an
  automation;
- an automation can [send a notification or create a task](actions.md).

It sees shared items only, and only what an admin allowed.

## Words

NotHomeAlone's words are used as they are: member, Parent, shopping list, task,
waiting for approval, sent back. Beside them:

| Word | Means |
|---|---|
| **Connection** | What an admin makes in NotHomeAlone's Settings › Integrations. It has a name, a token and what it may reach |
| **Module** | Calendar, Shopping list or Tasks. The connection may view each, or not |
| **Ability** | Send notifications, Create tasks or Know who is home, each given or not |
| **Family** | One connected server in Home Assistant, a config entry there |
| **Live event** | A message from the server that something changed. It carries ids only |
| **Family event** | What an automation starts from, made from a live event |

## Devices

- **The family** is one device, of the kind "service", named after the family. It
  holds the calendar, the lists, both event entities and "Everyone who shares it
  is out".
- **Each member** is one device, named after the member. It holds the member's
  home or away when they share it, and is what the actions pick from. A member
  who shares nothing still has a device, with no entities on it.

## Out of scope

- Any change in NotHomeAlone. What is missing there is in the
  [open questions](README.md#open-questions).
- Adding or ticking off shopping items or tasks from Home Assistant.
- Private items, outside calendars, chat, and positions on a map.
- Being part of Home Assistant itself, or in the Marketplace's own list.

## Supported versions

- **Home Assistant 2026.11.0 or later**, the first with the Marketplace built in.
  The guide recommends **2026.12.2 or later**, which
  [fixes a critical security flaw](research/home-assistant.md#versions).
- **NotHomeAlone:** the first release with `this-connection`. None had it on
  2026-12-27: the newest was v1.8.0. The number is one constant,
  `OLDEST_SERVER_VERSION`. It is `1.9.0` until that release is out, which is only
  our guess at the next number. The try-out checks it against the real release
  ([build plan](build-plan.md)).
- A server is too old when it has no `this-connection`, not when its number is
  low: one run from its repository calls itself `0.0.0`.

## Languages

English and Polish, for every name, message and description. Home Assistant shows
English to anyone else. What the integration writes inside an item, such as
"waiting for approval", follows Home Assistant's own language setting.

## Never a safety device

"Everyone who shares it is out" covers **only members who share it**. Someone who
doesn't may still be home. A notification can be held back by quiet hours, a
limit or a lost connection. So **neither is to be relied on for locking up or for
an alarm**. The guide says so, and no example does either.
