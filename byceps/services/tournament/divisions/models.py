"""
byceps.services.tournament.divisions.models
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import NewType
from uuid import UUID

from byceps.services.tournament.models import StageID, TournamentID


DivisionID = NewType('DivisionID', UUID)


@dataclass(frozen=True, kw_only=True)
class DivisionFields:
    """What an admin enters for a division."""

    name: str
    participant_limit: int | None = None
    starts_at: datetime | None = None
    checkin_open_at: datetime | None = None
    checkin_close_at: datetime | None = None


@dataclass(frozen=True, kw_only=True)
class Division:
    id: DivisionID
    tournament_id: TournamentID
    position: int
    name: str
    participant_limit: int | None
    starts_at: datetime | None
    checkin_open_at: datetime | None
    checkin_close_at: datetime | None
    stage_id: StageID | None

    @property
    def has_own_checkin(self) -> bool:
        return (
            self.checkin_open_at is not None
            and self.checkin_close_at is not None
        )
