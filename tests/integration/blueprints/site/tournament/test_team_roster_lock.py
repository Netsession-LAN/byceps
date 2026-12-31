"""
The team page once the roster is locked.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from datetime import datetime, timedelta

import pytest

from byceps.database import db
from byceps.services.tournament import (
    team_captain_service,
    team_invite_service,
)
from byceps.services.tournament.dbmodels import DbTournament

from tests.helpers import generate_token, http_client, log_in_user
from tests.integration.services.tournament.service_test_helpers import (
    _create_team_duel,
    _give_tickets,
    _invite_code,
)


LOCK_NOTICE = 'Der Team-Kader ist gesperrt.'


@pytest.mark.parametrize(
    ('lock_offset', 'is_locked'),
    [
        (None, False),
        (timedelta(hours=1), False),
        (-timedelta(hours=1), True),
    ],
)
def test_team_page_hides_roster_actions_once_locked(
    site_app,
    party,
    admin_user,
    make_user,
    make_ticket_category,
    lock_offset,
    is_locked,
):
    captain = make_user('NS_RosterPage_' + generate_token())
    _give_tickets(party.id, [captain], make_ticket_category)
    tournament = _create_team_duel(
        party.id,
        admin_user,
        'tournament-roster-page-',
        'NS Roster Page',
        team_size=2,
        substitute_count=0,
    )
    team = team_captain_service.create_team_for_captain(
        party.id, tournament.id, captain, 'Team Page'
    ).unwrap()
    db_tournament = db.session.get(DbTournament, tournament.id)
    if lock_offset is not None:
        db_tournament.roster_lock_at = datetime.utcnow() + lock_offset
    db.session.commit()

    log_in_user(captain.id)
    url = (
        f'http://www.acmecon.test/tournaments/{tournament.slug}'
        f'/teams/{team.id}/edit'
    )
    with http_client(site_app, user_id=captain.id) as client:
        response = client.get(url)

    assert response.status_code == 200
    body = response.get_data(as_text=True)
    assert (LOCK_NOTICE in body) == is_locked
    assert (_invite_code(team.id) in body) != is_locked
    assert ('name="screen_name"' in body) != is_locked


@pytest.fixture
def team_tournament(party, admin_user, make_user, make_ticket_category):
    """A team tournament with a team of a captain and a teammate, and a
    user with a ticket outside of the team."""
    users = {
        role: make_user(f'NS_RosterNav_{role}_' + generate_token())
        for role in ('captain', 'teammate', 'outsider')
    }
    _give_tickets(party.id, list(users.values()), make_ticket_category)
    tournament = _create_team_duel(
        party.id,
        admin_user,
        'tournament-roster-nav-',
        'NS Roster Nav',
        team_size=3,
        substitute_count=0,
    )
    team = team_captain_service.create_team_for_captain(
        party.id, tournament.id, users['captain'], 'Team Nav'
    ).unwrap()
    assert team_invite_service.join_team_by_invite_code(
        party.id, tournament.id, _invite_code(team.id), users['teammate']
    ).is_ok()
    return tournament, users


def _lock_roster(tournament_id) -> None:
    db_tournament = db.session.get(DbTournament, tournament_id)
    db_tournament.roster_lock_at = datetime.utcnow() - timedelta(hours=1)
    db.session.commit()


def _get_page(site_app, user, tournament, path=''):
    log_in_user(user.id)
    url = f'http://www.acmecon.test/tournaments/{tournament.slug}{path}'
    with http_client(site_app, user_id=user.id) as client:
        return client.get(url)


# Per role: the action offered before the lock and whether the lock
# takes it away.
ROLE_ACTIONS = [
    ('captain', '/unregister"', False),
    ('teammate', '/unregister"', True),
    ('outsider', '/teams/create"', True),
]


@pytest.mark.parametrize('path', ['', '/participants'])
@pytest.mark.parametrize(('role', 'action', 'is_taken_away'), ROLE_ACTIONS)
@pytest.mark.parametrize('is_locked', [False, True])
def test_pages_hide_actions_the_roster_lock_forbids(
    site_app, team_tournament, path, role, action, is_taken_away, is_locked
):
    tournament, users = team_tournament
    if is_locked:
        _lock_roster(tournament.id)

    response = _get_page(site_app, users[role], tournament, path)

    assert response.status_code == 200
    body = response.get_data(as_text=True)
    is_hidden = is_locked and is_taken_away
    assert (action in body) != is_hidden
    assert (LOCK_NOTICE in body) == is_hidden


def test_team_creation_form_is_closed_once_locked(site_app, team_tournament):
    tournament, users = team_tournament
    _lock_roster(tournament.id)

    response = _get_page(
        site_app, users['outsider'], tournament, '/teams/create'
    )

    assert response.status_code == 302
    assert response.location.endswith(f'/{tournament.slug}/participants')
