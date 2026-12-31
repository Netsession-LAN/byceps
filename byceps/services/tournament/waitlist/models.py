"""
byceps.services.tournament.waitlist.models
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import Enum

from byceps.services.tournament.models import ParticipantID


class WaitlistEvent(Enum):
    """What makes the waiting list move."""

    place_freed = 'place_freed'  # a participant has left the field
    field_closing = 'field_closing'  # check-in ended, or about to draw
    by_admin = 'by_admin'  # an admin lets those waiting move up
    drawn = 'drawn'  # the field has been drawn


@dataclass(frozen=True, kw_only=True)
class FieldState:
    """The field of a tournament, as far as the waiting list cares."""

    participant_limit: int | None
    participant_count: int
    checked_in_count: int
    has_checkin: bool
    checkin_closed: bool
    drawn: bool


@dataclass(frozen=True, kw_only=True)
class WaitingParticipant:
    participant_id: ParticipantID
    checked_in: bool


@dataclass(frozen=True, kw_only=True)
class WaitlistChanges:
    """Who moves up into the field, and who leaves the waiting list
    without a place."""

    promoted: list[ParticipantID]
    released: list[ParticipantID]


@dataclass(frozen=True, kw_only=True)
class WaitlistEntry:
    """A participant on the waiting list, for display."""

    participant_id: ParticipantID
    name: str
    position: int
    checked_in: bool
    created_at: datetime
