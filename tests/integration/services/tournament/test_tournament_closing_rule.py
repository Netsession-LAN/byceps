"""
When a tournament can be completed: only while it runs, once something
has been played, and only when every match a participant is in has been
decided (also one that still waits for the opponent).

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import pytest
from sqlalchemy import update

from byceps.database import db
from byceps.services.tournament import tournament_lifecycle_service
from byceps.services.tournament.dbmodels import DbTournament, DbTournamentMatch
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
)


@pytest.fixture
def bracket(admin_app, party, admin_user, make_user, make_ticket_category):
    """A live single elimination of four players, not drawn yet."""
    tournament = _create_solo_duel(
        party.id, admin_user, 'closing-rule-', 'NS Closing Rule'
    )
    stage = _create_stage(
        party.id,
        tournament.id,
        admin_user,
        StageType.single_elimination,
        'Main',
    )
    players = _make_users(make_user, 'NS_ClosingRule_', 4)
    _register_with_tickets(
        party.id, tournament.id, players, make_ticket_category
    )
    _publish(party.id, tournament.id, admin_user)
    return tournament, stage


def _close(party, admin_user, tournament):
    return tournament_lifecycle_service.close_tournament(
        party.id, tournament.id, admin_user
    )


def test_a_draft_is_not_completed(party, admin_user, bracket):
    tournament, _ = bracket
    db.session.execute(
        update(DbTournament)
        .where(DbTournament.id == tournament.id)
        .values(status=TournamentStatus.draft.value)
    )
    db.session.commit()

    result = _close(party, admin_user, tournament)

    assert result.unwrap_err() == (
        'Nur laufende Turniere können abgeschlossen werden.'
    )


def test_a_tournament_nobody_has_played_in_is_not_completed(
    party, admin_user, bracket
):
    tournament, _ = bracket

    result = _close(party, admin_user, tournament)

    assert result.unwrap_err() == (
        'Es wurde noch nichts gespielt. Sage das Turnier stattdessen ab.'
    )


def test_a_match_waiting_for_the_opponent_is_still_open(
    party, admin_user, bracket
):
    """The winner of a semifinal waits in the final; the other
    semifinal is decided without moving anybody on (as if the result
    had been deleted downstream)."""
    tournament, stage = bracket
    matches = _generate_matches(party.id, tournament.id, stage.id, admin_user)
    first, second = [match for match in matches if match.round_no == 1]
    assert _report_as_admin(
        party.id,
        tournament.id,
        first.id,
        admin_user,
        idempotency_key='semi',
        winner_slot=1,
        score={'display': '1:0'},
        admin_comment='Decided.',
    ).is_ok()
    db.session.execute(
        update(DbTournamentMatch)
        .where(DbTournamentMatch.id == second.id)
        .values(state=MatchState.completed.value)
    )
    db.session.commit()

    result = _close(party, admin_user, tournament)

    assert result.unwrap_err().startswith('Es sind noch 2 Matches offen.')
