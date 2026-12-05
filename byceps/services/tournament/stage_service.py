"""
byceps.services.tournament.stage_service
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Stages of a tournament: create, update, delete, and their settings.

Stages are added and deleted in a draft only; a stage is changed as
`stage_change_rules` allows. Every change locks the tournament first,
so changes at the same time (and a publication) run one after the
other.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any
from uuid import UUID

from flask_babel import gettext
from sqlalchemy import select

from byceps.database import db
from byceps.services.party.models import PartyID
from byceps.services.user.models import User
from byceps.util.result import Err, Ok, Result
from byceps.util.uuid import generate_uuid7

from .dbmodels import (
    DbTournament,
    DbTournamentStage,
)
from .engines.registry import (
    get_stage_type_spec,
    get_stage_type_specs,
)
from .models import (
    RegistrationMode,
    Stage,
    StageFamily,
    StageID,
    StageType,
    TournamentID,
    TournamentMode,
    TournamentStatus,
)
from .registration_validation import (
    _is_stage_type_compatible_with_registration_mode,
)
from .models import AuditObject
from .service_helpers import (
    append_audit_log,
    db_stage_to_model,
)
from .stage_activation import (
    delete_stage_matches,
)
from .stage_builder_settings import (
    is_builder_container_db_stage,
    is_builder_round_robin_summary_db_stage,
)
from .stage_builder_settings_db import (
    delete_builder_generated_child_stages,
    delete_builder_generated_group_stages,
    detach_builder_main_stage_from_preliminary_stage,
)
from .stage_service_queries import (
    get_stage_setting_int as get_stage_setting_int,
    is_stage_fully_completed as is_stage_fully_completed,
    stage_has_assigned_participants as stage_has_assigned_participants,
    stage_has_reported_results as stage_has_reported_results,
)
from .stage_settings_merge import is_structural_change, merge_stage_settings
from .stage_change_rules import (
    get_stage_change_refusal,
    lock_tournament_and_find_stage,
)
from .tournament_situation import TournamentAction, lock_tournament_for


def get_available_stage_type_specs():
    return get_stage_type_specs()


def parse_source_stage_ids(raw_source_stage_ids: Any) -> list[StageID]:
    if not isinstance(raw_source_stage_ids, list):
        return []

    source_stage_ids: list[StageID] = []
    for raw_stage_id in raw_source_stage_ids:
        try:
            source_stage_ids.append(StageID(UUID(str(raw_stage_id))))
        except ValueError:
            continue

    return source_stage_ids


@dataclass(frozen=True, kw_only=True)
class StageDetails:
    """Type, name and settings of a stage."""

    type: StageType
    name: str
    settings: dict[str, Any]
    # Only the participant source changes (for the refusal's reason).
    participant_source_only: bool = False


def create_stage(
    party_id: PartyID,
    tournament_id: TournamentID,
    details: StageDetails,
    initiator: User,
) -> Result[Stage, str]:
    lock_result = lock_tournament_for(
        party_id, tournament_id, TournamentAction.add_or_delete_stage
    )
    if lock_result.is_err():
        return Err(lock_result.unwrap_err())
    db_tournament = lock_result.unwrap()

    stage_type_error = _check_stage_type_allowed_for_tournament(
        db_tournament, details.type
    )
    if stage_type_error is not None:
        return Err(stage_type_error)

    db_stage = DbTournamentStage(
        StageID(generate_uuid7()),
        tournament_id,
        _next_order_no(tournament_id),
        details.type,
        details.name.strip(),
        datetime.utcnow(),
        settings_json=dict(details.settings),
    )
    db.session.add(db_stage)

    append_audit_log(
        actor_user_id=initiator.id,
        subject=AuditObject(object_type='stage', object_id=db_stage.id),
        action='stage_created',
        payload={
            'type': details.type.value,
            'name': details.name,
            'settings': details.settings,
        },
        created_at=datetime.utcnow(),
    )

    db.session.commit()
    return Ok(db_stage_to_model(db_stage))


def _next_order_no(tournament_id: TournamentID) -> int:
    max_order_no = db.session.scalar(
        select(db.func.max(DbTournamentStage.order_no)).filter_by(
            tournament_id=tournament_id
        )
    )
    return (max_order_no or 0) + 1


def update_stage(
    party_id: PartyID,
    tournament_id: TournamentID,
    stage_id: StageID,
    details: StageDetails,
    initiator: User,
) -> Result[Stage, str]:
    lookup_result = lock_tournament_and_find_stage(
        party_id, tournament_id, stage_id, TournamentAction.change_stage
    )
    if lookup_result.is_err():
        return Err(lookup_result.unwrap_err())
    db_tournament, db_stage = lookup_result.unwrap()

    change_refusal = get_stage_change_refusal(
        TournamentStatus(db_tournament.status),
        tournament_id,
        stage_id,
        dict(db_stage.settings_json or {}),
        participant_source_only=details.participant_source_only,
    )
    if change_refusal is not None:
        return Err(change_refusal)

    stage_type_error = _check_stage_type_allowed_for_tournament(
        db_tournament, details.type
    )
    if stage_type_error is not None:
        return Err(stage_type_error)

    _apply_stage_details(db_stage, details)

    append_audit_log(
        actor_user_id=initiator.id,
        subject=AuditObject(object_type='stage', object_id=stage_id),
        action='stage_updated',
        payload={
            'type': details.type.value,
            'name': details.name,
            'settings': details.settings,
        },
        created_at=datetime.utcnow(),
    )

    db.session.commit()
    return Ok(db_stage_to_model(db_stage))


def _apply_stage_details(
    db_stage: DbTournamentStage, details: StageDetails
) -> None:
    existing_settings = db_stage.settings_json
    type_changed = db_stage.type != details.type.value
    merged = merge_stage_settings(
        existing_settings, details.settings, type_changed=type_changed
    )
    # Only a structural change makes the generated matches invalid.
    if is_structural_change(
        existing_settings, merged, type_changed=type_changed
    ):
        delete_stage_matches(db_stage.id)

    db_stage.type = details.type.value
    db_stage.name = details.name.strip()
    db_stage.settings_json = merged


def _check_stage_type_allowed_for_tournament(
    db_tournament: DbTournament, type_: StageType
) -> str | None:
    spec = get_stage_type_spec(type_)
    tournament_mode = TournamentMode(db_tournament.mode)
    if not _is_stage_type_compatible_with_tournament_mode(
        spec.family, tournament_mode
    ):
        return gettext('This stage type does not match the tournament mode.')

    tournament_registration_mode = RegistrationMode(
        db_tournament.registration_mode
    )
    if not _is_stage_type_compatible_with_registration_mode(
        type_, tournament_registration_mode
    ):
        return gettext('This stage type does not match the registration mode.')

    if not spec.enabled:
        return gettext('This stage type is currently disabled.')

    return None


def delete_stage(
    party_id: PartyID,
    tournament_id: TournamentID,
    stage_id: StageID,
    initiator: User,
) -> Result[None, str]:
    lookup_result = lock_tournament_and_find_stage(
        party_id, tournament_id, stage_id, TournamentAction.add_or_delete_stage
    )
    if lookup_result.is_err():
        return Err(lookup_result.unwrap_err())
    _, db_stage = lookup_result.unwrap()

    _delete_builder_generated_stages(tournament_id, db_stage, initiator)

    delete_stage_matches(stage_id)
    db.session.delete(db_stage)
    # Flush the deletion first so the subsequent renumbering does not
    # temporarily collide with the still-persisted (tournament_id, order_no)
    # unique constraint.
    db.session.flush()
    _renumber_stages_for_tournament(tournament_id)

    append_audit_log(
        actor_user_id=initiator.id,
        subject=AuditObject(object_type='stage', object_id=stage_id),
        action='stage_deleted',
        payload={'name': db_stage.name, 'type': db_stage.type},
        created_at=datetime.utcnow(),
    )

    db.session.commit()
    return Ok(None)


def _delete_builder_generated_stages(
    tournament_id: TournamentID, db_stage: DbTournamentStage, initiator: User
) -> None:
    if is_builder_round_robin_summary_db_stage(db_stage):
        delete_builder_generated_group_stages(
            tournament_id,
            db_stage.id,
            initiator=initiator,
        )
        detach_builder_main_stage_from_preliminary_stage(
            tournament_id, db_stage.id
        )
    elif is_builder_container_db_stage(db_stage):
        delete_builder_generated_child_stages(
            tournament_id,
            db_stage.id,
            initiator=initiator,
        )


def _renumber_stages_for_tournament(tournament_id: TournamentID) -> None:
    db_stages = db.session.scalars(
        select(DbTournamentStage)
        .filter_by(tournament_id=tournament_id)
        .order_by(DbTournamentStage.order_no.asc())
    ).all()

    if not db_stages:
        return

    max_order_no = max(db_stage.order_no for db_stage in db_stages)
    temporary_order_no_base = max_order_no + len(db_stages) + 1

    # Move all rows out of the currently occupied order_no range first so the
    # final compacting step cannot violate the per-tournament unique
    # constraint, even if the UPDATE statements are executed in bulk.
    for index, db_stage in enumerate(db_stages, start=0):
        db_stage.order_no = temporary_order_no_base + index

    db.session.flush()

    for index, db_stage in enumerate(db_stages, start=1):
        db_stage.order_no = index


def _is_stage_type_compatible_with_tournament_mode(
    stage_family: StageFamily,
    tournament_mode: TournamentMode,
) -> bool:
    if tournament_mode == TournamentMode.duel:
        return stage_family == StageFamily.duel

    if tournament_mode == TournamentMode.ffa:
        return stage_family == StageFamily.ffa

    return False
