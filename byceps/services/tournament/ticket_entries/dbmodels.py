"""
byceps.services.tournament.ticket_entries.dbmodels
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Which ticket categories are the registration for a tournament, and
which participant was entered from which ticket.

The tables of the core and of the ticketing stay as they are.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.schema import ForeignKey
from sqlalchemy.types import Uuid

from byceps.database import db
from byceps.services.ticketing.models.ticket import TicketCategoryID, TicketID
from byceps.services.tournament.divisions.models import DivisionID
from byceps.services.tournament.models import ParticipantID, TournamentID

from .models import TicketSourceID


class DbTournamentTicketSource(db.Model):
    """The tickets of a category are the registration for a tournament,
    or for one of its divisions.

    A category is the registration for one tournament only, as a ticket
    enters its user once.
    """

    __tablename__ = 'tournament_ticket_sources'

    id: Mapped[TicketSourceID] = mapped_column(Uuid, primary_key=True)
    tournament_id: Mapped[TournamentID] = mapped_column(
        Uuid, ForeignKey('tournaments.id', ondelete='CASCADE'), index=True
    )
    ticket_category_id: Mapped[TicketCategoryID] = mapped_column(
        Uuid,
        ForeignKey('ticket_categories.id', ondelete='CASCADE'),
        unique=True,
    )
    # `None`: the whole tournament
    division_id: Mapped[DivisionID | None] = mapped_column(
        Uuid,
        ForeignKey('tournament_divisions.id', ondelete='SET NULL'),
        index=True,
    )
    created_at: Mapped[datetime]
    reconciled_at: Mapped[datetime | None]

    def __init__(
        self,
        source_id: TicketSourceID,
        tournament_id: TournamentID,
        ticket_category_id: TicketCategoryID,
        division_id: DivisionID | None,
        created_at: datetime,
    ) -> None:
        self.id = source_id
        self.tournament_id = tournament_id
        self.ticket_category_id = ticket_category_id
        self.division_id = division_id
        self.created_at = created_at


class DbTournamentTicketEntry(db.Model):
    """A participant was entered from a ticket.

    Only such participants are withdrawn by the reconciliation; those
    added by hand stay. The ticket is cleared when the participant is
    withdrawn (or the ticket deleted), so that it can enter its next
    user.
    """

    __tablename__ = 'tournament_ticket_entries'

    participant_id: Mapped[ParticipantID] = mapped_column(
        Uuid,
        ForeignKey('tournament_participants.id', ondelete='CASCADE'),
        primary_key=True,
    )
    ticket_id: Mapped[TicketID | None] = mapped_column(
        Uuid, ForeignKey('tickets.id', ondelete='SET NULL'), unique=True
    )
    created_at: Mapped[datetime]

    def __init__(
        self,
        participant_id: ParticipantID,
        ticket_id: TicketID,
        created_at: datetime,
    ) -> None:
        self.participant_id = participant_id
        self.ticket_id = ticket_id
        self.created_at = created_at
