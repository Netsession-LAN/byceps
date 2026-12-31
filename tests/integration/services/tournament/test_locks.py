"""
Row locks are held until the transaction ends.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import pytest
from sqlalchemy import text
from sqlalchemy.exc import OperationalError

from byceps.database import db
from byceps.services.tournament import locks
from byceps.services.tournament.models import StageType

from .service_test_helpers import (
    _create_solo_duel,
    _create_stage,
    _generate_matches,
    _make_users,
    _register_with_tickets,
)


EXCLUSIVE = 'FOR UPDATE NOWAIT'
SHARED = 'FOR SHARE NOWAIT'


@pytest.fixture
def rows(admin_app, party, admin_user, make_user, make_ticket_category):
    tournament = _create_solo_duel(
        party.id, admin_user, 'tournament-locks-', 'NS Locks'
    )
    stage = _create_stage(
        party.id,
        tournament.id,
        admin_user,
        StageType.single_elimination,
        'Main Bracket',
    )
    players = _make_users(make_user, 'NS_Lock_', 2)
    _register_with_tickets(
        party.id, tournament.id, players, make_ticket_category
    )
    match = _generate_matches(party.id, tournament.id, stage.id, admin_user)[0]
    yield {
        'tournament': tournament.id,
        'stage': stage.id,
        'match': match.id,
    }
    db.session.rollback()


def _is_locked(table: str, row_id, mode: str) -> bool:
    """Try to lock the row from another connection without waiting."""
    with db.engine.connect() as connection:
        try:
            connection.execute(
                text(f'SELECT 1 FROM {table} WHERE id = :id {mode}'),  # noqa: S608
                {'id': row_id},
            )
        except OperationalError:
            return True
        finally:
            connection.rollback()
    return False


def test_tournament_lock_is_exclusive(rows):
    assert not _is_locked('tournaments', rows['tournament'], SHARED)

    db_tournament = locks.lock_tournament(rows['tournament'])

    assert db_tournament.id == rows['tournament']
    assert _is_locked('tournaments', rows['tournament'], SHARED)


def test_shared_tournament_lock_admits_other_shared_locks(rows):
    locks.lock_tournament_shared(rows['tournament'])

    assert not _is_locked('tournaments', rows['tournament'], SHARED)
    assert _is_locked('tournaments', rows['tournament'], EXCLUSIVE)


def test_stage_and_match_locks(rows):
    assert locks.lock_stage(rows['stage']).id == rows['stage']
    assert locks.lock_match(rows['match']).id == rows['match']

    assert _is_locked('tournament_stages', rows['stage'], EXCLUSIVE)
    assert _is_locked('tournament_matches', rows['match'], EXCLUSIVE)
    assert not _is_locked('tournaments', rows['tournament'], EXCLUSIVE)


def test_locks_end_with_the_transaction(rows):
    locks.lock_tournament(rows['tournament'])
    db.session.rollback()

    assert not _is_locked('tournaments', rows['tournament'], EXCLUSIVE)


def test_unknown_rows_are_not_found(rows):
    assert locks.lock_participant(rows['match']) is None
