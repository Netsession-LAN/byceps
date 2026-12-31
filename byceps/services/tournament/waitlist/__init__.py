"""
byceps.services.tournament.waitlist
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Waiting list: once a tournament is full, further registrations wait for
a free place, in the order they came in. Those waiting do not belong to
the field until they move up; whoever has not moved up when the field
is drawn gets the coins back.

An extension of the tournament system (see `extension`). A tournament
without the waiting list switched on works as without it.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""
