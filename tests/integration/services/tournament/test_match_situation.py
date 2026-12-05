"""
What may be done to a single match in which situation of the
tournament: results only while it runs (corrections also after it has
been completed), preparing a match (time, host, chat) also in the
draft, and nothing once it has been canceled. The refusal names the
situation; in a completed tournament, it names the decided match.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from datetime import datetime, timedelta

import pytest
from sqlalchemy import select, update

from byceps.database import db
from byceps.services.tournament import (
    match_chat_service,
    match_dispute,
    match_schedule,
    result_deletion,
    result_service,
    timers,
)
from byceps.services.tournament.dbmodels import (
    DbTournament,
    DbTournamentMatch,
    DbTournamentMatchSlot,
    DbTournamentParticipant,
)
from byceps.services.tournament.models import (
    MatchState,
    StageType,
    TournamentStatus,
)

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


NOT_RUNNING = 'Ergebnisse lassen sich nur melden, während das Turnier läuft.'
CANCELED = 'Das Turnier ist abgesagt.'
OVER = 'Abgeschlossene oder abgesagte Turniere lassen sich nicht ändern.'
HAS_RESULT = (
    'Das Match hat schon ein Ergebnis. Zum Ändern das Ergebnis korrigieren.'
)
SCORE = {'display': '1:0', 'slots': {'1': 1, '2': 0}}


@pytest.fixture
def duel(admin_app, party, admin_user, make_user, make_ticket_category):
    """A live solo duel of two players with its only match ready."""
    tournament = _create_solo_duel(
        party.id, admin_user, 'match-situation-', 'NS Match Situation'
    )
    stage = _create_stage(
        party.id,
        tournament.id,
        admin_user,
        StageType.single_elimination,
        'Final',
    )
    players = _make_users(make_user, 'NS_MatchSituation_', 2)
    _register_with_tickets(
        party.id, tournament.id, players, make_ticket_category
    )
    _publish(party.id, tournament.id, admin_user)
    (match,) = _generate_matches(party.id, tournament.id, stage.id, admin_user)
    return tournament, match, players


def _set_status(tournament, status: TournamentStatus) -> None:
    db.session.execute(
        update(DbTournament)
        .where(DbTournament.id == tournament.id)
        .values(status=status.value)
    )
    db.session.commit()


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


def _player_result(party, admin_user, tournament, match, players):
    return _report_as_player(
        party.id,
        tournament.id,
        match.id,
        players[0],
        idempotency_key='player',
        winner_slot=1,
        score=SCORE,
        ranking={},
    )


def _walkover(party, admin_user, tournament, match, players):
    return result_service.apply_walkover_result(
        party.id,
        tournament.id,
        match.id,
        admin_user,
        result_service.WalkoverSubmission(
            winner_slot=1, idempotency_key='walkover', comment='No-show.'
        ),
    )


def _dispute(party, admin_user, tournament, match, players):
    return match_dispute.open_match_dispute(
        party.id,
        tournament.id,
        match.id,
        admin_user,
        match_dispute.MatchDispute(reason_code='other', comment='Check.'),
    )


def _delete_result(party, admin_user, tournament, match, players):
    return result_deletion.delete_match_result_by_admin(
        party.id, tournament.id, match.id, admin_user
    )


def _enter_result(party, admin_user, tournament, match, players):
    return _admin_result(party, admin_user, tournament, match, 'enter')


def _reschedule(party, admin_user, tournament, match, players):
    return match_schedule.reschedule_match(
        party.id,
        tournament.id,
        match.id,
        admin_user,
        match_schedule.MatchReschedule(
            scheduled_at=datetime.utcnow() + timedelta(hours=1),
            comment='Later.',
        ),
    )


def _chat(party, admin_user, tournament, match, players):
    return match_chat_service.post_match_chat_message(
        match_chat_service.MatchChatRef(
            party_id=party.id, tournament_id=tournament.id, match_id=match.id
        ),
        players[0].id,
        'Ready?',
    )


DECIDING = {
    'player result': _player_result,
    'admin result': _enter_result,
    'walkover': _walkover,
    'dispute': _dispute,
}


@pytest.mark.parametrize('action', DECIDING.values(), ids=DECIDING.keys())
def test_a_match_is_not_decided_in_the_draft(party, admin_user, duel, action):
    tournament, match, players = duel
    _set_status(tournament, TournamentStatus.draft)

    result = action(party, admin_user, tournament, match, players)

    assert result.unwrap_err() == NOT_RUNNING


@pytest.mark.parametrize(
    'action',
    [*DECIDING.values(), _delete_result],
    ids=[*DECIDING.keys(), 'delete result'],
)
def test_a_match_is_not_decided_once_canceled(party, admin_user, duel, action):
    tournament, match, players = duel
    if action is _delete_result:
        assert _admin_result(party, admin_user, tournament, match).is_ok()
    _set_status(tournament, TournamentStatus.canceled)

    result = action(party, admin_user, tournament, match, players)

    assert result.unwrap_err() == CANCELED


@pytest.mark.parametrize(
    'action', [_reschedule, _chat], ids=['reschedule', 'chat']
)
def test_a_match_is_prepared_in_the_draft(party, admin_user, duel, action):
    tournament, match, players = duel
    _set_status(tournament, TournamentStatus.draft)

    assert action(party, admin_user, tournament, match, players).is_ok()


@pytest.mark.parametrize(
    'action', [_reschedule, _chat], ids=['reschedule', 'chat']
)
def test_a_match_is_not_prepared_once_canceled(party, admin_user, duel, action):
    tournament, match, players = duel
    _set_status(tournament, TournamentStatus.canceled)

    result = action(party, admin_user, tournament, match, players)

    assert result.unwrap_err() == OVER


CLOSED_REFUSALS = {
    'player result': (_player_result, OVER),
    'walkover': (_walkover, HAS_RESULT),
    'dispute': (
        _dispute,
        (
            'Eine Klärung ist nur bei offenen Matches möglich. Ein '
            'abgeschlossenes Ergebnis lässt sich korrigieren.'
        ),
    ),
    'delete result': (_delete_result, OVER),
    'reschedule': (
        _reschedule,
        'Abgeschlossene Matches lassen sich nicht neu ansetzen.',
    ),
    'chat': (_chat, OVER),
}


@pytest.mark.parametrize(
    ('action', 'refusal'), CLOSED_REFUSALS.values(), ids=CLOSED_REFUSALS.keys()
)
def test_after_the_end_only_the_result_is_corrected(
    party, admin_user, duel, action, refusal
):
    tournament, match, players = duel
    assert _admin_result(party, admin_user, tournament, match).is_ok()
    _set_status(tournament, TournamentStatus.closed)

    result = action(party, admin_user, tournament, match, players)

    assert result.unwrap_err() == refusal
    assert _admin_result(party, admin_user, tournament, match, 'fix').is_ok()


def test_the_timer_leaves_a_canceled_tournament_alone(party, duel):
    tournament, match, players = duel
    assert _player_result(party, None, tournament, match, players).is_ok()
    db_match = db.session.get(DbTournamentMatch, match.id)
    db_match.confirmation_deadline_at = datetime.utcnow() - timedelta(minutes=1)
    db.session.commit()
    _set_status(tournament, TournamentStatus.canceled)

    timers.run_timer_tasks(timers.CORE_TIMER_TASKS)

    db.session.expire_all()
    db_match = db.session.get(DbTournamentMatch, match.id)
    assert db_match.state == MatchState.pending_confirmation.value


def test_a_player_chats_in_a_match_that_waits_for_the_opponent(
    party, admin_user, make_user, make_ticket_category
):
    """In a double elimination, the winner of a first match may
    write in the chat of the next match while it waits for the other
    participant."""
    tournament = _create_solo_duel(
        party.id, admin_user, 'match-chat-de-', 'NS Match Chat DE'
    )
    stage = _create_stage(
        party.id,
        tournament.id,
        admin_user,
        StageType.double_elimination,
        'Main',
    )
    players = _make_users(make_user, 'NS_MatchChatDE_', 4)
    _register_with_tickets(
        party.id, tournament.id, players, make_ticket_category
    )
    _publish(party.id, tournament.id, admin_user)
    matches = _generate_matches(party.id, tournament.id, stage.id, admin_user)
    first = next(match for match in matches if match.state == MatchState.ready)
    assert _admin_result(party, admin_user, tournament, first).is_ok()
    winner = _user_in_slot(first, 1, players)
    waiting = _waiting_match_of(tournament, winner, other_than=first)

    result = match_chat_service.post_match_chat_message(
        match_chat_service.MatchChatRef(
            party_id=party.id, tournament_id=tournament.id, match_id=waiting.id
        ),
        winner.id,
        'Who is next?',
    )

    assert waiting.state == MatchState.pending.value
    assert result.is_ok()


def _user_in_slot(match, slot_no, players):
    participant_id = _slots(match.id)[slot_no]
    user_id = db.session.get(DbTournamentParticipant, participant_id).user_id
    return next(player for player in players if player.id == user_id)


def _waiting_match_of(tournament, user, *, other_than):
    db.session.expire_all()
    for db_match in db.session.scalars(
        select(DbTournamentMatch).filter_by(tournament_id=tournament.id)
    ):
        if db_match.id == other_than.id:
            continue
        for participant_id in _slots(db_match.id).values():
            db_participant = db.session.get(
                DbTournamentParticipant, participant_id
            )
            if db_participant is not None and db_participant.user_id == user.id:
                return db_match
    raise AssertionError('The winner has not moved on.')


def _slots(match_id) -> dict:
    return {
        db_slot.slot_no: db_slot.participant_id
        for db_slot in db.session.scalars(
            select(DbTournamentMatchSlot).filter_by(match_id=match_id)
        )
    }
