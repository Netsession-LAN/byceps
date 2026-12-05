"""
byceps.services.tournament.tournament_admin_service
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Users that may administrate a single tournament.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from datetime import datetime

from flask_babel import gettext
from sqlalchemy import delete, select

from byceps.database import db
from byceps.services.party.models import PartyID
from byceps.services.user.models import User, UserID
from byceps.util.result import Err, Ok, Result
from byceps.util.uuid import generate_uuid7

from .dbmodels import (
    DbTournamentAdmin,
)
from .models import (
    TournamentAdminID,
    TournamentID,
)
from .models import AuditObject
from .service_helpers import (
    append_audit_log,
)
from .tournament_situation import lock_tournament_of_party


def get_tournament_admin_user_ids(tournament_id: TournamentID) -> set[UserID]:
    user_ids = db.session.scalars(
        select(DbTournamentAdmin.user_id).filter_by(tournament_id=tournament_id)
    ).all()

    return set(user_ids)


def set_tournament_admin_user_ids(
    party_id: PartyID,
    tournament_id: TournamentID,
    admin_user_ids: set[UserID],
    initiator: User,
) -> Result[set[UserID], str]:
    # Locked: two saves at the same time replace the admins one after
    # the other instead of inserting them twice.
    db_tournament = lock_tournament_of_party(party_id, tournament_id)
    if db_tournament is None:
        return Err(gettext('Unknown tournament.'))

    normalized_user_ids = set(admin_user_ids)

    db.session.execute(
        delete(DbTournamentAdmin).where(
            DbTournamentAdmin.tournament_id == tournament_id
        )
    )

    now = datetime.utcnow()
    for user_id in sorted(normalized_user_ids, key=str):
        db.session.add(
            DbTournamentAdmin(
                TournamentAdminID(generate_uuid7()),
                tournament_id,
                user_id,
                now,
            )
        )

    append_audit_log(
        actor_user_id=initiator.id,
        subject=AuditObject(object_type='tournament', object_id=tournament_id),
        action='tournament_admins_set',
        payload={
            'admin_user_ids': [
                str(user_id) for user_id in sorted(normalized_user_ids, key=str)
            ]
        },
        created_at=now,
    )

    db.session.commit()
    return Ok(normalized_user_ids)
