"""
byceps.services.tournament.stage_builder_parts
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Building blocks of the stage builder: checking the input, the settings of
preliminary and main stage, and the audit log of the created stages.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from flask_babel import gettext

from byceps.services.user.models import User

from .dbmodels import DbTournamentStage
from .models import StageFamily, StageType
from .result_report_mode import RESULT_REPORT_MODE_ADMIN_ONLY
from .models import AuditObject
from .service_helpers import append_audit_log
from .models import StageBuilderStructure
from .stage_builder_settings import (
    STAGE_BUILDER_GENERATION_BASIS,
    STAGE_BUILDER_KIND_V1,
    STAGE_BUILDER_MAIN_STAGE_SIZES,
    validate_round_robin_builder_options,
)
from .stage_builder_options import build_preliminary_option_settings
from .stage_grand_final import GRAND_FINAL_SETTING_KEY
from .stage_pairs import get_main_stage_types, is_stage_pair_allowed
from .stage_builder_timing import (
    StageTiming as StageTiming,
)
from .swiss_thresholds import (
    get_swiss_round_count_for_threshold,
    SWISS_THRESHOLDS,
)


def validate_duel_builder_input(
    options: StageBuilderStructure, timing: StageTiming
) -> str | None:
    """Return an error message, or `None` if the input is fine."""
    structure_error = _validate_duel_builder_structure(
        main_stage_type=options.main_stage_type,
        main_stage_size=options.main_stage_size,
        preliminary_type=options.preliminary_type,
    )
    if structure_error is not None:
        return structure_error

    if options.preliminary_type == StageType.round_robin_groups:
        round_robin_error = validate_round_robin_builder_options(
            options.round_robin_builder_mode, options.round_robin_group_count
        )
        if round_robin_error is not None:
            return round_robin_error

    if (
        options.preliminary_type == StageType.swiss
        and options.swiss_threshold not in SWISS_THRESHOLDS
    ):
        return gettext(
            'Please choose a valid threshold for a Swiss preliminary round.'
        )

    return timing.validate()


def _validate_duel_builder_structure(
    *,
    main_stage_type: StageType,
    main_stage_size: int,
    preliminary_type: StageType | None,
) -> str | None:
    if main_stage_type not in get_main_stage_types(StageFamily.duel):
        return gettext(
            'This main stage type is not supported by the stage builder.'
        )
    if main_stage_size not in STAGE_BUILDER_MAIN_STAGE_SIZES:
        return gettext('Invalid main stage size.')
    if not is_stage_pair_allowed(
        StageFamily.duel, preliminary_type, main_stage_type
    ):
        return gettext(
            'This preliminary round type is not supported by the stage builder.'
        )
    return None


def duel_preliminary_settings(
    options: StageBuilderStructure, timing: StageTiming
) -> dict[str, Any]:
    preliminary_type = options.preliminary_type
    settings: dict[str, Any] = {
        'participant_source_mode': 'tournament',
        'builder_kind': STAGE_BUILDER_KIND_V1,
        'builder_role': 'preliminary',
        'builder_generation_basis': STAGE_BUILDER_GENERATION_BASIS,
        'builder_main_stage_size': options.main_stage_size,
        'builder_auto_skip_if_not_needed': True,
        'result_report_mode': RESULT_REPORT_MODE_ADMIN_ONLY
        if preliminary_type == StageType.swiss
        else 'both_must_confirm',
    }
    if preliminary_type == StageType.swiss:
        settings['swiss_threshold'] = options.swiss_threshold
        settings['round_count'] = get_swiss_round_count_for_threshold(
            options.swiss_threshold
        )
    elif preliminary_type == StageType.round_robin_groups:
        settings['builder_round_robin_mode'] = (
            options.round_robin_builder_mode or 'standard'
        )
        if options.round_robin_group_count is not None:
            settings['builder_round_robin_group_count'] = (
                options.round_robin_group_count
            )
    settings.update(
        build_preliminary_option_settings(
            preliminary_type,
            options.preliminary_options,
            options.main_stage_size,
        )
    )
    settings.update(timing.settings())
    return settings


def duel_main_stage_settings(
    options: StageBuilderStructure,
    preliminary_stage: DbTournamentStage | None,
    timing: StageTiming,
) -> dict[str, Any]:
    preliminary_type = options.preliminary_type
    settings: dict[str, Any] = {
        'builder_kind': STAGE_BUILDER_KIND_V1,
        'builder_role': 'main',
        'builder_generation_basis': STAGE_BUILDER_GENERATION_BASIS,
        'builder_main_stage_size': options.main_stage_size,
        'result_report_mode': 'both_must_confirm',
    }
    if options.main_stage_type == StageType.double_elimination:
        settings[GRAND_FINAL_SETTING_KEY] = options.grand_final.value
    if preliminary_stage is None:
        settings['participant_source_mode'] = 'tournament'
    else:
        settings['participant_source_mode'] = 'stage_qualifiers'
        settings['qualifier_source_stage_ids'] = [str(preliminary_stage.id)]
        settings['qualifier_selection_mode'] = (
            'per_group'
            if preliminary_type == StageType.round_robin_groups
            else 'per_stage'
        )
        settings['qualifier_top_n'] = (
            options.main_stage_size
            if preliminary_type == StageType.swiss
            else 1
        )
        settings['builder_auto_qualifier_count'] = True
        settings['builder_preliminary_stage_id'] = str(preliminary_stage.id)
    settings.update(timing.settings())
    return settings


def audit_created_stages(
    created_stages: list[DbTournamentStage],
    initiator: User,
    now: datetime,
) -> None:
    for created_stage in created_stages:
        append_audit_log(
            actor_user_id=initiator.id,
            subject=AuditObject(
                object_type='stage', object_id=created_stage.id
            ),
            action='stage_created',
            payload={
                'type': created_stage.type,
                'name': created_stage.name,
                'settings': dict(created_stage.settings_json or {}),
                'created_by_builder': True,
            },
            created_at=now,
        )
