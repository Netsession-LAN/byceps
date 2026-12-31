"""
byceps.services.tournament.waitlist.dbmodels
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Which tournaments have a waiting list, and who is waiting.

The tables of the core stay as they are.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import false
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.schema import ForeignKey
from sqlalchemy.types import Uuid

from byceps.database import db
from byceps.services.tournament.models import ParticipantID, TournamentID


class DbTournamentWaitlist(db.Model):
    """The tournament has a waiting list.

    `notify_released`: tell those still waiting when the field is drawn
    that they have not got a place.
    """

    __tablename__ = 'tournament_waitlists'

    tournament_id: Mapped[TournamentID] = mapped_column(
        Uuid, ForeignKey('tournaments.id', ondelete='CASCADE'), primary_key=True
    )
    created_at: Mapped[datetime]
    notify_released: Mapped[bool] = mapped_column(server_default=false())

    def __init__(
        self,
        tournament_id: TournamentID,
        created_at: datetime,
        notify_released: bool = False,
    ) -> None:
        self.tournament_id = tournament_id
        self.created_at = created_at
        self.notify_released = notify_released


class DbTournamentWaitlistEntry(db.Model):
    """The participant is waiting for a place in the field."""

    __tablename__ = 'tournament_waitlist_entries'

    participant_id: Mapped[ParticipantID] = mapped_column(
        Uuid,
        ForeignKey('tournament_participants.id', ondelete='CASCADE'),
        primary_key=True,
    )
    tournament_id: Mapped[TournamentID] = mapped_column(
        Uuid, ForeignKey('tournaments.id', ondelete='CASCADE'), index=True
    )
    created_at: Mapped[datetime]

    def __init__(
        self,
        participant_id: ParticipantID,
        tournament_id: TournamentID,
        created_at: datetime,
    ) -> None:
        self.participant_id = participant_id
        self.tournament_id = tournament_id
        self.created_at = created_at
