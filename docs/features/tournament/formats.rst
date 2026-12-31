Stages and Formats
==================

A tournament is played in one or more *stages*. A stage has a format,
for example a knockout bracket or groups, and its own matches. A small
tournament has a single stage. A larger one typically has a preliminary
round that reduces the field, followed by a main stage.

Stages are set up on the :guilabel:`Structure` tab of a tournament in
the admin application and drawn on its :guilabel:`Seeding` tab (see
:doc:`organizing`).


Formats
-------

Which formats a stage can have depends on the mode of the tournament.

Formats for duel tournaments
^^^^^^^^^^^^^^^^^^^^^^^^^^^^

Single Elimination
    A knockout bracket: whoever loses is out. The bracket is filled
    according to the seeding, so that the best seeds can meet only
    late (seed 1 plays the last seed, and so on). If the number of
    participants is not a power of two, the top seeds get a bye in the
    first round. With four or more participants, the two losers of the
    semi-finals play a match for third place; the checkbox
    :guilabel:`Match for 3rd place` (on by default) can switch it off.
    Changing it changes the bracket, so it is possible until the stage
    is drawn.

Double Elimination
    A knockout bracket with a second chance. Everybody starts in the
    winner bracket; whoever loses there drops into the loser bracket,
    and whoever loses there is out. The winners of both brackets meet
    in the grand final.

    The option :guilabel:`Grand final` decides how the grand final is
    played:

    - *Single* (default): one grand final match.
    - *Double*: if the participant who comes from the loser bracket
      wins the grand final, both have lost once, and a deciding second
      grand final is played. If the participant from the winner bracket
      wins, the second match is skipped.

Round Robin Groups
    The participants are split into groups, and within a group
    everybody plays everybody. They are dealt into the groups by seed
    in snake order (A B C, C B A, …), so the groups differ by one
    participant at most. The group size set per stage (default: 4) is
    the most a group gets: nine participants with a group size of 4
    make three groups of three. There are never groups of one: with a
    group size of 2 and an odd number of participants, one group has
    three participants. The number of rounds can be limited; then not
    everybody meets everybody.

League
    A single group in which everybody plays everybody. The number of
    rounds can be limited here as well.

Swiss
    Several rounds without elimination, in which participants with the
    same record play each other. The stage has a *threshold* of 2, 3 or
    4: a participant who reaches that many wins is through, one who
    reaches that many losses is out, and neither plays on. The stage
    has 3, 5 or 7 rounds accordingly. It needs at least as many
    participants as its threshold; the threshold choices name that
    number, and generating with fewer is refused. When nobody is left
    to play a round, its empty matches and those of the later rounds
    are removed, so the stage ends.

    The first round pairs the upper half of the seeding with the lower
    half. Every following round is paired automatically as soon as the
    previous one is complete: within the same record, avoiding
    opponents who have already met as far as possible. With an odd
    number of participants, one of them gets a bye per round.

Formats for free-for-all tournaments
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

In free-for-all (FFA) matches, more than two participants play at
once. Their results are entered by admins: for every participant the
placement in the game and the number of kills.

FFA Simple
    One match with all participants of the stage.

FFA Single Elimination
    Heats with a maximum number of participants (default: 8). The best
    of each heat move on to the next round, until one heat is left.

Both formats award points. :guilabel:`Placement points` defines how
many points each placement in a match is worth, and :guilabel:`Points
per kill` (default: 1; 0 turns them off) how many points a kill adds.
A participant's points are the placement points plus the kills times
the points per kill. The ranking of the stage goes by these points.

FlatOut 2
    A format for a racing game in which a stage is one round of
    matches with up to eight participants each, and a match consists
    of several races, with 6 to 8 participants per match in the stage
    form. The admin prepares the stage by hand: the number
    of matches, the races of the stage (each with mode, track and
    vehicle from fixed lists), and who plays in which match. The first
    participant of a match is its host. The format does not use
    placement points or kill points.

.. _tournament-byes:

Byes
^^^^

In all bracket formats, a match that has only one participant, because
there is no opponent for it, is decided automatically: the participant
moves on without playing.

Planned
^^^^^^^

A ladder format (gauntlet) for duel tournaments is planned.


Adding Stages
-------------

There are two ways to add stages: a template, which creates the usual
structure at once, and creating stages one by one.

.. _tournament-templates:

Templates
^^^^^^^^^

While a tournament has no stages, its :guilabel:`Structure` tab (and the
field :guilabel:`Format` on the page to create a tournament) offers
these templates. Each asks only for the values listed; the values in
parentheses are found under :guilabel:`Advanced` of the template.

.. list-table::
   :header-rows: 1

   * - Template
     - Stages
     - Values
   * - :guilabel:`Knockout`
     - single elimination
     - size of the main stage
   * - :guilabel:`Double knockout`
     - double elimination
     - size of the main stage, grand final
   * - :guilabel:`Groups + knockout`
     - round robin groups, then single or double elimination
     - size and type of the main stage, grand final (number of groups)
   * - :guilabel:`Swiss + knockout`
     - Swiss, then single or double elimination
     - size and type of the main stage, grand final (Swiss threshold)
   * - :guilabel:`League`
     - league
     - –
   * - :guilabel:`Swiss`
     - Swiss
     - (Swiss threshold)
   * - :guilabel:`FFA: points rounds`
     - FFA Simple
     - points per place
   * - :guilabel:`FFA: knockout`
     - FFA single elimination
     - size of the main stage, players per match
   * - :guilabel:`FFA: preliminary round + final`
     - FFA single elimination before an FFA single elimination
     - size of the main stage, players per match
   * - :guilabel:`FlatOut 2`
     - FlatOut 2, optionally with preliminary rounds
     - size of the main stage, players per match (preliminary rounds)

The size of the main stage is 8, 16, 32, 64, 128, 256, 512 or 1024
participants; without a preliminary round it must be at least as large
as the participant limit.

For round robin groups, the number of groups is worked out from the
number of ready participants when the preliminary round is drawn: the
groups have to fill the main stage evenly, and every group has to be at
least two larger than its number of qualifiers. For a main stage with
16 places this means 8 groups with the top 2 each from 32 participants
on, 4 groups with the top 4 from 24, and 2 groups with the top 8 from
20. With fewer participants than that (17 to 19 in this example) there
is no such distribution and the preliminary round cannot be drawn;
choose Swiss or a smaller main stage then. :guilabel:`Advanced` sets the
number of groups by hand, under the same conditions. For Swiss, the
best participants of the Swiss ranking qualify, as many as the main
stage has places.

What happens with a preliminary round depends on the number of
participants that are ready when the first stage is drawn:

- If they fit into the main stage, no preliminary round is played:
  the preliminary round cannot be drawn, and you draw the main stage
  yourself. Once the preliminary round has been drawn, it is never
  skipped any more.

- If there are more, the preliminary round is played first. For round
  robin groups, one stage per group is created. When all matches of
  the preliminary round are completed, the best participants qualify
  and the main stage is drawn automatically, seeded by the results of
  the preliminary round. If it has a match duration, its first round
  starts right away (rounded up to five minutes), but not before the
  tournament starts and not before the stages before it are planned to
  end.

For free-for-all tournaments, the template decides at once, from the
number of participants that are ready when it is applied, whether it
creates a preliminary round.

How many advance from one stage into the next is set on the card of the
earlier stage on the :guilabel:`Structure` tab; empty means as many as
the next stage holds. Extensions can add templates of their own (see
:doc:`reference`).

.. _tournament-stage-pairs:

Which stages can follow each other
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

A stage that takes the qualifiers of an earlier stage must form a
supported pair with it:

- duel: round robin groups or Swiss before single or double
  elimination; by hand only, round robin groups before a league;
- free for all: FFA single elimination before FFA single elimination,
  FlatOut 2 before FlatOut 2; by hand only, FFA single elimination
  before FFA Simple.

Other pairs are refused when the stage is saved, with the types named.
Extensions can register further pairs.

Knockout preliminary round
^^^^^^^^^^^^^^^^^^^^^^^^^^

The package ``byceps.services.tournament.knockout_preliminary`` adds
the template :guilabel:`Knockout preliminary round + knockout` for duel
tournaments: a single elimination preliminary round before a single or
double elimination main stage (not before a free-for-all main stage).
It is an extension (see :doc:`reference`): it registers the template
and the pairs single elimination before single or double elimination.
The template is offered on the :guilabel:`Structure` tab, but never
preselected; the other templates create their stages as before.

Besides the size and type of the main stage, the template asks how the
round is played:

- :guilabel:`Play out, with a match for 3rd place` (the default) and
  :guilabel:`Play out, without a match for 3rd place`: the bracket is
  played to its final. The participants are ranked by the round they
  reached: the winner, the finalist, then the losers of the semi-finals
  (ordered by the match for 3rd place, if there is one), the losers of
  the quarter-finals, and so on. A bye counts as reaching the next
  round, not as a win. Participants who lost in the same round are
  ordered by their seed, then by the time of their registration. The
  best qualify, as many as the main stage has places.

- :guilabel:`Stop when as many are left as advance`: the bracket ends
  with the round after which as many participants are left as the main
  stage has places; there is no match for 3rd place. With *P*
  participants and a main stage of *N*, that takes *P* - *N* matches.
  Everybody who is left qualifies; they are ordered by their seed.

If the participants fit into the main stage, the preliminary round is
skipped as with every other type.

The choice is kept in the stage setting ``play_until_remaining`` of the
preliminary stage: empty if it is played out, the number of
participants who are left when it stops otherwise (a power of two of at
least 2). Only a single or double elimination stage can take its
qualifiers from such a stage; added by hand, it may take them from
several knockout preliminary rounds. On the preliminaries page, the
participants are listed in the order in which they qualify; a bracket
that stops early has no final and no semi-finals.

Single stages
^^^^^^^^^^^^^

:guilabel:`Advanced` › :guilabel:`Add stage by hand` on the
:guilabel:`Structure` tab adds a single stage. The form shows the
usual settings under :guilabel:`Standard` and the rest under
:guilabel:`Advanced`:

:guilabel:`Stage type`
    One of the formats above that fit the mode of the tournament.

:guilabel:`Name`
    The name of the stage as it is shown on the site, for example
    "Group stage" or "Playoffs".

Settings of the format
    Depending on the format: :guilabel:`Round count`,
    :guilabel:`Group size`, :guilabel:`Swiss threshold`,
    :guilabel:`Maximum players per match`, :guilabel:`Placement
    points` and :guilabel:`Points per kill`.

:guilabel:`Match duration (minutes)`, :guilabel:`Maximum matches per round`, :guilabel:`Break between rounds (minutes)`
    For the timetable; see :ref:`tournament-scheduling`. An FFA Simple
    stage has no maximum number of matches per round, as it consists of
    a single match.

:guilabel:`Result submission mode`
    Who reports results; see :ref:`tournament-result-mode`.

Participant source
    Where the participants of the stage come from: the *complete
    tournament field*, or the *qualifiers from previous stages*. For
    the latter, select the stages to take participants from and how
    many: the top N of each of these stages, or (if the source is a
    stage with round robin groups) the top N of each group. A stage
    that takes qualifiers can only be generated when all matches of
    its source stages are completed. A participant who qualifies more
    than once (from two source stages) is not merged: generating is
    refused with the names, so that the source stages can be fixed.
    Where the best of each match of a free-for-all stage qualify, only
    the matches of its last round count.

Main round from several stages
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

A stage that takes the qualifiers of several stages – for example a
main round for the best of several qualifying days – has four more
settings with its participant source (under :guilabel:`Advanced` of the
stage form). All of them are off or empty by default; then the stage is
drawn by hand on the :guilabel:`Seeding` tab. Such a structure is added
by hand (:guilabel:`Advanced` › :guilabel:`Add stage by hand`); a single
or double elimination stage may take its qualifiers from several single
elimination stages.

:guilabel:`Draw automatically`
    The stage is drawn as soon as all of its source stages are
    completed, by whichever result completes the last of them (also
    when an unanswered report is accepted after its deadline). It is
    drawn only as long as nothing has been drawn or played in it; once
    it is drawn by hand, the automatic draw leaves it alone. If the
    draw is not possible – for example because a participant qualified
    twice –, the stage stays as it is and is drawn by hand. The tab
    :guilabel:`Structure` lists the stages that are drawn automatically,
    the source stages each one still waits for, and why a stage that
    is due could not be drawn.

:guilabel:`Missing places become byes`
    If a source stage has fewer ranked participants than the top count,
    those it has advance, instead of refusing the draw. The seeding has
    no gaps; the bracket is filled up with byes for the best seeds (see
    :ref:`tournament-byes`). A qualifier who is removed before the draw
    leaves a bye as well; nobody moves up.

:guilabel:`Seeding of the qualifiers`
    *In the order of the source stages* (the default): the qualifiers
    of the first source stage first, best first, then those of the
    second one, and so on. *By rank*: first the winners of all source
    stages (in the order of the source stages), then all runners-up,
    and so on. Within a rank, the qualifiers are arranged so that two
    of the same source stage meet as late as possible: with four
    source stages of four qualifiers each, every quarter of a bracket
    of 16 holds one qualifier of each source stage. The order is the
    automatic seeding on the :guilabel:`Seeding` tab, where it can still
    be changed by hand.

:guilabel:`Start of the stage`
    The first round starts at this time at the earliest (see
    :ref:`tournament-scheduling`).

Stages are added and deleted while the tournament is a draft. A stage
can be changed while the tournament is a draft, and while it is running
as long as nothing has been drawn in the stage; after that, reset the
stage to change it. In a draft, changing its format, the settings that
shape the bracket or its participant source deletes the matches the
stage already has. Once the tournament is completed or canceled, its
stages can no longer be changed.


Generating Matches
------------------

A stage has no matches until they are drawn. The
:guilabel:`Seeding` tab of the tournament shows, for the chosen stage,
who will take part, in which order, and when the rounds are played;
:guilabel:`Draw` generates the matches. For a FlatOut 2 stage, the
button reads :guilabel:`Prepare stage`, and the tab holds the setup of
matches, races and participants instead of a seeding.

Who takes part
^^^^^^^^^^^^^^

For a stage that draws from the complete tournament field, these are
all participants with the status *Ready* (for stages that were created
one by one, also *Locked*). As long as a team among them does not have
the required size, the matches cannot be generated. If
the tournament has a check-in, only participants who have checked in
take part, and matches cannot be generated before the check-in has
ended (see :doc:`organizing`).

At least two participants are needed.

.. _tournament-seeding:

Seeding
^^^^^^^

The seeding is the order in which participants are placed in the
bracket or distributed to groups.

- The tab first proposes a random order. :guilabel:`Reroll automatic
  seeds` draws a new one.
- To place participants deliberately, enter a :guilabel:`Manual seed`
  for them. Manual seeds have to start at 1 and have no gaps (1, 2, 3
  is valid; 1 and 3 without 2 is not). Participants without a manual
  seed follow in the random order.
- A main stage that a template created with a preliminary round
  takes its seeding from the results of the preliminary round, in the
  order in which the participants qualified, once the preliminary
  round has been drawn. From then on it cannot be seeded by hand;
  before, it can. A seed is marked as set by hand only if it differs
  from the automatic one.
- Participants who do not take part in the stage keep their order, but
  their seeds follow those of the participants of the stage. This way,
  no seed is taken twice, and they cannot overtake a participant of
  the stage in the ranking of an earlier stage, in which the seed
  breaks ties.
- A participant has one seed for the whole tournament, not one per
  stage. Once a later stage is seeded, the list of participants and
  the rankings follow the new order. Where the bracket page shows the
  stages one by one (the main stage of the stage builder, several
  elimination stages added by hand), a stage keeps showing the seeds
  it was drawn with: it remembers them when it is drawn (setting
  ``drawn_seeds``). A stage drawn before it could remember them shows
  the current seeds until it is reset and drawn again.

.. _tournament-scheduling:

Timetable
^^^^^^^^^

The timetables on the site and in the admin application are built
from the times of the matches. Matches get a time if the tournament
has a start time and the stage a :guilabel:`Match duration (minutes)`,
or if the start of rounds is set by hand.

- With a match duration, the first round starts at the start time of
  the tournament, and each following round starts when the previous
  one is over, plus the :guilabel:`Break between rounds (minutes)`.
- Without a match duration, only the rounds whose start is set by hand
  get a time.
- If the stage has a :guilabel:`Maximum matches per round`, a round
  with more matches is played in several waves, one after the other,
  and takes accordingly longer.
- On the :guilabel:`Seeding` tab, under :guilabel:`Advanced: start
  time per round`, the start of every round can be set by hand before
  drawing.

Later, single matches can be moved on their page (see
:doc:`organizing`).

.. note:: Every stage is scheduled from the start time of the
   tournament, also a second or third one – unless it has a
   :guilabel:`Start of the stage` of its own. Set the round times by
   hand for a stage that is played later. A main stage of a template
   that is drawn automatically, and a stage that is drawn
   automatically from several stages, start when they are drawn:
   now (rounded up to five minutes), but not before the start of the
   tournament, the planned end of the stages before them and their own
   start.

Generating again
^^^^^^^^^^^^^^^^

As long as no result was reported in a stage, its matches can be
drawn again under :guilabel:`Advanced: draw again` on the
:guilabel:`Seeding` tab, for example after a late registration. This replaces
all matches of the stage, including their chats. Byes do not count
here, as they are decided automatically. Once a participant or an
admin has reported a result, generating again is blocked; delete the
results first or reset the stage if it really has to be done. Stages
of completed and canceled tournaments cannot be generated at all.

The seeds of the tab are set together with the matches: if
generating is refused, the seeds stay as they were.

Resetting a stage
^^^^^^^^^^^^^^^^^

:guilabel:`Reset` on the card of a stage on the :guilabel:`Structure`
tab deletes all matches of a stage
with their results and chats, so that it can be generated anew, also
once results were reported, and also for a Swiss stage, whose results
cannot be deleted one by one. Before, a confirmation is asked for. The
participants of a stage that takes the whole tournament field lose
their seeds; a stage fed by qualifiers keeps them, as they come from
the earlier stages, and so does a group that a template
created. The action requires the permission to manage
tournaments and is recorded in the audit log.

A stage cannot be reset once a following stage that takes its
qualifiers has matches; reset that stage first. Stages of completed
and canceled tournaments cannot be reset.

If the tournament is running when a stage is drawn, its matches can
be played right away. Matches drawn while the tournament is a draft
become playable when it starts.


.. _tournament-result-mode:

Who Reports Results
-------------------

The :guilabel:`Result submission mode` of a stage decides how the
results of its matches come in:

.. list-table::
   :header-rows: 1
   :widths: 38 62

   * - Mode
     - Effect
   * - Both teams must confirm the same result
     - The default for duel stages. One side reports, the other
       confirms by reporting the same result. If the two reports
       differ, or the second one does not come within 15 minutes, an
       admin decides.
   * - Winner may report the result
     - Only the winner reports. The result stands immediately.
   * - Loser may report the result
     - Only the loser reports. The result stands immediately.
   * - Only admins enter results
     - Players cannot report. Always used for free-for-all stages, and
       set by the templates for a Swiss preliminary round.

Admins can enter and correct results in every mode.


Best-of Series
--------------

A match of a duel stage can be a series of several games: a best of 3
is won by who wins two games. Three fields under :guilabel:`Advanced`
of the stage form set the number of games (1, 3, 5, 7 or 9); free-for-all
stages do not have them. All of them are empty by default; then a match
is a single result, as without these fields.

:guilabel:`Best of`
    For every match of the stage.

:guilabel:`Best of from the semi-finals`
    Only for single and double elimination stages: for the
    semi-finals, the match for 3rd place and the final. In a double
    elimination stage, for the semi-final of the winner bracket and the
    final of the loser bracket.

:guilabel:`Best of in the final`
    Only for single and double elimination stages: for the final; in a
    double elimination stage, for the final of the winner bracket and
    the grand final (both games of a double grand final).

The most specific value applies: the final before the semi-finals,
those before the stage. A single round can have a number of its own,
which wins over all of them; it has no field and is set in the stage
setting ``best_of_by_round`` under the round number (for example
``{"2": 5}``) – the stage form keeps it.

A match of a series shows the number as a tag, for example *Bo3*, next
to its label in the bracket, on the match page and in the lists of
matches, and the API offers it as ``best_of`` and ``map_count`` (see
:doc:`reference`). A result with a score for each side must fit the
series: the winner has won exactly the majority of the games, and the
loser fewer; 2:1 fits a best of 3, 1:0, 3:0 and 2:2 do not. This holds
for reports of players and for results entered by admins. A walkover,
and a result without a score for each side, is taken as it is.

The number of games is changed in the stage form, like the other
settings of a stage (see above); results stored before are not checked
again.


Rankings and Tiebreakers
------------------------

The rules by which a stage ranks its participants are fixed. There are
no draws: every match has a winner.

Round Robin Groups
    A win counts 3 points, a loss 0. With equal points, the order is
    decided by, in this order:

    #. the direct comparison, if exactly two participants are tied
    #. the round difference (the points scored within the matches,
       own minus opponents')
    #. the rounds won
    #. the seed

League
    More wins first, then fewer losses, then the seed.

Swiss
    More wins first, then fewer losses. After that, in this order:

    #. Buchholz score: the sum of the wins of the opponents played
    #. the sum of the opponents' wins minus their losses
    #. the same sum once more, taken over the opponents' own values of
       the previous criterion
    #. the direct comparison, if exactly two participants are tied
    #. the round difference
    #. the rounds won
    #. the seed

FFA Simple, FFA Single Elimination
    More points first (see above), then more placement points, more
    kills, the better best placement, and the seed.

FlatOut 2
    More matches won first, then the better best placement, and the
    seed.

Brackets
    The placement follows from how far a participant got.

The ranking of the tournament places only participants who were drawn
into a match; the others are listed under :guilabel:`Did not compete`.
In a free-for-all tournament (FlatOut 2 included), the last stage a
participant played, and in an elimination stage the last round, orders
the front; who dropped out earlier follows by round, then by the place
in the match, then by the points of that stage (FlatOut 2: the matches
won and the best placement in that stage).

The places close up behind a participant the ranking does not show,
such as one who was disqualified: the next participant takes the free
place number, and tied participants share theirs.

If everything else is equal, the earlier registration decides who
qualifies for a following stage.

The ranking of a stage is only available for qualification when all
its matches are completed. The :guilabel:`Ranking` tab on the site is
marked as provisional until all scored matches of the tournament are
completed, or the tournament is completed. A league, and a stage with
a single group, shows its points table on the bracket page. The group
and league tables on the site and in the API count a result only once
its match is completed, not while it waits for a confirmation or for
the admins.
