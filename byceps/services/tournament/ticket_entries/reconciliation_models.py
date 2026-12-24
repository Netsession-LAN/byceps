"""
byceps.services.tournament.ticket_entries.reconciliation_models
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

What the reconciliation reads and what it returns.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import Enum

from byceps.services.ticketing.models.ticket import TicketID
from byceps.services.tournament.divisions.models import DivisionID
from byceps.services.tournament.models import ParticipantID
from byceps.services.user.models import UserID


# input


@dataclass(frozen=True, kw_only=True)
class SourceTicket:
    """A valid (not revoked) ticket of an assigned category."""

    id: TicketID
    created_at: datetime
    user_id: UserID | None
    division_id: DivisionID | None  # of its category; `None`: whole field


@dataclass(frozen=True, kw_only=True)
class TicketEntry:
    """A participant entered from a ticket."""

    participant_id: ParticipantID
    ticket_id: TicketID | None  # `None`: let go of its ticket
    user_id: UserID | None
    division_id: DivisionID | None  # of the participant
    is_active: bool  # not withdrawn
    is_drawn: bool  # must not be withdrawn automatically any more


@dataclass(frozen=True, kw_only=True)
class FieldState:
    # where users can still be entered: divisions, `None` for the whole
    # field
    open_targets: frozenset[DivisionID | None]
    # free places of the whole field (`None`) and of the divisions;
    # without a key: no limit
    free_places: dict[DivisionID | None, int]
    # users who take part without a ticket entry (e.g. added by hand)
    other_user_ids: frozenset[UserID]


# output


class TicketState(Enum):
    entered = 'entered'
    to_be_entered = 'to_be_entered'
    without_user = 'without_user'
    second_ticket = 'second_ticket'
    registered_otherwise = 'registered_otherwise'
    field_drawn = 'field_drawn'
    field_full = 'field_full'
    withdrawn = 'withdrawn'  # by an admin; not entered again


class LossReason(Enum):
    ticket_revoked = 'ticket_revoked'  # or deleted
    ticket_passed_on = 'ticket_passed_on'


@dataclass(frozen=True, kw_only=True)
class Addition:
    ticket_id: TicketID
    user_id: UserID
    division_id: DivisionID | None


@dataclass(frozen=True, kw_only=True)
class Withdrawal:
    participant_id: ParticipantID
    reason: LossReason


@dataclass(frozen=True, kw_only=True)
class Transfer:
    """The entry moves to another valid ticket of the same user."""

    participant_id: ParticipantID
    ticket_id: TicketID


@dataclass(frozen=True, kw_only=True)
class TicketStatus:
    ticket_id: TicketID
    user_id: UserID | None
    state: TicketState


@dataclass(frozen=True, kw_only=True)
class Hint:
    """A drawn participant has lost the ticket; an admin decides."""

    participant_id: ParticipantID
    user_id: UserID | None
    reason: LossReason


@dataclass(frozen=True, kw_only=True)
class Reconciliation:
    additions: list[Addition]
    withdrawals: list[Withdrawal]
    transfers: list[Transfer]
    # entries of withdrawn participants that let go of their ticket
    releases: list[ParticipantID]
    ticket_statuses: list[TicketStatus]
    hints: list[Hint]

    @property
    def change_count(self) -> int:
        return (
            len(self.additions)
            + len(self.withdrawals)
            + len(self.transfers)
            + len(self.releases)
        )
