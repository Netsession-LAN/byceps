"""
byceps.services.tournament.notifications.discord_parts_dm_embed
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Building blocks for the embed of a Discord direct message about a
tournament notification: event metadata, image URLs and embed fields.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from typing import Any

from flask_babel import gettext, lazy_gettext

from byceps.services.tournament.dbmodels import DbTournament
from byceps.services.tournament.flatout2_races import (
    build_flatout2_round_race_lines,
)

from .notification_sender import build_browser_push_logo_urls
from .notification_urls import build_absolute_notification_url


DISCORD_DM_EVENT_META_BY_KIND: dict[str, dict[str, Any]] = {
    'tournament_live': {
        'emoji': '🟢',
        'label': lazy_gettext('Tournament live'),
        'headline': lazy_gettext('Tournament is now live'),
    },
    'tournament_canceled': {
        'emoji': '⛔',
        'label': lazy_gettext('Tournament canceled'),
        'headline': lazy_gettext('Tournament has been canceled'),
    },
    'checkin_open': {
        'emoji': '✅',
        'label': lazy_gettext('Check-in open'),
        'headline': lazy_gettext('Check-in is open – check in now'),
    },
    'match_ready': {
        'emoji': '🎮',
        'label': lazy_gettext('Match ready'),
        'headline': lazy_gettext('Match is ready'),
    },
    'flatout2_host_assigned': {
        'emoji': '🏁',
        'label': lazy_gettext('Host assigned'),
        'headline': lazy_gettext('You are the host of the next race'),
    },
    'result_submitted': {
        'emoji': '📝',
        'label': lazy_gettext('Result submitted'),
        'headline': lazy_gettext('A result has been submitted'),
    },
    'waitlist_released': {
        'emoji': '📋',
        'label': lazy_gettext('No place from the waiting list'),
        'headline': lazy_gettext('No place has become free for you'),
    },
}


DISCORD_DM_DEFAULT_EVENT_META: dict[str, Any] = {
    'emoji': '🔔',
    'label': lazy_gettext('Notification'),
    'headline': lazy_gettext('New update'),
}


def build_discord_dm_thumbnail_url(db_tournament: DbTournament) -> str | None:
    """Return the absolute thumbnail URL (tournament logo or icon), if any."""
    icon_url, _image_url = build_browser_push_logo_urls(db_tournament)
    thumbnail_source_url = db_tournament.logo_url or icon_url
    if not thumbnail_source_url:
        return None
    return build_absolute_notification_url(
        db_tournament.party_id, thumbnail_source_url
    )


def get_discord_dm_event_meta(kind: str) -> dict[str, Any]:
    return DISCORD_DM_EVENT_META_BY_KIND.get(
        kind, DISCORD_DM_DEFAULT_EVENT_META
    )


def build_discord_dm_embed_fields(
    db_tournament: DbTournament,
    kind: str,
    payload: dict[str, Any],
    match_label: str | None,
    url: str | None,
) -> list[dict[str, Any]]:
    event_meta = get_discord_dm_event_meta(kind)
    fields = [
        {
            'name': gettext('Event'),
            'value': str(event_meta['label'])[:1024],
            'inline': True,
        },
        {
            'name': gettext('Tournament'),
            'value': db_tournament.title[:1024],
            'inline': True,
        },
    ]

    if match_label:
        fields.append(
            {
                'name': gettext('Match'),
                'value': match_label[:1024],
                'inline': True,
            }
        )

    if kind == 'flatout2_host_assigned':
        fields.extend(_build_flatout2_host_assigned_fields(payload))

    if url:
        link_text = gettext('Go to page')
        fields.append(
            {
                'name': gettext('Open link'),
                'value': f'[{link_text}]({url})',
                'inline': False,
            }
        )

    return fields


def _build_flatout2_host_assigned_fields(
    payload: dict[str, Any],
) -> list[dict[str, Any]]:
    fields = []
    round_no = payload.get('round_no')
    if round_no:
        fields.append(
            {
                'name': gettext('Round'),
                'value': str(round_no)[:1024],
                'inline': True,
            }
        )
    race_lines = build_flatout2_round_race_lines(payload)
    if race_lines:
        fields.append(
            {
                'name': gettext('Race setup'),
                'value': '\n'.join(race_lines)[:1024],
                'inline': False,
            }
        )
    return fields
