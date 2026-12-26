"""
A captain's change to the team while the tournament goes live: it waits
for going live and is then refused as it would be if it had come later.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import pytest

from byceps.services.tournament import (
    team_captain_service,
    tournament_lifecycle_service as lifecycle,
)
from byceps.services.tournament.models import ParticipantStatus, StageType

from tests.helpers import generate_token

from .race_helpers import errors, run_between
from .service_test_helpers import (
    _assign_party_ticket_to_user,
    _create_stage,
    _create_team_duel,
    _participant_status,
)


@pytest.fixture
def teams(admin_app, party, admin_user, make_user, make_ticket_category):
    """A draft team duel of one-person teams: two ready, one forming."""
    tournament = _create_team_duel(
        party.id,
        admin_user,
        'captain-race-',
        'NS Captain Race',
        team_size=1,
        substitute_count=0,
    )
    _create_stage(
        party.id,
        tournament.id,
        admin_user,
        StageType.single_elimination,
        'SE',
        {'include_consolation_final': False},
    )
    captains, created = [], []
    for index in range(3):
        captain = make_user('NS_CaptainRace_' + generate_token())
        _assign_party_ticket_to_user(party.id, captain, make_ticket_category)
        team = team_captain_service.create_team_for_captain(
            party.id, tournament.id, captain, f'Race Team {index}'
        ).unwrap()
        if index < 2:
            assert team_captain_service.set_managed_team_ready_state(
                party.id, tournament.id, team.id, captain, ready=True
            ).is_ok()
        captains.append(captain)
        created.append(team)
    assert _participant_status(created[2].id) == ParticipantStatus.forming.value
    return tournament, captains, created


def test_a_team_set_ready_while_going_live_stays_withdrawn(
    admin_app, party, admin_user, teams
):
    tournament, captains, (_, _, forming) = teams

    outcomes = run_between(
        admin_app,
        lambda: lifecycle.publish_tournament(
            party.id, tournament.id, admin_user
        ),
        lambda: team_captain_service.set_managed_team_ready_state(
            party.id, tournament.id, forming.id, captains[2], ready=True
        ),
    )

    assert not errors(outcomes)
    published, set_ready = (outcome.value for outcome in outcomes)
    assert published.is_ok()
    assert set_ready.is_err()
    assert _participant_status(forming.id) == ParticipantStatus.dropped.value


def test_a_team_renamed_while_going_live_keeps_its_name(
    admin_app, party, admin_user, teams
):
    tournament, captains, (ready, _, _) = teams

    outcomes = run_between(
        admin_app,
        lambda: lifecycle.publish_tournament(
            party.id, tournament.id, admin_user
        ),
        lambda: team_captain_service.update_managed_team_for_captain(
            party.id,
            tournament.id,
            ready.id,
            captains[0],
            team_captain_service.TeamUpdate(name='Renamed'),
        ),
    )

    assert not errors(outcomes)
    published, renamed = (outcome.value for outcome in outcomes)
    assert published.is_ok()
    assert renamed.is_err()
    assert 'nur das Team-Logo' in renamed.unwrap_err()
    assert (
        team_captain_service.find_managed_team_for_user(
            party.id, tournament.id, captains[0].id
        ).name
        == 'Race Team 0'
    )
