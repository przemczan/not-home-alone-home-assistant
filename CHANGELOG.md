# Changelog

What each version changes for a family. A version's part is the text of its release
([how](docs/checks-and-releases.md#making-a-release)).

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
