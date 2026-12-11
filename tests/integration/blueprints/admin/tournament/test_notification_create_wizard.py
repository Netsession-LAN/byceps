"""
Tournament creation wizard: the Discord forum fields of the
notifications.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import pytest

from byceps.services.tournament import tournament_admin_service
from byceps.services.tournament.notifications.discord_settings_service import (
    get_discord_settings,
)
from byceps.services.tournament.notifications.logo_discord_forum_images import (
    upload_discord_forum_image,
)

from .wizard_steps import (
    create_wizard_party,
    find_tournament,
    png,
    post_details,
    post_format,
    post_schedule,
)


@pytest.fixture
def wizard_party(make_party, brand):
    return create_wizard_party(make_party, brand)


@pytest.fixture
def forum_image_url(wizard_party, tourney_admin):
    return upload_discord_forum_image(
        wizard_party.party.id, tourney_admin, png(), label='Wizard Forum'
    ).unwrap()


def _fill_wizard(client, wizard_party, tourney_admin, **details):
    post_format(client, wizard_party, admin_user_ids=[str(tourney_admin.id)])
    response = post_details(client, wizard_party, **details)
    assert response.location.endswith('/create/schedule')
    post_schedule(client, wizard_party)


def test_details_step_shows_discord_fields_again(
    tourney_admin_client, wizard_party, tourney_admin, forum_image_url
):
    _fill_wizard(
        tourney_admin_client,
        wizard_party,
        tourney_admin,
        discord_enabled='y',
        forum_channel_id='1234567890123456789',
        discord_forum_image_url=forum_image_url,
        event_mask=['tournament_live'],
    )

    details = tourney_admin_client.get(wizard_party.step_url('details'))
    review = tourney_admin_client.get(wizard_party.step_url('review'))

    assert 'value="1234567890123456789"' in details.get_data(as_text=True)
    review_body = review.get_data(as_text=True)
    assert 'Discord-Forum' in review_body
    assert '1234567890123456789' in review_body


def test_review_submit_configures_discord(
    tourney_admin_client, wizard_party, tourney_admin, forum_image_url
):
    _fill_wizard(
        tourney_admin_client,
        wizard_party,
        tourney_admin,
        slug='discord-cup',
        discord_enabled='y',
        forum_channel_id='1234567890123456789',
        discord_forum_image_url=forum_image_url,
        applied_tag_ids='2234567890123456789, 3234567890123456789',
        event_mask=['tournament_live', 'match_completed'],
    )

    tourney_admin_client.post(wizard_party.step_url('review'))

    tournament = find_tournament(wizard_party.party.id, 'discord-cup')
    assert tournament_admin_service.get_tournament_admin_user_ids(
        tournament.id
    ) == {tourney_admin.id}
    settings = get_discord_settings(tournament.id)
    assert settings.discord_enabled
    assert settings.discord_forum_channel_id == '1234567890123456789'
    assert settings.discord_forum_image_url == forum_image_url
    assert settings.discord_applied_tag_ids == [
        '2234567890123456789',
        '3234567890123456789',
    ]
    assert set(settings.discord_event_mask) == {
        'tournament_live',
        'match_completed',
    }


def test_without_discord_the_settings_stay_off(
    tourney_admin_client, wizard_party, tourney_admin
):
    _fill_wizard(
        tourney_admin_client, wizard_party, tourney_admin, slug='no-discord'
    )

    tourney_admin_client.post(wizard_party.step_url('review'))

    tournament = find_tournament(wizard_party.party.id, 'no-discord')
    assert not get_discord_settings(tournament.id).discord_enabled


@pytest.mark.parametrize(
    ('overrides', 'expected_message'),
    [
        (
            {'discord_enabled': 'y'},
            'Bitte eine Discord-Forum-Channel-ID angeben.',
        ),
        (
            {'discord_enabled': 'y', 'forum_channel_id': '1234567890123456789'},
            'Bitte mindestens ein Discord-Forum-Event auswählen.',
        ),
        # Used to be noticed only after the tournament had been created.
        (
            {
                'discord_enabled': 'y',
                'forum_channel_id': '12345',
                'event_mask': ['tournament_live'],
            },
            'Die Discord-Forum-Channel-ID muss aus 17 bis 20 Ziffern bestehen.',
        ),
        (
            {
                'discord_enabled': 'y',
                'forum_channel_id': '1234567890123456789',
                'applied_tag_ids': '2234567890123456789, kein-tag',
                'event_mask': ['tournament_live'],
            },
            'Discord-Tag-IDs müssen aus 17 bis 20 Ziffern bestehen.',
        ),
    ],
)
def test_details_with_incomplete_discord_choice_is_refused(
    tourney_admin_client, wizard_party, overrides, expected_message
):
    post_format(tourney_admin_client, wizard_party)

    response = post_details(tourney_admin_client, wizard_party, **overrides)

    assert response.status_code == 200
    assert expected_message in response.get_data(as_text=True)
    follow_up = tourney_admin_client.get(wizard_party.step_url('schedule'))
    assert follow_up.location.endswith('/create/details')
