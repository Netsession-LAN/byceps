"""
byceps.services.tournament.stage_deletion
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Delete a stage of a tournament the caller has locked.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import select

from byceps.database import db
from byceps.services.user.models import User

from .dbmodels import DbTournamentStage
from .models import AuditObject, TournamentID
from .service_helpers import append_audit_log
from .stage_activation import delete_stage_matches
from .stage_builder_settings import (
    is_builder_container_db_stage,
    is_builder_round_robin_summary_db_stage,
)
from .stage_builder_settings_db import (
    delete_builder_generated_child_stages,
    delete_builder_generated_group_stages,
    detach_builder_main_stage_from_preliminary_stage,
)


def delete_locked_stage(
    tournament_id: TournamentID, db_stage: DbTournamentStage, initiator: User
) -> None:
    """Delete a stage of the tournament the caller has locked, with the
    stages the stage builder generated from it, without committing."""
    stage_id = db_stage.id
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
