"""
byceps.services.tournament.divisions.dbmodels
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Divisions and which participant plays in which one.

The tables of the core stay as they are: a division names its stage,
and a participant is assigned in a table of its own.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.schema import ForeignKey, UniqueConstraint
from sqlalchemy.types import UnicodeText, Uuid

from byceps.database import db
from byceps.services.tournament.models import (
    ParticipantID,
    StageID,
    TournamentID,
)

from .models import DivisionFields, DivisionID


class DbTournamentDivision(db.Model):
    """A named part of the field of a tournament."""

    __tablename__ = 'tournament_divisions'
    __table_args__ = (
        UniqueConstraint('tournament_id', 'position'),
        UniqueConstraint('tournament_id', 'name'),
    )

    id: Mapped[DivisionID] = mapped_column(Uuid, primary_key=True)
    tournament_id: Mapped[TournamentID] = mapped_column(
        Uuid, ForeignKey('tournaments.id', ondelete='CASCADE'), index=True
    )
    position: Mapped[int]
    name: Mapped[str] = mapped_column(UnicodeText)
    participant_limit: Mapped[int | None]
    starts_at: Mapped[datetime | None]
    checkin_open_at: Mapped[datetime | None]
    checkin_close_at: Mapped[datetime | None]
    # the stage that plays the division
    stage_id: Mapped[StageID | None] = mapped_column(
        Uuid,
        ForeignKey('tournament_stages.id', ondelete='SET NULL'),
        unique=True,
    )
    created_at: Mapped[datetime]

    def __init__(
        self,
        division_id: DivisionID,
        tournament_id: TournamentID,
        position: int,
        fields: DivisionFields,
        created_at: datetime,
    ) -> None:
        self.id = division_id
        self.tournament_id = tournament_id
        self.position = position
        self.created_at = created_at
        self.apply(fields)

    def apply(self, fields: DivisionFields) -> None:
        self.name = fields.name
        self.participant_limit = fields.participant_limit
        self.starts_at = fields.starts_at
        self.checkin_open_at = fields.checkin_open_at
        self.checkin_close_at = fields.checkin_close_at


class DbTournamentDivisionParticipant(db.Model):
    """A participant plays in (at most) one division."""

    __tablename__ = 'tournament_division_participants'

    participant_id: Mapped[ParticipantID] = mapped_column(
        Uuid,
        ForeignKey('tournament_participants.id', ondelete='CASCADE'),
        primary_key=True,
    )
    division_id: Mapped[DivisionID] = mapped_column(
        Uuid,
        ForeignKey('tournament_divisions.id', ondelete='CASCADE'),
        index=True,
    )
    assigned_at: Mapped[datetime]

    def __init__(
        self,
        participant_id: ParticipantID,
        division_id: DivisionID,
        assigned_at: datetime,
    ) -> None:
        self.participant_id = participant_id
        self.division_id = division_id
        self.assigned_at = assigned_at
