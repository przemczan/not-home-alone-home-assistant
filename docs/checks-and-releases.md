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
   then `DATA_DIR=<an empty folder> pnpm --filter @nothomealone/server start`. It
   listens on port 8470.
2. `DATA_DIR=<the same folder> pnpm setup-link` prints the link for the first
   admin. The server's `tools/load` can fill in a family.
3. In Settings › Integrations, make a connection and copy its token. The server's
   `home-assistant-check` tells whether the connection itself works.
4. **Home Assistant**, from this checkout, as the
   [README](../README.md#run-it-in-home-assistant) says.
5. Add NotHomeAlone with `http://localhost:8470` and the token.

Step 4 was run with the tests' fake server. Steps 1 to 3 were put together from
NotHomeAlone's docs and **weren't run yet**. The first Task to use them corrects
them. Home or away also needs positions from a phone, or a script that sends them.

Installing from the Marketplace needs a GitHub account connected in Home Assistant,
so only the user can try that.

## Version numbers

- `manifest.json` has the version, as `major.minor.patch`. The tag is the same,
  with no `v`.
- **0.x until the try-out with a real Home Assistant has passed.** In 0.x a new
  feature raises the middle number and a fix the last. After 1.0.0, what breaks an
  automation raises the first.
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
| Manifest | `domain`, `name`, `codeowners`, `config_flow`, `documentation`, `integration_type: service`, `iot_class: local_push`, `issue_tracker`, `requirements: []`, `version` |
| Brand icon | `custom_components/nothomealone/brand/icon.png` and `icon@2x.png`, from NotHomeAlone's own |
| For its check only: description, topics, issues on, a licence | Set on GitHub by the user, but the licence, which is there |

An update reaches a family that added the link within 48 hours or at a restart, as
long as GitHub is connected.
