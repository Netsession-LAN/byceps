"""
byceps.services.tournament.divisions.division_checkin
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The check-in of a division with a window of its own: how many have
checked in, and ending it now instead of at the end of the window.

The participants check in as in any tournament (see `checkin_service`);
the window of their division applies to them (see `hooks`).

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
    CheckinState,
    TournamentID,
)
from byceps.services.tournament.service_helpers import append_audit_log
from byceps.services.tournament.tournament_queries import (
    ACTIVE_PARTICIPANT_STATUS_VALUES,
)
from byceps.services.tournament.tournament_situation import TournamentAction
from byceps.services.user.models import User
from byceps.util.result import Err, Ok, Result

from .dbmodels import DbTournamentDivisionParticipant
from .division_locks import lock_division_of_tournament
from .models import Division, DivisionID


def get_division_checkin_phase(
    division: Division, now: datetime | None = None
) -> str:
    """'before', 'open', 'closed', or '' without a window of its own."""
    if not division.has_own_checkin:
        return ''
    now = now or datetime.utcnow()
    if now < division.checkin_open_at:
        return 'before'
    if now <= division.checkin_close_at:
        return 'open'
    return 'closed'


def count_division_checkins(division_id: DivisionID) -> tuple[int, int]:
    """Return (checked in, all active participants) of the division."""
    states = db.session.scalars(
        select(DbTournamentParticipant.checkin_state)
        .join(
            DbTournamentDivisionParticipant,
            DbTournamentDivisionParticipant.participant_id
            == DbTournamentParticipant.id,
        )
        .filter(DbTournamentDivisionParticipant.division_id == division_id)
        .filter(
            DbTournamentParticipant.status.in_(ACTIVE_PARTICIPANT_STATUS_VALUES)
        )
    ).all()
    return states.count(CheckinState.checked_in.value), len(states)


def end_division_checkin_now(
    party_id: PartyID,
    tournament_id: TournamentID,
    division_id: DivisionID,
    initiator: User,
) -> Result[None, str]:
    """End the check-in window of the division now.

    Locks the tournament like any change of its settings, then the
    division, then checks that its window is open.
    """
    lock_result = lock_division_of_tournament(
        party_id, tournament_id, division_id, TournamentAction.change_settings
    )
    if lock_result.is_err():
        return Err(lock_result.unwrap_err())
    db_division = lock_result.unwrap()

    now = datetime.utcnow()
    open_at = db_division.checkin_open_at
    close_at = db_division.checkin_close_at
    if open_at is None or close_at is None or not open_at <= now <= close_at:
        db.session.rollback()
        return Err(gettext('The check-in is not open right now.'))

    db_division.checkin_close_at = now
    append_audit_log(
        actor_user_id=initiator.id,
        subject=AuditObject(object_type='tournament', object_id=tournament_id),
        action='division_checkin_ended',
        payload={
            'division_id': str(division_id),
            'planned_close_at': close_at.isoformat(),
        },
        created_at=now,
    )
    db.session.commit()
    return Ok(None)
