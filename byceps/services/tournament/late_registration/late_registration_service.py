"""
byceps.services.tournament.late_registration.late_registration_service
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Switch late registration of a tournament on and off.

It can be switched until the field of the tournament has been drawn.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from datetime import datetime

from flask_babel import gettext
from sqlalchemy import delete

from byceps.database import db
from byceps.services.party.models import PartyID
from byceps.services.tournament.field_membership import (
    is_field_managed_by_extension,
)
from byceps.services.tournament.models import AuditObject, TournamentID
from byceps.services.tournament.service_helpers import append_audit_log
from byceps.services.tournament.tournament_situation import (
    lock_tournament_for,
    TournamentAction,
)
from byceps.services.user.models import User
from byceps.util.result import Err, Ok, Result

from . import late_registration_queries
from .dbmodels import DbTournamentLateRegistration


def set_enabled(
    party_id: PartyID,
    tournament_id: TournamentID,
    enabled: bool,
    initiator: User,
) -> Result[None, str]:
    """Switch late registration of the tournament on or off."""
    lock_result = lock_tournament_for(
        party_id, tournament_id, TournamentAction.change_settings
    )
    if lock_result.is_err():
        db.session.rollback()
        return Err(lock_result.unwrap_err())

    if late_registration_queries.is_field_drawn(tournament_id):
        db.session.rollback()
        return Err(
            gettext(
                'Late registration can only be switched until the field '
                'is drawn.'
            )
        )

    if enabled and is_field_managed_by_extension(tournament_id):
        db.session.rollback()
        return Err(
            gettext(
                'A tournament with divisions or with participants from '
                'tickets has no late registration.'
            )
        )

    if enabled != late_registration_queries.is_enabled(tournament_id):
        _switch(tournament_id, enabled, initiator)
    db.session.commit()
    return Ok(None)


def _switch(
    tournament_id: TournamentID, enabled: bool, initiator: User
) -> None:
    now = datetime.utcnow()
    if enabled:
        db.session.add(DbTournamentLateRegistration(tournament_id, now))
        _log_switch(tournament_id, 'late_registration_enabled', initiator, now)
    else:
        delete_tournament_row(tournament_id)
        _log_switch(tournament_id, 'late_registration_disabled', initiator, now)


def _log_switch(
    tournament_id: TournamentID, action: str, initiator: User, now: datetime
) -> None:
    append_audit_log(
        actor_user_id=initiator.id,
        subject=AuditObject(object_type='tournament', object_id=tournament_id),
        action=action,
        payload={},
        created_at=now,
    )


def delete_tournament_row(tournament_id: TournamentID) -> None:
    db.session.execute(
        delete(DbTournamentLateRegistration).filter_by(
            tournament_id=tournament_id
        )
    )
