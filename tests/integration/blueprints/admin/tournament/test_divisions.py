"""
Admin pages of the divisions: a tab once there is a division, a link
in the tab of the stages before.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import pytest

from byceps.services.tournament import registration_service, tournament_service
from byceps.services.tournament.divisions import division_queries
from byceps.services.tournament.models import RegistrationMode, TournamentMode
from byceps.services.tournament.tourney_tournament_fields import (
    TournamentFieldValues,
)

from tests.helpers import generate_token
from tests.integration.services.tournament.service_test_helpers import (
    _assign_party_ticket_to_user,
)


ADMIN_BASE_URL = 'http://admin.acmecon.test/tournaments'


@pytest.fixture(scope='module')
def party_url(tourney_party):
    return f'{ADMIN_BASE_URL}/for_party/{tourney_party.id}'


@pytest.fixture
def tournament(tourney_party, tourney_admin):
    return tournament_service.create_tournament(
        tourney_party.id,
        f'division-{generate_token().lower()}',
        tourney_admin,
        TournamentFieldValues(
            title='Division Cup',
            mode=TournamentMode.duel,
            registration_mode=RegistrationMode.solo,
        ),
    ).unwrap()


def _view(client, party_url, tournament, tab, **args):
    query = '&'.join(f'{key}={value}' for key, value in args.items())
    response = client.get(
        f'{party_url}/tournaments/{tournament.id}?tab={tab}&{query}'
    )
    assert response.status_code == 200
    return response.get_data(as_text=True)


def test_without_divisions_only_the_stages_tab_links_to_them(
    tourney_admin_client, party_url, tournament
):
    stages = _view(tourney_admin_client, party_url, tournament, 'stages')
    participants = _view(
        tourney_admin_client, party_url, tournament, 'participants'
    )

    assert stages.count('tab=divisions') == 1
    assert 'tab=divisions' not in participants


def test_a_division_is_created_and_shown_in_its_tab(
    tourney_admin_client, party_url, tournament
):
    response = tourney_admin_client.post(
        f'{party_url}/tournaments/{tournament.id}/divisions',
        data={'name': 'Friday', 'participant_limit': '8'},
    )

    assert response.status_code == 302
    (division,) = division_queries.get_divisions(tournament.id)
    assert division.name == 'Friday'
    assert division.participant_limit == 8
    page = _view(tourney_admin_client, party_url, tournament, 'divisions')
    assert 'Friday' in page
    assert 'tabs-tab--current' in page


def test_a_participant_is_assigned_and_the_division_edited(
    tourney_admin_client,
    party_url,
    tournament,
    tourney_party,
    make_user,
    make_ticket_category,
    pop_flashes,
):
    tourney_admin_client.post(
        f'{party_url}/tournaments/{tournament.id}/divisions',
        data={'name': 'Saturday'},
    )
    (division,) = division_queries.get_divisions(tournament.id)
    player = make_user('NS_DivAdmin_' + generate_token())
    _assign_party_ticket_to_user(tourney_party.id, player, make_ticket_category)
    participant_id = (
        registration_service.register_user(
            tourney_party.id, tournament.id, player
        )
        .unwrap()
        .id
    )
    response = tourney_admin_client.post(
        f'{party_url}/tournaments/{tournament.id}/divisions'
        f'/participants/{participant_id}',
        data={'division_id': str(division.id)},
    )
    assert response.status_code == 302
    assert division_queries.get_member_ids(division.id) == {participant_id}
    page = _view(
        tourney_admin_client,
        party_url,
        tournament,
        'divisions',
        division=division.id,
    )
    assert player.screen_name in page

    form = tourney_admin_client.get(
        f'{party_url}/tournaments/{tournament.id}/divisions/{division.id}/update'
    )
    updated = tourney_admin_client.post(
        f'{party_url}/tournaments/{tournament.id}/divisions/{division.id}',
        data={'name': 'Sunday'},
    )

    assert form.status_code == 200
    assert updated.status_code == 302
    assert division_queries.get_divisions(tournament.id)[0].name == 'Sunday'
    assert len(pop_flashes(tourney_admin_client)) == 1
