"""
Crossing, subspace T1: from the registration to the start. Two blocks,
each crossed in full:

1.  registration mode (solo, team) × team size 1–20 ×
    substitutes 0–20 (solo: 1 and 0) × coins (off; on × who pays ×
    refund rule) × check-in (off; everybody; one entrant misses it) ×
    ticket (yes; the last one to register has none) × way (site, admin);
2.  registration mode with the boundary sizes (solo; teams 1+0, 2+1,
    5+0, 20+20) × the moment of the registration against the deadline
    (one second before, at, one second after) × the moment of the last
    join against the roster lock (before, at, after) × a free place or
    a full tournament × way.

Two entrants register: the one under test (everything above applies to
it) and a second one on the site, complete and with tickets. Then the
check-in, going live, the end of the check-in window and the drawing
of a single elimination stage (the start).

Expected (`playing.rst` "Registering", `organizing.rst` "Step 1",
"Participants", "Check-In"): see `crossing_t1_rules.py`.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from functools import cache
from itertools import product

from byceps.services.tournament.models import (
    CoinChargeMode,
    CoinRefundPolicy,
)

from .cases import CHECKIN_ALL, CHECKIN_OFF, CHECKIN_SOME_MISSED
from .crossing import CrossCase, numbered


SOLO = (1, 0)
TEAM_SIZES = range(1, 21)
SUBSTITUTES = range(0, 21)
COINS_OFF = 'off'
COINS = (
    COINS_OFF,
    *((charge, refund) for charge in CoinChargeMode for refund in CoinRefundPolicy),
)  # fmt: skip
CHECKINS = (CHECKIN_OFF, CHECKIN_ALL, CHECKIN_SOME_MISSED)
TICKETS = (True, False)
WAYS = ('site', 'admin')
BEFORE, AT, AFTER = 'before', 'at', 'after'
MOMENTS = (BEFORE, AT, AFTER)
BOUNDARY_ENTRIES = (('solo', 1, 0), ('team', 1, 0), ('team', 2, 1),
                    ('team', 5, 0), ('team', 20, 20))  # fmt: skip
ROOM = ('free', 'full')


def _entries():
    yield ('solo', *SOLO)
    for size in TEAM_SIZES:
        for substitutes in SUBSTITUTES:
            yield ('team', size, substitutes)


def _rows():
    for mode, size, substitutes in _entries():
        for coins, checkin, ticket, way in product(
            COINS, CHECKINS, TICKETS, WAYS
        ):
            yield {
                'block': 'entry', 'mode': mode, 'size': size,
                'substitutes': substitutes, 'coins': coins,
                'checkin': checkin, 'ticket': ticket, 'way': way,
            }  # fmt: skip
    for mode, size, substitutes in BOUNDARY_ENTRIES:
        for deadline, lock, room, way in product(MOMENTS, MOMENTS, ROOM, WAYS):
            yield {
                'block': 'time', 'mode': mode, 'size': size,
                'substitutes': substitutes, 'coins': COINS_OFF,
                'checkin': CHECKIN_OFF, 'ticket': True,
                'way': way, 'deadline': deadline, 'lock': lock,
                'room': room,
            }  # fmt: skip


@cache
def t1_cases() -> tuple[CrossCase, ...]:
    return numbered('T1', _rows())


def t1_groups(size: int = 40) -> list[tuple[CrossCase, ...]]:
    from .crossing import chunks

    return chunks(t1_cases(), size)
