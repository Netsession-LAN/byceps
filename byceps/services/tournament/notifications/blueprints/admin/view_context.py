"""
byceps.services.tournament.notifications.blueprints.admin.view_context
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Notification, push recipient and Discord data of the tournament detail
page (a context provider of the core's detail page).

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

from byceps.services.party.models import PartyID
from byceps.services.tournament.notifications import (
    browser_push_service,
    discord_dm_service,
)
from byceps.services.tournament.notifications.discord_settings_service import (
    get_discord_settings,
)
from byceps.services.tournament.notifications.forms import (
    TournamentNotificationSendForm,
)
from byceps.services.user import user_service

from .discord_form import build_discord_form_for_settings


def _collect_push_status(
    party_id: PartyID, tournament_id: Any
) -> dict[str, Any]:
    browser_push_config = browser_push_service.get_browser_push_config(party_id)
    discord_dm_config = discord_dm_service.get_discord_dm_config(party_id)
    browser_push_subscribed_participant_count = browser_push_service.count_browser_push_subscribed_participants_for_tournament(
        party_id, tournament_id
    )
    browser_push_subscribed_user_ids = browser_push_service.get_browser_push_subscribed_user_ids_for_tournament(
        party_id, tournament_id
    )
    browser_push_outbox_entries = browser_push_service.get_recent_browser_push_outbox_entries_for_tournament(
        tournament_id
    )
    return {
        'browser_push_config': browser_push_config,
        'discord_dm_config': discord_dm_config,
        'browser_push_subscribed_participant_count': browser_push_subscribed_participant_count,
        'browser_push_subscribed_user_ids': browser_push_subscribed_user_ids,
        'browser_push_outbox_entries': browser_push_outbox_entries,
    }


def _collect_discord_data(
    tournament_id: Any, default_dm_event_mask: list[str]
) -> dict[str, Any]:
    settings = get_discord_settings(tournament_id)
    return {
        'discord_settings': settings,
        'discord_form': build_discord_form_for_settings(
            settings, default_dm_event_mask
        ),
        'discord_forum_thread_id': settings.discord_thread_id,
    }


def _get_outbox_user_ids(outbox_entries: list[dict[str, Any]]) -> set[Any]:
    return {
        entry['user_id']
        for entry in outbox_entries
        if entry.get('user_id') is not None
    }


def _iter_manager_user_ids(participants: list[Any]) -> Iterator[Any]:
    return (
        participant.manager_user_id
        for participant in participants
        if participant.manager_user_id is not None
    )


def _iter_member_user_ids(
    members_by_participant_id: dict[Any, Any],
) -> Iterator[Any]:
    return (
        member.user_id
        for members in members_by_participant_id.values()
        for member in members
    )


def _get_push_recipient_user_ids(
    participants: list[Any], members_by_participant_id: dict[Any, Any]
) -> set[Any]:
    browser_push_recipient_user_ids = {
        participant.user_id
        for participant in participants
        if participant.user_id is not None
    }
    browser_push_recipient_user_ids.update(_iter_manager_user_ids(participants))
    browser_push_recipient_user_ids.update(
        _iter_member_user_ids(members_by_participant_id)
    )
    return browser_push_recipient_user_ids


def _build_push_recipient_rows(
    party_id: PartyID, users_by_id: dict[Any, Any]
) -> list[dict[str, Any]]:
    return sorted(
        [
            {
                'user_id': user_id,
                'screen_name': user.screen_name,
                'subscription_count': browser_push_service.count_active_browser_push_subscriptions_for_user(
                    party_id, user_id
                ),
            }
            for user_id, user in users_by_id.items()
        ],
        key=lambda item: item['screen_name'].lower(),
    )


def collect_view_context(
    party_id: PartyID, tournament: Any, context: dict[str, Any]
) -> dict[str, Any]:
    """Return push and Discord status, push recipients, the Discord form
    and the form to send a notification."""
    data = _collect_push_status(party_id, tournament.id)
    data.update(
        _collect_discord_data(
            tournament.id, data['discord_dm_config'].default_event_mask
        )
    )
    data['notification_send_form'] = TournamentNotificationSendForm(
        data={
            'title': tournament.title,
            'target_url': f'/tournaments/{tournament.slug}',
        }
    )
    browser_push_outbox_user_ids = _get_outbox_user_ids(
        data['browser_push_outbox_entries']
    )
    browser_push_recipient_users_by_id = user_service.get_users_indexed_by_id(
        _get_push_recipient_user_ids(
            context['participants'], context['members_by_participant_id']
        )
    )
    data['browser_push_recipient_rows'] = _build_push_recipient_rows(
        party_id, browser_push_recipient_users_by_id
    )
    data['browser_push_outbox_users_by_id'] = (
        user_service.get_users_indexed_by_id(browser_push_outbox_user_ids)
    )
    return data
