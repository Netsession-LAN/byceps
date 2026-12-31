Tournament Notifications
========================

At a party, players are not looking at the tournament page all the
time. The notifications of the tournament system tell them when
something happens that concerns them: their match is ready, the
opponent reported a result, the check-in has opened. And they keep
everybody else informed in a Discord forum.

There are three channels:

Browser notifications
    Push notifications of the browser, on the desktop and on phones,
    to the participants of a tournament.

Discord direct messages
    Messages from a Discord bot to participants who have connected
    their Discord account.

Discord forum
    One thread per tournament in a forum channel of a Discord server,
    in which the bot posts the course of the tournament for everybody
    to read.

All three are optional and independent of each other. Players decide
for themselves whether they want the first two.

.. figure:: notifications_site_panel.png
   :alt: The list of tournaments on the site with a "Notifications" box
         and the button "Enable browser"
   :width: 640px

   A participant can turn on notifications above the list of
   tournaments.


What Is Sent
------------

To participants
^^^^^^^^^^^^^^^

A notification goes to the players who are concerned: for an event of
a tournament, to all its participants; for an event of a match, to the
participants of that match. Members and managers of teams are
included. Whoever caused the event does not get a notification about
it (except for a message sent by an admin, which an admin who takes
part receives as well).

.. list-table::
   :header-rows: 1
   :widths: 52 24 24

   * - Event
     - Browser
     - Discord message
   * - The tournament went live
     - yes
     - yes
   * - The tournament was completed
     - yes
     - –
   * - The tournament was canceled
     - yes
     - yes
   * - The check-in of a live tournament is open
     - yes
     - yes
   * - A match is ready to play
     - yes
     - yes
   * - A player was chosen as host of a FlatOut 2 match
     - yes
     - yes
   * - A result was reported for a match
     - yes
     - yes
   * - The time of a match was changed
     - yes
     - –
   * - A dispute was opened for a match
     - yes
     - –
   * - A message was written in the match chat
     - yes
     - –
   * - An admin sent a message to the participants
     - yes
     - –
   * - Nobody moved up from the waiting list: the field was drawn while
       the player or team was still waiting (only with the waiting list
       of the tournament system and only if the tournament asks for it,
       which it does not by default)
     - yes
     - yes

A notification names the tournament and the match and links to the
page concerned. The notification about a chat message contains the
beginning of the message. The one about the waiting list goes to the
player who was waiting or to the manager of the team.

Which of the Discord messages a tournament sends is selected per
tournament. Browser notifications have no such selection.

If the players of a match that is ready do not show up, an admin can
remind them: :guilabel:`Remind` in the row of the match in the
:guilabel:`Matches` tab, or :guilabel:`Remind participants` on the page
of the match, sends the notification "A match is ready to play" to both
sides again (a browser notification replaces the previous one about
the match and alerts again). It is offered while the tournament runs
and the match is ready, to those who may referee the tournament. For
two minutes after a reminder, another one for the same match is
refused, so that a double click sends it once. Each reminder is
recorded in the log of the tournament.

To the Discord forum
^^^^^^^^^^^^^^^^^^^^

As soon as the Discord forum is turned on for a tournament, the bot
creates a thread for it in the forum channel. The opening post shows the title,
the game, the start time, a link to the tournament's page and,
optionally, an image. Afterwards the bot posts these events to the
thread, as far as they are selected for the tournament:

- **Tournament live**, when the tournament goes live
- **Stage started**
- **Match finished**, with the result
- **Tournament finished**, with the final placements
- **Tournament canceled**
- **Manual tournament announcement**: a message an admin sent to the
  participants

The posts do not mention (ping) anybody.

.. note:: A tournament that is set back to draft and goes live again
   posts "Tournament live" a second time.


Setting Up
----------

The notifications are part of the tournament system and need it to be
enabled (see :doc:`setup`). Their settings are made in the admin
application. Their own database tables are created by the
:ref:`create-database-tables <Create Database Tables>` command.

Workers
^^^^^^^

Notifications are not sent by the web applications. They are put into
queues, and separate worker processes send them (the only exception
is the thread in the Discord forum itself: the admin application
creates it and keeps it up to date, and the Discord worker creates it
again if it is missing). A channel only works while its worker is
running:

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Channel
     - Command
   * - Browser notifications
     - ``byceps process-tournament-browser-push-outbox``
   * - Discord direct messages
     - ``byceps process-tournament-discord-dm-outbox``
   * - Discord forum
     - ``byceps process-tournament-discord-outbox``

Each command processes up to ``--limit`` queued items (default: 50)
and ends. With ``--every``, it keeps running and repeats that every
given number of seconds:

.. code-block:: console

    $ uv run byceps process-tournament-browser-push-outbox --every 15

In addition:

- The notification "The check-in is open" is triggered by the
  :ref:`timers <Run Tournament Timers>` of the tournament system, so
  they have to be running as well.

- ``byceps run-tournament-discord-bot`` connects the Discord bots to
  Discord and keeps them there, so that they are shown as online
  (one connection per bot, see below). Forum posts and direct messages
  are delivered without it. If no bot is configured, the command says
  so and ends.

The :doc:`Docker Compose setup </installation_docker/index>` contains
a service for each of these commands in the profile ``tournament``:

.. code-block:: console

    $ docker compose --profile tournament up

See :ref:`Send Tournament Notifications` for the commands.

Sender name and icon
^^^^^^^^^^^^^^^^^^^^

Messages and forum posts on Discord name "Tournaments" as their
sender; browser notifications carry the title of the tournament
instead (a message sent by an admin carries the title the admin
entered). No icon is set by default. The sender name (on Discord) and
the icon (in the browser and on Discord) can be changed per brand with
the brand settings ``tournament_notification_sender_name`` and
``tournament_notification_icon`` (a path on the party's site or the
complete address of an image).

Links in notifications lead to the site of the party, addressed with
``https://`` and the server name of the site. If several enabled sites
belong to the party, name the one to use in the party setting
``primary_party_site_id``.

Browser notifications
^^^^^^^^^^^^^^^^^^^^^

.. figure:: notifications_admin_party.png
   :alt: The notification settings of a party with the sections
         "Browser push", "Discord direct messages" and "Coverage per
         tournament"

   The notification settings of a party

In the tournament system of the party, open :guilabel:`Notifications`
and turn on :guilabel:`Browser notifications enabled`. That is all:
the keys that are needed to send push notifications are generated and
stored on the first activation.

Browser notifications require that the site is served over HTTPS.
Browsers do not offer push notifications otherwise.

Discord bot
^^^^^^^^^^^

Each party has its own bot, and both Discord channels of a party use
it. Several parties may share a bot or use different ones.

#. Create an application with a bot in the Discord developer portal
   and invite the bot to your Discord server.

#. In the tournament system of the party, open
   :guilabel:`Notifications`. Under :guilabel:`Discord direct
   messages`, enter the :guilabel:`Application ID` and the
   :guilabel:`Bot Token` and save. The token is stored encrypted, and
   only its beginning and end are shown afterwards. Leaving the field
   empty later keeps the stored token.

#. To let the bot send direct messages, turn on :guilabel:`Discord
   direct messages enabled`. :guilabel:`Send test message to me` sends
   a sample message to your own connected Discord account.

#. Optionally, select :guilabel:`Default Discord DM events`. They
   preselect the direct message events of every tournament that has no
   selection of its own yet.

The Discord forum uses the bot as soon as application ID and token are
stored, also if direct messages are not enabled.

Discord lets only the bot that created a forum thread change its
opening post. If the bot of a party is replaced, the opening posts of
existing threads are no longer updated.

The token is encrypted with a key derived from the ``secret_key`` of
the configuration file, as are the keys for browser notifications. If
the secret key is changed, enter the token again. The keys for browser
notifications cannot be read any more either, browser notifications
are then no longer delivered, and the admin application offers no way
to renew the keys. So keep the secret key.

For the forum, the bot needs to be allowed to create posts in the
forum channel and to send messages in them. Discord delivers direct
messages of a bot only to users it shares a server with, so players
should be members of the server the bot is on.


Per Tournament
--------------

.. figure:: notifications_admin_tournament.png
   :alt: The notifications tab of a tournament with the form to send a
         message, the state of the browser notifications and the
         Discord settings

   The :guilabel:`Notifications` tab of a tournament

The page of a tournament gets an additional tab,
:guilabel:`Notifications`.

Discord forum
    :guilabel:`Discord forum enabled` turns the forum thread on for the
    tournament. It needs the :guilabel:`Forum channel ID`, the ID of
    the forum channel (17 to 20 digits; Discord shows it via "Copy
    Channel ID" when its developer mode is turned on), and at least
    one event. Optional are tag IDs of the forum that are applied to
    the thread, and an image for the opening post.

    The images for opening posts are uploaded under :guilabel:`Logos`
    → :guilabel:`Discord forum images` (JPEG, PNG or WEBP; larger
    images are scaled down to at most 1600 × 900 pixels).

Discord direct messages
    If direct messages are enabled for the party, they can be turned
    on for the tournament here, with a selection of the events to
    send. They are off for a new tournament. As long as the tournament
    has no selection of its own, the default events of the party are
    preselected; they apply once the settings are saved.

Sending a message
    :guilabel:`Send message` sends a notification with a title, a
    text and a link to the participants of the tournament who have
    browser notifications turned on, if browser notifications are
    enabled for the party. If the forum event "Manual tournament
    announcement" is selected, the message is posted to the thread,
    also without browser notifications. The message is refused only if
    neither of the two is available.

State
    The tab also shows how many participants receive browser
    notifications, and the latest attempts to deliver them.


For Players
-----------

Once they are registered for a tournament of the party, participants
find a :guilabel:`Notifications` box above the list of tournaments,
with the buttons of the channels that are enabled for the party. After
a channel has been turned on, the box is shown below the list.

Browser notifications
    :guilabel:`Enable browser` asks the browser for permission and
    turns the notifications on for this browser. A player who uses
    several devices turns them on in each. :guilabel:`Disable browser`
    turns them off again.

    Clicking a notification opens the page it is about.

Discord messages
    :guilabel:`Enable Discord` turns on direct messages. For that, the
    player has to have connected their Discord account in their user
    settings (which requires the Discord integration of BYCEPS to be
    configured, see :confval:`discord.enabled`).
    :guilabel:`Disable Discord` turns them off.

The choice applies to all tournaments of the party.

.. tip:: On iPhones and iPads, browsers offer push notifications only
   to websites that were added to the home screen.


If Something Does Not Arrive
----------------------------

A notification that cannot be delivered because of a temporary
problem (the service cannot be reached or answers with an error) is
tried again, up to five times, with growing pauses of 2, 4, 8 and 16
minutes. After that it is set aside with the reason. A notification
that cannot be delivered at all, for example because the recipient no
longer has a connected Discord account, is set aside at once. Browser
subscriptions that the push service reports as expired are turned off.

Things to check:

- Is the worker of the channel running?
- Browser: has the player turned notifications on in this browser, and
  does the browser or the operating system block them? The
  :guilabel:`Notifications` tab of the tournament lists the latest
  delivery attempts with their state.
- Discord messages: has the player connected a Discord account and
  turned the messages on? Are they on for the tournament, with the
  event selected? Does :guilabel:`Send test message to me` work?
- Discord forum: are application ID and token stored, is the channel
  ID that of a forum channel, and may the bot post there?

With the metrics endpoint enabled (see :doc:`reference`), the queue of
the Discord forum can be watched:

.. list-table::
   :header-rows: 1
   :widths: 52 48

   * - Metric
     - Meaning
   * - ``tournament_discord_outbox_count{party, status}``
     - Number of queued forum posts per state
   * - ``tournament_failed_discord_post_count{party}``
     - Number of forum posts that failed
   * - ``tournament_discord_queue_lag_seconds{party}``
     - Age of the oldest forum post that is waiting


Privacy
-------

Tell your players what leaves BYCEPS:

- **Browser notifications** are delivered by the push service of the
  browser's maker (such as Google, Mozilla, Apple or Microsoft). The
  title, the text (for chat messages the beginning of the message)
  and the link are sent to it, encrypted for the browser of the
  recipient.
- **Discord direct messages** send the tournament, the event, the
  match and a link to Discord, addressed to the Discord account the
  player connected.
- **The Discord forum** is as public as the forum channel. The posts
  name participants with their results and placements.

BYCEPS stores the browser subscriptions (with the user agent string
of the browser) and the notifications themselves. The notifications of a
tournament are deleted together with the tournament.
