"""
byceps.services.tournament.notifications.discord_service_validation
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Validation of a tournament's Discord configuration.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from flask_babel import gettext

from .discord_dm_service import (
    DISCORD_DM_SUPPORTED_NOTIFICATION_KINDS,
)
from .discord_ids import is_discord_id
from .models import DiscordConfiguration


DISCORD_SUPPORTED_EVENTS = {
    'manual_announcement',
    'match_completed',
    'stage_started',
    'tournament_canceled',
    'tournament_finished',
    'tournament_live',
}


def validate_discord_configuration(
    configuration: DiscordConfiguration,
) -> str | None:
    """Return the first validation error message, or `None` if valid.

    Expects a normalized forum channel ID and event masks.
    """
    return (
        _validate_discord_forum_channel_id(
            configuration.enabled, configuration.forum_channel_id
        )
        or _validate_discord_forum_event_mask(
            configuration.enabled, configuration.event_mask
        )
        or _validate_discord_dm_event_mask(
            configuration.discord_dm_enabled,
            configuration.discord_dm_event_mask,
        )
    )


def _validate_discord_forum_channel_id(
    enabled: bool, normalized_forum_channel_id: str | None
) -> str | None:
    if enabled and not normalized_forum_channel_id:
        return gettext('A Discord forum channel ID is required.')
    if normalized_forum_channel_id and not is_discord_id(
        normalized_forum_channel_id
    ):
        return gettext(
            'The Discord forum channel ID must consist of 17 to 20 digits.'
        )
    return None


def _validate_discord_forum_event_mask(
    enabled: bool, normalized_event_mask: list[str]
) -> str | None:
    invalid_events = sorted(
        set(normalized_event_mask).difference(DISCORD_SUPPORTED_EVENTS)
    )
    if invalid_events:
        return gettext(
            'Unknown Discord forum events: %(events)s',
            events=', '.join(invalid_events),
        )
    if enabled and not normalized_event_mask:
        return gettext('At least one Discord forum event must be selected.')
    return None


def _validate_discord_dm_event_mask(
    discord_dm_enabled: bool, discord_dm_event_mask: list[str]
) -> str | None:
    invalid_dm_events = sorted(
        set(discord_dm_event_mask).difference(
            DISCORD_DM_SUPPORTED_NOTIFICATION_KINDS
        )
    )
    if invalid_dm_events:
        return gettext(
            'Unknown Discord DM events: %(events)s',
            events=', '.join(invalid_dm_events),
        )

    normalized_discord_dm_event_mask = sorted(set(discord_dm_event_mask))
    if discord_dm_enabled and not normalized_discord_dm_event_mask:
        return gettext('At least one Discord DM event must be selected.')

    return None


def validate_discord_applied_tag_ids(applied_tag_ids: list[str]) -> str | None:
    if not all(is_discord_id(t) for t in applied_tag_ids):
        return gettext('Discord tag IDs must consist of 17 to 20 digits.')
    return None
