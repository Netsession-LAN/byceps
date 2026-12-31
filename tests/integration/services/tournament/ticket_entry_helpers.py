"""
Shared helpers for the tests of the participants from tickets.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from sqlalchemy import select

from byceps.database import db
from byceps.services.ticketing import (
    ticket_creation_service,
    ticket_user_management_service,
)
from byceps.services.tournament.dbmodels import DbTournamentParticipant
from byceps.services.tournament.ticket_entries import (
    extension,  # noqa: F401  # registers the hooks
    reconciliation_service,
    source_service,
)
from byceps.services.tournament.ticket_entries.dbmodels import (
    DbTournamentTicketEntry,
)
from byceps.services.tournament.tournament_queries import (
    ACTIVE_PARTICIPANT_STATUS_VALUES,
)

from tests.helpers import generate_token

from .service_test_helpers import _create_solo_duel, _make_users


def create_tournament(party, admin_user, **fields):
    return _create_solo_duel(
        party.id, admin_user, 'tournament-tickets-', 'NS Tickets', **fields
    )


def create_category(party, make_ticket_category):
    return make_ticket_category(party.id, 'Player-' + generate_token())


def assign_category(party, tournament, category, admin_user, division=None):
    result = source_service.create_source(
        party.id,
        tournament.id,
        category.id,
        division.id if division is not None else None,
        admin_user,
    )
    assert result.is_ok(), result
    return result.unwrap()


def make_players(make_user, count):
    return _make_users(make_user, 'NS_Tix_', count)


def issue_ticket(category, user):
    """Issue a ticket of the category that the user owns and uses."""
    ticket = issue_unused_ticket(category, user)
    assert ticket_user_management_service.appoint_user(
        ticket.id, user, user
    ).is_ok()
    return ticket


def issue_unused_ticket(category, owner):
    """Issue a ticket of the category that nobody uses."""
    return ticket_creation_service.create_ticket(category, owner)


def reconcile(party, tournament, admin_user):
    result = reconciliation_service.reconcile_tournament(
        party.id, tournament.id, admin_user
    )
    assert result.is_ok(), result
    return result.unwrap()


def active_user_ids(tournament) -> list:
    """Return the users of the active participants (a user twice if
    they take part twice)."""
    db.session.expire_all()
    return sorted(
        db.session.scalars(
            select(DbTournamentParticipant.user_id)
            .filter_by(tournament_id=tournament.id)
            .filter(
                DbTournamentParticipant.status.in_(
                    ACTIVE_PARTICIPANT_STATUS_VALUES
                )
            )
        ).all(),
        key=str,
    )


def entered_ticket_ids(tournament) -> list:
    db.session.expire_all()
    return sorted(
        db.session.scalars(
            select(DbTournamentTicketEntry.ticket_id)
            .join(
                DbTournamentParticipant,
                DbTournamentParticipant.id
                == DbTournamentTicketEntry.participant_id,
            )
            .filter(DbTournamentParticipant.tournament_id == tournament.id)
            .filter(DbTournamentTicketEntry.ticket_id.is_not(None))
        ).all(),
        key=str,
    )


def participant_id_of(tournament, user_id):
    db.session.expire_all()
    return db.session.scalar(
        select(DbTournamentParticipant.id)
        .filter_by(tournament_id=tournament.id, user_id=user_id)
        .filter(
            DbTournamentParticipant.status.in_(ACTIVE_PARTICIPANT_STATUS_VALUES)
        )
    )
