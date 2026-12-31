Late Registration
=================

Usually, the field of a tournament is fixed when it starts: attendees
register only while it is a draft, and admins add and remove
participants only then. Late registration keeps the field open after
the start, until the first stage has been drawn – for players who
arrive late, or to fill places of those who did not show up.

Late registration is an extension of the tournament system (package
``byceps.services.tournament.late_registration``, see
:doc:`reference`). It is switched off for every tournament. A
tournament without it behaves exactly as without the extension.


Switching It On
---------------

In the tab :guilabel:`Settings` of a tournament, below the section
:guilabel:`Registration`, turn on :guilabel:`Late registration until
the draw` and save. It can be switched on and off while the tournament
is a draft or running, until participants have been drawn into a match
of the tournament; after that, the tab only shows whether it was on.
Switching is recorded in the log of the tournament.


What Changes After the Start
----------------------------

While the tournament is running and nobody has been drawn yet:

- Players register and withdraw on the site as before the start,
  alone or with a team (founding a team, joining one by invite code).
  The page of the tournament says that the registration stays open
  until the first stage is drawn. The registration deadline and the
  switch that closes the registration no longer matter then.
- Admins add and remove participants in the tab
  :guilabel:`Participants` and manage the teams, as in a draft.
- If the tournament has a check-in and it has ended, players can no
  longer register themselves; the page tells them to ask the admins.
  A participant an admin adds after the end of the check-in counts as
  checked in: it gets into the bracket without checking in.

The participant limit, the coins and the rules of the team rosters
(roster lock, team size) apply as before.

Once the first stage has been drawn, the field is fixed as without late
registration.

.. note:: Late registration is meant for tournaments whose field the
   players and admins make up. For a tournament with divisions or with
   participants from tickets, these extensions decide about the field:
   late registration cannot be switched on there, and if it was switched
   on before, it has no effect.
