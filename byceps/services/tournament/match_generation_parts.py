"""
byceps.services.tournament.match_generation_parts
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Parts of the stage match generation: announcing generated matches,
starting the stage, the audit log entry, and planning the group split
of a round robin builder preliminary.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from flask_babel import gettext

from byceps.database import db
from byceps.services.party.models import PartyID
from byceps.services.user.models import User
from byceps.util.result import Err, Ok, Result

from .dbmodels import (
    DbTournamentMatch,
    DbTournamentStage,
)
from .match_ready import announce_match_ready
from .models import (
    AuditObject,
    Match,
    MatchState,
    StageID,
    StageStatus,
    TournamentID,
    TournamentStatus,
)
from .round_robin_builder import (
    build_round_robin_builder_group_stage_specs,
)
from .round_robin_group_stages import (
    read_group_plan,
)
from .service_helpers import append_audit_log
from .signals import stage_started
from .stage_builder_settings_db import (
    find_builder_main_stage_for_preliminary_stage,
)
from .stage_generation_base import (
    StageGenerationPayload,
)


def _announce_generated_stage_matches(
    party_id: PartyID,
    stage_id: StageID,
    payload: StageGenerationPayload,
    matches: list[Match],
    stage_started_now: bool,
) -> None:
    if stage_started_now:
        stage_started.send(
            None,
            party_id=party_id,
            tournament_id=payload.tournament.id,
            stage_id=stage_id,
            stage_name=payload.stage.name,
        )

    if payload.tournament.status == TournamentStatus.live:
        for match in matches:
            if match.state != MatchState.ready:
                continue
            db_match = db.session.get(DbTournamentMatch, match.id)
            if db_match is None or db_match.state != MatchState.ready.value:
                continue
            announce_match_ready(db_match)


def _plan_round_robin_builder_group_split(
    tournament_id: TournamentID,
    db_stage: DbTournamentStage,
    payload: StageGenerationPayload,
    settings: dict[str, Any],
) -> Result[tuple[int, list[Any], DbTournamentStage], str]:
    """Return qualifiers per group, group stage specs and the main stage of
    a builder preliminary that is to be split into group stages."""
    if settings.get('builder_materialized_group_stage_ids'):
        return Err(
            gettext(
                'This stage builder preliminary round has already been split into '
                'actual group stages.'
            )
        )

    group_plan_result = read_group_plan(payload.stage.settings)
    if group_plan_result.is_err():
        return Err(group_plan_result.unwrap_err())
    group_count, qualifiers_per_group = group_plan_result.unwrap()

    group_stage_specs = build_round_robin_builder_group_stage_specs(
        payload.participants,
        group_count=group_count,
        qualifiers_per_group=qualifiers_per_group,
    )
    if not group_stage_specs:
        return Err(gettext('No groups could be generated.'))

    db_main_stage = find_builder_main_stage_for_preliminary_stage(
        tournament_id, db_stage.id
    )
    if db_main_stage is None:
        return Err(
            gettext(
                'The stage builder main stage for this preliminary round could not '
                'be found.'
            )
        )

    return Ok((qualifiers_per_group, group_stage_specs, db_main_stage))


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
    initiator: User | None,
    stage_id: StageID,
    matches: list[Match],
    correlation_id: str | None,
) -> None:
    append_audit_log(
        actor_user_id=initiator.id if initiator is not None else None,
        subject=AuditObject(object_type='stage', object_id=stage_id),
        action='matches_generated',
        payload={
            'match_count': len(matches),
            'correlation_id': correlation_id,
        },
        created_at=datetime.utcnow(),
    )
