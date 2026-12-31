"""
byceps.services.tournament.blueprints.site.match_render_data
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Lookups shared by the public match overview and bracket renderers.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from collections.abc import Container
from dataclasses import dataclass
from functools import cached_property
from typing import Any

from .presentation_helpers import get_stage_duration_minutes


@dataclass(frozen=True, kw_only=True)
class MatchRenderData:
    slots_by_match_id: dict[Any, Any]
    results_by_match_id: dict[Any, Any]
    participants_by_id: dict[Any, Any]
    users_by_id: dict[Any, Any]
    slot_scores_by_match_id: dict[Any, Any]
    match_labels_by_id: dict[Any, Any]
    skipped_match_ids: Container[Any]
    stages_by_id: dict[Any, Any]

    @cached_property
    def stage_duration_minutes_by_id(self) -> dict[Any, int | None]:
        return {
            stage_id: get_stage_duration_minutes(stage)
            for stage_id, stage in self.stages_by_id.items()
        }


@dataclass(frozen=True, kw_only=True)
class FfaBracketRenderData:
    slots_by_match_id: dict[Any, Any]
    results_by_match_id: dict[Any, Any]
    match_labels_by_id: dict[Any, Any]
    source_match_id_by_slot_id: dict[Any, Any]


@dataclass(frozen=True, kw_only=True)
class MatchLookups:
    slots_by_match_id: dict[Any, Any]
    results_by_match_id: dict[Any, Any]
    participants_by_id: dict[Any, Any]
    match_labels_by_id: dict[Any, Any]
    stages_by_id: dict[Any, Any]


def to_match_lookups(data: MatchRenderData) -> MatchLookups:
    return MatchLookups(
        slots_by_match_id=data.slots_by_match_id,
        results_by_match_id=data.results_by_match_id,
        participants_by_id=data.participants_by_id,
        match_labels_by_id=data.match_labels_by_id,
        stages_by_id=data.stages_by_id,
    )
