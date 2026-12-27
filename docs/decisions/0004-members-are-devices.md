# 0004: Each member is a device, and the actions pick from devices

Agreed on 2026-12-26. How the family, everyone and anyone are chosen was left to
the spec, and settled here on 2026-12-27.

**Decision**

- Each member is a device. The integration's own actions take member devices.
- **Family:** a required field in both actions. Members of another family are
  refused, so a call never mixes two.
- **Everyone:** a field of its own. Neither members nor everyone is refused.
- **Anyone:** a task with no member picked.
- The device of a member who left the family is removed.
- Each call has an `Idempotency-Key`, reused on a retry.
- A missing ability and a 429 fail with a clear, translated message
  ([all of them](../actions.md#when-it-fails)).

**Reasons**

- Members are picked by name, without typing an id.
- Home Assistant asks for the account as a required field, not worked out from a
  device, and for
  [no default target](../research/home-assistant.md#actions).
- Notifying everybody by mistake is worse than an error. A task for anyone by
  mistake does no harm, and is how NotHomeAlone itself starts a task.

**Rejected**

- *The family worked out when there is one:* automations break when a second is
  added.
- *A device called "Everyone":* it isn't one, and could be picked beside members.
- *Showing members only when Everyone is off:* needs Home Assistant 2027.1.
- *Home Assistant's own notify entities:* one per member, with no "everyone".
