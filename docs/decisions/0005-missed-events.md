# 0005: A missed event starts an automation only when at most 2 minutes old

Agreed on 2026-12-26.

**Decision.** After a lost connection, event entities send only the events at most
2 minutes old. Older ones refresh what is shown. The 2 minutes are one named
constant, measured
[against the server's time](../staying-up-to-date.md#missed-events-at-most-2-minutes-old).

**Conditions**

- It covers event entities only. A tracker still changes to its current state after
  a reconnect, and automations on that start then. The spec and guide say so.
- A server restart starts a new stream: everything is read again, and nothing missed
  starts an automation. That is accepted.

**Reasons**

- A short break shouldn't lose "Ola got home", and an hour later it shouldn't turn
  the lights on.
- The two clocks can be minutes apart. With Home Assistant's, every event could be
  dropped, or old ones let through.

**Rejected**

- *All missed events:* automations start late, all at once.
- *None:* a break of seconds loses events.
- *A setting:* nobody can tell which number is right for them.
