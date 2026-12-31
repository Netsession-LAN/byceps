"""
byceps.services.tournament.stage_generation
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Match generation of a stage: payload and preview (round titles, pairings).

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from dataclasses import replace
from typing import Any

from flask_babel import gettext
from sqlalchemy import select

from byceps.database import db
from byceps.services.party.models import PartyID
from byceps.util.result import Err, Ok, Result

from .checkin_service import check_generation_allowed
from .participant_sources import does_participant_source_keep_order
from .dbmodels import (
    DbTournamentStage,
)
from .engines.registry import (
    find_stage_engine,
    get_stage_type_spec,
)
from .flatout2_builder import (
    build_flatout2_stage_generation_payload,
    build_manual_flatout2_stage_generation_payload,
)
from .gen_preview_titles import (
    build_generation_preview_round_titles_by_round_no,
)
from .generation_participants import (
    order_participants_for_stage_generation,
    select_generation_participants_for_stage,
)
from .match_schedule import (
    build_round_starts_at_schedule,
)
from .models import (
    Participant,
    Stage,
    StageID,
    StageType,
    Tournament,
    TournamentID,
)
from .registration_validation import (
    validate_bracket_ready_team_sizes,
)
from .service_helpers import (
    db_stage_to_model,
    db_tournament_to_model,
)
from .stage_builder_resolution import (
    resolve_stage_builder_stage_for_generation,
)
from .stage_generation_base import (
    StageGenerationPayload,
    StageGenerationSetup,
)
from .stage_generation_previews import (
    _build_generated_match_previews_by_round_no,
    _build_round_generation_previews,
    _count_matches_per_round,
    StageMatchGenerationPreview,
)
from .stage_start_times import get_stage_starts_at
from .swiss_stage import (
    build_swiss_stage_generation_payload,
)
from .tournament_queries import (
    find_db_tournament_for_party,
)


def preview_stage_match_generation(
    party_id: PartyID,
    tournament_id: TournamentID,
    stage_id: StageID,
) -> Result[StageMatchGenerationPreview, str]:
    payload_result = build_stage_generation_payload(
        party_id,
        tournament_id,
        stage_id,
        require_flatout2_hosts=False,
    )
    if payload_result.is_err():
        return Err(payload_result.unwrap_err())
    payload = payload_result.unwrap()

    round_match_counts = _count_matches_per_round(payload.match_specs)

    stage_starts_at = get_stage_starts_at(payload.tournament, payload.stage)
    suggested_round_starts_at = build_round_starts_at_schedule(
        tournament_starts_at=stage_starts_at,
        stage=payload.stage,
        round_match_counts=round_match_counts,
    )
    display_titles_by_round_no = (
        build_generation_preview_round_titles_by_round_no(
            payload.stage,
            payload.match_specs,
        )
    )
    matches_by_round_no = _build_generated_match_previews_by_round_no(
        payload.match_specs, payload.participants
    )
    rounds = _build_round_generation_previews(
        round_match_counts,
        suggested_round_starts_at,
        display_titles_by_round_no,
    )

    return Ok(
        StageMatchGenerationPreview(
            stage=payload.stage,
            participant_count=len(payload.participants),
            match_count=len(payload.match_specs),
            rounds=rounds,
            matches_by_round_no=dict(matches_by_round_no),
        )
    )


def build_stage_generation_payload(
    party_id: PartyID,
    tournament_id: TournamentID,
    stage_id: StageID,
    *,
    stage_settings_override: dict[str, Any] | None = None,
    require_flatout2_hosts: bool = True,
) -> Result[StageGenerationPayload, str]:
    setup_result = _load_stage_generation_setup(
        party_id,
        tournament_id,
        stage_id,
        stage_settings_override=stage_settings_override,
    )
    if setup_result.is_err():
        return Err(setup_result.unwrap_err())
    setup = setup_result.unwrap()

    ordered_participants_result = _select_ordered_generation_participants(
        party_id, tournament_id, setup.tournament, setup.stage
    )
    if ordered_participants_result.is_err():
        return Err(ordered_participants_result.unwrap_err())
    ordered_participants = ordered_participants_result.unwrap()

    resolved_setup_result = _resolve_builder_stage(
        setup, len(ordered_participants)
    )
    if resolved_setup_result.is_err():
        return Err(resolved_setup_result.unwrap_err())
    setup = resolved_setup_result.unwrap()

    if _is_manual_flatout2_stage(setup.stage):
        return build_manual_flatout2_stage_generation_payload(
            tournament=setup.tournament,
            stage=setup.stage,
            engine=setup.engine,
        )

    return _generate_stage_generation_payload(
        setup,
        ordered_participants,
        require_flatout2_hosts=require_flatout2_hosts,
    )


def _resolve_builder_stage(
    setup: StageGenerationSetup, participant_count: int
) -> Result[StageGenerationSetup, str]:
    """Resolve the stage builder settings of the setup's stage for the
    number of participants."""
    resolved_stage_result = resolve_stage_builder_stage_for_generation(
        setup.stage,
        participant_count=participant_count,
    )
    if resolved_stage_result.is_err():
        return Err(resolved_stage_result.unwrap_err())
    return Ok(
        StageGenerationSetup(
            tournament=setup.tournament,
            stage=resolved_stage_result.unwrap(),
            engine=setup.engine,
        )
    )


def _is_manual_flatout2_stage(stage: Stage) -> bool:
    """Tell whether the FlatOut 2 stage's matches are set up by hand
    (manual stage, or not part of the stage builder)."""
    return stage.type == StageType.ffa_flatout2_single_elimination and (
        (stage.settings or {}).get('flatout2_manual_stage')
        or not (stage.settings or {}).get('builder_kind')
    )


def _load_stage_generation_setup(
    party_id: PartyID,
    tournament_id: TournamentID,
    stage_id: StageID,
    *,
    stage_settings_override: dict[str, Any] | None,
) -> Result[StageGenerationSetup, str]:
    db_tournament = find_db_tournament_for_party(party_id, tournament_id)
    if db_tournament is None:
        return Err(gettext('Unknown tournament.'))

    db_stage = db.session.scalar(
        select(DbTournamentStage).filter_by(
            id=stage_id, tournament_id=tournament_id
        )
    )
    if db_stage is None:
        return Err(gettext('Unknown stage.'))

    stage = db_stage_to_model(db_stage)
    if stage_settings_override:
        merged_stage_settings = dict(stage.settings or {})
        merged_stage_settings.update(stage_settings_override)
        stage = replace(stage, settings=merged_stage_settings)
    tournament = db_tournament_to_model(db_tournament)
    stage_type_spec = get_stage_type_spec(stage.type)
    if not stage_type_spec.enabled:
        return Err(gettext('This stage type is currently disabled.'))

    engine = find_stage_engine(stage.type)
    if engine is None:
        return Err(
            gettext('There is no match generation for this stage type yet.')
        )

    return Ok(
        StageGenerationSetup(tournament=tournament, stage=stage, engine=engine)
    )


def _select_ordered_generation_participants(
    party_id: PartyID,
    tournament_id: TournamentID,
    tournament: Tournament,
    stage: Stage,
) -> Result[list[Participant], str]:
    checkin_error = check_generation_allowed(tournament, stage.id)
    if checkin_error is not None:
        return Err(checkin_error)

    selected_participants_result = select_generation_participants_for_stage(
        party_id,
        tournament_id,
        stage,
    )
    if selected_participants_result.is_err():
        return Err(selected_participants_result.unwrap_err())
    participants = selected_participants_result.unwrap()

    team_size_validation_result = validate_bracket_ready_team_sizes(
        tournament, participants
    )
    if team_size_validation_result.is_err():
        return Err(team_size_validation_result.unwrap_err())

    ordered_participants = order_participants_for_stage_generation(
        participants,
        shuffle_unseeded=not does_participant_source_keep_order(
            (stage.settings or {}).get('participant_source_mode')
        ),
    )
    return Ok(ordered_participants)


def _generate_stage_generation_payload(
    setup: StageGenerationSetup,
    participants: list[Participant],
    *,
    require_flatout2_hosts: bool,
) -> Result[StageGenerationPayload, str]:
    stage = setup.stage
    engine = setup.engine
    participant_ids = [participant.id for participant in participants]

    validation_result = engine.validate(stage, participant_ids)
    if validation_result.is_err():
        return Err(validation_result.unwrap_err())

    if stage.type == StageType.ffa_flatout2_single_elimination:
        return build_flatout2_stage_generation_payload(
            setup,
            participants,
            require_hosts=require_flatout2_hosts,
        )

    if stage.type == StageType.swiss:
        return build_swiss_stage_generation_payload(
            tournament=setup.tournament,
            stage=stage,
            engine=engine,
            participants=participants,
        )

    generation_result = engine.generate(stage, participant_ids)
    if generation_result.is_err():
        return Err(generation_result.unwrap_err())

    return Ok(
        StageGenerationPayload(
            tournament=setup.tournament,
            stage=stage,
            engine=engine,
            participants=participants,
            match_specs=generation_result.unwrap(),
        )
    )
