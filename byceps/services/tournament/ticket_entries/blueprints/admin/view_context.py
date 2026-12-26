"""
byceps.services.tournament.ticket_entries.blueprints.admin.view_context
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

What the detail page of a tournament shows of the participants from
tickets: the tab (only once a ticket category is assigned, or when
asked for), its preview of the next reconciliation, and a row in the
work list while a drawn participant has lost the ticket.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from typing import Any

from flask_babel import gettext, ngettext

from byceps.services.ticketing import ticket_category_service
from byceps.services.tournament.blueprints.extension_points import (
    WorklistRow,
)
from byceps.services.tournament.divisions.division_queries import (
    get_divisions,
)
from byceps.services.tournament.models import RegistrationMode
from byceps.services.tournament.ticket_entries.reconciliation_service import (
    plan_reconciliation,
)
from byceps.services.tournament.ticket_entries.source_queries import (
    get_assigned_category_ids,
    get_sources,
    has_sources,
)

from .view_rows import build_rows


TAB = 'ticket_entries'


def collect_view_context(
    party_id: Any, tournament: Any, context: dict[str, Any]
) -> dict[str, Any]:
    sources = get_sources(tournament.id)
    view_context: dict[str, Any] = {'ticket_sources': sources}
    if context.get('current_subtab') == TAB:
        view_context.update(_collect_tab_context(party_id, tournament, sources))
    return view_context


def _collect_tab_context(
    party_id: Any, tournament: Any, sources: list
) -> dict[str, Any]:
    categories = ticket_category_service.get_categories_for_party(party_id)
    assigned_ids = get_assigned_category_ids()
    divisions = get_divisions(tournament.id)
    reconciliation = plan_reconciliation(tournament)
    reconciled_at = [s.reconciled_at for s in sources if s.reconciled_at]
    return {
        'ticket_entries_reconciled_at': max(reconciled_at, default=None),
        'ticket_entries_solo': tournament.registration_mode
        == RegistrationMode.solo,
        'ticket_category_choices': [
            category
            for category in categories
            if category.id not in assigned_ids
        ],
        'ticket_division_choices': divisions,
        'ticket_reconciliation': reconciliation,
        **build_rows(party_id, sources, categories, divisions, reconciliation),
    }


def build_worklist_rows(
    party_id: Any, tournament: Any, context: dict[str, Any]
) -> list[WorklistRow]:
    """While a drawn participant has lost the ticket, an admin has to
    decide."""
    if not has_sources(tournament.id):
        return []

    count = len(plan_reconciliation(tournament).hints)
    if not count:
        return []

    return [
        WorklistRow(
            title=gettext('Participants from tickets'),
            text=ngettext(
                '%(num)s drawn participant has lost the ticket.',
                '%(num)s drawn participants have lost their ticket.',
                count,
            ),
            state=gettext('open'),
            state_class='color-warning',
            action_label=gettext('Decide'),
            action_endpoint='.view',
            action_args={
                'party_id': party_id,
                'tournament_id': tournament.id,
                'tab': TAB,
            },
        )
    ]
