"""
byceps.services.tournament.ticket_entries.models
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import NewType
from uuid import UUID

from byceps.services.ticketing.models.ticket import TicketCategoryID
from byceps.services.tournament.divisions.models import DivisionID
from byceps.services.tournament.models import TournamentID


TicketSourceID = NewType('TicketSourceID', UUID)


@dataclass(frozen=True, kw_only=True)
class TicketSource:
    """The tickets of a category are the registration for a tournament,
    or for one of its divisions."""

    id: TicketSourceID
    tournament_id: TournamentID
    ticket_category_id: TicketCategoryID
    division_id: DivisionID | None  # `None`: the whole tournament
    created_at: datetime
    reconciled_at: datetime | None
