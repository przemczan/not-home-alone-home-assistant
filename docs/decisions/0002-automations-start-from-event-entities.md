# 0002: Automations start from event entities

Agreed on 2026-12-26. Since [0009](0009-places-and-the-home-you-pick.md) each place has
an event entity too, and home or away is worked out here.

**Decision.** Two event entities, one for tasks and one for home or away, each with
named types and attributes: the member's name and id, the task's title and id
([list](../events-and-home-or-away.md#the-event-entities)).

**Conditions**

- The "Event received" trigger filters by type only, so "a chore of Ola's was
  approved" needs a condition too. The guide has the example.
- Types are declared up front, so unknown server events are ignored.

**Reasons.** They are set up in the editor without code, are kept in the history,
and are [documented](../research/home-assistant.md#event-entity).

**Later, not rejected:** triggers of our own in `trigger.py`, such as "A chore was
approved" with the member as a field. They can be added without breaking anything.
Home Assistant's docs say that part is
[young and still changes often](../research/home-assistant.md#triggers-of-our-own).

**Rejected**

- *Events on Home Assistant's bus:* need typed names and don't show in the editor.
- *An event entity per member:* many entities, and tasks for anyone fit none.
