"""
byceps.services.tournament.stage_follow_up
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Round robin groups do not decide a winner on their own: a group stage
needs a following stage that takes the best of its groups.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from .models import Stage, StageType
from .stage_sources import get_source_stage_ids


def find_group_stage_without_follow_up(stages: list[Stage]) -> Stage | None:
    """Return the first group stage no other stage takes the best of."""
    source_ids = {
        source_id
        for stage in stages
        for source_id in get_source_stage_ids(stage.settings or {})
    }
    return next(
        (stage for stage in stages if _needs_follow_up(stage, source_ids)),
        None,
    )


def _needs_follow_up(stage: Stage, source_ids: set) -> bool:
    return (
        stage.type == StageType.round_robin_groups
        and stage.id not in source_ids
        and not _is_part_of_a_builder_plan(stage)
    )


def _is_part_of_a_builder_plan(stage: Stage) -> bool:
    """The stage builder splits a group preliminary into one stage per
    group; the main stage then takes the best of these."""
    settings = stage.settings or {}
    return bool(
        settings.get('builder_materialized_group_stage_ids')
        or settings.get('builder_preliminary_stage_id')
    )
