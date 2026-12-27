"""
Invariant 6, coins: what every payer has paid in the end, by the rules
decided for the refund: whoever leaves before
the start, and everybody when the tournament is canceled, gets the
coins back; a disqualification and leaving after an own match never
refund; leaving after the start without an own match (missed check-in,
removed before the own first match) refunds only with the policy
"until the first own match", not with "until the start".

The current code differs in places; those are known findings (see
`known_failures.py`).

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from collections import defaultdict

from byceps.services.tournament.models import (
    CoinChargeMode,
    CoinRefundPolicy,
)

from .cases import (
    COINS_OFF,
    DISQUALIFIED,
    REMOVED_AFTER_OWN_MATCH,
    REMOVED_BEFORE_OWN_MATCH,
    WITHDRAWN_BEFORE_START,
)
from .driver_setup import COIN_COST
from .lifecycle import Record
from .world import Entrant


PLAYING = 'playing'
CANCELED = 'tournament canceled'
NOT_READY = 'team not ready at the start'
MISSED_CHECKIN = 'missed check-in'
KEEPS_CHARGE = {
    PLAYING: True,
    CANCELED: False,
    NOT_READY: False,
    MISSED_CHECKIN: False,
    WITHDRAWN_BEFORE_START: False,
    REMOVED_BEFORE_OWN_MATCH: False,
    DISQUALIFIED: True,
    REMOVED_AFTER_OWN_MATCH: True,
}
# After the start without an own match: the one case the policy decides.
BY_POLICY = frozenset({MISSED_CHECKIN, REMOVED_BEFORE_OWN_MATCH})


def keeps_charge(where: str, policy: CoinRefundPolicy) -> bool:
    if where in BY_POLICY:
        return policy == CoinRefundPolicy.until_start
    return KEEPS_CHARGE[where]


def situation(record: Record, entrant: Entrant) -> str:
    if record.final_status == 'canceled':
        return CANCELED
    if not entrant.ready:
        return NOT_READY
    if entrant.dropout is not None:
        return entrant.dropout
    if entrant.missed_checkin:
        return MISSED_CHECKIN
    return PLAYING


def check_coins(record: Record) -> list[str]:
    """6 – Every payer has paid the price for a registration that
    counts, and got it back for one that does not."""
    coins = record.case.switches.coins
    if coins == COINS_OFF:
        return []
    expected: dict = defaultdict(int)
    situations: dict = {}
    for entrant in record.entrants:
        where = situation(record, entrant)
        for payer in _payers(entrant, coins[0]):
            kept = keeps_charge(where, coins[1])
            expected[payer.id] -= COIN_COST if kept else 0
            situations[payer.id] = where
    return [
        f'{situations.get(user_id, "unknown")}: {actual} coins, '
        f'expected {expected[user_id]}'
        for user_id in sorted(expected.keys() | record.coin_deltas.keys())
        if (actual := _paid(record, user_id)) != expected[user_id]
    ]


def _payers(entrant: Entrant, charge_mode: CoinChargeMode) -> list:
    if charge_mode == CoinChargeMode.all_members and entrant.is_team:
        return entrant.members
    return [entrant.manager]


def _paid(record: Record, user_id) -> int:
    return sum(record.coin_deltas.get(user_id, {}).values())
