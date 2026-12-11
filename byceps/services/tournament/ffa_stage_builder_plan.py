"""
byceps.services.tournament.ffa_stage_builder_plan
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Stage builder for FFA tournaments: creating the planned stages.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime
from functools import partial
from typing import Any

from flask_babel import gettext

from byceps.database import db
from byceps.services.party.models import PartyID
from byceps.services.user.models import User
from byceps.util.result import Err, Ok, Result
from byceps.util.uuid import generate_uuid7

from . import domain_service
from .dbmodels import (
    DbTournamentStage,
)
from .ffa_stage_builder import (
    build_ffa_stage_builder_common_settings,
    preview_ffa_stage_builder_stage,
    validate_ffa_stage_builder_settings,
)
from .flatout2_builder import (
    create_flatout2_builder_round_stages,
)
from .gen_flatout2_builder_parts import (
    Flatout2BuilderContainer,
    Flatout2InitialRoundSource,
)
from .models import (
    Stage,
    StageID,
    StageType,
    TournamentID,
)
from .service_helpers import (
    db_stage_to_model,
)
from .models import StageBuilderStructure
from .stage_builder_parts import audit_created_stages, StageTiming
from .tournament_queries import (
    get_participants_for_tournament,
)


def build_ffa_stage_builder_plan(
    party_id: PartyID,
    tournament_id: TournamentID,
    options: StageBuilderStructure,
    timing: StageTiming,
    initiator: User,
) -> Result[list[Stage], str]:
    validation_result = _validate_ffa_builder_input(options, timing)
    if validation_result.is_err():
        return Err(validation_result.unwrap_err())
    max_players_per_match = validation_result.unwrap()

    participant_count = _count_ready_participants(party_id, tournament_id)
    uses_preliminary = _uses_ffa_preliminary(
        options.preliminary_type, participant_count, options.main_stage_size
    )

    now = datetime.utcnow()
    context = _build_ffa_plan_context(
        tournament_id, options, max_players_per_match, timing, now
    )

    preliminary_result = _create_ffa_preliminary_if_needed(
        context, uses_preliminary, participant_count
    )
    if preliminary_result.is_err():
        return Err(preliminary_result.unwrap_err())
    plan = preliminary_result.unwrap()

    main_stage_result = _create_ffa_main_stage(
        context,
        plan,
        _get_ffa_main_stage_participant_count(
            uses_preliminary, participant_count, options.main_stage_size
        ),
    )
    if main_stage_result.is_err():
        return Err(main_stage_result.unwrap_err())
    created_stages = plan.created_stages + [main_stage_result.unwrap()]

    audit_created_stages(created_stages, initiator, now)
    db.session.commit()

    return Ok([db_stage_to_model(stage) for stage in created_stages])


@dataclass(frozen=True, kw_only=True)
class _FfaPlanContext:
    """What every stage of the plan is created with."""

    tournament_id: TournamentID
    options: StageBuilderStructure
    max_players_per_match: int
    common_settings: Callable[[], dict[str, Any]]
    now: datetime


def _build_ffa_plan_context(
    tournament_id: TournamentID,
    options: StageBuilderStructure,
    max_players_per_match: int,
    timing: StageTiming,
    now: datetime,
) -> _FfaPlanContext:
    return _FfaPlanContext(
        tournament_id=tournament_id,
        options=options,
        max_players_per_match=max_players_per_match,
        common_settings=partial(
            build_ffa_stage_builder_common_settings,
            generation_basis=options.generation_basis,
            main_stage_size=options.main_stage_size,
            max_players_per_match=max_players_per_match,
            timing=timing,
        ),
        now=now,
    )


def _count_ready_participants(
    party_id: PartyID, tournament_id: TournamentID
) -> int:
    participants = get_participants_for_tournament(party_id, tournament_id)
    return len(domain_service.select_ready_participants(participants))


def _uses_ffa_preliminary(
    preliminary_type: StageType | None,
    participant_count: int,
    main_stage_size: int,
) -> bool:
    return preliminary_type is not None and participant_count > main_stage_size


def _get_ffa_main_stage_participant_count(
    uses_preliminary: bool, participant_count: int, main_stage_size: int
) -> int:
    return main_stage_size if uses_preliminary else participant_count


def _create_ffa_preliminary_if_needed(
    context: _FfaPlanContext, uses_preliminary: bool, participant_count: int
) -> Result[_FfaPreliminary, str]:
    """Create the preliminary stages, if the plan uses a preliminary."""
    preliminary_type = context.options.preliminary_type
    if not (uses_preliminary and preliminary_type is not None):
        return Ok(_FfaPreliminary())

    return _create_ffa_preliminary(context, preliminary_type, participant_count)


@dataclass(kw_only=True)
class _FfaPreliminary:
    """The preliminary stages created so far (none by default)."""

    stage: DbTournamentStage | None = None
    created_stages: list[DbTournamentStage] = field(default_factory=list)
    last_source_stage_id: StageID | None = None
    next_order_no: int = 1


def _create_ffa_preliminary(
    context: _FfaPlanContext,
    preliminary_type: StageType,
    participant_count: int,
) -> Result[_FfaPreliminary, str]:
    settings = context.common_settings()
    preview_result = preview_ffa_stage_builder_stage(
        tournament_id=context.tournament_id,
        stage_type=preliminary_type,
        participant_count=participant_count,
        max_players_per_match=context.max_players_per_match,
        stop_when_participants_at_most=(
            context.options.main_stage_size
            if preliminary_type == StageType.ffa_flatout2_single_elimination
            else None
        ),
    )
    if preview_result.is_err():
        return Err(preview_result.unwrap_err())

    settings.update(
        {'builder_role': 'preliminary', 'participant_source_mode': 'tournament'}
    )

    if preliminary_type == StageType.ffa_flatout2_single_elimination:
        return Ok(
            _create_ffa_flatout2_preliminary(
                context, settings, preview_result.unwrap()['round_summaries']
            )
        )

    return Ok(
        _create_ffa_single_preliminary(context, preliminary_type, settings)
    )


def _create_ffa_flatout2_preliminary(
    context: _FfaPlanContext,
    settings: dict[str, Any],
    round_summaries: list[dict[str, int]],
) -> _FfaPreliminary:
    container, round_stages = create_flatout2_builder_round_stages(
        Flatout2BuilderContainer(
            tournament_id=context.tournament_id,
            order_no_start=1,
            container_name=gettext('Preliminary rounds'),
            role='preliminary',
            stage_type=StageType.ffa_flatout2_single_elimination,
            common_settings=settings,
            now=context.now,
        ),
        round_summaries,
        Flatout2InitialRoundSource(
            source_mode='tournament',
            source_stage_ids=None,
            qualifier_top_n=None,
            qualifier_top_n_per_match=None,
        ),
    )
    return _FfaPreliminary(
        stage=container,
        created_stages=[container, *round_stages],
        last_source_stage_id=round_stages[-1].id if round_stages else None,
        next_order_no=2 + len(round_stages),
    )


def _create_ffa_single_preliminary(
    context: _FfaPlanContext,
    preliminary_type: StageType,
    settings: dict[str, Any],
) -> _FfaPreliminary:
    stage = DbTournamentStage(
        StageID(generate_uuid7()),
        context.tournament_id,
        1,
        preliminary_type,
        gettext('Preliminary round'),
        context.now,
        settings_json=settings,
    )
    db.session.add(stage)
    return _FfaPreliminary(
        stage=stage,
        created_stages=[stage],
        last_source_stage_id=stage.id,
        next_order_no=2,
    )


def _create_ffa_main_stage(
    context: _FfaPlanContext,
    plan: _FfaPreliminary,
    participant_count: int,
) -> Result[DbTournamentStage, str]:
    main_stage_type = context.options.main_stage_type
    main_preview_result = preview_ffa_stage_builder_stage(
        tournament_id=context.tournament_id,
        stage_type=main_stage_type,
        participant_count=participant_count,
        max_players_per_match=context.max_players_per_match,
        stop_when_participants_at_most=None,
    )
    if main_preview_result.is_err():
        return Err(main_preview_result.unwrap_err())

    main_stage = DbTournamentStage(
        StageID(generate_uuid7()),
        context.tournament_id,
        plan.next_order_no,
        main_stage_type,
        gettext('Final')
        if main_stage_type == StageType.ffa_flatout2_single_elimination
        else gettext('Main stage'),
        context.now,
        settings_json=_ffa_main_stage_settings(
            context.common_settings(),
            context.options,
            main_preview_result.unwrap(),
            plan,
        ),
    )
    db.session.add(main_stage)
    return Ok(main_stage)


def _ffa_main_stage_settings(
    settings: dict[str, Any],
    options: StageBuilderStructure,
    main_preview: dict[str, Any],
    preliminary: _FfaPreliminary,
) -> dict[str, Any]:
    settings['builder_role'] = 'main'
    if options.main_stage_type == StageType.ffa_flatout2_single_elimination:
        settings['builder_expected_round_summaries'] = main_preview[
            'round_summaries'
        ]
        settings['round_count'] = len(main_preview['round_summaries'])

    if preliminary.stage is None:
        settings['participant_source_mode'] = 'tournament'
        return settings

    if options.preliminary_type == StageType.ffa_flatout2_single_elimination:
        settings['participant_source_mode'] = 'stage_match_qualifiers'
        settings['qualifier_source_stage_ids'] = [
            str(preliminary.last_source_stage_id)
        ]
        settings['qualifier_top_n_per_match'] = 3
    else:
        settings['participant_source_mode'] = 'stage_qualifiers'
        settings['qualifier_source_stage_ids'] = [str(preliminary.stage.id)]
        settings['qualifier_selection_mode'] = 'per_stage'
        settings['qualifier_top_n'] = options.main_stage_size
        settings['builder_auto_qualifier_count'] = False
    settings['builder_preliminary_stage_id'] = str(preliminary.stage.id)
    return settings


def _validate_ffa_builder_input(
    options: StageBuilderStructure, timing: StageTiming
) -> Result[int, str]:
    """Return the maximum number of players per match, or an error
    message."""
    validation_result = validate_ffa_stage_builder_settings(options)
    if validation_result.is_err():
        return Err(validation_result.unwrap_err())

    timing_error = timing.validate()
    if timing_error is not None:
        return Err(timing_error)

    if options.max_players_per_match is None:
        return Err(
            gettext(
                'Please specify the maximum number of players per match for '
                'the FFA stage builder.'
            )
        )

    return Ok(options.max_players_per_match)
