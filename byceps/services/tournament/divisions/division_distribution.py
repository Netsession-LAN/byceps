"""
byceps.services.tournament.divisions.division_distribution
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Spread the participants that are in no division evenly over the
divisions that have not been drawn yet.

Locks the tournament exclusively first, like any change of the field.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from datetime import datetime

from flask_babel import gettext
from sqlalchemy import select

from byceps.database import db
from byceps.services.party.models import PartyID
from byceps.services.tournament.dbmodels import DbTournamentParticipant
from byceps.services.tournament.models import (
    AuditObject,
    ParticipantID,
    TournamentID,
)
from byceps.services.tournament.service_helpers import append_audit_log
from byceps.services.tournament.tournament_queries import (
    ACTIVE_PARTICIPANT_STATUS_VALUES,
)
from byceps.services.user.models import User
from byceps.util.result import Err, Ok, Result

from .division_assignment import (
    Assignment,
    is_full,
    lock_tournament_for_field,
    write_assignment,
)
from .division_queries import (
    count_members,
    get_division_ids_by_participant,
    get_divisions,
    is_division_drawn,
)
from .models import Division, DivisionID


def distribute_participants(
    party_id: PartyID, tournament_id: TournamentID, initiator: User
) -> Result[int, str]:
    """Put every active participant that is in no division into the
    open division with the fewest participants (the first of those in
    their order), as far as their limits allow. Return how many were
    put into one."""
    lock_result = lock_tournament_for_field(party_id, tournament_id)
    if lock_result.is_err():
        return Err(lock_result.unwrap_err())

    divisions = [
        division
        for division in get_divisions(tournament_id)
        if not is_division_drawn(division)
    ]
    if not divisions:
        db.session.rollback()
        return Err(gettext('There is no division that has not been drawn.'))

    now = datetime.utcnow()
    count = _assign_evenly(tournament_id, divisions, now)
    append_audit_log(
        actor_user_id=initiator.id,
        subject=AuditObject(object_type='tournament', object_id=tournament_id),
        action='division_participants_distributed',
        payload={'count': count},
        created_at=now,
    )
    db.session.commit()
    return Ok(count)


def _assign_evenly(
    tournament_id: TournamentID, divisions: list[Division], now: datetime
) -> int:
    counts = {division.id: count_members(division.id) for division in divisions}
    assigned = 0
    for participant_id in _find_unassigned_participant_ids(tournament_id):
        division = _pick_division(divisions, counts)
        if division is None:
            break
        write_assignment(
            Assignment(participant_id=participant_id, division_id=division.id),
            now,
        )
        counts[division.id] += 1
        assigned += 1
    return assigned


def _pick_division(
    divisions: list[Division], counts: dict[DivisionID, int]
) -> Division | None:
    candidates = [
        division
        for division in divisions
        if not is_full(division, counts[division.id])
    ]
    if not candidates:
        return None
    return min(
        candidates,
        key=lambda division: (counts[division.id], division.position),
    )


def _find_unassigned_participant_ids(
    tournament_id: TournamentID,
) -> list[ParticipantID]:
    assigned_ids = set(get_division_ids_by_participant(tournament_id))
    participant_ids = db.session.scalars(
        select(DbTournamentParticipant.id)
        .filter_by(tournament_id=tournament_id)
        .filter(
            DbTournamentParticipant.status.in_(ACTIVE_PARTICIPANT_STATUS_VALUES)
        )
        .order_by(
            DbTournamentParticipant.created_at, DbTournamentParticipant.id
        )
    ).all()
    return [
        participant_id
        for participant_id in participant_ids
        if participant_id not in assigned_ids
    ]
