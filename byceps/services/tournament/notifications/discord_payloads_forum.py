"""
byceps.services.tournament.notifications.discord_payloads_forum
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Payloads for the Discord forum thread of a tournament.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from flask_babel import gettext

from byceps.services.tournament.dbmodels import (
    DbTournament,
)
from byceps.services.tournament.site_paths import (
    build_site_tournament_overview_path,
)

from .discord_settings_service import discord_settings_of
from .notification_sender import apply_sender_to_embed, get_notification_sender
from .notification_urls import (
    build_absolute_notification_url,
)


def build_discord_forum_thread_payload(
    db_tournament: DbTournament,
) -> dict[str, Any]:
    url = build_absolute_notification_url(
        db_tournament.party_id,
        build_site_tournament_overview_path(db_tournament.slug),
    )
    image_url = _build_discord_forum_thread_image_url(db_tournament)
    description_lines = _build_discord_forum_thread_description_lines(
        db_tournament
    )

    fields = _build_discord_forum_thread_fields(db_tournament, url)

    embed: dict[str, Any] = {
        'title': db_tournament.title[:256],
        'description': '\n'.join(description_lines)[:4096],
        'color': 0xFF2B00,
        'fields': fields,
        'timestamp': datetime.utcnow().replace(microsecond=0).isoformat() + 'Z',
    }
    apply_sender_to_embed(
        embed, get_notification_sender(db_tournament.party_id)
    )
    _add_discord_forum_thread_embed_links(embed, url=url, image_url=image_url)

    payload: dict[str, Any] = {
        'name': db_tournament.title[:100],
        'auto_archive_duration': 10080,
        'message': {
            'allowed_mentions': {'parse': []},
            'embeds': [embed],
        },
    }
    if discord_settings_of(db_tournament).discord_applied_tag_ids:
        payload['applied_tags'] = discord_settings_of(
            db_tournament
        ).discord_applied_tag_ids

    return payload


def _build_discord_forum_thread_image_url(
    db_tournament: DbTournament,
) -> str | None:
    if not discord_settings_of(db_tournament).discord_forum_image_url:
        return None

    return build_absolute_notification_url(
        db_tournament.party_id,
        discord_settings_of(db_tournament).discord_forum_image_url,
    )


def _build_discord_forum_thread_description_lines(
    db_tournament: DbTournament,
) -> list[str]:
    description_lines = [f'**{db_tournament.title}**']
    if db_tournament.subtitle:
        description_lines.append(db_tournament.subtitle)
    description_lines.append(
        gettext('The Discord thread for this tournament has been set up.')
    )
    return description_lines


def _build_discord_forum_thread_fields(
    db_tournament: DbTournament, url: str | None
) -> list[dict[str, Any]]:
    fields = [
        {
            'name': gettext('Tournament'),
            'value': db_tournament.title[:1024],
            'inline': True,
        },
    ]
    if db_tournament.game:
        fields.append(
            {
                'name': gettext('Game'),
                'value': db_tournament.game[:1024],
                'inline': True,
            }
        )
    if db_tournament.starts_at is not None:
        fields.append(
            {
                'name': 'Start',
                'value': db_tournament.starts_at.strftime('%d.%m.%Y %H:%M')[
                    :1024
                ],
                'inline': True,
            }
        )
    if url:
        link_text = gettext('Open tournament page')
        fields.append(
            {
                'name': 'Link',
                'value': f'[{link_text}]({url})',
                'inline': False,
            }
        )
    return fields


def _add_discord_forum_thread_embed_links(
    embed: dict[str, Any],
    *,
    url: str | None,
    image_url: str | None,
) -> None:
    if url:
        embed['url'] = url
    if image_url:
        embed['image'] = {'url': image_url}
