"""
byceps.services.tournament.builder_auto_generation
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Stage builder: main stages are generated as soon as their preliminaries are complete.
"""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import select
import structlog

from byceps.database import db
from byceps.services.party.models import PartyID
from byceps.services.user.models import User, UserID

from .dbmodels import (
    DbTournamentStage,
)
from .match_generation import (
    _generate_stage_matches,
    StageMatchGenerationOptions,
)
from .models import (
    StageID,
    TournamentID,
)
from .stage_builder_settings import (
    STAGE_BUILDER_KIND_V1,
)
from .stage_service import (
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
    actor_user_id: UserID
    correlation_id: str | None


def auto_generate_builder_main_stages_from_completed_source(
    *,
    party_id: PartyID,
    tournament_id: TournamentID,
    source_stage_id: StageID,
    actor_user_id: UserID,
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
        actor_user_id=actor_user_id,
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
    initiator = User(
        id=context.actor_user_id,
        screen_name=None,
        initialized=True,
        suspended=False,
        deleted=False,
        avatar_url='',
    )
    savepoint = db.session.begin_nested()
    result = _generate_stage_matches(
        context.party_id,
        context.tournament_id,
        db_stage.id,
        initiator,
        StageMatchGenerationOptions(correlation_id=context.correlation_id),
    )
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


def _log_fields(
    context: _AutoGenerationContext, db_stage: DbTournamentStage
) -> dict[str, str | None]:
    return {
        'tournament_id': str(context.tournament_id),
        'source_stage_id': str(context.source_stage_id),
        'target_stage_id': str(db_stage.id),
        'correlation_id': context.correlation_id,
    }
