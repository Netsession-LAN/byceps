"""
byceps.services.tournament.auto_draw
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Draw a stage automatically as soon as it is due, e.g. once all the
stages that feed it with qualifiers are completed.

This happens after the commit of the action that completed the last of
them (signal `stage_completed_committed`), in a transaction of its own
that locks the tournament exclusively first, as a draw by hand does.
So two stages completed at the same time, a draw by hand and a change
of the field run one after the other, and each one sees what the one
before has committed: the stage is drawn once, by whichever comes last,
and only as long as nothing has been drawn or played in it. The system
draws, so the audit log names no actor.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import select
import structlog

from byceps.database import db
from byceps.services.party.models import PartyID
from byceps.util.result import Err, Ok, Result

from .dbmodels import DbTournament, DbTournamentStage
from .field_membership import close_field
from .generation_participants import get_stage_generation_participants
from .match_generation import (
    _generate_stage_matches,
    StageMatchGenerationOptions,
)
from .models import Match, StageID, Tournament, TournamentID
from .seed_service import _set_stage_generation_seeds, StageSeedChoices
from .service_helpers import db_tournament_to_model
from .stage_service import (
    parse_source_stage_ids,
    stage_has_assigned_participants,
    stage_has_reported_results,
)
from .tournament_situation import lock_tournament_for, TournamentAction


log = structlog.get_logger()


@dataclass(frozen=True, kw_only=True)
class AutoDraw:
    party_id: PartyID
    tournament_id: TournamentID
    stage_id: StageID
    correlation_id: str | None
    # the completed stage that set it off, if any
    source_stage_id: StageID | None = None


@dataclass(frozen=True, kw_only=True)
class AutoDrawRules:
    # the log events of a draw and of a refused draw
    log_drawn: str
    log_refused: str
    # whether the stage, locked and loaded again, is still due
    is_due: Callable[[DbTournamentStage], bool]
    # when the rounds start, if the stage is scheduled at all
    get_round_starts: Callable[[DbTournamentStage], dict[int, datetime] | None]
    # why the stage must not be drawn, or `None`
    check: Callable[[Tournament, StageID], str | None] | None = None


def get_source_stage_ids(db_stage: DbTournamentStage) -> list[StageID]:
    """Return the stages that feed the stage with qualifiers."""
    return parse_source_stage_ids(
        (db_stage.settings_json or {}).get('qualifier_source_stage_ids', [])
    )


def find_stages_fed_by(
    tournament_id: TournamentID,
    source_stage_id: StageID,
    is_candidate: Callable[[DbTournamentStage], bool],
) -> list[StageID]:
    """Return the candidate stages that the stage feeds, in order."""
    db_stages = db.session.scalars(
        select(DbTournamentStage)
        .filter_by(tournament_id=tournament_id)
        .order_by(DbTournamentStage.order_no.asc())
    ).all()
    return [
        db_stage.id
        for db_stage in db_stages
        if is_candidate(db_stage)
        and source_stage_id in get_source_stage_ids(db_stage)
    ]


def is_untouched(db_stage: DbTournamentStage) -> bool:
    """Tell whether nothing has been drawn or played in the stage."""
    tournament_id = db_stage.tournament_id
    return not stage_has_assigned_participants(
        tournament_id, db_stage.id
    ) and not stage_has_reported_results(tournament_id, db_stage.id)


def draw_when_due(
    draw: AutoDraw, rules: AutoDrawRules
) -> Result[list[Match] | None, str]:
    """Draw the stage if it is due; return its matches, or `None` if it
    is not due (anymore). Commits or rolls back."""
    lock_result = lock_tournament_for(
        draw.party_id, draw.tournament_id, TournamentAction.generate_matches
    )
    if lock_result.is_err():
        db.session.rollback()
        return Err(lock_result.unwrap_err())

    db_stage = db.session.scalar(
        select(DbTournamentStage)
        .filter_by(id=draw.stage_id, tournament_id=draw.tournament_id)
        .execution_options(populate_existing=True)
    )
    if db_stage is None or not rules.is_due(db_stage):
        db.session.rollback()
        return Ok(None)

    result = _check_and_draw(draw, rules, lock_result.unwrap(), db_stage)
    _finish(draw, rules, result)
    return result


def _check_and_draw(
    draw: AutoDraw,
    rules: AutoDrawRules,
    db_tournament: DbTournament,
    db_stage: DbTournamentStage,
) -> Result[list[Match], str]:
    tournament = db_tournament_to_model(db_tournament)
    if rules.check is not None:
        error = rules.check(tournament, db_stage.id)
        if error is not None:
            return Err(error)

    close_field(tournament)
    return _seed_and_generate(draw, db_stage, rules.get_round_starts(db_stage))


def _seed_and_generate(
    draw: AutoDraw,
    db_stage: DbTournamentStage,
    round_starts: dict[int, datetime] | None,
) -> Result[list[Match], str]:
    """Seed the qualifiers in the order of their selection, as the
    generation form suggests it, and draw the stage."""
    participants_result = get_stage_generation_participants(
        draw.party_id, draw.tournament_id, db_stage.id
    )
    if participants_result.is_err():
        return Err(participants_result.unwrap_err())

    seeds_result = _set_stage_generation_seeds(
        draw.party_id,
        draw.tournament_id,
        db_stage.id,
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
        draw.party_id,
        draw.tournament_id,
        db_stage.id,
        None,
        StageMatchGenerationOptions(
            correlation_id=draw.correlation_id,
            round_starts_at_by_round_no=round_starts,
        ),
    )


def _finish(
    draw: AutoDraw, rules: AutoDrawRules, result: Result[list[Match], str]
) -> None:
    log_fields = {
        'tournament_id': str(draw.tournament_id),
        'stage_id': str(draw.stage_id),
        'source_stage_id': (
            str(draw.source_stage_id) if draw.source_stage_id else None
        ),
        'correlation_id': draw.correlation_id,
    }
    if result.is_err():
        db.session.rollback()
        log.warning(
            rules.log_refused,
            reason=result.unwrap_err(),
            **log_fields,
        )
        return

    db.session.commit()
    log.info(
        rules.log_drawn,
        match_count=len(result.unwrap()),
        **log_fields,
    )
