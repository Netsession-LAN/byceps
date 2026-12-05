"""
Checks of extensions are asked about reported and entered results, but
not about walkovers.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import pytest

from byceps.services.tournament import result_checks, result_service
from byceps.services.tournament.models import StageType

from .service_test_helpers import (
    _create_solo_duel,
    _create_stage,
    _generate_matches,
    _publish,
    _register_with_tickets,
    _report_as_admin,
    _report_as_player,
)

from tests.helpers import generate_token


SCORE = {'display': '2:0', 'slots': {'1': 2, '2': 0}}


@pytest.fixture
def asked(monkeypatch):
    """Register a check that refuses every result and notes what it was
    asked about."""
    asked = []

    def check(result):
        asked.append(result)
        return 'Refused by the check.'

    monkeypatch.setattr(result_checks, '_checks', [check])
    return asked


@pytest.fixture
def live_match(party, admin_user, user, make_user, make_ticket_category):
    opponent = make_user('NS_Check_' + generate_token())
    tournament = _create_solo_duel(
        party.id, admin_user, 'tournament-check-', 'NS Check'
    )
    stage = _create_stage(
        party.id,
        tournament.id,
        admin_user,
        StageType.single_elimination,
        'Main',
    )
    _register_with_tickets(
        party.id, tournament.id, [user, opponent], make_ticket_category
    )
    _publish(party.id, tournament.id, admin_user)
    match = _generate_matches(party.id, tournament.id, stage.id, admin_user)[0]
    return tournament, stage, match


def test_check_refuses_report_of_a_player(admin_app, asked, live_match, user):
    tournament, stage, match = live_match

    result = _report_as_player(
        tournament.party_id,
        tournament.id,
        match.id,
        user,
        idempotency_key='check-player',
        winner_slot=1,
        score=SCORE,
    )

    assert result.unwrap_err() == 'Refused by the check.'
    assert len(asked) == 1
    assert asked[0].match.id == match.id
    assert asked[0].match.stage_id == stage.id
    assert asked[0].stage.id == stage.id
    assert asked[0].score == SCORE
    assert not asked[0].by_admin


def test_check_refuses_result_of_an_admin(
    admin_app, asked, live_match, admin_user
):
    tournament, _, match = live_match

    result = _report_as_admin(
        tournament.party_id,
        tournament.id,
        match.id,
        admin_user,
        idempotency_key='check-admin',
        winner_slot=1,
        score=SCORE,
        admin_comment='Entered',
    )

    assert result.unwrap_err() == 'Refused by the check.'
    assert asked[0].by_admin


def test_check_is_not_asked_about_a_walkover(
    admin_app, asked, live_match, admin_user
):
    tournament, _, match = live_match

    result = result_service.apply_walkover_result(
        tournament.party_id,
        tournament.id,
        match.id,
        admin_user,
        result_service.WalkoverSubmission(
            winner_slot=1, idempotency_key='check-walkover', comment='No show'
        ),
    )

    assert result.is_ok()
    assert asked == []


def test_without_check_the_result_is_stored(
    admin_app, monkeypatch, live_match, user
):
    monkeypatch.setattr(result_checks, '_checks', [])
    tournament, _, match = live_match

    result = _report_as_player(
        tournament.party_id,
        tournament.id,
        match.id,
        user,
        idempotency_key='check-none',
        winner_slot=1,
        score=SCORE,
    )

    assert result.is_ok()
