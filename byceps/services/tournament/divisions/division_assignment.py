"""
byceps.services.tournament.divisions.division_assignment
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Admins put participants into divisions one by one (for all at once,
see `division_distribution`).

A participant plays in at most one division. It can be moved as long as
neither the stage of its division nor that of the new one has been
drawn – in a draft and while the tournament runs.

An assignment locks the tournament exclusively first, like any change of the
field: an assignment and a drawing at the same time run one after the
other.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from flask_babel import gettext
from sqlalchemy import delete

from byceps.database import db
from byceps.services.party.models import PartyID
from byceps.services.tournament.locks import lock_participant
from byceps.services.tournament.models import (
    AuditObject,
    ParticipantID,
    ParticipantStatus,
    TournamentID,
)
from byceps.services.tournament.service_helpers import append_audit_log
from byceps.services.tournament.tournament_situation import (
    lock_tournament_for,
    TournamentAction,
)
from byceps.services.user.models import User
from byceps.util.result import Err, Ok, Result

from .dbmodels import DbTournamentDivisionParticipant
from .division_queries import (
    count_members,
    find_division,
    find_division_for_participant,
    is_division_drawn,
)
from .models import Division, DivisionID


@dataclass(frozen=True, kw_only=True)
class Assignment:
    participant_id: ParticipantID
    division_id: DivisionID | None  # `None`: in no division


def assign_participant(
    party_id: PartyID,
    tournament_id: TournamentID,
    assignment: Assignment,
    initiator: User,
) -> Result[None, str]:
    """Put the participant into the division, or into none."""
    lock_result = lock_tournament_for_field(party_id, tournament_id)
    if lock_result.is_err():
        return lock_result

    check_result = _check_assignment(tournament_id, assignment)
    if check_result.is_err():
        db.session.rollback()
        return check_result

    write_assignment(assignment, datetime.utcnow())
    _log(initiator, tournament_id, 'division_participant_assigned', assignment)
    db.session.commit()
    return Ok(None)


def lock_tournament_for_field(
    party_id: PartyID, tournament_id: TournamentID
) -> Result[None, str]:
    lock_result = lock_tournament_for(
        party_id, tournament_id, TournamentAction.manage_participants
    )
    if lock_result.is_err():
        db.session.rollback()
        return Err(lock_result.unwrap_err())
    return Ok(None)


def _check_assignment(
    tournament_id: TournamentID, assignment: Assignment
) -> Result[None, str]:
    participant_error = _check_participant(
        tournament_id, assignment.participant_id
    )
    if participant_error is not None:
        return Err(participant_error)

    current = find_division_for_participant(assignment.participant_id)
    if _is_drawn(current):
        return Err(
            gettext(
                'The stage of the division of this participant has been '
                'drawn. The participant cannot be moved any more.'
            )
        )

    if assignment.division_id is None:
        return Ok(None)

    return _check_move(tournament_id, current, assignment.division_id)


def _check_move(
    tournament_id: TournamentID,
    current: Division | None,
    division_id: DivisionID,
) -> Result[None, str]:
    target = find_division(tournament_id, division_id)
    if target is None:
        return Err(gettext('Unknown division.'))
    if current is not None and current.id == target.id:
        return Ok(None)
    return _check_target(target)


def _check_participant(
    tournament_id: TournamentID, participant_id: ParticipantID
) -> str | None:
    db_participant = lock_participant(participant_id)
    if (
        db_participant is None
        or db_participant.tournament_id != tournament_id
        or db_participant.status == ParticipantStatus.dropped.value
    ):
        return gettext('Unknown participant.')
    return None


def _is_drawn(division: Division | None) -> bool:
    return division is not None and is_division_drawn(division)


def _check_target(target: Division) -> Result[None, str]:
    if is_division_drawn(target):
        return Err(
            gettext(
                'The stage of this division has been drawn. Nobody can be '
                'added any more.'
            )
        )
    if is_full(target, count_members(target.id)):
        return Err(gettext('The division is full.'))
    return Ok(None)


def is_full(division: Division, member_count: int) -> bool:
    limit = division.participant_limit
    return limit is not None and member_count >= limit


def write_assignment(assignment: Assignment, now: datetime) -> None:
    db.session.execute(
        delete(DbTournamentDivisionParticipant).filter_by(
            participant_id=assignment.participant_id
        )
    )
    if assignment.division_id is not None:
        db.session.add(
            DbTournamentDivisionParticipant(
                assignment.participant_id, assignment.division_id, now
            )
        )


def _log(
    initiator: User,
    tournament_id: TournamentID,
    action: str,
    assignment: Assignment,
) -> None:
    division_id = assignment.division_id
    append_audit_log(
        actor_user_id=initiator.id,
        subject=AuditObject(
            object_type='participant', object_id=assignment.participant_id
        ),
        action=action,
        payload={
            'tournament_id': str(tournament_id),
            'division_id': str(division_id) if division_id else None,
        },
        created_at=datetime.utcnow(),
    )
