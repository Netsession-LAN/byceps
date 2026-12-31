"""
:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from datetime import datetime
from types import SimpleNamespace

import pytest

from byceps.services.tournament.notifications import discord_payloads
from byceps.services.tournament.notifications.notification_sender import (
    NotificationSender,
)


@pytest.fixture(autouse=True)
def _fake_absolute_urls(monkeypatch):
    monkeypatch.setattr(
        discord_payloads,
        'build_absolute_notification_url',
        lambda party_id, path: 'https://example.test' + path,
    )
    monkeypatch.setattr(
        discord_payloads,
        'get_notification_sender',
        lambda party_id: NotificationSender(
            name='LAN Cups', icon_url='https://example.test/icon.png'
        ),
    )


def _build_payload(event_name, payload_json):
    tournament = SimpleNamespace(
        party_id='party-1', slug='cs2', title='CS2 5on5'
    )
    row = SimpleNamespace(
        event_name=event_name,
        payload_json=payload_json,
        created_at=datetime(2026, 11, 27, 12, 0),
    )
    return discord_payloads.build_discord_message_payload(tournament, row)


def _field_value(embed, name):
    return next(
        field['value'] for field in embed['fields'] if field['name'] == name
    )


def test_manual_announcement_uses_its_own_title():
    payload = _build_payload(
        'manual_announcement',
        {'title': ' Pause bis 20 Uhr ', 'body': 'Essen ist da.'},
    )

    embed = payload['embeds'][0]
    assert embed['title'] == 'Pause bis 20 Uhr'
    assert embed['description'] == 'Essen ist da.'
    assert _field_value(embed, 'Event') == 'Tournament update'
    assert embed['author'] == {
        'name': 'LAN Cups',
        'icon_url': 'https://example.test/icon.png',
    }
    assert embed['footer'] == {'text': 'LAN Cups'}


def test_manual_announcement_without_title_falls_back_to_the_event_name():
    payload = _build_payload('manual_announcement', {'body': 'Essen ist da.'})

    embed = payload['embeds'][0]
    assert embed['title'] == 'Tournament update'
    assert _field_value(embed, 'Event') == 'Tournament update'
