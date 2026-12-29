# NotHomeAlone for Home Assistant

Connects [Home Assistant](https://www.home-assistant.io) to NotHomeAlone, a
self-hosted family hub. What it does and why is in the [docs](docs/README.md).

It shows, only to look at:

- **Calendar:** the family's shared events and birthdays.
- **Shopping lists:** a to-do list for each shared list, with what is bought as done.
- **Open tasks:** a to-do list with due dates and who each task is given to.
- **Family places:** who is at each place that a parent ticked, for members who chose to
  share it, and never with a position.
- **Home or away:** you pick which of the places is home. Each of those members then has a
  device tracker, and one sensor tells whether everyone who shares it is out.

Automations can start, without writing code, from **task events**, such as a chore
approved, from a member **getting home or leaving**, and from one **arriving at or leaving
another place**, such as school
([more](docs/events-and-home-or-away.md)).

Automations can also **send a notification** to chosen members or everyone, and
**create a task**, such as "Empty the washing machine" when it finishes. Both show in
NotHomeAlone under the connection's own name ([more](docs/actions.md)).

What is shown follows changes in NotHomeAlone by itself, and a part the connection may not
view is left out ([more](docs/what-it-shows.md)). Each member is a device too.

![A dashboard with the calendar, open tasks, a shopping list and who is home](docs/images/dashboard.png)

**The [guide](docs/guide.md)** takes a family from installing it to a dashboard, with
automations to copy.

It needs **Home Assistant 2026.11.0** and **NotHomeAlone 1.29.0**, or later. Take
Home Assistant 2026.12.2 or later: it fixes a critical security flaw. Places, and who is
home, need NotHomeAlone 1.30.0 or later.

<!-- ha-marketplace:exclude-start -->

## Connect

1. In Home Assistant, open **Settings › Marketplace**, choose **Add from link** and give
   `https://github.com/przemczan/not-home-alone-home-assistant`. Restart Home Assistant
   after the install.
2. In NotHomeAlone, an admin opens **Settings › Integrations**, presses **Connect an
   app** and copies the address and the token.
3. In Home Assistant, open **Settings › Devices & services › Add integration ›
   NotHomeAlone**, and paste both.

Each step is in the [guide](docs/guide.md), and what each message means in
[connecting](docs/connecting.md#messages).

## Work on it

You need [uv](https://docs.astral.sh/uv/). It gets Python by itself.

| To | Run |
|---|---|
| Install | `uv sync --locked` |
| Check the style | `uv run ruff check` |
| Check the format | `uv run ruff format --check .` |
| Put both right | `uv run ruff check --fix`, then `uv run ruff format .` |
| Check the types | `uv run mypy` |
| Test on Home Assistant 2026.11 | `uv run pytest` |
| Test on the newest Home Assistant | `uv run --isolated --no-project --with "pytest-homeassistant[bluetooth]" pytest` |

GitHub runs the same, and Home Assistant's and the Marketplace's own checks
([more](docs/checks-and-releases.md)). What comes next is in the
[build plan](docs/build-plan.md).

### Run it in Home Assistant

```sh
mkdir -p config
ln -s "$PWD/custom_components" config/custom_components
echo "frontend:" > config/configuration.yaml
uv run hass -c config
```

Home Assistant answers at <http://localhost:8123>, and git ignores `config/`. Restart
it after each change. The first start installs what Home Assistant needs into `.venv`,
and `uv sync --locked` takes that out again. How to run a NotHomeAlone server next to
it is in [checks and releases](docs/checks-and-releases.md#against-a-real-home-assistant-and-server).

## Release

A new version in `manifest.json` with its part in the [changelog](CHANGELOG.md) makes
a release once it is on `main` ([how](docs/checks-and-releases.md#making-a-release)).

<!-- ha-marketplace:exclude-end -->

## Licence

[AGPL-3.0](LICENSE)
