"""
Deleting a tournament also deletes its notifications, their outbox
rows and its Discord settings.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from datetime import datetime
from uuid import uuid4

import pytest
from sqlalchemy import select

from byceps.database import db
from byceps.services.tournament import (
    tournament_lifecycle_service,
    tournament_service,
)
from byceps.services.tournament.models import (
    RegistrationMode,
    TournamentMode,
)
from byceps.services.tournament.notifications import discord_service
from byceps.services.tournament.notifications.dbmodels import (
    DbTournamentBrowserPushOutbox,
    DbTournamentDiscordDmOutbox,
    DbTournamentDiscordSettings,
    DbTournamentNotification,
)
from byceps.services.tournament.notifications.models import (
    DiscordConfiguration,
)
from byceps.services.tournament.notifications.signal_handlers import (
    connect_signals,
)
from byceps.services.tournament.tourney_tournament_fields import (
    TournamentFieldValues,
)

from tests.helpers import generate_token


@pytest.fixture(scope='module', autouse=True)
def _connect_notification_signals():
    """The notifications are only connected when their blueprints are
    registered; tests of the services alone connect them here."""
    connect_signals()


def test_delete_tournament_removes_notifications_and_outboxes(
    admin_app, party, admin_user, user
):
    tournament = _create_tournament(party, admin_user)
    _configure_discord(party, tournament, admin_user)
    notification_id = _add_notification_with_outboxes(tournament, user)
    assert _count(DbTournamentDiscordSettings, tournament_id=tournament.id) == 1

    delete_result = tournament_lifecycle_service.delete_tournament(
        party.id, tournament.id, admin_user
    )
    assert delete_result.is_ok()

    assert _count(DbTournamentNotification, id=notification_id) == 0
    assert (
        _count(
            DbTournamentBrowserPushOutbox,
            notification_id=notification_id,
        )
        == 0
    )
    assert (
        _count(DbTournamentDiscordDmOutbox, notification_id=notification_id)
        == 0
    )
    assert _count(DbTournamentDiscordSettings, tournament_id=tournament.id) == 0


def _create_tournament(party, admin_user):
    return tournament_service.create_tournament(
        party.id,
        'tournament-delete-notifications-' + generate_token().lower(),
        admin_user,
        TournamentFieldValues(
            title='NS Delete Notifications',
            mode=TournamentMode.duel,
            registration_mode=RegistrationMode.solo,
        ),
    ).unwrap()


def _configure_discord(party, tournament, admin_user) -> None:
    assert discord_service.configure_discord(
        party.id,
        tournament.id,
        admin_user,
        DiscordConfiguration(
            enabled=False,
            forum_channel_id=None,
            discord_forum_image_url=None,
            applied_tag_ids=[],
            event_mask=[],
            discord_dm_enabled=False,
            discord_dm_event_mask=[],
        ),
    ).is_ok()


def _add_notification_with_outboxes(tournament, user):
    now = datetime.utcnow()
    notification_id = uuid4()
    db.session.add(
        DbTournamentNotification(
            notification_id, tournament.id, user.id, 'test', {}, now
        )
    )
    db.session.flush()
    db.session.add(DbTournamentBrowserPushOutbox(uuid4(), notification_id, now))
    db.session.add(DbTournamentDiscordDmOutbox(uuid4(), notification_id, now))
    db.session.commit()
    return notification_id


def _count(model, **filters):
    return len(db.session.scalars(select(model).filter_by(**filters)).all())
