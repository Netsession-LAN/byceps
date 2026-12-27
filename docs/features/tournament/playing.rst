Taking Part in a Tournament
===========================

This page describes the tournament system as the attendees of a party
see it on the party site. It is meant for organizers who want to know
what their players can and cannot do, and as a source for the help
texts they give to them.


The Pages
---------

The tournament pages start at ``/tournaments/``. Everybody can read
them, also without being logged in; only the messages of the match
chats require a login (see :ref:`tournament-visibility`). Only
tournaments that are marked as visible on the website appear.

.. figure:: site_index.png
   :alt: The list of tournaments on a party site, grouped by category,
         with participants, coin cost and status
   :width: 640px

   The tournaments of a party

:guilabel:`Tournaments`
    All tournaments of the party, grouped by category, with the number
    of participants, the coin cost (if coins are used) and the status:
    *Registration open*, *Registration closed*, *Live*, *Finished* or
    *Canceled*.

:guilabel:`Timetable`
    Which round of which tournament is played when, for the whole
    party or a single day.

:guilabel:`Open matches`
    The matches of all running tournaments that can be played now or
    are waiting for a confirmation or a decision. A logged-in player's
    own matches are marked.

.. figure:: site_timetable.png
   :alt: The timetable of a party day with the rounds of two
         tournaments, their times and the number of matches
   :width: 640px

   The timetable

Each tournament has these tabs:

:guilabel:`Information`
    Mode, start, status, team size, cost, the responsible admins, the
    prizes and the registered players or teams. A logged-in
    participant also sees their own participation, the check-in and
    their matches here, and this is where the buttons to register are.

:guilabel:`Rules`
    The rule text, if the tournament has one.

:guilabel:`Preliminary rounds`
    The preliminary round that was created with a template, if
    one will be played (participants who can still check in count):
    before the draw its plan, then its groups, Swiss rounds or
    free-for-all rounds.

:guilabel:`Bracket`
    The bracket, group tables or rounds of the stages. Not shown for
    tournaments that only consist of *FFA Simple* stages. A tournament
    of several single or double elimination stages added by hand (for
    example one bracket per part of the field and a main bracket of
    their qualifiers) shows one stage per tab. The tab of the first
    stage that is being played comes first; once all are played, the
    last one.

:guilabel:`Match overview`
    All matches, round by round; for several elimination stages added
    by hand, one stage per tab, like the bracket.

:guilabel:`Ranking`
    The ranking: provisional while matches are still to be played,
    final when all of them are completed.

.. figure:: site_groups.png
   :alt: A group stage on the site with the matches of two groups and
         a standings table next to each group
   :width: 640px

   A stage with round robin groups: matches and standings per group


Registering
-----------

To register for a tournament, an attendee needs:

- a user account and to be logged in
- **a ticket for the party** that is assigned to them as its user
- enough coins, if the tournament costs coins

and the tournament must

- be open for registration: the organizers have not started it yet,
  the registration is open and its deadline has not passed
- have a free place, if it has a participant limit

Nobody can be registered for the same tournament twice, for example
alone and in a team, or in two teams.

Once the registration is over – the deadline has passed, or the
tournament has started – a logged-in attendee who is not registered
reads "Registration is closed." on the :guilabel:`Information` tab
instead of a button.

Alone
^^^^^

In tournaments with solo registration, :guilabel:`Register` on the
:guilabel:`Information` tab registers the player. That is all; a solo
player is ready right away.

As a team
^^^^^^^^^

In tournaments with team registration, :guilabel:`Register team /
invite code` leads to a page with two options. The page opens only for
someone who could take one of them: without a ticket for the party, or
when already registered, it leads back to the participants with the
reason.

.. figure:: site_team_create.png
   :alt: The page with the two forms "Create team" and "Enter invite
         code"
   :width: 640px

   Creating a team or joining one

:guilabel:`Create team`
    The player enters a team name, becomes the captain of the new
    team, and the team is registered for the tournament. The team gets
    an invite code.

:guilabel:`Enter invite code`
    A player who got the invite code from a captain enters it and
    joins that team, as long as it is not full.

Every member needs a ticket for the party. If the tournament costs
coins, the captain pays when creating the team; whether the other
members pay as well when they join is a setting of the tournament.

Managing a team
^^^^^^^^^^^^^^^

.. figure:: site_team.png
   :alt: The page of a team as its captain sees it, with the invite
         code, the button to mark the team as not ready and the lineup
   :width: 640px

   The page of a team, as its captain sees it

The captain manages the team on its page and, from there, under
:guilabel:`Team settings`:

- pass on the **invite code** shown on the page, or have a new one
  generated in the team settings (the old one stops working)
- **add a member** by their user name instead; the user needs a ticket
  for the party
- **remove a member**, or **make another member captain**
- change the team name and upload a **team picture** (JPEG, PNG or
  WEBP; it is scaled down to at most 512 × 512 pixels and cropped to a
  square)
- **mark the team as ready** with :guilabel:`Mark as ready`

A team has to be marked as ready to take part. That is possible once
it has the required number of members; it may have more, up to the
number of substitutes the tournament allows. If a team drops below the
required size, it is no longer ready.

If the organizers have set a roster lock, the line-up is fixed from
that time on, even before the tournament starts: nobody can create
or join a team any more, the captain can no longer add or remove
members, make another member captain or get a new invite code, and
members can no longer leave the team. The tournament pages and the
team page say so; the invite code and the buttons for registering a
team and for leaving one are no longer shown. The captain can still
change the team name and picture, mark the team as ready and withdraw
the whole team. For any other change, players turn to an admin.

After the tournament has started, the team name, the invite code
and the members can no longer be changed. The captain can still upload
a new picture and mark the team as ready. A team that is placed in the
bracket can no longer be set to "not ready".

The page of a team can be read by everybody. It lists the members
with their seats and the team's matches.

Withdrawing
^^^^^^^^^^^

As long as the organizers have not started the tournament,
:guilabel:`Unregister` on the :guilabel:`Information` tab withdraws
the registration:

- A solo player is taken out of the tournament.
- A team member leaves the team (no longer possible once the roster
  is locked).
- If the captain withdraws, the whole team is deleted and all its
  members are taken out (the button reads :guilabel:`Unregister and
  delete team`).

Coins are refunded if the refund rule of the tournament allows it;
solo players and team members read on the page whether that is
currently the case. Once the tournament has started, only an admin can
take a participant out.


Waiting List
------------

If the organizers use a waiting list, a full tournament still takes
registrations: the :guilabel:`Information` tab says so above the
button, and whoever registers then goes on the waiting list. The
:guilabel:`Information` tab shows the own place on it and lists all
who are waiting.

- Those waiting pay their coins when they register, but are not in the
  bracket until they move up.
- When a place becomes free before the matches are drawn, the oldest
  one waiting moves up and is told so.
- If the tournament has a check-in, those waiting check in like
  everybody else. When the check-in ends, those waiting who have
  checked in take the places of participants who have not, in the
  order of the waiting list.
- Whoever is still waiting when the matches are drawn, or leaves the
  waiting list with :guilabel:`Unregister`, gets the coins back.
- If the organizers have chosen so, whoever is still waiting when the
  matches are drawn is told that no place has become free.


Checking In
-----------

If the tournament has a check-in, the :guilabel:`Information` tab
shows a :guilabel:`Check-in` block to its participants:

- before the window, when it opens
- during the window, until when it is open, with the button
  :guilabel:`I am here – check in`
- afterwards, whether the participant checked in

A solo player checks in themselves. A team is checked in by its
captain, and it has to be ready for that.

Whoever has not checked in when the matches are generated is not
placed in the bracket.


Playing a Match
---------------

When a match is ready, it appears under :guilabel:`Open matches`. The
participant's own list on the :guilabel:`Information` tab shows all
their matches with their state. Each match has its own page.

.. figure:: site_match.png
   :alt: The page of a match with both players, the reported result of
         2:1, the form to report the result and the chat
   :width: 640px

   A match whose result has been reported by one player. The other
   player sees the reported points in the form and confirms by
   submitting them.

Reporting the result
^^^^^^^^^^^^^^^^^^^^

In duel matches, the result is reported on the match page by the
players: by the player themselves in solo tournaments, by the captain
in team tournaments. The form takes the points of both sides (0 to
999). The side with more points is the winner; a draw cannot be
reported.

What happens then depends on how the organizers set up the stage (see
:ref:`tournament-result-mode`). In the default mode:

#. One side reports the result. The match is now *Awaiting
   confirmation*. The reporter can still replace the report.
#. The other side opens the match page. It shows the reported points
   and the deadline, with two buttons: :guilabel:`Confirm result`
   completes the match (the match page then shows *Done*);
   :guilabel:`Contest result`, with a reason, hands the match to the
   admins. If the report has been replaced in the meantime, the answer
   is refused, so that the new report is looked at first.
#. If the other side reports different points instead, the match goes
   to *Admin review* and an admin decides.
#. If the other side does not react within 15 minutes, the match goes
   to *Admin review* as well (provided the timers are running, see
   :doc:`setup`). Until it has gone there, the other side can still
   answer.

If the organizers allow it for the stage, the side that did not report
a completed result can contest it once, with a reason, as long as no
following match (in a Swiss stage: a later round) has a result; the
admins then decide the match. A result both sides reported or
confirmed cannot be contested.

While the admins decide, the match page shows *Being clarified*, the
reason and both reports. The winner is highlighted only once the match
is completed.

A report that is not possible is refused with the first reason in this
order: the tournament is not running (a draft, completed or canceled),
only admins enter results in this stage, the match is not ready (its
participants are not known yet, the admins decide it, or it already
has a result), and finally the side (for example, only the winner may
report). The match page says beforehand when the admins enter the
results, and in team tournaments, that the captain reports.

When a match is completed, the winner (and in some formats the loser)
is placed in the next match automatically.

In free-for-all matches, players do not report anything. The admins
enter the results. On the page of a FlatOut 2 race, the best three are
marked as qualified for the next round, except in the final.

Chat and history
^^^^^^^^^^^^^^^^

The match page shows the history of the match (when it became ready,
who reported a result and when) and a chat. The participants of the match,
including all members of the teams, and the referees can write in it,
for example to agree on a server, to say that they are running late or
to call an admin. A message can have up to 2000 characters.

The history can be read by everybody who opens the match page. The
messages of the chat can be read by all logged-in users; visitors who
are not logged in see a note asking them to log in instead. The form
for a new message says so, too. Do not post anything in the chat that
other users should not read, such as a password that is meant for one
team only.


What Players Should Know
------------------------

A short list to pass on to the players of your party:

- You need a ticket for the party, and it has to be assigned to you.
- Register before the tournament is started. After that it is too
  late.
- Teams: the captain creates the team and gives you the invite code.
  The captain has to mark the team as ready.
- If there is a check-in, check in during the window (teams: the
  captain does it), or you will not be in the bracket.
- After your match, report the result on the match page right away.
  The other side confirms or contests it.
- Problems? Write in the match chat.
