"""
byceps.services.tournament.late_registration.dbmodels
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Which tournaments take late registrations.

The tables of the core stay as they are.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.schema import ForeignKey
from sqlalchemy.types import Uuid

from byceps.database import db
from byceps.services.tournament.models import TournamentID


class DbTournamentLateRegistration(db.Model):
    """The tournament takes registrations after it has started, until
    its field is drawn."""

    __tablename__ = 'tournament_late_registrations'

    tournament_id: Mapped[TournamentID] = mapped_column(
        Uuid, ForeignKey('tournaments.id', ondelete='CASCADE'), primary_key=True
    )
    created_at: Mapped[datetime]

    def __init__(
        self, tournament_id: TournamentID, created_at: datetime
    ) -> None:
        self.tournament_id = tournament_id
        self.created_at = created_at
