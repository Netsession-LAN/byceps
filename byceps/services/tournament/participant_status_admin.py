"""
byceps.services.tournament.participant_status_admin
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Admins set the status of a team (see `participant_admin_service`).

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from datetime import datetime

from flask_babel import gettext
from sqlalchemy import select

from byceps.database import db
from byceps.services.party.models import PartyID
from byceps.services.user.models import User
from byceps.util.result import Err, Ok, Result

from . import domain_service
from .coin_service import get_coin_name_arguments_for_party
from .dbmodels import DbTournamentParticipant
from .models import (
    AuditObject,
    Participant,
    ParticipantID,
    ParticipantStatus,
    ParticipantType,
    TournamentID,
)
from .service_helpers import append_audit_log, db_participant_to_model
from .tournament_situation import TournamentAction, lock_tournament_for


def set_participant_status(
    party_id: PartyID,
    tournament_id: TournamentID,
    participant_id: ParticipantID,
    status: ParticipantStatus,
    initiator: User,
) -> Result[Participant, str]:
    lock_result = lock_tournament_for(
        party_id, tournament_id, TournamentAction.manage_participants
    )
    if lock_result.is_err():
        return Err(lock_result.unwrap_err())

    participant_result = _find_changeable_participant(
        tournament_id, participant_id
    )
    if participant_result.is_err():
        return Err(participant_result.unwrap_err())
    db_participant = participant_result.unwrap()

    if status not in domain_service.ADMIN_SETTABLE_PARTICIPANT_STATUSES:
        return Err(
            gettext(
                'This status cannot be set directly. To withdraw, use "Remove '
                'participant" (with %(coin)s refund) or "Disqualify"; to check in, '
                'use the check-in.',
                **get_coin_name_arguments_for_party(party_id),
            )
        )
    if db_participant.type != ParticipantType.team.value:
        return Err(gettext('Only the status of a team can be set.'))

    db_participant.status = status.value

    append_audit_log(
        actor_user_id=initiator.id,
        subject=AuditObject(
            object_type='participant', object_id=participant_id
        ),
        action='participant_status_set',
        payload={'status': status.value},
        created_at=datetime.utcnow(),
    )

    db.session.commit()
    return Ok(db_participant_to_model(db_participant))


def _find_changeable_participant(
    tournament_id: TournamentID, participant_id: ParticipantID
) -> Result[DbTournamentParticipant, str]:
    db_participant = _find_db_participant(tournament_id, participant_id)
    if db_participant is None:
        return Err(_unknown_participant_message())
    if db_participant.status == ParticipantStatus.dropped.value:
        return Err(_already_withdrawn_message())

    return Ok(db_participant)


def _find_db_participant(
    tournament_id: TournamentID, participant_id: ParticipantID
) -> DbTournamentParticipant | None:
    return db.session.scalar(
        select(DbTournamentParticipant).filter_by(
            id=participant_id,
            tournament_id=tournament_id,
        )
    )


def _already_withdrawn_message() -> str:
    return gettext('The participant has already been withdrawn.')


def _unknown_participant_message() -> str:
    return gettext('Unknown participant.')
