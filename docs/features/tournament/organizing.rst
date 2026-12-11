Organizing a Tournament
=======================

This page follows a tournament through the admin application, from the
preparations to the final ranking. All of it needs the permission
``tournament.manage``; with ``tournament.view`` alone, the pages can be
read but not changed (see :doc:`setup`). The referees of a tournament
handle its matches and participants, as described in
:ref:`tournament-referees`.

The tournament system of a party is reached via :guilabel:`More` →
:guilabel:`Tournament system`. Its navigation has these entries:
:guilabel:`Tournaments`, :guilabel:`Categories`, :guilabel:`Logos`,
:guilabel:`Rules`, :guilabel:`Timetable` and :guilabel:`Coins`.

.. figure:: admin_index.png
   :alt: The list of tournaments of a party in the admin application,
         grouped by status

   The tournaments of a party, grouped by status


The Life of a Tournament
------------------------

A tournament is in one of four states. The state decides what
attendees and admins can do.

.. list-table::
   :header-rows: 1
   :widths: 16 84

   * - Status
     - Meaning
   * - Draft
     - The tournament is being prepared. **Attendees can register only
       in this state** (as long as the registration is open and its
       deadline has not passed). Teams can be formed and changed, and
       stages can be created, changed and deleted.
   * - Live
     - The tournament is running. The registration is closed. Matches
       can be played and results reported.
   * - Completed
     - The tournament is over. Players can no longer report results,
       and stages can no longer be generated. Admins can still correct
       a result on the page of the match.
   * - Canceled
     - The tournament was called off.

The buttons at the top of a tournament's :guilabel:`Overview` tab
switch between the states:

.. list-table::
   :header-rows: 1
   :widths: 22 18 60

   * - Button
     - Change
     - Conditions and effects
   * - :guilabel:`Go live`
     - Draft → Live
     - Requires at least one stage and at least two participants that
       are ready. Teams that count as ready must have a valid size.
       Matches that were generated before become playable.
   * - :guilabel:`Back to draft`
     - Live → Draft
     - Only possible as long as no result has been reported.
   * - :guilabel:`Complete`
     - Live → Completed
     - Only possible when no match is open any more: every match that
       can be played has a result. The button is disabled until then
       and shows how many matches are open.
   * - :guilabel:`Cancel tournament`
     - Draft or Live → Canceled
     - All coins paid for the registration are refunded. This cannot
       be undone.
   * - :guilabel:`Delete`
     - (Draft or Canceled)
     - Deletes the tournament with its stages, participants, matches
       and results for good. A live tournament has to be canceled
       first.

.. important:: Putting a tournament live closes its registration. Wait
   until everybody who wants to play has registered, and until the
   teams are complete.

The usual course of a tournament at a party:

#. Create the tournament. It starts as a draft, and attendees
   register.
#. Add the stages (see :doc:`formats`).
#. When the registration is over, click :guilabel:`Go live`.
#. If the tournament has a check-in, wait for it to end.
#. Generate the matches of the first stage.
#. The matches are played; results come in.
#. Generate the following stages when the time has come, if there are
   any.
#. Click :guilabel:`Complete`.

The :guilabel:`Overview` tab shows a hint, :guilabel:`Next step`, that
names the next thing to do in the current situation.


Preparations for the Party
--------------------------

Categories
^^^^^^^^^^

Every tournament belongs to a category, such as "Main tournaments" and
"Fun tournaments". The tournament list on the site is grouped by
category, in the order the categories have in the admin application.

Create at least one category under :guilabel:`Categories` before
creating the first tournament. A category has a title of up to 40
characters, which is unique within the party. :guilabel:`Move up` and
:guilabel:`Move down` change the order. Categories cannot be deleted.

Rules
^^^^^

Under :guilabel:`Rules`, write rule texts that tournaments can share.
A rule text (a *rule template*) has a slug, a title, a text format
(Markdown or HTML) and the text itself. A tournament that has a rule
template assigned shows it on its :guilabel:`Rules` tab on the site.

Rule templates cannot be deleted. If the slug of a template is
changed, the tournaments that use it follow.

Logos
^^^^^

Under :guilabel:`Logos`, upload the images that tournaments can use.
There are two kinds:

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Kind
     - Details
   * - Tournament logos
     - Shown next to the tournament's title. Images larger than
       512 × 512 pixels are scaled down, and images that are not
       square are cropped to a square.
   * - Sponsor logos
     - Shown below the title as "Sponsored by" for tournaments that
       are marked as sponsored. Images larger than 1200 × 300 pixels
       are scaled down. A sponsor logo can have a link, which the logo
       on the tournament page then leads to.

Both accept JPEG, PNG and WEBP files. A logo can be given a name, and
it cannot be deleted while a tournament uses it.

Uploaded logos can be selected in all parties, not only in the one
they were uploaded in.

Coins
^^^^^

Coins are an optional currency per party that tournaments can charge
for the registration. They are meant to limit how many tournaments an
attendee enters, for example so that nobody blocks places in five
tournaments that run at the same time. Coins have nothing to do with
money.

.. figure:: admin_coins.png
   :alt: The coin settings of a party with the starting balance per
         ticket

   The coin settings of a party

Under :guilabel:`Coins`:

- :guilabel:`Coins enabled` turns coins on for the party.
- :guilabel:`Starting balance per ticket` is the number of coins an
  attendee gets for their ticket.
- For every ticket category, a different number can be set. A category
  with 0 keeps its holders out of tournaments that cost coins, for
  example visitor tickets.
- :guilabel:`Name (singular)` and :guilabel:`Name (plural)` give the
  coins a name of their own, for example "token" and "tokens". Players
  and admins then see this name instead of "coin" and "coins", in every
  language. Leave both empty to use the default name.
- Further down, the balance of a single user can be corrected,
  optionally with a reason.

A user's balance is the value of their ticket, plus corrections, minus
the coins currently spent on registrations. Only a ticket the user
uses themselves counts, and several tickets do not add up: the one
with the highest value counts.

What a tournament costs is set per tournament; see the next section.


Creating a Tournament
---------------------

:guilabel:`Create tournament` on the list of tournaments starts a
wizard with four steps. Nothing is saved before the last step.

.. figure:: admin_wizard_format.png
   :alt: The first step of the wizard with category, mode,
         registration mode, participant limit, coin cost and admins

   Step 1 of the wizard

Step 1: Format
^^^^^^^^^^^^^^

:guilabel:`Category`
    One of the party's categories.

:guilabel:`Mode`
    *Duel*: two participants per match. *Free for all (FFA)*: more
    than two participants per match. The mode decides which
    :doc:`formats <formats>` the stages can have.

:guilabel:`Registration mode`
    *Solo*: every attendee registers alone. *Teams (managed by
    captain)* and *Pre-formed teams only*: attendees register as
    teams. *Mixed*: both solo players and teams can register.

:guilabel:`Team size`
    The number of players a team needs, from 1 to 20. For solo
    registration it is fixed to 1.

:guilabel:`Substitute`
    How many additional members a team may have, from 0 to 20. A team
    is complete with *team size* members and can grow to *team size +
    substitutes*.

:guilabel:`Participant limit (teams/players)`
    The maximum number of participants (players for solo
    registration, teams otherwise): none, or one of 8, 16, 32, 64,
    128, 256, 512 and 1024. When the limit is reached, nobody else
    can register.

:guilabel:`Coin cost`
    The number of coins the registration costs. 0 means it is free.
    Only relevant if coins are enabled for the party.

:guilabel:`Refund`
    Until when a participant who withdraws gets the coins back: until
    the end of the tournament, or only until the first round of the
    first stage has been played.

:guilabel:`Who pays?`
    For team tournaments: only the captain, or every member of the
    team.

:guilabel:`Admins`
    The organizers who are responsible for the tournament. They are
    named on the tournament's page on the site, so that players know
    whom to turn to. Only users with the permission
    ``tournament.admin`` can be selected. They act as referees of the
    tournament (see :ref:`tournament-referees`).

Step 2: Basic data
^^^^^^^^^^^^^^^^^^

:guilabel:`Title`
    The name of the tournament, up to 120 characters.

:guilabel:`Slug`
    The part of the tournament's address on the site
    (``/tournaments/<slug>``): lowercase letters, digits and hyphens,
    up to 60 characters, unique within the party. It is suggested
    from the title and **cannot be changed later**.

:guilabel:`Subtitle`, :guilabel:`Game`
    Optional texts that are shown with the tournament.

:guilabel:`Tournament logo`
    Optional, one of the uploaded tournament logos.

:guilabel:`Sponsored`, :guilabel:`Sponsor logo`
    Marks the tournament as sponsored and selects the sponsor logo,
    which is then required.

:guilabel:`Rule template`
    Optional, one of the party's rule texts.

Step 3: Times
^^^^^^^^^^^^^

All times are optional.

:guilabel:`Start`
    When the tournament starts. The start of the party is suggested.
    The timetable of the matches is calculated from it.

:guilabel:`Visible on the website`
    Whether the tournament is shown on the site. A tournament that is
    not visible cannot be opened there at all, also not with its
    address.

:guilabel:`Registration open`
    Whether attendees can register (while the tournament is a draft).

:guilabel:`Registration deadline`
    New registrations are possible until this time.

:guilabel:`Check-in starts`, :guilabel:`Check-in ends`
    The check-in window. A tournament has a check-in only if both
    times are set; see `Check-In`_ below.

:guilabel:`Roster lock`
    From this time on, players can no longer change team line-ups:
    nobody can create or join a team, captains can no longer add or
    remove members, make another member captain or generate a new
    invite code, and members can no longer leave their team. The
    captain can still withdraw the whole team, and the team name, the
    picture, the ready state and the check-in stay unaffected. Solo
    registrations only depend on the registration deadline. Admins
    can still create teams, add and remove members and set the captain
    while the tournament is a draft; the :guilabel:`Participants` tab
    then shows since when the rosters are locked. Without a roster
    lock, line-ups can be changed until the tournament goes live.

If set, the times must be in this order: registration deadline, roster
lock, start. The registration deadline must not be after the start also
without a roster lock.

Step 4: Review
^^^^^^^^^^^^^^

The last step lists all entries. :guilabel:`Create tournament` saves
the tournament as a draft and opens its page.

Changing a Tournament
^^^^^^^^^^^^^^^^^^^^^

:guilabel:`Edit` on the tournament's page changes these settings
later, with two restrictions besides the slug:

- The mode can only be changed while the tournament is a draft, and
  changing it deletes the stages that exist.
- The registration mode can only be changed while the tournament is a
  draft and has no active participants.


The Tournament's Page
---------------------

.. figure:: admin_overview.png
   :alt: The overview tab of a tournament in the admin application
         with status, the buttons to change it and the settings

   The page of a tournament that is live

The page of a tournament has five tabs:

:guilabel:`Overview`
    The settings, the buttons that change the status, the
    :guilabel:`Next step` hint and the results reported so far.

:guilabel:`Participants`
    The players or teams, their status and check-in; see
    `Participants`_.

:guilabel:`Stages`
    The stages with their brackets. A stage can be generated, and a
    generated one reset, which deletes its matches and results; see
    :doc:`formats`.

:guilabel:`Matches`
    All matches with filters; see `Matches and Results`_.

:guilabel:`Prizes`
    The prizes; see `Prizes`_.


Participants
------------

.. figure:: admin_participants.png
   :alt: The participants tab of a team tournament with four teams,
         their status and check-in state

   The teams of a tournament that is still a draft

Attendees register themselves on the site (see :doc:`playing`). On the
:guilabel:`Participants` tab, admins see who has registered and can
step in.

Adding participants
    While the tournament is a draft, admins can add a player (for
    solo and mixed registration) or create a team with its captain
    (for all registration modes but solo) by entering the users' names.
    The same rules as for a registration on the site apply: the user
    needs a ticket for the party, must not be registered for the
    tournament already, the participant limit must not be exceeded,
    and coins are charged. Admins can add participants even if the
    registration is closed or its deadline has passed.

Editing a participant
    :guilabel:`Edit` opens the participant's page. For a team, members
    can be added and removed and another member can be made captain,
    while the tournament is a draft. The captain cannot be removed.

Status
    A participant is *Forming* (a team that is not ready yet),
    *Ready*, *Checked in*, *Locked*, *Withdrawn* or *Eliminated*.
    Admins can set the status to forming, ready or locked.

Disqualifying
    :guilabel:`Disqualify` takes a participant out of the tournament,
    with a reason and a comment. The participant's open matches are
    handed to the admins for review, and coins are **not** refunded.

Removing
    :guilabel:`Remove participant` takes a participant out as well,
    with a comment, but cancels the registration and refunds the coins
    as far as the tournament's refund rule allows.

Participants who left the tournament are listed under
:guilabel:`Deregistered` below the table.


Check-In
--------

A check-in makes sure that only participants who are actually present
end up in the bracket. A tournament has a check-in if both
:guilabel:`Check-in starts` and :guilabel:`Check-in ends` are set.

- During the window, solo players and team captains check in on the
  tournament's page on the site.
- Matches cannot be generated before the window has ended.
- When matches are generated, only participants who checked in are
  placed in them. Everybody else is marked as *Missed*.

On the :guilabel:`Participants` tab, admins can check a participant in
(or revoke the check-in) while the tournament is live, also outside
the window. That is how a team that was a minute late still gets in,
as long as the matches have not been generated.

A tournament without a check-in places every participant that is ready
in the matches.


Matches and Results
-------------------

Matches come into being by generating a stage, which is described in
:doc:`formats`. From then on, the :guilabel:`Matches` tab is the place
to keep an eye on.

.. figure:: admin_matches.png
   :alt: The matches tab with the box "Needs attention", filters and
         the list of matches with their states

   The matches of a tournament. Matches that need an admin are listed
   at the top.

A match is in one of these states:

.. list-table::
   :header-rows: 1
   :widths: 28 72

   * - State
     - Meaning
   * - Waiting for opponent
     - Not all participants of the match are known or ready yet, or
       the tournament is still a draft.
   * - Ready to play
     - The match can be played, and its result can be reported.
   * - Awaiting confirmation
     - One side has reported a result; the other has not confirmed it
       yet.
   * - Admin review
     - An admin has to decide: the two sides reported different
       results, the result was not confirmed in time, or a participant
       of the match was disqualified.
   * - Disputed
     - An admin has opened a dispute for the match.
   * - Completed
     - The result stands. The winner has moved on in the bracket.

The box :guilabel:`Needs attention` lists the matches that are waiting
for a confirmation, for an admin's review, or are disputed.

How results come in depends on the stage's result submission mode
(see :ref:`tournament-result-mode`). By default both sides have to
report the same result. If the second side does not answer within 15
minutes, the match goes to *Admin review*, provided the :ref:`timers
<Run Tournament Timers>` are running.

.. figure:: admin_match.png
   :alt: The page of a single match in the admin application with the
         forms to submit a result, delete it or set a walkover win

   The page of a match in the admin application

:guilabel:`Edit` opens the page of a match. There, admins can:

Submit a result
    Enter the points of both sides. The side with more points wins; a
    draw is not possible. A result entered by an admin stands
    immediately, without a confirmation by the players. It can be
    entered as soon as the match is ready to play, also while the
    match awaits confirmation, is under admin review or is disputed.
    To correct a result that already exists, a comment is required. In
    free-for-all matches, admins enter the placement and
    the kills of every participant instead (in FlatOut 2 stages: the
    total points of every participant).

Set a walkover win
    Declare one side of a duel match the winner without a played
    result, with a comment. Not available in free-for-all matches, and
    not once the match is completed.

Delete a result
    Take a result back, for example one that was entered by mistake.
    Results that followed automatically (byes) are removed with it; a
    reported result in a following match has to be deleted first. In
    Swiss stages, results cannot be deleted; correct them instead, or
    reset the whole stage.

Reschedule
    Move the match to another time, with a comment. A completed match
    cannot be moved.

Open a dispute
    Mark the match as disputed, with a reason (*Result conflict*,
    *Rules issue*, *Technical problem*, *No-show*, *Administrative
    dispute* or *Other*) and a comment. That is possible for a match
    that is ready to play, awaits confirmation or is under admin
    review. Disputes are opened by admins only; players who disagree
    with a result report their own result or write in the match chat.

Change who plays
    Assign a participant to a slot of the match by hand. This is only
    possible while the tournament is a draft and the match has no
    result, and only for slots that are not filled from an earlier
    match.

Once a match that follows has a result, the winner of the earlier
match can no longer be changed. Delete the later result first.


Prizes
------

On the :guilabel:`Prizes` tab, a prize can be entered for every place:
the place (from 1) and a description in Markdown or HTML. Each place
can have one prize.

The prizes are shown on the tournament's page on the site. The
:doc:`API <reference>` returns them together with the standings.


Timetable
---------

:guilabel:`Timetable` in the navigation shows when which round of
which tournament is played, for the whole party or for one of its
days. It lists the tournaments that are visible on the site, and has
the same content as the timetable attendees see.

The times come from the stages: a tournament's start, the duration of
a match and the break between rounds, or times set by hand when a
stage is generated (see :ref:`tournament-scheduling`). Matches that
have no time are listed separately.
