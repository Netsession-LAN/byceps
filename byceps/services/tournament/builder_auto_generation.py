"""
byceps.services.tournament.builder_auto_generation
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Stage builder: main stages are generated as soon as their preliminaries are complete.

This happens after the commit of the action that completed the last
preliminary stage (signal `stage_completed_committed`), under the
exclusive lock of the tournament (see `auto_draw`): two preliminary
stages completed at the same time generate the main stage once. The
system generates it, not the participant who reported the last result,
so the audit log names no actor. Its first round starts now (rounded up
to five minutes), but not before the tournament starts and not before
the stages before it are planned to end.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy import func, select

from byceps.database import db
from byceps.services.party.models import PartyID

from .auto_draw import (
    AutoDraw,
    AutoDrawRules,
    draw_when_due,
    find_stages_fed_by,
    get_source_stage_ids,
    is_untouched,
)
from .dbmodels import (
    DbTournament,
    DbTournamentMatch,
    DbTournamentStage,
)
from .models import StageID, TournamentID
from .signals import stage_completed_committed
from .stage_builder_settings import (
    STAGE_BUILDER_KIND_V1,
)
from .stage_service import (
    get_stage_setting_int,
    is_stage_fully_completed,
)


@stage_completed_committed.connect
def _on_stage_completed_committed(
    sender,
    *,
    party_id: PartyID,
    tournament_id: TournamentID,
    stage_id: StageID,
    correlation_id: str | None,
) -> None:
    auto_generate_builder_main_stages_from_completed_source(
        party_id=party_id,
        tournament_id=tournament_id,
        source_stage_id=stage_id,
        correlation_id=correlation_id,
    )


def auto_generate_builder_main_stages_from_completed_source(
    *,
    party_id: PartyID,
    tournament_id: TournamentID,
    source_stage_id: StageID,
    correlation_id: str | None,
) -> None:
    """Generate the builder main stages the stage feeds, if they are due.

    Each one in a transaction of its own; commits or rolls back.
    """
    for stage_id in find_stages_fed_by(
        tournament_id, source_stage_id, _is_builder_main_stage
    ):
        draw_when_due(
            AutoDraw(
                party_id=party_id,
                tournament_id=tournament_id,
                stage_id=stage_id,
                source_stage_id=source_stage_id,
                correlation_id=correlation_id,
            ),
            _RULES,
        )


def _is_builder_main_stage(db_stage: DbTournamentStage) -> bool:
    """Tell whether the stage is a builder main stage fed by qualifiers."""
    settings = db_stage.settings_json or {}
    return (
        settings.get('builder_kind') == STAGE_BUILDER_KIND_V1
        and settings.get('builder_role') == 'main'
        and settings.get('participant_source_mode') == 'stage_qualifiers'
    )


def _is_due(db_stage: DbTournamentStage) -> bool:
    """Tell whether all preliminaries of the main stage are completed
    and nothing has been generated or played in it yet."""
    source_stage_ids = get_source_stage_ids(db_stage)
    return (
        _is_builder_main_stage(db_stage)
        and bool(source_stage_ids)
        and all(
            is_stage_fully_completed(db_stage.tournament_id, stage_id)
            for stage_id in source_stage_ids
        )
        and is_untouched(db_stage)
    )


def _get_round_starts(
    db_stage: DbTournamentStage,
) -> dict[int, datetime] | None:
    return _get_round_starts_now(db_stage.tournament_id, db_stage)


def _get_round_starts_now(
    tournament_id: TournamentID, db_stage: DbTournamentStage
) -> dict[int, datetime] | None:
    """Let the first round start as soon as possible, but not before the
    tournament starts and not before the stages before it are planned
    to end – if the stage is scheduled at all, that is, if it has a
    match duration and the tournament a start time."""
    db_tournament = db.session.get(DbTournament, tournament_id)
    if db_tournament is None or db_tournament.starts_at is None:
        return None
    match_duration_minutes = get_stage_setting_int(
        db_stage.settings_json or {}, 'match_duration_minutes', minimum=1
    )
    if match_duration_minutes is None:
        return None

    starts_at = max(
        [
            round_up_to_five_minutes(datetime.utcnow()),
            db_tournament.starts_at,
            *_get_planned_ends_of_stages_before(db_stage),
        ]
    )
    return {1: starts_at}


def round_up_to_five_minutes(value: datetime) -> datetime:
    """Return the value if it is on a five-minute mark, else the next
    mark."""
    mark = value.replace(minute=value.minute - value.minute % 5, second=0)
    mark = mark.replace(microsecond=0)
    return mark if mark == value else mark + timedelta(minutes=5)


def _get_planned_ends_of_stages_before(
    db_stage: DbTournamentStage,
) -> list[datetime]:
    """When the scheduled matches of the stages before it are planned to
    end: the last scheduled match of each, plus its match duration."""
    rows = db.session.execute(
        select(
            DbTournamentStage.settings_json,
            func.max(DbTournamentMatch.scheduled_at),
        )
        .join(
            DbTournamentMatch,
            DbTournamentMatch.stage_id == DbTournamentStage.id,
        )
        .filter(DbTournamentStage.tournament_id == db_stage.tournament_id)
        .filter(DbTournamentStage.order_no < db_stage.order_no)
        .filter(DbTournamentMatch.scheduled_at.is_not(None))
        .group_by(DbTournamentStage.id)
    ).all()
    return [
        last_start
        + timedelta(
            minutes=get_stage_setting_int(
                settings or {}, 'match_duration_minutes', minimum=1
            )
            or 0
        )
        for settings, last_start in rows
    ]


_RULES = AutoDrawRules(
    log_drawn='tournament.builder_main_auto_generated',
    log_refused='tournament.builder_main_auto_generation_failed',
    is_due=_is_due,
    get_round_starts=_get_round_starts,
)
