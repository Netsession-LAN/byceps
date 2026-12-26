"""
byceps.services.tournament.ffa_stage_builder
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Stage builder for FFA tournaments: settings and preview.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from flask_babel import gettext

from byceps.services.party.models import PartyID
from byceps.util.result import Err, Ok, Result

from . import domain_service
from .ffa_stage_builder_stage_preview import (
    preview_ffa_stage_builder_stage as preview_ffa_stage_builder_stage,
)
from .ffa_stage_builder_validation import (
    validate_ffa_stage_builder_settings as validate_ffa_stage_builder_settings,
)
from .models import (
    StageBuilderStructure,
    StageType,
    TournamentID,
    TournamentMode,
)
from .result_report_mode import (
    RESULT_REPORT_MODE_ADMIN_ONLY,
)
from .stage_builder_settings import (
    STAGE_BUILDER_GENERATION_BASIS,
    STAGE_BUILDER_KIND_V1,
)
from .stage_builder_timing import StageTiming
from .tournament_queries import (
    get_participants_for_tournament,
)


def preview_ffa_stage_builder_plan(
    party_id: PartyID,
    tournament_id: TournamentID,
    structure: StageBuilderStructure,
) -> Result[dict[str, Any], str]:
    max_players_result = _validate_ffa_preview_settings(structure)
    if max_players_result.is_err():
        return Err(max_players_result.unwrap_err())
    max_players_per_match = max_players_result.unwrap()

    participants = get_participants_for_tournament(party_id, tournament_id)
    ready_participants = domain_service.select_ready_participants(participants)
    split = _get_ffa_stage_builder_participant_split(
        structure, len(ready_participants)
    )

    preliminary_preview_result = _preview_optional_ffa_preliminary(
        tournament_id, structure, split, max_players_per_match
    )
    if preliminary_preview_result.is_err():
        return Err(preliminary_preview_result.unwrap_err())
    preliminary_preview = preliminary_preview_result.unwrap()

    main_preview_result = preview_ffa_stage_builder_stage(
        tournament_id=tournament_id,
        stage_type=structure.main_stage_type,
        participant_count=split.main_stage_participant_count,
        max_players_per_match=max_players_per_match,
        stop_when_participants_at_most=None,
    )
    if main_preview_result.is_err():
        return Err(main_preview_result.unwrap_err())
    main_preview = main_preview_result.unwrap()

    return Ok(
        _assemble_ffa_stage_builder_preview(
            structure,
            split,
            max_players_per_match,
            main_preview,
            preliminary_preview,
        )
    )


def _validate_ffa_preview_settings(
    structure: StageBuilderStructure,
) -> Result[int, str]:
    """Return the maximum number of players per match, if the settings
    are fine."""
    validation_result = validate_ffa_stage_builder_settings(structure)
    if validation_result.is_err():
        return Err(validation_result.unwrap_err())

    if structure.max_players_per_match is None:
        return Err(
            gettext(
                'Please specify the maximum number of players per match for the '
                'FFA stage builder.'
            )
        )

    return Ok(structure.max_players_per_match)


@dataclass(frozen=True, kw_only=True)
class _FfaParticipantSplit:
    """How the ready participants are split between preliminary and main
    stage."""

    participant_count: int
    uses_preliminary: bool
    generation_blocked_without_preliminary: bool
    main_stage_participant_count: int


def _get_ffa_stage_builder_participant_split(
    structure: StageBuilderStructure, participant_count: int
) -> _FfaParticipantSplit:
    exceeds_main_stage = participant_count > structure.main_stage_size
    uses_preliminary = (
        structure.preliminary_type is not None and exceeds_main_stage
    )
    generation_blocked_without_preliminary = (
        structure.preliminary_type is None and exceeds_main_stage
    )
    main_stage_participant_count = (
        structure.main_stage_size
        if (uses_preliminary or generation_blocked_without_preliminary)
        else participant_count
    )
    return _FfaParticipantSplit(
        participant_count=participant_count,
        uses_preliminary=uses_preliminary,
        generation_blocked_without_preliminary=(
            generation_blocked_without_preliminary
        ),
        main_stage_participant_count=main_stage_participant_count,
    )


def _preview_optional_ffa_preliminary(
    tournament_id: TournamentID,
    structure: StageBuilderStructure,
    split: _FfaParticipantSplit,
    max_players_per_match: int,
) -> Result[dict[str, Any] | None, str]:
    preliminary_type = structure.preliminary_type
    if not split.uses_preliminary or preliminary_type is None:
        return Ok(None)

    preliminary_preview_result = preview_ffa_stage_builder_stage(
        tournament_id=tournament_id,
        stage_type=preliminary_type,
        participant_count=split.participant_count,
        max_players_per_match=max_players_per_match,
        stop_when_participants_at_most=(
            structure.main_stage_size
            if preliminary_type == StageType.ffa_flatout2_single_elimination
            else None
        ),
    )
    if preliminary_preview_result.is_err():
        return Err(preliminary_preview_result.unwrap_err())
    return Ok(preliminary_preview_result.unwrap())


def _assemble_ffa_stage_builder_preview(
    structure: StageBuilderStructure,
    split: _FfaParticipantSplit,
    max_players_per_match: int,
    main_preview: dict[str, Any],
    preliminary_preview: dict[str, Any] | None,
) -> dict[str, Any]:
    return {
        'generation_basis': STAGE_BUILDER_GENERATION_BASIS,
        'main_stage_type': structure.main_stage_type,
        'participant_count': split.participant_count,
        'preliminary_type': structure.preliminary_type,
        'needs_preliminary': (
            split.participant_count > structure.main_stage_size
        ),
        'uses_preliminary': split.uses_preliminary,
        'generation_blocked_without_preliminary': (
            split.generation_blocked_without_preliminary
        ),
        'max_players_per_match': max_players_per_match,
        'qualifier_rule': (
            'top_3'
            if structure.main_stage_type
            == StageType.ffa_flatout2_single_elimination
            else 'dynamic'
        ),
        'round_summaries': main_preview['round_summaries'],
        'match_count': main_preview['match_count'],
        'main_round_summaries': main_preview['round_summaries'],
        'main_match_count': main_preview['match_count'],
        'main_stage_participant_count': split.main_stage_participant_count,
        'expected_final_heat_size': main_preview['expected_final_heat_size'],
        'preliminary_round_summaries': (
            preliminary_preview['round_summaries']
            if preliminary_preview is not None
            else []
        ),
        'preliminary_match_count': (
            preliminary_preview['match_count']
            if preliminary_preview is not None
            else None
        ),
    }


def build_ffa_stage_builder_common_settings(
    *,
    main_stage_size: int,
    max_players_per_match: int,
    timing: StageTiming,
) -> dict[str, Any]:
    settings: dict[str, Any] = {
        'builder_kind': STAGE_BUILDER_KIND_V1,
        'builder_generation_basis': STAGE_BUILDER_GENERATION_BASIS,
        'builder_mode': TournamentMode.ffa.value,
        'builder_main_stage_size': main_stage_size,
        'max_players_per_match': max_players_per_match,
        'result_report_mode': RESULT_REPORT_MODE_ADMIN_ONLY,
    }
    settings.update(timing.settings())
    return settings
