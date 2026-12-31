"""
byceps.services.tournament.notifications.match_reminders
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Remind the participants of a match that is ready to play: an admin
sends the notification "match ready" to both sides again.

Shortly after a reminder, another one for the same match is refused,
so that a double click sends it once.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from datetime import datetime, timedelta

from flask_babel import gettext
from sqlalchemy import select

from byceps.database import db
from byceps.services.party.models import PartyID
from byceps.services.tournament.dbmodels import (
    DbTournament,
    DbTournamentAuditLog,
    DbTournamentMatch,
)
from byceps.services.tournament.locks import lock_match
from byceps.services.tournament.models import (
    AuditObject,
    MatchID,
    MatchState,
    TournamentID,
    TournamentStatus,
)
from byceps.services.tournament.service_helpers import append_audit_log
from byceps.services.tournament.tournament_situation import (
    lock_tournament_of_party,
)
from byceps.services.user.models import User
from byceps.util.result import Err, Ok, Result

from .notification_service import append_match_ready_reminders


# How long after a reminder another one for the same match is refused.
REMINDER_INTERVAL = timedelta(minutes=2)

_AUDIT_ACTION = 'match_reminder_sent'


def remind_match_participants(
    party_id: PartyID,
    tournament_id: TournamentID,
    match_id: MatchID,
    initiator: User,
) -> Result[None, str]:
    """Send the notification that the match is ready to its
    participants again."""
    db_tournament = lock_tournament_of_party(
        party_id, tournament_id, shared=True
    )
    if db_tournament is None:
        return Err(gettext('Unknown tournament.'))

    db_match = lock_match(match_id)
    now = datetime.utcnow()
    refusal = _get_refusal(db_tournament, db_match, now)
    if refusal is not None:
        db.session.rollback()
        return Err(refusal)

    append_match_ready_reminders(db_tournament, db_match)
    append_audit_log(
        actor_user_id=initiator.id,
        subject=AuditObject(object_type='match', object_id=match_id),
        action='match_reminder_sent',
        payload={},
        created_at=now,
    )
    db.session.commit()
    return Ok(None)


def _get_refusal(
    db_tournament: DbTournament,
    db_match: DbTournamentMatch | None,
    now: datetime,
) -> str | None:
    if db_match is None or db_match.tournament_id != db_tournament.id:
        return gettext('Unknown match.')

    if (
        db_tournament.status != TournamentStatus.live.value
        or db_match.state != MatchState.ready.value
    ):
        return gettext(
            'Only the participants of a match that is ready to play can be '
            'reminded.'
        )

    if _was_reminded_since(db_match.id, now - REMINDER_INTERVAL):
        return gettext(
            'The participants of this match have just been reminded. Please '
            'wait a moment.'
        )

    return None


def _was_reminded_since(match_id: MatchID, since: datetime) -> bool:
    return (
        db.session.scalar(
            select(
                select(DbTournamentAuditLog.id)
                .filter_by(object_id=match_id, action=_AUDIT_ACTION)
                .filter(DbTournamentAuditLog.created_at > since)
                .exists()
            )
        )
        or False
    )
