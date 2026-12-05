"""
byceps.services.tournament.notifications.discord_dm_credentials
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Discord bot credentials from the Discord DM configuration.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.exc import DBAPIError

from byceps.database import db
from byceps.services.party.models import PartyID

from .dbmodels import DbTournamentDiscordDmConfig
from .discord_dm_config import (
    is_missing_discord_dm_table_error,
)
from .discord_dm_token import (
    _mask_discord_dm_bot_token,
    decrypt_discord_dm_bot_token,
)


def get_masked_discord_dm_bot_token(party_id: PartyID) -> str:
    try:
        db_config = db.session.get(DbTournamentDiscordDmConfig, party_id)
    except DBAPIError as exc:
        if is_missing_discord_dm_table_error(exc):
            db.session.rollback()
            return ''
        raise

    if db_config is None or not db_config.bot_token_encrypted:
        return ''

    return _mask_discord_dm_bot_token(
        decrypt_discord_dm_bot_token(db_config.bot_token_encrypted)
    )


def get_discord_bot_credentials_for_party(
    party_id: PartyID,
) -> tuple[str, str] | None:
    """Return application ID and token of the party's Discord bot, or
    `None` if none is configured.

    The Discord forum uses the bot also if direct messages are not
    enabled for the party.
    """
    try:
        db_config = db.session.get(DbTournamentDiscordDmConfig, party_id)
    except DBAPIError as exc:
        if is_missing_discord_dm_table_error(exc):
            db.session.rollback()
            return None
        raise

    if db_config is None:
        return None

    return _get_discord_bot_credentials(db_config)


def get_configured_discord_bot_tokens() -> set[str]:
    """Return the distinct tokens of the bots configured for all parties."""
    try:
        db_configs = db.session.scalars(
            select(DbTournamentDiscordDmConfig)
        ).all()
    except DBAPIError as exc:
        if is_missing_discord_dm_table_error(exc):
            db.session.rollback()
            return set()
        raise

    return {
        bot_token
        for _, bot_token in filter(
            None, map(_get_discord_bot_credentials, db_configs)
        )
    }


def _get_discord_bot_credentials(
    db_config: DbTournamentDiscordDmConfig,
) -> tuple[str, str] | None:
    if not db_config.application_id or not db_config.bot_token_encrypted:
        return None

    bot_token = decrypt_discord_dm_bot_token(db_config.bot_token_encrypted)
    if not bot_token:
        return None

    return db_config.application_id, bot_token
