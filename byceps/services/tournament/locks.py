"""
byceps.services.tournament.locks
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Row locks, so that actions that happen at the same time run one after
the other: lock first, then check, then write. A second action waits
for the first one, sees its outcome and is refused as it would be if it
had come later.

- The tournament row, exclusively: for everything that changes the
    structure or the field of a tournament (e.g. registrations, which
    must not overrun the participant limit).
- The tournament row, shared: for actions on a single match or
    participant. They do not block each other, but they wait for an
    action that holds the exclusive lock, and it waits for them.
- A match or participant row: for the row an action changes.
- A row of another table that is changed or deleted on its own (a
    prize, a logo, the categories of a party).
- The party row, as `FOR NO KEY UPDATE`: for the categories of a party
    (see `tournament_category_service`), as a party without categories
    has no category row to lock. Rows that only refer to the party (e.g.
    new tournaments) are not blocked.
- The coin account of a user: coins must not drop below zero across
    tournaments.

All locks are held until the transaction ends. To avoid deadlocks,
always lock in this order: tournament, stage, match, participant, coin
account.

A locked row is read anew, even if the session has loaded it before
in the same transaction: the check after the lock has to see what the
action before has written.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import select, text

from byceps.database import db
from byceps.services.user.models import UserID

from .dbmodels import (
    DbTournament,
    DbTournamentMatch,
    DbTournamentParticipant,
    DbTournamentStage,
)
from .models import MatchID, ParticipantID, StageID, TournamentID


def lock_tournament(tournament_id: TournamentID) -> DbTournament | None:
    """Lock the tournament row exclusively and return it."""
    return db.session.scalar(
        select(DbTournament)
        .filter_by(id=tournament_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )


def lock_tournament_shared(tournament_id: TournamentID) -> DbTournament | None:
    """Lock the tournament row shared and return it."""
    return db.session.scalar(
        select(DbTournament)
        .filter_by(id=tournament_id)
        .with_for_update(read=True)
        .execution_options(populate_existing=True)
    )


def lock_stage(stage_id: StageID) -> DbTournamentStage | None:
    """Lock the stage row and return it."""
    return db.session.scalar(
        select(DbTournamentStage)
        .filter_by(id=stage_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )


def lock_match(match_id: MatchID) -> DbTournamentMatch | None:
    """Lock the match row and return it."""
    return db.session.scalar(
        select(DbTournamentMatch)
        .filter_by(id=match_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )


def lock_participant(
    participant_id: ParticipantID,
) -> DbTournamentParticipant | None:
    """Lock the participant row and return it."""
    return db.session.scalar(
        select(DbTournamentParticipant)
        .filter_by(id=participant_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )


def lock_row[T](db_class: type[T], row_id: Any) -> T | None:
    """Lock a row of another table (e.g. a prize or a logo) and return
    it. Lock it after the tournament it belongs to, if any."""
    return db.session.scalar(
        select(db_class)
        .filter_by(id=row_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )


def lock_user_coins(user_id: UserID) -> None:
    """Lock the coin account of the user."""
    db.session.execute(
        text('SELECT pg_advisory_xact_lock(hashtextextended(:key, 0))'),
        {'key': f'tournament-coins:{user_id}'},
    )
