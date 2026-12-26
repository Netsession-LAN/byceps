"""
Leaving twice at the same time – deregistering solo, leaving a team,
deregistering a team as its captain, canceling the tournament – is
accepted once and logged once; one after the other, the second one is
refused.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import pytest
from sqlalchemy import func, select, update

from byceps.database import db
from byceps.services.tournament import (
    registration_service,
    team_captain_service,
    team_invite_service,
    tournament_lifecycle_service,
)
from byceps.services.tournament.dbmodels import (
    DbTournament,
    DbTournamentAuditLog,
)

from .race_helpers import count_ok, errors, run_at_once
from .service_test_helpers import (
    _assign_party_ticket_to_user,
    _create_solo_duel,
    _create_team_duel,
    _invite_code,
)

from tests.helpers import generate_token


@pytest.fixture
def make_ticketed_user(party, make_user, make_ticket_category):
    def _make():
        user = make_user('NS_Leave_' + generate_token())
        _assign_party_ticket_to_user(party.id, user, make_ticket_category)
        return user

    return _make


def _open_for_registration(tournament) -> None:
    db.session.execute(
        update(DbTournament)
        .where(DbTournament.id == tournament.id)
        .values(registration_open=True)
    )
    db.session.commit()


def _audit_count(action) -> int:
    return db.session.scalar(
        select(func.count())
        .select_from(DbTournamentAuditLog)
        .filter_by(action=action)
    )


def _twice_at_once(admin_app, call, action):
    """Run the call twice at once; return how often the action has been
    logged by it."""
    before = _audit_count(action)
    outcomes = run_at_once(admin_app, [call, call])
    assert errors(outcomes) == []
    assert count_ok(outcomes) == 1
    return _audit_count(action) - before


def test_deregistering_twice_at_once(
    admin_app, party, admin_user, make_ticketed_user
):
    tournament = _create_solo_duel(
        party.id, admin_user, 'tournament-leave-race-', 'NS Leave Race'
    )
    _open_for_registration(tournament)
    player = make_ticketed_user()
    registration_service.register_user(party.id, tournament.id, player).unwrap()

    def deregister():
        return registration_service.deregister_user(
            party.id, tournament.id, player
        )

    assert (
        _twice_at_once(admin_app, deregister, 'participant_deregistered') == 1
    )


@pytest.mark.parametrize(
    ('leaver', 'action'),
    [
        ('member', 'team_member_left'),
        ('captain', 'team_deregistered_by_captain'),
    ],
)
def test_leaving_a_team_twice_at_once(
    admin_app, party, admin_user, make_ticketed_user, leaver, action
):
    tournament = _create_team_duel(
        party.id,
        admin_user,
        'tournament-leave-race-',
        'NS Leave Race',
        team_size=3,
        substitute_count=0,
    )
    _open_for_registration(tournament)
    captain, member = make_ticketed_user(), make_ticketed_user()
    team = team_captain_service.create_team_for_captain(
        party.id, tournament.id, captain, 'Leaving Team'
    ).unwrap()
    team_invite_service.join_team_by_invite_code(
        party.id, tournament.id, _invite_code(team.id), member
    ).unwrap()
    user = member if leaver == 'member' else captain

    def leave():
        return registration_service.deregister_user(
            party.id, tournament.id, user
        )

    assert _twice_at_once(admin_app, leave, action) == 1


def test_canceling_twice_at_once(admin_app, party, admin_user):
    tournament = _create_solo_duel(
        party.id, admin_user, 'tournament-leave-race-', 'NS Leave Race'
    )

    def cancel():
        return tournament_lifecycle_service.cancel_tournament(
            party.id, tournament.id, admin_user
        )

    assert _twice_at_once(admin_app, cancel, 'tournament_canceled') == 1
