"""
byceps.services.tournament.ticket_entries.entry_changes
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Apply the changes of a reconciliation to a tournament whose row the
caller has locked exclusively. Nothing is committed here: all changes
of a tournament are committed together.

Users are entered and withdrawn as an admin adds and removes a player
(registration, audit log, signals, refund of coins paid before), but
entering one does not charge coins: the ticket is the registration.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import update

from byceps.database import db
from byceps.services.tournament.coin_service import (
    refund_coins_for_tournament_registration_if_available,
)
from byceps.services.tournament.locks import lock_participant
from byceps.services.tournament.models import (
    AuditObject,
    ParticipantID,
    ParticipantStatus,
    RegistrationState,
    Tournament,
)
from byceps.services.tournament.registration_service import (
    set_registration_state_for_user,
)
from byceps.services.tournament.service_helpers import append_audit_log
from byceps.services.tournament.signals import participant_removed
from byceps.services.user.models import UserID

from .dbmodels import DbTournamentTicketEntry
from .entry_additions import enter_user
from .reconciliation_models import Reconciliation, Transfer, Withdrawal


def apply_reconciliation(
    tournament: Tournament,
    reconciliation: Reconciliation,
    initiator_id: UserID | None,
    now: datetime,
) -> None:
    # Let go of tickets first, so that they can enter their new users.
    for withdrawal in reconciliation.withdrawals:
        _withdraw(tournament, withdrawal, initiator_id, now)
    for participant_id in reconciliation.releases:
        _set_ticket(participant_id, None)
    db.session.flush()

    for transfer in reconciliation.transfers:
        _transfer(transfer, initiator_id, now)
    db.session.flush()

    for addition in reconciliation.additions:
        enter_user(tournament, addition, initiator_id, now)


def _withdraw(
    tournament: Tournament,
    withdrawal: Withdrawal,
    initiator_id: UserID | None,
    now: datetime,
) -> None:
    participant_id = withdrawal.participant_id
    db_participant = lock_participant(participant_id)
    if db_participant is None:
        return

    db_participant.status = ParticipantStatus.dropped.value
    user_id = db_participant.user_id
    if user_id is not None:
        set_registration_state_for_user(
            tournament.id, user_id, RegistrationState.canceled
        )
        refund_coins_for_tournament_registration_if_available(
            tournament.party_id,
            tournament,
            user_id,
            participant_id=participant_id,
            created_by_user_id=initiator_id,
        )
    _set_ticket(participant_id, None)

    reason_code = withdrawal.reason.value
    _log(
        initiator_id,
        participant_id,
        'participant_withdrawn_by_ticket',
        {'reason_code': reason_code},
        now,
    )
    participant_removed.send(
        None,
        tournament_id=tournament.id,
        participant_id=participant_id,
        initiator_id=initiator_id,
        reason_code=reason_code,
        occurred_at=now,
    )


def _transfer(
    transfer: Transfer, initiator_id: UserID | None, now: datetime
) -> None:
    _set_ticket(transfer.participant_id, transfer.ticket_id)
    _log(
        initiator_id,
        transfer.participant_id,
        'participant_ticket_changed',
        {'ticket_id': str(transfer.ticket_id)},
        now,
    )


def _set_ticket(participant_id: ParticipantID, ticket_id) -> None:
    db.session.execute(
        update(DbTournamentTicketEntry)
        .filter_by(participant_id=participant_id)
        .values(ticket_id=ticket_id)
    )


def _log(
    initiator_id: UserID | None,
    participant_id: ParticipantID,
    action: str,
    payload: dict,
    now: datetime,
) -> None:
    append_audit_log(
        actor_user_id=initiator_id,
        subject=AuditObject(
            object_type='participant', object_id=participant_id
        ),
        action=action,
        payload=payload,
        created_at=now,
    )
