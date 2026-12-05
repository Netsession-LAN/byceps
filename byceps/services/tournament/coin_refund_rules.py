"""
byceps.services.tournament.coin_refund_rules
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

When a participant who leaves gets the coins back.

Three rules hold for every tournament:

1. Whoever leaves before the tournament starts gets the coins back
    (deregistration, removal by an admin, a team not ready at the
    start).
2. When the tournament is canceled, everybody gets everything back
    (see `coin_cancel_refunds`).
3. A disqualification, and leaving after an own match has been played,
    never refund. Admins can still credit coins by hand.

The tournament's refund policy decides the one case in between: leaving
after the start without an own match played (e.g. missing the check-in,
or a removal before the first own match has a result).

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import aliased

from byceps.database import db

from .dbmodels import DbTournamentMatch, DbTournamentMatchSlot
from .models import (
    CoinRefundPolicy,
    MatchState,
    ParticipantID,
    Tournament,
    TournamentStatus,
)


def is_refund_due(
    tournament: Tournament, participant_id: ParticipantID | None
) -> bool:
    """Return `True` if a participant who leaves now (and is not
    disqualified) gets the coins back.

    `participant_id` is `None` when it is not known which participant
    the coins were paid for; then no own match counts as played.
    """
    match TournamentStatus(tournament.status):
        case TournamentStatus.canceled | TournamentStatus.draft:
            return True
        case TournamentStatus.closed:
            return False

    if tournament.coin_refund_policy == CoinRefundPolicy.until_start:
        return False

    return participant_id is None or not has_played_own_match(participant_id)


def has_played_own_match(participant_id: ParticipantID) -> bool:
    """Return `True` if a match of the participant against at least one
    other participant is completed (a bye does not count)."""
    own_slot = aliased(DbTournamentMatchSlot)
    other_slot = aliased(DbTournamentMatchSlot)
    return (
        db.session.scalar(
            select(DbTournamentMatch.id)
            .join(own_slot, own_slot.match_id == DbTournamentMatch.id)
            .join(other_slot, other_slot.match_id == DbTournamentMatch.id)
            .filter(own_slot.participant_id == participant_id)
            .filter(other_slot.participant_id.is_not(None))
            .filter(other_slot.participant_id != participant_id)
            .filter(DbTournamentMatch.state == MatchState.completed.value)
            .limit(1)
        )
        is not None
    )
