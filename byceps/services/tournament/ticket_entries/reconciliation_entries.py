"""
byceps.services.tournament.ticket_entries.reconciliation_entries
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

First step of a reconciliation: the existing entries keep their ticket,
move to another one of their user, or are withdrawn (before the draw)
or reported (after it).

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from collections.abc import Sequence

from byceps.services.ticketing.models.ticket import TicketID

from .reconciliation_models import (
    Hint,
    LossReason,
    SourceTicket,
    TicketEntry,
    TicketState,
    Transfer,
    Withdrawal,
)
from .reconciliation_plan import Plan


def reconcile_entries(entries: Sequence[TicketEntry], plan: Plan) -> None:
    # Entries that keep their ticket come first, so that no other entry
    # moves to it.
    lost = []
    for entry in entries:
        ticket = plan.find_ticket(entry.ticket_id)
        if not _keep_ticket(entry, ticket, plan):
            lost.append((entry, ticket))

    referenced_ticket_ids = _get_referenced_ticket_ids(entries)
    for entry, ticket in lost:
        _reconcile_lost_ticket(entry, ticket, referenced_ticket_ids, plan)


def _keep_ticket(
    entry: TicketEntry, ticket: SourceTicket | None, plan: Plan
) -> bool:
    """Return `False` if an active entry has lost its ticket."""
    is_own = ticket is not None and ticket.user_id == entry.user_id
    if not entry.is_active:
        _reconcile_withdrawn_entry(entry, ticket, is_own, plan)
        return True
    if is_own:
        plan.keep(entry, ticket, TicketState.entered)
        return True
    return False


def _get_referenced_ticket_ids(
    entries: Sequence[TicketEntry],
) -> set[TicketID]:
    return {entry.ticket_id for entry in entries if entry.ticket_id is not None}


def _reconcile_withdrawn_entry(
    entry: TicketEntry,
    ticket: SourceTicket | None,
    is_own: bool,
    plan: Plan,
) -> None:
    """A participant an admin has withdrawn keeps the ticket as long as
    it is still theirs, so that it does not enter them again."""
    if is_own:
        plan.keep(entry, ticket, TicketState.withdrawn)
    elif entry.ticket_id is not None:
        plan.releases.append(entry.participant_id)


def _reconcile_lost_ticket(
    entry: TicketEntry,
    ticket: SourceTicket | None,
    referenced_ticket_ids: set[TicketID],
    plan: Plan,
) -> None:
    other = _find_other_ticket(entry, referenced_ticket_ids, plan)
    if other is not None:
        plan.transfers.append(
            Transfer(participant_id=entry.participant_id, ticket_id=other.id)
        )
        plan.keep(entry, other, TicketState.entered)
        return

    reason = (
        LossReason.ticket_passed_on
        if ticket is not None
        else LossReason.ticket_revoked
    )
    if entry.is_drawn:
        _report_drawn_participant(entry, ticket, reason, plan)
    else:
        plan.withdraw(
            Withdrawal(participant_id=entry.participant_id, reason=reason),
            entry,
        )


def _find_other_ticket(
    entry: TicketEntry, referenced_ticket_ids: set[TicketID], plan: Plan
) -> SourceTicket | None:
    """Return the oldest ticket of the user that no entry refers to."""
    if entry.user_id is None or entry.user_id in plan.claimed_user_ids:
        return None
    return next(
        (
            ticket
            for ticket in plan.tickets_by_id.values()
            if ticket.user_id == entry.user_id
            and ticket.id not in referenced_ticket_ids
            and ticket.id not in plan.held_ticket_ids
        ),
        None,
    )


def _report_drawn_participant(
    entry: TicketEntry,
    ticket: SourceTicket | None,
    reason: LossReason,
    plan: Plan,
) -> None:
    """Leave the participant in the field; the ticket stays with it
    until an admin has decided."""
    plan.hints.append(
        Hint(
            participant_id=entry.participant_id,
            user_id=entry.user_id,
            reason=reason,
        )
    )
    if entry.user_id is not None:
        plan.claimed_user_ids.add(entry.user_id)
    if ticket is not None:
        plan.hold(ticket, None, TicketState.field_drawn)
