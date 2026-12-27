# 0001: The server code is a package inside the integration

Agreed on 2026-12-26.

**Decision.** The API client and the live events are the package `server/` inside
`custom_components/nothomealone/`. It imports nothing from Home Assistant, and a
check fails when it does.

**Reasons**

- One repository and one release for the family to install.
- With the boundary kept, it can be tested alone and moved out later. A check
  holds it, so it doesn't rest on review.
- The rule that such code must be a library on PyPI is for
  [integrations in Home Assistant itself](../research/home-assistant.md#library-code),
  which this isn't. No page says so in as many words for others.

**Rejected**

- *A library on PyPI:* a second release for each change, with no other user of it.
- *No boundary:* server and Home Assistant code would grow together.
