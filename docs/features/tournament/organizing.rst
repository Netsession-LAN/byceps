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
         grouped by status, each with the step it is at

   The tournaments of a party, grouped by status


The words used here are those of other tournament platforms:

*Stage*
    A part of the tournament with its own format, for example a
    preliminary round of groups and a main stage with a bracket.

*Structure*
    The stages of a tournament and how many advance from one into the
    next. A *template* creates a whole structure at once.

*Seeding*
    The order of the participants a stage is drawn from.

*Draw*
    Generating the pairings of a stage from its seeding.

*Dispute*
    A participant's objection to a reported result.

*Walkover win*
    A win without a match.

*Final standings*
    The ranking at the end of the tournament.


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
       stages can be created, changed and deleted. Matches can be
       rescheduled and their chat used, but nobody can report or enter
       a result, set a walkover win or open a dispute yet.
   * - Running
     - The tournament has started (stored as ``live``). The
       registration is closed. Matches
       can be played and results reported. Stages can no longer be
       added or deleted; a stage can still be changed as long as
       nothing has been drawn in it.
   * - Completed
     - The tournament is over. Players can no longer report results,
       and stages can no longer be generated. Admins can still correct
       a result on the page of the match and keep the prizes; the
       settings, the participants, the teams and the stages can no
       longer be changed.
   * - Canceled
     - The tournament was called off. It can only be looked at and
       deleted. Its matches stay as they were; the timers leave them
       alone.

What is refused in a state is refused with the reason of the state
first (for example "Completed or canceled tournaments cannot be
changed."), and the forms of such actions redirect with that notice.
Steps that change the state, the stages, the field, the line-up of a
team or the referees lock the tournament: two people doing them at the
same time – admins, captains or players on the site – do them one after
the other, and the second one is refused if the first one has made it
impossible. Every action on a match (a report, an answer, an admin
result, a walkover win, a dispute, a new time, a host, a deletion of
the result) locks that match, so two of them on the same match happen
one after the other, too, and actions on different matches do not
wait for each other. The same holds for changing or deleting the same
prize or logo and for creating and moving categories. If two admins create a category, a rule
template or a tournament with the same title or slug at the same time,
or a prize for the same place, the second one gets the notice it would
get one after the other.

The head of every page of a tournament shows where it stands, in five
steps. They are derived from the state, whether the tournament is
visible on the site, whether its registration is open and its check-in
window; nothing of it is stored:

.. list-table::
   :header-rows: 1
   :widths: 18 82

   * - Step
     - When
   * - Draft
     - A draft that is not visible on the site, or whose registration
       is closed. Nobody can register. A tournament that is not visible
       stays a draft even while its check-in window is open.
   * - Registration
     - A draft that is visible and whose registration is open. A passed
       registration deadline does not end this step; only the start
       does.
   * - Check-in
     - The check-in window is open, before or after the start. Without
       a check-in, the step is dimmed.
   * - Match play
     - The tournament is running.
   * - Completed
     - The tournament is completed.

A canceled tournament shows its state instead. The list of tournaments
shows the step, too.

The :guilabel:`Overview` tab offers exactly one :guilabel:`Next step`
for the step the tournament is at, as a button – or names the reason
why it is not possible now, instead of a button. The actions that are
rarely needed and the ones that cannot be undone are in the
:guilabel:`Danger zone` at the bottom of that tab (see `The Tournament
Day`_):

.. list-table::
   :header-rows: 1
   :widths: 22 18 60

   * - Button
     - Change
     - Conditions and effects
   * - :guilabel:`Publish and open registration`
     - Draft → Registration
     - Shows the tournament on the site and opens its registration
       (the same as the two checkboxes of the tournament form).
   * - :guilabel:`Unpublish` (danger zone)
     - Registration → Draft
     - Hides the tournament and closes its registration. Registrations
       are kept. Only before the start.
   * - :guilabel:`Close registration and start tournament`
     - Draft → Running
     - Offered in the steps Registration and Check-in, once there is at
       least one stage and there are at least two participants that are
       ready; teams that count as ready must have a valid size.
       Otherwise the next step names what is missing. Matches that
       were generated before become playable. Teams that are not ready
       are withdrawn and refunded like a deregistration; the
       confirmation names them, together with the warnings of the box
       :guilabel:`Please check`.
   * - :guilabel:`Undo start` (danger zone)
     - Running → Draft
     - Only possible as long as no result has been reported.
   * - :guilabel:`Complete tournament`
     - Running → Completed
     - Offered once every match that has a participant is completed: a
       match that waits for a confirmation, for the admins or for its
       opponent counts as open, too. Until then, the next step says how
       many matches are open. If no match has a participant, nothing
       has been played; cancel the tournament instead.
   * - :guilabel:`Cancel tournament` (danger zone)
     - Draft or Running → Canceled
     - All coins paid for the registration are refunded. This cannot
       be undone.
   * - :guilabel:`Delete` (danger zone)
     - (Draft or Canceled)
     - Deletes the tournament with its stages, participants, matches
       and results for good. A running tournament has to be canceled
       first.

.. important:: :guilabel:`Close registration and start tournament`
   closes the registration. Wait until everybody who wants to play has
   registered, and until the teams are complete.

The usual course of a tournament at a party:

#. Create the tournament.
#. Add the stages (see :doc:`formats`).
#. Click :guilabel:`Publish and open registration`, if the tournament
   is not visible yet; attendees register.
#. When the registration is over, click :guilabel:`Close registration
   and start tournament`.
#. If the tournament has a check-in, wait for it to end, or end it
   early with :guilabel:`End check-in now`.
#. Draw the first stage.
#. The matches are played; results come in.
#. Draw the following stages when the time has come, if there are
   any.
#. Click :guilabel:`Complete tournament`.

In match play, the next step is, in this order: the matches that need
a decision, a stage that can be drawn now, the matches that are still
open, and :guilabel:`Complete tournament` once all have been played.
Below the next step, the number of open matches is the same number
that completing the tournament counts: the matches that have a
participant and are not decided yet. A match nobody has reached yet, such as a final without
participants, is not counted.

While the tournament is a draft or running, the box :guilabel:`Please
check` on the :guilabel:`Overview` tab warns about a setup that will
not work with the participants who are ready now, as long as the
affected stage has no matches: check-in times that do not fit, more
ready participants than the main stage takes without a preliminary
round, a preliminary round that cannot be generated with this number,
a stage that takes more qualifiers than there are participants, and a
FlatOut 2 main stage after another type of preliminary round (which is
not generated automatically). A stage without matches can still be
edited in a running tournament, for example to change the type of a
preliminary round.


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

:guilabel:`Create tournament` on the list of tournaments opens a single
page with only what a tournament needs to begin with. Everything else
is preset and can be changed afterwards on the :guilabel:`Settings`
tab.

.. figure:: admin_create.png
   :alt: The page to create a tournament with the sections basic data,
         participants and format

   Creating a tournament

:guilabel:`Title`, :guilabel:`Game`
    The name of the tournament (up to 120 characters) and, optionally,
    the game.

:guilabel:`Category`
    One of the party's categories. The category of the tournament
    created last is preselected.

:guilabel:`Start`
    When the tournament starts. The start of the party is preselected.
    The timetable of the matches is calculated from it.

:guilabel:`Participants`
    *Solo*: every attendee registers alone. *Teams*: attendees
    register as teams; a captain creates the team and the other players
    join with its invite code. For teams, :guilabel:`Team size` sets
    the number of players a team needs (1 to 20).

:guilabel:`Places`
    The maximum number of participants (players for solo registration,
    teams otherwise). Empty means no limit. When the limit is reached,
    nobody else can register.

:guilabel:`Format`
    A template for the structure, grouped by mode – *Duel*: two
    participants per match; *Free for all (FFA)*: more than two
    participants per match. The template sets the mode of the
    tournament and creates its stages with default values; they can be
    adjusted afterwards on the :guilabel:`Structure` tab (see
    `Structure`_ and :ref:`tournament-templates`). If a template needs
    more than the page asks for (for example the points per place of
    the FFA point rounds), the tournament is created without stages and
    its :guilabel:`Structure` tab opens with the template chosen.

:guilabel:`Advanced` › :guilabel:`Slug`
    The part of the tournament's address on the site
    (``/tournaments/<slug>``): lowercase letters, digits and hyphens,
    up to 60 characters, unique within the party. Left empty, it is
    made from the title; if that is taken, ``-2``, ``-3`` … is
    appended. The slug **cannot be changed later**.

A new tournament is a draft: it is not visible on the site and its
registration is closed. :guilabel:`Create tournament` saves it and
opens its page.

:guilabel:`Copy an existing tournament`, at the top of the same page,
creates a tournament from one of the party's tournaments instead. The
copy takes over the settings and the structure: the stages with their
settings and the links between them. It does not take over the
participants, matches, results, round dates, prizes or the settings of
extensions (for example sub-fields or ticket assignments). If the
original has already been drawn, the copy has its structure from
before the drawing: groups that the drawing created from a
preliminary round are left out, and the main stage takes the best of
the preliminary round again, and the preliminary round has its name
from before the drawing. The rounds and races of a FlatOut 2 stage are
taken over; who plays in which match and who hosts it are set again in
the copy. The copy is titled
"<title> (copy)", is a draft like every new tournament and opens on
its page.

Changing the Settings
^^^^^^^^^^^^^^^^^^^^^

The :guilabel:`Settings` tab of a tournament shows the settings in
sections, each with a form and a button of its own. Saving a section
changes only its own fields; a section with an error is shown again
with the error, and nothing is saved.

.. figure:: admin_settings.png
   :alt: The settings tab of a team tournament with the sections
         general, registration, check-in and coins

   The settings of a team tournament

:guilabel:`General`
    Title, subtitle, game, category, tournament logo (one of the
    uploaded tournament logos), rule template (one of the party's rule
    texts) and start.

:guilabel:`Registration`
    Solo or teams, team size, places and the registration deadline: new
    registrations are possible until this time. The registration mode
    can only be changed while the tournament is a draft and has no
    active participants.

:guilabel:`Check-in`
    :guilabel:`Use check-in` and the check-in window. A tournament has a
    check-in only if both times are set; see `Check-In`_ below. The
    check-in must end after it starts, and must not end after the start
    of the tournament. Switching the check-in off removes both times.

:guilabel:`Coins`
    Only shown if coins are enabled for the party.
    :guilabel:`Coin cost` is the number of coins the registration
    costs; 0 means it is free. Under :guilabel:`Advanced`:

    - :guilabel:`Refund`: whether a participant who leaves after the
      start, without having played an own match, gets the coins back:
      *until the tournament starts* (no) or *until the first own match*
      (yes). The rest is fixed: whoever leaves before the start gets the
      coins back, and so does everybody when the tournament is
      canceled; a disqualification and leaving after an own match never
      refund. A participant who missed the check-in is refunded by this
      rule when the matches are generated.
    - :guilabel:`Who pays?`: for team tournaments, only the captain or
      every member of the team.

:guilabel:`Advanced`
    The slug (shown only), the mode, and for team tournaments the
    number of substitutes (how many additional members a team may
    have: a team is complete with *team size* members and can grow to
    *team size + substitutes*) and the roster lock. Further:
    :guilabel:`Sponsored` with the sponsor logo, which is then
    required; the :guilabel:`Admins`, the organizers responsible for
    the tournament, who are named on its page on the site and act as
    its referees (see :ref:`tournament-referees`; only users with the
    permission ``tournament.admin`` can be selected);
    :guilabel:`Visible on the website` (a tournament that is not
    visible cannot be opened there at all, also not with its address);
    and :guilabel:`Registration open`. Registration is only possible
    while the tournament is a draft; outside of it, the section shows
    the registration as closed instead of the checkbox, and the site
    shows "registration open" only if one can register right now.

    The mode can only be changed while the tournament is a draft, and
    changing it deletes the stages that exist (the page asks before).

:guilabel:`Roster lock`
    From this time on, players can no longer change team line-ups:
    nobody can create or join a team, captains can no longer add or
    remove members, make another member captain or generate a new
    invite code, and members can no longer leave their team. Until
    then, a player can join an existing team also after the
    registration deadline; creating a new team needs the deadline. The
    captain can still withdraw the whole team, and the team name, the
    picture, the ready state and the check-in stay unaffected. Solo
    registrations only depend on the registration deadline. Admins
    can still create teams, add and remove members and set the captain
    while the tournament is a draft; the :guilabel:`Participants` tab
    then shows since when the rosters are locked. Without a roster
    lock, line-ups can be changed until the tournament starts.

If set, the times must be in this order: registration deadline, roster
lock, start; this is also checked across the sections. The
registration deadline must not be after the start also without a
roster lock.

The settings can be changed until the tournament is completed or
canceled. Users with the permission ``tournament.view`` only, and
assigned admins without ``tournament.manage``, see the same values on
the tab, without forms.


The Tournament's Page
---------------------

.. figure:: admin_overview.png
   :alt: The overview tab of a draft tournament in the admin
         application with the steps in its head, the next step and the
         setup checklist

   The page of a tournament before the start

The page of a tournament has seven tabs:

:guilabel:`Overview`
    The :guilabel:`Next step` with its button, before the start the
    setup checklist (see below), the work list of the day, the matches
    that need the admins, the results reported so far and the danger
    zone; see `The Tournament Day`_.

:guilabel:`Settings`
    The settings of the tournament in sections; see
    `Changing the Settings`_.

:guilabel:`Structure`
    The stages as a chain, read forwards, or the choice of a template
    while there are none; see `Structure`_.

:guilabel:`Participants`
    The players or teams, their status and check-in; see
    `Participants`_.

:guilabel:`Seeding`
    The seeding of a stage, its drawing and, once drawn, its bracket;
    see `Seeding`_.

:guilabel:`Matches`
    All matches as a work list, those that need the admins first; see
    `The Tournament Day`_ and `Matches and Results`_.

:guilabel:`Final standings and prizes`
    The standings, the prizes and a link to the ranking on the site;
    see `Final Standings and Prizes`_.

Until the tournament starts, the :guilabel:`Overview` shows the
checklist :guilabel:`Setup`: basic data, structure (at least one
stage), rules (a rule template), check-in (both times) and prizes, each
marked *done* or *open* with a link to where it is changed, followed by
all times and the number of participants against the places. The
checklist only shows; it locks nothing.


Structure
---------

.. figure:: admin_stages.png
   :alt: The structure tab of a tournament with a preliminary round of
         groups and a main stage as a chain of two cards

   The :guilabel:`Structure` tab of a tournament with groups before
   a single elimination

While a tournament has no stages, the :guilabel:`Structure` tab offers
the templates (see :ref:`tournament-templates`). A template asks only
for what it needs, for example the size of the main stage;
:guilabel:`Create structure` creates the stages. In a draft, the
templates of the other mode are offered, too; choosing one changes
the mode of the tournament.

With stages, the tab shows them as a chain of cards, read forwards
(downwards on a small screen). Each card names the type, the size and
the facts that matter, and the actions :guilabel:`Edit`,
:guilabel:`Generate seeding / matches`, :guilabel:`Reset` and :guilabel:`Delete`
where they are possible. Between two stages, the card of the earlier
one says how many advance; where the number can be changed, it is a
field of its own (empty means *automatic*: as many as the next stage
holds). A stage that is connected to no other stage is marked.

:guilabel:`Change template` removes all stages of a draft whose
participants have not been drawn yet and offers the templates again.
Once a stage has been drawn, its type and size are fixed; to draw it
again after results have been reported, it is reset here.

:guilabel:`Advanced` › :guilabel:`Add stage by hand` opens the form of
a single stage. Its section :guilabel:`Standard` has the name, the type,
the size and what the type needs; everything else (rounds, points,
times, deadlines, the participant source) is under
:guilabel:`Advanced`. Only the pairs of stage types that the system
supports can follow each other (see :ref:`tournament-stage-pairs`).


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
    solo registration) or create a team with its captain
    (for all registration modes but solo) by entering the users' names;
    the field suggests the names of the party's ticket holders. When
    nothing can be added – the tournament is no longer a draft, or it
    is full – the tab says why instead of showing the form.
    The same rules as for a registration on the site apply: the user
    needs a ticket for the party, must not be registered for the
    tournament already, the participant limit must not be exceeded,
    and coins are charged. A refusal names the user. Admins can add
    participants even if the registration is closed or its deadline
    has passed.

Editing a participant
    :guilabel:`Edit` opens the participant's page. For a team, members
    can be added and removed and another member can be made captain,
    while the tournament is a draft. The captain cannot be removed.

Status
    A participant is *Forming* (a team that is not ready yet),
    *Ready*, *Checked in*, *Locked*, *Withdrawn* or *Eliminated*.
    On the page of a team, admins can set the status to forming, ready
    or locked; a solo player has no such status to set. A locked team
    is frozen for its players: nobody can join, leave or withdraw it,
    change its ready state or generate a new invite code until an
    admin changes the status again.

Seed
    While the tournament is a draft or running, the page of a participant
    takes its seed (1 is the strongest). The seed decides the place in
    the drawing of a stage that is seeded.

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


Waiting List
------------

A tournament with a participant limit can take registrations beyond
it on a waiting list. :guilabel:`Waiting list` in the section
:guilabel:`Registration` of the :guilabel:`Settings` tab switches it on
and off; it is off for a new tournament. It can be switched only while
the tournament is a draft, and off only while nobody is waiting. A
tournament with divisions or with participants from tickets has no
waiting list.

With the waiting list switched on:

- Once the tournament is full, a player or team that registers goes on
  the waiting list instead of being refused. They pay their coins like
  every other participant.
- Those waiting are not part of the field: they do not count against
  the limit and are not seeded or drawn. The :guilabel:`Participants`
  tab lists them separately, in the order they came in.
- When a participant leaves before the field is drawn – unregisters,
  is removed or disqualified, or is a team that is not ready at the
  start – the oldest one waiting moves up into the free place.
- When the check-in ends, a participant who has not checked in leaves
  a free place, and those waiting who have checked in themselves move
  up, in their order. The same happens right before the field is
  drawn.
- :guilabel:`Let them move up` fills the free places now, for example
  after the limit has been raised.
- Once the field has been drawn, nobody moves up any more. Whoever is
  still waiting leaves the tournament and gets the coins back, whatever
  the refund rule of the tournament says. Whoever leaves the waiting
  list before gets them back as well.

A participant who moves up is told the same way as after a
registration. Admins who add a participant still stop at the limit.

If a part of the tournament system that tells participants (such as the
notifications) is installed, the switch :guilabel:`Notify those left
without a place at the draw` appears next to the waiting list. It is
off by default and can be changed together with the waiting list, while
the tournament is a draft. Switched on, whoever is still waiting when
the field is drawn is told that no place has become free.


Seeding
-------

.. figure:: admin_seeding.png
   :alt: The seeding tab with the choice of the stage, the facts of
         the drawing and the seeding table

   The :guilabel:`Seeding` tab of a preliminary round that has not
   been drawn yet

The :guilabel:`Seeding` tab shows one stage at a time; the stage to be
drawn next is preselected, another one is chosen in
:guilabel:`Stage` › :guilabel:`Show`. A tag says whether the stage has
been drawn.

If the stage can be drawn, the tab shows how many participants,
matches and rounds the drawing will make, the seeding table and
:guilabel:`Draw`. Seeds can be set by hand; the rest is seeded
automatically (see :ref:`tournament-seeding`). The start of each round
can be set under :guilabel:`Advanced: start time per round`. A stage
that has been drawn without results can be drawn again under
:guilabel:`Advanced: draw again`; this replaces its pairings.

If it cannot be drawn now, the tab names the reason instead, for
example too few participants or an earlier stage that is not completed
yet. While the check-in that holds the drawing up is open, it offers
:guilabel:`End check-in now`. A main stage whose seeds follow the
ranking of its preliminary round shows that ranking order and cannot be
seeded by hand.

Once drawn, the tab shows the bracket or the groups of the stage.


Check-In
--------

A check-in makes sure that only participants who are actually present
end up in the bracket. A tournament has a check-in if both
:guilabel:`Check-in starts` and :guilabel:`Check-in ends` are set.

- During the window, solo players and team captains check in on the
  tournament's page on the site.
- Matches cannot be generated before the window has ended.
- After the window, a participant who has not checked in is shown as
  *not checked in*.
- When matches are generated, only participants who checked in are
  placed in them. Everybody else is marked as *Missed*.

The same rule applies to players and admins, with these differences
for the admins on the :guilabel:`Participants` tab:

- While the tournament is running, admins can check a participant in (or
  revoke the check-in) also before and after the window. That is how a
  team that was a minute late still gets in.
- While it is a draft, admins can check in only while the window is
  open.
- Nobody checks a participant in once the matches of its stage have
  been drawn, a participant that has left the tournament, or anybody
  once the tournament is over.

Where the check-in is not possible, the tab names the reason in the
row instead of the button; a reason that holds for every participant
(for example once the matches have been drawn) is named once, next to
the number of checked-in participants. A check-in that the player and an admin
make at the same time counts once and is logged once.

The tab and the overview show how many have checked in and until when
the window is open. :guilabel:`End check-in now` ends an open window at
once, for example when everybody is there; the matches can be drawn
right after.

A tournament without a check-in places every participant that is ready
in the matches.


The Tournament Day
------------------

.. figure:: admin_worklist.png
   :alt: The work list on the overview of a running tournament: the
         check-in, the stages and the matches that need the admins

   The work list of a tournament that is running

On the day, the :guilabel:`Overview` tab is a work list. Each row is a
part of the day with how far it is and the action for it:

- :guilabel:`Check-in`: how many have checked in, when the window opens
  or ends, and :guilabel:`End check-in now` while it is open.
- One row per stage: drawn or not, how many of its matches are
  completed, and :guilabel:`Draw` while it has not been drawn; it opens the
  :guilabel:`Seeding` tab of the stage.
- :guilabel:`Needs you`: how many matches the admins have to decide,
  with a link to them.

An action that is not possible now names its reason as text in the
row (for example "The check-in is still running. Matches can only be
generated after the check-in has ended."), instead of a disabled
button. The same holds for the :guilabel:`Seeding` tab (see
`Seeding`_). Extensions can add rows of their own to
the work list (see :doc:`reference`).

.. figure:: admin_matches_worklist.png
   :alt: The matches tab with the filter by situation, the matches that
         need the admins first and the form to decide a match in its
         row

   Matches that need the admins come first and are decided in the row

The :guilabel:`Matches` tab is a work list, too. The filter selects the
matches by situation – :guilabel:`Needs you`, :guilabel:`Ready to play`,
:guilabel:`Waits for the confirmation`, :guilabel:`Waits for
participants`, :guilabel:`Completed` – and by stage. The matches that
need the admins are listed first, with the reason. A match of two
sides is decided right in its row: :guilabel:`Result` (or
:guilabel:`Decide`) opens the score of both sides, a walkover win with
its comment and, for each open report of a participant,
:guilabel:`Accept the report of …`. The page of the match keeps the
history, the chat and the rarer actions. On a small screen, every
match becomes a card with its fields below each other, so the actions
are not cut off.

The :guilabel:`Danger zone` at the bottom of the :guilabel:`Overview`
tab holds what is rarely needed or cannot be undone:
:guilabel:`Unpublish` (before the start), :guilabel:`Undo start`
(after it), :guilabel:`Cancel tournament` and :guilabel:`Delete`, each
with a confirmation that names the consequences. A stage is reset on the
:guilabel:`Structure` tab.


Matches and Results
-------------------

Matches come into being by generating a stage, which is described in
:doc:`formats`. From then on, the :guilabel:`Matches` tab is the place
to keep an eye on.

.. figure:: admin_matches.png
   :alt: The matches tab with the filters, the box "Needs you" and the
         list of the other matches of the stage with their states

   The matches of a tournament. Matches that need an admin are listed
   at the top.

A match is in one of these states:

.. list-table::
   :header-rows: 1
   :widths: 28 72

   * - State
     - Meaning
   * - Waiting for participants / Waiting for opponent
     - Not all participants of the match are known or ready yet, or
       the tournament is still a draft. *Waiting for opponent* is
       shown when exactly one participant is known, *Waiting for
       participants* otherwise. The match page on the site also says
       when the tournament has not started yet, has been canceled, or
       the participants are not all ready.
   * - Ready to play
     - The match can be played, and its result can be reported.
   * - Awaiting confirmation
     - One side has reported a result; the other has not confirmed it
       yet.
   * - Admin review
     - An admin has to decide. The reason is shown with the match: the
       two sides reported different results, the opponent contested
       the report, the report was not confirmed in time, or a
       participant of the match has withdrawn or been disqualified.
   * - Disputed
     - An admin has opened a dispute for the match.
   * - Completed
     - The result stands. The winner has moved on in the bracket.

A state is kept until somebody acts on the match: a report waiting for
the confirmation, a review or a dispute is not undone because a
participant moves in or leaves elsewhere. A participant who withdraws
from a match that is open sends it to *Admin review*.

On the site, *Admin review* and *Disputed* are both shown as *Being
clarified*, together with the reason. The names of the admins who
decided something are not shown there; the history says "by the
tournament admins".

The box :guilabel:`Needs attention` lists the matches that are waiting
for a confirmation, for an admin's review, or are disputed. On the
:guilabel:`Overview` tab, :guilabel:`Needs you` lists the matches the
admins have to decide (in review, disputed, or past the deadline for
the confirmation), apart from the :guilabel:`Match results`, which
list only the results that count (of completed matches). If the
deadline for a confirmation has passed and the match has not gone to
review, the box :guilabel:`Please check` there says so: the
:ref:`timers <Run Tournament Timers>` do not seem to run. Such a match
is treated as one that needs the admins; until an admin decides, the
other side can still answer.

How results come in depends on the stage's result submission mode
(see :ref:`tournament-result-mode`). By default both sides have to
report the same result. If the second side does not answer within 15
minutes, the match goes to *Admin review*, provided the :ref:`timers
<Run Tournament Timers>` are running.

If the stage's option :guilabel:`Accept an unanswered report after the
deadline` is checked (it is not by default), the report stands instead:
the timer completes the match as reported, and the history says so.

.. figure:: admin_match.png
   :alt: The page of a single match in the admin application with the
         forms to submit a result, delete it or set a walkover win

   The page of a match in the admin application

:guilabel:`Edit` opens the page of a match. There, admins can:

Accept a report
    The box :guilabel:`Needs you` (or :guilabel:`Waits for the
    confirmation`) shows the reports of the participants that are
    still open, with a button for each. Accepting a report decides the
    match as that side has reported it; no comment is needed.

Submit a result
    Enter the points of both sides. The side with more points wins; a
    draw is not possible. A result entered by an admin stands
    immediately, without a confirmation by the players. It can be
    entered while the tournament is running, as soon as the match is
    ready to play, also while the match awaits confirmation, is under
    admin review or is disputed. To correct a result that already
    exists, a comment is required; in a completed tournament, results
    can still be corrected. In free-for-all matches, admins enter the
    placement and the kills of every participant instead (in FlatOut 2
    stages: the total points of every participant).

Set a walkover win
    Declare one side of a duel match the winner without a played
    result, with a comment. Not available in free-for-all matches, and
    not once the match is completed. If a match is under review
    because a participant has withdrawn, the box :guilabel:`Needs you`
    offers the walkover win for the other side with one click.

Delete a result
    Take a result back, for example one that was entered by mistake.
    Results that followed automatically (byes) are removed with it; a
    reported result in a following match has to be deleted first. In
    Swiss stages, results cannot be deleted; correct them instead, or
    reset the whole stage.

Reschedule
    Move the match to another time, with a comment. A completed match
    cannot be moved.

Choose the host
    In FlatOut 2 stages: the participant who hosts the race. Not once
    the race has a result.

Open a dispute
    Mark the match as disputed, with a reason (*Result conflict*,
    *Rules issue*, *Technical problem*, *No-show*, *Administrative
    dispute* or *Other*) and a comment. That is possible for a match
    that is ready to play, awaits confirmation or is under admin
    review, while the tournament is running; a match that is already
    disputed or whose participants are not known yet is refused with
    that reason. Disputes are opened by admins only; players who
    disagree with a reported result contest it on the match page.

    If the stage's option :guilabel:`Participants may contest a
    completed result` is checked (it is not by default), the side of a
    completed match that did not report the result (meant for the modes
    where the winner or the loser reports) can also contest it once,
    with a reason, on the match page. The match is then disputed; an
    admin decides it by entering the result (with a comment). That is
    not possible for a result both sides reported or confirmed, one the
    admins entered or one that followed automatically, nor once a
    following match (in a Swiss stage: a later round) has a result.

Change who plays
    Assign participants to the slots of the match by hand: one form
    lists every slot, :guilabel:`Save lineup` sets the slots whose
    participant was changed. This is only possible while the tournament
    is a draft and the match has no result, and only for slots that are
    not filled from an earlier match.

Once a match that follows has a result, the winner of the earlier
match can no longer be changed. Delete the later result first.


Final Standings and Prizes
--------------------------

The :guilabel:`Final standings and prizes` tab shows the standings as
a table: place, participant and the prize for that place, its text
formatted as on the site. Until the
tournament is completed, the standings are marked as provisional. The
ranking is the same as on the ranking page of the tournament on the
party's site, which the tab links.

On the same tab, a prize can be entered for every place:
the place (from 1) and a description in Markdown or HTML. Each place
can have one prize. Prizes can be changed until the tournament is
canceled, also after it has been completed.

The prizes are shown on the tournament's page on the site. The
:doc:`API <reference>` returns them together with the standings.


Timetable
---------

:guilabel:`Timetable` in the navigation shows when which round of
which tournament is played, for the whole party or for one of its
days. It lists the tournaments that are visible on the site, and has
the same content as the timetable attendees see. The days, and
"today", are the days in the time zone of the installation: a round at
00:30 belongs to the new day. Days with rounds outside of the party are
shown, too.

The times come from the stages: a tournament's start, the duration of
a match and the break between rounds, or times set by hand when a
stage is generated (see :ref:`tournament-scheduling`). Matches that
have no time are listed separately.
