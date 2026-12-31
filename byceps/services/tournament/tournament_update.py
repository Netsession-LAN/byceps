"""
byceps.services.tournament.tournament_update
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Apply field values to a tournament the caller has locked.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from datetime import datetime

from byceps.services.party.models import PartyID
from byceps.services.user.models import User
from byceps.util.result import Err, Ok, Result

from .dbmodels import DbTournament
from .models import AuditObject, TournamentCategoryID
from .service_helpers import append_audit_log
from .tournament_category_service import (
    resolve_tournament_category_id_for_party,
)
from .tournament_settings import apply_mode_changes
from .tourney_tournament_fields import (
    apply_field_values,
    build_updated_audit_payload,
    TournamentFieldValues,
)


def update_locked_tournament(
    db_tournament: DbTournament,
    initiator: User,
    values: TournamentFieldValues,
    category_id: TournamentCategoryID | None = None,
) -> Result[None, str]:
    """Apply the field values to the tournament the caller has locked,
    without committing; the caller commits and then sends
    `tournament_updated_committed`."""
    values = values.normalized()
    settings_error = values.settings_error()
    if settings_error is not None:
        return Err(settings_error)

    resolved_category_id_result = _resolve_category_id(
        db_tournament.party_id, db_tournament, category_id
    )
    if resolved_category_id_result.is_err():
        return Err(resolved_category_id_result.unwrap_err())
    resolved_category_id = resolved_category_id_result.unwrap()

    mode_changes_result = apply_mode_changes(
        db_tournament, values.mode, values.registration_mode
    )
    if mode_changes_result.is_err():
        return Err(mode_changes_result.unwrap_err())
    mode_changes = mode_changes_result.unwrap()

    apply_field_values(db_tournament, values, resolved_category_id)

    append_audit_log(
        actor_user_id=initiator.id,
        subject=AuditObject(
            object_type='tournament', object_id=db_tournament.id
        ),
        action='tournament_updated',
        payload=build_updated_audit_payload(
            values, mode_changes, resolved_category_id
        ),
        created_at=datetime.utcnow(),
    )
    return Ok(None)


def _resolve_category_id(
    party_id: PartyID,
    db_tournament: DbTournament,
    category_id: TournamentCategoryID | None,
) -> Result[TournamentCategoryID | None, str]:
    """Return the given category of the party, or the current one."""
    if category_id is None:
        return Ok(db_tournament.category_id)

    return resolve_tournament_category_id_for_party(party_id, category_id)
