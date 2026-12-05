"""
Notifications are sent with the name and icon set for the brand.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from types import SimpleNamespace

import pytest

from byceps.services.tournament.notifications import notification_sender
from byceps.services.tournament.notifications.notification_sender import (
    NotificationSender,
)


@pytest.fixture
def party_settings(monkeypatch):
    settings: dict[str, str] = {}
    monkeypatch.setattr(
        notification_sender.party_service,
        'get_party',
        lambda party_id: SimpleNamespace(brand_id=f'brand-of-{party_id}'),
    )
    monkeypatch.setattr(
        notification_sender.brand_setting_service,
        'find_setting_value',
        lambda brand_id, name: (
            settings.get(name) if brand_id == 'brand-of-party' else None
        ),
    )
    monkeypatch.setattr(
        notification_sender,
        'build_absolute_notification_url',
        lambda party_id, path: f'https://site.example{path}',
    )
    return settings


def test_defaults_without_settings(party_settings):
    sender = notification_sender.get_notification_sender('party')

    assert sender == NotificationSender(name='Tournaments', icon_url=None)


def test_name_and_icon_from_brand_settings(party_settings):
    party_settings['tournament_notification_sender_name'] = ' LAN Cups '
    party_settings['tournament_notification_icon'] = '/static/icon.png'

    sender = notification_sender.get_notification_sender('party')

    assert sender == NotificationSender(
        name='LAN Cups', icon_url='https://site.example/static/icon.png'
    )


def test_blank_settings_count_as_unset(party_settings):
    party_settings['tournament_notification_sender_name'] = '  '
    party_settings['tournament_notification_icon'] = ''

    sender = notification_sender.get_notification_sender('party')

    assert sender == NotificationSender(name='Tournaments', icon_url=None)


def test_browser_push_icon_is_the_configured_path(party_settings):
    party_settings['tournament_notification_icon'] = '/static/icon.png'
    db_tournament = SimpleNamespace(party_id='party')

    assert notification_sender.build_browser_push_logo_urls(db_tournament) == (
        '/static/icon.png',
        None,
    )


@pytest.mark.parametrize(
    ('icon_url', 'expected_author'),
    [
        (None, {'name': 'Cups'}),
        ('https://x/i.png', {'name': 'Cups', 'icon_url': 'https://x/i.png'}),
    ],
)
def test_sender_is_author_and_footer(icon_url, expected_author):
    embed = {'title': 'T'}

    notification_sender.apply_sender_to_embed(
        embed, NotificationSender(name='Cups', icon_url=icon_url)
    )

    assert embed == {
        'title': 'T',
        'author': expected_author,
        'footer': {'text': 'Cups'},
    }
