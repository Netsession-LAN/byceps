"""
byceps.services.tournament.registration_locks
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Registrations that happen at the same time run one after the other: the
tournament row is locked (participant limit, one team per captain) and so
is the user's coin account (coins must not drop below zero across
tournaments). Both locks are held until the transaction ends.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from sqlalchemy import select, text

from byceps.database import db
from byceps.services.user.models import UserID

from .dbmodels import DbTournament
from .models import TournamentID


def lock_tournament_for_registration(tournament_id: TournamentID) -> None:
    db.session.execute(
        select(DbTournament.id).filter_by(id=tournament_id).with_for_update()
    )


def lock_user_coins(user_id: UserID) -> None:
    db.session.execute(
        text('SELECT pg_advisory_xact_lock(hashtextextended(:key, 0))'),
        {'key': f'tournament-coins:{user_id}'},
    )
