"""
Helpers for the tests of the waiting list.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from datetime import datetime, timedelta

from sqlalchemy import select, update

from byceps.database import db
from byceps.services.tournament import (
    registration_service,
    tournament_queries,
)
from byceps.services.tournament.dbmodels import (
    DbTournament,
    DbTournamentParticipant,
)
from byceps.services.tournament.models import StageType
from byceps.services.tournament.waitlist import (
    waitlist_queries,
    waitlist_service,
)

from .service_test_helpers import (
    _create_solo_duel,
    _create_stage,
    _give_tickets,
    _make_users,
)


def make_waitlist_tournament(
    party, admin_user, *, limit=2, enabled=True, **fields
):
    """Create a solo duel with a single elimination stage and, if
    `enabled`, a waiting list."""
    tournament = _create_solo_duel(
        party.id,
        admin_user,
        'tournament-waitlist-',
        'NS Waitlist',
        participant_limit=limit,
        **fields,
    )
    stage = _create_stage(
        party.id,
        tournament.id,
        admin_user,
        StageType.single_elimination,
        'Main',
        {'include_consolation_final': False},
    )
    if enabled:
        assert waitlist_service.set_enabled(
            party.id, tournament.id, True, admin_user
        ).is_ok()
    return tournament, stage


def make_players(party, make_user, make_ticket_category, count):
    players = _make_users(make_user, 'NS_Wait_', count)
    _give_tickets(party.id, players, make_ticket_category)
    return players


def register(party, tournament, player):
    return registration_service.register_user(
        party.id, tournament.id, player
    ).unwrap()


def field_ids(party, tournament) -> list:
    return [
        participant.id
        for participant in tournament_queries.get_participants_for_tournament(
            party.id, tournament.id
        )
    ]


def waiting_ids(tournament) -> list:
    return [
        entry.participant_id
        for entry in waitlist_queries.get_entries(tournament.id)
    ]


def participant_status(participant_id) -> str:
    return db.session.scalar(
        select(DbTournamentParticipant.status).filter_by(id=participant_id)
    )


def open_checkin(tournament_id) -> None:
    now = datetime.utcnow()
    db.session.execute(
        update(DbTournament)
        .where(DbTournament.id == tournament_id)
        .values(
            checkin_open_at=now - timedelta(minutes=5),
            checkin_close_at=now + timedelta(minutes=30),
        )
    )
    db.session.commit()


def set_limit(tournament_id, limit) -> None:
    db.session.execute(
        update(DbTournament)
        .where(DbTournament.id == tournament_id)
        .values(participant_limit=limit)
    )
    db.session.commit()
