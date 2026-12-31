"""
byceps.services.tournament.blueprints.admin.routes_match_slots
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Route to set the lineup of all slots of a match with one form (see
`routes_participants_matches`); each changed slot is set on its own.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from uuid import UUID

from flask import g, request
from flask_babel import gettext, ngettext

from byceps.services.tournament.match_queries import get_match_slots_for_match
from byceps.services.tournament.slot_assignment import (
    MatchSlotAssignment,
    set_match_slot_participant_by_admin,
)
from byceps.util.framework.flash import flash_error, flash_success
from byceps.util.views import permission_required

from .result_helpers import (
    _get_tournament_or_404,
    get_match_or_404,
    get_party_or_404,
)
from .result_redirects import redirect_to_match_or_tournament_view


def read_slot_changes(slots, form) -> list[tuple[int, UUID | None]] | None:
    """Return the slots whose participant the form changes (slot number,
    new participant), or `None` if a value is invalid.

    Slots filled from a previous match, and slots the form leaves out,
    stay as they are.
    """
    changes = []
    for slot in slots:
        raw_value = form.get(f'participant_id_{slot.slot_no}')
        if slot.source_match_slot_id is not None or raw_value is None:
            continue
        try:
            participant_id = UUID(raw_value) if raw_value.strip() else None
        except ValueError:
            return None
        if participant_id != slot.participant_id:
            changes.append((slot.slot_no, participant_id))
    return changes


def _apply_slot_changes(party_id, tournament_id, match_id, changes) -> bool:
    comment = (request.form.get('comment') or '').strip() or None
    for slot_no, participant_id in changes:
        result = set_match_slot_participant_by_admin(
            party_id,
            tournament_id,
            MatchSlotAssignment(
                match_id=match_id,
                slot_no=slot_no,
                participant_id=participant_id,
                comment=comment,
                only_if_changed=True,
            ),
            g.user.as_user(),
        )
        if result.is_err():
            flash_error(result.unwrap_err())
            return False
    return True


@permission_required('tournament.manage')
def match_slots_set(party_id, tournament_id, match_id):
    party = get_party_or_404(party_id)
    tournament = _get_tournament_or_404(party.id, tournament_id)
    match_id = get_match_or_404(party.id, tournament.id, match_id).id

    changes = read_slot_changes(
        get_match_slots_for_match(match_id), request.form
    )
    if changes is None:
        flash_error(gettext('Invalid participant.'))
    elif not changes:
        flash_success(gettext('No slot has been changed.'))
    elif _apply_slot_changes(party.id, tournament.id, match_id, changes):
        flash_success(
            ngettext(
                '%(num)s slot of the match has been updated.',
                '%(num)s slots of the match have been updated.',
                len(changes),
            )
        )

    return redirect_to_match_or_tournament_view(
        party.id, tournament.id, match_id
    )


def register_match_slots_routes(blueprint) -> None:
    blueprint.add_url_rule(
        '/for_party/<party_id>/tournaments/<uuid:tournament_id>/matches/<uuid:match_id>/slots',
        'match_slots_set',
        match_slots_set,
        methods=['POST'],
    )
