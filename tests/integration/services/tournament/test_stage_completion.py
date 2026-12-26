"""
The action that completes the last match of a stage announces the stage
again after its commit.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from sqlalchemy import func, select

from byceps.database import db
from byceps.services.tournament.dbmodels import DbTournamentMatch
from byceps.services.tournament.models import StageType
from byceps.services.tournament.signals import stage_completed_committed

from .service_test_helpers import (
    _complete_ready_matches,
    _create_solo_duel,
    _create_stage,
    _generate_matches,
    _make_users,
    _publish,
    _register_with_tickets,
)


def test_completed_stage_is_announced_after_the_commit(
    admin_app, party, admin_user, make_user, make_ticket_category
):
    tournament = _create_solo_duel(
        party.id, admin_user, 'tournament-completion-', 'NS Completion'
    )
    stage = _create_stage(
        party.id,
        tournament.id,
        admin_user,
        StageType.single_elimination,
        'Bracket',
    )
    players = _make_users(make_user, 'NS_Compl_', 4)
    _register_with_tickets(
        party.id, tournament.id, players, make_ticket_category
    )
    _publish(party.id, tournament.id, admin_user)
    _generate_matches(party.id, tournament.id, stage.id, admin_user)

    announced = []

    def receiver(sender, **kwargs):
        announced.append(
            (kwargs['stage_id'], _count_open_matches_seen_by_others(stage.id))
        )

    stage_completed_committed.connect(receiver)
    try:
        _complete_ready_matches(
            party.id, tournament.id, admin_user, excluded_match_ids=set()
        )
    finally:
        stage_completed_committed.disconnect(receiver)

    # once, for the last match, and stored already
    assert announced == [(stage.id, 0)]


def _count_open_matches_seen_by_others(stage_id) -> int:
    """Count the open matches of the stage on a connection of its own,
    which sees only what is committed."""
    with db.engine.connect() as connection:
        return connection.scalar(
            select(func.count(DbTournamentMatch.id))
            .filter_by(stage_id=stage_id)
            .filter(DbTournamentMatch.state != 'completed')
        )
