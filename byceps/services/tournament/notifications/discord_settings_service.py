"""
byceps.services.tournament.notifications.discord_settings_service
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Discord settings of a tournament (forum thread and direct messages).

A tournament without a settings row has the default settings, i.e.
Discord is off.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from sqlalchemy import delete

from byceps.database import db
from byceps.services.tournament.dbmodels import DbTournament
from byceps.services.tournament.models import TournamentID

from .dbmodels import DbTournamentDiscordSettings
from .model_conversion import db_discord_settings_to_model
from .models import TournamentDiscordSettings


def get_discord_settings(
    tournament_id: TournamentID,
) -> TournamentDiscordSettings:
    """Return the tournament's Discord settings (or the defaults)."""
    return db_discord_settings_to_model(get_db_discord_settings(tournament_id))


def is_discord_forum_enabled(tournament_id: TournamentID) -> bool:
    """Return true if the tournament posts to a Discord forum thread."""
    return get_db_discord_settings(tournament_id).discord_enabled


def is_discord_forum_event_selected(
    db_tournament: DbTournament, event_name: str
) -> bool:
    """Return true if the tournament posts that event to its forum
    thread."""
    db_settings = discord_settings_of(db_tournament)
    return db_settings.discord_enabled and event_name in (
        db_settings.discord_event_mask or []
    )


def discord_settings_of(
    db_tournament: DbTournament,
) -> DbTournamentDiscordSettings:
    """Return the tournament's Discord settings to read them."""
    return get_db_discord_settings(db_tournament.id)


def get_db_discord_settings(
    tournament_id: TournamentID,
) -> DbTournamentDiscordSettings:
    """Return the tournament's settings row to read it.

    Without a row, return an unsaved one with the default settings; do
    not change it (use `get_or_create_db_discord_settings` for that).
    """
    db_settings = db.session.get(DbTournamentDiscordSettings, tournament_id)
    if db_settings is None:
        return DbTournamentDiscordSettings(tournament_id)

    return db_settings


def get_or_create_db_discord_settings(
    tournament_id: TournamentID,
) -> DbTournamentDiscordSettings:
    """Return the tournament's settings row; add it if missing."""
    db_settings = db.session.get(DbTournamentDiscordSettings, tournament_id)
    if db_settings is None:
        db_settings = DbTournamentDiscordSettings(tournament_id)
        db.session.add(db_settings)

    return db_settings


def delete_discord_settings(tournament_id: TournamentID) -> None:
    """Delete the tournament's settings row (without committing)."""
    db.session.execute(
        delete(DbTournamentDiscordSettings).filter_by(
            tournament_id=tournament_id
        )
    )
