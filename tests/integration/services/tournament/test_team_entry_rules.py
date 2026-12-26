"""
Joining an existing team is bound to the roster lock, not to the
registration deadline. A participant locked by an admin is frozen
for its players. The site says "registration open" only if one
can register now.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from datetime import datetime, timedelta

import pytest
from sqlalchemy import select, update

from byceps.database import db
from byceps.services.tournament import (
    registration_service,
    team_captain_service,
    team_invite_service,
    tournament_service,
)
from byceps.services.tournament.blueprints.site.common import (
    build_public_tournament_status,
)
from byceps.services.tournament.dbmodels import (
    DbTournament,
    DbTournamentParticipant,
)
from byceps.services.tournament.models import ParticipantStatus

from .service_test_helpers import (
    _assign_party_ticket_to_user,
    _create_team_duel,
)

from tests.helpers import generate_token


@pytest.fixture
def make_team(admin_app, party, admin_user, make_user, make_ticket_category):
    """Return a factory: a team tournament (size 3) with a team of its
    captain; return the tournament, the team, its invite code and a
    function that makes a user with a ticket."""

    def _ticketed_user():
        user = make_user('TeamRules_' + generate_token())
        _assign_party_ticket_to_user(party.id, user, make_ticket_category)
        return user

    def _make():
        tournament = _create_team_duel(
            party.id,
            admin_user,
            'team-rules-',
            'Team Rules',
            team_size=3,
            substitute_count=0,
        )
        db.session.execute(
            update(DbTournament)
            .where(DbTournament.id == tournament.id)
            .values(registration_open=True)
        )
        db.session.commit()
        captain = _ticketed_user()
        team = team_captain_service.create_team_for_captain(
            party.id, tournament.id, captain, 'Rules Team'
        ).unwrap()
        invite_code = db.session.scalar(
            select(DbTournamentParticipant.invite_code).filter_by(id=team.id)
        )
        return tournament, team, captain, invite_code, _ticketed_user

    return _make


def _set_times(tournament_id, **values) -> None:
    db.session.execute(
        update(DbTournament)
        .where(DbTournament.id == tournament_id)
        .values(**values)
    )
    db.session.commit()


def _deadline_passed(tournament_id, *, roster_lock_in) -> None:
    now = datetime.utcnow()
    _set_times(
        tournament_id,
        registration_deadline=now - timedelta(hours=1),
        roster_lock_at=now + roster_lock_in,
    )


def test_joining_a_team_after_the_deadline_until_the_roster_lock(
    party, make_team
):
    tournament, _, _, invite_code, ticketed_user = make_team()
    _deadline_passed(tournament.id, roster_lock_in=timedelta(hours=1))

    joined = team_invite_service.join_team_by_invite_code(
        party.id, tournament.id, invite_code, ticketed_user()
    )
    new_team = team_captain_service.create_team_for_captain(
        party.id, tournament.id, ticketed_user(), 'Late Team'
    )

    assert joined.is_ok(), joined
    assert new_team.is_err()


def test_joining_a_team_after_the_roster_lock_is_refused(party, make_team):
    tournament, _, _, invite_code, ticketed_user = make_team()
    _deadline_passed(tournament.id, roster_lock_in=timedelta(hours=-1))

    joined = team_invite_service.join_team_by_invite_code(
        party.id, tournament.id, invite_code, ticketed_user()
    )

    assert joined.is_err()


def test_a_locked_team_is_frozen_for_its_players(party, make_team):
    tournament, team, captain, invite_code, ticketed_user = make_team()
    mate = ticketed_user()
    assert team_invite_service.join_team_by_invite_code(
        party.id, tournament.id, invite_code, mate
    ).is_ok()
    db.session.execute(
        update(DbTournamentParticipant)
        .where(DbTournamentParticipant.id == team.id)
        .values(status=ParticipantStatus.locked.value)
    )
    db.session.commit()

    results = {
        'join': team_invite_service.join_team_by_invite_code(
            party.id, tournament.id, invite_code, ticketed_user()
        ),
        'leave': registration_service.deregister_user(
            party.id, tournament.id, mate
        ),
        'withdraw': registration_service.deregister_user(
            party.id, tournament.id, captain
        ),
        'ready': team_captain_service.set_managed_team_ready_state(
            party.id, tournament.id, team.id, captain, ready=True
        ),
        'new code': team_invite_service.regenerate_team_invite_code_for_manager(
            party.id, tournament.id, team.id, captain
        ),
    }

    assert {name for name, result in results.items() if result.is_ok()} == set()
    status = db.session.scalar(
        select(DbTournamentParticipant.status).filter_by(id=team.id)
    )
    assert status == ParticipantStatus.locked.value


def test_registration_is_shown_open_only_if_one_can_register(party, make_team):
    tournament, *_ = make_team()

    before = build_public_tournament_status(
        tournament_service.find_tournament_for_party(party.id, tournament.id)
    )
    _deadline_passed(tournament.id, roster_lock_in=timedelta(hours=1))
    after = build_public_tournament_status(
        tournament_service.find_tournament_for_party(party.id, tournament.id)
    )

    assert before['class_name'].endswith('status-registration-open')
    assert after['class_name'].endswith('status-registration-closed')
