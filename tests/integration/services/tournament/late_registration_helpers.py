"""
Helpers for the tests of late registration.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from datetime import datetime, timedelta

from sqlalchemy import update

from byceps.database import db
from byceps.services.tournament import service_helpers
from byceps.services.tournament.dbmodels import (
    DbTournament,
    DbTournamentParticipant,
)
from byceps.services.tournament.late_registration import (
    late_registration_service,
)
from byceps.services.tournament.models import StageType

from .service_test_helpers import (
    _create_solo_duel,
    _create_stage,
    _give_tickets,
    _make_users,
    _publish,
    _register_users,
)


def make_late_registration_tournament(
    party, admin_user, players, *, enabled=True, **fields
):
    """Create a solo duel with a single elimination stage, register the
    players, switch late registration on if `enabled`, and start the
    tournament."""
    tournament = _create_solo_duel(
        party.id,
        admin_user,
        'tournament-late-',
        'NS Late',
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
    _register_users(party.id, tournament.id, players)
    if enabled:
        assert late_registration_service.set_enabled(
            party.id, tournament.id, True, admin_user
        ).is_ok()
    _publish(party.id, tournament.id, admin_user)
    return load_tournament(tournament.id), stage


def make_players(party, make_user, make_ticket_category, count):
    players = _make_users(make_user, 'NS_Late_', count)
    _give_tickets(party.id, players, make_ticket_category)
    return players


def end_checkin(tournament_id):
    """Give the tournament a check-in that has ended, after the
    participants so far have registered."""
    now = datetime.utcnow()
    db.session.execute(
        update(DbTournamentParticipant)
        .where(DbTournamentParticipant.tournament_id == tournament_id)
        .values(created_at=now - timedelta(hours=3))
    )
    db.session.execute(
        update(DbTournament)
        .where(DbTournament.id == tournament_id)
        .values(
            checkin_open_at=now - timedelta(hours=2),
            checkin_close_at=now - timedelta(hours=1),
        )
    )
    db.session.commit()
    return load_tournament(tournament_id)


def load_tournament(tournament_id):
    db.session.expire_all()
    return service_helpers.db_tournament_to_model(
        db.session.get(DbTournament, tournament_id)
    )
