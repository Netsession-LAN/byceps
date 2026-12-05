"""
Participants are reminded once when the check-in window opens.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from datetime import datetime, timedelta

import pytest
from sqlalchemy import func, select, update

from byceps.database import db
from byceps.services.ticketing import (
    ticket_creation_service,
    ticket_user_management_service,
)
from byceps.services.tournament import (
    registration_service,
    stage_service,
    tournament_lifecycle_service,
    tournament_service,
)
from byceps.services.tournament.dbmodels import DbTournament
from byceps.services.tournament.models import (
    RegistrationMode,
    StageType,
    TournamentMode,
)
from byceps.services.tournament.notifications import checkin_reminders
from byceps.services.tournament.notifications.dbmodels import (
    DbTournamentNotification,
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


def test_checkin_reminder_is_sent_once_when_the_window_opens(
    admin_app, party, admin_user, make_user, make_ticket_category
):
    tournament, _, players = _tournament_with_players(
        party, admin_user, make_user, make_ticket_category, 2
    )

    def reminders():
        return db.session.scalar(
            select(func.count())
            .select_from(DbTournamentNotification)
            .filter_by(tournament_id=tournament.id, kind='checkin_open')
        )

    _set_window(tournament.id, 5, 30)  # not open yet
    checkin_reminders.send_due_checkin_reminders()
    assert reminders() == 0

    _set_window(tournament.id, -1, 30)
    checkin_reminders.send_due_checkin_reminders()
    assert reminders() == len(players)

    checkin_reminders.send_due_checkin_reminders()
    assert reminders() == len(players)


def _tournament_with_players(
    party, admin_user, make_user, make_ticket_category, n
):
    tournament = tournament_service.create_tournament(
        party.id,
        'tournament-checkin-' + generate_token().lower(),
        admin_user,
        TournamentFieldValues(
            title='NS Checkin',
            mode=TournamentMode.duel,
            registration_mode=RegistrationMode.solo,
        ),
    ).unwrap()
    stage = stage_service.create_stage(
        party.id,
        tournament.id,
        stage_service.StageDetails(
            type=StageType.single_elimination,
            name='SE',
            settings={'include_consolation_final': False},
        ),
        admin_user,
    ).unwrap()
    players = []
    for _ in range(n):
        player = make_user('NS_Checkin_' + generate_token())
        category = make_ticket_category(
            party.id, 'NS-Ticket-' + generate_token()
        )
        ticket = ticket_creation_service.create_ticket(category, player)
        ticket_user_management_service.appoint_user(ticket.id, player, player)
        assert registration_service.register_user(
            party.id, tournament.id, player
        ).is_ok()
        players.append(player)
    assert tournament_lifecycle_service.publish_tournament(
        party.id, tournament.id, admin_user
    ).is_ok()
    return tournament, stage, players


def _set_window(tournament_id, open_offset_min, close_offset_min):
    now = datetime.utcnow()
    db.session.execute(
        update(DbTournament)
        .where(DbTournament.id == tournament_id)
        .values(
            checkin_open_at=now + timedelta(minutes=open_offset_min),
            checkin_close_at=now + timedelta(minutes=close_offset_min),
        )
    )
    db.session.commit()
