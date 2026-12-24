Divisions
=========

A *division* is a part of the field of a tournament with its own
participant limit, start and check-in – for example a preliminary
round that is played on Friday by some participants and on Saturday by
the others. Every participant plays in at most one division, and every
division is played by one stage.

Divisions are an extension of the tournament system (package
``byceps.services.tournament.divisions``, see :doc:`reference`). A
tournament without divisions behaves exactly as without the extension.


Setting Up Divisions
--------------------

The tab :guilabel:`Divisions` of a tournament lists its divisions; the
tab :guilabel:`Structure` links to it. A division has these fields:

.. list-table::
   :header-rows: 1
   :widths: 24 76

   * - Field
     - Meaning
   * - Name
     - Unique within the tournament, at most 40 characters.
   * - Participant limit
     - Optional. A full division takes nobody else. The limit cannot
       be set below the number of its participants.
   * - Start
     - Optional. The first round of the stage of the division starts
       then; without it, the start of the tournament applies.
   * - Check-in start, check-in end
     - Optional, but only both together. Without them, the check-in of
       the tournament applies to the participants of the division.

A division can be changed and deleted as long as its stage has not
been drawn. Deleting a division leaves its participants in no division;
the stage is kept.


Assigning Participants
----------------------

The list of participants on the tab shows the division of each
participant and lets it be changed. :guilabel:`Distribute evenly` puts
every active participant who is in no division yet into the division
with the fewest participants, as far as the limits allow.

A participant in no division is not drawn into any division's stage.
Once the stage of a division has been drawn, nobody can be moved into
or out of that division.


Linking a Stage
---------------

Each division is played by one stage, and a stage plays at most one
division. Only a stage that takes its participants from the whole field
can play a division; when it is drawn, it takes only the participants
of its division (and of those, the ones that may play, as usual). The
link cannot be changed once the stage has been drawn.

The stages of the divisions are added by hand on the
:guilabel:`Structure` tab (:guilabel:`Advanced` › :guilabel:`Add stage
by hand`), as is a following stage (e.g. a main round) that takes its
qualifiers from them; which stages can follow each other is listed in
:ref:`tournament-stage-pairs`.


Check-in
--------

A division with its own check-in times opens and closes the check-in
for its participants only. The site shows each participant the check-in
of their division, and participants whose check-in has closed without
them checking in are marked as missed – independently of the other
divisions. On the tab, :guilabel:`End check-in now` ends the open
check-in of a division early.


While the Tournament Runs
-------------------------

Without divisions, admins can add participants and manage teams only
while a tournament is a draft. With divisions, this stays possible
while the tournament is live, but only for participants in divisions
that have not been drawn yet (and for participants in no division, as
long as one division has not been drawn). This way, the field of the
Saturday division can still change while the Friday division plays.


On the Site
-----------

The overview page of a tournament with divisions lists them with their
start and check-in, and shows a participant their own division.


Database
--------

The extension uses the tables ``tournament_divisions`` and
``tournament_division_participants``. They are created along with the
other tables of the tournament system; on an existing installation, the
:ref:`create-database-tables <Create Database Tables>` command adds
them (see :doc:`setup`).
