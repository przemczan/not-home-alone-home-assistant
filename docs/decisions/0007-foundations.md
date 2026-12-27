# 0007: Foundations

Agreed on 2026-12-26.

**Decision**

- Domain `nothomealone`; English and Polish.
- uv, ruff, mypy strict, and pytest with Home Assistant's test plugin.
- **Home Assistant 2026.11 is the technical minimum**, with tests on it and on the
  newest version. The guide recommends 2026.12.2 or later.
- The oldest NotHomeAlone is the first release with the integrations work. An older
  one is refused with a message that names the version needed.

**Reasons**

- 2026.11 is the first with the Marketplace built in, which is how families install
  this.
- 2026.12.2 [fixes a critical security flaw](../research/home-assistant.md#versions),
  confirmed in Home Assistant's own post. It is in Home Assistant, not in what the
  integration needs, so it is advice and not a limit.
- The plugin is now
  [`pytest-homeassistant`](../research/home-assistant.md#tests). The one before it,
  `pytest-homeassistant-custom-component`, stops at 2026.10.

**Rejected**

- *2026.12.2 as the minimum:* shuts out families for a reason that isn't ours.
- *Older than 2026.11:* needs HACS installed by hand, and more versions to test.
