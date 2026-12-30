# Changelog

What each version changes for a family. A version's part is the text of its release
([how](docs/checks-and-releases.md#making-a-release)).

## 2.0.1

**Fixed**

- **The repair "Update the NotHomeAlone server"** and the guide told you to update to
  1.30.0, which has no places. The right version is **1.31.0 or later**, and both now say
  so.

If your server is on 1.31.0 already, nothing changes for you.

## 2.0.0

Home Assistant now shows which of your family's places each member is at, and you pick
which place is home.

**After you update**

1. Update your NotHomeAlone server to 1.31.0 or later.
2. In **Settings › Devices & services › NotHomeAlone › Configure**, pick your home. If
   only one place is ticked, it is chosen already.

Until you do both, members show as unknown, never away, and automations about home don't
start. Home Assistant reminds you under **Settings › System › Repairs**. Everything else
works, also with NotHomeAlone 1.29.0. Your dashboards, people and automations stay as they
are.

**New**

- **Each place that a parent ticked** in NotHomeAlone is a device. It shows whether each
  member who shares it is there.
- **Automations can start** when someone arrives at or leaves one, such as school.
- **A place's new name** changes nothing in your automations. A place that is unticked or
  deleted goes from Home Assistant.
- The guide is in Polish too, and has an example with a place.

**Changed**

- **You pick your home here,** as NotHomeAlone no longer marks one of the places as Home.
- **"Everyone who shares it is out" and "First one back home"** are worked out by the
  integration for that place. If it isn't known where one member is, neither comes.
- In NotHomeAlone, the permission **Know who is home** is now called **Know which places
  members are at**.

The
[guide](https://github.com/przemczan/not-home-alone-home-assistant/blob/main/docs/guide.md#pick-your-home)
shows how to pick your home.

It needs Home Assistant 2026.11.0 or later. Places were tried only in automatic tests so
far, not with a real Home Assistant and server. If something is wrong,
[tell us](https://github.com/przemczan/not-home-alone-home-assistant/issues).

## 1.0.0

Your NotHomeAlone family in Home Assistant. It does the same as 0.2.0. From now on, a
change that breaks an automation raises the version's first number.

- **See** the family's calendar, shopping lists and open tasks. They follow changes in
  NotHomeAlone within seconds, and are only to look at.
- **See who is home,** for each member who chose to share it, and whether everyone who
  shares it is out. A position is never shown.
- **Start automations** from tasks, such as a chore approved, and from a member getting
  home or leaving.
- **Send a notification** to chosen members or everyone, or **create a task**, from an
  automation. Both show in NotHomeAlone under the connection's name.
- An admin of the family decides what Home Assistant may see and do.

The [guide](https://github.com/przemczan/not-home-alone-home-assistant/blob/main/docs/guide.md)
takes you from installing it to a dashboard, with automations to copy.

**Before you install**

- It needs NotHomeAlone 1.29.0 or later. That wasn't out yet on 2026-12-27. Older
  versions can't connect, and neither can the betas up to 1.29.0-beta.7.
- It needs Home Assistant 2026.11.0 or later. Take 2026.12.2 or later, as it fixes a
  critical security flaw.
- It was tried with a real Home Assistant, except for installing it with **Add from
  link** and getting an update. If either fails,
  [tell us](https://github.com/przemczan/not-home-alone-home-assistant/issues).
- Don't lock up or set an alarm on who is home, or on a notification
  ([why](https://github.com/przemczan/not-home-alone-home-assistant/blob/main/docs/guide.md#what-to-know)).

## 0.2.0

The first version to install, from the Marketplace with **Add from link**. How to is in
the [guide](https://github.com/przemczan/not-home-alone-home-assistant/blob/main/docs/guide.md).

- **Calendar, shopping lists and open tasks** show in Home Assistant and follow changes in
  NotHomeAlone within seconds. They are only to look at.
- **Home or away** for each member who chose to share it, never with a position, and
  whether everyone who shares it is out.
- **Automations can start** from tasks, such as a chore approved, and from a member
  getting home or leaving.
- **Automations can send a notification** to chosen members or everyone, and **create a
  task**. Both show in NotHomeAlone under the connection's name.
- What the connection may not see or do is left out, and comes when an admin allows it.
- A guide for families, with automations to copy.

Don't lock up or set an alarm on who is home, or on a notification
([why](https://github.com/przemczan/not-home-alone-home-assistant/blob/main/docs/guide.md#what-to-know)).

It needs Home Assistant 2026.11.0 and NotHomeAlone 1.29.0, or later. Home Assistant
2026.12.2 or later is recommended, as it fixes a critical security flaw.

## 0.1.0

Never released: it became part of 0.2.0. It connects, and the calendar, shopping lists,
tasks and automations came after it.

- Add NotHomeAlone in Home Assistant with the server's address and a token.
- Each member of the family is a device.
- When the token is ended, Home Assistant asks for a new one and keeps the rest.
- The address can be changed without setting it up again.
- In English and Polish.

It needs Home Assistant 2026.11.0 and NotHomeAlone 1.29.0, or later.
