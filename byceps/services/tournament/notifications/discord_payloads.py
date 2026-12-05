"""
byceps.services.tournament.notifications.discord_payloads
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Payloads of Discord forum posts and events.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from flask_babel import gettext, lazy_gettext

from byceps.services.tournament.dbmodels import (
    DbTournament,
    DbTournamentMatch,
    DbTournamentMatchSlot,
    DbTournamentParticipant,
)
from byceps.services.tournament.models import (
    ParticipantID,
    Stage,
)
from byceps.services.tournament.site_paths import (
    build_site_match_path,
    build_site_tournament_overview_path,
)

from .dbmodels import DbTournamentDiscordOutbox
from .discord_payloads_forum import (
    build_discord_forum_thread_payload as build_discord_forum_thread_payload,
)
from .discord_result_summaries import (
    build_discord_match_completed_description,
    build_discord_match_completed_fields,
    build_discord_match_result_summary,
    build_discord_tournament_finished_description,
    build_discord_tournament_finished_fields,
    build_discord_tournament_result_summary,
)
from .notification_sender import apply_sender_to_embed, get_notification_sender
from .notification_urls import (
    build_absolute_notification_url,
)


def build_discord_tournament_finished_payload(
    db_tournament: DbTournament,
) -> dict[str, Any]:
    payload: dict[str, Any] = {'slug': db_tournament.slug}
    result_summary = build_discord_tournament_result_summary(db_tournament)
    if result_summary:
        payload['result_summary'] = result_summary
    return payload


def build_discord_match_completed_payload(
    db_tournament: DbTournament,
    db_match: DbTournamentMatch,
    stage: Stage,
    db_slots: list[DbTournamentMatchSlot],
    db_participants_by_id: dict[ParticipantID, DbTournamentParticipant],
    winner_slot: int | None,
    score_data: dict[str, Any],
    ranking_data: dict[str, Any],
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        'stage_name': stage.name,
        'match_label': f'Match #{db_match.match_no}',
        'url': build_site_match_path(db_tournament.slug, db_match.id),
    }

    result_summary = build_discord_match_result_summary(
        stage=stage,
        db_slots=db_slots,
        db_participants_by_id=db_participants_by_id,
        winner_slot=winner_slot,
        score_data=score_data,
        ranking_data=ranking_data,
    )
    if result_summary:
        payload['result_summary'] = result_summary

    return payload


@dataclass(frozen=True, kw_only=True)
class _DiscordEventPresentation:
    embed_title: str
    description: str
    url: str | None
    color: int
    # Value of the "Event" field, if it differs from the embed title.
    event_label: str | None = None


def build_discord_message_payload(
    db_tournament: DbTournament,
    db_row: DbTournamentDiscordOutbox,
) -> dict[str, Any]:
    payload_data = db_row.payload_json or {}
    event_name = db_row.event_name
    url = build_absolute_notification_url(
        db_tournament.party_id,
        build_site_tournament_overview_path(db_tournament.slug),
    )

    presentation = _build_discord_event_presentation(
        db_tournament, event_name, payload_data, url
    )
    embed_title = presentation.embed_title
    url = presentation.url

    fields = _build_discord_message_fields(
        db_tournament,
        event_name,
        payload_data,
        presentation.event_label or embed_title,
        url,
    )

    embed: dict[str, Any] = {
        'title': embed_title[:256],
        'description': presentation.description[:4096],
        'color': presentation.color,
        'fields': fields,
        'timestamp': db_row.created_at.replace(microsecond=0).isoformat() + 'Z',
    }
    apply_sender_to_embed(
        embed, get_notification_sender(db_tournament.party_id)
    )
    if url:
        embed['url'] = url

    return {
        'allowed_mentions': {'parse': []},
        'embeds': [embed],
    }


_DISCORD_DEFAULT_COLOR = 0xFF2B00
_DISCORD_DEFAULT_DESCRIPTION = lazy_gettext('There is a new tournament update.')


def _build_discord_event_presentation(
    db_tournament: DbTournament,
    event_name: str,
    payload_data: dict[str, Any],
    url: str | None,
) -> _DiscordEventPresentation:
    """Return embed title, description, link and color for the event."""
    build_presentation = _DISCORD_EVENT_PRESENTATION_BUILDERS.get(
        event_name, _build_discord_generic_update_presentation
    )
    return build_presentation(db_tournament, payload_data, url)


def _build_discord_manual_announcement_presentation(
    db_tournament: DbTournament,
    payload_data: dict[str, Any],
    url: str | None,
) -> _DiscordEventPresentation:
    description = str(payload_data.get('body') or '').strip() or str(
        _DISCORD_DEFAULT_DESCRIPTION
    )
    title = str(payload_data.get('title') or '').strip()
    return _DiscordEventPresentation(
        embed_title=title or gettext('Tournament update'),
        description=description,
        url=_get_discord_custom_url(db_tournament, payload_data, url),
        color=_DISCORD_DEFAULT_COLOR,
        event_label=gettext('Tournament update'),
    )


def _build_discord_match_completed_presentation(
    db_tournament: DbTournament,
    payload_data: dict[str, Any],
    url: str | None,
) -> _DiscordEventPresentation:
    description = build_discord_match_completed_description(
        db_tournament.title, payload_data
    )
    return _DiscordEventPresentation(
        embed_title=gettext('Match finished'),
        description=description,
        url=_get_discord_custom_url(db_tournament, payload_data, url),
        color=0x3B82F6,
    )


def _get_discord_custom_url(
    db_tournament: DbTournament,
    payload_data: dict[str, Any],
    url: str | None,
) -> str | None:
    """Return the payload's own link (made absolute), if any, else `url`."""
    custom_url = str(payload_data.get('url') or '').strip()
    if custom_url:
        return build_absolute_notification_url(
            db_tournament.party_id, custom_url
        )
    return url


def _build_discord_stage_started_presentation(
    db_tournament: DbTournament,
    payload_data: dict[str, Any],
    url: str | None,
) -> _DiscordEventPresentation:
    title = db_tournament.title
    stage_name = str(payload_data.get('stage_name') or '').strip()
    stage_started_text = (
        gettext('%(stage_name)s has started.', stage_name=stage_name)
        if stage_name
        else gettext('A new stage has started.')
    )
    description = f'**{title}**\n{stage_started_text}'
    return _DiscordEventPresentation(
        embed_title=gettext('Stage started'),
        description=description,
        url=url,
        color=0xF97316,
    )


def _build_discord_tournament_finished_presentation(
    db_tournament: DbTournament,
    payload_data: dict[str, Any],
    url: str | None,
) -> _DiscordEventPresentation:
    description = build_discord_tournament_finished_description(
        db_tournament.title, payload_data
    )
    return _DiscordEventPresentation(
        embed_title=gettext('Tournament finished'),
        description=description,
        url=url,
        color=0x10B981,
    )


def _build_discord_tournament_canceled_presentation(
    db_tournament: DbTournament,
    payload_data: dict[str, Any],
    url: str | None,
) -> _DiscordEventPresentation:
    return _DiscordEventPresentation(
        embed_title=gettext('Tournament canceled'),
        description=(
            f'**{db_tournament.title}**\n'
            + gettext('The tournament was canceled.')
        ),
        url=url,
        color=0xEF4444,
    )


def _build_discord_tournament_live_presentation(
    db_tournament: DbTournament,
    payload_data: dict[str, Any],
    url: str | None,
) -> _DiscordEventPresentation:
    return _DiscordEventPresentation(
        embed_title=gettext('Tournament live'),
        description=(
            f'**{db_tournament.title}**\n'
            + gettext('The tournament is now live.')
        ),
        url=url,
        color=_DISCORD_DEFAULT_COLOR,
    )


def _build_discord_generic_update_presentation(
    db_tournament: DbTournament,
    payload_data: dict[str, Any],
    url: str | None,
) -> _DiscordEventPresentation:
    return _DiscordEventPresentation(
        embed_title=gettext('Tournament update'),
        description=(
            f'**{db_tournament.title}**\n{_DISCORD_DEFAULT_DESCRIPTION}'
        ),
        url=url,
        color=_DISCORD_DEFAULT_COLOR,
    )


_DISCORD_EVENT_PRESENTATION_BUILDERS: dict[
    str,
    Callable[
        [DbTournament, dict[str, Any], str | None],
        _DiscordEventPresentation,
    ],
] = {
    'manual_announcement': _build_discord_manual_announcement_presentation,
    'match_completed': _build_discord_match_completed_presentation,
    'stage_started': _build_discord_stage_started_presentation,
    'tournament_finished': _build_discord_tournament_finished_presentation,
    'tournament_canceled': _build_discord_tournament_canceled_presentation,
    'tournament_live': _build_discord_tournament_live_presentation,
}


def _build_discord_message_fields(
    db_tournament: DbTournament,
    event_name: str,
    payload_data: dict[str, Any],
    embed_title: str,
    url: str | None,
) -> list[dict[str, Any]]:
    fields = [
        {
            'name': gettext('Tournament'),
            'value': db_tournament.title[:1024],
            'inline': True,
        },
        {'name': gettext('Event'), 'value': embed_title[:1024], 'inline': True},
    ]
    if url:
        link_text = gettext('Open tournament page')
        fields.append(
            {
                'name': gettext('Open link'),
                'value': f'[{link_text}]({url})',
                'inline': False,
            }
        )
    if event_name == 'tournament_finished':
        fields.extend(build_discord_tournament_finished_fields(payload_data))
    elif event_name == 'match_completed':
        fields.extend(build_discord_match_completed_fields(payload_data))
    return fields
