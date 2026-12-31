Participants from Tickets
=========================

For some tournaments, buying a ticket is the registration: whoever uses
a ticket of a certain category (e.g. a player ticket for one day of a
darts cup) takes part, and whoever no longer has it is withdrawn. Admins
assign the ticket category to the tournament, or to one of its
:doc:`divisions`; a reconciliation then enters the users of the tickets
and withdraws those whose ticket has been revoked or passed on.

Participants from tickets are an extension of the tournament system
(package ``byceps.services.tournament.ticket_entries``, see
:doc:`reference`). A tournament without an assigned ticket category
behaves exactly as without the extension: players register themselves,
and registering requires any ticket for the party, as before.


Assigning Ticket Categories
---------------------------

The tab :guilabel:`Tickets` of a tournament lists its ticket
categories. As long as no category is assigned, the tab is not shown;
in a tournament of single players, the tab :guilabel:`Participants`
and the section :guilabel:`Registration` of the tab
:guilabel:`Settings` offer admins who may manage tournaments an
inconspicuous link :guilabel:`Set up tickets as registration` to it,
as long as the tournament is a draft or live. Once a category is
assigned, the tab is shown, and both places link to it. Each category
is assigned either to the whole tournament or to one of its divisions.
A category is the registration for one tournament only, as a ticket
enters its user once.

Only tournaments with solo registration take participants from tickets.
Removing a category lets the next reconciliation withdraw the
participants it has entered, unless they have been drawn.


What Players See
----------------

Players do not register or unregister themselves for such a tournament.
Instead of the buttons, the tournament page says that their ticket is
their registration. To give up their place, a player gives back the
ticket (or passes it on).

Admins can still add players by hand, e.g. as a wildcard. The
reconciliation leaves such participants alone.


The Reconciliation
------------------

The reconciliation compares the valid (not revoked) tickets of the
assigned categories with the participants it has entered before:

.. list-table::
   :header-rows: 1
   :widths: 40 60

   * - Case
     - Outcome
   * - A ticket has a user who does not take part yet
     - The user is entered (into the division of the category, if any),
       without paying coins. If the field or the division is full, the
       oldest tickets come first; the others are listed as "field full".
   * - A ticket has no user
     - Nobody is entered; the ticket is listed as "ticket without user".
   * - A user has two tickets
     - One start per user: the older ticket counts, the other is listed
       as "second ticket of the user".
   * - A user takes part already (e.g. added by hand)
     - Nothing changes; the ticket is listed as "registered otherwise".
   * - A ticket is revoked, deleted or its order canceled
     - The participant is withdrawn – or, if the user has another valid
       ticket of these categories, keeps the place with that one.
   * - A ticket is passed on to another user
     - The old user is withdrawn and the new one entered.
   * - An admin has withdrawn a participant
     - The participant is not entered again for the same ticket. If
       the ticket is passed on, its new user is entered.

Withdrawing a participant works like an admin who removes one: the
registration is canceled and coins paid before are refunded by the
usual rules.

Reconciling again without a change of the tickets changes nothing.


After the Draw
--------------

Once a participant has been drawn into a match (or the stage of their
division has been drawn), the reconciliation changes nothing about
them, and enters nobody into a drawn field. A drawn participant who has
lost the ticket is listed as a hint on the tab and in the work list of
the tournament. :guilabel:`Withdraw without a fight` withdraws the
participant as a disqualification does: the open matches go to review,
where the opponents win without a fight.

While a tournament without divisions is live, its field can still
change until it has been drawn: the reconciliation and admins can add
and withdraw participants until then. With divisions, the divisions
decide (see :doc:`divisions`).


When It Runs
------------

The timer (see :doc:`setup`) reconciles every tournament whose field
can still change, about once a minute; the tab shows when that last
happened. :guilabel:`Reconcile now` on the tab shows the changes first
and applies them right away.

A reconciliation locks the tournament like a registration does. Two
reconciliations at the same time, or one and an admin who adds a
player, run one after the other, and the second sees what the first
has done. The timer does not wait for a tournament that is locked; it
takes it in its next run. If the timer does not run, nothing changes
until an admin reconciles by hand.

The ticketing itself is only read, never changed.


Database
--------

The extension uses the tables ``tournament_ticket_sources`` (which
category is the registration for which tournament or division) and
``tournament_ticket_entries`` (which participant was entered from
which ticket). They are created along with the other tables of the
tournament system; on an existing installation, the
:ref:`create-database-tables <Create Database Tables>` command adds
them (see :doc:`setup`).
