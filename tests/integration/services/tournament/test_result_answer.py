"""
The opponent answers a reported result that waits for the confirmation:
confirming it completes the match, contesting it (with a reason) sends
it to admin review. The answer is about the version of the report the
opponent has seen.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from datetime import datetime, timedelta

import pytest

from byceps.database import db
from byceps.services.tournament import result_answer, timers
from byceps.services.tournament.dbmodels import DbTournamentMatch
from byceps.services.tournament.models import MatchState, StageType

from .race_helpers import errors, run_at_once
from .service_test_helpers import (
    _create_solo_duel,
    _create_stage,
    _generate_matches,
    _make_users,
    _publish,
    _register_with_tickets,
    _report_as_admin,
    _report_as_player,
)


SCORE = {'display': '2:1', 'slots': {'1': 2, '2': 1}}


@pytest.fixture
def waiting(admin_app, party, admin_user, make_user, make_ticket_category):
    """A live duel whose result, reported by the first player, waits for
    the second one."""
    tournament = _create_solo_duel(
        party.id, admin_user, 'result-answer-', 'NS Result Answer'
    )
    stage = _create_stage(
        party.id,
        tournament.id,
        admin_user,
        StageType.single_elimination,
        'Final',
    )
    players = _make_users(make_user, 'NS_ResultAnswer_', 2)
    _register_with_tickets(
        party.id, tournament.id, players, make_ticket_category
    )
    _publish(party.id, tournament.id, admin_user)
    (match,) = _generate_matches(party.id, tournament.id, stage.id, admin_user)
    assert _report(party, tournament, match, players[0], 'first').is_ok()
    assert _db_match(match).state == MatchState.pending_confirmation.value
    return tournament, match, players


def _report(party, tournament, match, player, key, score=SCORE):
    return _report_as_player(
        party.id,
        tournament.id,
        match.id,
        player,
        idempotency_key=key,
        winner_slot=1,
        score=score,
        ranking={},
    )


def _db_match(match) -> DbTournamentMatch:
    db.session.expire_all()
    return db.session.get(DbTournamentMatch, match.id)


def _answer(player, match, lock_version=None):
    if lock_version is None:
        lock_version = _db_match(match).lock_version
    return result_answer.ResultAnswer(
        actor_user_id=player.id, lock_version=lock_version
    )


def _confirm(party, tournament, match, player, answer=None):
    return result_answer.confirm_reported_result(
        party.id, tournament.id, match.id, answer or _answer(player, match)
    )


def _contest(party, tournament, match, player, reason='Wrong score.'):
    return result_answer.contest_reported_result(
        party.id, tournament.id, match.id, _answer(player, match), reason
    )


def test_confirming_completes_the_match(party, waiting):
    tournament, match, players = waiting

    result = _confirm(party, tournament, match, players[1])

    assert result.is_ok(), result.unwrap_err()
    assert result.unwrap().score['display'] == '2:1'
    assert _db_match(match).state == MatchState.completed.value


def test_a_replaced_report_has_to_be_looked_at_again(party, waiting):
    """The answer is about the version that was seen."""
    tournament, match, players = waiting
    seen = _answer(players[1], match)
    other_score = {'display': '3:1', 'slots': {'1': 3, '2': 1}}
    assert _report(party, tournament, match, players[0], 'fix', other_score)

    result = _confirm(party, tournament, match, players[1], seen)

    assert result.unwrap_err() == (
        'Die Meldung wurde inzwischen geändert. Bitte sieh sie dir noch '
        'einmal an.'
    )
    assert _db_match(match).state == MatchState.pending_confirmation.value


def test_contesting_sends_the_match_to_admin_review(party, waiting):
    tournament, match, players = waiting

    assert _contest(party, tournament, match, players[1]).is_ok()

    db_match = _db_match(match)
    assert db_match.state == MatchState.needs_admin_review.value
    assert db_match.dispute_reason_code == 'result_contested'
    assert db_match.dispute_comment == 'Wrong score.'
    assert db_match.confirmation_deadline_at is None


def test_contesting_needs_a_reason(party, waiting):
    tournament, match, players = waiting

    result = _contest(party, tournament, match, players[1], reason='  ')

    assert result.unwrap_err() == 'Bitte gib einen Grund an.'


def test_the_reporter_does_not_answer_the_own_report(party, waiting):
    tournament, match, players = waiting

    result = _contest(party, tournament, match, players[0])

    assert result.unwrap_err() == (
        'Die Gegenseite bestätigt oder ficht deine Meldung an.'
    )


def test_nothing_to_contest_once_decided(party, admin_user, waiting):
    tournament, match, players = waiting
    assert _report_as_admin(
        party.id,
        tournament.id,
        match.id,
        admin_user,
        idempotency_key='admin',
        winner_slot=1,
        score=SCORE,
        admin_comment='Decided.',
    ).is_ok()

    result = _contest(party, tournament, match, players[1])

    assert result.unwrap_err() == (
        'Kein gemeldetes Ergebnis wartet auf deine Bestätigung.'
    )


def test_contesting_while_the_deadline_runs_out(admin_app, party, waiting):
    """Contesting and the timer at the same time do one thing."""
    tournament, match, players = waiting
    db_match = _db_match(match)
    db_match.confirmation_deadline_at = datetime.utcnow() - timedelta(minutes=1)
    db.session.commit()
    answer = _answer(players[1], match)

    outcomes = run_at_once(
        admin_app,
        [
            lambda: result_answer.contest_reported_result(
                party.id, tournament.id, match.id, answer, 'Wrong.'
            ),
            lambda: timers.run_timer_tasks(timers.CORE_TIMER_TASKS),
        ],
    )

    assert errors(outcomes) == []
    db_match = _db_match(match)
    assert db_match.state == MatchState.needs_admin_review.value
    expected_reason = (
        'result_contested' if outcomes[0].ok else 'confirmation_timeout'
    )
    assert db_match.dispute_reason_code == expected_reason
