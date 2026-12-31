"""
byceps.services.tournament.ticket_entries.reconciliation_tickets
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Second step of a reconciliation: the users of the tickets that no entry
holds are entered, oldest ticket first, as far as the field allows.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from collections.abc import Sequence

from byceps.services.user.models import UserID

from .reconciliation_models import Addition, SourceTicket, TicketState
from .reconciliation_plan import Plan


def enter_ticket_users(
    ordered_tickets: Sequence[SourceTicket], plan: Plan
) -> None:
    for ticket in ordered_tickets:
        if ticket.id not in plan.held_ticket_ids:
            plan.set_state(ticket, _enter_ticket_user(ticket, plan))


def _enter_ticket_user(ticket: SourceTicket, plan: Plan) -> TicketState:
    user_id = ticket.user_id
    if user_id is None:
        return TicketState.without_user
    if user_id in plan.claimed_user_ids:
        return TicketState.second_ticket

    plan.claimed_user_ids.add(user_id)
    return _place_user(ticket, user_id, plan)


def _place_user(
    ticket: SourceTicket, user_id: UserID, plan: Plan
) -> TicketState:
    if user_id in plan.field.other_user_ids:
        return TicketState.registered_otherwise
    if ticket.division_id not in plan.field.open_targets:
        return TicketState.field_drawn
    if not plan.take_place(ticket.division_id):
        return TicketState.field_full

    plan.additions.append(
        Addition(
            ticket_id=ticket.id,
            user_id=user_id,
            division_id=ticket.division_id,
        )
    )
    return TicketState.to_be_entered
