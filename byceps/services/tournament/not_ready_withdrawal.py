"""
byceps.services.tournament.not_ready_withdrawal
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

When a tournament goes live, a team that is not ready yet is withdrawn
like a deregistration: its registrations are canceled and the coins
paid for it are refunded (it leaves before the start). It would not be
drawn anyway, and it would keep the coins of its members bound.

Within the caller's transaction, under the tournament lock, while the
tournament is still a draft.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import select

from byceps.database import db
from byceps.services.user.models import UserID

from .coin_participant_refunds import (
    get_payer_candidates,
    refund_coins_of_participants,
)
from .dbmodels import DbTournamentParticipant
from .models import (
    AuditObject,
    ParticipantStatus,
    RegistrationState,
    Tournament,
)
from .registration_service import set_registration_state_for_user
from .service_helpers import append_audit_log


def get_not_ready_participants(
    tournament: Tournament,
) -> list[DbTournamentParticipant]:
    """The participants (teams) that are still forming."""
    return list(
        db.session.scalars(
            select(DbTournamentParticipant)
            .filter_by(
                tournament_id=tournament.id,
                status=ParticipantStatus.forming.value,
            )
            .order_by(DbTournamentParticipant.name)
        )
    )


def withdraw_not_ready_participants(
    tournament: Tournament, initiator_id: UserID, now: datetime
) -> list[DbTournamentParticipant]:
    """Withdraw the participants that are not ready; return them."""
    db_participants = get_not_ready_participants(tournament)
    refund_coins_of_participants(tournament, db_participants, initiator_id)

    for db_participant in db_participants:
        db_participant.status = ParticipantStatus.dropped.value
        for user_id in get_payer_candidates(db_participant):
            set_registration_state_for_user(
                tournament.id, user_id, RegistrationState.canceled
            )
        append_audit_log(
            actor_user_id=initiator_id,
            subject=AuditObject(
                object_type='participant', object_id=db_participant.id
            ),
            action='participant_withdrawn_not_ready',
            payload={'reason_code': 'not_ready_at_start'},
            created_at=now,
        )

    return db_participants
