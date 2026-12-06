"""
byceps.services.tournament.match_ready
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Announce that a match of a live tournament is ready to be played.

:Copyright: 2014-2026 Jochen Kupperschmidt
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from datetime import datetime

from byceps.database import db

from .dbmodels import DbTournament, DbTournamentMatch
from .models import TournamentStatus
from .models import AuditObject
from .service_helpers import append_audit_log
from .signals import match_ready


def announce_match_ready(db_match: DbTournamentMatch) -> None:
    """Log that the match became ready and send the `match_ready` signal.

    Does nothing unless the tournament is live.
    """
    db_tournament = db.session.get(DbTournament, db_match.tournament_id)
    if db_tournament is None:
        return

    if db_tournament.status != TournamentStatus.live.value:
        return

    append_audit_log(
        actor_user_id=None,
        subject=AuditObject(object_type='match', object_id=db_match.id),
        action='match_ready',
        payload={'stage_id': str(db_match.stage_id)},
        created_at=datetime.utcnow(),
    )

    match_ready.send(None, db_match=db_match)
