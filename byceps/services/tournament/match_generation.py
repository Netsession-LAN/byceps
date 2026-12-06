"""
byceps.services.tournament.match_generation
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Generating the matches of a stage (and the group stages of a round robin preliminary).
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import datetime
from typing import Any

from flask_babel import gettext
from sqlalchemy import select
import structlog

from byceps.database import db
from byceps.services.party.models import PartyID
from byceps.services.user.models import User
from byceps.util.result import Err, Ok, Result

from . import checkin_service
from .dbmodels import (
    DbTournamentStage,
)
from .generation_guard import check_generation_allowed
from .match_advancement import (
    auto_advance_byes,
)
from .match_generation_parts import (
    _announce_generated_stage_matches,
    _plan_round_robin_builder_group_split,
)
from .match_schedule import (
    persist_generated_matches,
    schedule_generated_matches,
)
from .models import (
    Match,
    StageID,
    StageStatus,
    StageType,
    TournamentID,
    TournamentStatus,
)
from .round_robin_group_stages import (
    create_group_stages,
    mark_preliminary_split,
    point_main_stage_at_groups,
    shift_following_stages,
)
from .models import AuditObject
from .service_helpers import (
    append_audit_log,
    db_tournament_to_model,
)
from .stage_activation import (
    delete_stage_matches,
)
from .stage_builder_settings import (
    is_stage_builder_v1_preliminary_stage,
)
from .stage_generation import (
    build_stage_generation_payload,
)
from .stage_generation_base import (
    StageGenerationPayload,
)
from .tournament_queries import find_db_tournament_for_party


log = structlog.get_logger()


@dataclass(frozen=True, kw_only=True)
class StageMatchGenerationOptions:
    """Optional settings of a stage's match generation."""

    correlation_id: str | None = None
    round_starts_at_by_round_no: dict[int, datetime] | None = None
    stage_settings_patch: dict[str, Any] | None = None
    match_settings_by_round_and_match_no: (
        dict[tuple[int, int], dict[str, Any]] | None
    ) = None


@dataclass(frozen=True, kw_only=True)
class _StageGenerationRun:
    party_id: PartyID
    tournament_id: TournamentID
    stage_id: StageID
    initiator: User
    options: StageMatchGenerationOptions


def generate_stage_matches(
    party_id: PartyID,
    tournament_id: TournamentID,
    stage_id: StageID,
    initiator: User,
    options: StageMatchGenerationOptions | None = None,
) -> Result[list[Match], str]:
    """Generate the matches of a stage, all or nothing. Refused once the
    stage has results (they would be deleted) or the tournament is over."""
    db_tournament = find_db_tournament_for_party(party_id, tournament_id)
    if db_tournament is not None:
        tournament = db_tournament_to_model(db_tournament)
        guard_error = check_generation_allowed(tournament, stage_id)
        if guard_error is not None:
            return Err(guard_error)
        checkin_service.mark_missed_checkins(tournament)

    result = _generate_stage_matches(
        party_id, tournament_id, stage_id, initiator, options
    )
    if result.is_err():
        db.session.rollback()
    else:
        db.session.commit()
    return result


def _generate_stage_matches(
    party_id: PartyID,
    tournament_id: TournamentID,
    stage_id: StageID,
    initiator: User,
    options: StageMatchGenerationOptions | None = None,
) -> Result[list[Match], str]:
    """Generate the matches of a stage within the caller's transaction."""
    run = _StageGenerationRun(
        party_id=party_id,
        tournament_id=tournament_id,
        stage_id=stage_id,
        initiator=initiator,
        options=options or StageMatchGenerationOptions(),
    )

    load_result = _load_generation_payload_and_db_stage(run)
    if load_result.is_err():
        return Err(load_result.unwrap_err())
    payload, db_stage = load_result.unwrap()

    if (
        is_stage_builder_v1_preliminary_stage(payload.stage)
        and payload.stage.type == StageType.round_robin_groups
    ):
        return _materialize_round_robin_builder_group_stages(
            run, db_stage, payload
        )

    stage_settings_patch = run.options.stage_settings_patch
    if stage_settings_patch:
        payload = _apply_stage_settings_patch(
            db_stage, payload, stage_settings_patch
        )

    return Ok(_persist_stage_matches(run, db_stage, payload))


def _load_generation_payload_and_db_stage(
    run: _StageGenerationRun,
) -> Result[tuple[StageGenerationPayload, DbTournamentStage], str]:
    payload_result = build_stage_generation_payload(
        run.party_id,
        run.tournament_id,
        run.stage_id,
        stage_settings_override=run.options.stage_settings_patch,
    )
    if payload_result.is_err():
        return Err(payload_result.unwrap_err())

    db_stage = db.session.scalar(
        select(DbTournamentStage).filter_by(
            id=run.stage_id, tournament_id=run.tournament_id
        )
    )
    if db_stage is None:
        return Err(gettext('Unknown stage.'))

    return Ok((payload_result.unwrap(), db_stage))


def _persist_stage_matches(
    run: _StageGenerationRun,
    db_stage: DbTournamentStage,
    payload: StageGenerationPayload,
) -> list[Match]:
    matches = _persist_and_schedule_stage_matches(run, payload)

    stage_started_now = _start_stage_if_tournament_live(db_stage, payload)

    _append_matches_generated_audit_log(
        run.initiator, run.stage_id, matches, run.options.correlation_id
    )
    db.session.flush()

    _announce_generated_stage_matches(
        run.party_id, run.stage_id, payload, matches, stage_started_now
    )

    auto_advance_byes(run.tournament_id, payload.stage, engine=payload.engine)

    _log_matches_generated(run, matches)

    return matches


def _log_matches_generated(
    run: _StageGenerationRun, matches: list[Match]
) -> None:
    log.info(
        'tournament.matches_generated',
        tournament_id=str(run.tournament_id),
        stage_id=str(run.stage_id),
        actor_user_id=str(run.initiator.id),
        correlation_id=run.options.correlation_id,
        match_count=len(matches),
    )


def _apply_stage_settings_patch(
    db_stage: DbTournamentStage,
    payload: StageGenerationPayload,
    stage_settings_patch: dict[str, Any],
) -> StageGenerationPayload:
    merged_stage_settings = dict(db_stage.settings_json or {})
    merged_stage_settings.update(stage_settings_patch)
    db_stage.settings_json = merged_stage_settings
    return replace(
        payload,
        stage=replace(payload.stage, settings=merged_stage_settings),
    )


def _persist_and_schedule_stage_matches(
    run: _StageGenerationRun, payload: StageGenerationPayload
) -> list[Match]:
    if payload.replace_existing_matches:
        delete_stage_matches(run.stage_id)
    matches = persist_generated_matches(
        tournament_id=run.tournament_id,
        stage_id=run.stage_id,
        specs=payload.match_specs,
        match_settings_by_round_and_match_no=(
            run.options.match_settings_by_round_and_match_no
        ),
    )
    schedule_generated_matches(
        tournament_starts_at=payload.tournament.starts_at,
        stage=payload.stage,
        match_ids=[match.id for match in matches],
        round_starts_at_by_round_no=run.options.round_starts_at_by_round_no,
    )
    return matches


def _start_stage_if_tournament_live(
    db_stage: DbTournamentStage,
    payload: StageGenerationPayload,
) -> bool:
    stage_started_now = False
    if (
        payload.tournament.status == TournamentStatus.live
        and db_stage.status == StageStatus.draft.value
    ):
        db_stage.status = StageStatus.live.value
        stage_started_now = True
    return stage_started_now


def _append_matches_generated_audit_log(
    initiator: User,
    stage_id: StageID,
    matches: list[Match],
    correlation_id: str | None,
) -> None:
    append_audit_log(
        actor_user_id=initiator.id,
        subject=AuditObject(object_type='stage', object_id=stage_id),
        action='matches_generated',
        payload={
            'match_count': len(matches),
            'correlation_id': correlation_id,
        },
        created_at=datetime.utcnow(),
    )


def _materialize_round_robin_builder_group_stages(
    run: _StageGenerationRun,
    db_stage: DbTournamentStage,
    payload: StageGenerationPayload,
) -> Result[list[Match], str]:
    settings = dict(db_stage.settings_json or {})
    split_plan_result = _plan_round_robin_builder_group_split(
        run.tournament_id, db_stage, payload, settings
    )
    if split_plan_result.is_err():
        return Err(split_plan_result.unwrap_err())
    qualifiers_per_group, group_stage_specs, db_main_stage = (
        split_plan_result.unwrap()
    )

    shift_following_stages(run.tournament_id, db_stage, len(group_stage_specs))

    now = datetime.utcnow()
    group_stage_ids = create_group_stages(
        db_stage, group_stage_specs, settings, run.initiator, now
    )
    mark_preliminary_split(
        db_stage, settings, group_stage_ids, qualifiers_per_group, now
    )
    point_main_stage_at_groups(
        db_main_stage, group_stage_ids, qualifiers_per_group
    )
    db.session.flush()

    return _generate_round_robin_builder_group_stage_matches(
        run, group_stage_ids
    )


def _generate_round_robin_builder_group_stage_matches(
    run: _StageGenerationRun, group_stage_ids: list[StageID]
) -> Result[list[Match], str]:
    group_options = StageMatchGenerationOptions(
        correlation_id=run.options.correlation_id,
        round_starts_at_by_round_no=run.options.round_starts_at_by_round_no,
    )
    created_matches: list[Match] = []
    for group_stage_id in group_stage_ids:
        generated_matches_result = _generate_stage_matches(
            run.party_id,
            run.tournament_id,
            group_stage_id,
            run.initiator,
            group_options,
        )
        if generated_matches_result.is_err():
            return Err(generated_matches_result.unwrap_err())
        created_matches.extend(generated_matches_result.unwrap())

    return Ok(created_matches)
