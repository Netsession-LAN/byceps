"""
Entering a tournament is noted for the player: registering alone,
founding a team and joining one.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from sqlalchemy import select

from byceps.database import db
from byceps.services.tournament import (
    registration_service,
    team_captain_service,
    team_invite_service,
)
from byceps.services.tournament.notifications.dbmodels import (
    DbTournamentNotification,
)
from byceps.services.tournament.notifications.signal_handlers import (
    connect_signals,
)

from .service_test_helpers import (
    _create_solo_duel,
    _create_team_duel,
    _give_tickets,
    _invite_code,
    _make_users,
)


def _registrations(tournament_id) -> set[tuple]:
    return {
        (n.user_id, n.payload_json['participant_id'])
        for n in db.session.scalars(
            select(DbTournamentNotification).filter_by(
                tournament_id=tournament_id, kind='registration_created'
            )
        )
    }


def test_alone_founding_and_joining_are_noted(
    admin_app, party, admin_user, make_user, make_ticket_category
):
    connect_signals()
    solo_tournament = _create_solo_duel(
        party.id, admin_user, 'tournament-noted-', 'NS Noted Solo'
    )
    team_tournament = _create_team_duel(
        party.id,
        admin_user,
        'tournament-noted-',
        'NS Noted Teams',
        team_size=2,
        substitute_count=0,
    )
    solo, captain, teammate = _make_users(make_user, 'NS_Noted_', 3)
    _give_tickets(party.id, [solo, captain, teammate], make_ticket_category)

    entry = registration_service.register_user(
        party.id, solo_tournament.id, solo
    ).unwrap()
    team = team_captain_service.create_team_for_captain(
        party.id, team_tournament.id, captain, 'Noted Team'
    ).unwrap()
    team_invite_service.join_team_by_invite_code(
        party.id, team_tournament.id, _invite_code(team.id), teammate
    ).unwrap()

    assert _registrations(solo_tournament.id) == {(solo.id, str(entry.id))}
    assert _registrations(team_tournament.id) == {
        (captain.id, str(team.id)),
        (teammate.id, str(team.id)),
    }
