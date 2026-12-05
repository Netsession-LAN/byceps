"""
The team pages of an ended tournament name the end.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import pytest
from sqlalchemy import update

from byceps.database import db
from byceps.services.tournament import team_captain_service, team_invite_service
from byceps.services.tournament.dbmodels import DbTournament
from byceps.services.tournament.models import TournamentStatus

from tests.helpers import generate_token, http_client, log_in_user
from tests.integration.services.tournament.service_test_helpers import (
    _create_team_duel,
    _give_tickets,
    _invite_code,
)


OVER = 'Abgeschlossene oder abgesagte Turniere lassen sich nicht ändern.'
NOT_EDITABLE = 'Team kann aktuell nicht bearbeitet werden.'


@pytest.fixture
def team_tournament(party, admin_user, make_user, make_ticket_category):
    """A team tournament with a team of a captain and a teammate."""
    users = {
        role: make_user(f'NS_TeamSit_{role}_' + generate_token())
        for role in ('captain', 'teammate')
    }
    _give_tickets(party.id, list(users.values()), make_ticket_category)
    tournament = _create_team_duel(
        party.id,
        admin_user,
        'tournament-team-situation-',
        'NS Team Situation',
        team_size=2,
        substitute_count=0,
    )
    team = team_captain_service.create_team_for_captain(
        party.id, tournament.id, users['captain'], 'Team Situation'
    ).unwrap()
    assert team_invite_service.join_team_by_invite_code(
        party.id, tournament.id, _invite_code(team.id), users['teammate']
    ).is_ok()
    return tournament, team, users


def _set_status(tournament, status: TournamentStatus) -> None:
    db.session.execute(
        update(DbTournament)
        .where(DbTournament.id == tournament.id)
        .values(status=status.value)
    )
    db.session.commit()


def _request(site_app, user, method, url):
    log_in_user(user.id)
    with http_client(site_app, user_id=user.id) as client:
        response = client.open(url, method=method, data={'name': 'Renamed'})
        with client.session_transaction() as session:
            flashes = [
                str(message['text'])
                for _, message in session.pop('_flashes', [])
            ]
    return response, flashes


def _team_url(tournament, team, action):
    return (
        f'http://www.acmecon.test/tournaments/{tournament.slug}'
        f'/teams/{team.id}/{action}'
    )


@pytest.mark.parametrize(
    ('method', 'action'), [('GET', 'edit'), ('POST', 'update')]
)
@pytest.mark.parametrize(
    'status', [TournamentStatus.closed, TournamentStatus.canceled]
)
def test_team_of_an_ended_tournament(
    site_app, team_tournament, method, action, status
):
    tournament, team, users = team_tournament
    _set_status(tournament, status)

    response, flashes = _request(
        site_app, users['captain'], method, _team_url(tournament, team, action)
    )

    assert response.status_code == 302
    assert flashes == [OVER]


def test_team_edited_by_a_member_who_does_not_manage_it(
    site_app, team_tournament
):
    tournament, team, users = team_tournament

    response, flashes = _request(
        site_app, users['teammate'], 'GET', _team_url(tournament, team, 'edit')
    )

    assert response.status_code == 302
    assert flashes == [NOT_EDITABLE]
