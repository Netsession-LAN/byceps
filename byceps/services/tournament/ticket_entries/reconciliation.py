"""
byceps.services.tournament.ticket_entries.reconciliation
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Reconcile the field of a tournament with the tickets of its categories,
as a pure function: what should be (the valid tickets) and what is (the
entries from tickets) give the changes and the hints.

- A valid ticket with a user enters that user – unless the user takes
    part already, has an older ticket of these categories (one start per
    user), or the field is drawn or full. The oldest tickets come first.
- A participant whose ticket has been revoked or deleted, or passed on
    to another user, is withdrawn. If the participant has another valid
    ticket, the entry moves to that one instead.
- Once a participant has been drawn, nothing is changed: a hint asks
    an admin to decide.
- A participant an admin has withdrawn is not entered again for the
    same ticket.

Reconciling the outcome again changes nothing.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from collections.abc import Iterable

from .reconciliation_entries import reconcile_entries
from .reconciliation_models import (
    FieldState,
    Reconciliation,
    SourceTicket,
    TicketEntry,
)
from .reconciliation_plan import Plan
from .reconciliation_tickets import enter_ticket_users


def reconcile(
    tickets: Iterable[SourceTicket],
    entries: Iterable[TicketEntry],
    field: FieldState,
) -> Reconciliation:
    """Return the changes and hints that bring the field in line with
    the tickets."""
    ordered_tickets = sorted(
        tickets, key=lambda ticket: (ticket.created_at, str(ticket.id))
    )
    plan = Plan(field, ordered_tickets)

    reconcile_entries(
        sorted(entries, key=lambda entry: str(entry.participant_id)), plan
    )
    enter_ticket_users(ordered_tickets, plan)

    return plan.to_reconciliation()
