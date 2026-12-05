"""
byceps.services.tournament.notifications.notification_cleanup
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Delete the notification data of a tournament that is being deleted.

:Copyright: 2014-2026 Jochen Kupperschmidt
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from sqlalchemy import delete, select

from byceps.database import db
from byceps.services.tournament.models import TournamentID

from .dbmodels import (
    DbTournamentBrowserPushOutbox,
    DbTournamentDiscordDmOutbox,
    DbTournamentDiscordOutbox,
    DbTournamentNotification,
)
from .discord_settings_service import delete_discord_settings


def delete_notification_data_for_tournament(
    tournament_id: TournamentID,
) -> None:
    """Delete the rows that reference the tournament or its notifications."""
    # Delete rows referencing the tournament or its notifications explicitly,
    # independent of whether the database has `ON DELETE CASCADE` on those
    # foreign keys (tables created from the models did not).
    notification_ids = select(DbTournamentNotification.id).filter_by(
        tournament_id=tournament_id
    )
    db.session.execute(
        delete(DbTournamentBrowserPushOutbox).filter(
            DbTournamentBrowserPushOutbox.notification_id.in_(notification_ids)
        )
    )
    db.session.execute(
        delete(DbTournamentDiscordDmOutbox).filter(
            DbTournamentDiscordDmOutbox.notification_id.in_(notification_ids)
        )
    )
    db.session.execute(
        delete(DbTournamentNotification).filter_by(tournament_id=tournament_id)
    )
    db.session.execute(
        delete(DbTournamentDiscordOutbox).filter_by(tournament_id=tournament_id)
    )
    delete_discord_settings(tournament_id)
