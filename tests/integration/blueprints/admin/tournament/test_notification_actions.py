"""
Admin actions of the notifications for a tournament: manual
notifications and the Discord settings.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from io import BytesIO
import re

import httpx
from PIL import Image
import pytest
import respx
from sqlalchemy import select

from byceps.database import db
from byceps.services.tournament.notifications import (
    browser_push_service,
    discord_dm_service,
    discord_forum_threads,
)
from byceps.services.tournament.notifications.dbmodels import (
    DbTournamentDiscordOutbox,
)
from byceps.services.tournament.notifications.discord_settings_service import (
    get_discord_settings,
    get_or_create_db_discord_settings,
)
from byceps.services.tournament.notifications.logo_discord_forum_images import (
    upload_discord_forum_image,
)
from byceps.services.tournament.notifications.models import (
    DiscordDmConfigUpdate,
)


pytest_plugins = ['tests.integration.blueprints.admin.tournament.page_fixtures']

CHANNEL_ID = '123456789012345678'
TAG_ID = '223456789012345678'


def _post(client, url, data=None):
    response = client.post(url, data=data or {})
    assert response.status_code == 302
    return response


@pytest.mark.parametrize('tab', ['notifications', 'discord'])
def test_view_shows_the_notification_tab(page_client, page_make_tourney, tab):
    tourney = page_make_tourney(count=2, publish=False, generate=False)

    response = page_client.get(f'{tourney.url}?tab={tab}')

    assert response.status_code == 200
    body = response.get_data(as_text=True)
    assert 'tabs-tab--current">Benachrichtigungen' in body
    assert 'Discord speichern' in body


@pytest.fixture(scope='module')
def notify_tourney(page_make_tourney, make_party, brand):
    return page_make_tourney(count=2, generate=False, party=make_party(brand))


def test_notification_needs_title_and_body(
    page_client, page_assert_flash, notify_tourney
):
    response = _post(
        page_client,
        notify_tourney.url + '/notifications/send',
        {'title': '', 'body': ''},
    )

    assert response.location.endswith('?tab=notifications')
    page_assert_flash(
        page_client, 'danger', 'Benachrichtigung konnte nicht gesendet werden.'
    )


def test_notification_needs_browser_push_or_the_forum(
    page_client, page_assert_flash, notify_tourney
):
    _post(
        page_client,
        notify_tourney.url + '/notifications/send',
        {'title': 'Achtung', 'body': 'Gleich geht es los.'},
    )

    page_assert_flash(
        page_client,
        'danger',
        'Für dieses Turnier sind weder Browser-Benachrichtigungen noch das '
        'Discord-Forum verfügbar.',
    )


def test_notification_is_posted_to_the_forum_without_browser_push(
    page_client, page_assert_flash, page_make_tourney, make_party, brand
):
    tourney = page_make_tourney(
        count=2, publish=False, generate=False, party=make_party(brand)
    )
    db_settings = get_or_create_db_discord_settings(tourney.tournament.id)
    db_settings.discord_enabled = True
    db_settings.discord_event_mask = ['manual_announcement']
    db.session.commit()

    _post(
        page_client,
        tourney.url + '/notifications/send',
        {'title': 'Achtung', 'body': 'Gleich geht es los.'},
    )

    page_assert_flash(
        page_client,
        'success',
        'Benachrichtigung wurde für den Discord-Forum-Thread eingereiht.',
    )
    db_rows = db.session.scalars(
        select(DbTournamentDiscordOutbox).filter_by(
            tournament_id=tourney.tournament.id
        )
    ).all()
    assert [db_row.event_name for db_row in db_rows] == ['manual_announcement']


def test_notification_is_sent(page_client, page_assert_flash, notify_tourney):
    browser_push_service.configure_browser_push(
        notify_tourney.party.id, enabled=True
    ).unwrap()

    response = _post(
        page_client,
        notify_tourney.url + '/notifications/send',
        {'title': 'Achtung', 'body': 'Gleich geht es los.', 'target_url': ''},
    )

    assert response.location.endswith('?tab=notifications')
    page_assert_flash(
        page_client,
        'success',
        'Benachrichtigung wurde an 0 Teilnehmer mit 0 aktiven '
        'Browser-Subscriptions gesendet.',
    )


@pytest.fixture(scope='module')
def discord_tourney(page_make_tourney):
    return page_make_tourney(count=2, publish=False, generate=False)


def _discord_data(**overrides):
    data = {
        'discord_enabled': 'y',
        'forum_channel_id': CHANNEL_ID,
        'discord_forum_image_url': '',
        'applied_tag_ids': f'{TAG_ID}, ',
        'event_mask': ['tournament_live', 'match_completed'],
        'discord_dm_enabled': 'y',
        'discord_dm_event_mask': ['match_ready'],
    }
    data.update(overrides)
    return {key: value for key, value in data.items() if value is not None}


def test_discord_settings_are_saved(
    page_client, page_assert_flash, discord_tourney
):
    response = _post(
        page_client, discord_tourney.url + '/discord', _discord_data()
    )

    assert response.location.endswith('?tab=discord')
    page_assert_flash(
        page_client, 'success', 'Discord-Konfiguration wurde aktualisiert.'
    )
    settings = get_discord_settings(discord_tourney.tournament.id)
    assert settings.discord_enabled
    assert settings.discord_forum_channel_id == CHANNEL_ID
    assert settings.discord_applied_tag_ids == [TAG_ID]
    assert settings.discord_event_mask == [
        'match_completed',
        'tournament_live',
    ]
    assert settings.discord_dm_enabled
    assert settings.discord_dm_event_mask == ['match_ready']

    body = page_client.get(discord_tourney.url + '?tab=discord').get_data(
        as_text=True
    )
    assert f'value="{CHANNEL_ID}"' in body


def test_discord_forum_image_is_saved(
    page_client, page_make_tourney, page_manager
):
    """The forum channel and the image of the opening post are set on
    the Discord tab (no longer when creating a tournament)."""
    tourney = page_make_tourney(count=0, publish=False, generate=False)
    image_url = upload_discord_forum_image(
        tourney.party.id, page_manager, _png(), label='Forum'
    ).unwrap()

    _post(
        page_client,
        tourney.url + '/discord',
        _discord_data(discord_forum_image_url=image_url),
    )

    settings = get_discord_settings(tourney.tournament.id)
    assert settings.discord_forum_channel_id == CHANNEL_ID
    assert settings.discord_forum_image_url == image_url


def _png() -> BytesIO:
    buffer = BytesIO()
    Image.new('RGB', (8, 8)).save(buffer, 'PNG')
    buffer.seek(0)
    return buffer


@pytest.mark.parametrize(
    ('overrides', 'message'),
    [
        (
            {'event_mask': ['no_such_event']},
            'Discord-Konfiguration ist ungültig.',
        ),
        (
            {'discord_forum_image_url': '/unknown.png'},
            'Discord-Konfiguration ist ungültig.',
        ),
        (
            {'forum_channel_id': None},
            'Eine Discord-Forum-Channel-ID ist erforderlich.',
        ),
        (
            {'applied_tag_ids': 'abc'},
            'Discord-Tag-IDs müssen aus 17 bis 20 Ziffern bestehen.',
        ),
        (
            {'discord_dm_event_mask': None},
            'Mindestens ein Discord-DM-Event muss ausgewählt werden.',
        ),
    ],
)
def test_invalid_discord_settings_are_rejected(
    page_client, page_assert_flash, page_make_tourney, overrides, message
):
    tourney = page_make_tourney(count=0, publish=False, generate=False)

    _post(page_client, tourney.url + '/discord', _discord_data(**overrides))

    page_assert_flash(page_client, 'danger', message)
    assert not get_discord_settings(tourney.tournament.id).discord_enabled


def test_discord_forum_thread_is_created(
    page_client, page_assert_flash, page_make_tourney, monkeypatch
):
    tourney = page_make_tourney(count=0, publish=False, generate=False)
    monkeypatch.setattr(
        discord_forum_threads,
        'get_discord_bot_credentials_for_party',
        lambda party_id: ('323456789012345678', 'test-bot-token'),
    )

    with respx.mock(assert_all_called=True) as discord_api:
        route = discord_api.post(
            f'https://discord.com/api/v10/channels/{CHANNEL_ID}/threads'
        ).mock(return_value=httpx.Response(201, json={'id': '9' * 18}))
        _post(page_client, tourney.url + '/discord', _discord_data())

    page_assert_flash(
        page_client, 'success', 'Discord-Konfiguration wurde aktualisiert.'
    )
    assert route.call_count == 1
    assert 'Bot test-bot-token' in route.calls[0].request.headers.get(
        'Authorization', ''
    )
    settings = get_discord_settings(tourney.tournament.id)
    assert settings.discord_thread_id == '9' * 18


@pytest.fixture(scope='module')
def dm_default_party(make_party, brand):
    party = make_party(brand)
    discord_dm_service.configure_discord_dm(
        party.id,
        DiscordDmConfigUpdate(
            enabled=True,
            application_id=CHANNEL_ID,
            bot_token='secret-bot-token-1234',
            default_event_mask=['match_ready'],
        ),
    ).unwrap()
    return party


def test_party_default_events_preset_the_dm_selection(
    page_client, page_make_tourney, dm_default_party
):
    tourney = page_make_tourney(
        count=2, publish=False, generate=False, party=dm_default_party
    )

    checked = _checked_dm_events(page_client, tourney)

    assert checked == ['match_ready']
    assert not get_discord_settings(tourney.tournament.id).discord_dm_enabled


def test_own_dm_selection_wins_over_party_default_events(
    page_client, page_make_tourney, dm_default_party
):
    tourney = page_make_tourney(
        count=2, publish=False, generate=False, party=dm_default_party
    )
    db_settings = get_or_create_db_discord_settings(tourney.tournament.id)
    db_settings.discord_dm_event_mask = ['checkin_open']
    db.session.commit()

    checked = _checked_dm_events(page_client, tourney)

    assert checked == ['checkin_open']


def _checked_dm_events(client, tourney):
    response = client.get(f'{tourney.url}?tab=discord')
    assert response.status_code == 200
    return re.findall(
        r'name="discord_dm_event_mask"\s+value="(\w+)"[^>]*?\bchecked\b',
        response.get_data(as_text=True),
    )
