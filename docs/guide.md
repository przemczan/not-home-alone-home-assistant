# Guide for families

*[Po polsku](guide.pl.md)*

How to install NotHomeAlone in Home Assistant, connect it, pick your home, put your
family's data on a dashboard and use it in automations. A test runs each example as
written, in a made-up family, the Kowalskis.

1. [Before you start](#before-you-start)
2. [Install it](#install-it)
3. [Make a token in NotHomeAlone](#make-a-token-in-nothomealone)
4. [Connect](#connect)
5. [Pick your home](#pick-your-home)
6. [Put it on a dashboard](#put-it-on-a-dashboard)
7. [Automations to copy](#automations-to-copy)
8. [What to know](#what-to-know)
9. [Changing things later](#changing-things-later)

**Updating from 1.0.0?** Go to [Pick your home](#pick-your-home). Until you do, it is
unknown who is home.

## Before you start

You need:

- **Home Assistant 2026.11.0 or later.** Take **2026.12.2 or later**: it fixes a
  critical security flaw.
- **NotHomeAlone 1.29.0 or later**, on your own server, at an address that Home
  Assistant can open. To know who is home or at another place, it needs **1.31.0 or
  later**. Everything else works without that.
- **An admin** in each of them.
- **A GitHub account.** It's free. Home Assistant asks for it before it installs
  anything from a link, and to look for updates.

## Install it

1. In Home Assistant, open **Settings › Marketplace**. The first time, it asks you to
   accept that what is there is made by the community.
2. Press **Add from link** and paste this:

   ```text
   https://github.com/przemczan/not-home-alone-home-assistant
   ```

3. Press **Add**. If GitHub isn't connected yet, Home Assistant shows a code and a
   GitHub page to type it on. It never asks for your GitHub password.
4. Install NotHomeAlone, and **restart Home Assistant**. Its icon shows from then on, not
   in the Marketplace before.

**Updates:** Home Assistant looks for a new version when it starts and every two days,
and shows it under **Settings › Updates**. Keep GitHub connected, or it stops
looking. Restart after an update too.

## Make a token in NotHomeAlone

The token is the key Home Assistant uses. It isn't anyone's password.

1. In NotHomeAlone, an admin opens **Settings › Integrations** and presses **Connect
   an app**.
2. Name it, for example "Home Assistant". The family sees this name on the tasks and
   notifications that come from it.
3. Choose what it may do:

   | Permission | What Home Assistant gets |
   |---|---|
   | **Calendar** | The family's shared events |
   | **Shopping list** | Each shared shopping list |
   | **Tasks** | Shared tasks that aren't done, and automations that start from tasks |
   | **Send notifications** | Automations can notify members |
   | **Create tasks** | Automations can create tasks |
   | **Know which places members are at** | Whether each member is at each place a parent ticked, only for members who chose to share it, and never where else they are |

   The last three are off until you turn them on. Private items never reach Home
   Assistant.
4. Press **Make the token**, and leave the window open: **the token is shown only
   once**.

![The window Connect an app, with every permission given](images/make-a-token.png)

The picture is from version 1.29.0, where the last permission was called "Know who is
home".

**To know who is where,** NotHomeAlone needs two more things:

- **A Parent ticks the places.** Open a place's form in Location, turn on **Integrations
  may know about this place**, and save. Tick your home, and any other place you want in
  Home Assistant, such as school. If NotHomeAlone had a Home before 1.31.0, that one is
  ticked already.
- **Each member allows it:** in Location, under **Who sees you**, they turn on **Share
  with integrations**. For a Child who doesn't control their own location, a Parent
  chooses it on the Child's page. Nobody is shown until then.

These are the names since NotHomeAlone 1.32.0. In 1.31.0 they are **Connections may know
about this place** and **What connections know**.

## Connect

1. In Home Assistant, open **Settings › Devices & services**, press **Add
   integration** and choose **NotHomeAlone**.
2. Paste the **address** and the **token** from NotHomeAlone's window, and press
   **Submit**.
3. Home Assistant offers to put the new devices in rooms. Press **Skip and finish**.

![The form with the address and the token](images/connect.png)

Your family is now one device, and each member and each ticked place is one too. If a
message comes up instead, [connecting](connecting.md#messages) explains each.

Use an address that starts with `http://` only at home: anyone on the network could
read the token.

## Pick your home

NotHomeAlone tells which of your places each member is at. You say which one is the home
that Home Assistant is in:

1. Open **Settings › Devices & services › NotHomeAlone** and press **Configure** by your
   family.
2. Choose the place, and press **Submit**. If only one place is ticked, it is chosen
   already. If none of them is your home, choose **No place**.

From then on each member who shares it is shown as home or away. Without a home place they
are **unknown**, never away, and automations about home don't start. The other places work
all the same.

If something is missing, **Settings › System › Repairs** says what:

| It says | Do this |
|---|---|
| **Update the NotHomeAlone server** | Update it to 1.31.0 or later, then pick your home |
| **Pick the home place** | Pick it as above |
| **The home place is gone** | Pick another, or have a Parent tick it again in NotHomeAlone |

**After updating from 1.0.0,** your dashboards, people and automations stay as they are.
They work again once the server is updated and your home is picked.

## Put it on a dashboard

1. Open **Settings › Dashboards › Add dashboard › New dashboard from scratch**, name
   it "Family" and open it.
2. Press the pencil at the top, then **+** in the section.
3. Under **By entity**, search for one of these, choose it, and choose the card that is
   suggested:

   | Search for | Card | Shows |
   |---|---|---|
   | **Calendar** | Calendar | The family's events |
   | **Open tasks** | To-do list | What is still to do, for whom and until when |
   | A list's name, such as **Groceries** | To-do list | What is left to buy |
   | A member's name | Tile | Home or away, for a member who shares it. The same search shows the member at each place |
   | A place's name, such as **School** | Tile | Whether a member is there |

4. Do the same for each card you want, then press **Done**.

A to-do card has no title of its own. While editing, press the card to give it one.

![A dashboard with the calendar, open tasks, a shopping list and who is home](images/dashboard.png)

It follows NotHomeAlone within seconds. It is only to look at: tick things off in
NotHomeAlone.

## Automations to copy

To use an example:

1. Open **Settings › Automations & scenes › Create automation › Create new
   automation**.
2. In the menu ⋮ at the top, choose **Edit in YAML**, and replace what is there with the
   example.
3. **Change the names** to yours. `the_kowalskis` is the family's name, so for "The
   Nowaks" it is `the_nowaks`. You find yours in **Settings › Devices & services ›
   NotHomeAlone**, on the family's page.
4. Press **Save**.

To see it work, do in NotHomeAlone what starts it.

### A chore was approved

Shows a message in Home Assistant when a Parent approves a chore.

```yaml
alias: A chore was approved
triggers:
  - trigger: event.received
    target:
      entity_id: event.the_kowalskis_task_events
    options:
      event_type: approved
actions:
  - action: persistent_notification.create
    data:
      title: Well done!
      message: >
        {{ trigger.to_state.attributes.member_name }}:
        {{ trigger.to_state.attributes.task_title }}
```

Only a Child's task **with points** waits for approval, and only while Rewards is on in
NotHomeAlone. For any other task use `done` in place of `approved`. The other types are
`created`, `undone`, `waiting_for_approval` and `sent_back`.

### Ola's chore was approved

The same for one member. The condition compares the name, so write it as NotHomeAlone
does. Here it switches on the game console's plug.

```yaml
alias: Ola's chore was approved
triggers:
  - trigger: event.received
    target:
      entity_id: event.the_kowalskis_task_events
    options:
      event_type: approved
conditions:
  - condition: template
    value_template: >
      {{ trigger.to_state.attributes.member_name == 'Ola' }}
actions:
  - action: switch.turn_on
    target:
      entity_id: switch.game_console
```

### Ola got home

Switches on the hall light. It works for a member who shares it, once you
[picked your home](#pick-your-home).

```yaml
alias: Ola got home
triggers:
  - trigger: state
    entity_id: device_tracker.ola
    to: home
actions:
  - action: light.turn_on
    target:
      entity_id: light.hall
```

It also starts when Ola was home all along and NotHomeAlone only now knows it again, such as
when a [pause of Ola's location](#what-to-know) ends. To start it only when Ola was known to
be away just before, put this in place of `to: home`:

```yaml
    from: not_home
    to: home
```

This misses some real arrivals: it starts nothing when Ola gets home while it is unknown
where Ola is, such as during a pause or with the phone off, or while Home Assistant can't
reach NotHomeAlone.

### Ola left school

Warms up Ola's room when Ola leaves school. It works for any place that a Parent ticked:
`school` is the place's name.

```yaml
alias: Ola left school
triggers:
  - trigger: event.received
    target:
      entity_id: event.school_arrivals_and_departures
    options:
      event_type: left
conditions:
  - condition: template
    value_template: >
      {{ trigger.to_state.attributes.member_name == 'Ola' }}
actions:
  - action: climate.turn_on
    target:
      entity_id: climate.olas_room
```

For someone who gets there, use `arrived` in place of `left`.

### Dinner is ready

Notifies everyone in the family when a button is pressed. The button is a helper: make it
in **Settings › Devices & services › Helpers › Create helper › Button**.

```yaml
alias: Dinner is ready
triggers:
  - trigger: state
    entity_id: input_button.dinner_is_ready
    not_from: unavailable
    not_to: unavailable
actions:
  - action: nothomealone.send_notification
    data:
      config_entry_id: "{{ config_entry_id('calendar.the_kowalskis_calendar') }}"
      title: Dinner is ready
      text: Come to the table.
      everyone: true
```

`config_entry_id` tells which family it is, by any of its entities.

To notify only some members, put this in place of `everyone: true`:

```yaml
      members:
        - "{{ device_id('Ola') }}"
        - "{{ device_id('Kuba') }}"
```

### Empty the washing machine

Creates a task when the washing machine's plug shows that it finished.

```yaml
alias: Empty the washing machine
triggers:
  - trigger: numeric_state
    entity_id: sensor.washing_machine_power
    below: 5
    for: "00:03:00"
conditions:
  - condition: template
    value_template: "{{ is_number(trigger.from_state.state) }}"
actions:
  - action: nothomealone.create_task
    data:
      config_entry_id: "{{ config_entry_id('todo.the_kowalskis_open_tasks') }}"
      title: Empty the washing machine
      category: cleaning
```

The condition leaves out a plug that lost its connection and came back, as nothing was
washed then. The task is for anyone in the family. To give it to one member, add
`member: "{{ device_id('Ola') }}"` at the end, in line with `title`.

## What to know

- **Don't lock up or set an alarm on "Everyone who shares it is out".** It covers only
  members who share it. Someone who doesn't share may still be in the house.
- **Don't use notifications as alarms.** They respect each member's quiet hours, so at
  night they may make no sound and nothing is sent later. There can be at most 20 an
  hour and 100 a day, and 50 tasks a day.
- **"Unknown" isn't "away".** NotHomeAlone may not know where someone is, such as when
  their phone is off. One unknown member is enough for "Everyone who shares it is out"
  not to be true.
- **A member whose location is Paused or Off is unknown too, never away,** from
  NotHomeAlone 1.32.0, until it is On again and their phone has sent where they are.
  Meanwhile "Everyone who shares it is out" can't be true. It can be again once it is known
  where they are, or once they turn off **Share with integrations** and so are no longer
  counted.
- **When a pause ends while Ola is at home,** "Ola got home" starts, although Ola didn't
  just arrive. The same goes for Off turned back On. [The example](#ola-got-home) says how
  to avoid it, and what that misses.
- **After a lost connection,** a new token or a new address, or once you pick your home, a
  member's tracker changes to where they are now, so "Ola got home" may start although Ola
  was home all along. Keep to things that do no harm when they happen once too often,
  such as a light.
- **News of someone arriving or leaving can come late,** by up to 30 minutes, when the
  phone had no signal.
- **A task, home or place event missed for more than 2 minutes** starts nothing, so an
  old one doesn't surprise you hours later.
- **A repeating task** starts `created` again for each new copy.

## Changing things later

- **A permission:** change it in NotHomeAlone's Settings › Integrations. Home Assistant
  follows within 5 minutes, and nothing has to be set up again.
- **Another home:** press **Configure** again and [pick it](#pick-your-home).
- **A place's name:** change it in NotHomeAlone. Home Assistant follows, and your
  automations stay as they are.
- **A place you don't want here:** a Parent turns off **Integrations may know about this
  place** in NotHomeAlone. It goes from Home Assistant within 5 minutes.
- **A new token:** open the connection in NotHomeAlone's Settings › Integrations and
  press **New token**, or make a new connection if you ended it. In Home Assistant's
  **Settings › Devices & services**, press **Reconfigure** on your family's card, and
  paste the token. Your dashboards and automations stay as they are.
- **A new address:** in **Settings › Devices & services › NotHomeAlone**, open the
  family's menu ⋮ and choose **Reconfigure**. Leave the token empty to keep it.
- **A dashboard that was open meanwhile,** such as on a tablet on the wall: load it
  again after a new token or address. Until then its to-do cards may show old items.
- **Leaving:** delete the family there, and end the connection in NotHomeAlone's
  Settings › Integrations too. Deleting it in Home Assistant doesn't end the token.
