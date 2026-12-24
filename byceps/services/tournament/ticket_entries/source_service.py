"""
byceps.services.tournament.ticket_entries.source_service
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Admins make the tickets of a category the registration for a
tournament (or for one of its divisions), and take that back.

A category is the registration for one tournament only. Only
tournaments with solo registration take participants from tickets.

The changes lock the tournament exclusively first, like any change of
its field: a reconciliation at the same time comes before or after.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from datetime import datetime

from flask_babel import gettext
from sqlalchemy import delete

from byceps.database import db
from byceps.services.party.models import PartyID
from byceps.services.ticketing import ticket_category_service
from byceps.services.ticketing.models.ticket import TicketCategoryID
from byceps.services.tournament.divisions.division_queries import (
    find_division,
)
from byceps.services.tournament.divisions.models import DivisionID
from byceps.services.tournament.models import (
    AuditObject,
    RegistrationMode,
    TournamentID,
)
from byceps.services.tournament.service_helpers import append_audit_log
from byceps.services.tournament.tournament_situation import (
    lock_tournament_for,
    TournamentAction,
)
from byceps.services.tournament.unique_commit import commit_unless_taken
from byceps.services.user.models import User
from byceps.util.result import Err, Ok, Result
from byceps.util.uuid import generate_uuid7

from .dbmodels import DbTournamentTicketSource
from .models import TicketSource, TicketSourceID
from .source_queries import is_category_assigned, to_source


def create_source(
    party_id: PartyID,
    tournament_id: TournamentID,
    ticket_category_id: TicketCategoryID,
    division_id: DivisionID | None,
    initiator: User,
) -> Result[TicketSource, str]:
    """Make the tickets of the category the registration for the
    tournament, or for the division if one is given."""
    lock_result = lock_tournament_for(
        party_id, tournament_id, TournamentAction.manage_participants
    )
    if lock_result.is_err():
        db.session.rollback()
        return Err(lock_result.unwrap_err())
    registration_mode = RegistrationMode(lock_result.unwrap().registration_mode)

    check_error = _check_source(
        party_id, registration_mode, ticket_category_id
    ) or _check_division(tournament_id, division_id)
    if check_error is not None:
        db.session.rollback()
        return Err(check_error)

    now = datetime.utcnow()
    db_source = DbTournamentTicketSource(
        TicketSourceID(generate_uuid7()),
        tournament_id,
        ticket_category_id,
        division_id,
        now,
    )
    db.session.add(db_source)
    _log(initiator, db_source, 'ticket_source_created', now)

    commit_result = commit_unless_taken(
        lambda: is_category_assigned(ticket_category_id),
        _category_assigned_message,
    )
    if commit_result.is_err():
        return Err(commit_result.unwrap_err())

    return Ok(to_source(db_source))


def _check_source(
    party_id: PartyID,
    registration_mode: RegistrationMode,
    ticket_category_id: TicketCategoryID,
) -> str | None:
    if registration_mode != RegistrationMode.solo:
        return gettext('Participants from tickets require solo registration.')

    category = ticket_category_service.find_category(ticket_category_id)
    if category is None or category.party_id != party_id:
        return gettext('Unknown ticket category.')

    if is_category_assigned(ticket_category_id):
        return _category_assigned_message()

    return None


def _check_division(
    tournament_id: TournamentID, division_id: DivisionID | None
) -> str | None:
    if division_id is None:
        return None
    if find_division(tournament_id, division_id) is None:
        return gettext('Unknown division.')
    return None


def _category_assigned_message() -> str:
    return gettext(
        'This ticket category is already the registration for a tournament.'
    )


def delete_source(
    party_id: PartyID,
    tournament_id: TournamentID,
    source_id: TicketSourceID,
    initiator: User,
) -> Result[None, str]:
    """Take the tickets of the category back as registration. The next
    reconciliation withdraws their users, unless they have been drawn."""
    lock_result = lock_tournament_for(
        party_id, tournament_id, TournamentAction.manage_participants
    )
    if lock_result.is_err():
        db.session.rollback()
        return Err(lock_result.unwrap_err())

    db_source = db.session.get(DbTournamentTicketSource, source_id)
    if db_source is None or db_source.tournament_id != tournament_id:
        db.session.rollback()
        return Err(gettext('Unknown ticket category.'))

    _log(initiator, db_source, 'ticket_source_deleted', datetime.utcnow())
    db.session.execute(delete(DbTournamentTicketSource).filter_by(id=source_id))
    db.session.commit()
    return Ok(None)


def _log(
    initiator: User,
    db_source: DbTournamentTicketSource,
    action: str,
    now: datetime,
) -> None:
    division_id = db_source.division_id
    append_audit_log(
        actor_user_id=initiator.id,
        subject=AuditObject(
            object_type='tournament', object_id=db_source.tournament_id
        ),
        action=action,
        payload={
            'ticket_category_id': str(db_source.ticket_category_id),
            'division_id': str(division_id) if division_id else None,
        },
        created_at=now,
    )
