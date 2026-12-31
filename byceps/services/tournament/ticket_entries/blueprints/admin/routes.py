"""
byceps.services.tournament.ticket_entries.blueprints.admin.routes
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Assign ticket categories, reconcile now, and let a drawn participant
who has lost the ticket withdraw without a fight.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from typing import Any
from uuid import UUID

from flask import abort, g, request
from flask_babel import gettext, ngettext

from byceps.services.tournament.blueprints.admin.result_helpers import (
    _get_tournament_or_404,
    get_party_or_404,
)
from byceps.services.tournament.models import ParticipantDisqualification
from byceps.services.tournament.participant_admin_service import (
    disqualify_participant,
)
from byceps.services.tournament.ticket_entries import (
    reconciliation_service,
    source_service,
)
from byceps.services.tournament.ticket_entries.reconciliation_models import (
    LossReason,
)
from byceps.util.framework.flash import flash_error, flash_success
from byceps.util.views import permission_required, redirect_to

from .view_context import TAB


_PREFIX = (
    '/for_party/<party_id>/tournaments/<uuid:tournament_id>/ticket_entries'
)


def register_routes(blueprint) -> None:
    for rule, endpoint, view in [
        ('/sources', 'ticket_source_create', ticket_source_create),
        (
            '/sources/<uuid:source_id>/delete',
            'ticket_source_delete',
            ticket_source_delete,
        ),
        ('/reconcile', 'ticket_entries_reconcile', ticket_entries_reconcile),
        (
            '/participants/<uuid:participant_id>/withdraw',
            'ticket_entries_withdraw',
            ticket_entries_withdraw,
        ),
    ]:
        blueprint.add_url_rule(_PREFIX + rule, endpoint, view, methods=['POST'])


@permission_required('tournament.manage')
def ticket_source_create(party_id, tournament_id):
    party, tournament = _get_party_and_tournament(party_id, tournament_id)
    category_id = _parse_uuid(request.form.get('ticket_category_id', ''))
    if category_id is None:
        flash_error(gettext('Please choose a ticket category.'))
        return _redirect_to_tab(party.id, tournament.id)

    division_id = _parse_uuid(request.form.get('division_id', ''))
    result = source_service.create_source(
        party.id, tournament.id, category_id, division_id, g.user.as_user()
    )
    _flash_outcome(
        result, gettext('The tickets of the category are the registration now.')
    )
    return _redirect_to_tab(party.id, tournament.id)


@permission_required('tournament.manage')
def ticket_source_delete(party_id, tournament_id, source_id):
    party, tournament = _get_party_and_tournament(party_id, tournament_id)
    result = source_service.delete_source(
        party.id, tournament.id, source_id, g.user.as_user()
    )
    _flash_outcome(
        result,
        gettext('The tickets of the category are no registration any more.'),
    )
    return _redirect_to_tab(party.id, tournament.id)


@permission_required('tournament.manage')
def ticket_entries_reconcile(party_id, tournament_id):
    party, tournament = _get_party_and_tournament(party_id, tournament_id)
    result = reconciliation_service.reconcile_tournament(
        party.id, tournament.id, g.user.as_user()
    )
    if result.is_err():
        flash_error(result.unwrap_err())
    else:
        count = result.unwrap().change_count
        flash_success(
            ngettext(
                'Reconciled: %(num)s change.',
                'Reconciled: %(num)s changes.',
                count,
            )
        )
    return _redirect_to_tab(party.id, tournament.id)


@permission_required('tournament.manage')
def ticket_entries_withdraw(party_id, tournament_id, participant_id):
    """Let a drawn participant who has lost the ticket withdraw: the
    opponents win their open matches after the admins' review."""
    party, tournament = _get_party_and_tournament(party_id, tournament_id)
    reason = _find_hint_reason(party.id, tournament.id, participant_id)
    if reason is None:
        abort(404)

    result = disqualify_participant(
        party.id,
        tournament.id,
        participant_id,
        g.user.as_user(),
        ParticipantDisqualification(
            reason_code=reason.value,
            comment=gettext(
                'The ticket of the participant is no longer valid.'
            ),
        ),
    )
    _flash_outcome(result, gettext('The participant has been withdrawn.'))
    return _redirect_to_tab(party.id, tournament.id)


def _find_hint_reason(
    party_id, tournament_id, participant_id
) -> LossReason | None:
    preview = reconciliation_service.preview_reconciliation(
        party_id, tournament_id
    )
    if preview.is_err():
        return None
    return next(
        (
            hint.reason
            for hint in preview.unwrap().hints
            if hint.participant_id == participant_id
        ),
        None,
    )


def _get_party_and_tournament(party_id, tournament_id) -> tuple[Any, Any]:
    party = get_party_or_404(party_id)
    return party, _get_tournament_or_404(party.id, tournament_id)


def _flash_outcome(result, success_message: str) -> None:
    if result.is_err():
        flash_error(result.unwrap_err())
    else:
        flash_success(success_message)


def _redirect_to_tab(party_id, tournament_id):
    return redirect_to(
        '.view', party_id=party_id, tournament_id=tournament_id, tab=TAB
    )


def _parse_uuid(value: str) -> UUID | None:
    try:
        return UUID(value.strip())
    except ValueError:
        return None
