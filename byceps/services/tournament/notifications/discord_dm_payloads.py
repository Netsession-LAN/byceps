"""
byceps.services.tournament.notifications.discord_dm_payloads
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Message payloads for Discord direct messages (outbox and test message).
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from flask_babel import gettext

from byceps.services.party.models import PartyID
from byceps.services.tournament.dbmodels import DbTournament

from .browser_push_outbox_message import (
    build_browser_push_match_label,
    build_browser_push_message_payload,
)
from .dbmodels import DbTournamentNotification
from .discord_parts_dm_embed import (
    build_discord_dm_embed_fields,
    build_discord_dm_thumbnail_url,
    DISCORD_DM_DEFAULT_EVENT_META,
    DISCORD_DM_EVENT_META_BY_KIND,
)
from .notification_sender import apply_sender_to_embed, get_notification_sender
from .notification_urls import (
    build_absolute_notification_url,
)


def _build_discord_dm_message_payload(
    db_tournament: DbTournament,
    db_notification: DbTournamentNotification,
) -> dict[str, Any]:
    browser_payload = build_browser_push_message_payload(
        db_tournament, db_notification
    )
    payload = dict(db_notification.payload_json or {})
    kind = db_notification.kind
    match_label = build_browser_push_match_label(payload)
    body = _extract_discord_dm_body(browser_payload)
    url = build_absolute_notification_url(
        db_tournament.party_id,
        str(browser_payload.get('url') or f'/tournaments/{db_tournament.slug}'),
    )
    thumbnail_url = build_discord_dm_thumbnail_url(db_tournament)

    event_meta = DISCORD_DM_EVENT_META_BY_KIND.get(
        kind, DISCORD_DM_DEFAULT_EVENT_META
    )

    description_lines = [f'**{db_tournament.title}**', body]
    fields = build_discord_dm_embed_fields(
        db_tournament,
        event_meta=event_meta,
        kind=kind,
        payload=payload,
        match_label=match_label,
        url=url,
    )

    embed: dict[str, Any] = {
        'title': f'{event_meta["emoji"]} {event_meta["headline"]}'[:256],
        'description': '\n'.join(description_lines)[:4096],
        'color': 0xFF2B00,
        'fields': fields,
        'timestamp': db_notification.created_at.replace(
            microsecond=0
        ).isoformat()
        + 'Z',
    }

    apply_sender_to_embed(
        embed, get_notification_sender(db_tournament.party_id)
    )
    _apply_discord_dm_embed_links(embed, url, thumbnail_url)

    return {
        'allowed_mentions': {'parse': []},
        'embeds': [embed],
    }


def _extract_discord_dm_body(browser_payload: dict[str, Any]) -> str:
    return str(browser_payload.get('body') or '').strip() or gettext(
        'There is a new update.'
    )


def _apply_discord_dm_embed_links(
    embed: dict[str, Any],
    url: str | None,
    thumbnail_url: str | None,
) -> None:
    if url:
        embed['url'] = url

    if thumbnail_url:
        embed['thumbnail'] = {'url': thumbnail_url}


def _build_test_discord_dm_message_payload(
    party_id: PartyID,
) -> dict[str, Any]:
    url = build_absolute_notification_url(party_id, '/tournaments/')

    description_lines = [
        '**Counter-Strike 2 (5on5)**',
        gettext('Upper bracket • Match #2 is now ready.'),
        '',
        gettext(
            'This is how future tournament and match notifications look as a card.'
        ),
    ]

    embed: dict[str, Any] = {
        'title': '🧪 ' + gettext('Discord test message'),
        'description': '\n'.join(description_lines)[:4096],
        'color': 0xFF2B00,
        'fields': [
            {
                'name': gettext('Event'),
                'value': gettext('Match ready'),
                'inline': True,
            },
            {
                'name': gettext('Tournament'),
                'value': 'Counter-Strike 2 (5on5)',
                'inline': True,
            },
            {
                'name': gettext('Match'),
                'value': 'WB #2',
                'inline': True,
            },
            {
                'name': gettext('Status'),
                'value': gettext('Discord DM delivery active'),
                'inline': True,
            },
        ],
        'timestamp': datetime.utcnow().replace(microsecond=0).isoformat() + 'Z',
    }
    apply_sender_to_embed(embed, get_notification_sender(party_id))

    if url:
        embed['url'] = url
        link_text = gettext('Open tournament overview')
        embed['fields'].append(
            {
                'name': gettext('Open link'),
                'value': f'[{link_text}]({url})',
                'inline': False,
            }
        )

    return {
        'allowed_mentions': {'parse': []},
        'embeds': [embed],
    }
