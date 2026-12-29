# 0003: Home or away is a device tracker with no coordinates

Agreed on 2026-12-26. Since [0009](0009-places-and-the-home-you-pick.md) home is the place
that the user picks.

**Decision.** Each member who shares it has a `TrackerEntity`: home is
`[zone.home]`, away is an empty list, unknown is neither zones nor coordinates.

**Conditions**

- **A test comes first,** in
  [the Task that builds it](/tasks/41b40479-444b-41f6-a945-bf36e0eea7a5). It proves
  that unknown reads as unknown, and that a linked person follows home, away and
  unknown. If it fails, `BaseScannerEntity` is compared before a binary sensor, and
  the outcome is written here.
- Unavailable while the server can't be reached.
- A member who stops sharing loses the tracker, and nothing says that they chose
  not to share.
- The sensor for all of them is named "Everyone who shares it is out".

**Outcome of the test, on 2026-12-27.** `TrackerEntity` works, so no fallback is
needed. On Home Assistant 2026.11.0 and 2026.12.3 the tracker reads home, away and
unknown, and a person linked to it follows all three, with no coordinates on either
(`test_a_linked_person_follows_home_away_and_unknown`).

**Reasons**

- A tracker can be linked to a person, and works with zones and presence cards.
- Home Assistant's docs now state all three readings
  ([research](../research/home-assistant.md#device-tracker)). When this was agreed,
  unknown wasn't confirmed; the test stays.

**Rejected**

- *A binary sensor:* can't be linked to a person.
- *The home zone's coordinates:* a position, though made up.
- *`BaseScannerEntity`:* the fallback. It says "connected", and the user could tie
  it to another zone.
