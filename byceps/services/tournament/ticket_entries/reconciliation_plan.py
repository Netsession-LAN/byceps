"""
byceps.services.tournament.ticket_entries.reconciliation_plan
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

What a reconciliation has decided so far: the changes and hints, the
users who have a ticket that counts, the tickets that stay with an
entry, and the free places.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from byceps.services.ticketing.models.ticket import TicketID
from byceps.services.tournament.divisions.models import DivisionID
from byceps.services.tournament.models import ParticipantID
from byceps.services.user.models import UserID

from .reconciliation_models import (
    Addition,
    FieldState,
    Hint,
    Reconciliation,
    SourceTicket,
    TicketEntry,
    TicketState,
    TicketStatus,
    Transfer,
    Withdrawal,
)


class Plan:
    def __init__(
        self, field: FieldState, ordered_tickets: list[SourceTicket]
    ) -> None:
        self.field = field
        self.tickets_by_id = {ticket.id: ticket for ticket in ordered_tickets}
        self.free_places = dict(field.free_places)
        # users who have a ticket that counts
        self.claimed_user_ids: set[UserID] = set()
        # tickets that stay with (or move to) an entry
        self.held_ticket_ids: set[TicketID] = set()
        self.additions: list[Addition] = []
        self.withdrawals: list[Withdrawal] = []
        self.transfers: list[Transfer] = []
        self.releases: list[ParticipantID] = []
        self.ticket_statuses: list[TicketStatus] = []
        self.hints: list[Hint] = []

    def find_ticket(self, ticket_id: TicketID | None) -> SourceTicket | None:
        if ticket_id is None:
            return None
        return self.tickets_by_id.get(ticket_id)

    def keep(
        self, entry: TicketEntry, ticket: SourceTicket, state: TicketState
    ) -> None:
        """The ticket stays with the entry (or moves to it)."""
        self.hold(ticket, entry.user_id, state)

    def hold(
        self, ticket: SourceTicket, user_id: UserID | None, state: TicketState
    ) -> None:
        self.held_ticket_ids.add(ticket.id)
        if user_id is not None:
            self.claimed_user_ids.add(user_id)
        self.set_state(ticket, state)

    def set_state(self, ticket: SourceTicket, state: TicketState) -> None:
        self.ticket_statuses.append(
            TicketStatus(
                ticket_id=ticket.id, user_id=ticket.user_id, state=state
            )
        )

    def withdraw(self, withdrawal: Withdrawal, entry: TicketEntry) -> None:
        self.withdrawals.append(withdrawal)
        for target in {None, entry.division_id}:
            if target in self.free_places:
                self.free_places[target] += 1

    def take_place(self, target: DivisionID | None) -> bool:
        """Take a place in the division (or the whole field), if one is
        free in it and in the whole field."""
        targets = {None, target}
        if any(self.free_places.get(key, 1) <= 0 for key in targets):
            return False
        for key in targets:
            if key in self.free_places:
                self.free_places[key] -= 1
        return True

    def to_reconciliation(self) -> Reconciliation:
        return Reconciliation(
            additions=self.additions,
            withdrawals=self.withdrawals,
            transfers=self.transfers,
            releases=self.releases,
            ticket_statuses=self.ticket_statuses,
            hints=self.hints,
        )
