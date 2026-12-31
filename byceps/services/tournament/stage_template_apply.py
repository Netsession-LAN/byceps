"""
byceps.services.tournament.stage_template_apply
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

How the core stage templates create their stages: either with the stage
builder (a main stage, maybe with a preliminary round) or as a single
stage, with the same settings the stage form stores.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from flask_babel import gettext

from byceps.util.result import Result

from .models import (
    GrandFinal,
    Stage,
    StageBuilderStructure,
    StageType,
)
from .placement_points import parse_ffa_placement_points_text
from .result_report_mode import RESULT_REPORT_MODE_ADMIN_ONLY
from .stage_builder_service import build_stage_builder_plan
from .stage_builder_settings import STAGE_BUILDER_MAIN_STAGE_SIZES
from .stage_builder_timing import StageTiming
from .stage_service import create_stage, StageDetails
from .stage_template_models import StageTemplateRequest
from .swiss_thresholds import get_swiss_round_count_for_threshold


# Like an untouched timetable step of the former stage builder wizard.
DEFAULT_TIMING = StageTiming(
    match_duration_minutes=None,
    max_matches_per_round=None,
    break_between_rounds_minutes=0,
)

# Without a participant limit: a sensible start, the admin adjusts it.
_DEFAULT_MAIN_STAGE_SIZE_WITHOUT_LIMIT = 64


def get_default_main_stage_size(participant_limit: int | None) -> int:
    """Return the smallest main stage size that takes all participants."""
    if participant_limit is not None:
        for size in sorted(STAGE_BUILDER_MAIN_STAGE_SIZES):
            if size >= participant_limit:
                return size

    return _DEFAULT_MAIN_STAGE_SIZE_WITHOUT_LIMIT


def default_size_values(participant_limit: int | None) -> dict[str, Any]:
    return {
        'main_stage_size': str(get_default_main_stage_size(participant_limit))
    }


def build_with_stage_builder(
    request: StageTemplateRequest, **structure: Any
) -> Result[list[Stage], str]:
    """Create the stages with the stage builder."""
    return build_stage_builder_plan(
        request.party_id,
        request.tournament_id,
        StageBuilderStructure(
            main_stage_size=_get_main_stage_size(request),
            **structure,
        ),
        DEFAULT_TIMING,
        request.initiator,
    )


def _get_main_stage_size(request: StageTemplateRequest) -> int:
    value = request.values.get('main_stage_size')
    if value:
        return int(value)

    return get_default_main_stage_size(request.participant_limit)


def get_grand_final(values: Mapping[str, Any]) -> GrandFinal:
    return GrandFinal(values.get('grand_final') or GrandFinal.single.value)


def get_main_stage_type(values: Mapping[str, Any]) -> StageType:
    return StageType(
        values.get('main_stage_type') or StageType.single_elimination.value
    )


def get_int(values: Mapping[str, Any], name: str, default: int) -> int:
    value = values.get(name)
    return int(value) if value else default


def create_single_stage(
    request: StageTemplateRequest, stage_type: StageType, settings: dict
) -> Result[list[Stage], str]:
    """Create one stage that takes all participants of the tournament."""
    return create_stage(
        request.party_id,
        request.tournament_id,
        StageDetails(
            type=stage_type,
            name=gettext('Main stage'),
            settings={'participant_source_mode': 'tournament', **settings},
        ),
        request.initiator,
    ).map(lambda stage: [stage])


def apply_league(request: StageTemplateRequest) -> Result[list[Stage], str]:
    return create_single_stage(
        request, StageType.league, {'result_report_mode': 'both_must_confirm'}
    )


def apply_swiss(request: StageTemplateRequest) -> Result[list[Stage], str]:
    threshold = get_int(request.values, 'swiss_threshold', 3)
    return create_single_stage(
        request,
        StageType.swiss,
        {
            'result_report_mode': 'both_must_confirm',
            'swiss_threshold': threshold,
            'round_count': get_swiss_round_count_for_threshold(threshold),
        },
    )


def apply_ffa_points(request: StageTemplateRequest) -> Result[list[Stage], str]:
    return parse_ffa_placement_points_text(
        request.values.get('placement_points')
    ).and_then(
        lambda rules: create_single_stage(
            request,
            StageType.ffa_simple,
            {
                'placement_points_rules': rules,
                'points_per_kill': 1,
                'result_report_mode': RESULT_REPORT_MODE_ADMIN_ONLY,
            },
        )
    )
