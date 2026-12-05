"""
byceps.services.tournament.tournament_service
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Tournaments: create, update, look up.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from datetime import datetime

from flask_babel import gettext
from sqlalchemy import Select, select

from byceps.database import db
from byceps.services.party.models import PartyID
from byceps.services.user.models import User
from byceps.util.result import Err, Ok, Result

from .dbmodels import (
    DbTournament,
    DbTournamentCategory,
)
from .models import (
    Tournament,
    TournamentCategoryID,
    TournamentID,
    TournamentMode,
    TournamentStatus,
)
from .models import AuditObject
from .service_helpers import (
    append_audit_log,
    db_tournament_to_model,
)
from .signals import tournament_updated_committed
from .tournament_category_service import (
    resolve_tournament_category_id_for_party,
)
from .tournament_settings import (
    apply_mode_changes,
)
from .tournament_situation import TournamentAction, lock_tournament_for
from .tourney_tournament_fields import (
    apply_field_values,
    build_created_audit_payload,
    build_db_tournament,
    build_updated_audit_payload,
    TournamentFieldValues,
)
from .unique_commit import commit_unless_taken


def create_tournament(
    party_id: PartyID,
    slug: str,
    initiator: User,
    values: TournamentFieldValues,
    category_id: TournamentCategoryID | None = None,
) -> Result[Tournament, str]:
    """Create a tournament with the given field values."""
    values = values.normalized()
    settings_error = values.settings_error()
    if settings_error is not None:
        return Err(settings_error)

    if _is_slug_taken(party_id, slug):
        return Err(_slug_taken_message())

    resolved_category_id_result = resolve_tournament_category_id_for_party(
        party_id, category_id
    )
    if resolved_category_id_result.is_err():
        return Err(resolved_category_id_result.unwrap_err())
    resolved_category_id = resolved_category_id_result.unwrap()

    now = datetime.utcnow()
    db_tournament = build_db_tournament(
        party_id, resolved_category_id, slug, values, now
    )
    db.session.add(db_tournament)

    append_audit_log(
        actor_user_id=initiator.id,
        subject=AuditObject(
            object_type='tournament', object_id=db_tournament.id
        ),
        action='tournament_created',
        payload=build_created_audit_payload(slug, values),
        created_at=now,
    )

    commit_result = commit_unless_taken(
        lambda: _is_slug_taken(party_id, slug), _slug_taken_message
    )
    if commit_result.is_err():
        return Err(commit_result.unwrap_err())

    return Ok(db_tournament_to_model(db_tournament))


def _is_slug_taken(party_id: PartyID, slug: str) -> bool:
    return find_tournament_by_slug_for_party(party_id, slug) is not None


def _slug_taken_message() -> str:
    return gettext('This slug is already in use.')


def update_tournament(
    party_id: PartyID,
    tournament_id: TournamentID,
    initiator: User,
    values: TournamentFieldValues,
    category_id: TournamentCategoryID | None = None,
) -> Result[Tournament, str]:
    """Update the tournament with the given field values; refused once
    it is over."""
    values = values.normalized()
    lock_result = lock_tournament_for(
        party_id, tournament_id, TournamentAction.change_settings
    )
    if lock_result.is_err():
        return Err(lock_result.unwrap_err())
    db_tournament = lock_result.unwrap()

    settings_error = values.settings_error()
    if settings_error is not None:
        return Err(settings_error)

    resolved_category_id_result = _resolve_category_id(
        party_id, db_tournament, category_id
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
        subject=AuditObject(object_type='tournament', object_id=tournament_id),
        action='tournament_updated',
        payload=build_updated_audit_payload(
            values, mode_changes, resolved_category_id
        ),
        created_at=datetime.utcnow(),
    )

    db.session.commit()
    tournament_updated_committed.send(None, db_tournament=db_tournament)
    return Ok(db_tournament_to_model(db_tournament))


def _resolve_category_id(
    party_id: PartyID,
    db_tournament: DbTournament,
    category_id: TournamentCategoryID | None,
) -> Result[TournamentCategoryID | None, str]:
    """Return the given category of the party, or the current one."""
    if category_id is None:
        return Ok(db_tournament.category_id)

    return resolve_tournament_category_id_for_party(party_id, category_id)


def get_tournaments_for_party(
    party_id: PartyID,
    *,
    status: TournamentStatus | None = None,
    mode: TournamentMode | None = None,
    game: str | None = None,
    visible_on_site: bool | None = None,
) -> list[Tournament]:
    stmt = _build_party_tournaments_statement(
        party_id,
        status=status,
        mode=mode,
        game=game,
        visible_on_site=visible_on_site,
    )

    db_tournaments = db.session.scalars(stmt).all()
    category_positions_by_id = {
        db_category.id: db_category.position
        for db_category in db.session.scalars(
            select(DbTournamentCategory).filter_by(party_id=party_id)
        ).all()
    }

    return sorted(
        (db_tournament_to_model(item) for item in db_tournaments),
        key=lambda item: (
            category_positions_by_id.get(item.category_id, 2**31),
            item.starts_at or datetime.max,
            item.title.lower(),
        ),
    )


def _build_party_tournaments_statement(
    party_id: PartyID,
    *,
    status: TournamentStatus | None,
    mode: TournamentMode | None,
    game: str | None,
    visible_on_site: bool | None,
) -> Select:
    stmt = select(DbTournament).filter_by(party_id=party_id)
    if status is not None:
        stmt = stmt.filter_by(status=status.value)
    if mode is not None:
        stmt = stmt.filter_by(mode=mode.value)
    if game:
        stmt = stmt.filter_by(game=game)
    if visible_on_site is not None:
        stmt = stmt.filter_by(visible_on_site=visible_on_site)
    return stmt


def find_tournament_by_slug_for_party(
    party_id: PartyID, slug: str, *, visible_on_site: bool | None = None
) -> Tournament | None:
    stmt = select(DbTournament).filter_by(party_id=party_id, slug=slug)
    if visible_on_site is not None:
        stmt = stmt.filter_by(visible_on_site=visible_on_site)

    db_tournament = db.session.scalar(stmt)
    if db_tournament is None:
        return None
    return db_tournament_to_model(db_tournament)


def find_tournament_for_party(
    party_id: PartyID,
    tournament_id: TournamentID,
    *,
    visible_on_site: bool | None = None,
) -> Tournament | None:
    stmt = select(DbTournament).filter_by(party_id=party_id, id=tournament_id)
    if visible_on_site is not None:
        stmt = stmt.filter_by(visible_on_site=visible_on_site)

    db_tournament = db.session.scalar(stmt)
    if db_tournament is None:
        return None
    return db_tournament_to_model(db_tournament)
