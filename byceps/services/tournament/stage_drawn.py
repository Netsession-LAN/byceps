"""
byceps.services.tournament.stage_drawn
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Whether something has been drawn in a stage: its matches, or, for a
preliminary round of the stage builder, its groups or rounds.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from typing import Any
from uuid import UUID

from sqlalchemy import select

from byceps.database import db

from .dbmodels import (
    DbTournamentMatch,
    DbTournamentMatchSlot,
    DbTournamentStage,
)
from .models import Stage, StageID
from .stage_builder_settings import (
    is_stage_builder_v1_main_stage_with_locked_qualifier_seeding,
)


def is_stage_drawn(stage_id: StageID, stage_settings: dict[str, Any]) -> bool:
    """Return whether matches (or, for a preliminary round of the stage
    builder, its groups or rounds) have been generated for the stage."""
    if stage_settings.get(
        'builder_materialized_stage_ids'
    ) or stage_settings.get('builder_materialized_group_stage_ids'):
        return True

    return (
        db.session.scalar(
            select(
                select(DbTournamentMatch.id)
                .filter_by(stage_id=stage_id)
                .exists()
            )
        )
        or False
    )


def has_drawn_entrants(
    stage_id: StageID, stage_settings: dict[str, Any]
) -> bool:
    """Return whether participants have been drawn into the stage (or,
    for a preliminary round of the stage builder, into its groups or
    rounds).

    Unlike `is_stage_drawn`, matches and stages prepared without
    participants do not count: the main stage of the stage builder has
    its matches from the start, waiting for the qualifiers of its
    preliminary round, and a FlatOut 2 preliminary round its round
    stages.
    """
    stage_ids = [stage_id, *_materialized_stage_ids(stage_settings)]
    return (
        db.session.scalar(
            select(
                select(DbTournamentMatchSlot.id)
                .join(
                    DbTournamentMatch,
                    DbTournamentMatch.id == DbTournamentMatchSlot.match_id,
                )
                .filter(DbTournamentMatch.stage_id.in_(stage_ids))
                .filter(DbTournamentMatchSlot.participant_id.is_not(None))
                .exists()
            )
        )
        or False
    )


def _materialized_stage_ids(stage_settings: dict[str, Any]) -> list[UUID]:
    raw_ids = [
        *(stage_settings.get('builder_materialized_stage_ids') or []),
        *(stage_settings.get('builder_materialized_group_stage_ids') or []),
    ]
    stage_ids = []
    for raw_id in raw_ids:
        try:
            stage_ids.append(UUID(str(raw_id)))
        except ValueError:
            continue
    return stage_ids


def is_builder_preliminary_drawn(main_stage: Stage) -> bool:
    """Return whether the preliminary round of a main stage of the stage
    builder has been drawn."""
    raw_id = (main_stage.settings or {}).get('builder_preliminary_stage_id')
    try:
        preliminary_id = UUID(str(raw_id))
    except ValueError:
        return False

    db_preliminary = db.session.get(DbTournamentStage, preliminary_id)
    if db_preliminary is None:
        return False

    return is_stage_drawn(
        db_preliminary.id, dict(db_preliminary.settings_json or {})
    )


def is_main_stage_seeding_locked(stage: Stage) -> bool:
    """The seeding of a main stage of the stage builder follows its
    preliminary round, once that round has been drawn. Before, the
    seeding is free like without the stage builder."""
    return is_stage_builder_v1_main_stage_with_locked_qualifier_seeding(
        stage
    ) and is_builder_preliminary_drawn(stage)
