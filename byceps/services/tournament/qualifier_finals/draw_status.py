"""
byceps.services.tournament.qualifier_finals.draw_status
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

How far the automatic draw of a stage is: which source stages it waits
for, whether it is drawn, and – if all source stages are completed but
the stage is not drawn – why its qualifiers cannot be drawn.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from dataclasses import dataclass

from byceps.services.party.models import PartyID
from byceps.services.tournament.generation_participants import (
    get_stage_generation_participants,
)
from byceps.services.tournament.models import Stage
from byceps.services.tournament.stage_drawn import is_stage_drawn
from byceps.services.tournament.stage_service import (
    is_stage_fully_completed,
    parse_source_stage_ids,
)

from .settings import generates_automatically


@dataclass(frozen=True, kw_only=True)
class AutomaticDrawStatus:
    stage: Stage
    source_stage_names: list[str]
    waiting_for: list[str]  # names of the source stages not completed yet
    is_drawn: bool
    refusal: str | None  # why the stage cannot be drawn although due


def get_automatic_draw_statuses(
    party_id: PartyID, stages: list[Stage]
) -> list[AutomaticDrawStatus]:
    """Return the status of each stage with `auto_generate`."""
    stages_by_id = {stage.id: stage for stage in stages}
    return [
        _get_status(party_id, stage, stages_by_id)
        for stage in stages
        if generates_automatically(stage.settings)
    ]


def _get_status(
    party_id: PartyID, stage: Stage, stages_by_id: dict
) -> AutomaticDrawStatus:
    source_stages = _get_source_stages(stage, stages_by_id)
    waiting_for = [
        source_stage.name
        for source_stage in source_stages
        if not is_stage_fully_completed(stage.tournament_id, source_stage.id)
    ]
    is_drawn = is_stage_drawn(stage.id, stage.settings)
    refusal = None
    if source_stages and not waiting_for and not is_drawn:
        refusal = _find_refusal(party_id, stage)
    return AutomaticDrawStatus(
        stage=stage,
        source_stage_names=[
            source_stage.name for source_stage in source_stages
        ],
        waiting_for=waiting_for,
        is_drawn=is_drawn,
        refusal=refusal,
    )


def _get_source_stages(stage: Stage, stages_by_id: dict) -> list[Stage]:
    source_stage_ids = parse_source_stage_ids(
        stage.settings.get('qualifier_source_stage_ids', [])
    )
    return [
        stages_by_id[stage_id]
        for stage_id in source_stage_ids
        if stage_id in stages_by_id
    ]


def _find_refusal(party_id: PartyID, stage: Stage) -> str | None:
    participants_result = get_stage_generation_participants(
        party_id, stage.tournament_id, stage.id
    )
    if participants_result.is_err():
        return participants_result.unwrap_err()
    return None
