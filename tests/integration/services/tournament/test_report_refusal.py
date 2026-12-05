"""
Why a participant cannot report a result, in a fixed order: the
tournament's situation, the stage (results entered by the admins), the
match's state, then the side. Disputes name the disputed and the
waiting match.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import pytest
from sqlalchemy import update

from byceps.database import db
from byceps.services.tournament import match_dispute
from byceps.services.tournament.dbmodels import (
    DbTournamentMatch,
    DbTournamentParticipant,
)
from byceps.services.tournament.models import MatchState, StageType

from .service_test_helpers import (
    _create_solo_duel,
    _create_stage,
    _generate_matches,
    _make_users,
    _matches_with_slots,
    _publish,
    _register_with_tickets,
    _report_as_player,
)


SCORE = {'display': '2:1', 'slots': {'1': 2, '2': 1}}
DECIDE = 'Die Turnierleitung entscheidet dieses Match.'
NOT_DETERMINED = 'Für dieses Match stehen noch nicht alle Teilnehmer fest.'


@pytest.fixture
def make_duel(admin_app, party, admin_user, make_user, make_ticket_category):
    def _make_duel(report_mode='both_must_confirm', count=2):
        tournament = _create_solo_duel(
            party.id, admin_user, 'report-refusal-', 'NS Report Refusal'
        )
        stage = _create_stage(
            party.id,
            tournament.id,
            admin_user,
            StageType.single_elimination,
            'Main',
            {'result_report_mode': report_mode},
        )
        players = _make_users(make_user, 'NS_ReportRefusal_', count)
        _register_with_tickets(
            party.id, tournament.id, players, make_ticket_category
        )
        _publish(party.id, tournament.id, admin_user)
        matches = _generate_matches(
            party.id, tournament.id, stage.id, admin_user
        )
        return tournament, matches, players

    return _make_duel


def _set_state(match, state: MatchState) -> None:
    db.session.execute(
        update(DbTournamentMatch)
        .where(DbTournamentMatch.id == match.id)
        .values(state=state.value)
    )
    db.session.commit()


def _report(party, tournament, match, player, winner_slot=1):
    return _report_as_player(
        party.id,
        tournament.id,
        match.id,
        player,
        idempotency_key=f'refusal-{player.id}',
        winner_slot=winner_slot,
        score=SCORE,
        ranking={},
    )


def test_the_stage_comes_before_the_state(party, make_duel):
    tournament, (match,), players = make_duel('admin_only')
    _set_state(match, MatchState.completed)

    result = _report(party, tournament, match, players[0])

    assert result.unwrap_err() == (
        'In dieser Phase tragen nur Admins die Ergebnisse ein.'
    )


@pytest.mark.parametrize(
    ('state', 'refusal'),
    [
        (MatchState.needs_admin_review, DECIDE),
        (MatchState.disputed, DECIDE),
        (MatchState.completed, 'Das Match hat schon ein Ergebnis.'),
        (MatchState.pending, NOT_DETERMINED),
    ],
)
def test_the_state_is_named(party, make_duel, state, refusal):
    tournament, (match,), players = make_duel()
    _set_state(match, state)

    result = _report(party, tournament, match, players[0])

    assert result.unwrap_err() == refusal


def _player_in_slot(party, tournament, match, players, slot_no):
    _, slots_by_match_id = _matches_with_slots(party.id, tournament.id)
    (slot,) = [
        slot for slot in slots_by_match_id[match.id] if slot.slot_no == slot_no
    ]
    db_participant = db.session.get(
        DbTournamentParticipant, slot.participant_id
    )
    (player,) = [p for p in players if p.id == db_participant.user_id]
    return player


def test_the_side_is_named_in_german(party, make_duel):
    """The text was not translated."""
    tournament, (match,), players = make_duel('winner_can_report')
    loser = _player_in_slot(party, tournament, match, players, 1)

    result = _report(party, tournament, match, loser, winner_slot=2)

    assert result.unwrap_err() == (
        'Nur der Sieger kann in dieser Phase das Ergebnis melden.'
    )


@pytest.mark.parametrize(
    ('state', 'refusal'),
    [
        (MatchState.disputed, 'Das Match ist schon angefochten.'),
        (MatchState.pending, NOT_DETERMINED),
    ],
)
def test_a_dispute_names_the_state(
    party, admin_user, make_duel, state, refusal
):
    tournament, (match,), _ = make_duel()
    _set_state(match, state)

    result = match_dispute.open_match_dispute(
        party.id,
        tournament.id,
        match.id,
        admin_user,
        match_dispute.MatchDispute(reason_code='other', comment='Check.'),
    )

    assert result.unwrap_err() == refusal
