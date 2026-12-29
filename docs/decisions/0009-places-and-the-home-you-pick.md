# 0009: Each ticked place is a device, and the user picks which one is home

Agreed on 2026-12-29. It changes where home comes from in
[0003](0003-home-or-away-is-a-device-tracker.md), and adds event entities to
[0002](0002-automations-start-from-event-entities.md).

**Why now.** NotHomeAlone no longer marks one place as Home. A connection learns which
of the places that a parent ticked each member is at, and works out the rest
(NotHomeAlone's `docs/integrations/decisions/0008-places-for-connections.md`).

**Decision**

- **Each ticked place is a device** with an event entity for arrivals and departures,
  and a binary sensor for each member who shares it
  ([places](../events-and-home-or-away.md#places)).
- **The user picks the home place** in the integration's options. It is kept by its id.
  The only ticked place is suggested, but never taken without asking.
- **Trackers, "Everyone who shares it is out" and the home events stay** as the same
  entities, now worked out for that place.
- **What isn't known is unknown, never away:** with no home place, with an older server,
  or when the server says so.
- **A repair says what to do** when the server is too old, no home place was picked, or
  the picked one is gone.

**Conditions**

- **An older server keeps working,** with everyone's home or away unknown. NotHomeAlone's
  decision 0008 lets the integration use home or away as before there. We don't: that
  would keep two ways to work out home, for the days until the server is updated.
- **Events are judged on who was home just before them.** The answer read after an event
  already holds what the event tells, and a regular read can hold it before the event
  comes. Judged on that answer, "First one back home" would be missed. So the last state
  is kept until 1 second has passed without an event, though the new answer shows at once.
- Existing entities keep their unique ids, so dashboards, people and automations stay.

**Reasons**

- A device for each place can be put in an area, and its name is in one spot, so a
  rename changes no entity.
- Whoever installed 1.0.0 has one ticked place after the server's update, so picking it
  is one press.
- Home Assistant may run in another of the family's places, such as a summer house, so
  only the user knows which one is its home.

**Rejected**

- *Taking the place called "Home", or the one with that icon:* a name is in any language
  and can change, and the icon means nothing.
- *Taking the only ticked place without asking:* if it is a school, everyone would be
  "home" there.
- *A Home Assistant zone for each place:* a zone needs coordinates, which the server
  never gives.
- *One sensor for each member that names the place:* places can overlap, and one of them
  can be unknown while another is known.
