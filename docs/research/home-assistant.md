# Research: what Home Assistant and its Marketplace ask of the integration

Read on 2026-12-27, every link included. Facts, not the spec. The developer docs
describe the newest Home Assistant, so what the oldest supported version must
have was checked in the source of 2026.11.0, linked as "source".

## The Marketplace

- It is [part of Home Assistant since 2026.11][release-11], under Settings ›
  Marketplace. **Add from link** takes `owner/repository` or the GitHub address.
  A repository outside its catalog [needs a GitHub account connected][marketplace].
- Such a repository is checked for updates at start and every 48 hours, as long
  as GitHub is connected ([source][marketplace]).
- It must be public, not archived, and have [`hacs.json`][hacs-json] in its root
  and one integration in `custom_components/<domain>/`
  ([structure][structure], [validation][validation]).
- **`hacs.json` is read from the repository** at the release's tag, so it needn't
  be in a ZIP. With `zip_release` the ZIP holds the integration's files at its
  top, with no folder around them ([code][base]).
- `hacs.json` takes `name`, `homeassistant` (the oldest version, checked only
  with releases), `zip_release`, `filename` and a few more. Unknown keys fail the
  [check on GitHub][validate].
- The README is the repository's page in the Marketplace. What stands between
  `<!-- ha-marketplace:exclude-start -->` and `<!-- ha-marketplace:exclude-end -->`
  is left out there, from 2026.12 ([structure][structure]).
- **Releases:** families get the [latest GitHub release][releases], and a tag
  alone isn't enough. Without any release they get the newest commit.
- Description, topics, open issues, a licence and a brand icon are asked for by
  the [catalog][catalog] and by the check, not for adding from a link.

## The manifest and brand

- `domain`, `name`, `version`, `documentation`, `codeowners` and `iot_class` are
  needed to pass Home Assistant's own check, hassfest; `issue_tracker` is needed
  by the Marketplace's check. `integration_type` is optional, but should be set.
  Keys go `domain`, `name`, then by the alphabet ([manifest][manifest]).
- The icon goes in `custom_components/<domain>/brand/icon.png`, 256 × 256, with
  `icon@2x.png` at 512 × 512. `dark_icon.png` and `dark_icon@2x.png` are for a dark
  background, and the light ones stand in without them ([brands][brands]).
- **Home Assistant reads that folder only once the integration is installed.** Before
  that, the Marketplace asks `brands.home-assistant.io`, which has the icons of the
  integrations in the Marketplace's own list ([its README][brands-repository]). It
  answered 404 for this one on 2026-12-27.

## Checks on GitHub

`hacs/action@main` with `category: integration` ([validation][validation]), and
`home-assistant/actions/hassfest@master` ([actions][hassfest]).

## Versions

| Release | First | Newest patch on the day |
|---|---|---|
| 2026.11 | 4 November | 2026.11.3 |
| 2026.12 | 2 December | 2026.12.3 |

- Both need Python 3.14.2 or later ([releases][core-releases],
  [PyPI][pypi-ha]).
- **2026.12.2 fixes a critical security flaw** by replacing a library, orjson.
  Remote access through Home Assistant Link was switched off for 2026.12.1 and
  older ([post][security]). 2026.11 still has the old library.

## Tests

- The test plugin is [`pytest-homeassistant`][pytest-ha]: each version needs
  exactly that version of Home Assistant, 2026.11.0 to 2026.12.3 on the day. It
  replaces `pytest-homeassistant-custom-component`, which stops at 2026.10
  ([its page][old-pytest]).
- Its `hass` fixture loads custom integrations by default ([testing][testing]).

## Translations

A custom integration ships `translations/en.json`, which must be complete, and
`translations/pl.json`, with no `strings.json`. References such as `[%key:…%]`
don't work in them. English stands in for what is missing
([translations][translations]).

## Library code

The rule that a library must be on PyPI is for [integrations in core][library].
**Not confirmed:** no page says in so many words that a custom integration may
keep such code inside it.

## Running one for development

Copy `custom_components/<domain>/` into the configuration folder and restart
after each change ([guide][mp-integrations]); `hass -c config` starts it from a
Python environment ([environment][environment]).

## Calendar

- Without a supported feature a calendar is read-only. `event` is the one going
  on or the next one; `async_get_events` answers a period in Home Assistant's
  time zone ([calendar][calendar]).
- **An event's `end` is exclusive**, so an all-day event ends the day after its
  last day. All-day ones use dates, others datetimes with one time zone.
- An open calendar gets new events when the entity writes its state, or when it
  calls `async_update_event_listeners()`.
- Home Assistant has its own "Calendar event started" and "ended" triggers
  ([source][calendar-strings]).

## To-do list

- Without a supported feature the list is read-only. An item needs `uid`,
  `summary` and `status` (needs action or completed), and may have `due` (a date,
  or a datetime with a time zone), `description` and `completed`. The state
  counts the items that need action ([to-do list][todo]).
- Home Assistant has "To-do item added", "completed" and "removed" triggers
  ([source][todo-strings]).

## Event entity

- `event_types` are declared up front, and firing another one is an error. An
  event may carry attributes. The last one is kept over a restart
  ([event][event]).
- The **"Event received"** trigger takes event types and nothing else to filter
  by. It doesn't start when the entity comes back from unavailable
  ([source][event-trigger], [its base][entity-trigger]). It gives the automation
  the new state, attributes included, as `trigger.to_state`. A plain state trigger has
  no such rule.

## Device tracker

- `TrackerEntity` takes `in_zones`, which wins over coordinates, also when empty.
  `[zone.home]` reads `home` and an empty list `not_home`. **With neither
  `in_zones` nor coordinates it reads `unknown`** ([device tracker][tracker],
  [source][tracker-source]). `location_name` is deprecated.
- Its `source_type` is `gps` unless changed. A **person** ignores trackers that
  are unknown or unavailable, and takes the newest `gps` one after any connected
  scanner ([source][person-source]).
- `BaseScannerEntity` reads `home`, `not_home` or `unknown` from `is_connected`.
  The user may tie it to another zone than home ([device tracker][tracker]).
- Trackers are in the diagnostic category unless changed. Triggers aimed at a
  whole device skip entities that have a category ([source][entity-trigger]).
- "Zone entered" and "Zone left" work on trackers without coordinates
  ([source][zone-trigger]). They share the base above, which starts nothing when
  the state before was unavailable or unknown.

## Setting up, a new token, another address

- `async_set_unique_id` with `_abort_if_unique_id_configured` refuses a second
  one. The id must be stable and not something the user can change, so never an
  address ([config flow][config-flow]).
- `ConfigEntryAuthFailed`, or `entry.async_start_reauth(hass)`, asks for new
  credentials. `_abort_if_unique_id_mismatch` refuses another account.
  `async_step_reconfigure` lets the user change the address
  ([reauthentication and reconfiguration][reauth]).
- `ConfigEntryNotReady` tries again with growing waits, at most 10 minutes, or
  after the `retry_after` given ([set-up failures][setup-failures]).

## Data

- A coordinator shares one read between entities, makes them unavailable when it
  fails, takes pushed data, and joins refreshes asked for in a row
  ([fetching data][fetching]).
- `UpdateFailedUnreachable`, on that page, [isn't in 2026.11.0][coordinator-source]
  but is in 2026.12.3, so the integration can't use it.

## Devices

- A device can be a service, belongs to one config entry, and is found by its
  identifiers. Its entities go with it. If they are added again later, their
  settings come back ([device registry][devices]).
- An integration removes a device only when a full list no longer has it. The
  comparison must cover devices that went while Home Assistant was off
  ([stale devices][stale]).

## Actions

- They are registered in `async_setup`, so they exist when nothing is connected.
  An action for the whole account takes a required `config_entry_id`: **not a
  device as its stand-in, and no default target** ([actions][actions]).
- A device selector can filter by `integration` and `model_id`, and take several
  ([source][selector]).
- Fields that show only when another field has a value need
  [Home Assistant 2027.1][visible], so the integration can't use them.
- `ServiceValidationError` is for a wrong input and `HomeAssistantError` for
  anything else, both with a translated message
  ([exceptions][setup-failures]).
- **Raised with its key only, an error is logged in English, whatever the
  language** (`HomeAssistantError.__str__`, read in 2026.11.0). Raised with a text
  too, it logs that text, and the key still lets the frontend translate it for
  whoever called the action by hand. So the integration gives both.

## Diagnostics

`async_redact_data` replaces the values of the keys given. Families post these
files in public, so tokens, places, names and addresses stay out
([diagnostics][diagnostics]).

## Triggers of our own

`trigger.py` is documented for integrations and in use, but the page says it
["is young and still changes often"][triggers].

[release-11]: https://www.home-assistant.io/blog/2026/11/04/release-202611/
[marketplace]: https://www.home-assistant.io/integrations/marketplace/
[hacs-json]: https://contributors.home-assistant.io/marketplace/reference/hacs-json/
[structure]: https://contributors.home-assistant.io/marketplace/reference/repository-structure/
[validation]: https://contributors.home-assistant.io/marketplace/reference/validation/
[base]: https://github.com/home-assistant/core/blob/2026.12.3/homeassistant/components/marketplace/repositories/base.py
[validate]: https://github.com/hacs/integration/blob/main/custom_components/hacs/utils/validate.py
[releases]: https://contributors.home-assistant.io/marketplace/guides/releases/
[catalog]: https://contributors.home-assistant.io/marketplace/guides/catalog/
[manifest]: https://contributors.home-assistant.io/core/integrations/manifest/
[brands]: https://contributors.home-assistant.io/core/integrations/brands/
[brands-repository]: https://github.com/home-assistant/brands#marketplace-icons
[hassfest]: https://github.com/home-assistant/actions#hassfest
[core-releases]: https://github.com/home-assistant/core/releases
[pypi-ha]: https://pypi.org/project/homeassistant/
[security]: https://www.home-assistant.io/blog/2026/12/11/critical-security-update-in-home-assistant-2026-12-2/
[pytest-ha]: https://pypi.org/project/pytest-homeassistant/
[old-pytest]: https://github.com/MatthewFlamm/pytest-homeassistant-custom-component
[testing]: https://contributors.home-assistant.io/marketplace/guides/testing/
[translations]: https://contributors.home-assistant.io/core/integrations/translations/
[library]: https://contributors.home-assistant.io/core/integrations/api-library/
[mp-integrations]: https://contributors.home-assistant.io/marketplace/guides/integrations/
[environment]: https://contributors.home-assistant.io/core/development/environment/
[calendar]: https://contributors.home-assistant.io/core/entities/calendar/
[calendar-strings]: https://github.com/home-assistant/core/blob/2026.11.0/homeassistant/components/calendar/strings.json
[todo]: https://contributors.home-assistant.io/core/entities/todo/
[todo-strings]: https://github.com/home-assistant/core/blob/2026.11.0/homeassistant/components/todo/strings.json
[event]: https://contributors.home-assistant.io/core/entities/event/
[event-trigger]: https://github.com/home-assistant/core/blob/2026.11.0/homeassistant/components/event/trigger.py
[entity-trigger]: https://github.com/home-assistant/core/blob/2026.11.0/homeassistant/helpers/trigger/entity_trigger.py
[tracker]: https://contributors.home-assistant.io/core/entities/device-tracker/
[tracker-source]: https://github.com/home-assistant/core/blob/2026.11.0/homeassistant/components/device_tracker/entity.py
[person-source]: https://github.com/home-assistant/core/blob/2026.11.0/homeassistant/components/person/entity.py
[zone-trigger]: https://github.com/home-assistant/core/blob/2026.11.0/homeassistant/components/zone/trigger.py
[config-flow]: https://contributors.home-assistant.io/core/integrations/config-flow/
[reauth]: https://contributors.home-assistant.io/core/integrations/reauth-reconfigure/
[setup-failures]: https://contributors.home-assistant.io/core/integrations/setup-failures/
[fetching]: https://contributors.home-assistant.io/core/integrations/fetching-data/
[coordinator-source]: https://github.com/home-assistant/core/blob/2026.11.0/homeassistant/helpers/update_coordinator.py
[devices]: https://contributors.home-assistant.io/core/integrations/device-registry/
[stale]: https://contributors.home-assistant.io/core/quality-scale/stale-devices/
[actions]: https://contributors.home-assistant.io/core/integrations/actions/
[selector]: https://github.com/home-assistant/core/blob/2026.11.0/homeassistant/helpers/selector.py
[visible]: https://contributors.home-assistant.io/blog/2026/12/18/action-trigger-condition-fields-visible/
[diagnostics]: https://contributors.home-assistant.io/core/integrations/diagnostics/
[triggers]: https://contributors.home-assistant.io/core/integrations/triggers-and-conditions/
