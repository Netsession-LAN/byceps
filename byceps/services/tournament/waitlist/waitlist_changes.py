"""
byceps.services.tournament.waitlist.waitlist_changes
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Move the waiting list: let participants move up into the field, and
release those who have not got a place. Whoever leaves the waiting list
without a place gets back what was paid, whatever the refund policy of
the tournament says.

Within the caller's transaction, under the exclusive lock of the
tournament.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import delete

from byceps.database import db
from byceps.services.tournament.coin_participant_refunds import (
    get_payer_candidates,
)
from byceps.services.tournament.coin_service import (
    append_coin_ledger_entry,
    CoinLedgerEntryDraft,
    get_coin_settings,
)
from byceps.services.tournament.dbmodels import DbTournamentParticipant
from byceps.services.tournament.models import (
    AuditObject,
    CoinLedgerEntryKind,
    ParticipantID,
    ParticipantStatus,
    RegistrationState,
    Tournament,
)
from byceps.services.tournament.registration_service import (
    set_registration_state_for_user,
)
from byceps.services.tournament.service_helpers import append_audit_log
from byceps.services.tournament.signals import participant_registered
from byceps.services.tournament.team_coins_and_readiness import (
    get_unrefunded_registration_coins,
)
from byceps.services.user.models import UserID

from . import waitlist_queries
from .dbmodels import DbTournamentWaitlistEntry
from .models import WaitlistChanges, WaitlistEvent
from .promotion import plan_changes
from .signals import waitlist_released


def move_waitlist(
    tournament: Tournament,
    event: WaitlistEvent,
    initiator_id: UserID | None = None,
) -> WaitlistChanges:
    """Apply what the event changes on the waiting list; return it."""
    changes = plan_changes(
        waitlist_queries.get_field_state(tournament),
        waitlist_queries.get_waiting(tournament.id),
        event,
    )
    now = datetime.utcnow()
    for participant_id in changes.promoted:
        _promote(tournament, participant_id, initiator_id, now)
    for participant_id in changes.released:
        _release(tournament, participant_id, initiator_id, now)
    if changes.released and waitlist_queries.is_release_notice_enabled(
        tournament.id
    ):
        _announce_released(tournament, changes.released, now)
    return changes


def _promote(
    tournament: Tournament,
    participant_id: ParticipantID,
    initiator_id: UserID | None,
    now: datetime,
) -> None:
    remove_entry(participant_id)
    db_participant = db.session.get(DbTournamentParticipant, participant_id)
    _append_audit_log('waitlist_promoted', participant_id, initiator_id, now)
    # Tell the participant the same way as after a registration.
    participant_registered.send(
        None,
        tournament_id=tournament.id,
        user_id=db_participant.manager_user_id or db_participant.user_id,
        participant_id=participant_id,
        occurred_at=now,
    )


def _release(
    tournament: Tournament,
    participant_id: ParticipantID,
    initiator_id: UserID | None,
    now: datetime,
) -> None:
    remove_entry(participant_id)
    db_participant = db.session.get(DbTournamentParticipant, participant_id)
    db_participant.status = ParticipantStatus.dropped.value
    for user_id in get_payer_candidates(db_participant):
        set_registration_state_for_user(
            tournament.id, user_id, RegistrationState.canceled
        )
    refund_waiting_participant(tournament, db_participant, initiator_id)
    _append_audit_log('waitlist_released', participant_id, initiator_id, now)


def _announce_released(
    tournament: Tournament,
    participant_ids: list[ParticipantID],
    now: datetime,
) -> None:
    """Tell those who have left the waiting list without a place."""
    for participant_id in participant_ids:
        db_participant = db.session.get(DbTournamentParticipant, participant_id)
        waitlist_released.send(
            None,
            tournament_id=tournament.id,
            user_id=db_participant.manager_user_id or db_participant.user_id,
            participant_id=participant_id,
            occurred_at=now,
        )


def refund_waiting_participant(
    tournament: Tournament,
    db_participant: DbTournamentParticipant,
    initiator_id: UserID | None,
) -> None:
    """Give back what was paid for the participant and not refunded yet."""
    if (
        not get_coin_settings(tournament.party_id).enabled
        or tournament.coin_cost <= 0
    ):
        return

    for user_id in get_payer_candidates(db_participant):
        unrefunded = get_unrefunded_registration_coins(
            tournament.party_id, user_id, tournament.id
        )
        if unrefunded:
            _append_refund(tournament, user_id, unrefunded, initiator_id)


def _append_refund(
    tournament: Tournament,
    user_id: UserID,
    amount: int,
    initiator_id: UserID | None,
) -> None:
    append_coin_ledger_entry(
        CoinLedgerEntryDraft(
            party_id=tournament.party_id,
            user_id=user_id,
            amount_delta=amount,
            kind=CoinLedgerEntryKind.tournament_registration_refund,
            created_at=datetime.utcnow(),
            reference_type='tournament',
            reference_id=str(tournament.id),
            note=tournament.title,
            created_by_user_id=initiator_id,
        ),
    )


def remove_entry(participant_id: ParticipantID) -> bool:
    """Take the participant off the waiting list; return whether it was
    on it."""
    result = db.session.execute(
        delete(DbTournamentWaitlistEntry).filter_by(
            participant_id=participant_id
        )
    )
    return bool(result.rowcount)


def _append_audit_log(
    action: str,
    participant_id: ParticipantID,
    initiator_id: UserID | None,
    now: datetime,
) -> None:
    append_audit_log(
        actor_user_id=initiator_id,
        subject=AuditObject(
            object_type='participant', object_id=participant_id
        ),
        action=action,
        payload={},
        created_at=now,
    )
