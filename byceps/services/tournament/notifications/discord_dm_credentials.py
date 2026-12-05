"""
byceps.services.tournament.notifications.discord_dm_credentials
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Discord bot credentials from the Discord DM configuration.
"""

from __future__ import annotations

from collections.abc import Sequence

from flask_babel import gettext
from sqlalchemy import select
from sqlalchemy.exc import DBAPIError

from byceps.database import db
from byceps.services.party.models import PartyID
from byceps.util.result import Err, Ok, Result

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


def get_configured_discord_bot_credentials() -> Result[
    tuple[str, str] | None, str
]:
    try:
        db_configs = db.session.scalars(
            select(DbTournamentDiscordDmConfig)
        ).all()
    except DBAPIError as exc:
        if is_missing_discord_dm_table_error(exc):
            db.session.rollback()
            return Ok(None)
        raise

    credentials = _collect_discord_bot_credentials(db_configs)

    if not credentials:
        return Ok(None)

    if len(credentials) > 1:
        return Err(
            gettext('Several different Discord bot configurations are active.')
        )

    return Ok(next(iter(credentials)))


def _collect_discord_bot_credentials(
    db_configs: Sequence[DbTournamentDiscordDmConfig],
) -> set[tuple[str, str]]:
    credentials: set[tuple[str, str]] = set()
    for db_config in db_configs:
        if not db_config.application_id or not db_config.bot_token_encrypted:
            continue

        bot_token = decrypt_discord_dm_bot_token(db_config.bot_token_encrypted)
        if not bot_token:
            continue

        credentials.add((db_config.application_id, bot_token))

    return credentials
