# Checks and releases

How the integration is laid out, tested, tried against real servers, and released.

## Layout

- `custom_components/nothomealone/`: the integration. Its `server/` package holds
  the API client and the live events, and **imports nothing from Home Assistant**
  ([decision 0001](decisions/0001-server-code-inside-the-integration.md)).
- `tests/`, `docs/`, `hacs.json`, `CHANGELOG.md`, `README.md`.

## Automatic checks

Run with uv, on a computer and on GitHub alike:

| Check | With |
|---|---|
| Style and format | ruff |
| Types | mypy, strict |
| The `server/` boundary | A test that fails when a file there imports `homeassistant` |
| English and Polish have the same texts | A test |
| The changelog has a part for the manifest's version | A test |
| Home Assistant shows the icon, light and dark | A test that asks Home Assistant for it |
| The [guide's](guide.md#automations-to-copy) automations work as written | A test that takes them from the guide |
| Behaviour | pytest with [`pytest-homeassistant`](research/home-assistant.md#tests) |
| Home Assistant's rules | hassfest, on GitHub only |
| The Marketplace's rules | the HACS action, on GitHub only |

- **Two versions of Home Assistant.** The locked set-up has 2026.11.0, the oldest
  supported. One command in the README runs the same tests on the newest. The test
  plugin's version is always exactly Home Assistant's, so both change together. It
  is installed with its `bluetooth` extra, as its fixtures patch those libraries in
  every test.
- **A fake server** in the tests speaks the real API and socket. Its answers follow
  the shapes in NotHomeAlone's `packages/contracts`. It can restart, lose a socket,
  answer late or with an error, and have a clock that is off.
- GitHub also runs the checks once a week, to notice a new Home Assistant that
  breaks something.

## Against a real Home Assistant and server

With a made-up family, never the family's own server:

1. **NotHomeAlone**, in its checkout, with Node 24: `pnpm install`, `pnpm build`,
   then in `apps/server`:

   ```sh
   DATA_DIR=<an empty folder> LISTEN_HOST=127.0.0.1 LISTEN_PORT=8470 \
     PUBLIC_ORIGIN=http://localhost:8470 node dist/main.js
   ```
2. `DATA_DIR=<the same folder> node dist/cli.js setup-link`, there too, prints the
   link for the first admin.
3. In Settings › Integrations, make a connection and copy its token.
4. **Home Assistant**, from this checkout, as the
   [README](../README.md#run-it-in-home-assistant) says.
5. Add NotHomeAlone with `http://localhost:8470` and the token.

**Never add `default_config:`** to that Home Assistant. It searches the network it is
on, and finds the home's real devices.

Home or away also needs positions. The server takes them only from a member signed in
the way the mobile app does, so a script has to sign in like that too.

These steps were run for the [try-out](try-out.md). Installing from the Marketplace
needs a GitHub account connected in Home Assistant, so
[only the user can try that](try-out.md#for-the-user-to-try).

## Version numbers

- `manifest.json` has the version, as `major.minor.patch`. The tag is the same,
  with no `v`.
- **What breaks an automation raises the first number,** a new feature the middle one
  and a fix the last. This holds from 1.0.0 on, which was released
  [before the user's own try-out](decisions/0008-release-1-0-0-before-the-users-try-out.md).
- A change doesn't touch the version by itself. A release is a decision, and
  raises it with a new part in `CHANGELOG.md`.

## Making a release

A workflow runs on each change of `main`:

1. It runs every check above on that commit.
2. Only when they passed, a second job looks at the manifest's version. If a
   release with it exists, it stops and leaves that one alone. A tag with it but no
   release makes it fail, as the release would be on that tag's commit.
3. Otherwise it makes the tag and the release on that commit. The notes are that
   version's part of `CHANGELOG.md`; with none, it fails.

Only the second job may write. It gets `contents: write` and nothing else, the
least GitHub has for making a release, though it would allow a push too. The job
makes the tag and the release, and pushes nothing. See
[decision 0006](decisions/0006-releases.md).

The Marketplace's check is one of the checks, so **no release is made until the
repository has its description and topics** on GitHub ([below](#what-the-marketplace-needs)).

## What the Marketplace needs

From its [rules on 2026-12-27](research/home-assistant.md#the-marketplace):

| Needed | Here |
|---|---|
| A public repository, not archived, with one integration in `custom_components/` | The user made it public |
| `hacs.json` in the root | `name` and `homeassistant: "2026.11.0"`. It is read from the repository, never from a ZIP |
| A published release, not only a tag | The workflow. **No ZIP:** nothing is built, so the repository's files are enough |
| Manifest | `domain`, `name`, `categories`, `codeowners`, `config_flow`, `documentation`, `integration_type: service`, `iot_class: local_push`, `issue_tracker`, `requirements: []`, `version` |
| Brand icon | `icon.png`, `dark_icon.png` and their `@2x` in `custom_components/nothomealone/brand/`, drawn as NotHomeAlone's `nothomealone-icon-light.svg` and `nothomealone-icon-dark.svg`. It shows [only once installed](research/home-assistant.md#the-manifest-and-brand) |
| For its check only: description, topics, issues on, a licence | Set on GitHub by the user, but the licence, which is there |

An update reaches a family that added the link within 48 hours or at a restart, as
long as GitHub is connected.
