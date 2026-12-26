"""
byceps.services.tournament.ticket_entries.entry_additions
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Enter the user of a ticket as a participant (and into the division of
the ticket's category, if any), without charging coins.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from datetime import datetime

from byceps.database import db
from byceps.services.tournament.dbmodels import DbTournamentParticipant
from byceps.services.tournament.divisions.division_assignment import (
    Assignment,
    write_assignment,
)
from byceps.services.tournament.models import (
    AuditObject,
    ParticipantID,
    ParticipantStatus,
    ParticipantType,
    Tournament,
)
from byceps.services.tournament.registration_service import (
    ensure_registration_is_registered,
)
from byceps.services.tournament.service_helpers import append_audit_log
from byceps.services.tournament.signals import participant_registered
from byceps.services.user import user_service
from byceps.services.user.models import UserID
from byceps.util.uuid import generate_uuid7

from .dbmodels import DbTournamentTicketEntry
from .reconciliation_models import Addition


def enter_user(
    tournament: Tournament,
    addition: Addition,
    initiator_id: UserID | None,
    now: datetime,
) -> ParticipantID:
    user_id = addition.user_id
    screen_name = user_service.find_screen_name(user_id)
    db_participant = DbTournamentParticipant(
        ParticipantID(generate_uuid7()),
        tournament.id,
        ParticipantType.user,
        screen_name or str(user_id),
        now,
        user_id=user_id,
        manager_user_id=user_id,
        status=ParticipantStatus.ready,
    )
    db.session.add(db_participant)
    db.session.flush()

    participant_id = db_participant.id
    db.session.add(
        DbTournamentTicketEntry(participant_id, addition.ticket_id, now)
    )
    if addition.division_id is not None:
        write_assignment(
            Assignment(
                participant_id=participant_id,
                division_id=addition.division_id,
            ),
            now,
        )
    ensure_registration_is_registered(tournament.id, user_id, created_at=now)

    _record_entry(tournament, addition, participant_id, initiator_id, now)
    return participant_id


def _record_entry(
    tournament: Tournament,
    addition: Addition,
    participant_id: ParticipantID,
    initiator_id: UserID | None,
    now: datetime,
) -> None:
    division_id = addition.division_id
    append_audit_log(
        actor_user_id=initiator_id,
        subject=AuditObject(
            object_type='participant', object_id=participant_id
        ),
        action='participant_entered_by_ticket',
        payload={
            'user_id': str(addition.user_id),
            'ticket_id': str(addition.ticket_id),
            'division_id': str(division_id) if division_id else None,
        },
        created_at=now,
    )
    participant_registered.send(
        None,
        tournament_id=tournament.id,
        user_id=addition.user_id,
        participant_id=participant_id,
        occurred_at=now,
    )
