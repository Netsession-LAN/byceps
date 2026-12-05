"""
byceps.services.tournament.checkin_ending
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

End the check-in now instead of at the end of the window: everybody is
there, so the matches can be drawn without waiting. The end of the
window is set to now; participants that have not checked in miss it
like at the planned end.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from datetime import datetime

from flask_babel import gettext

from byceps.database import db
from byceps.services.party.models import PartyID
from byceps.services.user.models import User
from byceps.util.result import Err, Ok, Result

from .checkin_service import CheckinPhase, get_checkin_phase
from .field_membership import close_field
from .models import AuditObject, Tournament, TournamentID
from .service_helpers import append_audit_log, db_tournament_to_model
from .tournament_situation import lock_tournament_for, TournamentAction


def end_checkin_now(
    party_id: PartyID, tournament_id: TournamentID, initiator: User
) -> Result[Tournament, str]:
    """End the tournament's check-in window now.

    Locks the tournament like any change of its settings, then checks
    that the window is open.
    """
    lock_result = lock_tournament_for(
        party_id, tournament_id, TournamentAction.change_settings
    )
    if lock_result.is_err():
        db.session.rollback()
        return Err(lock_result.unwrap_err())
    db_tournament = lock_result.unwrap()

    now = datetime.utcnow()
    tournament = db_tournament_to_model(db_tournament)
    if get_checkin_phase(tournament, now) != CheckinPhase.open:
        db.session.rollback()
        return Err(gettext('The check-in is not open right now.'))

    planned_close_at = db_tournament.checkin_close_at
    db_tournament.checkin_close_at = now
    db_tournament.updated_at = now
    append_audit_log(
        actor_user_id=initiator.id,
        subject=AuditObject(object_type='tournament', object_id=tournament_id),
        action='tournament_checkin_ended',
        payload={'planned_close_at': planned_close_at.isoformat()},
        created_at=now,
    )
    close_field(db_tournament_to_model(db_tournament))
    db.session.commit()

    return Ok(db_tournament_to_model(db_tournament))
