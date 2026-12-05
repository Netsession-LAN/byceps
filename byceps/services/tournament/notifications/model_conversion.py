"""
byceps.services.tournament.notifications.model_conversion
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Convert database objects of the notifications to models.

:Copyright: 2014-2026 Jochen Kupperschmidt
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from .dbmodels import (
    DbTournamentBrowserPushConfig,
    DbTournamentDiscordDmConfig,
    DbTournamentDiscordSettings,
)
from .models import (
    BrowserPushConfig,
    DiscordDmConfig,
    TournamentDiscordSettings,
)


def db_browser_push_config_to_model(
    db_config: DbTournamentBrowserPushConfig,
) -> BrowserPushConfig:
    return BrowserPushConfig(
        party_id=db_config.party_id,
        enabled=db_config.enabled,
        vapid_public_key=db_config.vapid_public_key,
        created_at=db_config.created_at,
        updated_at=db_config.updated_at,
    )


def db_discord_dm_config_to_model(
    db_config: DbTournamentDiscordDmConfig,
) -> DiscordDmConfig:
    return DiscordDmConfig(
        party_id=db_config.party_id,
        enabled=db_config.enabled,
        application_id=db_config.application_id,
        default_event_mask=list(db_config.default_event_mask or []),
        created_at=db_config.created_at,
        updated_at=db_config.updated_at,
    )


def db_discord_settings_to_model(
    db_settings: DbTournamentDiscordSettings,
) -> TournamentDiscordSettings:
    return TournamentDiscordSettings(
        tournament_id=db_settings.tournament_id,
        discord_enabled=db_settings.discord_enabled,
        discord_forum_channel_id=db_settings.discord_forum_channel_id,
        discord_forum_image_url=db_settings.discord_forum_image_url,
        discord_thread_id=db_settings.discord_thread_id,
        discord_applied_tag_ids=list(db_settings.discord_applied_tag_ids or []),
        discord_event_mask=list(db_settings.discord_event_mask or []),
        discord_dm_enabled=db_settings.discord_dm_enabled,
        discord_dm_event_mask=list(db_settings.discord_dm_event_mask or []),
    )
