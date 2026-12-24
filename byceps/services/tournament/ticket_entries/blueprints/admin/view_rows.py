"""
byceps.services.tournament.ticket_entries.blueprints.admin.view_rows
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The rows of the tab: the assigned categories, the changes the next
reconciliation makes, the hints, and the state of each ticket.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from flask_babel import gettext, lazy_gettext

from byceps.services.ticketing import ticket_service
from byceps.services.tournament.participant_admin_service import (
    get_participants_by_ids,
)
from byceps.services.tournament.ticket_entries.reconciliation_models import (
    LossReason,
    Reconciliation,
    TicketState,
)
from byceps.services.user import user_service


TICKET_STATE_LABELS = {
    TicketState.entered: lazy_gettext('entered'),
    TicketState.to_be_entered: lazy_gettext('is entered next'),
    TicketState.without_user: lazy_gettext('ticket without user'),
    TicketState.second_ticket: lazy_gettext('second ticket of the user'),
    TicketState.registered_otherwise: lazy_gettext('registered otherwise'),
    TicketState.field_drawn: lazy_gettext('field already drawn'),
    TicketState.field_full: lazy_gettext('field full'),
    TicketState.withdrawn: lazy_gettext('withdrawn by an admin'),
}

TICKET_STATE_CLASSES = {
    TicketState.entered: 'color-success',
    TicketState.to_be_entered: 'color-info',
    TicketState.registered_otherwise: 'color-success',
    TicketState.withdrawn: 'color-disabled',
}

LOSS_REASON_LABELS = {
    LossReason.ticket_revoked: lazy_gettext('ticket revoked'),
    LossReason.ticket_passed_on: lazy_gettext('ticket passed on'),
}


@dataclass(frozen=True, kw_only=True)
class Row:
    name: str
    text: str
    code: str | None = None
    state_class: str = 'color-warning'
    participant_id: Any = None


def build_rows(
    party_id: Any,
    sources: list,
    categories: list,
    divisions: list,
    reconciliation: Reconciliation,
) -> dict[str, Any]:
    names = _Names(party_id, reconciliation)
    return {
        'ticket_source_rows': _build_source_rows(
            sources, categories, divisions
        ),
        'ticket_change_rows': _build_change_rows(reconciliation, names),
        'ticket_hint_rows': [
            Row(
                name=names.participant(hint.participant_id),
                text=str(LOSS_REASON_LABELS[hint.reason]),
                participant_id=hint.participant_id,
            )
            for hint in reconciliation.hints
        ],
        'ticket_status_rows': [
            Row(
                name=names.user(status.user_id),
                code=names.ticket_code(status.ticket_id),
                text=str(TICKET_STATE_LABELS[status.state]),
                state_class=TICKET_STATE_CLASSES.get(
                    status.state, 'color-warning'
                ),
            )
            for status in reconciliation.ticket_statuses
        ],
    }


def _build_source_rows(sources, categories, divisions) -> list[dict]:
    category_titles = {category.id: category.title for category in categories}
    division_names = {division.id: division.name for division in divisions}
    return [
        {
            'source': source,
            'category_title': category_titles.get(
                source.ticket_category_id, '?'
            ),
            'target_name': division_names.get(source.division_id)
            or gettext('whole tournament'),
        }
        for source in sources
    ]


def _build_change_rows(reconciliation: Reconciliation, names) -> list[Row]:
    rows = [
        Row(
            name=names.user(addition.user_id),
            code=names.ticket_code(addition.ticket_id),
            text=gettext('is entered'),
            state_class='color-info',
        )
        for addition in reconciliation.additions
    ]
    rows += [
        Row(
            name=names.participant(withdrawal.participant_id),
            text=gettext('is withdrawn (%(reason)s)')
            % {'reason': LOSS_REASON_LABELS[withdrawal.reason]},
        )
        for withdrawal in reconciliation.withdrawals
    ]
    rows += [
        Row(
            name=names.participant(transfer.participant_id),
            code=names.ticket_code(transfer.ticket_id),
            text=gettext('keeps the place with another ticket'),
            state_class='color-info',
        )
        for transfer in reconciliation.transfers
    ]
    return rows


class _Names:
    """Names of the users, participants and tickets the rows show."""

    def __init__(self, party_id: Any, reconciliation: Reconciliation) -> None:
        statuses = reconciliation.ticket_statuses
        self._users = user_service.get_users_indexed_by_id(
            {s.user_id for s in statuses} - {None}
        )
        self._participants = get_participants_by_ids(
            party_id, _get_participant_ids(reconciliation)
        )
        tickets = ticket_service.get_tickets({s.ticket_id for s in statuses})
        self._codes = {ticket.id: ticket.code for ticket in tickets}

    def user(self, user_id) -> str:
        user = self._users.get(user_id)
        if user is None:
            return '–'
        return user.screen_name or str(user.id)

    def participant(self, participant_id) -> str:
        participant = self._participants.get(participant_id)
        return participant.name if participant is not None else '?'

    def ticket_code(self, ticket_id) -> str | None:
        return self._codes.get(ticket_id)


def _get_participant_ids(reconciliation: Reconciliation) -> set:
    return (
        {hint.participant_id for hint in reconciliation.hints}
        | {w.participant_id for w in reconciliation.withdrawals}
        | {t.participant_id for t in reconciliation.transfers}
    )
