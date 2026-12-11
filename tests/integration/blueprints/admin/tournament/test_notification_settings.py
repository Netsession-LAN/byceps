"""
Admin notification settings (browser push, Discord DMs).

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import pytest

from byceps.services.tournament import (
    tournament_service,
)
from byceps.services.tournament.models import (
    RegistrationMode,
    TournamentMode,
)
from byceps.services.tournament.notifications import (
    browser_push_service,
    discord_dm_service,
)
from byceps.services.tournament.tourney_tournament_fields import (
    TournamentFieldValues,
)


ADMIN_BASE_URL = 'http://admin.acmecon.test/tournaments'
APPLICATION_ID = '123456789012345678'


@pytest.fixture(scope='module')
def party_url(tourney_party):
    return f'{ADMIN_BASE_URL}/for_party/{tourney_party.id}'


# notifications


def test_notifications_index_renders(
    tourney_viewer_client, party_url, tourney_party, tourney_admin
):
    tournament_service.create_tournament(
        tourney_party.id,
        'notify-cup',
        tourney_admin,
        TournamentFieldValues(
            title='Notify Cup',
            mode=TournamentMode.duel,
            registration_mode=RegistrationMode.solo,
        ),
    ).unwrap()

    response = tourney_viewer_client.get(f'{party_url}/notifications')

    assert response.status_code == 200
    assert 'Notify Cup' in response.get_data(as_text=True)


def test_notifications_index_without_view_permission_is_forbidden(
    plain_admin_client, party_url
):
    response = plain_admin_client.get(f'{party_url}/notifications')

    assert response.status_code == 403


def test_browser_push_enable_and_disable(
    tourney_admin_client, party_url, tourney_party, pop_flashes
):
    response = tourney_admin_client.post(
        f'{party_url}/notifications', data={'enabled': 'y'}
    )

    assert response.status_code == 302
    assert response.location.endswith(
        f'/for_party/{tourney_party.id}/notifications'
    )
    assert pop_flashes(tourney_admin_client) == [
        'Browser-Benachrichtigungen wurden gespeichert.'
    ]
    assert browser_push_service.get_browser_push_config(
        tourney_party.id
    ).enabled

    tourney_admin_client.post(f'{party_url}/notifications', data={})

    assert pop_flashes(tourney_admin_client) == [
        'Browser-Benachrichtigungen wurden gespeichert.'
    ]
    config = browser_push_service.get_browser_push_config(tourney_party.id)
    assert not config.enabled


def test_browser_push_update_by_viewer_is_forbidden(
    tourney_viewer_client, party_url
):
    response = tourney_viewer_client.post(
        f'{party_url}/notifications', data={'enabled': 'y'}
    )

    assert response.status_code == 403


def test_discord_dm_configure(
    tourney_admin_client, party_url, tourney_party, pop_flashes
):
    response = tourney_admin_client.post(
        f'{party_url}/notifications/discord-dm',
        data={
            'enabled': 'y',
            'application_id': APPLICATION_ID,
            'bot_token': 'secret-bot-token-1234',
            'default_event_mask': ['match_ready', 'checkin_open'],
        },
    )

    assert response.status_code == 302
    assert response.location.endswith(
        f'/for_party/{tourney_party.id}/notifications'
    )
    assert pop_flashes(tourney_admin_client) == [
        'Discord-Privatbenachrichtigungen wurden gespeichert.'
    ]
    config = discord_dm_service.get_discord_dm_config(tourney_party.id)
    assert config.enabled
    assert config.application_id == APPLICATION_ID
    assert config.default_event_mask == ['checkin_open', 'match_ready']

    page = tourney_admin_client.get(f'{party_url}/notifications')
    assert 'secret-bot-token-1234' not in page.get_data(as_text=True)


@pytest.mark.parametrize(
    ('data', 'expected_message'),
    [
        ({'enabled': 'y'}, 'Eine Application ID ist erforderlich.'),
        (
            {'application_id': '42'},
            'Die Application ID muss aus 17 bis 20 Ziffern bestehen.',
        ),
    ],
)
def test_discord_dm_configure_with_invalid_values_is_refused(
    tourney_admin_client, make_party, brand, pop_flashes, data, expected_message
):
    party = make_party(brand)

    response = tourney_admin_client.post(
        f'{ADMIN_BASE_URL}/for_party/{party.id}/notifications/discord-dm',
        data=data,
    )

    assert response.status_code == 302
    assert pop_flashes(tourney_admin_client) == [expected_message]
    assert not discord_dm_service.get_discord_dm_config(party.id).enabled


def test_discord_dm_configure_without_bot_token_is_refused(
    tourney_admin_client, make_party, brand, pop_flashes
):
    party = make_party(brand)

    tourney_admin_client.post(
        f'{ADMIN_BASE_URL}/for_party/{party.id}/notifications/discord-dm',
        data={'enabled': 'y', 'application_id': APPLICATION_ID},
    )

    assert pop_flashes(tourney_admin_client) == [
        'Ein Bot-Token ist erforderlich.'
    ]


def test_discord_dm_configure_with_too_long_value_shows_form_again(
    tourney_admin_client, party_url
):
    response = tourney_admin_client.post(
        f'{party_url}/notifications/discord-dm',
        data={'application_id': '1' * 121},
    )

    assert response.status_code == 200
    assert (
        'Discord-Privatbenachrichtigungen konnten nicht gespeichert werden.'
        in response.get_data(as_text=True)
    )


def test_discord_dm_configure_with_unknown_default_event_is_refused(
    tourney_admin_client, make_party, brand
):
    party = make_party(brand)

    response = tourney_admin_client.post(
        f'{ADMIN_BASE_URL}/for_party/{party.id}/notifications/discord-dm',
        data={'default_event_mask': ['match_ready', 'unknown_kind']},
    )

    assert response.status_code == 200
    assert (
        'Discord-Privatbenachrichtigungen konnten nicht gespeichert werden.'
        in response.get_data(as_text=True)
    )
    config = discord_dm_service.get_discord_dm_config(party.id)
    assert config.default_event_mask == []


def test_discord_dm_test_message_needs_enabled_config(
    tourney_admin_client, make_party, brand, pop_flashes
):
    party = make_party(brand)

    response = tourney_admin_client.post(
        f'{ADMIN_BASE_URL}/for_party/{party.id}/notifications/discord-dm/test'
    )

    assert response.status_code == 302
    assert response.location.endswith(f'/for_party/{party.id}/notifications')
    assert pop_flashes(tourney_admin_client) == [
        'Discord-Privatbenachrichtigungen sind nicht aktiviert.'
    ]


def test_discord_dm_test_message_by_viewer_is_forbidden(
    tourney_viewer_client, party_url
):
    response = tourney_viewer_client.post(
        f'{party_url}/notifications/discord-dm/test'
    )

    assert response.status_code == 403
