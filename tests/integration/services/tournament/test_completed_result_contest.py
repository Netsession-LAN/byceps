"""
The side that did not report a completed result contests it once, if
the stage allows it; not a result both sides agreed on, nor one the
admins entered, nor one whose following match (in Swiss: a later
round) has a result.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import pytest
from sqlalchemy import select, update

from byceps.database import db
from byceps.services.tournament import match_queries, result_contest
from byceps.services.tournament.dbmodels import (
    DbTournamentMatch,
    DbTournamentParticipant,
)
from byceps.services.tournament.models import MatchState, StageType
from byceps.services.tournament.result_report_mode import (
    RESULT_REPORT_MODE_BOTH_MUST_CONFIRM,
    RESULT_REPORT_MODE_WINNER_CAN_REPORT,
)

from .service_test_helpers import (
    _admin_report,
    _create_solo_duel,
    _create_stage,
    _generate_matches,
    _make_users,
    _publish,
    _register_with_tickets,
    _report_as_player,
)


SWITCH = 'completed_result_contestable'
WINNER_REPORTS = {'result_report_mode': RESULT_REPORT_MODE_WINNER_CAN_REPORT}
CONTESTABLE = {SWITCH: True, **WINNER_REPORTS}
REPORTED_OR_CONFIRMED = (
    'Deine Seite hat dieses Ergebnis gemeldet oder bestätigt.'
)


@pytest.fixture
def make_bracket(admin_app, party, admin_user, make_user, make_ticket_category):
    def _make_bracket(
        settings, count=2, stage_type=StageType.single_elimination
    ):
        tournament = _create_solo_duel(
            party.id, admin_user, 'contest-done-', 'NS Contest Done'
        )
        stage = _create_stage(
            party.id,
            tournament.id,
            admin_user,
            stage_type,
            'Main',
            {**settings, 'include_consolation_final': False},
        )
        players = _make_users(make_user, 'NS_ContestDone_', count)
        _register_with_tickets(
            party.id, tournament.id, players, make_ticket_category
        )
        _publish(party.id, tournament.id, admin_user)
        matches = _generate_matches(
            party.id, tournament.id, stage.id, admin_user
        )
        return tournament, matches, players

    return _make_bracket


def _report(party, tournament, match, player) -> None:
    assert _report_as_player(
        party.id,
        tournament.id,
        match.id,
        player,
        idempotency_key=f'play-{match.id}-{player.id}',
        winner_slot=1,
        score={'display': '2:1', 'slots': {'1': 2, '2': 1}},
        ranking={},
    ).is_ok()


def _play(party, tournament, match, players):
    """The player in slot 1 reports the win: the result is completed.
    Return the winner and the loser."""
    winner, loser = _players_of(match, players)
    _report(party, tournament, match, winner)
    assert _state(match) == MatchState.completed.value
    return winner, loser


def _players_of(match, players):
    """The players of the match, in the order of their slots."""
    slots = match_queries.get_match_slots({match.id})[match.id]
    user_id_by_participant_id = dict(
        db.session.execute(
            select(DbTournamentParticipant.id, DbTournamentParticipant.user_id)
        ).all()
    )
    by_user_id = {player.id: player for player in players}
    return [
        by_user_id[user_id_by_participant_id[slot.participant_id]]
        for slot in sorted(slots, key=lambda slot: slot.slot_no)
    ]


def _state(match) -> str:
    db.session.expire_all()
    return db.session.get(DbTournamentMatch, match.id).state


def _contest(party, tournament, match, player):
    return result_contest.contest_completed_result(
        party.id, tournament.id, match.id, player.id, 'Wrong score.'
    )


def test_the_side_that_did_not_report_contests_once(party, make_bracket):
    tournament, (match,), players = make_bracket(CONTESTABLE)
    winner, loser = _play(party, tournament, match, players)

    assert _contest(party, tournament, match, winner).unwrap_err() == (
        REPORTED_OR_CONFIRMED
    )
    assert _contest(party, tournament, match, loser).is_ok()

    db.session.expire_all()
    db_match = db.session.get(DbTournamentMatch, match.id)
    assert db_match.state == MatchState.disputed.value
    assert db_match.dispute_reason_code == 'completed_result_contested'
    assert db_match.dispute_comment == 'Wrong score.'

    db.session.execute(
        update(DbTournamentMatch)
        .where(DbTournamentMatch.id == match.id)
        .values(state=MatchState.completed.value)
    )
    db.session.commit()
    assert _contest(party, tournament, match, loser).unwrap_err() == (
        'Deine Seite hat dieses Ergebnis schon angefochten.'
    )


def test_not_a_result_both_sides_agreed_on(party, make_bracket):
    settings = {
        SWITCH: True,
        'result_report_mode': RESULT_REPORT_MODE_BOTH_MUST_CONFIRM,
    }
    tournament, (match,), players = make_bracket(settings)
    for player in players:
        _report(party, tournament, match, player)
    assert _state(match) == MatchState.completed.value

    for player in players:
        assert _contest(party, tournament, match, player).unwrap_err() == (
            REPORTED_OR_CONFIRMED
        )
    assert _state(match) == MatchState.completed.value


def test_the_stage_has_to_allow_it(party, make_bracket):
    tournament, (match,), players = make_bracket(WINNER_REPORTS)
    _, loser = _play(party, tournament, match, players)

    assert _contest(party, tournament, match, loser).unwrap_err() == (
        'Ergebnisse dieser Phase lassen sich nicht anfechten.'
    )
    assert _state(match) == MatchState.completed.value


def test_not_a_result_the_admins_entered(party, admin_user, make_bracket):
    tournament, (match,), players = make_bracket(CONTESTABLE)
    assert _admin_report(
        party.id, tournament.id, match, admin_user, 1, 'admin-done'
    ).is_ok()

    assert _contest(party, tournament, match, players[0]).unwrap_err() == (
        'Dieses Ergebnis hat die Turnierleitung entschieden.'
    )


def test_not_once_the_following_match_has_a_result(party, make_bracket):
    tournament, matches, players = make_bracket(CONTESTABLE, count=4)
    first, second, final = sorted(
        matches, key=lambda match: (match.round_no, match.match_no)
    )
    _, loser = _play(party, tournament, first, players)
    _play(party, tournament, second, players)
    assert result_contest.can_contest_completed_result(first.id, loser.id)

    _play(party, tournament, final, players)

    assert _contest(party, tournament, first, loser).unwrap_err() == (
        'Ein folgendes Match hat schon ein Ergebnis.'
    )


def test_not_once_a_later_swiss_round_has_a_result(party, make_bracket):
    settings = {**CONTESTABLE, 'swiss_threshold': 2}
    tournament, matches, players = make_bracket(
        settings, count=4, stage_type=StageType.swiss
    )
    first_round = [match for match in matches if match.round_no == 1]
    losers = [
        _play(party, tournament, match, players)[1] for match in first_round
    ]
    played = first_round[0]
    assert result_contest.can_contest_completed_result(played.id, losers[0].id)

    later_ready = [
        match
        for match in match_queries.get_matches_for_tournament(
            party.id, tournament.id
        )
        if match.round_no > 1 and match.state == MatchState.ready
    ]
    _play(party, tournament, later_ready[0], players)

    assert _contest(party, tournament, played, losers[0]).unwrap_err() == (
        'Eine spätere Runde hat schon ein Ergebnis.'
    )


def test_only_participants_contest(party, make_bracket, make_user):
    tournament, (match,), players = make_bracket(CONTESTABLE)
    _play(party, tournament, match, players)
    stranger = make_user()

    assert _contest(party, tournament, match, stranger).unwrap_err() == (
        'Nur Teilnehmer dieses Matches können sein Ergebnis anfechten.'
    )


def test_only_a_completed_result(party, make_bracket):
    tournament, (match,), players = make_bracket(CONTESTABLE)

    assert _contest(party, tournament, match, players[0]).unwrap_err() == (
        'Nur ein fertiges Ergebnis lässt sich anfechten.'
    )
