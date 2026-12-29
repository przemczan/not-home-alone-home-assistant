# Connecting

How a family connects, what each message says, how a new token is asked for, and
what happens when a permission is missing or changes.

## Before

An admin opens NotHomeAlone's **Settings › Integrations**, presses **Connect an
app**, names it, chooses what it may reach, and copies the address and the token.
The token is shown once.

## Step by step

In Home Assistant: **Settings › Devices & services › Add integration ›
NotHomeAlone**. One form asks for the **address** and the **token**. On sending
it, the integration:

1. Tidies the address: spaces, a path and a last `/` go. Without `http://` or
   `https://` it takes `https://`.
2. Reads `GET /api/meta` **without the token**, so the token never goes to
   something that isn't a NotHomeAlone server. Redirects aren't followed.
3. Reads `GET /api/v1/integrations/this-connection` with the token.
4. Opens the live events socket and subscribes.
5. Refuses a family that is already connected, by its `familyId`, whatever the
   address.
6. Saves the address and token, and names the family after `familyName`, or
   "NotHomeAlone" when it has none.

Nothing is saved before all of it worked. The form stays open on an error, with
what was typed.

## Messages

| When | Message |
|---|---|
| The address can't be read as one | "This isn't an address. It looks like https://home.example.org." |
| No answer | "Can't reach the server at {address}. Check the address, and that Home Assistant can reach it." |
| The certificate isn't trusted | "Home Assistant doesn't trust the certificate of {address}." |
| `/api/meta` doesn't answer as NotHomeAlone does, or redirects | "There is no NotHomeAlone server at this address." |
| `this-connection` answers 404 `not-found` | "This server has NotHomeAlone {release}. The integration needs {oldest} or later." |
| 401 | "The server refused the token. Copy it again, or make a new one in NotHomeAlone's Settings › Integrations." |
| Everything answers but the socket | "The server answers, but its live updates don't get through. If it is behind a proxy, let the proxy pass WebSocket connections." |
| 429 | "The server got too many requests. Try again in {minutes} minutes." |
| The same family again | "This family is already connected." |
| Anything else | "Something went wrong. The log has the details." |

`{release}` comes from `/api/meta`, and `{oldest}` is
[`OLDEST_SERVER_VERSION`](spec.md#supported-versions).

## Picking the home place

**Configure** in the family's menu asks which of the family's places is home
([how it is used](events-and-home-or-away.md#the-home-place)). It asks the server for the
places each time, so a new tick shows at once, and says why when there is nothing to pick:

| When | Message |
|---|---|
| The places can't be read, such as without a connection | "The family's places can't be read now. Check that the family is connected, then try again." |
| The ability isn't given | "This connection may not know which places members are at. An admin can allow it in NotHomeAlone's Settings › Integrations." |
| The server has no places | "The NotHomeAlone server must be updated first. Places need version {oldest} or later." |
| No place is ticked | "No place is ticked for connections. A parent ticks it in the place's form in NotHomeAlone. Then try again." |

Here `{oldest}` is [`OLDEST_SERVER_VERSION_WITH_PLACES`](spec.md#supported-versions).

## When the token is ended

- **How it shows:** a 401 from any request, a 401 when the socket opens, or the
  socket closing with 4401.
- The integration stops calling the server, its entities become unavailable, and
  Home Assistant says that the family needs attention.
- The form asks **only for a token**, and runs steps 2 to 4 with the address it
  has, with the same messages.
- A token of another family is refused: "This token belongs to another family.
  Make one on the server of {family}." `familyId` stays the same after a restore
  or a new address, so neither gets in the way.
- Everything else stays: devices, names, dashboards and automations.

## Another address

**Reconfigure** in the family's menu asks for the address, and for a token that
may be left empty to keep the one there is. It has the same steps and messages,
and refuses another family.

## When it starts

- A server that can't be reached is tried again by Home Assistant, with growing
  waits of at most 10 minutes. The family's page shows the same message as the
  form.
- A server that became too old, such as after a restore, shows that message and is
  tried again too, so an update there is enough.
- Removing the family from Home Assistant leaves the connection on the server. The
  guide says to end it there too, as an integration can't end itself.

## What it may reach

`this-connection` gives `modules` and `abilities`. What isn't given is left out
**without an error and without a line in the log**:

| Missing | Left out |
|---|---|
| Calendar | The calendar |
| Shopping list | Every shopping list |
| Tasks | The open tasks, and the event entity for tasks |
| Know which places members are at | Every [place](events-and-home-or-away.md#places), every tracker, the event entity for home or away, and "Everyone who shares it is out" |
| Send notifications, or Create tasks | Nothing. The [action](actions.md#when-it-fails) stays, and says why it can't |

- **A change is noticed** within 5 minutes, at the
  [regular refresh](staying-up-to-date.md#the-regular-refresh), or at once when a
  read answers 403.
- **Taken away:** the entities of that part are removed. **Given:** they come,
  under the settings they had. Other parts aren't touched, nothing restarts, and a
  new subscription is sent.
- **A module the family switched off** answers 404 `module-switched-off`, while
  `this-connection` still lists it. It is treated as missing, and asked for again
  at each regular refresh. Location switched off isn't the same: everyone who
  shares becomes unknown, at every place.

## The token and personal details

- The token is only in Home Assistant's own storage of the family's set-up. It is
  never in a log, an error or diagnostics.
- **Diagnostics** hold versions, what the connection may reach, counts, the state
  of the socket and the times of the last refreshes. The address, token, ids,
  names, titles and texts are left out, and so is who is home. Of places they hold how
  many there are, and whether a home place is picked and still there.
- Over `http://` anyone on the network could read the token. The form's help says
  to use it at home only.
