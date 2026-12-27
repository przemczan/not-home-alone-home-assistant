# Try-out with a real Home Assistant and NotHomeAlone server

What was tried, on which versions and how it went, and what wasn't tried and why. It was
done while version 0.2.0 was made, and 1.0.0 changes no code since that version.

## Set-up

Tried on 2026-12-27, on one computer, with a made-up family of two Parents and two
Children. The NotHomeAlone screens and Home Assistant's own were used in a real browser.

| Part | Version |
|---|---|
| Home Assistant | 2026.12.3 |
| NotHomeAlone | Built from its repository at commit `d2140b14a`, as no release has the integrations work |
| The integration | This repository, linked into Home Assistant's `custom_components` |

Members changed things through the server's API, as NotHomeAlone's own screens do.
Positions were sent the way the mobile app sends them, by a script. The washing machine,
lamp and plug of the examples were stand-ins made in Home Assistant.

## What was tried

| What | How it went |
|---|---|
| Something that isn't an address, a wrong address, an address with something else, a refused token | Each showed its own [message](connecting.md#messages), and the form kept what was typed |
| Connecting | Worked. The family and its 4 members became devices, and the token isn't in the log |
| The calendar, shopping lists and open tasks | Shown as in NotHomeAlone. A private event showed nowhere |
| A dashboard, by the [guide's](guide.md#put-it-on-a-dashboard) steps | Worked with the cards that Home Assistant suggests |
| Following changes: an item added and bought, an event added, tasks added and done | Shown within about 2 seconds |
| Task events: added, waiting for approval, sent back, approved | Each came once, with the right task and member |
| Home or away: leaving, everyone out, first one home, getting home | The trackers and events followed at once |
| A member who doesn't share home or away, leaving and coming back | Nothing in Home Assistant told of it: no tracker, event or log line |
| A member who stops sharing, then leaves | Their leaving started nothing, and their tracker was gone within 5 minutes |
| That member sharing again | Their tracker was back, on the same dashboard card |
| The server stopped for 16 seconds | Everything became unavailable at once, and was back 6 seconds after the server, on the open dashboard too |
| The connection cut for 10 seconds, while a task and an item were added and Ola got home | Back within a second. The missed events came once, and "Ola got home" started |
| The connection cut for 2 minutes, while a task was added and Ola left | Back 10 seconds after the line. The task and the tracker were right, and the old events started nothing |
| **Reconfigure**: a wrong address, then another right one, with no token typed | The wrong one showed its message. The right one was saved, and the token kept |
| A new token made in NotHomeAlone | Home Assistant noticed within a second and asked for the new one, and only for that. The ended token was refused with its message, the new one worked, and the dashboard and automations stayed |
| The connection ended, and a new one made | The same. Until then, the actions said that the token no longer works |
| A connection without Calendar, Shopping list, Tasks or Know who is home, one at a time | Only that part was missing, without an error or a line in the log |
| A connection without Send notifications, Create tasks or Tasks | The action that needs it said what an admin can allow, and the other one worked |
| Shopping list and Know who is home taken away, then allowed again, with Home Assistant left alone | Gone within 3 minutes, and back within 5 minutes. The other parts stayed |
| The log, after all of this | No token in it |

## The guide's examples

Each was copied from the [guide](guide.md#automations-to-copy) and pasted into the
automation editor unchanged. The washing machine's was corrected later
([below](#faults-found)), and the new one was run again on the same versions, saved
unchanged through the API that the editor uses.

| Example | How it went |
|---|---|
| A chore was approved | Showed the message, for Kuba's chore and for Ola's |
| Ola's chore was approved | Switched the plug on for Ola's chore, and not for Kuba's |
| Ola got home | Switched the light on |
| Dinner is ready, for everyone | Every member got it, shown as from "Home Assistant", the connection's name |
| Dinner is ready, for Ola and Kuba | Only those two got it |
| Empty the washing machine | The task came after the 3 minutes, for anyone, added through "Home Assistant". None came when the plug was lost and came back |

## Faults found

- **The oldest NotHomeAlone version was too low:** it said 1.9.0, but 1.28.0 can't
  connect either. It is 1.29.0 now, still
  [to be checked](spec.md#supported-versions) once that is out.
- **A few tests failed now and then,** two of them on GitHub, which stops a release.
  They moved the time on while something was still being read, which ended the read.
  They wait for it now.
- **The guide's washing machine example made a task whenever its plug came back** after
  a lost connection, with nothing washed. It has a condition against that now, and a
  test runs each of the guide's examples as written.

## Found, and not a fault here

- **An open dashboard's to-do cards stop following after a new token or address.** Home
  Assistant ties an open card to the list as it was before the family was loaded again,
  for every integration. Loading the page again puts it right, and the guide says so.
  After a lost connection or a server restart the cards follow by themselves.
- **"Ola got home" starts after every reconnect** while Ola is home, as
  [the guide says](guide.md#what-to-know).

## What wasn't tried

| What | Why |
|---|---|
| Installing with **Add from link**, and getting an update | Needs a GitHub account connected in Home Assistant, and a release. The user hadn't tried it when 1.0.0 was made, and [chose to release it anyway](decisions/0008-release-1-0-0-before-the-users-try-out.md) |
| A real phone's home or away | There was none. A script sent the positions |
| Home Assistant 2026.11 by hand | The tests run on it, and on 2026.12.3. The try-out used only the newest |
| `https://` and a proxy in front of the server | Both ran on one computer, over `http://`. The tests cover the messages |
| A released NotHomeAlone | None has the integrations work yet |
| Home Assistant in Polish | The tests check that every text is there in both languages |

## For the user to try

Once the release is on GitHub, and a NotHomeAlone release has the integrations work:

1. Install it as the [guide](guide.md#install-it) says, with **Add from link**. It should
   offer the newest release's version, not a commit.
2. Restart Home Assistant and [connect](guide.md#connect) with a token from your server.
3. Check that the family, its members and what you allowed are there.
4. **The update:** after a later release, restart Home Assistant or wait up to 48 hours,
   with GitHub still connected. The new version should be under **Settings › Updates**.
   Install it, restart, and check that the family is still connected.

Write here how it went, with the versions. A fault found is fixed in a later version.
