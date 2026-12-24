"""
byceps.services.tournament.divisions.division_service
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Create, change and delete the divisions of a tournament.

Every change locks the tournament exclusively first (like any change
of its field), then checks. The name and the position of a division
are unique per tournament; should a second action still take one at
the same time, it is refused with the same message.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from dataclasses import replace
from datetime import datetime

from flask_babel import gettext
from sqlalchemy import delete, func, select

from byceps.database import db
from byceps.services.party.models import PartyID
from byceps.services.tournament.checkin_time_rules import (
    get_checkin_times_error,
)
from byceps.services.tournament.models import AuditObject, TournamentID
from byceps.services.tournament.service_helpers import append_audit_log
from byceps.services.tournament.tournament_situation import (
    lock_tournament_for,
    TournamentAction,
)
from byceps.services.tournament.unique_commit import commit_unless_taken
from byceps.services.user.models import User
from byceps.util.result import Err, Ok, Result
from byceps.util.uuid import generate_uuid7

from .dbmodels import DbTournamentDivision, DbTournamentDivisionParticipant
from .division_locks import lock_division_of_tournament
from .division_queries import count_members, is_stage_drawn, to_division
from .models import Division, DivisionFields, DivisionID


MAX_NAME_LENGTH = 40


def create_division(
    party_id: PartyID,
    tournament_id: TournamentID,
    fields: DivisionFields,
    initiator: User,
) -> Result[Division, str]:
    """Add a division after the existing ones."""
    lock_result = _lock_tournament(party_id, tournament_id)
    if lock_result.is_err():
        return Err(lock_result.unwrap_err())

    fields_result = _check_fields(tournament_id, fields, None)
    if fields_result.is_err():
        db.session.rollback()
        return Err(fields_result.unwrap_err())
    fields = fields_result.unwrap()

    now = datetime.utcnow()
    db_division = DbTournamentDivision(
        DivisionID(generate_uuid7()),
        tournament_id,
        _next_position(tournament_id),
        fields,
        now,
    )
    db.session.add(db_division)
    _log(initiator, db_division, 'division_created', now)
    return _commit(db_division, fields.name)


def update_division(
    party_id: PartyID,
    tournament_id: TournamentID,
    division_id: DivisionID,
    fields: DivisionFields,
    initiator: User,
) -> Result[Division, str]:
    lock_result = _lock_division(party_id, tournament_id, division_id)
    if lock_result.is_err():
        return Err(lock_result.unwrap_err())
    db_division = lock_result.unwrap()

    fields_result = _check_fields(tournament_id, fields, division_id)
    if fields_result.is_err():
        db.session.rollback()
        return Err(fields_result.unwrap_err())
    fields = fields_result.unwrap()

    limit_error = _check_limit_not_below_members(db_division.id, fields)
    if limit_error is not None:
        db.session.rollback()
        return Err(limit_error)

    db_division.apply(fields)
    _log(initiator, db_division, 'division_updated', datetime.utcnow())
    return _commit(db_division, fields.name)


def delete_division(
    party_id: PartyID,
    tournament_id: TournamentID,
    division_id: DivisionID,
    initiator: User,
) -> Result[None, str]:
    """Delete the division, unless its stage has been drawn; its
    participants are then in no division."""
    lock_result = _lock_division(party_id, tournament_id, division_id)
    if lock_result.is_err():
        return Err(lock_result.unwrap_err())
    db_division = lock_result.unwrap()

    if is_stage_drawn(db_division.stage_id):
        db.session.rollback()
        return Err(
            gettext(
                'The stage of this division has been drawn. The division '
                'cannot be deleted.'
            )
        )

    _log(initiator, db_division, 'division_deleted', datetime.utcnow())
    db.session.execute(
        delete(DbTournamentDivisionParticipant).filter_by(
            division_id=db_division.id
        )
    )
    db.session.delete(db_division)
    db.session.commit()
    return Ok(None)


def _lock_tournament(
    party_id: PartyID, tournament_id: TournamentID
) -> Result[None, str]:
    lock_result = lock_tournament_for(
        party_id, tournament_id, TournamentAction.change_settings
    )
    if lock_result.is_err():
        db.session.rollback()
        return Err(lock_result.unwrap_err())
    return Ok(None)


def _lock_division(
    party_id: PartyID, tournament_id: TournamentID, division_id: DivisionID
) -> Result[DbTournamentDivision, str]:
    return lock_division_of_tournament(
        party_id, tournament_id, division_id, TournamentAction.change_settings
    )


def _check_fields(
    tournament_id: TournamentID,
    fields: DivisionFields,
    division_id: DivisionID | None,
) -> Result[DivisionFields, str]:
    name = ' '.join(fields.name.split())
    error = _get_value_error(name, fields) or _get_checkin_error(fields)
    if error is not None:
        return Err(error)
    if _is_name_taken(tournament_id, name, division_id):
        return Err(_name_taken_message())
    return Ok(replace(fields, name=name))


def _get_value_error(name: str, fields: DivisionFields) -> str | None:
    if not name or len(name) > MAX_NAME_LENGTH:
        return gettext(
            'Please enter a name of at most %(length)s characters.',
            length=MAX_NAME_LENGTH,
        )
    if fields.participant_limit is not None and fields.participant_limit < 1:
        return gettext('The participant limit must be at least 1.')
    return None


def _get_checkin_error(fields: DivisionFields) -> str | None:
    if (fields.checkin_open_at is None) != (fields.checkin_close_at is None):
        return gettext(
            'Please enter both the start and the end of the check-in.'
        )
    return get_checkin_times_error(
        fields.checkin_open_at, fields.checkin_close_at, fields.starts_at
    )


def _check_limit_not_below_members(
    division_id: DivisionID, fields: DivisionFields
) -> str | None:
    limit = fields.participant_limit
    if limit is None or count_members(division_id) <= limit:
        return None
    return gettext(
        'The division has more participants than the new limit allows.'
    )


def _is_name_taken(
    tournament_id: TournamentID, name: str, division_id: DivisionID | None
) -> bool:
    stmt = select(DbTournamentDivision.id).filter_by(
        tournament_id=tournament_id, name=name
    )
    if division_id is not None:
        stmt = stmt.filter(DbTournamentDivision.id != division_id)
    return db.session.scalar(select(stmt.exists())) or False


def _name_taken_message() -> str:
    return gettext('A division with this name already exists.')


def _next_position(tournament_id: TournamentID) -> int:
    highest = db.session.scalar(
        select(func.max(DbTournamentDivision.position)).filter_by(
            tournament_id=tournament_id
        )
    )
    return (highest or 0) + 1


def _commit(
    db_division: DbTournamentDivision, name: str
) -> Result[Division, str]:
    tournament_id = db_division.tournament_id
    division_id = db_division.id
    commit_result = commit_unless_taken(
        lambda: _is_name_taken(tournament_id, name, division_id),
        _name_taken_message,
    )
    if commit_result.is_err():
        return Err(commit_result.unwrap_err())
    return Ok(to_division(db_division))


def _log(
    initiator: User,
    db_division: DbTournamentDivision,
    action: str,
    now: datetime,
) -> None:
    append_audit_log(
        actor_user_id=initiator.id,
        subject=AuditObject(
            object_type='tournament', object_id=db_division.tournament_id
        ),
        action=action,
        payload={
            'division_id': str(db_division.id),
            'name': db_division.name,
        },
        created_at=now,
    )
