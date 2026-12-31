"""
A match that waits for the admins keeps both reports and its reason;
an admin takes one report over with a single click, without a comment.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from datetime import datetime, timedelta

import pytest

from byceps.database import db
from byceps.services.tournament import result_takeover, timers
from byceps.services.tournament.dbmodels import DbTournamentMatch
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


FIRST = {'display': '2:1', 'slots': {'1': 2, '2': 1}}
SECOND = {'display': '0:2', 'slots': {'1': 0, '2': 2}}


@pytest.fixture
def duel(admin_app, party, admin_user, make_user, make_ticket_category):
    tournament = _create_solo_duel(
        party.id, admin_user, 'result-takeover-', 'NS Result Takeover'
    )
    stage = _create_stage(
        party.id,
        tournament.id,
        admin_user,
        StageType.single_elimination,
        'Final',
    )
    players = _make_users(make_user, 'NS_ResultTakeover_', 2)
    _register_with_tickets(
        party.id, tournament.id, players, make_ticket_category
    )
    _publish(party.id, tournament.id, admin_user)
    (match,) = _generate_matches(party.id, tournament.id, stage.id, admin_user)
    return tournament, match, players


def _report(party, tournament, match, player, winner_slot, score):
    result = _report_as_player(
        party.id,
        tournament.id,
        match.id,
        player,
        idempotency_key=f'{player.id}-{score["display"]}',
        winner_slot=winner_slot,
        score=score,
        ranking={},
    )
    assert result.is_ok(), result.unwrap_err()


def _db_match(match) -> DbTournamentMatch:
    db.session.expire_all()
    return db.session.get(DbTournamentMatch, match.id)


@pytest.fixture
def contradicting(party, duel):
    """Both players have reported, each one as the winner."""
    tournament, match, players = duel
    _report(party, tournament, match, players[0], 1, FIRST)
    _report(party, tournament, match, players[1], 2, SECOND)
    return tournament, match, players


def test_both_contradicting_reports_are_kept(contradicting):
    _, match, players = contradicting

    reports = result_takeover.get_open_reports(match.id)

    db_match = _db_match(match)
    assert db_match.state == MatchState.needs_admin_review.value
    assert db_match.dispute_reason_code == 'conflicting_reports'
    assert [(r.actor_user_id, r.score['display']) for r in reports] == [
        (players[0].id, '2:1'),
        (players[1].id, '0:2'),
    ]


def test_an_admin_takes_over_a_report_without_a_comment(
    party, admin_user, contradicting
):
    """The first report, although the second one is stored."""
    tournament, match, _ = contradicting
    first = result_takeover.get_open_reports(match.id)[0]

    result = result_takeover.accept_reported_result(
        party.id, tournament.id, match.id, admin_user, first.id
    )

    assert result.is_ok(), result.unwrap_err()
    assert result.unwrap().winner_slot == 1
    assert result.unwrap().score['display'] == '2:1'
    assert _db_match(match).state == MatchState.completed.value
    assert result_takeover.get_open_reports(match.id) == []


def test_a_decided_report_is_not_taken_over_again(
    party, admin_user, contradicting
):
    tournament, match, _ = contradicting
    first, second = result_takeover.get_open_reports(match.id)
    assert result_takeover.accept_reported_result(
        party.id, tournament.id, match.id, admin_user, first.id
    ).is_ok()

    result = result_takeover.accept_reported_result(
        party.id, tournament.id, match.id, admin_user, second.id
    )

    assert result.unwrap_err() == (
        'Diese Meldung wartet nicht mehr auf eine Entscheidung.'
    )


def test_the_deadline_is_the_reason_after_the_timer(party, duel):
    tournament, match, players = duel
    _report(party, tournament, match, players[0], 1, FIRST)
    db_match = _db_match(match)
    db_match.confirmation_deadline_at = datetime.utcnow() - timedelta(minutes=1)
    db.session.commit()

    timers.run_timer_tasks(timers.CORE_TIMER_TASKS)

    db_match = _db_match(match)
    assert db_match.dispute_reason_code == 'confirmation_timeout'
    assert len(result_takeover.get_open_reports(match.id)) == 1
