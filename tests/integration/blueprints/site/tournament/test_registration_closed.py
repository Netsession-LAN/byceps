"""
The tournament page says when the registration is closed, and the page
to create or join a team appears only if the user could enter.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import html

from byceps.services.ticketing import (
    ticket_creation_service,
    ticket_user_management_service,
)
from byceps.services.tournament import (
    registration_service,
    stage_service,
    team_captain_service,
    tournament_lifecycle_service,
    tournament_service,
)
from byceps.services.tournament.models import (
    RegistrationMode,
    StageType,
    TournamentMode,
)
from byceps.services.tournament.tourney_tournament_fields import (
    TournamentFieldValues,
)

from tests.helpers import generate_token, http_client, log_in_user


BASE_URL = 'http://www.acmecon.test/tournaments'
CLOSED = 'Die Anmeldung ist geschlossen.'


def _create(party, admin_user, registration_mode):
    tournament = tournament_service.create_tournament(
        party.id,
        'tournament-reg-closed-' + generate_token().lower(),
        admin_user,
        TournamentFieldValues(
            title='NS Registration Closed',
            mode=TournamentMode.duel,
            registration_mode=registration_mode,
            team_size=None if registration_mode == RegistrationMode.solo else 2,
            substitute_count=(
                None if registration_mode == RegistrationMode.solo else 0
            ),
        ),
    ).unwrap()
    stage_service.create_stage(
        party.id,
        tournament.id,
        stage_service.StageDetails(
            type=StageType.single_elimination, name='SE', settings={}
        ),
        admin_user,
    ).unwrap()
    return tournament


def _player_with_ticket(party, make_user, make_ticket_category):
    player = make_user('NS_RegClosed_' + generate_token())
    category = make_ticket_category(party.id, 'NS-Ticket-' + generate_token())
    ticket = ticket_creation_service.create_ticket(category, player)
    ticket_user_management_service.appoint_user(ticket.id, player, player)
    return player


def _get(site_app, user, path):
    log_in_user(user.id)
    with http_client(site_app, user_id=user.id) as client:
        return client.get(f'{BASE_URL}/{path}')


def test_a_running_tournament_says_the_registration_is_closed(
    site_app, party, admin_user, make_user, make_ticket_category
):
    tournament = _create(party, admin_user, RegistrationMode.solo)
    players = [
        _player_with_ticket(party, make_user, make_ticket_category)
        for _ in range(3)
    ]
    for player in players[:2]:
        registration_service.register_user(
            party.id, tournament.id, player
        ).unwrap()

    page = _get(site_app, players[2], tournament.slug)
    assert CLOSED not in html.unescape(page.get_data(as_text=True))

    tournament_lifecycle_service.publish_tournament(
        party.id, tournament.id, admin_user
    ).unwrap()

    late = html.unescape(
        _get(site_app, players[2], tournament.slug).get_data(as_text=True)
    )
    assert CLOSED in late
    registered = html.unescape(
        _get(site_app, players[0], tournament.slug).get_data(as_text=True)
    )
    assert CLOSED not in registered


def test_the_team_page_is_not_offered_without_a_ticket(
    site_app, party, admin_user, make_user
):
    tournament = _create(party, admin_user, RegistrationMode.team)
    user = make_user('NS_RegNoTicket_' + generate_token())

    response = _get(site_app, user, f'{tournament.slug}/teams/create')

    assert response.status_code == 302
    assert response.location.endswith(f'/{tournament.slug}/participants')


def test_a_captain_is_sent_to_the_own_team_with_a_message(
    site_app, party, admin_user, make_user, make_ticket_category
):
    """A captain cannot create a second team."""
    tournament = _create(party, admin_user, RegistrationMode.team)
    captain = _player_with_ticket(party, make_user, make_ticket_category)
    team = team_captain_service.create_team_for_captain(
        party.id, tournament.id, captain, 'Team ' + generate_token(6)
    ).unwrap()

    log_in_user(captain.id)
    with http_client(site_app, user_id=captain.id) as client:
        response = client.get(f'{BASE_URL}/{tournament.slug}/teams/create')
        with client.session_transaction() as session:
            flashes = session.pop('_flashes', [])

    assert response.status_code == 302
    assert response.location.endswith(f'/teams/{team.id}')
    assert [str(message['text']) for _, message in flashes] == [
        'Du bist in diesem Turnier bereits aktiv angemeldet.'
    ]


def test_the_team_page_is_offered_with_a_ticket(
    site_app, party, admin_user, make_user, make_ticket_category
):
    tournament = _create(party, admin_user, RegistrationMode.team)
    user = _player_with_ticket(party, make_user, make_ticket_category)

    response = _get(site_app, user, f'{tournament.slug}/teams/create')

    assert response.status_code == 200
