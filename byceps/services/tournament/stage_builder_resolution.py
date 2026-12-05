"""
byceps.services.tournament.stage_builder_resolution
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Resolving a planned stage builder stage for match generation.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from flask_babel import gettext

from byceps.util.result import Err, Ok, Result

from .models import (
    Stage,
    StageType,
)
from .round_robin_builder import (
    resolve_round_robin_builder_plan,
)
from .stage_builder_settings import (
    get_stage_builder_main_stage_size,
    is_stage_builder_v1_preliminary_stage,
)
from .swiss_thresholds import (
    get_swiss_threshold_for_stage,
    SWISS_THRESHOLDS,
)


def resolve_stage_builder_stage_for_generation(
    stage: Stage,
    *,
    participant_count: int,
) -> Result[Stage, str]:
    if not is_stage_builder_v1_preliminary_stage(stage):
        return Ok(stage)

    main_stage_size_result = _get_needed_main_stage_size(
        stage, participant_count
    )
    if main_stage_size_result.is_err():
        return Err(main_stage_size_result.unwrap_err())
    main_stage_size = main_stage_size_result.unwrap()

    if stage.type == StageType.round_robin_groups:
        return _resolve_round_robin_builder_stage(
            stage,
            participant_count=participant_count,
            main_stage_size=main_stage_size,
        )

    if stage.type == StageType.swiss:
        return _check_swiss_builder_stage(
            stage, participant_count=participant_count
        )

    return Ok(stage)


def _get_needed_main_stage_size(
    stage: Stage, participant_count: int
) -> Result[int, str]:
    """Return the main stage size, if the preliminary round is needed."""
    main_stage_size = get_stage_builder_main_stage_size(stage)
    if main_stage_size is None:
        return Err(gettext('Invalid main stage size in the stage builder.'))

    if participant_count <= main_stage_size:
        return Err(
            gettext(
                'A preliminary round is not necessary with the current number of '
                'ready participants.'
            )
        )

    return Ok(main_stage_size)


def _resolve_round_robin_builder_stage(
    stage: Stage,
    *,
    participant_count: int,
    main_stage_size: int,
) -> Result[Stage, str]:
    plan_result = resolve_round_robin_builder_plan(
        participant_count=participant_count,
        main_stage_size=main_stage_size,
        round_robin_builder_mode=stage.settings.get('builder_round_robin_mode'),
        round_robin_group_count=stage.settings.get(
            'builder_round_robin_group_count'
        ),
    )
    if plan_result.is_err():
        return Err(plan_result.unwrap_err())

    plan = plan_result.unwrap()
    resolved_settings = dict(stage.settings)
    resolved_settings['group_count'] = plan.group_count
    resolved_settings['builder_resolved_qualifiers_per_group'] = (
        plan.qualifiers_per_group
    )
    resolved_settings['builder_resolved_group_size_min'] = plan.min_group_size
    resolved_settings['builder_resolved_group_size_max'] = plan.max_group_size
    return Ok(
        Stage(
            id=stage.id,
            tournament_id=stage.tournament_id,
            order_no=stage.order_no,
            type=stage.type,
            name=stage.name,
            settings=resolved_settings,
            status=stage.status,
        )
    )


def _check_swiss_builder_stage(
    stage: Stage, *, participant_count: int
) -> Result[Stage, str]:
    threshold = get_swiss_threshold_for_stage(
        stage, participant_count=participant_count
    )
    if threshold not in SWISS_THRESHOLDS and participant_count > 1:
        return Err(gettext('Invalid Swiss threshold.'))
    return Ok(stage)
