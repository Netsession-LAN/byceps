"""
Discord direct messages are cards with the sender, a link and an image.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from datetime import datetime
from types import SimpleNamespace

import pytest

from byceps.services.tournament.notifications import (
    discord_dm_payloads,
    discord_parts_dm_embed,
)
from byceps.services.tournament.notifications.notification_sender import (
    NotificationSender,
)


SENDER = NotificationSender(name='LAN Cups', icon_url='https://x.test/i.png')


@pytest.fixture
def fake_parts(monkeypatch):
    monkeypatch.setattr(
        discord_dm_payloads,
        'build_absolute_notification_url',
        lambda party_id, path: 'https://x.test' + path,
    )
    monkeypatch.setattr(
        discord_dm_payloads, 'get_notification_sender', lambda party_id: SENDER
    )


def test_message_card(fake_parts, monkeypatch):
    monkeypatch.setattr(
        discord_dm_payloads,
        'build_browser_push_message_payload',
        lambda db_tournament, db_notification: {
            'body': 'Match #2 is ready.',
            'url': '/tournaments/cs2/matches/2',
        },
    )
    monkeypatch.setattr(
        discord_dm_payloads,
        'build_browser_push_match_label',
        lambda payload: 'WB #2',
    )
    monkeypatch.setattr(
        discord_dm_payloads,
        'build_discord_dm_embed_fields',
        lambda db_tournament, **kwargs: [{'name': 'Match', 'value': 'WB #2'}],
    )
    monkeypatch.setattr(
        discord_dm_payloads,
        'build_discord_dm_thumbnail_url',
        lambda db_tournament: 'https://x.test/logo.png',
    )
    db_tournament = SimpleNamespace(party_id='party', slug='cs2', title='CS2')
    db_notification = SimpleNamespace(
        payload_json={},
        kind='match_ready',
        created_at=datetime(2026, 12, 5, 20, 0, 0, 123),
    )

    payload = discord_dm_payloads._build_discord_dm_message_payload(
        db_tournament, db_notification
    )

    embed = payload['embeds'][0]
    assert embed['author'] == {
        'name': 'LAN Cups',
        'icon_url': 'https://x.test/i.png',
    }
    assert embed['footer'] == {'text': 'LAN Cups'}
    assert embed['url'] == 'https://x.test/tournaments/cs2/matches/2'
    assert embed['thumbnail'] == {'url': 'https://x.test/logo.png'}
    assert embed['description'] == '**CS2**\nMatch #2 is ready.'
    assert embed['timestamp'] == '2026-12-05T20:00:00Z'
    assert payload['allowed_mentions'] == {'parse': []}


def test_message_without_body_has_a_default_text():
    assert discord_dm_payloads._extract_discord_dm_body({}) == (
        'There is a new update.'
    )


def test_test_message_card(fake_parts):
    payload = discord_dm_payloads._build_test_discord_dm_message_payload(
        'party'
    )

    embed = payload['embeds'][0]
    assert embed['author']['name'] == 'LAN Cups'
    assert embed['footer'] == {'text': 'LAN Cups'}
    assert embed['url'] == 'https://x.test/tournaments/'
    assert embed['fields'][-1]['value'] == (
        '[Open tournament overview](https://x.test/tournaments/)'
    )


@pytest.mark.parametrize(
    ('logo_url', 'icon_path', 'expected'),
    [
        ('/logo.png', '/icon.png', 'https://x.test/logo.png'),
        (None, '/icon.png', 'https://x.test/icon.png'),
        (None, None, None),
    ],
)
def test_thumbnail_is_the_logo_or_the_icon(
    monkeypatch, logo_url, icon_path, expected
):
    monkeypatch.setattr(
        discord_parts_dm_embed,
        'build_browser_push_logo_urls',
        lambda db_tournament: (icon_path, None),
    )
    monkeypatch.setattr(
        discord_parts_dm_embed,
        'build_absolute_notification_url',
        lambda party_id, path: 'https://x.test' + path,
    )
    db_tournament = SimpleNamespace(party_id='party', logo_url=logo_url)

    assert (
        discord_parts_dm_embed.build_discord_dm_thumbnail_url(db_tournament)
        == expected
    )
