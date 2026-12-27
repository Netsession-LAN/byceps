"""
Lifecycle driver: a stage built by hand asks for more qualifiers than
its source stage had participants. Generating it is
refused on the tournament day; the driver does what an admin has to
do: lower the number of qualifiers to what the sources have, and
generate again.

Before a stage takes the qualifiers of several sources, the driver
notes whether one participant is among the qualifiers of more than one
source (the outcome depends on it).

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import func, select

from byceps.database import db
from byceps.services.tournament import stage_ranking, stage_service
from byceps.services.tournament.dbmodels import (
    DbTournamentMatch,
    DbTournamentMatchSlot,
)
from byceps.services.tournament.models import Stage

from .world import World


LOWERED_QUALIFIERS = 'lowered qualifiers'
QUALIFIER_OVERLAP = 'qualifier overlap'
CONTAINER_KEYS = (
    'builder_materialized_group_stage_ids',
    'builder_materialized_stage_ids',
)


def lower_top_n_to_sources(world: World, stage: Stage, message: str) -> bool:
    """Return `True` if the number of qualifiers was lowered, so that
    generating may be tried again."""
    settings = stage.settings or {}
    if settings.get('builder_kind') or any(
        settings.get(key) for key in CONTAINER_KEYS
    ):
        return False
    if settings.get('participant_source_mode') != 'stage_qualifiers':
        return False
    top_n = int(settings.get('qualifier_top_n') or 0)
    available = _smallest_source_size(settings)
    if available is None or not 0 < available < top_n:
        return False
    result = stage_service.update_stage(
        world.party_id,
        world.tournament_id,
        stage.id,
        stage_service.StageDetails(
            type=stage.type,
            name=stage.name,
            settings={'qualifier_top_n': available},
        ),
        world.env.admin,
    )
    if result.is_err():
        world.note_error(f'{stage.name} lower top N', result.unwrap_err())
        return False
    world.expected_errors.append(
        f'{LOWERED_QUALIFIERS} {stage.name}: {message}'
    )
    world.facts.add(LOWERED_QUALIFIERS)
    return True


def note_qualifier_overlap(world: World, stage: Stage) -> None:
    """Note whether a participant qualifies from two sources at once."""
    settings = stage.settings or {}
    source_ids = settings.get('qualifier_source_stage_ids') or []
    top_n = int(settings.get('qualifier_top_n') or 0)
    if len(source_ids) < 2 or top_n < 1:
        return
    seen: set = set()
    for raw in source_ids:
        result = stage_ranking.get_ranked_participant_ids_for_stage(
            UUID(str(raw)), world.tournament_id
        )
        qualifiers = set(result.unwrap()[:top_n]) if result.is_ok() else set()
        if seen & qualifiers:
            world.facts.add(QUALIFIER_OVERLAP)
            return
        seen |= qualifiers


def _smallest_source_size(settings: dict) -> int | None:
    source_ids = settings.get('qualifier_source_stage_ids') or []
    sizes = [_stage_participant_count(UUID(str(raw))) for raw in source_ids]
    return min(sizes) if sizes else None


def _stage_participant_count(stage_id) -> int:
    return db.session.scalar(
        select(func.count(func.distinct(DbTournamentMatchSlot.participant_id)))
        .join(DbTournamentMatch)
        .filter(DbTournamentMatch.stage_id == stage_id)
    )
