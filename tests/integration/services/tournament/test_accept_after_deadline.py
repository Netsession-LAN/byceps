"""
A report the opponent did not answer in time stands if the stage says
so; otherwise the admins decide.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from datetime import datetime, timedelta

import pytest
from sqlalchemy import select

from byceps.database import db
from byceps.services.tournament import timers
from byceps.services.tournament.dbmodels import (
    DbTournamentAuditLog,
    DbTournamentMatch,
)
from byceps.services.tournament.models import MatchState, StageType

from .service_test_helpers import (
    _create_solo_duel,
    _create_stage,
    _generate_matches,
    _make_users,
    _publish,
    _register_with_tickets,
    _report_as_player,
)


def _overdue_report(
    party, admin_user, make_user, make_ticket_category, settings
):
    tournament = _create_solo_duel(
        party.id, admin_user, 'accept-deadline-', 'NS Accept Deadline'
    )
    stage = _create_stage(
        party.id,
        tournament.id,
        admin_user,
        StageType.single_elimination,
        'Main',
        settings,
    )
    players = _make_users(make_user, 'NS_AcceptDeadline_', 2)
    _register_with_tickets(
        party.id, tournament.id, players, make_ticket_category
    )
    _publish(party.id, tournament.id, admin_user)
    (match,) = _generate_matches(party.id, tournament.id, stage.id, admin_user)
    for player in players:
        result = _report_as_player(
            party.id,
            tournament.id,
            match.id,
            player,
            idempotency_key=f'deadline-{player.id}',
            winner_slot=1,
            score={'display': '2:1', 'slots': {'1': 2, '2': 1}},
            ranking={},
        )
        if result.is_ok():
            break
    db_match = db.session.get(DbTournamentMatch, match.id)
    assert db_match.state == MatchState.pending_confirmation.value
    db_match.confirmation_deadline_at = datetime.utcnow() - timedelta(minutes=1)
    db.session.commit()
    return match


def _actions(match) -> list[str]:
    return list(
        db.session.scalars(
            select(DbTournamentAuditLog.action)
            .filter_by(object_id=match.id)
            .order_by(DbTournamentAuditLog.created_at)
        ).all()
    )


@pytest.mark.parametrize(
    ('settings', 'state', 'action'),
    [
        (
            {'accept_report_after_deadline': True},
            MatchState.completed,
            'result_accepted_after_deadline',
        ),
        ({}, MatchState.needs_admin_review, 'result_confirmation_timed_out'),
    ],
)
def test_an_unanswered_report_after_the_deadline(
    admin_app,
    party,
    admin_user,
    make_user,
    make_ticket_category,
    settings,
    state,
    action,
):
    match = _overdue_report(
        party, admin_user, make_user, make_ticket_category, settings
    )

    timers.run_timer_tasks(timers.CORE_TIMER_TASKS)

    db.session.expire_all()
    db_match = db.session.get(DbTournamentMatch, match.id)
    assert db_match.state == state.value
    assert db_match.confirmation_deadline_at is None
    assert _actions(match)[-1] == action
