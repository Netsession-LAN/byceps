"""
byceps.services.tournament.builder_auto_generation
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Stage builder: main stages are generated as soon as their preliminaries are complete.

The system generates them, not the participant who reported the last
result, so the audit log names no actor. Their first round is scheduled
from now on, as the tournament start lies before the preliminaries.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import select
import structlog

from byceps.database import db
from byceps.services.party.models import PartyID
from byceps.util.result import Err, Result

from .dbmodels import (
    DbTournament,
    DbTournamentStage,
)
from .generation_participants import (
    get_stage_generation_participants,
)
from .match_generation import (
    _generate_stage_matches,
    StageMatchGenerationOptions,
)
from .models import (
    Match,
    StageID,
    TournamentID,
)
from .seed_service import (
    _set_stage_generation_seeds,
    StageSeedChoices,
)
from .stage_builder_settings import (
    STAGE_BUILDER_KIND_V1,
)
from .stage_service import (
    get_stage_setting_int,
    is_stage_fully_completed,
    parse_source_stage_ids,
    stage_has_assigned_participants,
    stage_has_reported_results,
)


log = structlog.get_logger()


@dataclass(frozen=True, kw_only=True)
class _AutoGenerationContext:
    party_id: PartyID
    tournament_id: TournamentID
    source_stage_id: StageID
    correlation_id: str | None


def auto_generate_builder_main_stages_from_completed_source(
    *,
    party_id: PartyID,
    tournament_id: TournamentID,
    source_stage_id: StageID,
    correlation_id: str | None,
) -> None:
    if not is_stage_fully_completed(tournament_id, source_stage_id):
        return

    db_candidate_stages = db.session.scalars(
        select(DbTournamentStage)
        .filter_by(tournament_id=tournament_id)
        .order_by(DbTournamentStage.order_no.asc())
    ).all()

    context = _AutoGenerationContext(
        party_id=party_id,
        tournament_id=tournament_id,
        source_stage_id=source_stage_id,
        correlation_id=correlation_id,
    )
    for db_stage in db_candidate_stages:
        if not _is_builder_main_stage_ready_for_auto_generation(
            db_stage, tournament_id, source_stage_id
        ):
            continue

        _auto_generate_builder_main_stage(context, db_stage)


def _is_builder_main_stage_ready_for_auto_generation(
    db_stage: DbTournamentStage,
    tournament_id: TournamentID,
    source_stage_id: StageID,
) -> bool:
    source_stage_ids = _get_builder_main_stage_source_stage_ids(db_stage)
    if source_stage_ids is None:
        return False

    if source_stage_id not in source_stage_ids:
        return False
    if not source_stage_ids:
        return False
    if not all(
        is_stage_fully_completed(tournament_id, stage_id)
        for stage_id in source_stage_ids
    ):
        return False

    return _is_stage_untouched(tournament_id, db_stage.id)


def _get_builder_main_stage_source_stage_ids(
    db_stage: DbTournamentStage,
) -> list[StageID] | None:
    """Return the qualifier source stages of a builder main stage, or
    `None` if the stage is not a builder main stage fed by qualifiers."""
    settings = dict(db_stage.settings_json or {})
    if (
        settings.get('builder_kind') != STAGE_BUILDER_KIND_V1
        or settings.get('builder_role') != 'main'
        or settings.get('participant_source_mode') != 'stage_qualifiers'
    ):
        return None

    return parse_source_stage_ids(
        settings.get('qualifier_source_stage_ids', [])
    )


def _is_stage_untouched(tournament_id: TournamentID, stage_id: StageID) -> bool:
    if stage_has_assigned_participants(tournament_id, stage_id):
        return False
    if stage_has_reported_results(tournament_id, stage_id):
        return False
    return True


def _auto_generate_builder_main_stage(
    context: _AutoGenerationContext, db_stage: DbTournamentStage
) -> None:
    savepoint = db.session.begin_nested()
    result = _seed_and_generate_stage_matches(context, db_stage)
    if result.is_err():
        savepoint.rollback()
        log.warning(
            'tournament.builder_main_auto_generation_failed',
            **_log_fields(context, db_stage),
            reason=result.unwrap_err(),
        )
        return
    savepoint.commit()

    log.info(
        'tournament.builder_main_auto_generated',
        **_log_fields(context, db_stage),
        match_count=len(result.unwrap()),
    )


def _seed_and_generate_stage_matches(
    context: _AutoGenerationContext, db_stage: DbTournamentStage
) -> Result[list[Match], str]:
    """Seed the qualifiers in the order of the preliminary results, as
    the generation form does, and generate the matches."""
    stage_id = db_stage.id
    participants_result = get_stage_generation_participants(
        context.party_id, context.tournament_id, stage_id
    )
    if participants_result.is_err():
        return Err(participants_result.unwrap_err())

    seeds_result = _set_stage_generation_seeds(
        context.party_id,
        context.tournament_id,
        stage_id,
        StageSeedChoices(
            auto_seed_participant_ids=[
                participant.id for participant in participants_result.unwrap()
            ],
            manual_seed_by_participant_id={},
        ),
        None,
    )
    if seeds_result.is_err():
        return Err(seeds_result.unwrap_err())

    return _generate_stage_matches(
        context.party_id,
        context.tournament_id,
        stage_id,
        None,
        StageMatchGenerationOptions(
            correlation_id=context.correlation_id,
            round_starts_at_by_round_no=_get_round_starts_now(
                context.tournament_id, db_stage
            ),
        ),
    )


def _get_round_starts_now(
    tournament_id: TournamentID, db_stage: DbTournamentStage
) -> dict[int, datetime] | None:
    """Let the first round start now (rounded up to five minutes) if
    the stage is scheduled at all, that is, if it has a match duration
    and the tournament a start time."""
    db_tournament = db.session.get(DbTournament, tournament_id)
    if db_tournament is None or db_tournament.starts_at is None:
        return None
    match_duration_minutes = get_stage_setting_int(
        db_stage.settings_json or {}, 'match_duration_minutes', minimum=1
    )
    if match_duration_minutes is None:
        return None

    now = datetime.utcnow().replace(second=0, microsecond=0)
    return {1: now + timedelta(minutes=5 - now.minute % 5)}


def _log_fields(
    context: _AutoGenerationContext, db_stage: DbTournamentStage
) -> dict[str, str | None]:
    return {
        'tournament_id': str(context.tournament_id),
        'source_stage_id': str(context.source_stage_id),
        'target_stage_id': str(db_stage.id),
        'correlation_id': context.correlation_id,
    }
