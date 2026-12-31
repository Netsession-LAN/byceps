"""
Actions on a single match at the same time – with each other, with the
timer and with a change of the structure or the field – run one after
the other: the second one sees the outcome of the first and is refused
as it would be if it had come later.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from datetime import datetime, timedelta

import pytest
from sqlalchemy import func, select

from byceps.database import db
from byceps.services.tournament import (
    match_chat_service,
    match_dispute,
    participant_admin_service,
    result_deletion,
    result_service,
    stage_reset,
    timers,
    tournament_lifecycle_service as lifecycle,
)
from byceps.services.tournament.dbmodels import (
    DbTournament,
    DbTournamentAuditLog,
    DbTournamentMatch,
    DbTournamentMatchResult,
    DbTournamentMatchSlot,
    DbTournamentParticipant,
)
from byceps.services.tournament.models import (
    MatchState,
    ParticipantDisqualification,
    StageType,
    TournamentStatus,
)

from .race_helpers import count_ok, errors, run_at_once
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


SCORE = {'display': '1:0', 'slots': {'1': 1, '2': 0}}


@pytest.fixture
def duel(admin_app, party, admin_user, make_user, make_ticket_category):
    """A live solo duel of two players with its only match ready."""
    tournament = _create_solo_duel(
        party.id, admin_user, 'match-race-', 'NS Match Race'
    )
    stage = _create_stage(
        party.id,
        tournament.id,
        admin_user,
        StageType.single_elimination,
        'Final',
    )
    players = _make_users(make_user, 'NS_MatchRace_', 2)
    _register_with_tickets(
        party.id, tournament.id, players, make_ticket_category
    )
    _publish(party.id, tournament.id, admin_user)
    (match,) = _generate_matches(party.id, tournament.id, stage.id, admin_user)
    return tournament, stage, match, players


def _match(match) -> DbTournamentMatch:
    db.session.expire_all()
    return db.session.get(DbTournamentMatch, match.id)


def _audit_count(object_id, action) -> int:
    return db.session.scalar(
        select(func.count())
        .select_from(DbTournamentAuditLog)
        .filter_by(object_id=object_id, action=action)
    )


def _admin_result(party, admin_user, tournament, match, key='admin'):
    return _report_as_admin(
        party.id,
        tournament.id,
        match.id,
        admin_user,
        idempotency_key=key,
        winner_slot=1,
        score=SCORE,
        admin_comment='Decided.',
    )


def _walkover(party, admin_user, tournament, match, key):
    return result_service.apply_walkover_result(
        party.id,
        tournament.id,
        match.id,
        admin_user,
        result_service.WalkoverSubmission(
            winner_slot=1, idempotency_key=key, comment='No-show.'
        ),
    )


def _dispute(party, admin_user, tournament, match):
    return match_dispute.open_match_dispute(
        party.id,
        tournament.id,
        match.id,
        admin_user,
        match_dispute.MatchDispute(reason_code='other', comment='Check.'),
    )


def _player_report(party, tournament, match, player, key):
    return _report_as_player(
        party.id,
        tournament.id,
        match.id,
        player,
        idempotency_key=key,
        winner_slot=1,
        score=SCORE,
        ranking={},
    )


def _report_waiting_past_its_deadline(party, tournament, match, players):
    assert _player_report(party, tournament, match, players[0], 'first').is_ok()
    db_match = _match(match)
    assert db_match.state == MatchState.pending_confirmation.value
    db_match.confirmation_deadline_at = datetime.utcnow() - timedelta(minutes=1)
    db.session.commit()


def _run_timer():
    return timers.run_timer_tasks(timers.CORE_TIMER_TASKS)


def test_walkover_twice_at_once(admin_app, party, admin_user, duel):
    tournament, _, match, _ = duel

    outcomes = run_at_once(
        admin_app,
        [
            lambda: _walkover(party, admin_user, tournament, match, 'wo-1'),
            lambda: _walkover(party, admin_user, tournament, match, 'wo-2'),
        ],
    )

    assert errors(outcomes) == []
    assert count_ok(outcomes) == 1
    assert _audit_count(match.id, 'result_reported') == 1


def test_dispute_twice_at_once(admin_app, party, admin_user, duel):
    tournament, _, match, _ = duel

    outcomes = run_at_once(
        admin_app,
        [lambda: _dispute(party, admin_user, tournament, match)] * 2,
    )

    assert errors(outcomes) == []
    assert count_ok(outcomes) == 1
    assert _audit_count(match.id, 'match_disputed') == 1


@pytest.mark.parametrize('decision', ['result', 'walkover'])
def test_dispute_while_the_match_is_decided(
    admin_app, party, admin_user, duel, decision
):
    tournament, _, match, _ = duel

    def decide():
        if decision == 'result':
            return _admin_result(party, admin_user, tournament, match)
        return _walkover(party, admin_user, tournament, match, 'wo')

    outcomes = run_at_once(
        admin_app,
        [decide, lambda: _dispute(party, admin_user, tournament, match)],
    )

    assert errors(outcomes) == []
    assert outcomes[0].ok
    assert _match(match).state == MatchState.completed.value


def test_timer_while_the_opponent_confirms(admin_app, party, admin_user, duel):
    tournament, _, match, players = duel
    _report_waiting_past_its_deadline(party, tournament, match, players)

    outcomes = run_at_once(
        admin_app,
        [
            lambda: _player_report(
                party, tournament, match, players[1], 'second'
            ),
            _run_timer,
        ],
    )

    assert errors(outcomes) == []
    confirmed = outcomes[0].ok
    timed_out = _audit_count(match.id, 'result_confirmation_timed_out')
    state = _match(match).state
    if confirmed:
        assert (state, timed_out) == (MatchState.completed.value, 0)
    else:
        assert (state, timed_out) == (MatchState.needs_admin_review.value, 1)


def test_timer_twice_at_once(admin_app, party, admin_user, duel):
    tournament, _, match, players = duel
    _report_waiting_past_its_deadline(party, tournament, match, players)

    outcomes = run_at_once(admin_app, [_run_timer] * 2)

    assert errors(outcomes) == []
    assert _audit_count(match.id, 'result_confirmation_timed_out') == 1
    assert _match(match).state == MatchState.needs_admin_review.value


def test_timer_while_an_admin_decides(admin_app, party, admin_user, duel):
    tournament, _, match, players = duel
    _report_waiting_past_its_deadline(party, tournament, match, players)

    outcomes = run_at_once(
        admin_app,
        [
            lambda: _admin_result(party, admin_user, tournament, match),
            _run_timer,
        ],
    )

    assert errors(outcomes) == []
    assert outcomes[0].ok
    assert _match(match).state == MatchState.completed.value


def test_disqualifying_while_the_match_is_decided(
    admin_app, party, admin_user, duel
):
    tournament, _, match, players = duel
    participant_id = _participant_id(match, players[1])

    outcomes = run_at_once(
        admin_app,
        [
            lambda: _admin_result(party, admin_user, tournament, match),
            lambda: participant_admin_service.disqualify_participant(
                party.id,
                tournament.id,
                participant_id,
                admin_user,
                ParticipantDisqualification(
                    reason_code='cheating', comment='Caught.'
                ),
            ),
        ],
    )

    assert errors(outcomes) == []
    assert count_ok(outcomes) == 2
    # One way or the other, the admin result decides the match: a
    # disqualification after it must not send it back to review.
    assert _match(match).state == MatchState.completed.value
    assert _has_result(match)


def _participant_id(match, user):
    return db.session.scalar(
        select(DbTournamentParticipant.id)
        .join(
            DbTournamentMatchSlot,
            DbTournamentMatchSlot.participant_id == DbTournamentParticipant.id,
        )
        .filter(DbTournamentMatchSlot.match_id == match.id)
        .filter(DbTournamentParticipant.user_id == user.id)
    )


def _has_result(match) -> bool:
    db.session.expire_all()
    return (
        db.session.scalar(
            select(func.count())
            .select_from(DbTournamentMatchResult)
            .filter_by(match_id=match.id)
        )
        > 0
    )


def test_stage_reset_while_a_result_is_reported(
    admin_app, party, admin_user, duel
):
    """The match side of the race."""
    tournament, stage, match, players = duel

    outcomes = run_at_once(
        admin_app,
        [
            lambda: _player_report(party, tournament, match, players[0], 'r'),
            lambda: stage_reset.reset_stage(
                party.id, tournament.id, stage.id, admin_user
            ),
        ],
    )

    assert errors(outcomes) == []
    assert outcomes[1].ok


def test_closing_while_a_result_is_deleted(admin_app, party, admin_user, duel):
    """The match side of the race."""
    tournament, _, match, _ = duel
    assert _admin_result(party, admin_user, tournament, match).is_ok()

    outcomes = run_at_once(
        admin_app,
        [
            lambda: lifecycle.close_tournament(
                party.id, tournament.id, admin_user
            ),
            lambda: result_deletion.delete_match_result_by_admin(
                party.id, tournament.id, match.id, admin_user
            ),
        ],
    )

    assert errors(outcomes) == []
    assert count_ok(outcomes) == 1
    db.session.expire_all()
    status = db.session.get(DbTournament, tournament.id).status
    if status == TournamentStatus.closed.value:
        assert _match(match).state == MatchState.completed.value


def test_going_back_to_draft_while_a_result_is_reported(
    admin_app, party, admin_user, duel
):
    """The match side of the race."""
    tournament, _, match, _ = duel

    outcomes = run_at_once(
        admin_app,
        [
            lambda: lifecycle.unpublish_tournament(
                party.id, tournament.id, admin_user
            ),
            lambda: _admin_result(party, admin_user, tournament, match),
        ],
    )

    assert errors(outcomes) == []
    assert count_ok(outcomes) == 1
    db.session.expire_all()
    status = db.session.get(DbTournament, tournament.id).status
    assert not (status == TournamentStatus.draft.value and _has_result(match))


def test_deleting_the_tournament_while_a_player_chats(
    admin_app, party, admin_user, duel
):
    """The match side of the race."""
    tournament, _, match, players = duel
    assert lifecycle.unpublish_tournament(
        party.id, tournament.id, admin_user
    ).is_ok()
    chat = match_chat_service.MatchChatRef(
        party_id=party.id, tournament_id=tournament.id, match_id=match.id
    )

    outcomes = run_at_once(
        admin_app,
        [
            lambda: lifecycle.delete_tournament(
                party.id, tournament.id, admin_user
            ),
            lambda: match_chat_service.post_match_chat_message(
                chat, players[0].id, 'Hello?'
            ),
        ],
    )

    assert errors(outcomes) == []
    assert outcomes[0].ok


def test_both_semifinals_decided_at_once(
    admin_app, party, admin_user, make_user, make_ticket_category
):
    """Both results move a participant into the final at the same time:
    the second one waits for the first and sees its participant, so the
    final becomes ready."""
    tournament = _create_solo_duel(
        party.id, admin_user, 'semi-race-', 'NS Semi Race'
    )
    stage = _create_stage(
        party.id,
        tournament.id,
        admin_user,
        StageType.single_elimination,
        'Main',
    )
    players = _make_users(make_user, 'NS_SemiRace_', 4)
    _register_with_tickets(
        party.id, tournament.id, players, make_ticket_category
    )
    _publish(party.id, tournament.id, admin_user)
    matches = _generate_matches(party.id, tournament.id, stage.id, admin_user)
    semifinals = [match for match in matches if match.round_no == 1]
    later = [match for match in matches if match.round_no > 1]

    first, second = semifinals
    outcomes = run_at_once(
        admin_app,
        [
            lambda: _admin_result(party, admin_user, tournament, first, 's1'),
            lambda: _admin_result(party, admin_user, tournament, second, 's2'),
        ],
    )

    assert errors(outcomes) == []
    assert count_ok(outcomes) == 2
    assert {_match(match).state for match in later} == {MatchState.ready.value}
